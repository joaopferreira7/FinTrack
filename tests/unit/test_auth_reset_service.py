"""
Testes unitários — AuthService: recuperação de senha.

Testa a lógica de negócio isolada, sem HTTP.
"""
import hashlib
from datetime import timedelta
from unittest.mock import patch

import pytest

from app.utils import utcnow


class TestGerarToken:
    """Testa a função utilitária de geração de tokens."""

    def test_token_bruto_e_hash_sao_diferentes(self, app):
        from app.services.auth_service import _gerar_token
        with app.app_context():
            bruto, hash_ = _gerar_token()
            assert bruto != hash_

    def test_hash_e_sha256(self, app):
        from app.services.auth_service import _gerar_token
        with app.app_context():
            bruto, hash_ = _gerar_token()
            assert hash_ == hashlib.sha256(bruto.encode()).hexdigest()

    def test_hash_tem_64_chars(self, app):
        from app.services.auth_service import _gerar_token
        with app.app_context():
            _, hash_ = _gerar_token()
            assert len(hash_) == 64   # SHA-256 hex = 64 chars

    def test_tokens_sao_unicos(self, app):
        from app.services.auth_service import _gerar_token
        with app.app_context():
            tokens = {_gerar_token()[0] for _ in range(100)}
            assert len(tokens) == 100   # nenhum repetido


class TestSolicitarReset:

    def test_cria_token_para_usuario_existente(self, app, db, usuario):
        from app.models import PasswordResetToken
        from app.services.auth_service import AuthService

        with app.app_context():
            with patch.object(AuthService, "_enviar_email_reset"):
                AuthService().solicitar_reset("joao@teste.com")

            qtd = PasswordResetToken.query.filter_by(usuario_id=usuario.id).count()
            assert qtd == 1

    def test_email_inexistente_nao_lanca_excecao(self, app, db):
        """Anti-enumeração: nunca revela se o e-mail existe."""
        from app.services.auth_service import AuthService

        with app.app_context():
            # Não deve lançar exceção
            AuthService().solicitar_reset("nao_existe@teste.com")

    def test_email_inexistente_nao_cria_token(self, app, db):
        from app.models import PasswordResetToken
        from app.services.auth_service import AuthService

        with app.app_context():
            with patch.object(AuthService, "_enviar_email_reset"):
                AuthService().solicitar_reset("fantasma@teste.com")

            assert PasswordResetToken.query.count() == 0

    def test_novo_request_invalida_token_anterior(self, app, db, usuario):
        from app.models import PasswordResetToken
        from app.services.auth_service import AuthService

        with app.app_context():
            svc = AuthService()
            with patch.object(AuthService, "_enviar_email_reset"):
                svc.solicitar_reset("joao@teste.com")
                svc.solicitar_reset("joao@teste.com")  # segunda solicitação

            tokens = PasswordResetToken.query.filter_by(usuario_id=usuario.id).all()
            usados = [t for t in tokens if t.usado]
            ativos = [t for t in tokens if not t.usado]

            assert len(usados) == 1   # primeiro token foi invalidado
            assert len(ativos) == 1   # apenas o mais novo está ativo

    def test_token_salvo_como_hash_nao_bruto(self, app, db, usuario):
        from app.models import PasswordResetToken
        from app.services.auth_service import AuthService

        with app.app_context():
            with patch.object(AuthService, "_enviar_email_reset"):
                AuthService().solicitar_reset("joao@teste.com")

            token = PasswordResetToken.query.filter_by(usuario_id=usuario.id).first()
            # O hash tem exatamente 64 chars (SHA-256) — não é o token bruto (43 chars)
            assert len(token.token_hash) == 64

    def test_token_nao_expirado_ao_criar(self, app, db, usuario):
        from app.models import PasswordResetToken
        from app.services.auth_service import AuthService

        with app.app_context():
            with patch.object(AuthService, "_enviar_email_reset"):
                AuthService().solicitar_reset("joao@teste.com")

            token = PasswordResetToken.query.filter_by(usuario_id=usuario.id).first()
            assert not token.expirado


class TestRedefinirSenha:

    def _criar_token_valido(self, app, usuario_id: int) -> str:
        """Helper: cria token válido no banco e retorna o token bruto."""
        from app.extensions import db
        from app.models import PasswordResetToken
        from app.services.auth_service import _gerar_token

        bruto, hash_ = _gerar_token()
        prt = PasswordResetToken(
            usuario_id=usuario_id,
            token_hash=hash_,
            expira_em=utcnow() + timedelta(hours=1),
        )
        db.session.add(prt)
        db.session.commit()
        return bruto

    def test_redefine_senha_com_token_valido(self, app, db, usuario):
        import bcrypt

        from app.models import Usuario
        from app.services.auth_service import AuthService

        with app.app_context():
            token_bruto = self._criar_token_valido(app, usuario.id)
            AuthService().redefinir_senha(token_bruto, "NovaSenha9")

            from app.extensions import db as _db
            u = _db.session.get(Usuario, usuario.id)
            assert bcrypt.checkpw(b"NovaSenha9", u.senha_hash.encode())

    def test_token_marcado_como_usado_apos_redefinicao(self, app, db, usuario):
        from app.models import PasswordResetToken
        from app.services.auth_service import AuthService, _hash_token

        with app.app_context():
            token_bruto = self._criar_token_valido(app, usuario.id)
            AuthService().redefinir_senha(token_bruto, "NovaSenha9")

            prt = PasswordResetToken.query.filter_by(
                token_hash=_hash_token(token_bruto)
            ).first()
            assert prt.usado is True

    def test_token_invalido_lanca_validation_error(self, app, db):
        from app.exceptions import ValidationError
        from app.services.auth_service import AuthService

        with app.app_context():
            with pytest.raises(ValidationError, match="inválido"):
                AuthService().redefinir_senha("token-que-nao-existe", "NovaSenha9")

    def test_token_ja_usado_lanca_validation_error(self, app, db, usuario):
        from app.exceptions import ValidationError
        from app.services.auth_service import AuthService

        with app.app_context():
            token_bruto = self._criar_token_valido(app, usuario.id)
            AuthService().redefinir_senha(token_bruto, "NovaSenha9")

            with pytest.raises(ValidationError, match="já foi utilizado"):
                AuthService().redefinir_senha(token_bruto, "OutraSenha8")

    def test_token_expirado_lanca_validation_error(self, app, db, usuario):
        from app.exceptions import ValidationError
        from app.extensions import db as _db
        from app.models import PasswordResetToken
        from app.services.auth_service import AuthService

        with app.app_context():
            # Cria token já expirado
            from app.services.auth_service import _gerar_token
            bruto, hash_ = _gerar_token()
            prt = PasswordResetToken(
                usuario_id=usuario.id,
                token_hash=hash_,
                expira_em=utcnow() - timedelta(hours=2),  # já expirou
            )
            _db.session.add(prt)
            _db.session.commit()

            with pytest.raises(ValidationError, match="expirado"):
                AuthService().redefinir_senha(bruto, "NovaSenha9")
