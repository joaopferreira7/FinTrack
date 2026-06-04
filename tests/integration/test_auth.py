"""Testes de integração — autenticação."""
import pytest


class TestRegistro:

    def test_registro_sucesso(self, client):
        resp = client.post("/api/v1/auth/registro", json={
            "nome":  "Ana Silva",
            "email": "ana@teste.com",
            "senha": "Senha123",
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert "access_token"  in data
        assert "refresh_token" in data
        assert data["usuario"]["email"] == "ana@teste.com"
        assert "senha" not in data["usuario"]  # senha nunca volta na resposta

    def test_registro_email_duplicado(self, client, usuario):
        resp = client.post("/api/v1/auth/registro", json={
            "nome":  "Outro",
            "email": "joao@teste.com",  # já cadastrado pela fixture
            "senha": "Senha123",
        })
        assert resp.status_code == 409
        assert "código" in str(resp.get_json()).lower() or "erro" in resp.get_json()

    def test_registro_senha_fraca(self, client):
        resp = client.post("/api/v1/auth/registro", json={
            "nome":  "Teste",
            "email": "teste@email.com",
            "senha": "abc",  # muito curta e sem número
        })
        assert resp.status_code == 400

    def test_registro_email_invalido(self, client):
        resp = client.post("/api/v1/auth/registro", json={
            "nome":  "Teste",
            "email": "nao-e-um-email",
            "senha": "Senha123",
        })
        assert resp.status_code == 400

    def test_registro_campos_obrigatorios(self, client):
        resp = client.post("/api/v1/auth/registro", json={})
        assert resp.status_code == 400


class TestLogin:

    def test_login_sucesso(self, client, usuario):
        resp = client.post("/api/v1/auth/login", json={
            "email": "joao@teste.com",
            "senha": "Senha123",
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert "access_token"  in data
        assert "refresh_token" in data

    def test_login_senha_errada(self, client, usuario):
        resp = client.post("/api/v1/auth/login", json={
            "email": "joao@teste.com",
            "senha": "senhaerrada",
        })
        assert resp.status_code == 401
        # Mesma mensagem para email inválido e senha errada (anti-enumeração)
        assert "incorretos" in resp.get_json()["erro"].lower()

    def test_login_email_nao_cadastrado(self, client):
        resp = client.post("/api/v1/auth/login", json={
            "email": "naoexiste@teste.com",
            "senha": "Senha123",
        })
        assert resp.status_code == 401
        assert "incorretos" in resp.get_json()["erro"].lower()


class TestJWT:

    def test_rota_protegida_sem_token(self, client):
        resp = client.get("/api/v1/gastos/")
        assert resp.status_code == 401

    def test_rota_protegida_token_invalido(self, client):
        resp = client.get("/api/v1/gastos/",
                          headers={"Authorization": "Bearer token.invalido.aqui"})
        assert resp.status_code == 422

    def test_refresh_token(self, client, usuario):
        login = client.post("/api/v1/auth/login", json={
            "email": "joao@teste.com",
            "senha": "Senha123",
        })
        refresh_token = login.get_json()["refresh_token"]

        resp = client.post("/api/v1/auth/refresh",
                           headers={"Authorization": f"Bearer {refresh_token}"})
        assert resp.status_code == 200
        assert "access_token" in resp.get_json()

    def test_me(self, client, auth_headers):
        resp = client.get("/api/v1/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["email"] == "joao@teste.com"
