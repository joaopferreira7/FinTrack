"""Schemas de validação e serialização de Categorias."""
import re

from marshmallow import Schema, ValidationError, fields, validate, validates

from app.constants import CAT_LIMITE_MAX, CAT_NOME_MAX, HEX_COLOR_PATTERN
from app.schemas.base import BaseSchema

_HEX_RE = re.compile(HEX_COLOR_PATTERN)


class CategoriaCreateSchema(BaseSchema):
    nome          = fields.Str(required=True,
                                validate=validate.Length(min=1, max=CAT_NOME_MAX))
    icone         = fields.Str(load_default="📦")
    cor           = fields.Str(load_default="#6b7280")
    limite_mensal = fields.Float(load_default=0,
                                  validate=validate.Range(min=0, max=CAT_LIMITE_MAX))

    @validates("cor")
    def validate_cor(self, value: str):
        if not _HEX_RE.match(value):
            raise ValidationError("Cor inválida. Use formato hexadecimal #RRGGBB.")

    @validates("icone")
    def validate_icone(self, value: str):
        if len(value.encode("utf-8")) > 16:
            raise ValidationError("Ícone inválido. Use apenas um emoji.")


class CategoriaUpdateSchema(BaseSchema):
    nome          = fields.Str(validate=validate.Length(min=1, max=CAT_NOME_MAX))
    icone         = fields.Str()
    cor           = fields.Str()
    limite_mensal = fields.Float(validate=validate.Range(min=0, max=CAT_LIMITE_MAX))

    @validates("cor")
    def validate_cor(self, value: str):
        if value and not _HEX_RE.match(value):
            raise ValidationError("Cor inválida. Use formato hexadecimal #RRGGBB.")


class CategoriaResponseSchema(Schema):
    id            = fields.Int(dump_only=True)
    nome          = fields.Str()
    icone         = fields.Str()
    cor           = fields.Str()
    limite_mensal = fields.Float()
