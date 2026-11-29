"""Schemas de validação de Receitas (a serialização é Receita.to_dict)."""
from marshmallow import fields

from app.schemas.lancamento import (
    LancamentoSchemaBase,
    ListagemQuerySchema,
    campo_descricao,
    campo_valor,
)


class ReceitaCreateSchema(LancamentoSchemaBase):
    descricao = campo_descricao(required=True)
    valor     = campo_valor(required=True)
    data      = fields.Date(required=False, load_default=None)


class ReceitaUpdateSchema(LancamentoSchemaBase):
    descricao = campo_descricao()
    valor     = campo_valor()
    data      = fields.Date()


class ReceitaListQuerySchema(ListagemQuerySchema):
    pass
