"""Repository de Alertas."""
from __future__ import annotations

from decimal import Decimal

from app.constants import ALERTAS_LISTA_LIMITE
from app.extensions import db
from app.models import Alerta
from app.repositories.base import BaseRepository


class AlertaRepository(BaseRepository[Alerta]):

    def __init__(self):
        super().__init__(Alerta)

    def listar_recentes(self, usuario_id: int, limite: int = ALERTAS_LISTA_LIMITE) -> list[Alerta]:
        return (
            Alerta.query
            .filter_by(usuario_id=usuario_id)
            .order_by(Alerta.criado_em.desc())
            .limit(limite)
            .all()
        )

    def existe_para_periodo(
        self, usuario_id: int, categoria_id: int, mes: int, ano: int,
        tipos: tuple[str, ...], limite: Decimal,
    ) -> bool:
        """
        Já existe alerta de algum destes níveis para a categoria no mês, com este limite?

        Alertas sem limite gravado (anteriores à coluna) contam para qualquer
        limite, para não se repetirem no próximo gasto.
        """
        return db.session.query(
            Alerta.query.filter(
                Alerta.usuario_id   == usuario_id,
                Alerta.categoria_id == categoria_id,
                Alerta.mes          == mes,
                Alerta.ano          == ano,
                Alerta.tipo.in_(tipos),
                db.or_(Alerta.limite == limite, Alerta.limite.is_(None)),
            ).exists()
        ).scalar()

    def contar_nao_lidos(self, usuario_id: int) -> int:
        return Alerta.query.filter_by(usuario_id=usuario_id, lido=False).count()

    def remover_lidos(self, usuario_id: int) -> int:
        """Remove os alertas já lidos. Retorna quantos foram removidos."""
        removidos = Alerta.query.filter_by(usuario_id=usuario_id, lido=True).delete()
        db.session.commit()
        return removidos
