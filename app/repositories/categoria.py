"""Repository de Categorias."""
from __future__ import annotations

from app.models import Categoria
from app.repositories.base import BaseRepository


class CategoriaRepository(BaseRepository[Categoria]):

    def __init__(self):
        super().__init__(Categoria)

    def listar(self, usuario_id: int) -> list[Categoria]:
        return (
            Categoria.query
            .filter_by(usuario_id=usuario_id)
            .order_by(Categoria.nome)
            .all()
        )

    def buscar_por_nome(self, usuario_id: int, nome: str) -> Categoria | None:
        return Categoria.query.filter_by(
            usuario_id=usuario_id,
            nome=nome.strip(),
        ).first()
