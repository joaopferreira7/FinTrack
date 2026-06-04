"""
Instâncias das extensões Flask declaradas sem app (Application Factory pattern).

Inicializadas em create_app() via extension.init_app(app).
Separadas aqui para evitar circular imports e facilitar testes unitários
que importam extensões sem precisar criar o app completo.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_marshmallow import Marshmallow

db      = SQLAlchemy()
migrate = Migrate()
jwt     = JWTManager()
cors    = CORS()
limiter = Limiter(key_func=get_remote_address)
ma      = Marshmallow()
