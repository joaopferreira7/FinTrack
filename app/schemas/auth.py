"""Schemas de autenticação, incluindo recuperação de senha."""
import re

from marshmallow import Schema, ValidationError, fields, validate, validates

from app.constants import USER_EMAIL_MAX, USER_NOME_MAX, USER_SENHA_MAX, USER_SENHA_MIN
from app.schemas.base import BaseSchema

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegistroSchema(BaseSchema):
    nome  = fields.Str(required=True, validate=validate.Length(min=2, max=USER_NOME_MAX))
    email = fields.Email(required=True, validate=validate.Length(max=USER_EMAIL_MAX))
    senha = fields.Str(required=True, validate=validate.Length(min=USER_SENHA_MIN, max=USER_SENHA_MAX), load_only=True)

    @validates("email")
    def validate_email(self, value: str):
        if not _EMAIL_RE.match(value):
            raise ValidationError("Formato de e-mail inválido.")

    @validates("senha")
    def validate_senha_strength(self, value: str):
        if not any(c.isdigit() for c in value):
            raise ValidationError("Senha deve conter pelo menos um número.")
        if not any(c.isalpha() for c in value):
            raise ValidationError("Senha deve conter pelo menos uma letra.")


class LoginSchema(BaseSchema):
    email = fields.Email(required=True)
    senha = fields.Str(required=True, load_only=True)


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
        if not any(c.isdigit() for c in value):
            raise ValidationError("Senha deve conter pelo menos um número.")
        if not any(c.isalpha() for c in value):
            raise ValidationError("Senha deve conter pelo menos uma letra.")
