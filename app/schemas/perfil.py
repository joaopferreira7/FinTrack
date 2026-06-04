"""Schemas de validação e serialização do Perfil financeiro."""
from marshmallow import Schema, fields, validate, validates, ValidationError, EXCLUDE
from app.constants import SALARIO_MAX, OBJETIVOS_VALIDOS, SITUACOES_VALIDAS


class PerfilUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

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
