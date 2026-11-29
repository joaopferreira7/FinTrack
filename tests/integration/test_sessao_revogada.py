"""
Testes de revogação de sessão.

Um JWT válido pela assinatura não basta: a cada requisição o
`user_lookup_loader` confere se a conta segue ativa e se o token pertence à
geração de credenciais atual (claim `tv` vs `usuarios.token_version`).

Estes testes existem porque as duas condições já falharam na prática:
  - uma conta desativada continuava trocando refresh_token por access_token
    novo, por até 30 dias;
  - uma senha redefinida não derrubava as sessões abertas — o token que
    vazou junto com a senha antiga seguia funcionando.
"""
from datetime import timedelta

from app.extensions import db
from app.models import PasswordResetToken, Usuario
from app.services.auth_service import AuthService, _gerar_token
from app.utils import utcnow


def _tokens(client, email="joao@teste.com", senha="Senha123"):
    resp = client.post("/api/v1/auth/login", json={"email": email, "senha": senha})
    assert resp.status_code == 200, resp.get_json()
    dados = resp.get_json()
    return dados["access_token"], dados["refresh_token"]


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _emitir_reset(usuario_id: int) -> str:
    """Cria um token de reset válido e devolve a forma bruta (a que vai no e-mail)."""
    bruto, hash_ = _gerar_token()
    db.session.add(PasswordResetToken(
        usuario_id=usuario_id, token_hash=hash_, expira_em=utcnow() + timedelta(hours=1),
    ))
    db.session.commit()
    return bruto


class TestContaDesativada:

    def test_access_token_para_de_valer(self, client, usuario):
        access, _ = _tokens(client)
        assert client.get("/api/v1/categorias/", headers=_bearer(access)).status_code == 200

        usuario.ativo = False
        db.session.commit()

        resp = client.get("/api/v1/categorias/", headers=_bearer(access))
        assert resp.status_code == 401
        assert resp.get_json()["codigo"] == "SESSION_REVOKED"

    def test_refresh_nao_emite_token_novo(self, client, usuario):
        _, refresh = _tokens(client)

        usuario.ativo = False
        db.session.commit()

        resp = client.post("/api/v1/auth/refresh", headers=_bearer(refresh))
        assert resp.status_code == 401
        assert "access_token" not in resp.get_json()


class TestResetDeSenhaDerrubaSessoes:

    def test_access_token_anterior_e_recusado(self, client, usuario):
        access, _ = _tokens(client)
        AuthService().redefinir_senha(_emitir_reset(usuario.id), "NovaSenha456")

        resp = client.get("/api/v1/categorias/", headers=_bearer(access))
        assert resp.status_code == 401
        assert resp.get_json()["codigo"] == "SESSION_REVOKED"

    def test_refresh_token_anterior_e_recusado(self, client, usuario):
        _, refresh = _tokens(client)
        AuthService().redefinir_senha(_emitir_reset(usuario.id), "NovaSenha456")

        assert client.post("/api/v1/auth/refresh", headers=_bearer(refresh)).status_code == 401

    def test_token_version_incrementa(self, client, usuario):
        antes = usuario.token_version
        AuthService().redefinir_senha(_emitir_reset(usuario.id), "NovaSenha456")
        assert db.session.get(Usuario, usuario.id).token_version == antes + 1

    def test_login_com_a_nova_senha_funciona(self, client, usuario):
        AuthService().redefinir_senha(_emitir_reset(usuario.id), "NovaSenha456")

        access, _ = _tokens(client, senha="NovaSenha456")
        assert client.get("/api/v1/categorias/", headers=_bearer(access)).status_code == 200


class TestRefreshSaudavel:
    """O caminho feliz não pode ter sido quebrado pelas checagens acima."""

    def test_refresh_emite_access_token_utilizavel(self, client, usuario):
        _, refresh = _tokens(client)

        resp = client.post("/api/v1/auth/refresh", headers=_bearer(refresh))
        assert resp.status_code == 200

        novo = resp.get_json()["access_token"]
        assert client.get("/api/v1/categorias/", headers=_bearer(novo)).status_code == 200

    def test_access_token_nao_serve_como_refresh(self, client, usuario):
        access, _ = _tokens(client)
        assert client.post("/api/v1/auth/refresh", headers=_bearer(access)).status_code == 422


class TestTokenSemClaimDeVersao:
    """Tokens emitidos antes desta versão não têm `tv` e devem ser recusados."""

    def test_token_legado_e_recusado(self, client, usuario, app):
        from flask_jwt_extended import create_access_token

        legado = create_access_token(identity=str(usuario.id))   # sem additional_claims
        resp   = client.get("/api/v1/categorias/", headers=_bearer(legado))
        assert resp.status_code == 401
        assert resp.get_json()["codigo"] == "SESSION_REVOKED"
