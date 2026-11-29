"""
Regras compartilhadas por gastos e receitas (e recorrências).

Antes, só GastoCreateSchema fazia strip da descrição e validava a faixa da
data; o GastoUpdateSchema aceitava `"descricao": "   "` (salvo vazio depois
do strip no service) e qualquer data. Centralizado aqui, criar e editar
seguem exatamente a mesma regra, e receitas herdam de graça.
"""
from datetime import date

from marshmallow import ValidationError, fields, post_load, pre_load, validate, validates

from app.constants import GASTO_ANO_MIN, GASTO_DESC_MAX, GASTO_DESC_MIN, GASTO_VALOR_MAX
from app.schemas.base import BaseSchema
from app.utils import hoje_local


def campo_descricao(**kw):
    return fields.Str(validate=validate.Length(min=GASTO_DESC_MIN, max=GASTO_DESC_MAX), **kw)


def campo_valor(**kw):
    return fields.Float(validate=validate.Range(min=0.01, max=GASTO_VALOR_MAX), **kw)


def validar_data_lancamento(value: date | None) -> None:
    """Faixa de datas aceita para lançamentos e para o início de recorrências."""
    if value is None:
        return
    if value.year < GASTO_ANO_MIN:
        raise ValidationError(f"Data não pode ser anterior a {GASTO_ANO_MIN}.")
    if value.year > hoje_local().year + 1:
        raise ValidationError("Data não pode ser no futuro distante.")


class DescricaoSchemaBase(BaseSchema):
    """Strip da descrição antes de validar."""

    @pre_load
    def _strip_descricao(self, data, **_):
        # Em @pre_load, não @validates: o marshmallow descarta o retorno de
        # validadores, então um strip ali nunca chegava ao dado carregado.
        if isinstance(data, dict) and isinstance(data.get("descricao"), str):
            data = {**data, "descricao": data["descricao"].strip()}
        return data


class LancamentoSchemaBase(DescricaoSchemaBase):
    """Descrição sem espaços nas pontas e data dentro da faixa aceitável."""

    @validates("data")
    def _validar_data(self, value: date | None, **_):
        validar_data_lancamento(value)


class ListagemQuerySchema(BaseSchema):
    """Filtros e paginação comuns às listagens de lançamentos."""
    mes      = fields.Int(validate=validate.Range(min=1, max=12))
    ano      = fields.Int(validate=validate.Range(min=GASTO_ANO_MIN, max=2100))
    q        = fields.Str(load_default=None, validate=validate.Length(max=GASTO_DESC_MAX))
    page     = fields.Int(load_default=1, validate=validate.Range(min=1))
    per_page = fields.Int(load_default=20, validate=validate.Range(min=1, max=100))

    @post_load
    def _busca_vazia_e_ausente(self, data: dict, **_) -> dict:
        texto = (data.get("q") or "").strip()
        data["q"] = texto or None
        return data
