"""Rotas do Dashboard — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_query
from app.schemas.common import PeriodoSchema
from app.services.dashboard_service import DashboardService

dashboard_bp = Blueprint("dashboard", __name__)
_service     = DashboardService()


@dashboard_bp.route("/", methods=["GET"])
@jwt_required()
@validate_query(PeriodoSchema())
def resumo(filtros: dict):
    """
    Resumo financeiro mensal.

    Query params: mes (int), ano (int) — padrão: mês/ano atual
    """
    return jsonify(_service.resumo_mensal(current_user_id(), **filtros)), 200


@dashboard_bp.route("/alertas", methods=["GET"])
@jwt_required()
def listar_alertas():
    return jsonify(_service.listar_alertas(current_user_id())), 200


@dashboard_bp.route("/alertas/<int:id>/lido", methods=["PATCH"])
@jwt_required()
def marcar_lido(id: int):
    _service.marcar_lido(id, current_user_id())
    return jsonify({"mensagem": "Alerta marcado como lido."}), 200


@dashboard_bp.route("/alertas/limpar", methods=["DELETE"])
@jwt_required()
def limpar_alertas():
    return jsonify({"removidos": _service.limpar_lidos(current_user_id())}), 200
