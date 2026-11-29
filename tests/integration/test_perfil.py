"""Testes de integração — Perfil financeiro."""
from app.extensions import db as _db
from app.models import Perfil


class TestAutenticacao:

    def test_rotas_exigem_token(self, client):
        assert client.get("/api/v1/perfil/").status_code        == 401
        assert client.put("/api/v1/perfil/", json={}).status_code == 401


class TestObter:

    def test_retorna_perfil_do_usuario(self, client, auth_headers):
        resp = client.get("/api/v1/perfil/", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["objetivo"]            == "controlar"
        assert data["situacao"]            == "individual"
        assert data["onboarding_completo"] is False

    def test_cria_perfil_on_demand_se_nao_existir(self, client, auth_headers, usuario):
        """Usuário sem perfil não pode quebrar a rota — ela cria um vazio."""
        Perfil.query.filter_by(usuario_id=usuario.id).delete()
        _db.session.commit()

        resp = client.get("/api/v1/perfil/", headers=auth_headers)
        assert resp.status_code == 200
        assert Perfil.query.filter_by(usuario_id=usuario.id).first() is not None

    def test_nao_expoe_perfil_de_outro_usuario(
        self, client, auth_headers_outro, usuario
    ):
        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        perfil.salario = 9999
        _db.session.commit()

        resp = client.get("/api/v1/perfil/", headers=auth_headers_outro)
        assert resp.get_json()["salario"] != 9999


class TestAtualizar:

    def test_atualiza_campos(self, client, auth_headers):
        resp = client.put("/api/v1/perfil/", headers=auth_headers, json={
            "salario":             5000,
            "objetivo":            "investir",
            "situacao":            "casal",
            "onboarding_completo": True,
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["salario"]             == 5000
        assert data["objetivo"]            == "investir"
        assert data["situacao"]            == "casal"
        assert data["onboarding_completo"] is True

    def test_atualizacao_parcial(self, client, auth_headers):
        client.put("/api/v1/perfil/", headers=auth_headers, json={"salario": 3000})
        resp = client.put("/api/v1/perfil/", headers=auth_headers,
                          json={"objetivo": "dividas"})

        data = resp.get_json()
        assert data["objetivo"] == "dividas"
        assert data["salario"]  == 3000   # preservado

    def test_salario_pode_ser_nulo(self, client, auth_headers):
        resp = client.put("/api/v1/perfil/", headers=auth_headers,
                          json={"salario": None})
        assert resp.status_code == 200
        assert resp.get_json()["salario"] is None

    def test_objetivo_invalido_rejeitado(self, client, auth_headers):
        resp = client.put("/api/v1/perfil/", headers=auth_headers,
                          json={"objetivo": "ficar_rico_rapido"})
        assert resp.status_code == 400

    def test_situacao_invalida_rejeitada(self, client, auth_headers):
        resp = client.put("/api/v1/perfil/", headers=auth_headers,
                          json={"situacao": "republica"})
        assert resp.status_code == 400

    def test_salario_negativo_rejeitado(self, client, auth_headers):
        resp = client.put("/api/v1/perfil/", headers=auth_headers,
                          json={"salario": -100})
        assert resp.status_code == 400

    def test_salario_absurdo_rejeitado(self, client, auth_headers):
        resp = client.put("/api/v1/perfil/", headers=auth_headers,
                          json={"salario": 10_000_000})
        assert resp.status_code == 400

    def test_campos_desconhecidos_sao_ignorados(self, client, auth_headers):
        """Meta.unknown = EXCLUDE — não deve dar erro nem gravar lixo."""
        resp = client.put("/api/v1/perfil/", headers=auth_headers, json={
            "objetivo":   "investir",
            "campo_falso": "valor qualquer",
        })
        assert resp.status_code == 200
        assert "campo_falso" not in resp.get_json()

    def test_nao_altera_perfil_de_outro_usuario(
        self, client, auth_headers, auth_headers_outro, usuario
    ):
        client.put("/api/v1/perfil/", headers=auth_headers, json={"salario": 1000})
        client.put("/api/v1/perfil/", headers=auth_headers_outro, json={"salario": 2000})

        resp = client.get("/api/v1/perfil/", headers=auth_headers)
        assert resp.get_json()["salario"] == 1000
