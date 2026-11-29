"""Testes de integração — /api/v1/recorrencias e geração ao listar."""
from datetime import date

import pytest

from app.models import Gasto, Receita, Recorrencia
from app.utils import hoje_local

URL = "/api/v1/recorrencias/"


def _criar(client, headers, **kw):
    payload = {"tipo": "gasto", "descricao": "Netflix", "valor": 55.9, "dia": 1}
    payload.update(kw)
    return client.post(URL, json=payload, headers=headers)


class TestCriar:

    def test_cria_gasto_recorrente(self, client, auth_headers, categoria_alimentacao):
        resp = _criar(client, auth_headers, categoria_id=categoria_alimentacao.id)
        assert resp.status_code == 201
        corpo = resp.get_json()
        assert (corpo["tipo"], corpo["dia"], corpo["ativo"]) == ("gasto", 1, True)
        assert corpo["categoria"]["nome"] == "Alimentação"
        assert corpo["inicio"] == hoje_local().isoformat()

    def test_inicio_no_passado_lanca_os_meses_atrasados(self, client, auth_headers, usuario):
        hoje = hoje_local()
        inicio = date(hoje.year - 1, hoje.month, 1)
        resp = _criar(client, auth_headers, tipo="receita", descricao="Salário", valor=5000,
                      dia=1, inicio=inicio.isoformat())
        assert resp.status_code == 201
        # 12 meses de um ano atrás até o mês atual, inclusive → 13 lançamentos
        assert Receita.query.filter_by(usuario_id=usuario.id).count() == 13

    def test_gasto_sem_categoria_e_400(self, client, auth_headers):
        resp = _criar(client, auth_headers)
        assert resp.status_code == 400
        assert "categoria_id" in resp.get_json()["erro"]

    def test_receita_ignora_categoria(self, client, auth_headers, categoria_alimentacao):
        resp = _criar(client, auth_headers, tipo="receita", categoria_id=categoria_alimentacao.id)
        assert resp.get_json()["categoria_id"] is None

    def test_categoria_de_outro_usuario_e_404(self, client, auth_headers_outro, categoria_alimentacao):
        resp = _criar(client, auth_headers_outro, categoria_id=categoria_alimentacao.id)
        assert resp.status_code == 404

    @pytest.mark.parametrize("campo, valor", [
        ("dia", 0), ("dia", 32), ("tipo", "transferencia"), ("valor", 0), ("inicio", "1990-01-01"),
    ])
    def test_campos_invalidos(self, client, auth_headers, categoria_alimentacao, campo, valor):
        resp = _criar(client, auth_headers, categoria_id=categoria_alimentacao.id, **{campo: valor})
        assert resp.status_code == 400
        assert campo in resp.get_json()["erro"]


class TestListarAtualizarRemover:

    @pytest.fixture
    def rec(self, client, auth_headers, categoria_alimentacao):
        return _criar(client, auth_headers, categoria_id=categoria_alimentacao.id, dia=28).get_json()

    def test_lista_so_as_do_usuario(self, client, auth_headers, auth_headers_outro, rec):
        assert [r["id"] for r in client.get(URL, headers=auth_headers).get_json()] == [rec["id"]]
        assert client.get(URL, headers=auth_headers_outro).get_json() == []

    def test_pausar(self, client, auth_headers, rec):
        resp = client.put(f"{URL}{rec['id']}", json={"ativo": False}, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["ativo"] is False

    def test_atualizar_valor_e_dia(self, client, auth_headers, rec):
        resp = client.put(f"{URL}{rec['id']}", json={"valor": 60, "dia": 15, "descricao": "Netflix 4K"},
                          headers=auth_headers)
        assert (resp.get_json()["valor"], resp.get_json()["dia"]) == (60, 15)

    def test_trocar_categoria(self, client, auth_headers, usuario, rec):
        from app.models import Categoria
        lazer = Categoria.query.filter_by(usuario_id=usuario.id, nome="Lazer").first()
        resp = client.put(f"{URL}{rec['id']}", json={"categoria_id": lazer.id}, headers=auth_headers)
        assert resp.get_json()["categoria"]["nome"] == "Lazer"

    def test_remover_mantem_lancamentos_ja_feitos(self, client, auth_headers, usuario, categoria_alimentacao):
        hoje = hoje_local()
        rec = _criar(client, auth_headers, categoria_id=categoria_alimentacao.id, dia=1,
                     inicio=date(hoje.year, hoje.month, 1).isoformat()).get_json()
        assert Gasto.query.filter_by(recorrencia_id=rec["id"]).count() == 1

        assert client.delete(f"{URL}{rec['id']}", headers=auth_headers).status_code == 200

        gastos = Gasto.query.filter_by(usuario_id=usuario.id).all()
        assert len(gastos) == 1 and gastos[0].recorrencia_id is None
        assert Recorrencia.query.count() == 0

    @pytest.mark.parametrize("metodo", ["put", "delete"])
    def test_de_outro_usuario_e_404(self, client, auth_headers_outro, rec, metodo):
        kwargs = {"json": {"valor": 1}} if metodo == "put" else {}
        resp = getattr(client, metodo)(f"{URL}{rec['id']}", headers=auth_headers_outro, **kwargs)
        assert resp.status_code == 404


class TestApagarCategoria:

    def test_apagar_categoria_apaga_suas_recorrencias(self, client, auth_headers, categoria_alimentacao):
        _criar(client, auth_headers, categoria_id=categoria_alimentacao.id)
        client.delete(f"/api/v1/categorias/{categoria_alimentacao.id}", headers=auth_headers)
        assert client.get(URL, headers=auth_headers).get_json() == []
