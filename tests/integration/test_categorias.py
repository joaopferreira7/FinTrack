"""Testes de integração — CRUD de Categorias."""


class TestAutenticacao:

    def test_todas_as_rotas_exigem_token(self, client, categoria_alimentacao):
        cid = categoria_alimentacao.id
        assert client.get("/api/v1/categorias/").status_code          == 401
        assert client.get(f"/api/v1/categorias/{cid}").status_code    == 401
        assert client.post("/api/v1/categorias/", json={}).status_code == 401
        assert client.put(f"/api/v1/categorias/{cid}", json={}).status_code == 401
        assert client.delete(f"/api/v1/categorias/{cid}").status_code == 401


class TestListar:

    def test_lista_categorias_padrao(self, client, auth_headers):
        resp = client.get("/api/v1/categorias/", headers=auth_headers)
        assert resp.status_code == 200
        assert [c["nome"] for c in resp.get_json()] == [
            "Alimentação", "Lazer", "Transporte"
        ]

    def test_nao_vaza_categorias_entre_usuarios(self, client, auth_headers_outro):
        resp = client.get("/api/v1/categorias/", headers=auth_headers_outro)
        assert len(resp.get_json()) == 1


class TestObter:

    def test_obtem_categoria_propria(self, client, auth_headers, categoria_alimentacao):
        resp = client.get(
            f"/api/v1/categorias/{categoria_alimentacao.id}", headers=auth_headers
        )
        assert resp.status_code == 200
        assert resp.get_json()["nome"] == "Alimentação"

    def test_categoria_alheia_retorna_404(
        self, client, auth_headers_outro, categoria_alimentacao
    ):
        resp = client.get(
            f"/api/v1/categorias/{categoria_alimentacao.id}", headers=auth_headers_outro
        )
        assert resp.status_code == 404


class TestCriar:

    def test_cria_categoria_valida(self, client, auth_headers):
        resp = client.post("/api/v1/categorias/", headers=auth_headers, json={
            "nome":          "Assinaturas",
            "icone":         "📺",
            "cor":           "#abcdef",
            "limite_mensal": 120.50,
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["nome"]          == "Assinaturas"
        assert data["limite_mensal"] == 120.50

    def test_nome_duplicado_retorna_409(self, client, auth_headers):
        resp = client.post("/api/v1/categorias/", headers=auth_headers,
                           json={"nome": "Alimentação"})
        assert resp.status_code == 409

    def test_nome_obrigatorio(self, client, auth_headers):
        resp = client.post("/api/v1/categorias/", headers=auth_headers, json={})
        assert resp.status_code == 400

    def test_nome_vazio_rejeitado(self, client, auth_headers):
        resp = client.post("/api/v1/categorias/", headers=auth_headers,
                           json={"nome": ""})
        assert resp.status_code == 400

    def test_cor_invalida_rejeitada(self, client, auth_headers):
        resp = client.post("/api/v1/categorias/", headers=auth_headers,
                           json={"nome": "Teste", "cor": "vermelho"})
        assert resp.status_code == 400

    def test_limite_negativo_rejeitado(self, client, auth_headers):
        resp = client.post("/api/v1/categorias/", headers=auth_headers,
                           json={"nome": "Teste", "limite_mensal": -10})
        assert resp.status_code == 400


class TestAtualizar:

    def test_atualiza_categoria(self, client, auth_headers, categoria_alimentacao):
        resp = client.put(
            f"/api/v1/categorias/{categoria_alimentacao.id}",
            headers=auth_headers,
            json={"nome": "Comida", "limite_mensal": 950},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["nome"]          == "Comida"
        assert data["limite_mensal"] == 950

    def test_renomear_para_existente_retorna_409(
        self, client, auth_headers, categoria_alimentacao
    ):
        resp = client.put(
            f"/api/v1/categorias/{categoria_alimentacao.id}",
            headers=auth_headers,
            json={"nome": "Lazer"},
        )
        assert resp.status_code == 409

    def test_nao_atualiza_categoria_alheia(
        self, client, auth_headers_outro, categoria_alimentacao
    ):
        resp = client.put(
            f"/api/v1/categorias/{categoria_alimentacao.id}",
            headers=auth_headers_outro,
            json={"nome": "Hackeada"},
        )
        assert resp.status_code == 404

    def test_cor_invalida_rejeitada(self, client, auth_headers, categoria_alimentacao):
        resp = client.put(
            f"/api/v1/categorias/{categoria_alimentacao.id}",
            headers=auth_headers,
            json={"cor": "#GGGGGG"},
        )
        assert resp.status_code == 400


class TestDeletar:

    def test_deleta_categoria_propria(self, client, auth_headers, categoria_alimentacao):
        cid  = categoria_alimentacao.id
        resp = client.delete(f"/api/v1/categorias/{cid}", headers=auth_headers)
        assert resp.status_code == 200

        assert client.get(
            f"/api/v1/categorias/{cid}", headers=auth_headers
        ).status_code == 404

    def test_nao_deleta_categoria_alheia(
        self, client, auth_headers_outro, categoria_alimentacao
    ):
        resp = client.delete(
            f"/api/v1/categorias/{categoria_alimentacao.id}", headers=auth_headers_outro
        )
        assert resp.status_code == 404
