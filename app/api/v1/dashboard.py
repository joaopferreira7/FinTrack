"""Rotas do Dashboard — API v1."""
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.dashboard_service import DashboardService

dashboard_bp = Blueprint("dashboard", __name__)
_service     = DashboardService()


def _uid() -> int:
    return int(get_jwt_identity())


@dashboard_bp.route("/", methods=["GET"])
@jwt_required()
def resumo():
    """
    Resumo financeiro mensal.

    Query params: mes (int), ano (int) — padrão: mês/ano atual
    """
    agora = datetime.utcnow()
    mes   = request.args.get("mes", agora.month, type=int)
    ano   = request.args.get("ano", agora.year,  type=int)

    if not (1 <= mes <= 12) or not (2000 <= ano <= 2100):
        return jsonify({"erro": "Mês ou ano inválido.", "codigo": "VALIDATION_ERROR"}), 400

    return jsonify(_service.resumo_mensal(_uid(), mes, ano)), 200


@dashboard_bp.route("/alertas", methods=["GET"])
@jwt_required()
def listar_alertas():
    return jsonify(_service.listar_alertas(_uid())), 200


@dashboard_bp.route("/alertas/<int:id>/lido", methods=["PATCH"])
@jwt_required()
def marcar_lido(id: int):
    _service.marcar_lido(id, _uid())
    return jsonify({"mensagem": "Alerta marcado como lido."}), 200


@dashboard_bp.route("/alertas/limpar", methods=["DELETE"])
@jwt_required()
def limpar_alertas():
    qtd = _service.limpar_lidos(_uid())
    return jsonify({"removidos": qtd}), 200
