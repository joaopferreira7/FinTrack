"""
Serviço do Perfil financeiro.

Antes, a rota fazia o obter-ou-criar, o setattr campo a campo e o commit —
lógica de domínio dentro da camada HTTP, ao contrário de todos os outros
recursos. Aqui ela volta para o lugar certo.
"""
from __future__ import annotations

from app.repositories.perfil import PerfilRepository
from app.utils import utcnow


class PerfilService:

    def __init__(self):
        self._repo = PerfilRepository()

    def obter(self, usuario_id: int):
        return self._repo.obter_ou_criar(usuario_id)

    def atualizar(self, usuario_id: int, dados: dict):
        perfil = self._repo.obter_ou_criar(usuario_id)
        for campo, valor in dados.items():
            setattr(perfil, campo, valor)
        perfil.atualizado_em = utcnow()
        self._repo.commit()
        return perfil
