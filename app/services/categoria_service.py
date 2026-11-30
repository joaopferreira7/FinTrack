"""Serviço de Categorias."""
from __future__ import annotations

from app.exceptions import ConflictError
from app.models import Categoria
from app.repositories.categoria import CategoriaRepository
from app.services.gasto_service import GastoService
from app.utils import hoje_local


class CategoriaService:

    def __init__(self):
        self._repo = CategoriaRepository()

    def listar(self, usuario_id: int) -> list[dict]:
        return [c.to_dict() for c in self._repo.listar(usuario_id)]

    def obter(self, id: int, usuario_id: int) -> dict:
        return self._repo.get_by_id_or_404(id, usuario_id).to_dict()

    def criar(self, usuario_id: int, dados: dict) -> dict:
        nome = dados["nome"].strip()
        if self._repo.buscar_por_nome(usuario_id, nome):
            raise ConflictError(f"Categoria '{nome}' já existe.")

        cat = Categoria(
            usuario_id    = usuario_id,
            nome          = nome,
            icone         = dados.get("icone", "📦"),
            cor           = dados.get("cor", "#6b7280"),
            limite_mensal = dados.get("limite_mensal", 0),
        )
        self._repo.save(cat)
        return cat.to_dict()

    def atualizar(self, id: int, usuario_id: int, dados: dict) -> dict:
        cat = self._repo.get_by_id_or_404(id, usuario_id)
        limite_anterior = float(cat.limite_mensal or 0)

        if "nome" in dados:
            novo_nome   = dados["nome"].strip()
            conflito    = self._repo.buscar_por_nome(usuario_id, novo_nome)
            if conflito and conflito.id != id:
                raise ConflictError(f"Já existe uma categoria chamada '{novo_nome}'.")
            cat.nome = novo_nome

        if "icone"         in dados: cat.icone         = dados["icone"]
        if "cor"           in dados: cat.cor           = dados["cor"]
        if "limite_mensal" in dados: cat.limite_mensal = dados["limite_mensal"]

        self._repo.commit()

        # Um limite menor pode já estar estourado pelo que se gastou neste mês.
        if float(cat.limite_mensal or 0) != limite_anterior:
            hoje = hoje_local()
            GastoService().verificar_limite_da_categoria(cat, hoje.month, hoje.year)

        return cat.to_dict()

    def deletar(self, id: int, usuario_id: int) -> None:
        cat = self._repo.get_by_id_or_404(id, usuario_id)
        self._repo.delete(cat)
