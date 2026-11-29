"""Schemas de validação de Recorrências."""
from marshmallow import ValidationError, fields, validate, validates, validates_schema

from app.schemas.lancamento import (
    DescricaoSchemaBase,
    campo_descricao,
    campo_valor,
    validar_data_lancamento,
)


def _campo_dia(**kw):
    return fields.Int(validate=validate.Range(min=1, max=31), **kw)


class RecorrenciaCreateSchema(DescricaoSchemaBase):
    tipo         = fields.Str(required=True, validate=validate.OneOf(["gasto", "receita"]))
    descricao    = campo_descricao(required=True)
    valor        = campo_valor(required=True)
    dia          = _campo_dia(required=True)
    categoria_id = fields.Int(load_default=None, allow_none=True, validate=validate.Range(min=1))
    # A partir de quando lançar. Padrão: hoje (nada retroativo).
    inicio       = fields.Date(load_default=None)
    ativo        = fields.Bool(load_default=True)

    @validates_schema
    def _categoria_conforme_tipo(self, data: dict, **_):
        if data.get("tipo") == "gasto" and not data.get("categoria_id"):
            raise ValidationError("Gasto recorrente precisa de categoria.", "categoria_id")

    @validates("inicio")
    def _inicio_aceitavel(self, value, **_):
        validar_data_lancamento(value)


class RecorrenciaUpdateSchema(DescricaoSchemaBase):
    """O tipo não muda: trocar gasto por receita é outra recorrência."""
    descricao    = campo_descricao()
    valor        = campo_valor()
    dia          = _campo_dia()
    categoria_id = fields.Int(validate=validate.Range(min=1))
    ativo        = fields.Bool()
