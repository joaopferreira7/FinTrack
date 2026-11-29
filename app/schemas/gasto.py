"""Schemas de validação e serialização de Gastos."""
from datetime import date

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates

from app.constants import GASTO_ANO_MIN, GASTO_DESC_MAX, GASTO_DESC_MIN, GASTO_VALOR_MAX
from app.schemas.base import BaseSchema


class CategoriaEmbeddedSchema(Schema):
    id    = fields.Int()
    nome  = fields.Str()
    icone = fields.Str()
    cor   = fields.Str()


class GastoCreateSchema(BaseSchema):
    """Validação para criação de um novo gasto."""
    descricao    = fields.Str(required=True,
                               validate=validate.Length(min=GASTO_DESC_MIN, max=GASTO_DESC_MAX))
    valor        = fields.Float(required=True,
                                 validate=validate.Range(min=0.01, max=GASTO_VALOR_MAX))
    data         = fields.Date(required=False, load_default=None)
    categoria_id = fields.Int(required=True, validate=validate.Range(min=1))

    @pre_load
    def strip_descricao(self, data, **_):
        # Era um @validates que retornava value.strip() — o marshmallow
        # descarta o retorno de validadores, então o strip nunca acontecia
        # e "   " passava pelo min de 1 caractere. Em @pre_load funciona.
        if isinstance(data, dict) and isinstance(data.get("descricao"), str):
            data = {**data, "descricao": data["descricao"].strip()}
        return data

    @validates("data")
    def validate_data_range(self, value: date | None):
        if value and value.year < GASTO_ANO_MIN:
            raise ValidationError(f"Data não pode ser anterior a {GASTO_ANO_MIN}.")
        if value and value.year > date.today().year + 1:
            raise ValidationError("Data não pode ser no futuro distante.")


class GastoUpdateSchema(BaseSchema):
    """Validação para atualização parcial (PATCH/PUT) de um gasto."""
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


class GastoListQuerySchema(BaseSchema):
    """Parâmetros de query para listagem de gastos."""
    mes          = fields.Int(validate=validate.Range(min=1, max=12))
    ano          = fields.Int(validate=validate.Range(min=GASTO_ANO_MIN, max=2100))
    categoria_id = fields.Int(validate=validate.Range(min=1))
    page         = fields.Int(load_default=1, validate=validate.Range(min=1))
    per_page     = fields.Int(load_default=20, validate=validate.Range(min=1, max=100))
