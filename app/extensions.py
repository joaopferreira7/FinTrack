"""
Instâncias das extensões Flask — declaradas sem app, inicializadas via init_app().
"""
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_mail import Mail
from flask_marshmallow import Marshmallow
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db      = SQLAlchemy()
migrate = Migrate()
jwt     = JWTManager()
cors    = CORS()
limiter = Limiter(key_func=get_remote_address)
ma      = Marshmallow()
mail    = Mail()


@event.listens_for(Engine, "connect")
def _sqlite_como_postgres(dbapi_conn, _record):
    """
    Aproxima o SQLite (dev e testes) do PostgreSQL (produção):

      - foreign_keys=ON: sem isso o SQLite ignora ON DELETE CASCADE/SET NULL,
        e um comportamento testado aqui seria diferente em produção;
      - lower() com Unicode: o lower nativo do SQLite só conhece ASCII, então
        a busca por "almoço" não achava "ALMOÇO" — no Postgres acha.
    """
    import sqlite3
    if not isinstance(dbapi_conn, sqlite3.Connection):
        return
    dbapi_conn.execute("PRAGMA foreign_keys=ON")
    dbapi_conn.create_function("lower", 1, lambda s: s.lower() if isinstance(s, str) else s,
                               deterministic=True)

