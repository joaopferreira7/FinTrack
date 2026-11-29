"""Repository de Perfis."""
from __future__ import annotations

from app.models import Perfil
from app.repositories.base import BaseRepository


class PerfilRepository(BaseRepository[Perfil]):

    def __init__(self):
        super().__init__(Perfil)

    def buscar_por_usuario(self, usuario_id: int) -> Perfil | None:
        return Perfil.query.filter_by(usuario_id=usuario_id).first()

    def obter_ou_criar(self, usuario_id: int) -> Perfil:
        """
        O perfil é criado junto com o usuário no registro, mas contas antigas
        podem não ter um — daí o fallback, que mantém a rota GET sempre 200.
        """
        perfil = self.buscar_por_usuario(usuario_id)
        if perfil is None:
            perfil = self.save(Perfil(usuario_id=usuario_id))
        return perfil
