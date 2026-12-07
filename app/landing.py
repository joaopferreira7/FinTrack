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


@lru_cache(maxsize=1)
def _demo() -> dict:
    return json.loads(DEMO_JSON.read_text(encoding="utf-8"))


def contexto_landing() -> dict:
    demo = _demo()
    alim = demo["categorias"][CATEGORIA_DO_AVISO]

    exemplo = next(g for g in demo["lancamentos"] if g["categoria"] == CATEGORIA_DO_AVISO)

    mensagem, _tipo = GastoService._montar_alerta(
        SimpleNamespace(icone=ICONE_DO_AVISO, nome=CATEGORIA_DO_AVISO),
        alim["total"], alim["limite"], alim["percentual"],
    )

    return {
        "demo": demo,
        "receitas_txt": formatar_moeda(demo["receitas"]),
        "gastos_txt": formatar_moeda(demo["gastos"]),
        "saldo_txt": formatar_moeda(demo["saldo"]),
        "exemplo": {**exemplo, "valor_txt": formatar_moeda(exemplo["valor"])},
        "alim": {
            **alim,
            "limite_txt": formatar_moeda(alim["limite"]),
            "total_txt": formatar_moeda(alim["total"]),
            "restante_txt": formatar_moeda(alim["limite"] - alim["total"]),
            "dias_restantes": demo["dias_no_mes"] - alim["dia_aviso"],
        },
        "mensagem_alerta": mensagem,
        "repo_url": REPO_URL,
    }
