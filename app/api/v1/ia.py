"""Rotas de IA — API v1."""
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import ValidationError as MarshmallowError

from app.services.ia_service import IAService
from app.extensions import limiter

ia_bp    = Blueprint("ia", __name__)
_service = IAService()


def _uid() -> int:
    return int(get_jwt_identity())


def _periodo():
    agora = datetime.utcnow()
    body  = request.get_json(silent=True) or {}
    mes   = int(body.get("mes", agora.month))
    ano   = int(body.get("ano", agora.year))
    if not (1 <= mes <= 12) or not (2000 <= ano <= 2100):
        return None, None, True
    return mes, ano, False


@ia_bp.route("/analisar", methods=["POST"])
@jwt_required()
@limiter.limit("5 per minute")
def analisar():
    mes, ano, erro = _periodo()
    if erro:
        return jsonify({"erro": "Mês ou ano inválido.", "codigo": "VALIDATION_ERROR"}), 400
    return jsonify(_service.analisar(_uid(), mes, ano)), 200


@ia_bp.route("/dica", methods=["GET"])
@jwt_required()
@limiter.limit("10 per minute")
def dica():
    return jsonify(_service.dica_do_dia(_uid())), 200


@ia_bp.route("/chat", methods=["POST"])
@jwt_required()
@limiter.limit("20 per minute")
def chat():
    body     = request.get_json(silent=True) or {}
    mes, ano, erro = _periodo()
    if erro:
        return jsonify({"erro": "Mês ou ano inválido.", "codigo": "VALIDATION_ERROR"}), 400

    mensagem  = str(body.get("mensagem", "")).strip()
    historico = body.get("historico", [])

    if not mensagem:
        return jsonify({"erro": "Mensagem vazia.", "codigo": "VALIDATION_ERROR"}), 400

    return jsonify(_service.chat(_uid(), mes, ano, mensagem, historico)), 200


@ia_bp.route("/sugerir-limites", methods=["POST"])
@jwt_required()
@limiter.limit("3 per minute")
def sugerir_limites():
    body = request.get_json(silent=True) or {}
    try:
        salario  = float(body["salario"]) if body.get("salario") else None
        objetivo = str(body.get("objetivo", "controlar"))
        situacao = str(body.get("situacao", "individual"))
    except (ValueError, TypeError):
        return jsonify({"erro": "Dados inválidos.", "codigo": "VALIDATION_ERROR"}), 400
    return jsonify(_service.sugerir_limites(_uid(), salario, objetivo, situacao)), 200


@ia_bp.route("/aplicar-limites", methods=["POST"])
@jwt_required()
def aplicar_limites():
    body    = request.get_json(silent=True) or {}
    limites = body.get("limites", {})
    if not limites:
        return jsonify({"erro": "Nenhum limite informado.", "codigo": "VALIDATION_ERROR"}), 400

    perfil_dados = {
        "salario":  body.get("salario"),
        "objetivo": body.get("objetivo"),
        "situacao": body.get("situacao"),
    }
    return jsonify(_service.aplicar_limites(_uid(), limites, perfil_dados)), 200
