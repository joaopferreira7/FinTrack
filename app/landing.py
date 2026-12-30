"""
Dados da landing (/inicio).

Os números do mês de demonstração não são escritos na página: vêm de
`static/landing/demo.json`, gerado por `scripts/seed_demo.py` a partir dos
mesmos lançamentos que o app usa. O texto do alerta sai do próprio
`GastoService`, então a página mostra a mensagem que o usuário receberia.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from app.services.gasto_service import GastoService
from app.utils import formatar_moeda

DEMO_JSON = Path(__file__).parent / "static" / "landing" / "demo.json"

REPO_URL = "https://github.com/joaopferreira7/FinTrack"

# A categoria que a página usa para mostrar o aviso de limite.
CATEGORIA_DO_AVISO = "Alimentação"
ICONE_DO_AVISO = "🍔"

# Trechos, sem edição, de uma resposta real de POST /ia/analisar (Groq) para este mesmo mês de
# demonstração: é a que aparece em docs/img/ia.png. Se o seed mudar, peça outra à IA.
RESPOSTA_DA_IA = {
    "avaliacao": (
        "Você conseguiu manter o controle e ainda sobrou R$2.344,40, o que mostra boa disciplina "
        "financeira. O gasto total representa 59,2% da sua renda, ficando dentro de um patamar "
        "saudável para um perfil individual."
    ),
    "preocupacao": (
        "O gasto com Roupas ultrapassou o limite, atingindo 174,9%, o que pode comprometer a "
        "reserva para outros objetivos."
    ),
    "dica": (
        "Defina um limite mais rígido para Alimentação (por exemplo, 80% do atual) e use listas "
        "de compras para evitar excessos no mercado."
    ),
}

# Quantas torres da cena das moedas têm nome (as outras categorias viram "Demais") e quanto
# vale cada moeda. Os mesmos números estão em scripts/cena_moedas.py, que desenha a cena.
TORRES_COM_NOME = 4
VALOR_DA_MOEDA = 100
# Nomes que não cabem embaixo de uma barra estreita.
NOMES_CURTOS = {"Alimentação": "Comida", "Transporte": "Transp.", "Educação": "Estudo"}

MESES = ("Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro")


@lru_cache(maxsize=1)
def _demo() -> dict:
    return json.loads(DEMO_JSON.read_text(encoding="utf-8"))


def contexto_landing() -> dict:
    demo = _demo()
    alim = demo["categorias"][CATEGORIA_DO_AVISO]

    # Do maior gasto para o menor: as torres de moedas e o cartão do "maior peso".
    por_total = sorted(demo["categorias"].items(), key=lambda c: c[1]["total"], reverse=True)
    maior_nome, maior = por_total[0]

    def parte(valor: float) -> int:
        """Quanto `valor` representa dos gastos do mês, em %."""
        return round(valor / demo["gastos"] * 100)

    def moedas(categorias: list) -> int:
        return sum(round(c["total"] / VALOR_DA_MOEDA) for _, c in categorias)

    mensagem, _tipo = GastoService._montar_alerta(
        SimpleNamespace(icone=ICONE_DO_AVISO, nome=CATEGORIA_DO_AVISO),
        alim["total"], alim["limite"], alim["percentual"],
    )

    return {
        "demo": demo,
        "mes_nome": MESES[demo["mes"] - 1],
        "receitas_txt": formatar_moeda(demo["receitas"]),
        "gastos_txt": formatar_moeda(demo["gastos"]),
        "saldo_txt": formatar_moeda(demo["saldo"]),
        "moedas_da_sobra": round(demo["saldo"] / VALOR_DA_MOEDA),
        "torres": [
            *({"nome": nome, "curto": NOMES_CURTOS.get(nome, nome), "moedas": moedas([(nome, c)])}
              for nome, c in por_total[:TORRES_COM_NOME]),
            {"nome": "demais categorias", "curto": "Demais", "moedas": moedas(por_total[TORRES_COM_NOME:])},
        ],
        "maior": {
            "nome": maior_nome,
            "total_txt": formatar_moeda(maior["total"]),
            "parte": parte(maior["total"]),
            "uso": round(maior["percentual"]),
        },
        "alim": {
            **alim,
            "total_txt": formatar_moeda(alim["total"]),
            "dias_restantes": demo["dias_no_mes"] - alim["dia_aviso"],
            "uso": round(alim["percentual"]),
        },
        "ia": RESPOSTA_DA_IA,
        "mensagem_alerta": mensagem,
        "repo_url": REPO_URL,
    }
