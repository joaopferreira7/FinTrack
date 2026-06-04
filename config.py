"""
Configurações da aplicação por ambiente.

Padrão Config base → DevelopmentConfig / TestingConfig / ProductionConfig.
Seleciona via FLASK_ENV. Em produção, variáveis obrigatórias lançam erro claro
se não configuradas — mas a validação é lazy (acontece em get_config(), não no
corpo da classe, pois Python executa corpos de classe no momento do import).
"""
import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _require(key: str) -> str:
    """Lê variável obrigatória ou lança EnvironmentError com mensagem clara."""
    value = os.environ.get(key)
    if not value:
        raise EnvironmentError(
            f"Variável de ambiente obrigatória ausente: '{key}'. "
            "Verifique seu arquivo .env ou as variáveis do container."
        )
    return value


class Config:
    """Base — configurações compartilhadas por todos os ambientes."""

    # Flask
    SECRET_KEY: str         = os.environ.get("SECRET_KEY", "dev-insecure-key")
    JSON_SORT_KEYS: bool    = False

    # Banco de dados
    SQLALCHEMY_DATABASE_URI: str = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BASE_DIR, 'fintrack.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_ENGINE_OPTIONS: dict = {
        "pool_pre_ping": True,
        "pool_recycle":  3600,
    }

    # JWT
    JWT_SECRET_KEY: str                   = os.environ.get("JWT_SECRET_KEY", "jwt-dev-insecure-key")
    JWT_ACCESS_TOKEN_EXPIRES: timedelta   = timedelta(minutes=30)
    JWT_REFRESH_TOKEN_EXPIRES: timedelta  = timedelta(days=30)
    JWT_TOKEN_LOCATION: list              = ["headers"]
    JWT_HEADER_NAME: str                  = "Authorization"
    JWT_HEADER_TYPE: str                  = "Bearer"

    # CORS
    CORS_ORIGINS: list = [
        o.strip()
        for o in os.environ.get("CORS_ORIGINS", "http://localhost:5000").split(",")
        if o.strip()
    ]

    # Rate Limiting
    RATELIMIT_STORAGE_URI: str      = os.environ.get("REDIS_URL", "memory://")
    RATELIMIT_DEFAULT: str          = "200 per hour"
    RATELIMIT_HEADERS_ENABLED: bool = True

    # IA
    GROQ_API_KEY: str  = os.environ.get("GROQ_API_KEY", "")
    GROQ_MODEL: str    = "llama-3.3-70b-versatile"
    GROQ_TIMEOUT: int  = 30


class DevelopmentConfig(Config):
    """Desenvolvimento local — permissivo e verboso."""
    DEBUG: bool   = True
    TESTING: bool = False


class TestingConfig(Config):
    """Testes automatizados — banco em memória, rate limiting desabilitado."""
    TESTING: bool = True
    DEBUG: bool   = True

    SQLALCHEMY_DATABASE_URI: str          = "sqlite:///:memory:"
    JWT_ACCESS_TOKEN_EXPIRES: timedelta   = timedelta(minutes=5)
    JWT_REFRESH_TOKEN_EXPIRES: timedelta  = timedelta(minutes=10)
    RATELIMIT_ENABLED: bool               = False


class ProductionConfig(Config):
    """
    Produção — seguro por padrão.
    A validação das variáveis obrigatórias acontece em get_config(),
    não aqui, pois Python executa corpos de classe no momento do import
    (antes mesmo de ler o FLASK_ENV do .env).
    """
    DEBUG: bool   = False
    TESTING: bool = False


_configs: dict = {
    "development": DevelopmentConfig,
    "testing":     TestingConfig,
    "production":  ProductionConfig,
}


def get_config():
    env = os.environ.get("FLASK_ENV", "development").lower()
    cfg = _configs.get(env, DevelopmentConfig)

    # Valida variáveis críticas APENAS em produção, e só quando get_config() é chamado
    if env == "production":
        cfg.SECRET_KEY               = _require("SECRET_KEY")
        cfg.JWT_SECRET_KEY           = _require("JWT_SECRET_KEY")
        cfg.SQLALCHEMY_DATABASE_URI  = _require("DATABASE_URL")

    return cfg