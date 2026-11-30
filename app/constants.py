"""
Constantes da aplicação.

Centraliza todos os "magic numbers" e strings repetidas.
Mudanças de limite, tamanho ou regra de negócio acontecem em um único lugar.
"""
from zoneinfo import ZoneInfo

# ── Fuso horário ──────────────────────────────────────────
# Define o que é "hoje" (data de lançamento, recorrências, mês atual). O app é
# em reais e pt-BR; os instantes continuam guardados em UTC.
FUSO_DO_NEGOCIO: ZoneInfo = ZoneInfo("America/Sao_Paulo")

# ── Gasto ─────────────────────────────────────────────────
GASTO_DESC_MIN: int     = 1
GASTO_DESC_MAX: int     = 200
GASTO_VALOR_MAX: float  = 1_000_000.0
GASTO_ANO_MIN: int      = 2000
GASTO_LISTA_LIMITE: int = 500   # máximo de registros retornados por listagem

# ── Categoria ─────────────────────────────────────────────
CAT_NOME_MAX: int        = 50
CAT_ICONE_MAX: int       = 10    # caracteres — tamanho da coluna
CAT_ICONE_MAX_BYTES: int = 16    # um emoji composto, não uma fileira deles
CAT_LIMITE_MAX: float    = 1_000_000.0
CAT_ALERTA_PCT_AVISO: int   = 80    # % do limite que gera alerta de aviso
CAT_ALERTA_PCT_CRITICO: int = 100   # % do limite que gera alerta crítico

# ── Usuário ───────────────────────────────────────────────
USER_NOME_MAX: int  = 100
USER_EMAIL_MAX: int = 254
USER_SENHA_MIN: int = 8
USER_SENHA_MAX: int = 128

# ── IA / Chat ─────────────────────────────────────────────
IA_MSG_MAX_LEN: int   = 1000   # caracteres por mensagem do usuário
IA_HIST_MAX: int      = 10     # turnos de histórico enviados ao modelo
# Tetos de max_tokens. Os modelos atuais do Groq "raciocinam" antes de
# responder, e o raciocínio conta no teto: com 800 o JSON dos limites às vezes
# vinha vazio (finish_reason=length). É só um teto — paga-se o que é gerado.
IA_TOKENS_ANALISE: int = 3000
IA_TOKENS_DICA: int   = 1000
IA_TOKENS_CHAT: int   = 2000
IA_TOKENS_LIMITES: int = 3000

# ── Perfil ────────────────────────────────────────────────
SALARIO_MAX: float = 500_000.0

OBJETIVOS_VALIDOS: frozenset[str]  = frozenset({"economizar", "dividas", "investir", "controlar"})
SITUACOES_VALIDAS: frozenset[str]  = frozenset({"individual", "casal", "familia"})

# ── Alertas ───────────────────────────────────────────────
ALERTAS_LISTA_LIMITE: int = 50

# ── API ───────────────────────────────────────────────────
API_DEFAULT_PAGE_SIZE: int = 20
API_MAX_PAGE_SIZE: int     = 100

# ── Regex ─────────────────────────────────────────────────
HEX_COLOR_PATTERN: str = r"^#[0-9A-Fa-f]{6}$"

# ── Categorias padrão (seed por novo usuário) ─────────────
DEFAULT_CATEGORIES: list[dict] = [
    {"nome": "Alimentação", "icone": "🍔", "cor": "#f59e0b", "limite_mensal": 0},
    {"nome": "Transporte",  "icone": "🚗", "cor": "#3b82f6", "limite_mensal": 0},
    {"nome": "Lazer",       "icone": "🎮", "cor": "#8b5cf6", "limite_mensal": 0},
    {"nome": "Saúde",       "icone": "💊", "cor": "#ef4444", "limite_mensal": 0},
    {"nome": "Educação",    "icone": "📚", "cor": "#06b6d4", "limite_mensal": 0},
    {"nome": "Moradia",     "icone": "🏠", "cor": "#10b981", "limite_mensal": 0},
    {"nome": "Roupas",      "icone": "👕", "cor": "#ec4899", "limite_mensal": 0},
    {"nome": "Outros",      "icone": "📦", "cor": "#6b7280", "limite_mensal": 0},
]
