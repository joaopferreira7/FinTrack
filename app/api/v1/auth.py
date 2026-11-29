"""
Rotas de autenticação — registro, login, refresh, recuperação de senha.

Todas as rotas seguem o padrão:
  1. @validate_body(schema) valida o corpo e injeta `dados`
  2. Chamar o service
  3. Serializar e retornar resposta
Lógica de negócio NUNCA fica aqui.
"""
from flask import Blueprint, jsonify
from flask_jwt_extended import current_user, jwt_required

from app.api.deps import current_user_id, validate_body
from app.extensions import limiter
from app.schemas.auth import EsqueciSenhaSchema, LoginSchema, RedefinirSenhaSchema, RegistroSchema
from app.services.auth_service import AuthService

auth_bp = Blueprint("auth", __name__)

_service = AuthService()


@auth_bp.route("/registro", methods=["POST"])
@limiter.limit("5 per minute")
@validate_body(RegistroSchema())
def registro(dados: dict):
    """
    Registra novo usuário.

    Body: { nome, email, senha }
    Retorna 201: { access_token, refresh_token, usuario }
    """
    return jsonify(_service.registrar(**dados)), 201


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")
@validate_body(LoginSchema())
def login(dados: dict):
    """
    Autentica usuário existente.

    Body: { email, senha }
    Retorna 200: { access_token, refresh_token, usuario }
    """
    return jsonify(_service.login(**dados)), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """
    Renova o access_token usando o refresh_token.

    Header: Authorization: Bearer <refresh_token>
    Retorna 200: { access_token }

    `current_user` vem do user_lookup_loader, que já recusou o refresh se a
    conta foi desativada ou a senha redefinida — antes esta rota só olhava a
    assinatura e emitia tokens novos para qualquer uma das duas situações.
    """
    return jsonify({"access_token": _service.novo_access_token(current_user)}), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    """Retorna dados do usuário autenticado."""
    return jsonify(_service.obter_usuario(current_user_id())), 200


@auth_bp.route("/esqueci-senha", methods=["POST"])
@limiter.limit("3 per hour")   # Proteção crítica: evita spam de e-mails
@validate_body(EsqueciSenhaSchema())
def esqueci_senha(dados: dict):
    """
    Solicita link de recuperação de senha.

    Body: { email }
    Retorna 200: { mensagem }  — sempre, mesmo se e-mail não existir (anti-enumeração)

    Rate limit: 3 tentativas/hora por IP para evitar uso como ferramenta de spam.
    """
    # O service nunca lança exceção aqui (anti-enumeração)
    _service.solicitar_reset(email=dados["email"])

    return jsonify({
        "mensagem": (
            "Se este e-mail estiver cadastrado, você receberá um link de recuperação "
            "em instantes. Verifique também a caixa de spam."
        )
    }), 200


@auth_bp.route("/redefinir-senha", methods=["POST"])
@limiter.limit("5 per minute")
@validate_body(RedefinirSenhaSchema())
def redefinir_senha(dados: dict):
    """
    Redefine a senha usando o token recebido por e-mail.

    Body: { token, nova_senha }
    Retorna 200: { mensagem }
    """
    _service.redefinir_senha(token=dados["token"], nova_senha=dados["nova_senha"])

    return jsonify({
        "mensagem": "Senha redefinida com sucesso. Faça login com sua nova senha."
    }), 200
