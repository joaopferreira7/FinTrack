"""Schemas de autenticação e usuário."""
import re
from marshmallow import Schema, fields, validate, validates, ValidationError
from app.constants import USER_NOME_MAX, USER_EMAIL_MAX, USER_SENHA_MIN, USER_SENHA_MAX

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegistroSchema(Schema):
    nome  = fields.Str(required=True,  validate=validate.Length(min=2, max=USER_NOME_MAX))
    email = fields.Email(required=True, validate=validate.Length(max=USER_EMAIL_MAX))
    senha = fields.Str(required=True,  validate=validate.Length(min=USER_SENHA_MIN, max=USER_SENHA_MAX),
                       load_only=True)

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


class LoginSchema(Schema):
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
