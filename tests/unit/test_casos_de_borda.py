"""
Casos de borda que não cabiam nos testes por recurso.

Cada um corresponde a um ramo real do código — banco fora do ar, proxy na
frente, conta desativada no meio de um reset — e não só a uma linha a mais
na cobertura.
"""
from datetime import date
from unittest.mock import patch

import bcrypt
import pytest
from marshmallow import ValidationError as SchemaValidationError

from app import create_app
from app.exceptions import NotFoundError, ValidationError
from app.extensions import db as _db
from app.models import Alerta, Categoria, Gasto, PasswordResetToken, Perfil, Receita, Recorrencia
from app.schemas.auth import RegistroSchema
from app.schemas.categoria import CategoriaCreateSchema
from app.services.auth_service import AuthService
from app.services.gasto_service import GastoService
from app.services.ia_service import IAService
from app.utils import hoje_local

_BASE = {
    "TESTING":                 True,
    "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    "JWT_SECRET_KEY":          "test-jwt-secret-chave-com-mais-de-32-bytes",
    "SECRET_KEY":              "test-secret-chave-com-mais-de-32-bytes",
    "RATELIMIT_ENABLED":       False,
    "GROQ_API_KEY":            "",
}


class TestHealth:

    def test_banco_fora_do_ar_responde_503(self, client):
        with patch("app.api.v1.health.db.session.execute", side_effect=RuntimeError("down")):
            resp = client.get("/api/v1/health/")
        assert resp.status_code == 503
        assert resp.get_json()["banco"] == "indisponivel"


class TestAppFactory:

    def test_proxy_confiavel_usa_ip_do_x_forwarded_for(self):
        app = create_app({**_BASE, "TRUSTED_PROXY_COUNT": 1})

        @app.route("/ip")
        def ip():
            from flask import request
            return request.remote_addr

        resp = app.test_client().get("/ip", headers={"X-Forwarded-For": "203.0.113.7"})
        assert resp.get_data(as_text=True) == "203.0.113.7"

    def test_sem_proxy_ignora_x_forwarded_for(self):
        app = create_app({**_BASE, "TRUSTED_PROXY_COUNT": 0})

        @app.route("/ip")
        def ip():
            from flask import request
            return request.remote_addr

        resp = app.test_client().get("/ip", headers={"X-Forwarded-For": "203.0.113.7"})
        assert resp.get_data(as_text=True) != "203.0.113.7"

    def test_em_debug_erro_inesperado_propaga(self):
        """Em dev o traceback precisa aparecer, não um JSON 500 genérico."""
        app = create_app({**_BASE, "DEBUG": True})

        @app.route("/boom")
        def boom():
            raise RuntimeError("explodiu")

        with pytest.raises(RuntimeError, match="explodiu"):
            app.test_client().get("/boom")


class TestModels:

    def test_reprs_identificam_o_registro(self, db, usuario, categoria_alimentacao):
        gasto = Gasto(usuario_id=usuario.id, descricao="Pão", valor=5, data=hoje_local(),
                      categoria_id=categoria_alimentacao.id)
        alerta = Alerta(usuario_id=usuario.id, mensagem="m" * 60, tipo="aviso")
        token = PasswordResetToken(usuario_id=usuario.id, token_hash="h", usado=False)
        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()

        assert repr(usuario) == "<Usuario joao@teste.com>"
        assert repr(categoria_alimentacao) == "<Categoria Alimentação>"
        assert repr(gasto) == "<Gasto Pão R$5>"
        assert repr(alerta) == f"<Alerta aviso: {'m' * 40}>"
        assert "usado=False" in repr(token)
        assert repr(perfil) == f"<Perfil usuario_id={usuario.id}>"
        receita = Receita(usuario_id=usuario.id, descricao="Salário", valor=3000)
        rec = Recorrencia(usuario_id=usuario.id, tipo="gasto", descricao="Aluguel", valor=1500, dia=5)
        assert repr(receita) == "<Receita Salário R$3000>"
        assert repr(rec) == "<Recorrencia gasto Aluguel dia 5>"

    def test_perfil_serializa_salario_como_float(self, db, usuario):
        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        perfil.salario = 4500
        assert perfil.to_dict()["salario"] == 4500.0


