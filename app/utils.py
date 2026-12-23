"""Utilitários pequenos e compartilhados entre módulos."""
from calendar import monthrange
from datetime import UTC, date, datetime

from sqlalchemy import func

from app.constants import FUSO_DO_NEGOCIO


def _relogio() -> datetime:
    """O instante atual. Único ponto que lê o relógio: os testes fixam o tempo aqui."""
    return datetime.now(UTC)


def utcnow() -> datetime:
    """Agora em UTC, naive (sem tzinfo) — mesma convenção usada em todas as colunas DateTime."""
    return _relogio().replace(tzinfo=None)


def hoje_local() -> date:
    """
    O dia de hoje para o usuário (FUSO_DO_NEGOCIO).

    Datas de lançamento, recorrências e o "mês atual" são datas de calendário:
    usar o dia em UTC adiantava tudo em um dia depois das 21h no Brasil.
    """
    return _relogio().astimezone(FUSO_DO_NEGOCIO).date()


def iso_utc(momento: datetime) -> str:
    """
    Coluna DateTime (UTC naive) → ISO 8601 com o offset.

    Sem o offset o navegador lê o horário como local e mostra 3h a mais.
    """
    return momento.replace(tzinfo=UTC).isoformat()


def formatar_moeda(valor) -> str:
    """`R$ 1.234,56` — o formato brasileiro, sem depender do locale do servidor."""
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def intervalo_mes(mes: int, ano: int, ate_dia: int | None = None) -> tuple[date, date]:
    """
    Primeiro e último dia do mês, inclusivos. Com `ate_dia`, o fim é esse dia
    (ou o último do mês, se ele for mais curto).

    Por que existe: as consultas filtravam com `extract('month', data) == mes`,
    o que aplica uma função sobre a coluna e impede o banco de usar o índice
    idx_gasto_usuario_data — toda agregação virava varredura da tabela. Com um
    intervalo de datas (`data BETWEEN inicio AND fim`) o índice volta a ser
    usado, e o resultado é idêntico.
    """
    ultimo = monthrange(ano, mes)[1]
    return date(ano, mes, 1), date(ano, mes, min(ate_dia or ultimo, ultimo))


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

