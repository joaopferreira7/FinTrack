"""
Serviço de Autenticação.

Responsabilidades:
  - Registro de novos usuários
  - Login e geração de tokens JWT
  - Recuperação de senha: solicitar reset e redefinir com token
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

import bcrypt
from flask import current_app, render_template
from flask_jwt_extended import create_access_token, create_refresh_token
from flask_mail import Message

from app.constants import DEFAULT_CATEGORIES
from app.exceptions import (
    AuthError,
    ConflictError,
    ExternalServiceError,
    NotFoundError,
    ValidationError,
)
from app.extensions import db, mail
from app.models import Categoria, PasswordResetToken, Perfil, Usuario
from app.utils import utcnow


class AuthService:

    # ── Registro e Login ─────────────────────────────────

    def registrar(self, nome: str, email: str, senha: str) -> dict:
        """Cria novo usuário, categorias padrão e perfil. Retorna tokens JWT."""
        email = email.strip().lower()

        if Usuario.query.filter_by(email=email).first():
            raise ConflictError(f"E-mail '{email}' já está cadastrado.")

        senha_hash = bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()
        usuario    = Usuario(nome=nome.strip(), email=email, senha_hash=senha_hash)
        db.session.add(usuario)
        db.session.flush()

        for cat_data in DEFAULT_CATEGORIES:
            db.session.add(Categoria(usuario_id=usuario.id, **cat_data))
        db.session.add(Perfil(usuario_id=usuario.id))
        db.session.commit()

        return self._gerar_tokens(usuario)

    def login(self, email: str, senha: str) -> dict:
        """Valida credenciais e retorna tokens JWT."""
        email   = email.strip().lower()
        usuario = Usuario.query.filter_by(email=email, ativo=True).first()

        # O bcrypt roda mesmo sem usuário, contra o hash descartável abaixo.
        # Antes, um e-mail inexistente pulava a verificação e respondia em
        # microssegundos, enquanto um e-mail real pagava os ~100ms do bcrypt:
        # a diferença de tempo era um oráculo de enumeração de contas, e a
        # mensagem genérica não adiantava nada. Agora os dois caminhos custam
        # o mesmo.
        hash_alvo = usuario.senha_hash if usuario else _DUMMY_HASH
        senha_ok  = bcrypt.checkpw(senha.encode(), hash_alvo.encode())

        if not usuario or not senha_ok:
            raise AuthError("E-mail ou senha incorretos.")

        return self._gerar_tokens(usuario)

    def obter_usuario(self, usuario_id: int) -> dict:
        """Dados públicos do usuário autenticado."""
        usuario = Usuario.query.filter_by(id=usuario_id, ativo=True).first()
        if not usuario:
            raise NotFoundError("Usuário não encontrado.")
        return usuario.to_dict()

    # ── Recuperação de senha ──────────────────────────────

    def solicitar_reset(self, email: str) -> None:
        """
        Gera token de reset e envia e-mail.

        Segurança: sempre retorna sem erro, mesmo que o e-mail não exista.
        Isso previne enumeração de usuários (atacante não sabe se o e-mail
        está ou não cadastrado).

        Em desenvolvimento (MAIL_USERNAME vazio): imprime o link no console.
        Em produção: envia e-mail real via SMTP.
        """
        email   = email.strip().lower()
        usuario = Usuario.query.filter_by(email=email, ativo=True).first()

        if not usuario:
            # Retorna silenciosamente — não revela que o e-mail não existe
            return

        # Invalida todos os tokens anteriores deste usuário (evita tokens órfãos)
        PasswordResetToken.query.filter_by(
            usuario_id=usuario.id, usado=False
        ).update({"usado": True})

        # Gera token bruto e persiste apenas o hash
        token_bruto, token_hash = _gerar_token()

        expires_h = current_app.config.get("PASSWORD_RESET_EXPIRES_HOURS", 1)
        prt = PasswordResetToken(
            usuario_id = usuario.id,
            token_hash = token_hash,
            expira_em  = utcnow() + timedelta(hours=expires_h),
        )
        db.session.add(prt)
        db.session.commit()

        try:
            self._enviar_email_reset(usuario, token_bruto)
        except ExternalServiceError:
            # Já registrado no log. Propagar só aconteceria para e-mails
            # cadastrados, o que revelaria quais contas existem.
            return

    def redefinir_senha(self, token: str, nova_senha: str) -> None:
        """
        Valida o token e atualiza a senha do usuário.

        Fluxo de validação (ordem importa):
          1. Busca o token pelo hash (se não achar → inválido ou já usado)
          2. Verifica expiração
          3. Verifica flag 'usado'
          4. Verifica se o usuário ainda está ativo
          5. Atualiza senha e marca token como usado (atomicamente)
        """
        token_hash = _hash_token(token)

        prt = PasswordResetToken.query.filter_by(token_hash=token_hash).first()

        if not prt:
            raise ValidationError("Token inválido ou não encontrado.")

        if prt.usado:
            raise ValidationError("Este link já foi utilizado. Solicite um novo.")

        if prt.expirado:
            raise ValidationError(
                f"Link expirado (válido por {current_app.config.get('PASSWORD_RESET_EXPIRES_HOURS', 1)}h). "
                "Solicite um novo link."
            )

        usuario = db.session.get(Usuario, prt.usuario_id)
        if not usuario or not usuario.ativo:
            raise ValidationError("Usuário não encontrado ou inativo.")

        # Atualiza senha e marca token atomicamente — sem dois commits separados.
        # O token_version sobe junto: quem trocou a senha quase sempre trocou
        # porque a antiga vazou, e sem isto o access_token (30min) e o
        # refresh_token (30 dias) que o atacante já tivesse em mãos seguiriam
        # funcionando normalmente. Derrubar as sessões é parte do reset.
        usuario.senha_hash    = bcrypt.hashpw(nova_senha.encode(), bcrypt.gensalt()).decode()
        usuario.token_version = (usuario.token_version or 1) + 1
        prt.usado             = True
        db.session.commit()

        current_app.logger.info("Senha redefinida com sucesso para usuario_id=%s", usuario.id)

    # ── Helpers privados ──────────────────────────────────

    def _gerar_tokens(self, usuario: Usuario) -> dict:
        """
        Par de tokens do usuário.

        O claim `tv` carrega a geração das credenciais; o user_lookup_loader
        registrado em create_app() compara com o valor no banco a cada
        requisição e recusa tokens de uma geração anterior.
        """
        identity = str(usuario.id)
        claims   = {"tv": usuario.token_version}
        return {
            "access_token":  create_access_token(identity=identity, additional_claims=claims),
            "refresh_token": create_refresh_token(identity=identity, additional_claims=claims),
            "usuario":       usuario.to_dict(),
        }

    def novo_access_token(self, usuario: Usuario) -> str:
        """Access token novo a partir de um refresh já validado."""
        return create_access_token(
            identity=str(usuario.id), additional_claims={"tv": usuario.token_version}
        )

    def _enviar_email_reset(self, usuario: Usuario, token_bruto: str) -> None:
        """
        Envia e-mail com o link de reset.
        Se MAIL_USERNAME não estiver configurado, imprime o link no console
        (modo desenvolvimento — facilita testes sem configurar SMTP).
        """
        base_url = current_app.config.get("FRONTEND_URL", "http://localhost:5000")
        link     = f"{base_url}/redefinir-senha?token={token_bruto}"

        if not current_app.config.get("MAIL_USERNAME"):
            if not current_app.config.get("DEBUG"):
                # Produção sem SMTP: o token é uma credencial e não pode ir
                # para o log. A resposta ao cliente segue genérica.
                current_app.logger.error(
                    "Reset de senha solicitado, mas o SMTP não está configurado "
                    "(MAIL_USERNAME vazio): nenhum e-mail foi enviado."
                )
                return

            # ── Modo DEV: link no console ────────────────
            borda = "=" * 65
            current_app.logger.info(borda)
            current_app.logger.info("  LINK DE RECUPERAÇÃO DE SENHA  (modo desenvolvimento)")
            current_app.logger.info("  Para: %s", usuario.email)
            current_app.logger.info("  Link: %s", link)
            current_app.logger.info("  Expira em: 1 hora")
            current_app.logger.info(borda)
            return

        # ── Modo PRODUÇÃO: envia e-mail real ─────────────
        try:
            html_body = render_template(
                "email_reset_senha.html",
                nome=usuario.nome,
                link=link,
                horas=current_app.config.get("PASSWORD_RESET_EXPIRES_HOURS", 1),
            )
            msg = Message(
                subject  = "FinTrack — Recuperação de Senha",
                recipients = [usuario.email],
                html     = html_body,
            )
            mail.send(msg)
            current_app.logger.info("E-mail de reset enviado para %s", usuario.email)
        except Exception as e:
            current_app.logger.error("Falha ao enviar e-mail de reset: %s", e)
            raise ExternalServiceError(
                "Não foi possível enviar o e-mail. Verifique as configurações de SMTP."
            ) from e


# ── Hash descartável usado no login em tempo constante ────
# Gerado uma vez na importação: bcrypt.gensalt() é caro e o valor nunca
# precisa mudar — nenhuma senha real será comparada com ele.
_DUMMY_HASH = bcrypt.hashpw(b"senha-que-nao-existe", bcrypt.gensalt()).decode()


# ── Funções utilitárias de token ──────────────────────────

def _gerar_token() -> tuple[str, str]:
    """
    Gera par (token_bruto, token_hash).

    - token_bruto : enviado na URL do e-mail (nunca salvo no banco)
    - token_hash  : SHA-256 do bruto (salvo no banco para consulta)

    Por que SHA-256 e não bcrypt?
    bcrypt não é determinístico (salt diferente a cada hash), então não é
    possível buscar por hash no banco. SHA-256 é determinístico, seguro para
    tokens aleatórios de uso único e permite WHERE token_hash = sha256(input).
    """
    token_bruto = secrets.token_urlsafe(32)   # 43 chars URL-safe, 256 bits de entropia
    return token_bruto, _hash_token(token_bruto)


def _hash_token(token: str) -> str:
    """Retorna o SHA-256 hex do token."""
    return hashlib.sha256(token.encode()).hexdigest()