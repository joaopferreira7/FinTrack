"""Serviço de Receitas — entradas de dinheiro do usuário."""
from __future__ import annotations

from decimal import Decimal

from app.extensions import db
from app.models import Receita
from app.repositories.receita import ReceitaRepository
from app.services.paginacao import pagina
from app.utils import hoje_local


class ReceitaService:

    def __init__(self):
        self._receitas = ReceitaRepository()

    def listar(self, usuario_id: int, **filtros) -> dict:
        from app.services.recorrencia_service import RecorrenciaService
        RecorrenciaService().materializar(usuario_id)
        return pagina(self._receitas.listar_por_periodo(usuario_id, **filtros))

    def obter(self, id: int, usuario_id: int) -> dict:
        return self._receitas.get_by_id_or_404(id, usuario_id).to_dict()

    def criar(self, usuario_id: int, dados: dict) -> dict:
        receita = Receita(
            usuario_id = usuario_id,
            descricao  = dados["descricao"].strip(),
            valor      = Decimal(str(dados["valor"])),
            data       = dados.get("data") or hoje_local(),
        )
        return self._receitas.save(receita).to_dict()

    def atualizar(self, id: int, usuario_id: int, dados: dict) -> dict:
        receita = self._receitas.get_by_id_or_404(id, usuario_id)
        if "descricao" in dados: receita.descricao = dados["descricao"].strip()
        if "valor"     in dados: receita.valor     = Decimal(str(dados["valor"]))
        if "data"      in dados: receita.data      = dados["data"]
        db.session.commit()
        return receita.to_dict()

    def deletar(self, id: int, usuario_id: int) -> None:
        self._receitas.delete(self._receitas.get_by_id_or_404(id, usuario_id))
