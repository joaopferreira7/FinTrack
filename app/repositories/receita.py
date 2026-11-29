"""Repository de Receitas."""
from __future__ import annotations

from sqlalchemy import func

from app.extensions import db
from app.models import Receita
from app.repositories.base import BaseRepository
from app.utils import contem_texto, intervalo_mes


class ReceitaRepository(BaseRepository[Receita]):

    def __init__(self):
        super().__init__(Receita)

    def _query_filtrada(self, usuario_id: int, mes: int | None, ano: int | None, q: str | None):
        query = Receita.query.filter_by(usuario_id=usuario_id)
        if mes and ano:
            inicio, fim = intervalo_mes(mes, ano)
            query = query.filter(Receita.data >= inicio, Receita.data <= fim)
        elif ano:
            query = query.filter(db.extract("year", Receita.data) == ano)
        elif mes:
            query = query.filter(db.extract("month", Receita.data) == mes)
        if q:
            query = query.filter(contem_texto(Receita.descricao, q))
        return query.order_by(Receita.data.desc(), Receita.criado_em.desc())

    def listar_por_periodo(self, usuario_id: int, mes=None, ano=None, q=None, page=1, per_page=20):
        return self._query_filtrada(usuario_id, mes, ano, q).paginate(
            page=page, per_page=per_page, error_out=False
        )

    def todas_filtradas(self, usuario_id: int, mes=None, ano=None, q=None) -> list[Receita]:
        """Sem paginação — para exportação."""
        return self._query_filtrada(usuario_id, mes, ano, q).all()

    def total_no_periodo(self, usuario_id: int, mes: int, ano: int) -> float:
        inicio, fim = intervalo_mes(mes, ano)
        total = (
            db.session.query(func.sum(Receita.valor))
            .filter(Receita.usuario_id == usuario_id, Receita.data >= inicio, Receita.data <= fim)
            .scalar()
        )
        return float(total or 0)
