"""
Testes de integração — Application Factory: error handlers e headers.

Garante que a API sempre responde JSON estruturado (`{erro, codigo}`),
nunca uma página HTML de erro do Flask, e que os headers de segurança
acompanham toda resposta.
"""
from datetime import timedelta

import pytest
from flask_jwt_extended import create_access_token
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge, UnsupportedMediaType

from app import create_app


class TestErrorHandlers:

    def test_rota_inexistente_retorna_json_404(self, client):
        resp = client.get("/api/v1/nao-existe-isso")
        assert resp.status_code == 404
        assert resp.get_json()["codigo"] == "NOT_FOUND"

    def test_metodo_nao_permitido_retorna_json_405(self, client):
        """/auth/login só aceita POST."""
        resp = client.get("/api/v1/auth/login")
        assert resp.status_code == 405
        assert resp.get_json()["codigo"] == "METHOD_NOT_ALLOWED"

    def test_erro_de_dominio_vira_status_correto(self, client, auth_headers):
        """NotFoundError do service → 404 com o código da exceção."""
        resp = client.get("/api/v1/gastos/999999", headers=auth_headers)
        assert resp.status_code == 404
        assert resp.get_json()["codigo"] == "NOT_FOUND"


class TestRotasDoSPA:
    """O converter que protege /api/ não pode quebrar as rotas do frontend."""

    def test_raiz_serve_o_spa(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert b"FinTrack" in resp.data

    def test_rota_do_frontend_serve_o_spa(self, client):
        """Rotas de navegação do SPA continuam caindo no index.html."""
        resp = client.get("/dashboard")
        assert resp.status_code == 200
        assert b"FinTrack" in resp.data

    def test_rota_aninhada_do_frontend_serve_o_spa(self, client):
        resp = client.get("/gastos/2026/06")
        assert resp.status_code == 200
        assert b"FinTrack" in resp.data

    def test_pagina_de_redefinir_senha_continua_funcionando(self, client):
        resp = client.get("/redefinir-senha?token=abc")
        assert resp.status_code == 200
        assert b"Nova senha" in resp.data

    def test_caminho_comecando_com_api_nao_vira_spa(self, client):
        """Regressão: /api/... nunca pode devolver HTML do SPA."""
        resp = client.get("/api/v1/rota-inexistente")
        assert resp.status_code == 404
        assert resp.is_json

    def test_palavra_apiario_nao_e_confundida_com_api(self, client):
        """O prefixo reservado é 'api/', não qualquer coisa começando com 'api'."""
        resp = client.get("/apiario")
        assert resp.status_code == 200
        assert b"FinTrack" in resp.data


class TestJWTHandlers:

    def test_token_ausente(self, client):
        resp = client.get("/api/v1/gastos/")
        assert resp.status_code == 401
        assert resp.get_json()["codigo"] == "AUTH_REQUIRED"

    def test_token_malformado(self, client):
        resp = client.get("/api/v1/gastos/",
                          headers={"Authorization": "Bearer abc.def.ghi"})
        assert resp.status_code == 422
        assert resp.get_json()["codigo"] == "INVALID_TOKEN"

    def test_token_expirado(self, client, app, usuario):
        """O frontend usa o código TOKEN_EXPIRED para disparar o refresh."""
        with app.app_context():
            token = create_access_token(
                identity=str(usuario.id),
                expires_delta=timedelta(seconds=-1),   # já nasce expirado
            )

        resp = client.get("/api/v1/gastos/",
                          headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 401
        assert resp.get_json()["codigo"] == "TOKEN_EXPIRED"


class TestSecurityHeaders:

    def test_headers_presentes_em_resposta_de_api(self, client, auth_headers):
        resp = client.get("/api/v1/categorias/", headers=auth_headers)

        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"]        == "DENY"
        assert resp.headers["Referrer-Policy"]        == "strict-origin-when-cross-origin"
        assert "frame-ancestors 'none'" in resp.headers["Content-Security-Policy"]

    def test_headers_presentes_mesmo_em_erro(self, client):
        resp = client.get("/api/v1/nao-existe-isso")
        assert resp.headers["X-Content-Type-Options"] == "nosniff"


class TestErroInesperado:
    """
    O handler genérico de Exception re-levanta em DEBUG (para o traceback
    aparecer em dev) e devolve JSON 500 genérico em produção.
    """

    def _app_producao(self):
        app = create_app({
            "TESTING":                 True,
            "DEBUG":                   False,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "JWT_SECRET_KEY":          "test-jwt-secret-chave-com-mais-de-32-bytes",
            "SECRET_KEY":              "test-secret-chave-com-mais-de-32-bytes",
            "RATELIMIT_ENABLED":       False,
            "GROQ_API_KEY":            "",
        })
        app.config["PROPAGATE_EXCEPTIONS"] = False

        @app.route("/boom")
        def boom():
            raise RuntimeError("falha interna com detalhe sensível")

        return app

    def test_excecao_vira_json_500_generico(self):
        app = self._app_producao()
        resp = app.test_client().get("/boom")

        assert resp.status_code == 500
        assert resp.get_json()["codigo"] == "INTERNAL_ERROR"

    def test_500_nao_vaza_detalhe_da_excecao(self):
        app = self._app_producao()
        resp = app.test_client().get("/boom")

        assert "sensível" not in resp.get_data(as_text=True)


class TestHTTPExceptionGenerica:
    """
    Regressão: o handler de Exception casava também as HTTPException (que
    herdam de Exception), então todo erro HTTP sem handler próprio virava
    500 INTERNAL_ERROR — erro do cliente registrado como falha do servidor.
    """

    @pytest.fixture
    def app_com_rotas_de_erro(self):
        app = create_app({
            "TESTING":                 True,
            "DEBUG":                   False,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "JWT_SECRET_KEY":          "test-jwt-secret-chave-com-mais-de-32-bytes",
            "SECRET_KEY":              "test-secret-chave-com-mais-de-32-bytes",
            "RATELIMIT_ENABLED":       False,
            "GROQ_API_KEY":            "",
        })
        app.config["PROPAGATE_EXCEPTIONS"] = False

        @app.route("/erro/400")
        def erro_400():
            raise BadRequest("corpo malformado")

        @app.route("/erro/413")
        def erro_413():
            raise RequestEntityTooLarge()

        @app.route("/erro/415")
        def erro_415():
            raise UnsupportedMediaType()

        return app

    @pytest.mark.parametrize(("rota", "status", "codigo"), [
        ("/erro/400", 400, "BAD_REQUEST"),
        ("/erro/413", 413, "PAYLOAD_TOO_LARGE"),
        ("/erro/415", 415, "UNSUPPORTED_MEDIA"),
    ])
    def test_status_e_codigo_preservados(self, app_com_rotas_de_erro, rota, status, codigo):
        resp = app_com_rotas_de_erro.test_client().get(rota)

        assert resp.status_code == status
        assert resp.get_json()["codigo"] == codigo

    def test_nao_vaza_a_descricao_interna_do_erro(self, app_com_rotas_de_erro):
        """A mensagem é a nossa, em pt-BR — não o texto passado ao BadRequest."""
        resp = app_com_rotas_de_erro.test_client().get("/erro/400")

        assert "malformado" not in resp.get_data(as_text=True)

    def test_redirect_de_barra_final_continua_redirecionando(self, client):
        """
        O handler não pode capturar RequestRedirect: /gastos (sem barra)
        precisa continuar redirecionando para /gastos/, não virar erro.
        """
        resp = client.get("/api/v1/gastos")
        assert resp.status_code == 308


class TestHealthCheck:

    def test_health_responde_ok(self, client):
        resp = client.get("/api/v1/health/")

        assert resp.status_code == 200
        assert resp.get_json() == {"status": "ok", "banco": "ok"}

    def test_health_nao_exige_autenticacao(self, client):
        """A sonda do Docker não tem token — não pode receber 401."""
        assert client.get("/api/v1/health/").status_code == 200


class TestAvisosDeConfiguracao:
    """
    Fora de dev, configuração incompleta de e-mail não derruba a app — mas
    precisa gritar no log de inicialização, senão o reset de senha falha em
    silêncio e ninguém descobre até um usuário reclamar.
    """

    def _criar(self, **extra):
        return create_app({
            "TESTING":                 False,
            "DEBUG":                   False,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "JWT_SECRET_KEY":          "test-jwt-secret-chave-com-mais-de-32-bytes",
            "SECRET_KEY":              "test-secret-chave-com-mais-de-32-bytes",
            "GROQ_API_KEY":            "",
            **extra,
        })

    def test_avisa_sem_smtp(self, caplog):
        with caplog.at_level("WARNING"):
            self._criar(MAIL_USERNAME="", FRONTEND_URL="https://fintrack.app")
        assert "MAIL_USERNAME" in caplog.text

    def test_avisa_frontend_url_local(self, caplog):
        with caplog.at_level("WARNING"):
            self._criar(MAIL_USERNAME="x@y.com", FRONTEND_URL="http://localhost:5000")
        assert "FRONTEND_URL" in caplog.text

    def test_configuracao_completa_nao_avisa(self, caplog):
        with caplog.at_level("WARNING"):
            self._criar(MAIL_USERNAME="x@y.com", FRONTEND_URL="https://fintrack.app")
        assert "MAIL_USERNAME" not in caplog.text
        assert "FRONTEND_URL" not in caplog.text

    def test_em_dev_nao_avisa(self, caplog):
        with caplog.at_level("WARNING"):
            self._criar(DEBUG=True, MAIL_USERNAME="", FRONTEND_URL="http://localhost:5000")
        assert "MAIL_USERNAME" not in caplog.text


class TestCorpoJsonInvalido:
    """
    JSON malformado (ou com bytes fora de UTF-8) não pode virar `{}` em
    silêncio: a resposta dizia "campo obrigatório ausente" para campos que
    o cliente tinha mandado, e o problema real ficava escondido.
    """

    def test_json_malformado_retorna_400_invalid_json(self, client, auth_headers):
        resp = client.post(
            "/api/v1/gastos/", data='{"descricao": ',
            headers={**auth_headers, "Content-Type": "application/json"},
        )
        assert resp.status_code == 400
        assert resp.get_json()["codigo"] == "INVALID_JSON"

    def test_bytes_fora_de_utf8_retorna_400_invalid_json(self, client, auth_headers):
        resp = client.post(
            "/api/v1/gastos/", data=b'{"descricao":"Almo\xe7o","valor":1,"categoria_id":1}',
            headers={**auth_headers, "Content-Type": "application/json"},
        )
        assert resp.status_code == 400
        assert resp.get_json()["codigo"] == "INVALID_JSON"

    def test_corpo_vazio_continua_validando_campos(self, client, auth_headers):
        resp = client.post("/api/v1/gastos/", headers=auth_headers)
        assert resp.status_code == 400
        assert resp.get_json()["codigo"] == "VALIDATION_ERROR"
