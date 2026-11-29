"""Schemas reutilizados por mais de um recurso."""
from marshmallow import fields, post_load, validate

from app.constants import GASTO_ANO_MIN
from app.schemas.base import BaseSchema
from app.utils import hoje_local


class PeriodoSchema(BaseSchema):
    """
    Mês/ano de referência, com o período atual como padrão.

    Dashboard e IA validavam isso à mão, cada um com sua própria cópia da
    faixa permitida. Centralizar aqui garante a mesma regra nos dois — e o
    erro sai no formato padrão da API, sem `if` dentro da rota.
    """
    mes = fields.Int(load_default=None, allow_none=True,
                     validate=validate.Range(min=1, max=12))
    ano = fields.Int(load_default=None, allow_none=True,
                     validate=validate.Range(min=GASTO_ANO_MIN, max=2100))

    @post_load
    def _usar_periodo_atual(self, data: dict, **_) -> dict:
        hoje = hoje_local()
        if data.get("mes") is None:
            data["mes"] = hoje.month
        if data.get("ano") is None:
            data["ano"] = hoje.year
        return data
