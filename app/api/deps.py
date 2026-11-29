"""
Dependências compartilhadas pelas rotas da API.

Antes deste módulo, cada rota repetia o mesmo bloco:

    def _uid() -> int:
        return int(get_jwt_identity())

    try:
        dados = _schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

Eram 5 cópias de `_uid()` e 10 do try/except — ruído que escondia a
regra de negócio de cada endpoint. Aqui isso vira dois decoradores.
"""
from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import request
from flask_jwt_extended import get_jwt_identity
from marshmallow import Schema

__all__ = ["current_user_id", "validate_body", "validate_query"]


def current_user_id() -> int:
    """ID do usuário autenticado. Só pode ser chamado sob @jwt_required()."""
    return int(get_jwt_identity())


def _inject(schema: Schema, source: Callable[[], Any], arg: str) -> Callable:
    """
    Fábrica dos decoradores: carrega `source()` pelo schema e injeta o
    resultado como argumento nomeado da view.

    ValidationError não é capturada aqui de propósito — o handler global
    registrado em create_app() a converte em 400 com o mesmo formato de
    erro de todas as outras falhas da API.
    """
    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            kwargs[arg] = schema.load(source())
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def validate_body(schema: Schema, arg: str = "dados") -> Callable:
    """Valida o corpo JSON da requisição e injeta o dict resultante."""
    return _inject(schema, lambda: request.get_json(silent=True) or {}, arg)


def validate_query(schema: Schema, arg: str = "filtros") -> Callable:
    """Valida a query string e injeta o dict resultante."""
    return _inject(schema, lambda: request.args, arg)
