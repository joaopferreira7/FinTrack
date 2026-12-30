"""Schemas de autenticação, incluindo recuperação de senha."""
import re

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates

from app.constants import USER_EMAIL_MAX, USER_NOME_MAX, USER_SENHA_MAX, USER_SENHA_MIN
from app.schemas.base import BaseSchema

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validar_forca_senha(value: str) -> None:
    """Regra única de senha (registro, reset e troca): ao menos uma letra e um número."""
    if not any(c.isdigit() for c in value):
        raise ValidationError("Senha deve conter pelo menos um número.")
    if not any(c.isalpha() for c in value):
        raise ValidationError("Senha deve conter pelo menos uma letra.")


class RegistroSchema(BaseSchema):
    nome  = fields.Str(required=True, validate=validate.Length(min=2, max=USER_NOME_MAX))
    email = fields.Email(required=True, validate=validate.Length(max=USER_EMAIL_MAX))
    senha = fields.Str(required=True, validate=validate.Length(min=USER_SENHA_MIN, max=USER_SENHA_MAX), load_only=True)

    @pre_load
    def _strip_nome(self, data, **_):
        # Antes de validar: um nome só de espaços passava no min=2.
        if isinstance(data, dict) and isinstance(data.get("nome"), str):
            data = {**data, "nome": data["nome"].strip()}
        return data

    @validates("email")
    def validate_email(self, value: str):
        if not _EMAIL_RE.match(value):
            raise ValidationError("Formato de e-mail inválido.")

    @validates("senha")
    def validate_senha_strength(self, value: str):
        validar_forca_senha(value)


class LoginSchema(BaseSchema):
    email = fields.Email(required=True, validate=validate.Length(max=USER_EMAIL_MAX))
    senha = fields.Str(required=True, load_only=True, validate=validate.Length(max=USER_SENHA_MAX))


class TokenSchema(Schema):
    access_token  = fields.Str(dump_only=True)
    refresh_token = fields.Str(dump_only=True)
    usuario       = fields.Nested(lambda: UsuarioSchema(), dump_only=True)


class UsuarioSchema(Schema):
    id        = fields.Int(dump_only=True)
    email     = fields.Email(dump_only=True)
    nome      = fields.Str(dump_only=True)
    criado_em = fields.DateTime(dump_only=True)


class EsqueciSenhaSchema(BaseSchema):
    """Recebe apenas o e-mail para solicitar o reset."""
    email = fields.Email(required=True, validate=validate.Length(max=USER_EMAIL_MAX))


class RedefinirSenhaSchema(BaseSchema):
    """Recebe o token (vindo da URL) e a nova senha."""
    token      = fields.Str(required=True, validate=validate.Length(min=10, max=200))
    nova_senha = fields.Str(
        required=True,
        validate=validate.Length(min=USER_SENHA_MIN, max=USER_SENHA_MAX),
        load_only=True,
    )

    @validates("nova_senha")
    def validate_forca(self, value: str):
        validar_forca_senha(value)
