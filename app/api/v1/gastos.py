"""Rotas de Gastos — API v1."""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import ValidationError

from app.services.gasto_service import GastoService
from app.schemas.gasto import GastoCreateSchema, GastoUpdateSchema, GastoListQuerySchema

gastos_bp = Blueprint("gastos", __name__)

_create_schema = GastoCreateSchema()
_update_schema = GastoUpdateSchema()
_query_schema  = GastoListQuerySchema()
_service       = GastoService()


def _uid() -> int:
    return int(get_jwt_identity())


@gastos_bp.route("/", methods=["GET"])
@jwt_required()
def listar():
    """
    Lista gastos com filtros e paginação.

    Query params: mes, ano, categoria_id, page, per_page
    """
    try:
        filtros = _query_schema.load(request.args)
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

    resultado = _service.listar(_uid(), **filtros)
    return jsonify(resultado), 200


@gastos_bp.route("/<int:id>", methods=["GET"])
@jwt_required()
def obter(id: int):
    """Retorna um gasto específico do usuário autenticado."""
    return jsonify(_service.obter(id, _uid())), 200


@gastos_bp.route("/", methods=["POST"])
@jwt_required()
def criar():
    """
    Registra novo gasto.

    Body: { descricao, valor, data?, categoria_id }
    """
    try:
        dados = _create_schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

    gasto = _service.criar(_uid(), dados)
    return jsonify(gasto), 201


@gastos_bp.route("/<int:id>", methods=["PUT"])
@jwt_required()
def atualizar(id: int):
    """Atualiza campos de um gasto existente."""
    try:
        dados = _update_schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

    gasto = _service.atualizar(id, _uid(), dados)
    return jsonify(gasto), 200


@gastos_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def deletar(id: int):
    """Remove um gasto do usuário autenticado."""
    _service.deletar(id, _uid())
    return jsonify({"mensagem": "Gasto removido com sucesso."}), 200
