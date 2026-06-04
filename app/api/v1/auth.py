"""
Rotas de autenticação — registro, login e refresh de token.

As rotas são finas: deserializam → chamam service → serializam.
Toda lógica de negócio fica no AuthService.
"""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity, create_access_token
from marshmallow import ValidationError

from app.services.auth_service import AuthService
from app.schemas.auth import RegistroSchema, LoginSchema
from app.extensions import limiter

auth_bp = Blueprint("auth", __name__)

_registro_schema = RegistroSchema()
_login_schema    = LoginSchema()
_service         = AuthService()


@auth_bp.route("/registro", methods=["POST"])
@limiter.limit("5 per minute")   # protege contra brute-force no registro
def registro():
    """
    Registra novo usuário.

    Body: { nome, email, senha }
    Retorna: { access_token, refresh_token, usuario }
    """
    try:
        dados = _registro_schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

    resultado = _service.registrar(**dados)
    return jsonify(resultado), 201


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")  # protege contra brute-force no login
def login():
    """
    Autentica usuário existente.

    Body: { email, senha }
    Retorna: { access_token, refresh_token, usuario }
    """
    try:
        dados = _login_schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return jsonify({"erro": e.messages, "codigo": "VALIDATION_ERROR"}), 400

    resultado = _service.login(**dados)
    return jsonify(resultado), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)  # exige refresh_token, não access_token
def refresh():
    """
    Gera novo access_token usando o refresh_token.
    Permite que o frontend renove a sessão sem pedir login novamente.
    """
    identity     = get_jwt_identity()
    access_token = create_access_token(identity=identity)
    return jsonify({"access_token": access_token}), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    """Retorna dados do usuário autenticado."""
    from app.models import Usuario
    usuario_id = int(get_jwt_identity())
    usuario    = Usuario.query.get_or_404(usuario_id)
    return jsonify(usuario.to_dict()), 200
