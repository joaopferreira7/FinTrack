"""Utilitários pequenos e compartilhados entre módulos."""
from calendar import monthrange
from datetime import UTC, date, datetime


def utcnow() -> datetime:
    """Agora em UTC, naive (sem tzinfo) — mesma convenção usada em todas as colunas DateTime."""
    return datetime.now(UTC).replace(tzinfo=None)


def intervalo_mes(mes: int, ano: int) -> tuple[date, date]:
    """
    Primeiro e último dia do mês, inclusivos.

    Por que existe: as consultas filtravam com `extract('month', data) == mes`,
    o que aplica uma função sobre a coluna e impede o banco de usar o índice
    idx_gasto_usuario_data — toda agregação virava varredura da tabela. Com um
    intervalo de datas (`data BETWEEN inicio AND fim`) o índice volta a ser
    usado, e o resultado é idêntico.
    """
    return date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])
