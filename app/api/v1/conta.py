"""Rotas da conta do usuário ("Minha conta") — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_body
from app.extensions import limiter
from app.schemas.conta import ContaUpdateSchema, ExcluirContaSchema, TrocarSenhaSchema
from app.services.conta_service import ContaService

conta_bp = Blueprint("conta", __name__)
_service = ContaService()


@conta_bp.route("/", methods=["PUT"])
@jwt_required()
@validate_body(ContaUpdateSchema())
def atualizar(dados: dict):
    """Body: { nome }"""
    return jsonify(_service.atualizar_nome(current_user_id(), dados["nome"])), 200


@conta_bp.route("/senha", methods=["POST"])
@jwt_required()
@limiter.limit("5 per minute")
@validate_body(TrocarSenhaSchema())
def trocar_senha(dados: dict):
    """Body: { senha_atual, nova_senha }. Devolve tokens novos; as outras sessões caem."""
    return jsonify(_service.trocar_senha(current_user_id(), **dados)), 200


@conta_bp.route("/exportar", methods=["GET"])
@jwt_required()
@limiter.limit("5 per minute")
def exportar():
    """Download de todos os dados do usuário em JSON."""
    return _service.exportar(current_user_id())


@conta_bp.route("/", methods=["DELETE"])
@jwt_required()
@limiter.limit("5 per minute")
@validate_body(ExcluirContaSchema())
def excluir(dados: dict):
    """Body: { senha }. Irreversível."""
    _service.excluir(current_user_id(), dados["senha"])
    return jsonify({"mensagem": "Conta excluída."}), 200
