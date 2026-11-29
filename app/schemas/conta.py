"""Schemas da página "Minha conta"."""
from marshmallow import ValidationError, fields, validate, validates

from app.constants import USER_NOME_MAX, USER_SENHA_MAX, USER_SENHA_MIN
from app.schemas.auth import validar_forca_senha
from app.schemas.base import BaseSchema


class ContaUpdateSchema(BaseSchema):
    nome = fields.Str(required=True, validate=validate.Length(min=2, max=USER_NOME_MAX))

    @validates("nome")
    def _nome_nao_vazio(self, value: str):
        if len(value.strip()) < 2:
            raise ValidationError("Nome deve ter pelo menos 2 caracteres.")


class TrocarSenhaSchema(BaseSchema):
    senha_atual = fields.Str(required=True, load_only=True,
                             validate=validate.Length(max=USER_SENHA_MAX))
    nova_senha  = fields.Str(
        required=True, load_only=True,
        validate=[validate.Length(min=USER_SENHA_MIN, max=USER_SENHA_MAX), validar_forca_senha],
    )


class ExcluirContaSchema(BaseSchema):
    senha = fields.Str(required=True, load_only=True, validate=validate.Length(max=USER_SENHA_MAX))
