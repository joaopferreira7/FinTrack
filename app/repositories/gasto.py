"""
Repository de Gastos — todas as queries de Gasto em um lugar só.

Benefício: se a query precisar mudar (ex: índice diferente no PostgreSQL,
nova coluna de partição), altera-se aqui e todos os serviços se beneficiam.
"""
from __future__ import annotations
from datetime import date
from decimal import Decimal
from sqlalchemy import func
from sqlalchemy.orm import joinedload
from app.extensions import db
from app.models import Gasto
from app.repositories.base import BaseRepository


class GastoRepository(BaseRepository[Gasto]):

    def __init__(self):
        super().__init__(Gasto)

    def listar_por_periodo(
        self,
        usuario_id: int,
        mes: int | None = None,
        ano: int | None = None,
        categoria_id: int | None = None,
        page: int = 1,
        per_page: int = 20,
    ):
        """
        Lista gastos com filtros opcionais e paginação.
        Usa joinedload para evitar N+1 queries ao acessar gasto.categoria.
        """
        query = (
            Gasto.query
            .filter_by(usuario_id=usuario_id)
            .options(joinedload(Gasto.categoria))  # evita N+1
        )

        if mes:
            query = query.filter(db.extract("month", Gasto.data) == mes)
        if ano:
            query = query.filter(db.extract("year",  Gasto.data) == ano)
        if categoria_id:
            query = query.filter_by(categoria_id=categoria_id)

        query = query.order_by(Gasto.data.desc(), Gasto.criado_em.desc())
        return query.paginate(page=page, per_page=per_page, error_out=False)

    def total_por_categoria_no_periodo(
        self,
        usuario_id: int,
        categoria_id: int,
        mes: int,
        ano: int,
    ) -> Decimal:
        """Soma dos valores de uma categoria num período — feita no banco, não no Python."""
        result = (
            db.session.query(func.sum(Gasto.valor))
            .filter(
                Gasto.usuario_id   == usuario_id,
                Gasto.categoria_id == categoria_id,
                db.extract("month", Gasto.data) == mes,
                db.extract("year",  Gasto.data) == ano,
            )
            .scalar()
        )
        return result or Decimal("0")

    def resumo_por_categoria(self, usuario_id: int, mes: int, ano: int) -> list[dict]:
        """
        Agrega total gasto por categoria num período — uma única query SQL com GROUP BY.
        Muito mais eficiente que carregar todos os gastos e somar no Python.
        """
        from app.models import Categoria
        rows = (
            db.session.query(
                Categoria.id,
                Categoria.nome,
                Categoria.icone,
                Categoria.cor,
                Categoria.limite_mensal,
                func.sum(Gasto.valor).label("total"),
                func.count(Gasto.id).label("qtd"),
            )
            .join(Gasto, Gasto.categoria_id == Categoria.id)
            .filter(
                Gasto.usuario_id == usuario_id,
                db.extract("month", Gasto.data) == mes,
                db.extract("year",  Gasto.data) == ano,
            )
            .group_by(Categoria.id)
            .order_by(func.sum(Gasto.valor).desc())
            .all()
        )
        return [
            {
                "categoria": {"id": r.id, "nome": r.nome, "icone": r.icone,
                               "cor": r.cor, "limite_mensal": float(r.limite_mensal or 0)},
                "total":          float(r.total),
                "qtd":            r.qtd,
                "limite_mensal":  float(r.limite_mensal or 0),
                "uso_limite_pct": (
                    round(float(r.total) / float(r.limite_mensal) * 100, 1)
                    if r.limite_mensal and float(r.limite_mensal) > 0 else 0
                ),
            }
            for r in rows
        ]

    def evolucao_diaria(self, usuario_id: int, mes: int, ano: int) -> list[dict]:
        """Total de gastos por dia no período — para o gráfico de linha."""
        rows = (
            db.session.query(
                Gasto.data,
                func.sum(Gasto.valor).label("total"),
            )
            .filter(
                Gasto.usuario_id == usuario_id,
                db.extract("month", Gasto.data) == mes,
                db.extract("year",  Gasto.data) == ano,
            )
            .group_by(Gasto.data)
            .order_by(Gasto.data)
            .all()
        )
        return [{"data": r.data.isoformat(), "total": float(r.total)} for r in rows]
