"""Rotas de Categorias — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_body
from app.extensions import limiter
from app.schemas.categoria import CategoriaCreateSchema, CategoriaUpdateSchema
from app.services.categoria_service import CategoriaService

categorias_bp = Blueprint("categorias", __name__)
_service      = CategoriaService()


@categorias_bp.route("/", methods=["GET"])
@jwt_required()
def listar():
    return jsonify(_service.listar(current_user_id())), 200


@categorias_bp.route("/<int:id>", methods=["GET"])
@jwt_required()
def obter(id: int):
    return jsonify(_service.obter(id, current_user_id())), 200


@categorias_bp.route("/", methods=["POST"])
@jwt_required()
@limiter.limit("30 per minute")
@validate_body(CategoriaCreateSchema())
def criar(dados: dict):
    return jsonify(_service.criar(current_user_id(), dados)), 201


@categorias_bp.route("/<int:id>", methods=["PUT"])
@jwt_required()
@limiter.limit("30 per minute")
@validate_body(CategoriaUpdateSchema())
def atualizar(id: int, dados: dict):
    return jsonify(_service.atualizar(id, current_user_id(), dados)), 200


@categorias_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def deletar(id: int):
    _service.deletar(id, current_user_id())
    return jsonify({"mensagem": "Categoria removida."}), 200
