"""
Testes das defesas transversais: cabeçalhos, limite de corpo e o login em
tempo constante.

São verificações baratas que quebram fácil numa refatoração distraída — um
`script-src` reaberto para aceitar um CDN, ou um `MAX_CONTENT_LENGTH`
removido "porque atrapalhava um teste", passam despercebidos sem isto.
"""
import json

import pytest


class TestContentSecurityPolicy:

    @pytest.fixture
    def csp(self, client):
        return client.get("/").headers["Content-Security-Policy"]

    def test_script_src_nao_aceita_origem_externa(self, csp):
        """Chart.js é servido pelo próprio app — nenhum CDN na política."""
        assert "script-src 'self';" in csp
        assert "cdn.jsdelivr.net" not in csp

    def test_script_src_nao_aceita_inline(self, csp):
        directiva = next(d for d in csp.split(";") if d.strip().startswith("script-src"))
        assert "unsafe-inline" not in directiva
        assert "unsafe-eval"   not in directiva

    def test_paginas_nao_podem_ser_embutidas(self, csp):
        assert "frame-ancestors 'none'" in csp

    def test_objetos_e_base_uri_bloqueados(self, csp):
        assert "object-src 'none'" in csp
        assert "base-uri 'none'"   in csp


class TestChartJsLocal:

    def test_index_referencia_o_arquivo_local(self, client):
        html = client.get("/").get_data(as_text=True)
        assert "cdn.jsdelivr.net" not in html
        assert "js/vendor/chart.umd.min.js" in html

    def test_arquivo_e_servido_pelo_app(self, client):
        resp = client.get("/static/js/vendor/chart.umd.min.js")
        assert resp.status_code == 200
        assert b"Chart.js v4.4.0" in resp.get_data()


class TestOutrosCabecalhos:

    def test_permissions_policy_nega_apis_nao_usadas(self, client):
        pp = client.get("/").headers["Permissions-Policy"]
        for api in ("geolocation", "microphone", "camera"):
            assert f"{api}=()" in pp

    def test_hsts_ausente_em_http(self, client):
        """Em http:// o header não pode sair — travaria localhost em https."""
        assert "Strict-Transport-Security" not in client.get("/").headers

    def test_hsts_presente_em_https(self, client):
        resp = client.get("/", base_url="https://fintrack.test")
        assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]


class TestLimiteDeCorpo:

    def test_corpo_gigante_vira_413(self, client, auth_headers):
        """
        Sem MAX_CONTENT_LENGTH o Flask lê o corpo inteiro na memória antes de
        qualquer validação — só o nginx do compose barrava, e ele não existe
        em dev nem num deploy sem proxy.
        """
        gigante = json.dumps({"mensagem": "x" * (2 * 1024 * 1024)})
        resp = client.post(
            "/api/v1/ia/chat", data=gigante, headers={**auth_headers, "Content-Type": "application/json"},
        )
        assert resp.status_code == 413

    def test_corpo_de_tamanho_normal_passa(self, client, auth_headers, categoria_alimentacao):
        resp = client.post("/api/v1/gastos/", json={
            "descricao": "Almoço", "valor": 30.0, "categoria_id": categoria_alimentacao.id,
        }, headers=auth_headers)
        assert resp.status_code == 201


class TestLoginTempoConstante:
    """
    O bcrypt precisa rodar mesmo quando o e-mail não existe. Antes, o
    caminho "usuário inexistente" retornava em microssegundos e o caminho
    "senha errada" pagava os ~100ms do bcrypt — a diferença dizia ao
    atacante quais e-mails estão cadastrados, apesar da mensagem genérica.
    """

    def test_bcrypt_roda_para_email_inexistente(self, client, usuario, monkeypatch):
        import app.services.auth_service as mod

        chamadas = []
        original = mod.bcrypt.checkpw
        monkeypatch.setattr(
            mod.bcrypt, "checkpw",
            lambda senha, hash_: chamadas.append(hash_) or original(senha, hash_),
        )

        client.post("/api/v1/auth/login", json={"email": "ninguem@teste.com", "senha": "Senha123"})
        assert len(chamadas) == 1, "checkpw foi pulado — o tempo de resposta denuncia a conta"
        assert chamadas[0] == mod._DUMMY_HASH.encode()

    def test_mesma_resposta_para_email_inexistente_e_senha_errada(self, client, usuario):
        inexistente = client.post("/api/v1/auth/login", json={"email": "ninguem@teste.com", "senha": "Senha123"})
        senha_errada = client.post("/api/v1/auth/login", json={"email": "joao@teste.com", "senha": "Errada123"})

        assert inexistente.status_code == senha_errada.status_code == 401
        assert inexistente.get_json() == senha_errada.get_json()
