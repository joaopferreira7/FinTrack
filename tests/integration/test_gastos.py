"""Testes de integração — CRUD de Gastos."""
import pytest
from datetime import date


class TestListarGastos:

    def test_lista_vazia_novo_usuario(self, client, auth_headers):
        resp = client.get("/api/v1/gastos/", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["data"] == []
        assert "meta" in data
        assert data["meta"]["total"] == 0

    def test_lista_retorna_apenas_gastos_do_usuario(
        self, client, auth_headers, auth_headers_outro,
        gasto_fixture, categoria_alimentacao, app
    ):
        """Garante isolamento: usuário B não vê gastos do usuário A."""
        resp = client.get("/api/v1/gastos/", headers=auth_headers_outro)
        assert resp.status_code == 200
        assert resp.get_json()["meta"]["total"] == 0  # Maria não tem gastos

    def test_filtro_por_mes(self, client, auth_headers, gasto_fixture):
        mes_atual = date.today().month
        ano_atual = date.today().year

        resp = client.get(
            f"/api/v1/gastos/?mes={mes_atual}&ano={ano_atual}",
            headers=auth_headers
        )
        assert resp.status_code == 200
        assert resp.get_json()["meta"]["total"] >= 1

    def test_paginacao(self, client, auth_headers, usuario, categoria_alimentacao, app):
        """Cria 25 gastos e verifica paginação."""
        from app.extensions import db
        from app.models import Gasto
        with app.app_context():
            for i in range(25):
                db.session.add(Gasto(
                    usuario_id=usuario.id,
                    descricao=f"Gasto {i}",
                    valor=10.0 + i,
                    data=date.today(),
                    categoria_id=categoria_alimentacao.id,
                ))
            db.session.commit()

        resp = client.get("/api/v1/gastos/?page=1&per_page=10", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["data"]) == 10
        assert data["meta"]["total"] == 25
        assert data["meta"]["pages"] == 3


class TestCriarGasto:

    def test_cria_gasto_valido(self, client, auth_headers, categoria_alimentacao):
        resp = client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "Supermercado",
            "valor":        150.75,
            "data":         str(date.today()),
            "categoria_id": categoria_alimentacao.id,
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["descricao"] == "Supermercado"
        assert data["valor"]     == 150.75
        assert data["categoria"]["nome"] == "Alimentação"

    def test_valor_negativo_rejeitado(self, client, auth_headers, categoria_alimentacao):
        resp = client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "Teste",
            "valor":        -50.0,
            "data":         str(date.today()),
            "categoria_id": categoria_alimentacao.id,
        })
        assert resp.status_code == 400

    def test_valor_zero_rejeitado(self, client, auth_headers, categoria_alimentacao):
        resp = client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "Teste",
            "valor":        0,
            "data":         str(date.today()),
            "categoria_id": categoria_alimentacao.id,
        })
        assert resp.status_code == 400

    def test_descricao_vazia_rejeitada(self, client, auth_headers, categoria_alimentacao):
        resp = client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "",
            "valor":        10.0,
            "data":         str(date.today()),
            "categoria_id": categoria_alimentacao.id,
        })
        assert resp.status_code == 400

    def test_descricao_muito_longa_rejeitada(self, client, auth_headers, categoria_alimentacao):
        resp = client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "x" * 201,  # limite é 200
            "valor":        10.0,
            "data":         str(date.today()),
            "categoria_id": categoria_alimentacao.id,
        })
        assert resp.status_code == 400

    def test_categoria_de_outro_usuario_rejeitada(
        self, client, auth_headers, outro_usuario, app
    ):
        """Usuário A não pode criar gasto na categoria do usuário B."""
        from app.models import Categoria
        with app.app_context():
            cat_b = Categoria.query.filter_by(usuario_id=outro_usuario.id).first()
            resp  = client.post("/api/v1/gastos/", headers=auth_headers, json={
                "descricao":    "Tentativa",
                "valor":        10.0,
                "data":         str(date.today()),
                "categoria_id": cat_b.id,
            })
        assert resp.status_code == 404  # categoria não encontrada para este usuário


class TestAtualizarGasto:

    def test_atualiza_gasto_proprio(self, client, auth_headers, gasto_fixture):
        resp = client.put(
            f"/api/v1/gastos/{gasto_fixture.id}",
            headers=auth_headers,
            json={"descricao": "Nome atualizado", "valor": 99.99},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["descricao"] == "Nome atualizado"
        assert data["valor"]     == 99.99

    def test_nao_pode_atualizar_gasto_alheio(
        self, client, auth_headers_outro, gasto_fixture
    ):
        """Maria não pode editar gasto do João."""
        resp = client.put(
            f"/api/v1/gastos/{gasto_fixture.id}",
            headers=auth_headers_outro,
            json={"descricao": "Hackeado"},
        )
        assert resp.status_code == 404


class TestDeletarGasto:

    def test_deleta_gasto_proprio(self, client, auth_headers, gasto_fixture):
        resp = client.delete(
            f"/api/v1/gastos/{gasto_fixture.id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200

    def test_nao_pode_deletar_gasto_alheio(
        self, client, auth_headers_outro, gasto_fixture
    ):
        resp = client.delete(
            f"/api/v1/gastos/{gasto_fixture.id}",
            headers=auth_headers_outro,
        )
        assert resp.status_code == 404
