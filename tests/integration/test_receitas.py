"""Testes de integração — /api/v1/receitas."""
from datetime import date

import pytest

from app.extensions import db as _db
from app.models import Receita
from app.utils import hoje_local

URL = "/api/v1/receitas/"


@pytest.fixture
def receita(usuario):
    r = Receita(usuario_id=usuario.id, descricao="Salário", valor=5000, data=hoje_local())
    _db.session.add(r)
    _db.session.commit()
    return r


class TestCriar:

    def test_cria_receita(self, client, auth_headers):
        resp = client.post(URL, json={"descricao": "Freela", "valor": 1200.5, "data": "2026-06-10"},
                           headers=auth_headers)
        assert resp.status_code == 201
        corpo = resp.get_json()
        assert corpo["descricao"] == "Freela"
        assert corpo["valor"] == 1200.5
        assert corpo["data"] == "2026-06-10"

    def test_data_padrao_e_hoje(self, client, auth_headers):
        resp = client.post(URL, json={"descricao": "Venda", "valor": 50}, headers=auth_headers)
        assert resp.get_json()["data"] == hoje_local().isoformat()

    @pytest.mark.parametrize("payload", [
        {"descricao": "", "valor": 10},
        {"descricao": "   ", "valor": 10},
        {"descricao": "X", "valor": 0},
        {"descricao": "X", "valor": -5},
        {"descricao": "X"},
        {"valor": 10},
    ])
    def test_payload_invalido_e_400(self, client, auth_headers, payload):
        resp = client.post(URL, json=payload, headers=auth_headers)
        assert resp.status_code == 400
        assert resp.get_json()["codigo"] == "VALIDATION_ERROR"

    def test_exige_autenticacao(self, client):
        assert client.post(URL, json={"descricao": "X", "valor": 1}).status_code == 401


class TestListar:

    def test_lista_do_periodo(self, client, auth_headers, usuario, receita):
        _db.session.add(Receita(usuario_id=usuario.id, descricao="Antiga", valor=1, data=date(2024, 1, 5)))
        _db.session.commit()
        hoje = hoje_local()

        resp = client.get(URL, query_string={"mes": hoje.month, "ano": hoje.year}, headers=auth_headers)
        dados = resp.get_json()
        assert [r["descricao"] for r in dados["data"]] == ["Salário"]
        assert dados["meta"]["total"] == 1

    def test_busca_por_texto(self, client, auth_headers, receita):
        resp = client.get(URL, query_string={"q": "salá"}, headers=auth_headers)
        assert [r["descricao"] for r in resp.get_json()["data"]] == ["Salário"]

    def test_isolamento_entre_usuarios(self, client, auth_headers_outro, receita):
        assert client.get(URL, headers=auth_headers_outro).get_json()["data"] == []


class TestObterAtualizarRemover:

    def test_obter(self, client, auth_headers, receita):
        resp = client.get(f"{URL}{receita.id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["descricao"] == "Salário"

    def test_atualizacao_parcial(self, client, auth_headers, receita):
        resp = client.put(f"{URL}{receita.id}", json={"valor": 5500}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["valor"] == 5500
        assert resp.get_json()["descricao"] == "Salário"

    def test_atualiza_descricao_e_data(self, client, auth_headers, receita):
        resp = client.put(f"{URL}{receita.id}", json={"descricao": " 13º ", "data": "2026-12-20"},
                          headers=auth_headers)
        assert resp.get_json()["descricao"] == "13º"
        assert resp.get_json()["data"] == "2026-12-20"

    def test_remover(self, client, auth_headers, receita):
        assert client.delete(f"{URL}{receita.id}", headers=auth_headers).status_code == 200
        assert client.get(f"{URL}{receita.id}", headers=auth_headers).status_code == 404

    @pytest.mark.parametrize("metodo", ["get", "put", "delete"])
    def test_receita_de_outro_usuario_e_404(self, client, auth_headers_outro, receita, metodo):
        kwargs = {"json": {"valor": 1}} if metodo == "put" else {}
        resp = getattr(client, metodo)(f"{URL}{receita.id}", headers=auth_headers_outro, **kwargs)
        assert resp.status_code == 404


class TestFiltrosParciais:

    def test_so_ano_filtra_o_ano_inteiro(self, client, auth_headers, usuario):
        _db.session.add_all([
            Receita(usuario_id=usuario.id, descricao="Jan", valor=10, data=date(2025, 1, 5)),
            Receita(usuario_id=usuario.id, descricao="Dez", valor=20, data=date(2025, 12, 5)),
            Receita(usuario_id=usuario.id, descricao="Outro ano", valor=30, data=date(2024, 6, 5)),
        ])
        _db.session.commit()
        resp = client.get(f"{URL}?ano=2025", headers=auth_headers)
        assert {r["descricao"] for r in resp.get_json()["data"]} == {"Jan", "Dez"}

    def test_so_mes_filtra_o_mes_em_qualquer_ano(self, client, auth_headers, usuario):
        _db.session.add_all([
            Receita(usuario_id=usuario.id, descricao="Mar 24", valor=10, data=date(2024, 3, 5)),
            Receita(usuario_id=usuario.id, descricao="Mar 25", valor=20, data=date(2025, 3, 5)),
            Receita(usuario_id=usuario.id, descricao="Abr 25", valor=30, data=date(2025, 4, 5)),
        ])
        _db.session.commit()
        resp = client.get(f"{URL}?mes=3", headers=auth_headers)
        assert {r["descricao"] for r in resp.get_json()["data"]} == {"Mar 24", "Mar 25"}
