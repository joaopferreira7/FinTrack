"""Testes de integração — Dashboard e Alertas."""
from app.extensions import db as _db
from app.models import Alerta


class TestAutenticacao:

    def test_rotas_exigem_token(self, client):
        assert client.get("/api/v1/dashboard/").status_code        == 401
        assert client.get("/api/v1/dashboard/alertas").status_code == 401
        assert client.delete("/api/v1/dashboard/alertas/limpar").status_code == 401


class TestResumo:

    def test_resumo_de_mes_vazio(self, client, auth_headers):
        resp = client.get("/api/v1/dashboard/?mes=1&ano=2000", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["total_mes"]         == 0
        assert data["quantidade_gastos"] == 0

    def test_resumo_com_gastos(self, client, auth_headers, gastos_do_mes):
        resp = client.get(
            f"/api/v1/dashboard/?mes={gastos_do_mes['mes']}&ano={gastos_do_mes['ano']}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["total_mes"]         == gastos_do_mes["total"]
        assert data["quantidade_gastos"] == 5
        assert len(data["por_categoria"]) == 3
        assert len(data["por_dia"])       == 4

    def test_usa_mes_atual_por_padrao(self, client, auth_headers, gastos_do_mes):
        """Sem query params, cai no mês/ano corrente."""
        resp = client.get("/api/v1/dashboard/", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["total_mes"] == gastos_do_mes["total"]

    def test_mes_invalido_retorna_400(self, client, auth_headers):
        assert client.get(
            "/api/v1/dashboard/?mes=13&ano=2026", headers=auth_headers
        ).status_code == 400

    def test_ano_invalido_retorna_400(self, client, auth_headers):
        assert client.get(
            "/api/v1/dashboard/?mes=6&ano=1500", headers=auth_headers
        ).status_code == 400


class TestAlertas:

    def test_lista_vazia(self, client, auth_headers):
        resp = client.get("/api/v1/dashboard/alertas", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json() == []

    def test_lista_alertas(self, client, auth_headers, usuario):
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="estourou", tipo="critico"))
        _db.session.commit()

        resp = client.get("/api/v1/dashboard/alertas", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data) == 1
        assert data[0]["mensagem"] == "estourou"
        assert data[0]["lido"] is False

    def test_marcar_como_lido(self, client, auth_headers, usuario):
        alerta = Alerta(usuario_id=usuario.id, mensagem="pendente")
        _db.session.add(alerta)
        _db.session.commit()

        resp = client.patch(
            f"/api/v1/dashboard/alertas/{alerta.id}/lido", headers=auth_headers
        )
        assert resp.status_code == 200

        lista = client.get("/api/v1/dashboard/alertas", headers=auth_headers).get_json()
        assert lista[0]["lido"] is True

    def test_marcar_lido_inexistente_retorna_404(self, client, auth_headers):
        resp = client.patch("/api/v1/dashboard/alertas/99999/lido", headers=auth_headers)
        assert resp.status_code == 404

    def test_nao_marca_alerta_alheio(self, client, auth_headers_outro, usuario):
        alerta = Alerta(usuario_id=usuario.id, mensagem="do joao")
        _db.session.add(alerta)
        _db.session.commit()

        resp = client.patch(
            f"/api/v1/dashboard/alertas/{alerta.id}/lido", headers=auth_headers_outro
        )
        assert resp.status_code == 404

    def test_limpar_lidos(self, client, auth_headers, usuario):
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="lido",     lido=True))
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="pendente", lido=False))
        _db.session.commit()

        resp = client.delete("/api/v1/dashboard/alertas/limpar", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["removidos"] == 1

        restantes = client.get(
            "/api/v1/dashboard/alertas", headers=auth_headers
        ).get_json()
        assert len(restantes) == 1
        assert restantes[0]["mensagem"] == "pendente"


class TestAlertaGeradoPorGasto:
    """O alerta nasce como efeito colateral de criar um gasto que fura o limite."""

    def test_gasto_acima_de_80pct_gera_alerta_de_aviso(
        self, client, auth_headers, categoria_alimentacao
    ):
        # Limite de Alimentação = 800 → 700 são 87.5%
        client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "Compra grande",
            "valor":        700,
            "categoria_id": categoria_alimentacao.id,
        })

        alertas = client.get(
            "/api/v1/dashboard/alertas", headers=auth_headers
        ).get_json()
        assert len(alertas) == 1
        assert alertas[0]["tipo"] == "aviso"

    def test_gasto_acima_do_limite_gera_alerta_critico(
        self, client, auth_headers, categoria_alimentacao
    ):
        client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "Estouro",
            "valor":        900,
            "categoria_id": categoria_alimentacao.id,
        })

        alertas = client.get(
            "/api/v1/dashboard/alertas", headers=auth_headers
        ).get_json()
        assert alertas[0]["tipo"] == "critico"

    def test_gasto_dentro_do_limite_nao_gera_alerta(
        self, client, auth_headers, categoria_alimentacao
    ):
        client.post("/api/v1/gastos/", headers=auth_headers, json={
            "descricao":    "Compra pequena",
            "valor":        50,
            "categoria_id": categoria_alimentacao.id,
        })

        assert client.get(
            "/api/v1/dashboard/alertas", headers=auth_headers
        ).get_json() == []


class TestSaldoNoResumo:

    def test_resumo_traz_saldo_e_comparacao(self, client, auth_headers):
        client.post("/api/v1/receitas/", json={"descricao": "Salário", "valor": 2000,
                                               "data": "2026-06-05"}, headers=auth_headers)
        data = client.get("/api/v1/dashboard/?mes=6&ano=2026", headers=auth_headers).get_json()
        assert data["receitas_mes"] == 2000
        assert data["saldo"] == 2000
        assert data["mes_anterior"] == {"mes": 5, "ano": 2026, "total_mes": 0,
                                        "receitas_mes": 0, "saldo": 0}
        assert data["variacao_pct"] == {"gastos": None, "receitas": None}

    def test_saldo_isolado_por_usuario(self, client, auth_headers, auth_headers_outro):
        client.post("/api/v1/receitas/", json={"descricao": "Salário", "valor": 2000,
                                               "data": "2026-06-05"}, headers=auth_headers)
        data = client.get("/api/v1/dashboard/?mes=6&ano=2026", headers=auth_headers_outro).get_json()
        assert data["receitas_mes"] == 0
