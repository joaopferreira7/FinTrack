"""Repository de Alertas."""
from __future__ import annotations

from app.constants import ALERTAS_LISTA_LIMITE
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

    def contar_nao_lidos(self, usuario_id: int) -> int:
        return Alerta.query.filter_by(usuario_id=usuario_id, lido=False).count()

    def remover_lidos(self, usuario_id: int) -> int:
        """Remove os alertas já lidos. Retorna quantos foram removidos."""
        from app.extensions import db
        removidos = Alerta.query.filter_by(usuario_id=usuario_id, lido=True).delete()
        db.session.commit()
        return removidos
