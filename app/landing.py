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

from flask import current_app

from app.services.gasto_service import GastoService
from app.utils import formatar_moeda

DEMO_JSON = Path(__file__).parent / "static" / "landing" / "demo.json"

# Última vez que alguém rodou `pytest --cov` e `ls migrations/versions` e conferiu.
# O que muda de verdade (número de endpoints) é contado ao vivo, abaixo.
REPO_URL = "https://github.com/joaopferreira7/FinTrack"
CONFERIDO_EM = "01/12/2026"
TESTES = 533
COBERTURA = 100
MIGRATIONS = 5
ETAPAS_DA_CI = 5

# Até que dia do mês a cena "Lançar" leva o calendário; o pico retoma daí.
DIA_FIM_LANCAR = 9

CATEGORIA_DO_PICO = "Alimentação"
ICONE_DO_PICO = "🍔"


@lru_cache(maxsize=1)
def _demo() -> dict:
    return json.loads(DEMO_JSON.read_text(encoding="utf-8"))


def _endpoints() -> int:
    """Rotas da API v1 registradas agora (cada rota conta uma vez, qualquer que seja o método)."""
    return sum(1 for r in current_app.url_map.iter_rules() if r.rule.startswith("/api/v1/"))


def contexto_landing() -> dict:
    demo = _demo()
    alim = demo["categorias"][CATEGORIA_DO_PICO]
    dia_aviso = alim["dia_aviso"]

    lancamentos = [
        {**g, "valor_txt": formatar_moeda(g["valor"]), "alimentacao": g["categoria"] == CATEGORIA_DO_PICO}
        for g in demo["lancamentos"]
    ]

    acumulado = 0.0
    alimentacao = []
    for g in lancamentos:
        if g["alimentacao"]:
            acumulado += g["valor"]
            alimentacao.append({**g, "acumulado": round(acumulado, 2), "acumulado_txt": formatar_moeda(acumulado)})

    mensagem, _tipo = GastoService._montar_alerta(
        SimpleNamespace(icone=ICONE_DO_PICO, nome=CATEGORIA_DO_PICO),
        alim["total"], alim["limite"], alim["percentual"],
    )

    return {
        "demo": demo,
        "receitas_txt": formatar_moeda(demo["receitas"]),
        "gastos_txt": formatar_moeda(demo["gastos"]),
        "saldo_txt": formatar_moeda(demo["saldo"]),
        "lancamentos": lancamentos,
        "alimentacao": alimentacao,
        "alim": {
            **alim,
            "limite_txt": formatar_moeda(alim["limite"]),
            "total_txt": formatar_moeda(alim["total"]),
            "restante_txt": formatar_moeda(alim["limite"] - alim["total"]),
            "dias_restantes": demo["dias_no_mes"] - dia_aviso,
            "pct_aviso_txt": f"{alim['percentual']:.0f}".replace(".", ","),
        },
        "mensagem_alerta": mensagem,
        "dia_lancar": DIA_FIM_LANCAR,
        "repo_url": REPO_URL,
        "fatos": {
            "testes": TESTES,
            "cobertura": COBERTURA,
            "endpoints": _endpoints(),
            "migrations": MIGRATIONS,
            "etapas_ci": ETAPAS_DA_CI,
            "conferido_em": CONFERIDO_EM,
        },
    }
