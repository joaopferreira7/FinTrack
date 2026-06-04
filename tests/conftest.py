"""
Fixtures compartilhadas por todos os testes.

conftest.py é carregado automaticamente pelo pytest.
Centraliza: app de teste, client, criação de usuário, tokens JWT, dados base.
"""
import pytest
from app import create_app
from app.extensions import db as _db
from app.models import Usuario, Categoria, Gasto, Perfil
import bcrypt
from datetime import date, timedelta


# ── App e Client ─────────────────────────────────────────

@pytest.fixture(scope="session")
def app():
    """
    Cria uma instância do app com configuração de testes.
    scope='session' significa que o app é criado UMA vez por sessão de testes.
    """
    app = create_app({
        "TESTING":                True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY":          "test-jwt-secret",
        "SECRET_KEY":              "test-secret",
        "RATELIMIT_ENABLED":       False,
        "WTF_CSRF_ENABLED":        False,
    })
    return app


@pytest.fixture(scope="function")
def db(app):
    """
    Banco limpo para cada teste.
    scope='function' garante isolamento — cada teste começa com banco vazio.
    """
    with app.app_context():
        _db.create_all()
        yield _db
        _db.session.remove()
        _db.drop_all()


@pytest.fixture(scope="function")
def client(app, db):
    """HTTP test client do Flask."""
    return app.test_client()


# ── Factories de dados ────────────────────────────────────

@pytest.fixture
def usuario(db, app):
    """Cria e retorna um usuário de teste."""
    with app.app_context():
        senha_hash = bcrypt.hashpw(b"Senha123", bcrypt.gensalt()).decode()
        u = Usuario(nome="João Teste", email="joao@teste.com", senha_hash=senha_hash)
        _db.session.add(u)
        _db.session.flush()

        # Categorias padrão
        for cat_data in [
            {"nome": "Alimentação", "icone": "🍔", "cor": "#f59e0b", "limite_mensal": 800},
            {"nome": "Transporte",  "icone": "🚗", "cor": "#3b82f6", "limite_mensal": 400},
            {"nome": "Lazer",       "icone": "🎮", "cor": "#8b5cf6", "limite_mensal": 300},
        ]:
            _db.session.add(Categoria(usuario_id=u.id, **cat_data))

        _db.session.add(Perfil(usuario_id=u.id))
        _db.session.commit()
        return u


@pytest.fixture
def outro_usuario(db, app):
    """Segundo usuário — para testar isolamento de dados."""
    with app.app_context():
        senha_hash = bcrypt.hashpw(b"Senha456", bcrypt.gensalt()).decode()
        u = Usuario(nome="Maria Teste", email="maria@teste.com", senha_hash=senha_hash)
        _db.session.add(u)
        _db.session.flush()
        _db.session.add(Categoria(
            usuario_id=u.id, nome="Alimentação",
            icone="🍔", cor="#f59e0b", limite_mensal=500
        ))
        _db.session.commit()
        return u


@pytest.fixture
def auth_headers(client, usuario, app):
    """Headers com JWT válido para o usuário de teste."""
    with app.app_context():
        resp = client.post("/api/v1/auth/login", json={
            "email": "joao@teste.com",
            "senha": "Senha123",
        })
        assert resp.status_code == 200, f"Login falhou: {resp.get_json()}"
        token = resp.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_outro(client, outro_usuario, app):
    """Headers JWT para o segundo usuário."""
    with app.app_context():
        resp = client.post("/api/v1/auth/login", json={
            "email": "maria@teste.com",
            "senha": "Senha456",
        })
        token = resp.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def categoria_alimentacao(usuario, app):
    """Categoria 'Alimentação' do usuário de teste."""
    with app.app_context():
        return Categoria.query.filter_by(
            usuario_id=usuario.id, nome="Alimentação"
        ).first()


@pytest.fixture
def gasto_fixture(usuario, categoria_alimentacao, app):
    """Um gasto de teste para o usuário."""
    with app.app_context():
        g = Gasto(
            usuario_id=usuario.id,
            descricao="Almoço restaurante",
            valor=35.90,
            data=date.today(),
            categoria_id=categoria_alimentacao.id,
        )
        _db.session.add(g)
        _db.session.commit()
        return g