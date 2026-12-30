"""
Application Factory.
"""
from __future__ import annotations

import logging

import sentry_sdk
from flask import Flask, jsonify, request
from marshmallow import ValidationError as SchemaValidationError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app.exceptions import AppException
from app.extensions import cors, db, jwt, limiter, ma, mail, migrate
from config import get_config

# Mensagens em pt-BR para os status que o usuário final pode encontrar.
# O que não estiver aqui cai na descrição padrão do Werkzeug.
_ERROS_HTTP: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST",         "Requisição inválida."),
    401: ("AUTH_REQUIRED",       "Autenticação necessária."),
    403: ("FORBIDDEN",           "Acesso negado."),
    404: ("NOT_FOUND",           "Recurso não encontrado"),
    405: ("METHOD_NOT_ALLOWED",  "Método não permitido"),
    413: ("PAYLOAD_TOO_LARGE",   "Requisição grande demais."),
    415: ("UNSUPPORTED_MEDIA",   "Formato de conteúdo não suportado."),
    429: ("RATE_LIMIT",          "Muitas requisições. Tente novamente em instantes."),
}


def create_app(config_override: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(get_config())
    if config_override:
        app.config.update(config_override)

    _configure_logging(app)
    _configure_sentry(app)
    _configure_proxy(app)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, origins=app.config["CORS_ORIGINS"])
    limiter.init_app(app)
    ma.init_app(app)
    mail.init_app(app)

    _register_blueprints(app)
    _register_error_handlers(app)
    _register_jwt_callbacks(app)
    _register_security_headers(app)
    _avisar_configuracao_incompleta(app)

    return app


def _avisar_configuracao_incompleta(app: Flask) -> None:
    """
    Fora de dev, aponta no log de inicialização o que faz a recuperação de
    senha falhar em silêncio. Não derruba a app: o resto funciona sem e-mail.
    """
    if app.config.get("DEBUG") or app.config.get("TESTING"):
        return
    if not app.config.get("MAIL_USERNAME"):
        app.logger.warning(
            "MAIL_USERNAME não definido: e-mails de recuperação de senha não serão enviados."
        )
    frontend = app.config.get("FRONTEND_URL", "")
    if "localhost" in frontend or "127.0.0.1" in frontend:
        app.logger.warning(
            "FRONTEND_URL aponta para %s: os links enviados por e-mail não vão abrir "
            "para o usuário. Defina a URL pública do site.", frontend
        )


def _register_blueprints(app: Flask) -> None:
    from app.api.v1.auth import auth_bp
    from app.api.v1.categorias import categorias_bp
    from app.api.v1.conta import conta_bp
    from app.api.v1.dashboard import dashboard_bp
    from app.api.v1.gastos import gastos_bp
    from app.api.v1.health import health_bp
    from app.api.v1.ia import ia_bp
    from app.api.v1.perfil import perfil_bp
    from app.api.v1.receitas import receitas_bp
    from app.api.v1.recorrencias import recorrencias_bp
    from app.api.v1.views import SPAPathConverter, views_bp

    # Precisa existir no url_map antes de registrar o blueprint que o usa
    app.url_map.converters["spa_path"] = SPAPathConverter

    prefix = "/api/v1"
    app.register_blueprint(auth_bp,       url_prefix=f"{prefix}/auth")
    app.register_blueprint(gastos_bp,     url_prefix=f"{prefix}/gastos")
    app.register_blueprint(categorias_bp, url_prefix=f"{prefix}/categorias")
    app.register_blueprint(dashboard_bp,  url_prefix=f"{prefix}/dashboard")
    app.register_blueprint(ia_bp,         url_prefix=f"{prefix}/ia")
    app.register_blueprint(perfil_bp,     url_prefix=f"{prefix}/perfil")
    app.register_blueprint(conta_bp,      url_prefix=f"{prefix}/conta")
    app.register_blueprint(receitas_bp,   url_prefix=f"{prefix}/receitas")
    app.register_blueprint(recorrencias_bp, url_prefix=f"{prefix}/recorrencias")
    app.register_blueprint(health_bp,     url_prefix=f"{prefix}/health")
    app.register_blueprint(views_bp)


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(SchemaValidationError)
    def handle_schema_validation(e: SchemaValidationError):
        """
        Erro de schema Marshmallow (levantado pelos decoradores em api/deps.py).
        Centralizar aqui garante que toda rota validada responda no mesmo formato.
        """
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

    @app.errorhandler(AppException)
    def handle_app_exception(e: AppException):
        app.logger.warning("AppException [%s]: %s", e.error_code, e.message)
        return jsonify(e.to_dict()), e.status_code

    @app.errorhandler(HTTPException)
    def handle_http_exception(e: HTTPException):
        """
        Qualquer erro HTTP levantado pelo Flask/Werkzeug — não só os três
        que tinham handler próprio.

        Sem este handler, o `errorhandler(Exception)` abaixo capturava
        também as HTTPException (elas herdam de Exception, e o Flask casa
        o handler pela MRO): um 400 de corpo inválido ou um 413 de upload
        grande virava 500 INTERNAL_ERROR, com traceback de "Erro
        inesperado" no log — erro do cliente contado como falha nossa.
        """
        codigo, mensagem = _ERROS_HTTP.get(
            e.code, ("HTTP_ERROR", e.description or "Erro na requisição.")
        )
        return jsonify({"erro": mensagem, "codigo": codigo}), e.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected(e: Exception):
        app.logger.exception("Erro inesperado: %s", e)
        if app.debug:
            raise e
        return jsonify({"erro": "Erro interno do servidor.", "codigo": "INTERNAL_ERROR"}), 500


