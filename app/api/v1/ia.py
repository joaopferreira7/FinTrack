"""Rotas de IA — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_body
from app.extensions import limiter
from app.schemas.ia import AnalisarSchema, AplicarLimitesSchema, ChatSchema, SugerirLimitesSchema
from app.services.ia_service import IAService

ia_bp    = Blueprint("ia", __name__)
_service = IAService()


@ia_bp.route("/analisar", methods=["POST"])
@jwt_required()
@limiter.limit("5 per minute")
@validate_body(AnalisarSchema())
def analisar(dados: dict):
    """Análise do mês pela IA. Body: { mes?, ano? }"""
    return jsonify(_service.analisar(current_user_id(), dados["mes"], dados["ano"])), 200


@ia_bp.route("/dica", methods=["GET"])
@jwt_required()
@limiter.limit("10 per minute")
def dica():
    """Dica financeira curta, personalizada pelo perfil do usuário."""
    return jsonify(_service.dica_do_dia(current_user_id())), 200


@ia_bp.route("/chat", methods=["POST"])
@jwt_required()
@limiter.limit("20 per minute")
@validate_body(ChatSchema())
def chat(dados: dict):
    """Conversa com a IA no contexto do mês. Body: { mensagem, historico?, mes?, ano? }"""
    return jsonify(_service.chat(
        current_user_id(),
        dados["mes"],
        dados["ano"],
        dados["mensagem"],
        dados["historico"],
    )), 200


@ia_bp.route("/sugerir-limites", methods=["POST"])
@jwt_required()
@limiter.limit("3 per minute")
@validate_body(SugerirLimitesSchema())
def sugerir_limites(dados: dict):
    """Sugere limites por categoria a partir do perfil financeiro."""
    return jsonify(_service.sugerir_limites(
        current_user_id(),
        dados["salario"],
        dados["objetivo"],
        dados["situacao"],
    )), 200


@ia_bp.route("/aplicar-limites", methods=["POST"])
@jwt_required()
@limiter.limit("10 per minute")
@validate_body(AplicarLimitesSchema())
def aplicar_limites(dados: dict):
    """Grava os limites aceitos e conclui o onboarding."""
    limites = dados.pop("limites")
    return jsonify(_service.aplicar_limites(current_user_id(), limites, dados)), 200
