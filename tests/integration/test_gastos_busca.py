"""Busca por texto e paginação na listagem de gastos."""

import pytest

from app.extensions import db as _db
from app.models import Gasto
from app.utils import hoje_local


@pytest.fixture
def varios_gastos(usuario, categoria_alimentacao):
    hoje = hoje_local()
    for desc in ["Almoço no restaurante", "ALMOÇO executivo", "Uber para casa", "Mercado"]:
        _db.session.add(Gasto(usuario_id=usuario.id, descricao=desc, valor=10,
                              data=hoje, categoria_id=categoria_alimentacao.id))
    _db.session.commit()
    return hoje


def _listar(client, headers, **params):
    resp = client.get("/api/v1/gastos/", query_string=params, headers=headers)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


class TestBusca:

    def test_busca_ignora_maiusculas(self, client, auth_headers, varios_gastos):
        dados = _listar(client, auth_headers, q="almoço")
        assert sorted(g["descricao"] for g in dados["data"]) == ["ALMOÇO executivo", "Almoço no restaurante"]

    def test_busca_por_trecho_do_meio(self, client, auth_headers, varios_gastos):
        dados = _listar(client, auth_headers, q="para")
        assert [g["descricao"] for g in dados["data"]] == ["Uber para casa"]

    def test_busca_combina_com_periodo(self, client, auth_headers, varios_gastos):
        outro_ano = varios_gastos.year - 1
        assert _listar(client, auth_headers, q="mercado", ano=outro_ano)["data"] == []

    def test_curingas_do_like_sao_literais(self, client, auth_headers, varios_gastos):
        """`%` e `_` digitados pelo usuário não podem virar curinga do SQL."""
        assert _listar(client, auth_headers, q="%")["data"] == []
        assert _listar(client, auth_headers, q="_")["data"] == []

    def test_busca_em_branco_lista_tudo(self, client, auth_headers, varios_gastos):
        assert _listar(client, auth_headers, q="   ")["meta"]["total"] == 4

    def test_busca_nao_ve_gastos_de_outro_usuario(
        self, client, auth_headers_outro, varios_gastos
    ):
        assert _listar(client, auth_headers_outro, q="almoço")["data"] == []

    def test_busca_longa_demais_e_recusada(self, client, auth_headers):
        resp = client.get("/api/v1/gastos/", query_string={"q": "x" * 201}, headers=auth_headers)
        assert resp.status_code == 400


class TestPaginacao:

    def test_segunda_pagina_traz_o_restante(self, client, auth_headers, varios_gastos):
        p1 = _listar(client, auth_headers, per_page=3, page=1)
        p2 = _listar(client, auth_headers, per_page=3, page=2)
        assert p1["meta"] == {"page": 1, "per_page": 3, "total": 4, "pages": 2}
        assert len(p1["data"]) == 3 and len(p2["data"]) == 1
        ids = {g["id"] for g in p1["data"]} | {g["id"] for g in p2["data"]}
        assert len(ids) == 4


def test_busca_por_texto_com_curinga_literal(client, auth_headers, usuario, categoria_alimentacao):
    _db.session.add(Gasto(usuario_id=usuario.id, descricao="desconto 50% loja_x", valor=1,
                          data=hoje_local(), categoria_id=categoria_alimentacao.id))
    _db.session.add(Gasto(usuario_id=usuario.id, descricao="desconto 500 lojaYx", valor=1,
                          data=hoje_local(), categoria_id=categoria_alimentacao.id))
    _db.session.commit()
    assert [g["descricao"] for g in _listar(client, auth_headers, q="50%")["data"]] == ["desconto 50% loja_x"]
    assert [g["descricao"] for g in _listar(client, auth_headers, q="a_x")["data"]] == ["desconto 50% loja_x"]


class TestAtualizacaoValidada:
    """O PUT tinha validação mais frouxa que o POST."""

    def test_descricao_em_branco_e_recusada(self, client, auth_headers, gasto_fixture):
        resp = client.put(f"/api/v1/gastos/{gasto_fixture.id}", json={"descricao": "   "},
                          headers=auth_headers)
        assert resp.status_code == 400

    def test_data_antiga_demais_e_recusada(self, client, auth_headers, gasto_fixture):
        resp = client.put(f"/api/v1/gastos/{gasto_fixture.id}", json={"data": "1999-12-31"},
                          headers=auth_headers)
        assert resp.status_code == 400
