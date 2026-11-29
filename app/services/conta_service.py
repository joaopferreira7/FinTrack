"""
Serviço da conta do usuário: nome, senha, portabilidade e exclusão.

Trocar a senha e excluir a conta exigem a senha atual mesmo com um token
válido: um access_token vazado não pode bastar para tomar ou apagar a conta.
"""
from __future__ import annotations

import json

import bcrypt
from flask import Response, current_app

from app.exceptions import NotFoundError, ValidationError
from app.extensions import db
from app.models import Alerta, Categoria, Gasto, Perfil, Receita, Recorrencia, Usuario
from app.services.auth_service import AuthService
from app.utils import iso_utc, utcnow


class ContaService:

    @staticmethod
    def _usuario(usuario_id: int) -> Usuario:
        usuario = Usuario.query.filter_by(id=usuario_id, ativo=True).first()
        if not usuario:
            raise NotFoundError("Usuário não encontrado.")
        return usuario

    @staticmethod
    def _conferir_senha(usuario: Usuario, senha: str) -> None:
        # 400, não 401: o token está válido, e um 401 faria o frontend
        # achar que a sessão caiu e deslogar o usuário.
        if not bcrypt.checkpw(senha.encode(), usuario.senha_hash.encode()):
            raise ValidationError("Senha incorreta.", "SENHA_INCORRETA")

    def atualizar_nome(self, usuario_id: int, nome: str) -> dict:
        usuario = self._usuario(usuario_id)
        usuario.nome = nome.strip()
        db.session.commit()
        return usuario.to_dict()

    def trocar_senha(self, usuario_id: int, senha_atual: str, nova_senha: str) -> dict:
        """Troca a senha, derruba todas as sessões e devolve tokens novos para esta."""
        usuario = self._usuario(usuario_id)
        self._conferir_senha(usuario, senha_atual)
        if senha_atual == nova_senha:
            raise ValidationError("A nova senha precisa ser diferente da atual.", "SENHA_IGUAL")

        usuario.senha_hash    = bcrypt.hashpw(nova_senha.encode(), bcrypt.gensalt()).decode()
        usuario.token_version = (usuario.token_version or 1) + 1
        db.session.commit()
        current_app.logger.info("Senha trocada pelo próprio usuário: usuario_id=%s", usuario.id)
        return AuthService()._gerar_tokens(usuario)

    def exportar(self, usuario_id: int) -> Response:
        """Todos os dados do usuário em JSON — portabilidade (LGPD, art. 18, V)."""
        usuario = self._usuario(usuario_id)
        perfil  = Perfil.query.filter_by(usuario_id=usuario_id).first()

        def todos(modelo, *ordem) -> list[dict]:
            query = modelo.query.filter_by(usuario_id=usuario_id).order_by(*ordem)
            return [obj.to_dict() for obj in query]

        dados = {
            "exportado_em": iso_utc(utcnow()),
            "usuario":      usuario.to_dict(),
            "perfil":       perfil.to_dict() if perfil else None,
            "categorias":   todos(Categoria, Categoria.id),
            "gastos":       todos(Gasto, Gasto.data, Gasto.id),
            "receitas":     todos(Receita, Receita.data, Receita.id),
            "recorrencias": todos(Recorrencia, Recorrencia.id),
            "alertas":      todos(Alerta, Alerta.criado_em, Alerta.id),
        }
        return Response(
            json.dumps(dados, ensure_ascii=False, indent=2),
            mimetype="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="fintrack-meus-dados.json"',
                "Cache-Control":       "no-store",
            },
        )

    def excluir(self, usuario_id: int, senha: str) -> None:
        """Apaga o usuário e, em cascata, tudo o que é dele. Irreversível."""
        usuario = self._usuario(usuario_id)
        self._conferir_senha(usuario, senha)
        db.session.delete(usuario)
        db.session.commit()
        current_app.logger.info("Conta excluída: usuario_id=%s", usuario_id)
