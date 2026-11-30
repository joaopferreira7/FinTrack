"""Schemas de validação e serialização de Categorias."""
import re

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates

from app.constants import (
    CAT_ICONE_MAX,
    CAT_ICONE_MAX_BYTES,
    CAT_LIMITE_MAX,
    CAT_NOME_MAX,
    HEX_COLOR_PATTERN,
)
from app.schemas.base import BaseSchema

_HEX_RE = re.compile(HEX_COLOR_PATTERN)


class _CategoriaSchemaBase(BaseSchema):
    """Regras iguais para criar e editar."""

    @pre_load
    def _strip_nome(self, data, **_):
        # Antes de validar: "   " passava no min=1 e era gravado vazio.
        if isinstance(data, dict) and isinstance(data.get("nome"), str):
            data = {**data, "nome": data["nome"].strip()}
        return data

    @validates("cor")
    def validate_cor(self, value: str):
        if not _HEX_RE.match(value):
            raise ValidationError("Cor inválida. Use formato hexadecimal #RRGGBB.")

    @validates("icone")
    def validate_icone(self, value: str):
        if (not value or len(value) > CAT_ICONE_MAX
                or len(value.encode("utf-8")) > CAT_ICONE_MAX_BYTES):
            raise ValidationError("Ícone inválido. Use apenas um emoji.")


class CategoriaCreateSchema(_CategoriaSchemaBase):
    nome          = fields.Str(required=True,
                                validate=validate.Length(min=1, max=CAT_NOME_MAX))
    icone         = fields.Str(load_default="📦")
    cor           = fields.Str(load_default="#6b7280")
    limite_mensal = fields.Float(load_default=0,
                                  validate=validate.Range(min=0, max=CAT_LIMITE_MAX))


class CategoriaUpdateSchema(_CategoriaSchemaBase):
    nome          = fields.Str(validate=validate.Length(min=1, max=CAT_NOME_MAX))
    icone         = fields.Str()
    cor           = fields.Str()
    limite_mensal = fields.Float(validate=validate.Range(min=0, max=CAT_LIMITE_MAX))


class CategoriaResponseSchema(Schema):
    id            = fields.Int(dump_only=True)
    nome          = fields.Str()
    icone         = fields.Str()
    cor           = fields.Str()
    limite_mensal = fields.Float()
