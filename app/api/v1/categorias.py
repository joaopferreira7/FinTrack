"""Rotas de Categorias — API v1."""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import ValidationError

from app.services.categoria_service import CategoriaService
from app.schemas.categoria import CategoriaCreateSchema, CategoriaUpdateSchema

categorias_bp = Blueprint("categorias", __name__)

_create_schema = CategoriaCreateSchema()
_update_schema = CategoriaUpdateSchema()
_service       = CategoriaService()


def _uid() -> int:
    return int(get_jwt_identity())


@categorias_bp.route("/", methods=["GET"])
@jwt_required()
def listar():
    return jsonify(_service.listar(_uid())), 200


@categorias_bp.route("/<int:id>", methods=["GET"])
@jwt_required()
def obter(id: int):
    return jsonify(_service.obter(id, _uid())), 200


@categorias_bp.route("/", methods=["POST"])
@jwt_required()
def criar():
    try:
        dados = _create_schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400
    return jsonify(_service.criar(_uid(), dados)), 201


@categorias_bp.route("/<int:id>", methods=["PUT"])
@jwt_required()
def atualizar(id: int):
    try:
        dados = _update_schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400
    return jsonify(_service.atualizar(id, _uid(), dados)), 200


@categorias_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def deletar(id: int):
    _service.deletar(id, _uid())
    return jsonify({"mensagem": "Categoria removida."}), 200
