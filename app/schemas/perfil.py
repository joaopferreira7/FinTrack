"""Schemas de validação e serialização do Perfil financeiro."""
from marshmallow import Schema, fields, validate

from app.constants import OBJETIVOS_VALIDOS, SALARIO_MAX, SITUACOES_VALIDAS
from app.schemas.base import BaseSchema


class PerfilUpdateSchema(BaseSchema):
    salario             = fields.Float(allow_none=True,
                                        validate=validate.Range(min=0, max=SALARIO_MAX))
    objetivo            = fields.Str(validate=validate.OneOf(list(OBJETIVOS_VALIDOS)))
    situacao            = fields.Str(validate=validate.OneOf(list(SITUACOES_VALIDAS)))
    onboarding_completo = fields.Bool()


class PerfilResponseSchema(Schema):
    salario             = fields.Float(allow_none=True)
    objetivo            = fields.Str()
    situacao            = fields.Str()
    onboarding_completo = fields.Bool()
