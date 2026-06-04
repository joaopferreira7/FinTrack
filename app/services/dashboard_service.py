"""
Serviço de Dashboard — agrega e calcula indicadores financeiros.

Toda a lógica de cálculo vive aqui, não nas rotas.
Consultas pesadas são delegadas ao GastoRepository (que usa GROUP BY no SQL).
"""
from __future__ import annotations
from datetime import datetime
from sqlalchemy import func
from app.extensions import db
from app.models import Gasto, Alerta
from app.repositories.gasto import GastoRepository


class DashboardService:

    def __init__(self):
        self._gastos = GastoRepository()

    def resumo_mensal(self, usuario_id: int, mes: int, ano: int) -> dict:
        """Calcula todos os indicadores do dashboard em queries eficientes."""

        # Total e quantidade — uma query só
        agg = (
            db.session.query(
                func.sum(Gasto.valor).label("total"),
                func.count(Gasto.id).label("qtd"),
            )
            .filter(
                Gasto.usuario_id == usuario_id,
                db.extract("month", Gasto.data) == mes,
                db.extract("year",  Gasto.data) == ano,
            )
            .first()
        )
        total_mes = float(agg.total or 0)
        qtd       = agg.qtd or 0

        # Resumo por categoria (GROUP BY no banco)
        por_categoria = self._gastos.resumo_por_categoria(usuario_id, mes, ano)

        # Evolução diária para o gráfico de linha
        por_dia = self._gastos.evolucao_diaria(usuario_id, mes, ano)

        # Alertas não lidos
        alertas_pendentes = (
            Alerta.query
            .filter_by(usuario_id=usuario_id, lido=False)
            .count()
        )

        return {
            "mes":               mes,
            "ano":               ano,
            "total_mes":         total_mes,
            "quantidade_gastos": qtd,
            "por_categoria":     por_categoria,
            "por_dia":           por_dia,
            "alertas_pendentes": alertas_pendentes,
        }

    def listar_alertas(self, usuario_id: int) -> list[dict]:
        alertas = (
            Alerta.query
            .filter_by(usuario_id=usuario_id)
            .order_by(Alerta.criado_em.desc())
            .limit(50)
            .all()
        )
        return [a.to_dict() for a in alertas]

    def marcar_lido(self, alerta_id: int, usuario_id: int) -> None:
        from app.exceptions import NotFoundError
        alerta = Alerta.query.filter_by(id=alerta_id, usuario_id=usuario_id).first()
        if not alerta:
            raise NotFoundError("Alerta não encontrado.")
        alerta.lido = True
        db.session.commit()

    def limpar_lidos(self, usuario_id: int) -> int:
        """Remove alertas lidos. Retorna quantos foram removidos."""
        deletados = (
            Alerta.query
            .filter_by(usuario_id=usuario_id, lido=True)
            .delete()
        )
        db.session.commit()
        return deletados
