"""Testes unitários dos serviços de negócio."""
import pytest
from unittest.mock import MagicMock, patch
from decimal import Decimal
from datetime import date


class TestAuthService:

    def test_registro_cria_usuario_e_categorias(self, app, db):
        from app.services.auth_service import AuthService
        from app.models import Usuario, Categoria

        with app.app_context():
            service = AuthService()
            result  = service.registrar("Teste", "novo@teste.com", "Senha123")

            assert "access_token"  in result
            assert "refresh_token" in result

            usuario = Usuario.query.filter_by(email="novo@teste.com").first()
            assert usuario is not None
            assert usuario.senha_hash != "Senha123"  # senha deve ser hasheada

            # Deve ter criado categorias padrão
            cats = Categoria.query.filter_by(usuario_id=usuario.id).count()
            assert cats > 0

    def test_senha_armazenada_como_hash(self, app, db):
        import bcrypt
        from app.services.auth_service import AuthService
        from app.models import Usuario

        with app.app_context():
            AuthService().registrar("Teste", "hash@teste.com", "MinhaSenh4")
            usuario = Usuario.query.filter_by(email="hash@teste.com").first()

            # Hash deve ser verificável com bcrypt
            assert bcrypt.checkpw(b"MinhaSenh4", usuario.senha_hash.encode())

    def test_login_invalido_lanca_auth_error(self, app, db):
        from app.services.auth_service import AuthService
        from app.exceptions import AuthError

        with app.app_context():
            service = AuthService()
            service.registrar("Teste", "login@teste.com", "Senha123")

            with pytest.raises(AuthError):
                service.login("login@teste.com", "senha_errada")

    def test_email_duplicado_lanca_conflict_error(self, app, db):
        from app.services.auth_service import AuthService
        from app.exceptions import ConflictError

        with app.app_context():
            service = AuthService()
            service.registrar("Teste", "dup@teste.com", "Senha123")

            with pytest.raises(ConflictError):
                service.registrar("Outro", "dup@teste.com", "Senha456")


class TestGastoService:

    def test_criar_gasto_valido(self, app, db, usuario, categoria_alimentacao):
        from app.services.gasto_service import GastoService

        with app.app_context():
            service = GastoService()
            gasto = service.criar(usuario.id, {
                "descricao":    "Almoço",
                "valor":        25.50,
                "data":         date.today(),
                "categoria_id": categoria_alimentacao.id,
            })
            assert gasto["descricao"] == "Almoço"
            assert gasto["valor"]     == 25.50

    def test_gasto_categoria_outro_usuario_raise_not_found(
        self, app, db, usuario, outro_usuario
    ):
        from app.services.gasto_service import GastoService
        from app.exceptions import NotFoundError
        from app.models import Categoria

        with app.app_context():
            cat_outro = Categoria.query.filter_by(usuario_id=outro_usuario.id).first()
            service   = GastoService()

            with pytest.raises(NotFoundError):
                service.criar(usuario.id, {
                    "descricao":    "Tentativa",
                    "valor":        10.0,
                    "data":         date.today(),
                    "categoria_id": cat_outro.id,
                })

    def test_deletar_gasto_alheio_raise_not_found(
        self, app, db, gasto_fixture, outro_usuario
    ):
        from app.services.gasto_service import GastoService
        from app.exceptions import NotFoundError

        with app.app_context():
            service = GastoService()
            with pytest.raises(NotFoundError):
                service.deletar(gasto_fixture.id, outro_usuario.id)


class TestCategoriaService:

    def test_criar_categoria(self, app, db, usuario):
        from app.services.categoria_service import CategoriaService

        with app.app_context():
            service = CategoriaService()
            cat = service.criar(usuario.id, {
                "nome":          "Nova Categoria",
                "icone":         "🎵",
                "cor":           "#ff0000",
                "limite_mensal": 500,
            })
            assert cat["nome"]  == "Nova Categoria"
            assert cat["icone"] == "🎵"

    def test_nome_duplicado_raise_conflict(self, app, db, usuario):
        from app.services.categoria_service import CategoriaService
        from app.exceptions import ConflictError

        with app.app_context():
            service = CategoriaService()
            service.criar(usuario.id, {"nome": "Única", "cor": "#000000"})

            with pytest.raises(ConflictError):
                service.criar(usuario.id, {"nome": "Única", "cor": "#111111"})
