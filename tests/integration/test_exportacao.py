"""Testes de integração — exportação CSV de gastos e receitas."""
import csv
import io
from datetime import date

import pytest

from app.extensions import db as _db
from app.models import Gasto, Receita
from app.services.exportacao_service import celula_segura


def _ler_csv(resp):
    texto = resp.get_data(as_text=True)
    assert texto.startswith("﻿"), "sem BOM o Excel quebra os acentos"
    return list(csv.reader(io.StringIO(texto[1:]), delimiter=";"))


@pytest.fixture
def lancamentos(usuario, categoria_alimentacao):
    _db.session.add_all([
        Gasto(usuario_id=usuario.id, descricao="Almoço", valor=1234.5, data=date(2026, 6, 10),
              categoria_id=categoria_alimentacao.id),
        Gasto(usuario_id=usuario.id, descricao="=HYPERLINK(\"http://mal.example\")", valor=1,
              data=date(2026, 6, 11), categoria_id=categoria_alimentacao.id),
        Gasto(usuario_id=usuario.id, descricao="Ano passado", valor=9, data=date(2025, 6, 10),
              categoria_id=categoria_alimentacao.id),
        Receita(usuario_id=usuario.id, descricao="Salário", valor=5000, data=date(2026, 6, 5)),
    ])
    _db.session.commit()


class TestGastosCsv:

    def test_formato_excel_brasileiro(self, client, auth_headers, lancamentos):
        resp = client.get("/api/v1/gastos/exportar?mes=6&ano=2026", headers=auth_headers)

        assert resp.status_code == 200
        assert resp.mimetype == "text/csv"
        assert 'filename="fintrack_gastos_2026-06.csv"' in resp.headers["Content-Disposition"]
        linhas = _ler_csv(resp)
        assert linhas[0] == ["Data", "Descrição", "Categoria", "Valor (R$)", "Recorrente"]
        assert linhas[1] == ["10/06/2026", "Almoço", "Alimentação", "1234,50", "não"]

    def test_formula_vira_texto(self, client, auth_headers, lancamentos):
        linhas = _ler_csv(client.get("/api/v1/gastos/exportar?mes=6&ano=2026", headers=auth_headers))
        assert linhas[2][1].startswith("'=")

    def test_filtro_por_ano_e_busca(self, client, auth_headers, lancamentos):
        linhas = _ler_csv(client.get("/api/v1/gastos/exportar?ano=2025&q=passado", headers=auth_headers))
        assert [linha[1] for linha in linhas[1:]] == ["Ano passado"]

    def test_filtro_por_categoria(self, client, auth_headers, lancamentos, categoria_alimentacao):
        url = f"/api/v1/gastos/exportar?categoria_id={categoria_alimentacao.id}"
        assert len(_ler_csv(client.get(url, headers=auth_headers))) == 4

    def test_sem_filtro_exporta_tudo_com_data_no_nome(self, client, auth_headers, lancamentos):
        resp = client.get("/api/v1/gastos/exportar", headers=auth_headers)
        assert len(_ler_csv(resp)) == 4
        assert "fintrack_gastos_20" in resp.headers["Content-Disposition"]

    def test_so_exporta_do_proprio_usuario(self, client, auth_headers_outro, lancamentos):
        assert len(_ler_csv(client.get("/api/v1/gastos/exportar", headers=auth_headers_outro))) == 1

    def test_exige_autenticacao(self, client):
        assert client.get("/api/v1/gastos/exportar").status_code == 401


class TestReceitasCsv:

    def test_exporta_receitas(self, client, auth_headers, lancamentos):
        resp = client.get("/api/v1/receitas/exportar?ano=2026", headers=auth_headers)
        assert 'filename="fintrack_receitas_2026.csv"' in resp.headers["Content-Disposition"]
        assert _ler_csv(resp)[1:] == [["05/06/2026", "Salário", "5000,00", "não"]]


@pytest.mark.parametrize("entrada, saida", [
    ("=1+1", "'=1+1"), ("+55", "'+55"), ("-2", "'-2"), ("@SUM(A1)", "'@SUM(A1)"),
    ("\tx", "'\tx"), ("normal", "normal"), (None, ""), (12.5, "12.5"),
])
def test_celula_segura(entrada, saida):
    assert celula_segura(entrada) == saida
