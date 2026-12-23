"""
Serviço de Dashboard — agrega e calcula indicadores financeiros.

Toda a lógica de cálculo vive aqui, não nas rotas.
Consultas pesadas são delegadas aos repositories (que usam GROUP BY no SQL).
"""
from __future__ import annotations

from calendar import monthrange

from app.exceptions import NotFoundError
from app.repositories.alerta import AlertaRepository
from app.repositories.gasto import GastoRepository
from app.repositories.receita import ReceitaRepository
from app.utils import hoje_local


def mes_anterior(mes: int, ano: int) -> tuple[int, int]:
    return (12, ano - 1) if mes == 1 else (mes - 1, ano)


def dia_de_corte(mes: int, ano: int) -> int | None:
    """
    Até que dia comparar com o mês anterior.

    Só o mês em andamento tem corte (hoje): comparar seis dias com um mês
    inteiro mostrava "▼ 80%" para quem gastava o mesmo de sempre.
    """
    hoje = hoje_local()
    if (mes, ano) != (hoje.month, hoje.year) or hoje.day == monthrange(ano, mes)[1]:
        return None
    return hoje.day


def variacao_pct(atual: float, anterior: float) -> float | None:
    """Variação percentual; None quando não há base de comparação (mês anterior zerado)."""
    if not anterior:
        return None
    return round((atual - anterior) / anterior * 100, 1)


class DashboardService:

    def __init__(self):
        self._gastos  = GastoRepository()
        self._alertas = AlertaRepository()
        self._receitas = ReceitaRepository()

    def _totais(self, usuario_id: int, mes: int, ano: int, ate_dia: int | None = None) -> dict:
        gastos, qtd = self._gastos.total_e_quantidade(usuario_id, mes, ano, ate_dia)
        receitas = self._receitas.total_no_periodo(usuario_id, mes, ano, ate_dia)
        return {
            "mes": mes, "ano": ano,
            "total_mes": gastos, "quantidade_gastos": qtd,
            "receitas_mes": receitas, "saldo": round(receitas - gastos, 2),
        }

    def resumo_mensal(self, usuario_id: int, mes: int, ano: int) -> dict:
        """Calcula todos os indicadores do dashboard em queries eficientes."""
        # O dashboard é a primeira tela: lança aqui as recorrências pendentes.
        from app.services.recorrencia_service import RecorrenciaService
        RecorrenciaService().materializar(usuario_id)

        atual    = self._totais(usuario_id, mes, ano)
        anterior = self._totais(usuario_id, *mes_anterior(mes, ano))
        anterior.pop("quantidade_gastos")

        # A variação compara períodos do mesmo tamanho; os totais exibidos são os do mês.
        corte = dia_de_corte(mes, ano)
        base_atual, base_anterior = atual, anterior
        if corte:
            base_atual    = self._totais(usuario_id, mes, ano, corte)
            base_anterior = self._totais(usuario_id, *mes_anterior(mes, ano), corte)

        return {
            **atual,
            "mes_anterior":      anterior,
            "variacao_pct": {
                "gastos":   variacao_pct(base_atual["total_mes"], base_anterior["total_mes"]),
                "receitas": variacao_pct(base_atual["receitas_mes"], base_anterior["receitas_mes"]),
            },
            "comparacao_ate_dia": corte,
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
