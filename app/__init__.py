from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from config import Config

db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    CORS(app, origins=app.config['CORS_ORIGINS'])

    from app.routes.gastos     import gastos_bp
    from app.routes.categorias import categorias_bp
    from app.routes.dashboard  import dashboard_bp
    from app.routes.ia         import ia_bp
    from app.routes.views      import views_bp
    from app.routes.perfil     import perfil_bp

    app.register_blueprint(gastos_bp,     url_prefix='/api/gastos')
    app.register_blueprint(categorias_bp, url_prefix='/api/categorias')
    app.register_blueprint(dashboard_bp,  url_prefix='/api/dashboard')
    app.register_blueprint(ia_bp,         url_prefix='/api/ia')
    app.register_blueprint(perfil_bp,     url_prefix='/api/perfil')
    app.register_blueprint(views_bp)

    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options']        = 'DENY'
        response.headers['Referrer-Policy']        = 'strict-origin-when-cross-origin'
        response.headers['Permissions-Policy']     = 'geolocation=(), microphone=(), camera=()'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "frame-ancestors 'none';"
        )
        return response

    with app.app_context():
        db.create_all()
        _seed_categorias()

    return app


def _seed_categorias():
    from app.models import Categoria
    if Categoria.query.count() == 0:
        defaults = [
            Categoria(nome='Alimentação',  icone='🍔', cor='#f59e0b', limite_mensal=0),
            Categoria(nome='Transporte',   icone='🚗', cor='#3b82f6', limite_mensal=0),
            Categoria(nome='Lazer',        icone='🎮', cor='#8b5cf6', limite_mensal=0),
            Categoria(nome='Saúde',        icone='💊', cor='#ef4444', limite_mensal=0),
            Categoria(nome='Educação',     icone='📚', cor='#06b6d4', limite_mensal=0),
            Categoria(nome='Moradia',      icone='🏠', cor='#10b981', limite_mensal=0),
            Categoria(nome='Roupas',       icone='👕', cor='#ec4899', limite_mensal=0),
            Categoria(nome='Outros',       icone='📦', cor='#6b7280', limite_mensal=0),
        ]
        db.session.add_all(defaults)
        db.session.commit()