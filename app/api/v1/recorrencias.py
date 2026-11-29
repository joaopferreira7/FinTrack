"""Rotas de Recorrências — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_body
from app.extensions import limiter
from app.schemas.recorrencia import RecorrenciaCreateSchema, RecorrenciaUpdateSchema
from app.services.recorrencia_service import RecorrenciaService

recorrencias_bp = Blueprint("recorrencias", __name__)
_service        = RecorrenciaService()


@recorrencias_bp.route("/", methods=["GET"])
@jwt_required()
def listar():
    return jsonify(_service.listar(current_user_id())), 200


@recorrencias_bp.route("/", methods=["POST"])
@jwt_required()
@limiter.limit("30 per minute")
@validate_body(RecorrenciaCreateSchema())
def criar(dados: dict):
    """Body: { tipo: gasto|receita, descricao, valor, dia, categoria_id? (gasto), inicio?, ativo? }"""
    return jsonify(_service.criar(current_user_id(), dados)), 201


@recorrencias_bp.route("/<int:id>", methods=["PUT"])
@jwt_required()
@limiter.limit("30 per minute")
@validate_body(RecorrenciaUpdateSchema())
def atualizar(id: int, dados: dict):
    return jsonify(_service.atualizar(id, current_user_id(), dados)), 200


@recorrencias_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def deletar(id: int):
    """Os lançamentos já feitos continuam; só param os próximos."""
    _service.deletar(id, current_user_id())
    return jsonify({"mensagem": "Recorrência removida."}), 200
