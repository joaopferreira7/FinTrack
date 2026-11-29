"""
Fixtures compartilhadas por todos os testes.

conftest.py é carregado automaticamente pelo pytest.
Centraliza: app de teste, client, criação de usuário, tokens JWT, dados base.
"""
import os

import bcrypt
import pytest

from app import create_app
from app.extensions import db as _db
from app.models import Categoria, Gasto, Perfil, Usuario
from app.utils import hoje_local
from config import normalizar_db_url

# ── App e Client ─────────────────────────────────────────

@pytest.fixture(scope="session")
def app():
    """
    Cria uma instância do app com configuração de testes.
    scope='session' significa que o app é criado UMA vez por sessão de testes.
    """
    app = create_app({
        "TESTING":                True,
        # A CI roda a suíte duas vezes: SQLite em memória (rápido) e contra
        # um PostgreSQL de verdade, via TEST_DATABASE_URL — o mesmo banco de
        # produção, para pegar diferenças de dialeto antes do deploy.
        "SQLALCHEMY_DATABASE_URI": normalizar_db_url(
            os.environ.get("TEST_DATABASE_URL") or "sqlite:///:memory:"
        ),
        "JWT_SECRET_KEY":          "test-jwt-secret-chave-com-mais-de-32-bytes",
        "SECRET_KEY":              "test-secret-chave-com-mais-de-32-bytes",
        "RATELIMIT_ENABLED":       False,
        "WTF_CSRF_ENABLED":        False,
        # Vazia de propósito: impede que a chave real do .env do desenvolvedor
        # vaze para os testes e cause chamada de verdade à API do Groq.
        # Testes que exercitam o cliente HTTP injetam uma chave falsa + mock.
        "GROQ_API_KEY":            "",
        # Idem para o Sentry: erro provocado de propósito em teste não pode
        # ir parar no painel de produção de ninguém.
        "SENTRY_DSN":              "",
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
    resp = client.post("/api/v1/auth/login", json={
        "email": "maria@teste.com",
        "senha": "Senha456",
    })
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def categoria_alimentacao(usuario, app):
    """Categoria 'Alimentação' do usuário de teste."""
    return Categoria.query.filter_by(
        usuario_id=usuario.id, nome="Alimentação"
    ).first()


@pytest.fixture
def gasto_fixture(usuario, categoria_alimentacao, app):
    """Um gasto de teste para o usuário."""
    g = Gasto(
        usuario_id=usuario.id,
        descricao="Almoço restaurante",
        valor=35.90,
        data=hoje_local(),
        categoria_id=categoria_alimentacao.id,
    )
    _db.session.add(g)
    _db.session.commit()
    return g


@pytest.fixture
def gastos_do_mes(usuario, app):
    """
    Conjunto de gastos no mês corrente, espalhados por categorias e dias.

    Usado pelos testes de dashboard e de IA, que precisam de agregações reais
    (GROUP BY por categoria e por dia) em vez de um único gasto solto.

    Limites das categorias vêm da fixture `usuario`:
      Alimentação 800 · Transporte 400 · Lazer 300
    """
    hoje = hoje_local()
    cats = {
        c.nome: c
        for c in Categoria.query.filter_by(usuario_id=usuario.id).all()
    }

    # (categoria, valor, dia do mês)
    lancamentos = [
        ("Alimentação", 300.00, 1),
        ("Alimentação", 200.00, 1),   # mesmo dia — testa agregação diária
        ("Alimentação", 180.00, 2),
        ("Transporte",  360.00, 3),   # 90% de 400 → dispara alerta de aviso
        ("Lazer",        50.00, 4),
    ]

    for nome, valor, dia in lancamentos:
        _db.session.add(Gasto(
            usuario_id   = usuario.id,
            descricao    = f"{nome} dia {dia}",
            valor        = valor,
            data         = hoje.replace(day=dia),
            categoria_id = cats[nome].id,
        ))
    _db.session.commit()

    return {"mes": hoje.month, "ano": hoje.year, "total": 1090.00}