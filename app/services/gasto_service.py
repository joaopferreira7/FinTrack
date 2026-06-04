"""
Serviço de Gastos — orquestra lógica de negócio.

Recebe dados já validados pelos schemas, chama o repository,
aplica regras de domínio (ex: verificar limite) e retorna resultado.
"""
from __future__ import annotations
from datetime import datetime, date
from decimal import Decimal
from app.extensions import db
from app.models import Gasto, Alerta
from app.repositories.gasto import GastoRepository
from app.repositories.categoria import CategoriaRepository
from app.exceptions import NotFoundError, ValidationError
from app.constants import CAT_ALERTA_PCT_AVISO, CAT_ALERTA_PCT_CRITICO


class GastoService:

    def __init__(self):
        self._gastos    = GastoRepository()
        self._categorias = CategoriaRepository()

    def listar(self, usuario_id: int, **filtros) -> dict:
        """Lista gastos paginados com filtros opcionais."""
        paginacao = self._gastos.listar_por_periodo(usuario_id, **filtros)
        return {
            "data": [g.to_dict() for g in paginacao.items],
            "meta": {
                "page":     paginacao.page,
                "per_page": paginacao.per_page,
                "total":    paginacao.total,
                "pages":    paginacao.pages,
            },
        }

    def obter(self, id: int, usuario_id: int) -> dict:
        return self._gastos.get_by_id_or_404(id, usuario_id).to_dict()

    def criar(self, usuario_id: int, dados: dict) -> dict:
        """Cria gasto, commita e dispara verificação de limite."""
        self._validar_categoria_pertence_ao_usuario(dados["categoria_id"], usuario_id)

        gasto = Gasto(
            usuario_id   = usuario_id,
            descricao    = dados["descricao"].strip(),
            valor        = Decimal(str(dados["valor"])),
            data         = dados.get("data") or datetime.utcnow().date(),
            categoria_id = dados["categoria_id"],
        )
        db.session.add(gasto)
        db.session.commit()
        db.session.refresh(gasto)

        self._verificar_limite(gasto)

        return gasto.to_dict()

    def atualizar(self, id: int, usuario_id: int, dados: dict) -> dict:
        """Atualização parcial — altera apenas os campos presentes."""
        gasto = self._gastos.get_by_id_or_404(id, usuario_id)

        if "descricao"    in dados: gasto.descricao    = dados["descricao"].strip()
        if "valor"        in dados: gasto.valor        = Decimal(str(dados["valor"]))
        if "data"         in dados: gasto.data         = dados["data"]
        if "categoria_id" in dados:
            self._validar_categoria_pertence_ao_usuario(dados["categoria_id"], usuario_id)
            gasto.categoria_id = dados["categoria_id"]

        db.session.commit()
        db.session.refresh(gasto)
        return gasto.to_dict()

    def deletar(self, id: int, usuario_id: int) -> None:
        gasto = self._gastos.get_by_id_or_404(id, usuario_id)
        db.session.delete(gasto)
        db.session.commit()

    # ── helpers privados ──────────────────────────────────

    def _validar_categoria_pertence_ao_usuario(self, categoria_id: int, usuario_id: int) -> None:
        cat = self._categorias.get_by_id(categoria_id, usuario_id)
        if not cat:
            raise NotFoundError(f"Categoria {categoria_id} não encontrada.")

    def _verificar_limite(self, gasto: Gasto) -> None:
        """Gera alerta se o gasto ultrapassar o limite mensal da categoria."""
        cat = gasto.categoria
        if not cat or not cat.limite_mensal or float(cat.limite_mensal) <= 0:
            return

        total = float(self._gastos.total_por_categoria_no_periodo(
            gasto.usuario_id, cat.id, gasto.data.month, gasto.data.year
        ))
        limite = float(cat.limite_mensal)
        pct    = (total / limite) * 100

        if pct >= CAT_ALERTA_PCT_CRITICO:
            msg  = (f"{cat.icone} Limite ESTOURADO em {cat.nome}! "
                    f"R${total:.2f} de R${limite:.2f} ({pct:.0f}%)")
            tipo = "critico"
        elif pct >= CAT_ALERTA_PCT_AVISO:
            msg  = (f"{cat.icone} {pct:.0f}% do limite de {cat.nome} utilizado. "
                    f"R${total:.2f} / R${limite:.2f}")
            tipo = "aviso"
        else:
            return

        alerta = Alerta(usuario_id=gasto.usuario_id, mensagem=msg, tipo=tipo)
        db.session.add(alerta)
        db.session.commit()
