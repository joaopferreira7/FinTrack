"""Rotas de Gastos — API v1."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.api.deps import current_user_id, validate_body, validate_query
from app.extensions import limiter
from app.schemas.gasto import (
    ExportarQuerySchema,
    GastoCreateSchema,
    GastoListQuerySchema,
    GastoUpdateSchema,
)
from app.services.exportacao_service import ExportacaoService
from app.services.gasto_service import GastoService

gastos_bp = Blueprint("gastos", __name__)
_service  = GastoService()


@gastos_bp.route("/", methods=["GET"])
@jwt_required()
@validate_query(GastoListQuerySchema())
def listar(filtros: dict):
    """
    Lista gastos com filtros e paginação.

    Query params: mes, ano, categoria_id, q (busca na descrição), page, per_page
    """
    return jsonify(_service.listar(current_user_id(), **filtros)), 200


@gastos_bp.route("/exportar", methods=["GET"])
@jwt_required()
@limiter.limit("10 per minute")
@validate_query(ExportarQuerySchema())
def exportar(filtros: dict):
    """CSV (Excel pt-BR) com os mesmos filtros da listagem, sem paginação."""
    filtros.pop("page", None)
    filtros.pop("per_page", None)
    return ExportacaoService().gastos_csv(current_user_id(), **filtros)


@gastos_bp.route("/<int:id>", methods=["GET"])
@jwt_required()
def obter(id: int):
    """Retorna um gasto específico do usuário autenticado."""
    return jsonify(_service.obter(id, current_user_id())), 200


@gastos_bp.route("/", methods=["POST"])
@jwt_required()
@limiter.limit("60 per minute")
@validate_body(GastoCreateSchema())
def criar(dados: dict):
    """
    Registra novo gasto.

    Body: { descricao, valor, data?, categoria_id }
    """
    return jsonify(_service.criar(current_user_id(), dados)), 201


@gastos_bp.route("/<int:id>", methods=["PUT"])
@jwt_required()
@limiter.limit("60 per minute")
@validate_body(GastoUpdateSchema())
def atualizar(id: int, dados: dict):
    """Atualiza campos de um gasto existente."""
    return jsonify(_service.atualizar(id, current_user_id(), dados)), 200


@gastos_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def deletar(id: int):
    """Remove um gasto do usuário autenticado."""
    _service.deletar(id, current_user_id())
    return jsonify({"mensagem": "Gasto removido com sucesso."}), 200
