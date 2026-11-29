"""Utilitários pequenos e compartilhados entre módulos."""
from calendar import monthrange
from datetime import UTC, date, datetime

from sqlalchemy import func


def utcnow() -> datetime:
    """Agora em UTC, naive (sem tzinfo) — mesma convenção usada em todas as colunas DateTime."""
    return datetime.now(UTC).replace(tzinfo=None)


def formatar_moeda(valor) -> str:
    """`R$ 1.234,56` — o formato brasileiro, sem depender do locale do servidor."""
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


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


def contem_texto(coluna, texto: str):
    """
    Filtro "coluna contém texto", sem diferenciar maiúsculas.

    Os curingas do LIKE (`%`, `_`) e a própria barra de escape digitados pelo
    usuário viram literais: buscar "50%" acha "desconto 50%", e não tudo que
    tenha "50". lower() dos dois lados em vez de ILIKE para funcionar igual
    no SQLite (ver extensions._sqlite_como_postgres).
    """
    esc = "\\"
    escapado = (
        texto.lower()
        .replace(esc, esc + esc)
        .replace("%", esc + "%")
        .replace("_", esc + "_")
    )
    return func.lower(coluna).like(f"%{escapado}%", escape=esc)

