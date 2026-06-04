"""
Serviço de Autenticação.

Lógica de negócio para registro, login e geração de tokens.
Sem dependência direta de Flask/HTTP — facilita testes unitários.
"""
from __future__ import annotations
import bcrypt
from flask_jwt_extended import create_access_token, create_refresh_token
from app.extensions import db
from app.models import Usuario, Categoria, Perfil
from app.exceptions import AuthError, ConflictError
from app.constants import DEFAULT_CATEGORIES


class AuthService:

    def registrar(self, nome: str, email: str, senha: str) -> dict:
        """
        Cria novo usuário com hash de senha e categorias padrão.
        Retorna tokens JWT prontos para uso.
        """
        email = email.strip().lower()

        if Usuario.query.filter_by(email=email).first():
            raise ConflictError(f"E-mail '{email}' já está cadastrado.")

        senha_hash = bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()

        usuario = Usuario(nome=nome.strip(), email=email, senha_hash=senha_hash)
        db.session.add(usuario)
        db.session.flush()  # gera usuario.id sem commitar ainda

        # Seed das categorias padrão para o novo usuário
        for cat_data in DEFAULT_CATEGORIES:
            db.session.add(Categoria(usuario_id=usuario.id, **cat_data))

        # Perfil financeiro inicial
        db.session.add(Perfil(usuario_id=usuario.id))

        db.session.commit()

        return self._gerar_tokens(usuario)

    def login(self, email: str, senha: str) -> dict:
        """Valida credenciais e retorna tokens JWT."""
        email   = email.strip().lower()
        usuario = Usuario.query.filter_by(email=email, ativo=True).first()

        if not usuario or not bcrypt.checkpw(senha.encode(), usuario.senha_hash.encode()):
            # Mesma mensagem para email inválido e senha errada (evita enumeração)
            raise AuthError("E-mail ou senha incorretos.")

        return self._gerar_tokens(usuario)

    def _gerar_tokens(self, usuario: Usuario) -> dict:
        identity = str(usuario.id)
        return {
            "access_token":  create_access_token(identity=identity),
            "refresh_token": create_refresh_token(identity=identity),
            "usuario":       usuario.to_dict(),
        }
