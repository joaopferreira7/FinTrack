"""Rotas de Receitas — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_body, validate_query
from app.extensions import limiter
from app.schemas.receita import ReceitaCreateSchema, ReceitaListQuerySchema, ReceitaUpdateSchema
from app.services.exportacao_service import ExportacaoService
from app.services.receita_service import ReceitaService

receitas_bp = Blueprint("receitas", __name__)
_service    = ReceitaService()


@receitas_bp.route("/", methods=["GET"])
@jwt_required()
@validate_query(ReceitaListQuerySchema())
def listar(filtros: dict):
    """Query params: mes, ano, q, page, per_page"""
    return jsonify(_service.listar(current_user_id(), **filtros)), 200


@receitas_bp.route("/exportar", methods=["GET"])
@jwt_required()
@limiter.limit("10 per minute")
@validate_query(ReceitaListQuerySchema())
def exportar(filtros: dict):
    """CSV (Excel pt-BR) das receitas com os mesmos filtros da listagem."""
    filtros.pop("page", None)
    filtros.pop("per_page", None)
    return ExportacaoService().receitas_csv(current_user_id(), **filtros)


@receitas_bp.route("/<int:id>", methods=["GET"])
@jwt_required()
def obter(id: int):
    return jsonify(_service.obter(id, current_user_id())), 200


@receitas_bp.route("/", methods=["POST"])
@jwt_required()
@limiter.limit("60 per minute")
@validate_body(ReceitaCreateSchema())
def criar(dados: dict):
    """Body: { descricao, valor, data? }"""
    return jsonify(_service.criar(current_user_id(), dados)), 201


@receitas_bp.route("/<int:id>", methods=["PUT"])
@jwt_required()
@limiter.limit("60 per minute")
@validate_body(ReceitaUpdateSchema())
def atualizar(id: int, dados: dict):
    return jsonify(_service.atualizar(id, current_user_id(), dados)), 200


@receitas_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def deletar(id: int):
    _service.deletar(id, current_user_id())
    return jsonify({"mensagem": "Receita removida com sucesso."}), 200
