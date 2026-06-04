"""Rotas do Perfil financeiro — API v1."""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import ValidationError
from datetime import datetime

from app.extensions import db
from app.models import Perfil
from app.schemas.perfil import PerfilUpdateSchema, PerfilResponseSchema

perfil_bp      = Blueprint("perfil", __name__)
_update_schema = PerfilUpdateSchema()
_resp_schema   = PerfilResponseSchema()


def _uid() -> int:
    return int(get_jwt_identity())


def _get_or_create(usuario_id: int) -> Perfil:
    perfil = Perfil.query.filter_by(usuario_id=usuario_id).first()
    if not perfil:
        perfil = Perfil(usuario_id=usuario_id)
        db.session.add(perfil)
        db.session.commit()
    return perfil


@perfil_bp.route("/", methods=["GET"])
@jwt_required()
def obter():
    return jsonify(_resp_schema.dump(_get_or_create(_uid()))), 200


@perfil_bp.route("/", methods=["PUT"])
@jwt_required()
def atualizar():
    try:
        dados = _update_schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

    perfil = _get_or_create(_uid())
    for campo, valor in dados.items():
        setattr(perfil, campo, valor)
    perfil.atualizado_em = datetime.utcnow()
    db.session.commit()
    return jsonify(_resp_schema.dump(perfil)), 200
