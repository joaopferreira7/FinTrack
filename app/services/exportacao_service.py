"""
Exportação de lançamentos em CSV.

Formato do Excel brasileiro, que é onde o arquivo vai ser aberto:
  - separador `;` (o Excel pt-BR usa `,` como separador decimal);
  - valores com vírgula decimal: 1234,56;
  - BOM UTF-8 no início, senão o Excel abre "Alimentação" como "AlimentaÃ§Ã£o".

CSV injection: uma descrição como `=HYPERLINK(...)` viraria fórmula ao
abrir a planilha. Células que começam com = + - @ (ou tab/CR) recebem um
apóstrofo na frente e são lidas como texto.
"""
from __future__ import annotations

import csv
import io
from datetime import date

from flask import Response

from app.models import Gasto, Receita
from app.utils import contem_texto, hoje_local, intervalo_mes

_INICIO_PERIGOSO = ("=", "+", "-", "@", "\t", "\r")


def celula_segura(valor) -> str:
    texto = "" if valor is None else str(valor)
    return "'" + texto if texto.startswith(_INICIO_PERIGOSO) else texto


def _moeda(valor) -> str:
    return f"{float(valor):.2f}".replace(".", ",")


def _filtrar(query, modelo, mes, ano, q):
    if mes and ano:
        inicio, fim = intervalo_mes(mes, ano)
        query = query.filter(modelo.data >= inicio, modelo.data <= fim)
    elif ano:
        query = query.filter(modelo.data >= date(ano, 1, 1), modelo.data <= date(ano, 12, 31))
    if q:
        query = query.filter(contem_texto(modelo.descricao, q))
    return query.order_by(modelo.data, modelo.id)


def _nome_arquivo(prefixo: str, mes, ano) -> str:
    if mes and ano:
        return f"fintrack_{prefixo}_{ano}-{mes:02d}.csv"
    if ano:
        return f"fintrack_{prefixo}_{ano}.csv"
    return f"fintrack_{prefixo}_{hoje_local():%Y-%m-%d}.csv"


def _resposta_csv(cabecalho: list[str], linhas: list[list], arquivo: str) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(cabecalho)
    writer.writerows([[celula_segura(c) for c in linha] for linha in linhas])
    return Response(
        "﻿" + buffer.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{arquivo}"',
            "Cache-Control":       "no-store",
        },
    )


class ExportacaoService:

    def gastos_csv(self, usuario_id: int, mes=None, ano=None, q=None, categoria_id=None) -> Response:
        query = _filtrar(Gasto.query.filter_by(usuario_id=usuario_id), Gasto, mes, ano, q)
        if categoria_id:
            query = query.filter_by(categoria_id=categoria_id)
        linhas = [
            [g.data.strftime("%d/%m/%Y"), g.descricao, g.categoria.nome if g.categoria else "",
             _moeda(g.valor), "sim" if g.recorrencia_id else "não"]
            for g in query.all()
        ]
        return _resposta_csv(
            ["Data", "Descrição", "Categoria", "Valor (R$)", "Recorrente"],
            linhas, _nome_arquivo("gastos", mes, ano),
        )

    def receitas_csv(self, usuario_id: int, mes=None, ano=None, q=None) -> Response:
        query = _filtrar(Receita.query.filter_by(usuario_id=usuario_id), Receita, mes, ano, q)
        linhas = [
            [r.data.strftime("%d/%m/%Y"), r.descricao, _moeda(r.valor), "sim" if r.recorrencia_id else "não"]
            for r in query.all()
        ]
        return _resposta_csv(
            ["Data", "Descrição", "Valor (R$)", "Recorrente"],
            linhas, _nome_arquivo("receitas", mes, ano),
        )
