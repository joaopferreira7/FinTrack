"""
Serviço de Dashboard — agrega e calcula indicadores financeiros.

Toda a lógica de cálculo vive aqui, não nas rotas.
Consultas pesadas são delegadas aos repositories (que usam GROUP BY no SQL).
"""
from __future__ import annotations

from app.exceptions import NotFoundError
from app.repositories.alerta import AlertaRepository
from app.repositories.gasto import GastoRepository


class DashboardService:

    def __init__(self):
        self._gastos  = GastoRepository()
        self._alertas = AlertaRepository()

    def resumo_mensal(self, usuario_id: int, mes: int, ano: int) -> dict:
        """Calcula todos os indicadores do dashboard em queries eficientes."""
        total_mes, qtd = self._gastos.total_e_quantidade(usuario_id, mes, ano)

        return {
            "mes":               mes,
            "ano":               ano,
            "total_mes":         total_mes,
            "quantidade_gastos": qtd,
            # GROUP BY no banco — nunca carrega os gastos em memória
            "por_categoria":     self._gastos.resumo_por_categoria(usuario_id, mes, ano),
            "por_dia":           self._gastos.evolucao_diaria(usuario_id, mes, ano),
            "alertas_pendentes": self._alertas.contar_nao_lidos(usuario_id),
        }

    def listar_alertas(self, usuario_id: int) -> list[dict]:
        return [a.to_dict() for a in self._alertas.listar_recentes(usuario_id)]

    def marcar_lido(self, alerta_id: int, usuario_id: int) -> None:
        alerta = self._alertas.get_by_id(alerta_id, usuario_id)
        if not alerta:
            raise NotFoundError("Alerta não encontrado.")
        alerta.lido = True
        self._alertas.commit()

    def limpar_lidos(self, usuario_id: int) -> int:
        """Remove alertas lidos. Retorna quantos foram removidos."""
        return self._alertas.remover_lidos(usuario_id)
