"""
Testes unitários — IAService.

Nenhum teste aqui toca a rede: o cliente HTTP (`requests.post`) é sempre
mockado, e `conftest` deixa GROQ_API_KEY vazia por padrão para que uma
chamada real nunca escape por engano.

O valor destes testes está em cobrir a lógica *ao redor* da IA — montagem
de contexto financeiro, parsing da resposta e tradução de erros — que é
onde os bugs de verdade moram.
"""
import json
from unittest.mock import MagicMock, patch

import pytest
import requests

from app.exceptions import ValidationError
from app.extensions import db as _db
from app.models import Perfil, Receita
from app.services.ia_service import IAService
from app.utils import hoje_local


@pytest.fixture
def com_api_key(app):
    """Injeta uma chave falsa para exercitar o caminho que chama a API."""
    original = app.config.get("GROQ_API_KEY")
    app.config["GROQ_API_KEY"] = "chave-falsa-de-teste"
    yield
    app.config["GROQ_API_KEY"] = original


def _resposta_groq(conteudo: str) -> MagicMock:
    """Monta um mock no formato que a API do Groq devolve."""
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = {"choices": [{"message": {"content": conteudo}}]}
    return resp


# ══════════════════════════════════════════════════════════
#  Cliente HTTP — tradução de erros
# ══════════════════════════════════════════════════════════

class TestChamarGroq:

    def test_sem_api_key_retorna_aviso_sem_chamar_rede(self, db, app):
        """Config sem chave: nem tenta a requisição."""
        with patch("app.services.ia_service.requests.post") as mock_post:
            texto = IAService()._chamar_groq([{"role": "user", "content": "oi"}], 100)

        mock_post.assert_not_called()
        assert "GROQ_API_KEY" in texto

    def test_resposta_ok_extrai_conteudo(self, db, com_api_key):
        with patch("app.services.ia_service.requests.post",
                   return_value=_resposta_groq("resposta da IA")):
            texto = IAService()._chamar_groq([{"role": "user", "content": "oi"}], 100)

        assert texto == "resposta da IA"

    def test_envia_modelo_e_timeout_da_config(self, db, app, com_api_key):
        with patch("app.services.ia_service.requests.post",
                   return_value=_resposta_groq("ok")) as mock_post:
            IAService()._chamar_groq([{"role": "user", "content": "oi"}], 555)

        _, kwargs = mock_post.call_args
        assert kwargs["json"]["model"]      == app.config["GROQ_MODEL"]
        assert kwargs["json"]["max_tokens"] == 555
        assert kwargs["timeout"]            == app.config["GROQ_TIMEOUT"]
        assert kwargs["headers"]["Authorization"] == "Bearer chave-falsa-de-teste"

    def test_http_401_vira_mensagem_de_chave_invalida(self, db, com_api_key):
        erro = requests.HTTPError()
        erro.response = MagicMock(status_code=401)

        with patch("app.services.ia_service.requests.post", side_effect=erro):
            texto = IAService()._chamar_groq([], 100)

        assert "Chave de API inválida" in texto

    def test_http_429_vira_mensagem_de_limite(self, db, com_api_key):
        erro = requests.HTTPError()
        erro.response = MagicMock(status_code=429)

        with patch("app.services.ia_service.requests.post", side_effect=erro):
            texto = IAService()._chamar_groq([], 100)

        assert "Limite de requisições" in texto

    def test_resposta_cortada_no_max_tokens_gera_aviso_no_log(self, db, com_api_key, caplog):
        """Modelos que raciocinam podem gastar o teto antes de responder."""
        resp = _resposta_groq("parcial")
        resp.json.return_value["choices"][0]["finish_reason"] = "length"

        with patch("app.services.ia_service.requests.post", return_value=resp):
            texto = IAService()._chamar_groq([], 100)

        assert texto == "parcial"
        assert "max_tokens=100" in caplog.text

    def test_conteudo_nulo_vira_texto_vazio(self, db, com_api_key):
        resp = _resposta_groq(None)
        with patch("app.services.ia_service.requests.post", return_value=resp):
            assert IAService()._chamar_groq([], 100) == ""

    def test_http_404_aponta_modelo_indisponivel(self, db, app, com_api_key, caplog):
        """404 do Groq = modelo descontinuado: o log diz qual variável ajustar."""
        erro = requests.HTTPError()
        erro.response = MagicMock(status_code=404)

        with patch("app.services.ia_service.requests.post", side_effect=erro):
            texto = IAService()._chamar_groq([], 100)

        assert "modelo de IA" in texto
        assert "GROQ_MODEL" in caplog.text
        assert app.config["GROQ_MODEL"] in caplog.text

    def test_http_500_nao_vaza_corpo_da_resposta(self, db, com_api_key):
        """O texto do erro pode conter dado sensível — não pode ir pro usuário."""
        erro = requests.HTTPError()
        erro.response = MagicMock(status_code=500)
        erro.response.text = "stack trace secreto com dados internos"

        with patch("app.services.ia_service.requests.post", side_effect=erro):
            texto = IAService()._chamar_groq([], 100)

        assert "500" in texto
        assert "secreto" not in texto

    def test_timeout_vira_mensagem_amigavel(self, db, com_api_key):
        with patch("app.services.ia_service.requests.post",
                   side_effect=requests.Timeout()):
            texto = IAService()._chamar_groq([], 100)

        assert "demorou demais" in texto

    def test_erro_inesperado_nao_propaga(self, db, com_api_key):
        """Qualquer falha vira texto — a rota nunca deve estourar 500 por causa da IA."""
        with patch("app.services.ia_service.requests.post",
                   side_effect=RuntimeError("boom")):
            texto = IAService()._chamar_groq([], 100)

        assert "Não foi possível conectar" in texto


