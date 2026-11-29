"""Testes de integração — /api/v1/conta (Minha conta)."""
import json
from datetime import date

import pytest

from app.extensions import db as _db
from app.models import (
    Alerta,
    Categoria,
    Gasto,
    Perfil,
    Receita,
    Recorrencia,
    Usuario,
)

URL = "/api/v1/conta/"


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _login(client, email="joao@teste.com", senha="Senha123") -> dict:
    return client.post("/api/v1/auth/login", json={"email": email, "senha": senha}).get_json()


class TestAutenticacao:

    @pytest.mark.parametrize("metodo, rota", [
        ("put", URL), ("post", URL + "senha"), ("get", URL + "exportar"), ("delete", URL),
    ])
    def test_rotas_exigem_token(self, client, metodo, rota):
        assert getattr(client, metodo)(rota, json={}).status_code == 401


class TestNome:

    def test_atualiza_nome_com_strip(self, client, auth_headers, usuario):
        resp = client.put(URL, json={"nome": "  João Pedro  "}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["nome"] == "João Pedro"
        assert _db.session.get(Usuario, usuario.id).nome == "João Pedro"

    @pytest.mark.parametrize("payload", [{}, {"nome": ""}, {"nome": "   "}, {"nome": "x" * 101}])
    def test_nome_invalido_e_400(self, client, auth_headers, payload):
        assert client.put(URL, json=payload, headers=auth_headers).status_code == 400

    def test_email_nao_pode_ser_trocado_por_aqui(self, client, auth_headers, usuario):
        client.put(URL, json={"nome": "Novo", "email": "x@y.com"}, headers=auth_headers)
        assert _db.session.get(Usuario, usuario.id).email == "joao@teste.com"


class TestTrocarSenha:

    def test_troca_e_devolve_tokens_que_funcionam(self, client, usuario):
        antigos = _login(client)
        resp = client.post(URL + "senha", json={"senha_atual": "Senha123", "nova_senha": "Nova4567"},
                           headers=_bearer(antigos["access_token"]))
        assert resp.status_code == 200
        novos = resp.get_json()
        assert client.get("/api/v1/auth/me", headers=_bearer(novos["access_token"])).status_code == 200

    def test_derruba_as_outras_sessoes(self, client, usuario):
        outra_sessao = _login(client)
        esta = _login(client)
        client.post(URL + "senha", json={"senha_atual": "Senha123", "nova_senha": "Nova4567"},
                    headers=_bearer(esta["access_token"]))

        assert client.get("/api/v1/auth/me",
                          headers=_bearer(outra_sessao["access_token"])).status_code == 401
        assert client.post("/api/v1/auth/refresh",
                           headers=_bearer(outra_sessao["refresh_token"])).status_code == 401

    def test_login_passa_a_usar_a_nova_senha(self, client, auth_headers, usuario):
        client.post(URL + "senha", json={"senha_atual": "Senha123", "nova_senha": "Nova4567"},
                    headers=auth_headers)
        assert client.post("/api/v1/auth/login", json={"email": "joao@teste.com",
                                                       "senha": "Senha123"}).status_code == 401
        assert "access_token" in _login(client, senha="Nova4567")

    def test_senha_atual_errada_e_400_e_nao_derruba_a_sessao(self, client, auth_headers, usuario):
        resp = client.post(URL + "senha", json={"senha_atual": "errada1", "nova_senha": "Nova4567"},
                           headers=auth_headers)
        assert resp.status_code == 400
        assert resp.get_json()["codigo"] == "SENHA_INCORRETA"
        assert client.get("/api/v1/auth/me", headers=auth_headers).status_code == 200

    def test_nova_senha_igual_a_atual_e_recusada(self, client, auth_headers):
        resp = client.post(URL + "senha", json={"senha_atual": "Senha123", "nova_senha": "Senha123"},
                           headers=auth_headers)
        assert resp.status_code == 400
        assert resp.get_json()["codigo"] == "SENHA_IGUAL"

    @pytest.mark.parametrize("nova", ["curta1", "semnumeros", "12345678"])
    def test_nova_senha_fraca_e_400(self, client, auth_headers, nova):
        resp = client.post(URL + "senha", json={"senha_atual": "Senha123", "nova_senha": nova},
                           headers=auth_headers)
        assert resp.status_code == 400


class TestExportar:

    def test_exporta_tudo_do_usuario_em_json(self, client, auth_headers, usuario, gasto_fixture):
        _db.session.add_all([
            Receita(usuario_id=usuario.id, descricao="Salário", valor=3000, data=date(2026, 6, 1)),
            Recorrencia(usuario_id=usuario.id, tipo="receita", descricao="Salário", valor=3000,
                        dia=1, inicio=date(2026, 6, 1)),
            Alerta(usuario_id=usuario.id, mensagem="cuidado", tipo="aviso"),
        ])
        _db.session.commit()

        resp = client.get(URL + "exportar", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.mimetype == "application/json"
        assert "attachment" in resp.headers["Content-Disposition"]
        assert resp.headers["Cache-Control"] == "no-store"

        dados = json.loads(resp.get_data(as_text=True))
        assert dados["usuario"]["email"] == "joao@teste.com"
        assert "senha_hash" not in json.dumps(dados)
        assert dados["perfil"] is not None
        assert len(dados["categorias"]) == 3
        assert [g["id"] for g in dados["gastos"]] == [gasto_fixture.id]
        assert dados["receitas"][0]["descricao"] == "Salário"
        assert len(dados["recorrencias"]) == 1
        assert dados["alertas"][0]["mensagem"] == "cuidado"

    def test_nao_inclui_dados_de_outro_usuario(self, client, auth_headers_outro, gasto_fixture):
        dados = json.loads(client.get(URL + "exportar", headers=auth_headers_outro).get_data(as_text=True))
        assert dados["usuario"]["email"] == "maria@teste.com"
        assert dados["gastos"] == []

    def test_sem_perfil_exporta_null(self, client, auth_headers, usuario):
        Perfil.query.filter_by(usuario_id=usuario.id).delete()
        _db.session.commit()
        dados = json.loads(client.get(URL + "exportar", headers=auth_headers).get_data(as_text=True))
        assert dados["perfil"] is None


class TestExcluir:

    def test_exclui_a_conta_e_tudo_em_cascata(self, client, auth_headers, usuario, gasto_fixture):
        uid = usuario.id
        _db.session.add_all([
            Receita(usuario_id=uid, descricao="Salário", valor=3000, data=date(2026, 6, 1)),
            Recorrencia(usuario_id=uid, tipo="gasto", descricao="Aluguel", valor=1000, dia=5,
                        inicio=date(2026, 6, 1), categoria_id=gasto_fixture.categoria_id),
            Alerta(usuario_id=uid, mensagem="cuidado", tipo="aviso"),
        ])
        _db.session.commit()

        resp = client.delete(URL, json={"senha": "Senha123"}, headers=auth_headers)
        assert resp.status_code == 200

        _db.session.expire_all()
        assert _db.session.get(Usuario, uid) is None
        for modelo in (Categoria, Gasto, Receita, Recorrencia, Alerta, Perfil):
            assert modelo.query.filter_by(usuario_id=uid).count() == 0

    def test_token_para_de_valer_depois(self, client, auth_headers, usuario):
        client.delete(URL, json={"senha": "Senha123"}, headers=auth_headers)
        assert client.get("/api/v1/auth/me", headers=auth_headers).status_code == 401

    def test_senha_errada_nao_exclui(self, client, auth_headers, usuario):
        resp = client.delete(URL, json={"senha": "errada"}, headers=auth_headers)
        assert resp.status_code == 400
        assert resp.get_json()["codigo"] == "SENHA_INCORRETA"
        assert _db.session.get(Usuario, usuario.id) is not None

    def test_sem_senha_e_400(self, client, auth_headers):
        assert client.delete(URL, json={}, headers=auth_headers).status_code == 400

    def test_nao_afeta_outro_usuario(self, client, auth_headers, outro_usuario, usuario):
        client.delete(URL, json={"senha": "Senha123"}, headers=auth_headers)
        assert _db.session.get(Usuario, outro_usuario.id) is not None
        assert Categoria.query.filter_by(usuario_id=outro_usuario.id).count() > 0


class TestUsuarioInativo:

    def test_conta_desativada_nao_e_encontrada(self, app, db, usuario):
        from app.exceptions import NotFoundError
        from app.services.conta_service import ContaService
        usuario.ativo = False
        _db.session.commit()
        with pytest.raises(NotFoundError):
            ContaService().atualizar_nome(usuario.id, "X")
