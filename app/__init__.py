"""
Application Factory — cria e configura a instância Flask.

Usar create_app() em vez de instância global permite:
  - Múltiplas instâncias com configurações diferentes (testes vs produção)
  - Inicialização lazy de extensões (evita circular imports)
  - Flexibilidade para CI/CD e ambientes de staging
"""
from __future__ import annotations

import logging
from http import HTTPStatus

from flask import Flask, jsonify

from config import get_config
from app.extensions import db, migrate, jwt, cors, limiter, ma
from app.exceptions import AppException


def create_app(config_override: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")

    app.config.from_object(get_config())
    if config_override:
        app.config.update(config_override)

    _configure_logging(app)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, origins=app.config["CORS_ORIGINS"])
    limiter.init_app(app)
    ma.init_app(app)

    _register_blueprints(app)
    _register_error_handlers(app)
    _register_jwt_callbacks(app)
    _register_security_headers(app)

    with app.app_context():
        db.create_all()

    return app


def _register_blueprints(app: Flask) -> None:
    from app.api.v1.auth       import auth_bp
    from app.api.v1.gastos     import gastos_bp
    from app.api.v1.categorias import categorias_bp
    from app.api.v1.dashboard  import dashboard_bp
    from app.api.v1.ia         import ia_bp
    from app.api.v1.perfil     import perfil_bp
    from app.api.v1.views      import views_bp

    prefix = "/api/v1"
    app.register_blueprint(auth_bp,       url_prefix=f"{prefix}/auth")
    app.register_blueprint(gastos_bp,     url_prefix=f"{prefix}/gastos")
    app.register_blueprint(categorias_bp, url_prefix=f"{prefix}/categorias")
    app.register_blueprint(dashboard_bp,  url_prefix=f"{prefix}/dashboard")
    app.register_blueprint(ia_bp,         url_prefix=f"{prefix}/ia")
    app.register_blueprint(perfil_bp,     url_prefix=f"{prefix}/perfil")
    app.register_blueprint(views_bp)


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppException)
    def handle_app_exception(e: AppException):
        app.logger.warning("AppException [%s]: %s", e.error_code, e.message)
        return jsonify(e.to_dict()), e.status_code

    @app.errorhandler(404)
    def handle_404(_):
        return jsonify({"erro": "Recurso não encontrado", "codigo": "NOT_FOUND"}), 404

    @app.errorhandler(405)
    def handle_405(_):
        return jsonify({"erro": "Método não permitido", "codigo": "METHOD_NOT_ALLOWED"}), 405

    @app.errorhandler(429)
    def handle_429(_):
        return jsonify({"erro": "Muitas requisições. Tente novamente em instantes.", "codigo": "RATE_LIMIT"}), 429

    @app.errorhandler(Exception)
    def handle_unexpected(e: Exception):
        app.logger.exception("Erro inesperado: %s", e)
        if app.debug:
            raise e
        return jsonify({"erro": "Erro interno do servidor.", "codigo": "INTERNAL_ERROR"}), 500


def _register_jwt_callbacks(app: Flask) -> None:
    from app.extensions import jwt as jwt_ext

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
        response.headers["Referrer-Policy"]         = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "frame-ancestors 'none';"
        )
        return response


def _configure_logging(app: Flask) -> None:
    level = logging.DEBUG if app.config.get("DEBUG") else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    app.logger.setLevel(level)
