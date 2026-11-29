"""
Schema base da API.

Toda entrada da API (corpo JSON ou query string) ignora campos que não
declarou, em vez de rejeitar a requisição. São dois efeitos distintos:

  - segurança: um campo extra nunca chega ao model, então não existe
    mass assignment — `{"nome": "x", "usuario_id": 99}` perde o segundo;
  - robustez: parâmetros que o cliente acrescenta por conta própria
    (`?_=1698` de cache-busting, `?utm_source=...` de um link colado)
    não derrubam a chamada com 400.

Antes isto era um `class Meta: unknown = EXCLUDE` copiado em seis
schemas — e faltava justamente em GastoListQuerySchema e nos de auth,
onde um `?_=123` na listagem de gastos respondia
`{"erro": {"_": ["Unknown field."]}}`.
"""
from marshmallow import EXCLUDE, Schema

from app.schemas import mensagens  # noqa: F401 — traduz as mensagens padrão


class BaseSchema(Schema):
    error_messages = {"type": "Formato de entrada inválido."}

    class Meta:
        unknown = EXCLUDE
