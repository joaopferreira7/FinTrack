"""
Repository base — abstração genérica de acesso ao banco.

Centraliza operações CRUD comuns para evitar duplicação nas classes filhas.
O parâmetro `usuario_id` em todos os métodos garante isolamento multi-tenant:
nenhum dado de um usuário vaza para outro.
"""
from __future__ import annotations

from app.exceptions import NotFoundError
from app.extensions import db


class BaseRepository[T: db.Model]:
    """CRUD genérico para um model SQLAlchemy."""

    def __init__(self, model: type[T]):
        self._model = model

    def get_by_id(self, id: int, usuario_id: int) -> T | None:
        return self._model.query.filter_by(id=id, usuario_id=usuario_id).first()

    def get_by_id_or_404(self, id: int, usuario_id: int) -> T:
        obj = self.get_by_id(id, usuario_id)
        if not obj:
            raise NotFoundError(f"{self._model.__name__} {id} não encontrado.")
        return obj

    def list_all(self, usuario_id: int) -> list[T]:
        return self._model.query.filter_by(usuario_id=usuario_id).all()

    def save(self, obj: T) -> T:
        db.session.add(obj)
        db.session.commit()
        return obj

    def delete(self, obj: T) -> None:
        db.session.delete(obj)
        db.session.commit()

    def commit(self) -> None:
        db.session.commit()
