"""
Serviço de Gastos — orquestra lógica de negócio.

Recebe dados já validados pelos schemas, chama o repository,
aplica regras de domínio (ex: verificar limite) e retorna resultado.
"""
from __future__ import annotations

from decimal import Decimal

from app.constants import CAT_ALERTA_PCT_AVISO, CAT_ALERTA_PCT_CRITICO
from app.exceptions import NotFoundError
from app.extensions import db
from app.models import Alerta, Categoria, Gasto
from app.repositories.alerta import AlertaRepository
from app.repositories.categoria import CategoriaRepository
from app.repositories.gasto import GastoRepository
from app.services.paginacao import pagina
from app.utils import formatar_moeda, hoje_local

# Um alerta já emitido "cobre" o próprio nível e os mais brandos: depois do
# crítico, voltar para a faixa de aviso (ex: um gasto apagado) não gera aviso.
_NIVEIS_QUE_COBREM: dict[str, tuple[str, ...]] = {
    "aviso":   ("aviso", "critico"),
    "critico": ("critico",),
}


class GastoService:

    def __init__(self):
        self._gastos     = GastoRepository()
        self._categorias = CategoriaRepository()
        self._alertas    = AlertaRepository()

    def listar(self, usuario_id: int, **filtros) -> dict:
        """Lista gastos paginados com filtros opcionais."""
        from app.services.recorrencia_service import RecorrenciaService
        RecorrenciaService().materializar(usuario_id)
        return pagina(self._gastos.listar_por_periodo(usuario_id, **filtros))

    def obter(self, id: int, usuario_id: int) -> dict:
        return self._gastos.get_by_id_or_404(id, usuario_id).to_dict()

    def criar(self, usuario_id: int, dados: dict) -> dict:
        """Cria gasto, commita e dispara verificação de limite."""
        self._validar_categoria_pertence_ao_usuario(dados["categoria_id"], usuario_id)

        gasto = Gasto(
            usuario_id   = usuario_id,
            descricao    = dados["descricao"].strip(),
            valor        = Decimal(str(dados["valor"])),
            data         = dados.get("data") or hoje_local(),
            categoria_id = dados["categoria_id"],
        )
        db.session.add(gasto)
        db.session.commit()

        self.verificar_limite(gasto)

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

        # Valor, data ou categoria novos podem levar a categoria ao limite.
        self.verificar_limite(gasto)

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

    def verificar_limite(self, gasto: Gasto) -> None:
        """
        Gera alerta se o gasto aproximar ou ultrapassar o limite da categoria.

        Roda depois do commit do gasto, de propósito: um alerta é um efeito
        colateral informativo — se falhar, o gasto do usuário já está salvo.
        """
        if gasto.categoria:
            self.verificar_limite_da_categoria(gasto.categoria, gasto.data.month, gasto.data.year)

    def verificar_limite_da_categoria(self, cat: Categoria, mes: int, ano: int) -> None:
        """Gera o alerta do mês se o consumo da categoria pedir um ainda não emitido."""
        if not cat.limite_mensal or float(cat.limite_mensal) <= 0:
            return

        total  = float(self._gastos.total_por_categoria_no_periodo(
            cat.usuario_id, cat.id, mes, ano
        ))
        limite = float(cat.limite_mensal)
        pct    = (total / limite) * 100

        aviso = self._montar_alerta(cat, total, limite, pct)
        if aviso is None:
            return

        mensagem, tipo = aviso

        # Um alerta por (categoria, mês, nível, limite): já avisado neste nível —
        # ou num mais grave — não avisa de novo a cada lançamento. Mudar o
        # limite recomeça a contagem.
        if self._alertas.existe_para_periodo(
            cat.usuario_id, cat.id, mes, ano, _NIVEIS_QUE_COBREM[tipo], cat.limite_mensal
        ):
            return

        db.session.add(Alerta(
            usuario_id=cat.usuario_id, mensagem=mensagem, tipo=tipo,
            categoria_id=cat.id, mes=mes, ano=ano, limite=cat.limite_mensal,
        ))
        db.session.commit()

    @staticmethod
    def _montar_alerta(cat, total: float, limite: float, pct: float) -> tuple[str, str] | None:
        """Mensagem e severidade do alerta, ou None se o consumo ainda é normal."""
        if pct >= CAT_ALERTA_PCT_CRITICO:
            return (
                f"{cat.icone} Limite ESTOURADO em {cat.nome}! "
                f"{formatar_moeda(total)} de {formatar_moeda(limite)} ({pct:.0f}%)",
                "critico",
            )
        if pct >= CAT_ALERTA_PCT_AVISO:
            return (
                f"{cat.icone} {pct:.0f}% do limite de {cat.nome} utilizado. "
                f"{formatar_moeda(total)} / {formatar_moeda(limite)}",
                "aviso",
            )
        return None
