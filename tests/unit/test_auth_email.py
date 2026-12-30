"""
Testes unitários — envio do e-mail de recuperação de senha.

Cobre os dois modos de `_enviar_email_reset`:
  - DEV  (MAIL_USERNAME vazio): loga o link no console, não envia nada
  - PROD (MAIL_USERNAME preenchido): envia via SMTP e traduz falhas

Nenhum e-mail real é enviado: `mail.send` é sempre mockado.
"""
from unittest.mock import patch

import pytest

from app.exceptions import ExternalServiceError
from app.services.auth_service import AuthService


@pytest.fixture
def config(app):
    """
    Altera app.config e restaura no fim do teste.

    A fixture `app` é session-scoped: sem restaurar, uma alteração aqui
    vazaria para todos os testes seguintes e criaria falhas dependentes
    de ordem de execução.
    """
    originais = {}

    def _set(**valores):
        for chave, valor in valores.items():
            originais.setdefault(chave, app.config.get(chave))
            app.config[chave] = valor

    yield _set

    for chave, valor in originais.items():
        app.config[chave] = valor


@pytest.fixture
def modo_producao(config):
    """Simula SMTP configurado, para exercitar o caminho de envio real."""
    config(MAIL_USERNAME="fintrack@exemplo.com")


class TestModoDesenvolvimento:

    def test_sem_smtp_nao_envia_email(self, db, usuario, config):
        config(MAIL_USERNAME="")

        with patch("app.services.auth_service.mail.send") as mock_send:
            AuthService()._enviar_email_reset(usuario, "token-abc")

        mock_send.assert_not_called()

    def test_link_e_logado_para_o_desenvolvedor(self, db, usuario, config, caplog):
        config(MAIL_USERNAME="")

        with caplog.at_level("INFO"):
            AuthService()._enviar_email_reset(usuario, "token-abc")

        assert "token-abc" in caplog.text
        assert usuario.email in caplog.text


class TestProducaoSemSmtp:
    """
    Em produção sem SMTP, o link NÃO pode ir para o log: o token de reset é
    uma credencial, e log de produção é lido por mais gente (e fica guardado
    por mais tempo) do que a caixa de e-mail do usuário.
    """

    def test_nao_loga_o_token(self, db, usuario, config, caplog):
        config(MAIL_USERNAME="", DEBUG=False)

        with caplog.at_level("INFO"):
            AuthService()._enviar_email_reset(usuario, "token-secreto")

        assert "token-secreto" not in caplog.text

    def test_registra_erro_de_configuracao(self, db, usuario, config, caplog):
        config(MAIL_USERNAME="", DEBUG=False)

        with caplog.at_level("ERROR"):
            AuthService()._enviar_email_reset(usuario, "token-secreto")

        assert "SMTP" in caplog.text


class TestModoProducao:

    def test_envia_email_para_o_usuario(self, db, usuario, modo_producao):
        with patch("app.services.auth_service.mail.send") as mock_send:
            AuthService()._enviar_email_reset(usuario, "token-xyz")

        mock_send.assert_called_once()
        msg = mock_send.call_args[0][0]
        assert msg.recipients == [usuario.email]
        assert "FinTrack" in msg.subject

    def test_corpo_contem_o_link_de_reset(self, db, usuario, modo_producao):
        with patch("app.services.auth_service.mail.send") as mock_send:
            AuthService()._enviar_email_reset(usuario, "token-xyz")

        html = mock_send.call_args[0][0].html
        assert "token-xyz" in html
        assert "redefinir-senha" in html

    def test_usa_frontend_url_da_config(self, db, usuario, config, modo_producao):
        config(FRONTEND_URL="https://fintrack.exemplo.com")

        with patch("app.services.auth_service.mail.send") as mock_send:
            AuthService()._enviar_email_reset(usuario, "token-xyz")

        assert "https://fintrack.exemplo.com" in mock_send.call_args[0][0].html

    def test_falha_no_smtp_vira_external_service_error(
        self, db, usuario, modo_producao
    ):
        """Erro de SMTP não pode vazar como 500 genérico."""
        with patch("app.services.auth_service.mail.send",
                   side_effect=OSError("conexão recusada")):
            with pytest.raises(ExternalServiceError, match="SMTP"):
                AuthService()._enviar_email_reset(usuario, "token-xyz")

    def test_falha_no_smtp_nao_vaza_detalhe_interno(self, db, usuario, modo_producao):
        with patch("app.services.auth_service.mail.send",
                   side_effect=OSError("senha SMTP secreta inválida")):
            with pytest.raises(ExternalServiceError) as exc:
                AuthService()._enviar_email_reset(usuario, "token-xyz")

        assert "secreta" not in str(exc.value)


def test_smtp_fora_do_ar_nao_revela_que_o_email_existe(db, usuario, modo_producao):
    """E-mail cadastrado e não cadastrado precisam terminar do mesmo jeito."""
    with patch("app.services.auth_service.mail.send", side_effect=OSError("recusada")):
        assert AuthService().solicitar_reset(usuario.email) is None
        assert AuthService().solicitar_reset("ninguem@exemplo.com") is None


class TestFluxoCompleto:

    def test_solicitar_reset_dispara_o_envio(self, db, usuario, config):
        """O service de reset chama o envio uma vez, com o token gerado."""
        config(MAIL_USERNAME="")

        with patch.object(AuthService, "_enviar_email_reset") as mock_envio:
            AuthService().solicitar_reset("joao@teste.com")

        mock_envio.assert_called_once()
        _, token = mock_envio.call_args[0]
        assert len(token) > 20   # token_urlsafe(32)

    def test_email_inexistente_nao_dispara_envio(self, db, config):
        config(MAIL_USERNAME="")

        with patch.object(AuthService, "_enviar_email_reset") as mock_envio:
            AuthService().solicitar_reset("fantasma@teste.com")

        mock_envio.assert_not_called()
