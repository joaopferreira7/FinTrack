"""
Dados de demonstração do FinTrack: um mês inteiro de um usuário fictício.

É a fonte única dos números usados na landing (/inicio) e nos prints do README:
os valores abaixo são escritos aqui, passam pelas regras reais do app (limites,
alertas) e a landing lê o resultado em `app/static/landing/demo.json`.

    python scripts/seed_demo.py                       # só regera o demo.json
    python scripts/seed_demo.py --db sqlite:///demo.db   # e popula um banco novo
    python scripts/seed_demo.py --db sqlite:///demo.db --senha OutraSenha1

Não toca em bancos existentes: o --db precisa apontar para um arquivo novo.
Login do usuário demo: demo@fintrack.dev / DemoFinTrack1 (troque com --senha).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

SAIDA_JSON = RAIZ / "app" / "static" / "landing" / "demo.json"

ANO, MES = 2026, 11
EMAIL = "demo@fintrack.dev"

# categoria -> (limite mensal, [(dia, descrição, valor)])
CATEGORIAS: dict[str, tuple[int, list[tuple[int, str, str]]]] = {
    "Alimentação": (900, [
        (2,  "Mercado",             "142.30"),
        (6,  "Padaria e feira",     "98.40"),
        (9,  "Compra do mês",       "187.60"),
        (13, "Restaurante",         "76.90"),
        (17, "Mercado",             "112.50"),
        (21, "Hortifruti",          "64.00"),
        (24, "Jantar com a família", "100.00"),
    ]),
    "Moradia": (1800, [
        (5, "Aluguel",     "1200.00"),
        (5, "Condomínio",  "159.90"),
    ]),
    "Transporte": (400, [
        (3,  "Recarga do bilhete único", "120.00"),
        (18, "Combustível",              "172.80"),
    ]),
    "Lazer": (450, [
        (14, "Cinema e lanche", "150.40"),
        (20, "Show",            "171.00"),
    ]),
    "Roupas": (200, [(11, "Tênis", "349.90")]),
    "Saúde": (300, [(8, "Farmácia", "189.90")]),
    "Educação": (250, [(15, "Curso online", "110.00")]),
}

# O que se repete todo mês: (tipo, descrição, valor, dia, categoria). São lançamentos
# que já constam do mês acima, então entram como "já lançados em novembro": a tela de
# recorrentes mostra a lista sem duplicar valores. Só existem no banco, não no demo.json.
RECORRENCIAS: list[tuple[str, str, str, int, str | None]] = [
    ("gasto",   "Aluguel",      "1200.00", 5,  "Moradia"),
    ("gasto",   "Condomínio",   "159.90",  5,  "Moradia"),
    ("gasto",   "Curso online", "110.00",  15, "Educação"),
    ("receita", "Salário",      "5000.00", 5,  None),
]

RECEITAS: list[tuple[int, str, str]] = [
    (5,  "Salário",  "5000.00"),
    (19, "Freelance", "750.00"),
]


def cenario() -> dict:
    """O mês em dados puros: o que a landing precisa, calculado aqui e não à mão."""
    gastos = sorted(
        (
            {"dia": dia, "categoria": cat, "descricao": desc, "valor": float(valor)}
            for cat, (_, itens) in CATEGORIAS.items()
            for dia, desc, valor in itens
        ),
        key=lambda g: (g["dia"], g["categoria"]),
    )
    receitas = [{"dia": d, "descricao": desc, "valor": float(v)} for d, desc, v in RECEITAS]
    total_gastos = sum(Decimal(str(g["valor"])) for g in gastos)
    total_receitas = sum(Decimal(str(r["valor"])) for r in receitas)

    categorias = {}
    for cat, (limite, itens) in CATEGORIAS.items():
        acumulado = Decimal("0")
        cruza = {}
        for dia, _, valor in sorted(itens):
            acumulado += Decimal(valor)
            for nivel, fracao in (("aviso", Decimal("0.8")), ("critico", Decimal("1"))):
                if nivel not in cruza and acumulado >= Decimal(limite) * fracao:
                    cruza[nivel] = dia
        categorias[cat] = {
            "limite": limite,
            "total": float(acumulado),
            "percentual": round(float(acumulado / limite * 100), 1),
            "dia_aviso": cruza.get("aviso"),
            "dia_critico": cruza.get("critico"),
        }

    return {
        "ano": ANO,
        "mes": MES,
        "dias_no_mes": 30,
        "aviso": "Dados de demonstração: um mês fictício, calculado pelas regras reais do FinTrack.",
        "receitas": float(total_receitas),
        "gastos": float(total_gastos),
        "saldo": float(total_receitas - total_gastos),
        "transacoes": len(gastos),
        "lancamentos": gastos,
        "entradas": receitas,
        "categorias": categorias,
    }


def popular(db_url: str, senha: str) -> None:
    from app import create_app
    from app.extensions import db
    from app.models import Categoria, Perfil, Receita, Recorrencia, Usuario
    from app.services.auth_service import AuthService
    from app.services.gasto_service import GastoService

    caminho = db_url.removeprefix("sqlite:///")
    if db_url.startswith("sqlite:///") and caminho != ":memory:" and Path(caminho).exists():
        sys.exit(f"{caminho} já existe: use um arquivo novo (o seed não mexe em banco existente).")

    app = create_app({
        "SQLALCHEMY_DATABASE_URI": db_url,
        "SECRET_KEY": "seed-demo-chave-com-mais-de-32-bytes",
        "JWT_SECRET_KEY": "seed-demo-jwt-chave-com-mais-de-32-bytes",
        "RATELIMIT_ENABLED": False,
        "GROQ_API_KEY": "",
        "SENTRY_DSN": "",
    })
    with app.app_context():
        db.create_all()
        AuthService().registrar("Usuário Demo", EMAIL, senha)
        usuario = Usuario.query.filter_by(email=EMAIL).one()
        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first() or Perfil(usuario_id=usuario.id)
        perfil.onboarding_completo = True
        db.session.add(perfil)

        por_nome = {c.nome: c for c in Categoria.query.filter_by(usuario_id=usuario.id)}
        for nome, (limite, _) in CATEGORIAS.items():
            cat = por_nome.get(nome) or Categoria(usuario_id=usuario.id, nome=nome, icone="🏷️", cor="#10b981")
            cat.limite_mensal = limite
            db.session.add(cat)
        db.session.commit()

        for dia, desc, valor in RECEITAS:
            db.session.add(Receita(usuario_id=usuario.id, descricao=desc, valor=Decimal(valor),
                                   data=date(ANO, MES, dia)))
        db.session.commit()

        categorias = {c.nome: c.id for c in Categoria.query.filter_by(usuario_id=usuario.id)}
        servico = GastoService()
        lancamentos = sorted(
            (dia, cat, desc, valor)
            for cat, (_, itens) in CATEGORIAS.items() for dia, desc, valor in itens
        )
        for dia, cat, desc, valor in lancamentos:  # em ordem de data, como na vida real
            servico.criar(usuario.id, {
                "descricao": desc, "valor": valor,
                "data": date(ANO, MES, dia), "categoria_id": categorias[cat],
            })

        for tipo, desc, valor, dia, cat in RECORRENCIAS:
            db.session.add(Recorrencia(
                usuario_id=usuario.id, tipo=tipo, descricao=desc, valor=Decimal(valor), dia=dia,
                categoria_id=categorias[cat] if cat else None,
                inicio=date(ANO, MES, 1), ultima_geracao=date(ANO, MES, 1),
            ))
        db.session.commit()
    print(f"Banco demo criado em {db_url} ({EMAIL}).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", help="URL de um banco NOVO a popular (ex.: sqlite:///demo.db)")
    parser.add_argument("--senha", default="DemoFinTrack1", help="senha do usuário demo")
    args = parser.parse_args()

    dados = cenario()
    SAIDA_JSON.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_JSON.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Cenário gravado em {SAIDA_JSON.relative_to(RAIZ)}")
    if args.db:
        popular(args.db, args.senha)


if __name__ == "__main__":
    main()
