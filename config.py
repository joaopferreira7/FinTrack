"""
Configurações da aplicação por ambiente.
"""
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _require(key: str) -> str:
    value = os.environ.get(key)
    if not value:
        raise OSError(
            f"Variável de ambiente obrigatória ausente: '{key}'. "
            "Verifique seu arquivo .env ou as variáveis do container."
        )
    return value


class Config:
    # Flask
    SECRET_KEY: str      = os.environ.get("SECRET_KEY", "dev-insecure-key")
    JSON_SORT_KEYS: bool = False

    # Tamanho máximo do corpo da requisição. O nginx do docker-compose já
    # corta em 2m, mas isso não vale para quem sobe a app direto (dev, um
    # deploy sem proxy, um container atrás de outro balanceador) — e sem
    # limite o Flask lê o corpo inteiro na memória antes de qualquer
    # validação. Estourar devolve 413, que já tem mensagem própria em
    # app/__init__.py. 1 MB é folgado: a maior requisição real é o chat da
    # IA, com ~11 KB (10 turnos de histórico × 1000 caracteres).
    MAX_CONTENT_LENGTH: int = 1 * 1024 * 1024

    # Cookies de sessão. A API autentica por header Authorization e não
    # depende de cookie, mas o Flask assina um cookie de sessão assim que
    # algo escreve em `session` ou `flash` — melhor que ele já nasça com as
    # flags certas do que descobrir depois. SECURE fica ligado só em
    # produção: em http://localhost o navegador descartaria o cookie.
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str  = "Lax"
    SESSION_COOKIE_SECURE: bool   = False

    # Banco de dados
    SQLALCHEMY_DATABASE_URI: str = (
        os.environ.get("DATABASE_URL")
        or f"sqlite:///{os.path.join(BASE_DIR, 'fintrack.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_ENGINE_OPTIONS: dict = {
        "pool_pre_ping": True,
        "pool_recycle":  3600,
    }

    # JWT
    JWT_SECRET_KEY: str                  = os.environ.get("JWT_SECRET_KEY") or "jwt-dev-insecure-key"
    JWT_ACCESS_TOKEN_EXPIRES: timedelta  = timedelta(minutes=30)
    JWT_REFRESH_TOKEN_EXPIRES: timedelta = timedelta(days=30)
    JWT_TOKEN_LOCATION: list             = ["headers"]
    JWT_HEADER_NAME: str                 = "Authorization"
    JWT_HEADER_TYPE: str                 = "Bearer"

    # CORS
    CORS_ORIGINS: list = [
        o.strip()
        for o in os.environ.get("CORS_ORIGINS", "http://localhost:5000").split(",")
        if o.strip()
    ]

    # Proxy reverso
    # Número de proxies (nginx, load balancer) entre o cliente e a app.
    # 0 = sem proxy; os headers X-Forwarded-* são ignorados. Ver
    # app._configure_proxy — ligar isto sem proxy real permitiria forjar IP.
    TRUSTED_PROXY_COUNT: int = int(os.environ.get("TRUSTED_PROXY_COUNT", 0))

    # Rate Limiting
    # O padrão vale para toda rota sem @limiter.limit próprio. Uma única
    # visita ao dashboard já dispara 5 chamadas (categorias, dashboard,
    # gastos, alertas, perfil), e trocar de mês custa mais 2 — com as
    # antigas 200/h um usuário ativo era bloqueado em menos de uma hora de
    # uso normal. As rotas caras (auth, IA) continuam com limite próprio,
    # bem mais apertado, definido em cada blueprint.
    RATELIMIT_STORAGE_URI: str      = os.environ.get("REDIS_URL") or "memory://"
    RATELIMIT_DEFAULT: str          = os.environ.get("RATELIMIT_DEFAULT", "1000 per hour")
    RATELIMIT_HEADERS_ENABLED: bool = True

    # IA
    GROQ_API_KEY: str = os.environ.get("GROQ_API_KEY", "")
    GROQ_MODEL: str   = "llama-3.3-70b-versatile"
    GROQ_TIMEOUT: int = 30

    # E-mail (Flask-Mail)
    # Deixe MAIL_USERNAME vazio em dev — o link de reset será impresso no console
    MAIL_SERVER: str   = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT: int     = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS: bool = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL: bool = os.environ.get("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_USERNAME: str = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD: str = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER: str = os.environ.get(
        "MAIL_DEFAULT_SENDER",
        os.environ.get("MAIL_USERNAME", "noreply@fintrack.app"),
    )

    # URL base do frontend (usada nos links de email)
    FRONTEND_URL: str = os.environ.get("FRONTEND_URL", "http://localhost:5000")

    # Expiração do token de reset de senha
    PASSWORD_RESET_EXPIRES_HOURS: int = 1


class DevelopmentConfig(Config):
    DEBUG: bool   = True
    TESTING: bool = False


class TestingConfig(Config):
    TESTING: bool = True
    DEBUG: bool   = True

    SQLALCHEMY_DATABASE_URI: str         = "sqlite:///:memory:"
    JWT_ACCESS_TOKEN_EXPIRES: timedelta  = timedelta(minutes=5)
    JWT_REFRESH_TOKEN_EXPIRES: timedelta = timedelta(minutes=10)
    RATELIMIT_ENABLED: bool              = False
    # Em testes, nunca tenta enviar email de verdade
    MAIL_SUPPRESS_SEND: bool             = True
    TESTING_EMAIL: bool                  = True


class ProductionConfig(Config):
    DEBUG: bool   = False
    TESTING: bool = False

    SESSION_COOKIE_SECURE: bool = True


_configs: dict = {
    "development": DevelopmentConfig,
    "testing":     TestingConfig,
    "production":  ProductionConfig,
}


def get_config():
    """
    Classe de configuração do ambiente atual (FLASK_ENV).

    Em produção, os segredos são resolvidos em uma subclasse gerada na hora
    em vez de atribuídos em ProductionConfig. Mutar a classe deixaria os
    valores grudados no processo — um create_app() posterior (testes, um
    worker que troca de ambiente) herdaria segredos de produção sem querer.
    """
    env = os.environ.get("FLASK_ENV", "development").lower()
    cfg = _configs.get(env, DevelopmentConfig)

    if env == "production":
        return type("ResolvedProductionConfig", (cfg,), {
            "SECRET_KEY":              _require("SECRET_KEY"),
            "JWT_SECRET_KEY":          _require("JWT_SECRET_KEY"),
            "SQLALCHEMY_DATABASE_URI": _require("DATABASE_URL"),
        })

    return cfg