class TestFiltrosDeGastos:
    """Listagem filtrada só por ano, só por mês ou por categoria."""

    @pytest.fixture
    def gastos(self, db, usuario, categoria_alimentacao):
        transporte = Categoria.query.filter_by(usuario_id=usuario.id, nome="Transporte").first()
        for data, cat in [
            (date(2025, 3, 5),  categoria_alimentacao),
            (date(2026, 3, 5),  categoria_alimentacao),
            (date(2026, 7, 5),  transporte),
        ]:
            _db.session.add(Gasto(usuario_id=usuario.id, descricao="x", valor=10,
                                  data=data, categoria_id=cat.id))
        _db.session.commit()
        return {"transporte": transporte}

    def _total(self, usuario, **filtros):
        return GastoService().listar(usuario.id, **filtros)["meta"]["total"]

    def test_so_ano(self, usuario, gastos):
        assert self._total(usuario, ano=2026) == 2

    def test_so_mes(self, usuario, gastos):
        assert self._total(usuario, mes=3) == 2

    def test_por_categoria(self, usuario, gastos):
        assert self._total(usuario, categoria_id=gastos["transporte"].id) == 1


class TestSchemas:

    def test_email_sem_dominio_com_ponto_e_recusado(self):
        """`fields.Email` aceita `user@localhost`; para cadastro, não serve."""
        with pytest.raises(SchemaValidationError) as exc:
            RegistroSchema().load({"nome": "Ana", "email": "ana@localhost", "senha": "Senha123"})
        assert "email" in exc.value.messages

    def test_icone_maior_que_um_emoji_e_recusado(self):
        with pytest.raises(SchemaValidationError) as exc:
            CategoriaCreateSchema().load({"nome": "X", "icone": "🍔" * 5, "cor": "#ffffff"})
        assert "icone" in exc.value.messages


class TestAuthBordas:

    def test_obter_usuario_desativado_e_404(self, db, usuario):
        usuario.ativo = False
        _db.session.commit()
        with pytest.raises(NotFoundError):
            AuthService().obter_usuario(usuario.id)

    def test_reset_de_conta_desativada_depois_do_pedido_e_recusado(self, db, usuario):
        with patch.object(AuthService, "_enviar_email_reset") as enviar:
            AuthService().solicitar_reset(usuario.email)
        token_bruto = enviar.call_args.args[1]

        usuario.ativo = False
        _db.session.commit()

        with pytest.raises(ValidationError):
            AuthService().redefinir_senha(token_bruto, "NovaSenha123")


class TestGastoSemLimite:

    def test_categoria_sem_limite_nunca_gera_alerta(self, db, usuario):
        cat = Categoria(usuario_id=usuario.id, nome="Livre", icone="✨", cor="#123456", limite_mensal=0)
        _db.session.add(cat)
        _db.session.commit()

        GastoService().criar(usuario.id, {"descricao": "x", "valor": 99999, "categoria_id": cat.id})

        assert Alerta.query.filter_by(usuario_id=usuario.id).count() == 0


class TestIAComRenda:

    def test_chat_informa_percentual_da_renda(self, db, usuario, gastos_do_mes, app):
        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        perfil.salario = 5000
        _db.session.commit()

        with patch.object(IAService, "_chamar_groq", return_value="ok") as chamar:
            IAService().chat(usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"], "oi", [])

        sistema = chamar.call_args.args[0][0]["content"]
        assert "Percentual da renda comprometido: 21.8%" in sistema


def test_usuario_fixture_tem_senha_bcrypt(usuario):
    """Sanidade da fixture usada por quase todos os testes."""
    assert bcrypt.checkpw(b"Senha123", usuario.senha_hash.encode())


class TestSentry:
    """Monitoramento de erros é opcional: só liga com SENTRY_DSN."""

    def test_sem_dsn_nao_inicializa(self):
        with patch("app.sentry_sdk.init") as init:
            create_app({**_BASE, "SENTRY_DSN": ""})
        init.assert_not_called()

    def test_com_dsn_inicializa_sem_dados_pessoais(self):
        with patch("app.sentry_sdk.init") as init:
            create_app({**_BASE, "SENTRY_DSN": "https://chave@sentry.exemplo/1"})
        kwargs = init.call_args.kwargs
        assert kwargs["dsn"] == "https://chave@sentry.exemplo/1"
        # Dados financeiros e e-mails não podem ir para um serviço terceiro.
        assert kwargs["send_default_pii"] is False


class TestAjusteSqlite:

    def test_conexao_que_nao_e_sqlite_fica_intocada(self):
        from unittest.mock import MagicMock

        from app.extensions import _sqlite_como_postgres
        conexao = MagicMock()
        _sqlite_como_postgres(conexao, None)
        conexao.execute.assert_not_called()
        conexao.create_function.assert_not_called()