def _register_jwt_callbacks(app: Flask) -> None:
    from app.extensions import db as db_ext
    from app.extensions import jwt as jwt_ext
    from app.models import Usuario

    @jwt_ext.user_lookup_loader
    def carregar_usuario(_header, payload):
        """
        Resolve o dono do token a cada requisição protegida — e é aqui que um
        token deixa de valer antes de expirar.

        Sem esta checagem, o JWT era acreditado apenas pela assinatura: quem
        tivesse um refresh_token seguia trocando por access_tokens novos por
        30 dias, mesmo com a conta desativada (`ativo=False` só era olhado no
        login) ou depois de a vítima ter redefinido a senha. Um SELECT por
        chave primária resolve os dois casos de uma vez.

        Devolver None faz o flask-jwt-extended cair no
        `user_lookup_error_loader` abaixo.
        """
        usuario = db_ext.session.get(Usuario, int(payload["sub"]))
        if not usuario or not usuario.ativo:
            return None
        # Tokens sem o claim (emitidos antes desta versão) também caem fora.
        if payload.get("tv") != usuario.token_version:
            return None
        return usuario

    @jwt_ext.user_lookup_error_loader
    def usuario_invalido(_header, _payload):
        return jsonify({
            "erro":   "Sessão encerrada. Faça login novamente.",
            "codigo": "SESSION_REVOKED",
        }), 401

    @jwt_ext.unauthorized_loader
    def missing_token(_reason):
        return jsonify({"erro": "Token de autenticação ausente ou inválido.", "codigo": "AUTH_REQUIRED"}), 401

    @jwt_ext.expired_token_loader
    def expired_token(_header, _payload):
        return jsonify({"erro": "Token expirado. Faça login novamente.", "codigo": "TOKEN_EXPIRED"}), 401

    @jwt_ext.invalid_token_loader
    def invalid_token(_reason):
        return jsonify({"erro": "Token inválido.", "codigo": "INVALID_TOKEN"}), 422


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"]         = "DENY"
        # A página de redefinição tem o token na URL: nem os arquivos estáticos
        # dela podem recebê-lo no cabeçalho Referer.
        response.headers["Referrer-Policy"] = (
            "no-referrer" if request.path == "/redefinir-senha"
            else "strict-origin-when-cross-origin"
        )
        # Nenhuma destas APIs é usada pelo app; negá-las evita que um script
        # injetado peça a permissão em nome do site.
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"

        # script-src fechado em 'self': o frontend não tem nenhum onclick nem
        # <script> embutido (as ações passaram para data-action + delegação de
        # eventos) e o Chart.js agora é servido daqui, não do jsdelivr. Um HTML
        # injetado não consegue executar código nem carregar script de fora.
        # style-src ainda precisa de 'unsafe-inline' por causa dos poucos
        # style= que restam nos templates.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "base-uri 'none'; "
            "form-action 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none';"
        )

        # HSTS só faz sentido — e só é honrado — sobre HTTPS. Mandá-lo em dev
        # (http://localhost) faria o navegador gravar a política e passar a
        # forçar https em localhost por um ano, quebrando o ambiente local de
        # qualquer projeto na mesma porta.
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response


def _configure_proxy(app: Flask) -> None:
    """
    Confia nos headers X-Forwarded-* quando a app roda atrás de um proxy.

    Sem isso, `get_remote_address` (chave do rate limiting) devolve o IP do
    container do nginx para *todo mundo*: os 200 req/h deixam de ser por
    usuário e viram um balde único para o site inteiro — o primeiro visitante
    ativo do dia bloqueia os demais. O X-Forwarded-Proto também é lido, para
    que url_for(_external=True) gere https e não http.

    Fica desligado por padrão (TRUSTED_PROXY_COUNT=0): habilitar sem proxy na
    frente permitiria a qualquer cliente forjar o próprio IP em um
    X-Forwarded-For e escapar do limite. O docker-compose define 1, que é o
    número de proxies (nginx) entre o cliente e a app.
    """
    saltos = app.config.get("TRUSTED_PROXY_COUNT", 0)
    if saltos > 0:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=saltos, x_proto=saltos, x_host=saltos)


def _configure_sentry(app: Flask) -> None:
    """
    Envia exceções não tratadas ao Sentry, se SENTRY_DSN estiver definido.

    send_default_pii=False: corpo de requisição, cookies e IP do usuário
    não saem do servidor — são dados financeiros e e-mails, e o Sentry é
    um serviço de terceiros. O traceback basta para depurar.
    """
    dsn = app.config.get("SENTRY_DSN")
    if not dsn:
        return
    sentry_sdk.init(
        dsn=dsn,
        environment=app.config.get("SENTRY_ENVIRONMENT", "production"),
        traces_sample_rate=app.config.get("SENTRY_TRACES_SAMPLE_RATE", 0.0),
        send_default_pii=False,
    )


def _configure_logging(app: Flask) -> None:
    level = logging.DEBUG if app.config.get("DEBUG") else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    app.logger.setLevel(level)