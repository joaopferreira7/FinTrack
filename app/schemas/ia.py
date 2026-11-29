"""Schemas de validação das rotas de IA."""
from marshmallow import fields, post_load, pre_load, validate

from app.constants import (
    CAT_LIMITE_MAX,
    IA_MSG_MAX_LEN,
    OBJETIVOS_VALIDOS,
    SALARIO_MAX,
    SITUACOES_VALIDAS,
)
from app.schemas.base import BaseSchema
from app.schemas.common import PeriodoSchema


class AnalisarSchema(PeriodoSchema):
    """Body de POST /ia/analisar — apenas o período."""


class ChatSchema(PeriodoSchema):
    """Body de POST /ia/chat."""

    mensagem  = fields.Str(required=True,
                           validate=validate.Length(min=1, max=IA_MSG_MAX_LEN))
    historico = fields.List(fields.Dict(), load_default=list)

    @pre_load
    def _limpar_mensagem(self, data, **_):
        # Espaços em branco não são uma pergunta: normaliza antes de validar
        # para que "   " caia no min=1 em vez de passar como mensagem válida.
        if isinstance(data, dict) and isinstance(data.get("mensagem"), str):
            data = {**data, "mensagem": data["mensagem"].strip()}
        return data


class PerfilFinanceiroSchema(BaseSchema):
    """
    Dados de perfil enviados pelo onboarding — usados por duas rotas de IA.

    Os campos ficam como None quando ausentes (e não com um valor padrão):
    em /ia/aplicar-limites isso é o que distingue "não informado" de uma
    escolha real do usuário, e evita sobrescrever um perfil já preenchido.
    """
    salario  = fields.Float(load_default=None, allow_none=True,
                            validate=validate.Range(min=0, max=SALARIO_MAX))
    objetivo = fields.Str(load_default=None, allow_none=True,
                          validate=validate.OneOf(sorted(OBJETIVOS_VALIDOS)))
    situacao = fields.Str(load_default=None, allow_none=True,
                          validate=validate.OneOf(sorted(SITUACOES_VALIDAS)))


class SugerirLimitesSchema(PerfilFinanceiroSchema):
    """
    Body de POST /ia/sugerir-limites.

    Aqui, ao contrário de aplicar-limites, o prompt precisa de valores
    concretos — então os padrões são preenchidos.
    """

    @post_load
    def _preencher_padroes(self, data: dict, **_) -> dict:
        data["objetivo"] = data.get("objetivo") or "controlar"
        data["situacao"] = data.get("situacao") or "individual"
        return data


class AplicarLimitesSchema(PerfilFinanceiroSchema):
    """Body de POST /ia/aplicar-limites."""

    limites = fields.Dict(
        keys   = fields.Str(),
        values = fields.Float(validate=validate.Range(min=0, max=CAT_LIMITE_MAX)),
        required = True,
        validate = validate.Length(min=1),
        error_messages = {"required": "Nenhum limite informado."},
    )
