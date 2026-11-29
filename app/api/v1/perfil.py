"""Rotas do Perfil financeiro — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_body
from app.schemas.perfil import PerfilResponseSchema, PerfilUpdateSchema
from app.services.perfil_service import PerfilService

perfil_bp    = Blueprint("perfil", __name__)
_resp_schema = PerfilResponseSchema()
_service     = PerfilService()


@perfil_bp.route("/", methods=["GET"])
@jwt_required()
def obter():
    return jsonify(_resp_schema.dump(_service.obter(current_user_id()))), 200


@perfil_bp.route("/", methods=["PUT"])
@jwt_required()
@validate_body(PerfilUpdateSchema())
def atualizar(dados: dict):
    return jsonify(_resp_schema.dump(_service.atualizar(current_user_id(), dados))), 200
