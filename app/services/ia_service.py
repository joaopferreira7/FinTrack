"""
Serviço de Inteligência Artificial.

Isola toda a lógica de comunicação com o Groq e montagem de prompts.
Prompts carregados de arquivos .txt (editáveis sem alterar código Python).
Erros da API traduzidos para mensagens amigáveis — nunca expõe detalhes internos.
"""
from __future__ import annotations

import json
import os

import requests
from flask import current_app

from app.constants import (
    IA_HIST_MAX,
    IA_MSG_MAX_LEN,
    IA_TOKENS_ANALISE,
    IA_TOKENS_CHAT,
    IA_TOKENS_DICA,
    IA_TOKENS_LIMITES,
)
from app.exceptions import ValidationError
from app.extensions import db
from app.models import Categoria, Perfil
from app.repositories.gasto import GastoRepository
from app.repositories.receita import ReceitaRepository

_PROMPTS_DIR = os.path.join(os.path.dirname(__file__), "..", "prompts")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


def _load_prompt(filename: str) -> str:
    """Carrega prompt de arquivo .txt — separação entre código e conteúdo."""
    path = os.path.join(_PROMPTS_DIR, filename)
    with open(path, encoding="utf-8") as f:
        return f.read()


class IAService:

    def __init__(self):
        self._gastos = GastoRepository()

    # ── Groq client ───────────────────────────────────────

    def _chamar_groq(self, messages: list[dict], max_tokens: int) -> str:
        api_key = current_app.config.get("GROQ_API_KEY", "")
        if not api_key:
            return "⚠️ Configure GROQ_API_KEY no arquivo .env para usar análises com IA."

        try:
            resp = requests.post(
                GROQ_API_URL,
                headers={
                    "Content-Type":  "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                json={
                    "model":      current_app.config["GROQ_MODEL"],
                    "max_tokens": max_tokens,
                    "messages":   messages,
                },
                timeout=current_app.config["GROQ_TIMEOUT"],
            )
            resp.raise_for_status()
            escolha = resp.json()["choices"][0]
            conteudo = escolha["message"].get("content") or ""
            if escolha.get("finish_reason") == "length":
                current_app.logger.warning(
                    "Groq cortou a resposta no max_tokens=%s (conteúdo: %d caracteres)",
                    max_tokens, len(conteudo),
                )
            return conteudo

        except requests.HTTPError as e:
            status = getattr(e.response, "status_code", "?")
            if status == 401:
                return "❌ Chave de API inválida. Verifique GROQ_API_KEY no .env."
            if status == 429:
                return "⏳ Limite de requisições atingido. Tente novamente em instantes."
            if status == 404:
                # Quase sempre é modelo descontinuado pelo Groq.
                current_app.logger.error(
                    "Groq 404: o modelo %r não existe mais? Ajuste GROQ_MODEL.",
                    current_app.config["GROQ_MODEL"],
                )
                return "❌ O modelo de IA configurado não está disponível. Avise o administrador."
            # Não expõe e.response.text — pode conter dados sensíveis
            current_app.logger.error("Groq HTTPError %s", status)
            return f"❌ Erro na IA (código {status}). Tente novamente."

        except requests.Timeout:
            return "⏱️ A IA demorou demais para responder. Tente novamente."

        except Exception as e:
            current_app.logger.exception("Groq unexpected error: %s", e)
            return "❌ Não foi possível conectar à IA."

    # ── Contexto financeiro ───────────────────────────────

    def _montar_contexto(self, usuario_id: int, mes: int, ano: int) -> dict:
        por_cat  = self._gastos.resumo_por_categoria(usuario_id, mes, ano)
        total    = sum(c["total"] for c in por_cat)
        alertas  = [c for c in por_cat if c["uso_limite_pct"] >= 80]

        linhas = "\n".join(
            f"  - {c['categoria']['nome']}: R${c['total']:.2f} ({c['total']/total*100:.1f}%)"
            for c in por_cat
        ) if total > 0 else "  Nenhum gasto registrado."

        return {
            "total":         total,
            "por_cat_texto": linhas,
            "alertas":       [f"{a['categoria']['nome']}: {a['uso_limite_pct']}% do limite" for a in alertas],
            "qtd":           sum(c["qtd"] for c in por_cat),
        }

    def _texto_perfil(self, perfil: Perfil | None, com_salario: bool = True) -> str:
        if not perfil:
            return ""
        partes = []
        if com_salario and perfil.salario:
            partes.append(f"renda líquida mensal de R${float(perfil.salario):.2f}")
        objetivo_label = {
            "economizar": "economizar dinheiro",
            "dividas":    "quitar dívidas",
            "investir":   "investir",
            "controlar":  "controlar os gastos",
        }.get(perfil.objetivo or "controlar", "controlar os gastos")
        partes.append(f"objetivo: {objetivo_label}")
        situacao_label = {
            "individual": "individual",
            "casal":      "casal (renda combinada)",
            "familia":    "família com dependentes",
        }.get(perfil.situacao or "individual", "individual")
        partes.append(f"situação: {situacao_label}")
        return "Perfil: " + ", ".join(partes) + "."

    def _perfil_e_renda(self, usuario_id: int, mes: int, ano: int,
                        total: float, perfil: Perfil | None) -> tuple[str, list[str]]:
        """
        Texto do perfil e linhas de "quanto da renda o mês consumiu".

        As receitas lançadas no mês valem mais que o salário do perfil: é a
        mesma base do saldo no dashboard. O salário só entra no prompt quando
        não há receita nenhuma — com os dois, a IA misturava as bases.
        """
        receitas = ReceitaRepository().total_no_periodo(usuario_id, mes, ano)
        if receitas:
            saldo = receitas - total
            situacao = "sobrou" if saldo >= 0 else "faltou"
            return self._texto_perfil(perfil, com_salario=False), [
                f"Percentual das receitas do mês comprometido: {total / receitas * 100:.1f}%",
                f"Receitas registradas no mês: R${receitas:.2f}",
                f"Saldo do mês: R${saldo:.2f} ({situacao} dinheiro)",
            ]
        linhas = []
        if perfil and perfil.salario and total > 0:
            linhas.append(f"Percentual da renda comprometido: {total / float(perfil.salario) * 100:.1f}%")
        return self._texto_perfil(perfil), linhas

    # ── Endpoints de IA ───────────────────────────────────

    def analisar(self, usuario_id: int, mes: int, ano: int) -> dict:
        ctx    = self._montar_contexto(usuario_id, mes, ano)
        perfil = Perfil.query.filter_by(usuario_id=usuario_id).first()

        if ctx["total"] == 0:
            return {"analise": "Nenhum gasto registrado neste mês para analisar."}

        texto_perfil, renda = self._perfil_e_renda(usuario_id, mes, ano, ctx["total"], perfil)

        template = _load_prompt("analise.txt")
        user_msg = template.format(
            mes=mes, ano=ano,
            perfil=texto_perfil,
            total=ctx["total"],
            renda_ctx="".join(f"\n{linha}" for linha in renda),
            qtd=ctx["qtd"],
            por_cat=ctx["por_cat_texto"],
            alertas=(", ".join(ctx["alertas"]) if ctx["alertas"] else "Nenhum limite ultrapassado."),
        )

        analise = self._chamar_groq([
            {"role": "system", "content": (
                "Você é um consultor financeiro pessoal amigável. Responda em português brasileiro. "
                + _load_prompt("contexto_app.txt")
            )},
            {"role": "user",   "content": user_msg},
        ], IA_TOKENS_ANALISE)

        return {"analise": analise, "mes": mes, "ano": ano}

    def dica_do_dia(self, usuario_id: int) -> dict:
        perfil  = Perfil.query.filter_by(usuario_id=usuario_id).first()
        ctx_str = self._texto_perfil(perfil) if perfil else ""
        dica    = self._chamar_groq([{
            "role":    "user",
            "content": (
                f"{ctx_str}\n{_load_prompt('contexto_app.txt')}"
                "Dê uma dica financeira prática em 2-3 frases, em português informal."
            ),
        }], IA_TOKENS_DICA)
        return {"dica": dica}

    def chat(self, usuario_id: int, mes: int, ano: int, mensagem: str, historico: list[dict]) -> dict:
        if len(mensagem) > IA_MSG_MAX_LEN:
            raise ValidationError(f"Mensagem muito longa (máximo {IA_MSG_MAX_LEN} caracteres).")

        ctx    = self._montar_contexto(usuario_id, mes, ano)
        perfil = Perfil.query.filter_by(usuario_id=usuario_id).first()

        texto_perfil, renda = self._perfil_e_renda(usuario_id, mes, ano, ctx["total"], perfil)

        system_template = _load_prompt("chat_system.txt")
        system_msg = system_template.format(
            perfil=texto_perfil,
            mes=mes, ano=ano,
            total=ctx["total"],
            qtd=ctx["qtd"],
            renda_linha="".join(f"\n- {linha}" for linha in renda),
            por_cat=ctx["por_cat_texto"],
            alertas=("; ".join(ctx["alertas"]) if ctx["alertas"] else "Nenhum."),
        ) + "\n" + _load_prompt("contexto_app.txt")

        messages = [{"role": "system", "content": system_msg}]
        for h in historico[-IA_HIST_MAX:]:
            role    = h.get("role", "")
            content = str(h.get("content", "")).strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content[:IA_MSG_MAX_LEN]})
        messages.append({"role": "user", "content": mensagem})

        resposta = self._chamar_groq(messages, IA_TOKENS_CHAT)
        return {"resposta": resposta}

    def sugerir_limites(self, usuario_id: int, salario: float | None, objetivo: str, situacao: str) -> dict:
        categorias = Categoria.query.filter_by(usuario_id=usuario_id).order_by(Categoria.nome).all()
        if not categorias:
            raise ValidationError("Nenhuma categoria cadastrada.")

        nomes = ", ".join(c.nome for c in categorias)
        template = _load_prompt("sugerir_limites.txt")
        prompt = template.format(
            salario=f"R${salario:.2f}" if salario else "não informada (use valores de referência)",
            objetivo=objetivo,
            situacao=situacao,
            categorias=nomes,
        )

        raw = self._chamar_groq([{"role": "user", "content": prompt}], IA_TOKENS_LIMITES)

        try:
            limpo = raw.strip()
            if "```" in limpo:
                limpo = limpo.split("```")[1]
                if limpo.startswith("json"):
                    limpo = limpo[4:]
            parsed    = json.loads(limpo)
            sugestoes = {
                k: round(float(v), 2)
                for k, v in parsed.get("sugestoes", {}).items()
                if float(v) > 0
            }
            return {"sugestoes": sugestoes, "explicacao": parsed.get("explicacao", "")}
        except (json.JSONDecodeError, ValueError, KeyError):
            current_app.logger.error("Groq retornou JSON inválido: %s", raw[:200])
            return {"sugestoes": {}, "explicacao": raw, "erro_parse": True}

    def aplicar_limites(self, usuario_id: int, limites: dict, perfil_dados: dict) -> dict:
        atualizadas = 0
        for cat in Categoria.query.filter_by(usuario_id=usuario_id).all():
            if cat.nome in limites:
                cat.limite_mensal = limites[cat.nome]
                atualizadas += 1

        perfil = Perfil.query.filter_by(usuario_id=usuario_id).first()
        if not perfil:
            perfil = Perfil(usuario_id=usuario_id)
            db.session.add(perfil)

        for campo in ("salario", "objetivo", "situacao"):
            if campo in perfil_dados and perfil_dados[campo] is not None:
                setattr(perfil, campo, perfil_dados[campo])
        perfil.onboarding_completo = True

        db.session.commit()
        return {"atualizadas": atualizadas}