# ══════════════════════════════════════════════════════════
#  Montagem de contexto financeiro
# ══════════════════════════════════════════════════════════

class TestMontarContexto:

    def test_sem_gastos(self, db, usuario):
        ctx = IAService()._montar_contexto(usuario.id, mes=1, ano=2000)
        assert ctx["total"] == 0
        assert ctx["qtd"]   == 0
        assert "Nenhum gasto registrado" in ctx["por_cat_texto"]

    def test_totais_e_quantidade(self, db, usuario, gastos_do_mes):
        ctx = IAService()._montar_contexto(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        assert ctx["total"] == gastos_do_mes["total"]
        assert ctx["qtd"]   == 5

    def test_texto_por_categoria_traz_percentuais(self, db, usuario, gastos_do_mes):
        ctx = IAService()._montar_contexto(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        # Alimentação = 680 de 1090 = 62.4%
        assert "Alimentação" in ctx["por_cat_texto"]
        assert "62.4%" in ctx["por_cat_texto"]

    def test_alertas_apenas_acima_de_80pct(self, db, usuario, gastos_do_mes):
        """Alimentação 85%, Transporte 90% entram; Lazer 16.7% não."""
        ctx = IAService()._montar_contexto(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        texto_alertas = " ".join(ctx["alertas"])

        assert "Alimentação" in texto_alertas
        assert "Transporte"  in texto_alertas
        assert "Lazer" not in texto_alertas


class TestTextoPerfil:

    def test_perfil_ausente_retorna_vazio(self, db):
        assert IAService()._texto_perfil(None) == ""

    def test_perfil_com_salario(self, db, usuario):
        perfil = Perfil(usuario_id=usuario.id, salario=3500,
                        objetivo="economizar", situacao="casal")
        texto = IAService()._texto_perfil(perfil)

        assert "R$3500.00" in texto
        assert "economizar dinheiro" in texto
        assert "casal (renda combinada)" in texto

    def test_perfil_sem_salario_omite_renda(self, db, usuario):
        perfil = Perfil(usuario_id=usuario.id, salario=None, objetivo="investir")
        texto  = IAService()._texto_perfil(perfil)

        assert "renda líquida" not in texto
        assert "investir" in texto

    def test_valores_desconhecidos_caem_no_default(self, db, usuario):
        perfil = Perfil(usuario_id=usuario.id, objetivo="xpto", situacao="xpto")
        texto  = IAService()._texto_perfil(perfil)

        assert "controlar os gastos" in texto
        assert "individual" in texto


# ══════════════════════════════════════════════════════════
#  Endpoints de IA
# ══════════════════════════════════════════════════════════

class TestAnalisar:

    def test_mes_vazio_nao_chama_a_ia(self, db, usuario):
        """Sem gastos não há o que analisar — economiza uma chamada paga."""
        with patch.object(IAService, "_chamar_groq") as mock_groq:
            resultado = IAService().analisar(usuario.id, mes=1, ano=2000)

        mock_groq.assert_not_called()
        assert "Nenhum gasto registrado" in resultado["analise"]

    def test_analise_retorna_texto_e_periodo(self, db, usuario, gastos_do_mes):
        with patch.object(IAService, "_chamar_groq", return_value="análise pronta"):
            resultado = IAService().analisar(
                usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
            )

        assert resultado["analise"] == "análise pronta"
        assert resultado["mes"]     == gastos_do_mes["mes"]
        assert resultado["ano"]     == gastos_do_mes["ano"]

    def test_prompt_inclui_percentual_da_renda(self, db, usuario, gastos_do_mes):
        """Com salário no perfil, o prompt ganha o % da renda comprometido."""
        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        perfil.salario = 2000
        _db.session.commit()

        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().analisar(usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"])

        prompt = mock_groq.call_args[0][0][1]["content"]
        assert "54.5%" in prompt   # 1090 / 2000

    def test_prompt_inclui_receitas_e_saldo(self, db, usuario, gastos_do_mes):
        _db.session.add(Receita(usuario_id=usuario.id, descricao="Salário", valor=1000,
                                data=hoje_local().replace(day=1)))
        _db.session.commit()

        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().analisar(usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"])

        prompt = mock_groq.call_args[0][0][1]["content"]
        assert "Receitas registradas no mês: R$1000.00" in prompt
        assert "Saldo do mês: R$-90.00 (faltou dinheiro)" in prompt

    def test_prompt_sem_receitas_omite_saldo(self, db, usuario, gastos_do_mes):
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().analisar(usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"])
        assert "Saldo do mês" not in mock_groq.call_args[0][0][1]["content"]


class TestBaseDoPercentual:
    """O % comprometido usa a mesma base do saldo: as receitas lançadas no mês."""

    @staticmethod
    def _salario_e_receita(usuario):
        Perfil.query.filter_by(usuario_id=usuario.id).first().salario = 2000
        _db.session.add(Receita(usuario_id=usuario.id, descricao="Salário", valor=5000,
                                data=hoje_local().replace(day=1)))
        _db.session.commit()

    def test_analise_usa_as_receitas_e_nao_o_salario(self, db, usuario, gastos_do_mes):
        self._salario_e_receita(usuario)
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().analisar(usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"])

        prompt = mock_groq.call_args[0][0][1]["content"]
        assert "Percentual das receitas do mês comprometido: 21.8%" in prompt   # 1090 / 5000
        assert "54.5%" not in prompt

    def test_chat_usa_a_mesma_base_e_informa_o_saldo(self, db, usuario, gastos_do_mes):
        self._salario_e_receita(usuario)
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().chat(usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"], "oi", [])

        sistema = mock_groq.call_args[0][0][0]["content"]
        assert "Percentual das receitas do mês comprometido: 21.8%" in sistema
        assert "Saldo do mês: R$3910.00 (sobrou dinheiro)" in sistema
        assert "54.5%" not in sistema


class TestSalarioNaoConcorreComAsReceitas:
    """Com os dois valores no prompt, a IA citava o salário ao lado do % das receitas."""

    @pytest.mark.parametrize("chamar", [
        lambda uid, p: IAService().analisar(uid, p["mes"], p["ano"]),
        lambda uid, p: IAService().chat(uid, p["mes"], p["ano"], "oi", []),
    ], ids=["analise", "chat"])
    def test_com_receitas_o_salario_do_perfil_fica_de_fora(self, db, usuario, gastos_do_mes, chamar):
        TestBaseDoPercentual._salario_e_receita(usuario)
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            chamar(usuario.id, gastos_do_mes)

        enviado = " ".join(m["content"] for m in mock_groq.call_args[0][0])
        assert "renda líquida" not in enviado
        assert "objetivo:" in enviado

    def test_sem_receitas_o_salario_continua(self, db, usuario, gastos_do_mes):
        Perfil.query.filter_by(usuario_id=usuario.id).first().salario = 2000
        _db.session.commit()
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().analisar(usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"])

        assert "renda líquida mensal de R$2000.00" in mock_groq.call_args[0][0][1]["content"]


class TestNaoRecomendaOutroApp:
    """A IA sugeria "use um app de controle de despesas" a quem já está num."""

    AVISO = "não sugira outro aplicativo"

    @pytest.mark.parametrize("chamar", [
        lambda uid, p: IAService().analisar(uid, p["mes"], p["ano"]),
        lambda uid, p: IAService().chat(uid, p["mes"], p["ano"], "oi", []),
        lambda uid, p: IAService().dica_do_dia(uid),
    ], ids=["analise", "chat", "dica"])
    def test_prompt_avisa_que_o_usuario_ja_usa_o_fintrack(self, db, usuario, gastos_do_mes, chamar):
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            chamar(usuario.id, gastos_do_mes)

        enviado = " ".join(m["content"] for m in mock_groq.call_args[0][0])
        assert "FinTrack" in enviado
        assert self.AVISO in enviado


class TestDicaDoDia:

    def test_retorna_dica(self, db, usuario):
        with patch.object(IAService, "_chamar_groq", return_value="poupe 10%"):
            assert IAService().dica_do_dia(usuario.id) == {"dica": "poupe 10%"}


class TestChat:

    def test_mensagem_longa_demais_raise_validation_error(self, db, usuario):
        with pytest.raises(ValidationError, match="muito longa"):
            IAService().chat(usuario.id, 1, 2026, "x" * 1001, [])

    def test_retorna_resposta(self, db, usuario):
        with patch.object(IAService, "_chamar_groq", return_value="claro!"):
            resultado = IAService().chat(usuario.id, 1, 2026, "e aí?", [])

        assert resultado == {"resposta": "claro!"}

    def test_historico_e_repassado_ao_modelo(self, db, usuario):
        historico = [
            {"role": "user",      "content": "pergunta antiga"},
            {"role": "assistant", "content": "resposta antiga"},
        ]
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().chat(usuario.id, 1, 2026, "nova pergunta", historico)

        messages = mock_groq.call_args[0][0]
        assert messages[0]["role"]     == "system"
        assert messages[1]["content"]  == "pergunta antiga"
        assert messages[2]["content"]  == "resposta antiga"
        assert messages[-1]["content"] == "nova pergunta"

    def test_historico_e_truncado(self, db, usuario):
        """Só os últimos 10 turnos vão para o modelo (controle de custo)."""
        historico = [
            {"role": "user", "content": f"msg {i}"} for i in range(30)
        ]
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().chat(usuario.id, 1, 2026, "atual", historico)

        messages = mock_groq.call_args[0][0]
        # 1 system + 10 do histórico + 1 mensagem atual
        assert len(messages) == 12

    def test_historico_ignora_entradas_malformadas(self, db, usuario):
        historico = [
            {"role": "sistema_falso", "content": "injeção"},   # role inválido
            {"role": "user",          "content": "   "},        # vazio após strip
            {"role": "user",          "content": "válida"},
        ]
        with patch.object(IAService, "_chamar_groq", return_value="ok") as mock_groq:
            IAService().chat(usuario.id, 1, 2026, "atual", historico)

        conteudos = [m["content"] for m in mock_groq.call_args[0][0]]
        assert "injeção" not in conteudos
        assert "   "     not in conteudos
        assert "válida"      in conteudos


class TestSugerirLimites:

    def test_sem_categorias_raise_validation_error(self, db, usuario):
        from app.models import Categoria

        Categoria.query.filter_by(usuario_id=usuario.id).delete()
        _db.session.commit()

        with pytest.raises(ValidationError, match="Nenhuma categoria"):
            IAService().sugerir_limites(usuario.id, 3000, "economizar", "individual")

    def test_parseia_json_puro(self, db, usuario):
        payload = json.dumps({
            "sugestoes":  {"Alimentação": 800, "Transporte": 400},
            "explicacao": "baseado na sua renda",
        })
        with patch.object(IAService, "_chamar_groq", return_value=payload):
            resultado = IAService().sugerir_limites(usuario.id, 3000, "economizar", "individual")

        assert resultado["sugestoes"]  == {"Alimentação": 800.0, "Transporte": 400.0}
        assert resultado["explicacao"] == "baseado na sua renda"

    def test_parseia_json_dentro_de_bloco_markdown(self, db, usuario):
        """O modelo costuma devolver ```json ... ``` — precisa ser tolerado."""
        payload = (
            "Aqui estão:\n```json\n"
            '{"sugestoes": {"Lazer": 300}, "explicacao": "ok"}\n'
            "```"
        )
        with patch.object(IAService, "_chamar_groq", return_value=payload):
            resultado = IAService().sugerir_limites(usuario.id, 3000, "investir", "casal")

        assert resultado["sugestoes"] == {"Lazer": 300.0}

    def test_descarta_sugestoes_nao_positivas(self, db, usuario):
        payload = json.dumps({"sugestoes": {"Alimentação": 500, "Lazer": 0}})
        with patch.object(IAService, "_chamar_groq", return_value=payload):
            resultado = IAService().sugerir_limites(usuario.id, 3000, "controlar", "individual")

        assert "Lazer" not in resultado["sugestoes"]
        assert resultado["sugestoes"]["Alimentação"] == 500.0

    def test_json_invalido_sinaliza_erro_de_parse(self, db, usuario):
        """Não pode estourar exceção — devolve o texto cru com a flag."""
        with patch.object(IAService, "_chamar_groq", return_value="desculpe, não entendi"):
            resultado = IAService().sugerir_limites(usuario.id, 3000, "controlar", "individual")

        assert resultado["erro_parse"] is True
        assert resultado["sugestoes"]  == {}
        assert resultado["explicacao"] == "desculpe, não entendi"

    def test_salario_ausente_usa_texto_de_referencia(self, db, usuario):
        with patch.object(IAService, "_chamar_groq", return_value="{}") as mock_groq:
            IAService().sugerir_limites(usuario.id, None, "controlar", "individual")

        prompt = mock_groq.call_args[0][0][0]["content"]
        assert "não informada" in prompt


class TestAplicarLimites:

    def test_aplica_limites_nas_categorias(self, db, usuario):
        from app.models import Categoria

        resultado = IAService().aplicar_limites(
            usuario.id,
            {"Alimentação": 900, "Transporte": 450},
            {},
        )
        assert resultado["atualizadas"] == 2

        cats = {
            c.nome: float(c.limite_mensal)
            for c in Categoria.query.filter_by(usuario_id=usuario.id).all()
        }
        assert cats["Alimentação"] == 900
        assert cats["Transporte"]  == 450

    def test_ignora_categoria_inexistente(self, db, usuario):
        resultado = IAService().aplicar_limites(
            usuario.id, {"Categoria Fantasma": 100}, {}
        )
        assert resultado["atualizadas"] == 0

    def test_atualiza_perfil_e_conclui_onboarding(self, db, usuario):
        IAService().aplicar_limites(
            usuario.id,
            {"Lazer": 200},
            {"salario": 4000, "objetivo": "investir", "situacao": "familia"},
        )

        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        assert float(perfil.salario)      == 4000
        assert perfil.objetivo            == "investir"
        assert perfil.situacao            == "familia"
        assert perfil.onboarding_completo is True

    def test_campos_none_no_perfil_sao_ignorados(self, db, usuario):
        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        perfil.objetivo = "economizar"
        _db.session.commit()

        IAService().aplicar_limites(
            usuario.id, {"Lazer": 200}, {"salario": None, "objetivo": None}
        )

        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        assert perfil.objetivo == "economizar"   # preservado

    def test_cria_perfil_se_nao_existir(self, db, usuario):
        Perfil.query.filter_by(usuario_id=usuario.id).delete()
        _db.session.commit()

        IAService().aplicar_limites(usuario.id, {"Lazer": 200}, {"salario": 1500})

        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        assert perfil is not None
        assert float(perfil.salario)      == 1500
        assert perfil.onboarding_completo is True

    def test_nao_altera_categorias_de_outro_usuario(self, db, usuario, outro_usuario):
        from app.models import Categoria

        IAService().aplicar_limites(usuario.id, {"Alimentação": 999}, {})

        cat_alheia = Categoria.query.filter_by(
            usuario_id=outro_usuario.id, nome="Alimentação"
        ).first()
        assert float(cat_alheia.limite_mensal) == 500   # valor original da fixture
