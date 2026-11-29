"""
Testes de integração — endpoints de recuperação de senha.

Testa o fluxo completo: HTTP → service → banco → resposta.
"""
from datetime import timedelta
from unittest.mock import patch

from app.utils import utcnow


class TestEsqueciSenha:

    def test_retorna_200_email_existente(self, client, usuario):
        with patch("app.services.auth_service.AuthService._enviar_email_reset"):
            resp = client.post("/api/v1/auth/esqueci-senha", json={
                "email": "joao@teste.com",
            })
        assert resp.status_code == 200
        assert "mensagem" in resp.get_json()

    def test_retorna_200_email_inexistente(self, client):
        """
        Anti-enumeração: mesmo e-mail não cadastrado retorna 200.
        O cliente nunca sabe se o e-mail existe ou não.
        """
        resp = client.post("/api/v1/auth/esqueci-senha", json={
            "email": "fantasma@email.com",
        })
        assert resp.status_code == 200
        # Mesma mensagem genérica — não revela nada
        assert "mensagem" in resp.get_json()

    def test_email_invalido_retorna_400(self, client):
        resp = client.post("/api/v1/auth/esqueci-senha", json={
            "email": "nao-e-um-email",
        })
        assert resp.status_code == 400

    def test_email_ausente_retorna_400(self, client):
        resp = client.post("/api/v1/auth/esqueci-senha", json={})
        assert resp.status_code == 400

    def test_cria_token_no_banco(self, client, usuario, app):
        from app.models import PasswordResetToken

        with patch("app.services.auth_service.AuthService._enviar_email_reset"):
            client.post("/api/v1/auth/esqueci-senha", json={"email": "joao@teste.com"})

        with app.app_context():
            qtd = PasswordResetToken.query.filter_by(
                usuario_id=usuario.id, usado=False
            ).count()
            assert qtd == 1


class TestRedefinirSenha:

    def _obter_token_valido(self, app, usuario_id: int) -> str:
        """Cria token no banco e retorna o valor bruto para usar nos testes."""
        from app.extensions import db
        from app.models import PasswordResetToken
        from app.services.auth_service import _gerar_token

        with app.app_context():
            bruto, hash_ = _gerar_token()
            prt = PasswordResetToken(
                usuario_id=usuario_id,
                token_hash=hash_,
                expira_em=utcnow() + timedelta(hours=1),
            )
            db.session.add(prt)
            db.session.commit()
            return bruto

    def test_redefine_com_token_valido(self, client, usuario, app):
        token = self._obter_token_valido(app, usuario.id)
        resp  = client.post("/api/v1/auth/redefinir-senha", json={
            "token":      token,
            "nova_senha": "NovaSenha9",
        })
        assert resp.status_code == 200
        assert "sucesso" in resp.get_json()["mensagem"].lower()

    def test_pode_fazer_login_com_nova_senha(self, client, usuario, app):
        """Após redefinir, a nova senha deve funcionar no login."""
        token = self._obter_token_valido(app, usuario.id)
        client.post("/api/v1/auth/redefinir-senha", json={
            "token":      token,
            "nova_senha": "NovaSenha9",
        })
        resp = client.post("/api/v1/auth/login", json={
            "email": "joao@teste.com",
            "senha": "NovaSenha9",
        })
        assert resp.status_code == 200
        assert "access_token" in resp.get_json()

    def test_senha_antiga_nao_funciona_apos_reset(self, client, usuario, app):
        """Após redefinir, a senha antiga deve ser rejeitada."""
        token = self._obter_token_valido(app, usuario.id)
        client.post("/api/v1/auth/redefinir-senha", json={
            "token":      token,
            "nova_senha": "NovaSenha9",
        })
        resp = client.post("/api/v1/auth/login", json={
            "email": "joao@teste.com",
            "senha": "Senha123",   # senha original da fixture
        })
        assert resp.status_code == 401

    def test_token_invalido_retorna_400(self, client):
        resp = client.post("/api/v1/auth/redefinir-senha", json={
            "token":      "token-completamente-invalido-xyzxyz",
            "nova_senha": "NovaSenha9",
        })
        assert resp.status_code == 400

    def test_token_ja_usado_retorna_400(self, client, usuario, app):
        token = self._obter_token_valido(app, usuario.id)

        # Primeira chamada — deve funcionar
        client.post("/api/v1/auth/redefinir-senha", json={
            "token": token, "nova_senha": "NovaSenha9",
        })
        # Segunda chamada com o mesmo token
        resp = client.post("/api/v1/auth/redefinir-senha", json={
            "token": token, "nova_senha": "OutraSenha8",
        })
        assert resp.status_code == 400
        assert "utilizado" in resp.get_json()["erro"].lower()

    def test_token_expirado_retorna_400(self, client, usuario, app):
        from app.extensions import db
        from app.models import PasswordResetToken
        from app.services.auth_service import _gerar_token

        with app.app_context():
            bruto, hash_ = _gerar_token()
            prt = PasswordResetToken(
                usuario_id=usuario.id,
                token_hash=hash_,
                expira_em=utcnow() - timedelta(hours=2),
            )
            db.session.add(prt)
            db.session.commit()

        resp = client.post("/api/v1/auth/redefinir-senha", json={
            "token":      bruto,
            "nova_senha": "NovaSenha9",
        })
        assert resp.status_code == 400
        assert "expirado" in resp.get_json()["erro"].lower()

    def test_senha_fraca_retorna_400(self, client, usuario, app):
        token = self._obter_token_valido(app, usuario.id)
        resp  = client.post("/api/v1/auth/redefinir-senha", json={
            "token":      token,
            "nova_senha": "abc",   # muito curta, sem número
        })
        assert resp.status_code == 400

    def test_token_ausente_retorna_400(self, client):
        resp = client.post("/api/v1/auth/redefinir-senha", json={
            "nova_senha": "NovaSenha9",
        })
        assert resp.status_code == 400

    def test_nova_senha_ausente_retorna_400(self, client, usuario, app):
        token = self._obter_token_valido(app, usuario.id)
        resp  = client.post("/api/v1/auth/redefinir-senha", json={
            "token": token,
        })
        assert resp.status_code == 400


class TestPaginaRedefinirSenha:
    """Testa a página HTML de redefinição (rota do views.py)."""

    def test_pagina_com_token_retorna_200(self, client):
        resp = client.get("/redefinir-senha?token=algum-token-qualquer")
        assert resp.status_code == 200
        assert b"Nova senha" in resp.data

    def test_pagina_sem_token_retorna_200_com_aviso(self, client):
        resp = client.get("/redefinir-senha")
        assert resp.status_code == 200
        assert b"inv" in resp.data.lower()   # "inválido"
