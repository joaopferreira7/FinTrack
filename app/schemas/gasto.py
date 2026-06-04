"""Schemas de validação e serialização de Gastos."""
import re
from datetime import date
from marshmallow import Schema, fields, validate, validates, ValidationError, EXCLUDE
from app.constants import GASTO_DESC_MIN, GASTO_DESC_MAX, GASTO_VALOR_MAX, GASTO_ANO_MIN


class CategoriaEmbeddedSchema(Schema):
    id    = fields.Int()
    nome  = fields.Str()
    icone = fields.Str()
    cor   = fields.Str()


class GastoCreateSchema(Schema):
    """Validação para criação de um novo gasto."""
    class Meta:
        unknown = EXCLUDE  # ignora campos extras em vez de dar erro

    descricao    = fields.Str(required=True,
                               validate=validate.Length(min=GASTO_DESC_MIN, max=GASTO_DESC_MAX))
    valor        = fields.Float(required=True,
                                 validate=validate.Range(min=0.01, max=GASTO_VALOR_MAX))
    data         = fields.Date(required=False, load_default=None)
    categoria_id = fields.Int(required=True, validate=validate.Range(min=1))

    @validates("descricao")
    def strip_descricao(self, value: str):
        return value.strip()

    @validates("data")
    def validate_data_range(self, value: date | None):
        if value and value.year < GASTO_ANO_MIN:
            raise ValidationError(f"Data não pode ser anterior a {GASTO_ANO_MIN}.")
        if value and value.year > date.today().year + 1:
            raise ValidationError("Data não pode ser no futuro distante.")


class GastoUpdateSchema(Schema):
    """Validação para atualização parcial (PATCH/PUT) de um gasto."""
    class Meta:
        unknown = EXCLUDE

    descricao    = fields.Str(validate=validate.Length(min=GASTO_DESC_MIN, max=GASTO_DESC_MAX))
    valor        = fields.Float(validate=validate.Range(min=0.01, max=GASTO_VALOR_MAX))
    data         = fields.Date()
    categoria_id = fields.Int(validate=validate.Range(min=1))


class GastoResponseSchema(Schema):
    """Serialização da resposta — o que o cliente recebe."""
    id           = fields.Int(dump_only=True)
    descricao    = fields.Str()
    valor        = fields.Float()
    data         = fields.Date()
    categoria_id = fields.Int()
    categoria    = fields.Nested(CategoriaEmbeddedSchema, dump_only=True)
    criado_em    = fields.DateTime(dump_only=True)


class GastoListQuerySchema(Schema):
    """Parâmetros de query para listagem de gastos."""
    mes          = fields.Int(validate=validate.Range(min=1, max=12))
    ano          = fields.Int(validate=validate.Range(min=GASTO_ANO_MIN, max=2100))
    categoria_id = fields.Int(validate=validate.Range(min=1))
    page         = fields.Int(load_default=1, validate=validate.Range(min=1))
    per_page     = fields.Int(load_default=20, validate=validate.Range(min=1, max=100))
