"""Schemas de validação de Gastos (a serialização é Gasto.to_dict)."""
from marshmallow import fields, validate

from app.schemas.lancamento import (
    LancamentoSchemaBase,
    ListagemQuerySchema,
    campo_descricao,
    campo_valor,
)


class GastoCreateSchema(LancamentoSchemaBase):
    """Validação para criação de um novo gasto."""
    descricao    = campo_descricao(required=True)
    valor        = campo_valor(required=True)
    data         = fields.Date(required=False, load_default=None)
    categoria_id = fields.Int(required=True, validate=validate.Range(min=1))


class GastoUpdateSchema(LancamentoSchemaBase):
    """Atualização parcial: só os campos enviados mudam — com as mesmas regras da criação."""
    descricao    = campo_descricao()
    valor        = campo_valor()
    data         = fields.Date()
    categoria_id = fields.Int(validate=validate.Range(min=1))


class GastoListQuerySchema(ListagemQuerySchema):
    """Parâmetros de query para listagem de gastos."""
    categoria_id = fields.Int(validate=validate.Range(min=1))


class ExportarQuerySchema(ListagemQuerySchema):
    """Exportação: mesmos filtros da listagem, sem paginação."""
    categoria_id = fields.Int(validate=validate.Range(min=1))
