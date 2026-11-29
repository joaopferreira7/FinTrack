"""
Testes unitários — schemas de validação.

Foco nas regras de senha e e-mail: é a fronteira onde entrada hostil
é barrada antes de chegar ao banco.
"""
import pytest
from marshmallow import ValidationError

from app.schemas.auth import LoginSchema, RedefinirSenhaSchema, RegistroSchema
from app.schemas.gasto import GastoCreateSchema, GastoListQuerySchema


class TestRegistroSchema:

    def test_dados_validos(self):
        dados = RegistroSchema().load({
            "nome":  "João Pedro",
            "email": "joao@exemplo.com",
            "senha": "Senha123",
        })
        assert dados["email"] == "joao@exemplo.com"

    @pytest.mark.parametrize("senha", ["12345678", "00000000"])
    def test_senha_sem_letra_rejeitada(self, senha):
        with pytest.raises(ValidationError, match="letra"):
            RegistroSchema().load({
                "nome": "Teste", "email": "a@b.com", "senha": senha,
            })

    @pytest.mark.parametrize("senha", ["abcdefgh", "SenhaSemNumero"])
    def test_senha_sem_numero_rejeitada(self, senha):
        with pytest.raises(ValidationError, match="número"):
            RegistroSchema().load({
                "nome": "Teste", "email": "a@b.com", "senha": senha,
            })

    def test_senha_curta_rejeitada(self):
        with pytest.raises(ValidationError):
            RegistroSchema().load({
                "nome": "Teste", "email": "a@b.com", "senha": "Ab1",
            })

    def test_senha_longa_demais_rejeitada(self):
        with pytest.raises(ValidationError):
            RegistroSchema().load({
                "nome": "Teste", "email": "a@b.com", "senha": "A1" + "x" * 200,
            })

    @pytest.mark.parametrize("email", [
        "sem-arroba.com",
        "sem@dominio",
        "com espaco@exemplo.com",
        "@semlocal.com",
    ])
    def test_emails_invalidos_rejeitados(self, email):
        with pytest.raises(ValidationError):
            RegistroSchema().load({
                "nome": "Teste", "email": email, "senha": "Senha123",
            })

    def test_nome_curto_demais_rejeitado(self):
        with pytest.raises(ValidationError):
            RegistroSchema().load({
                "nome": "A", "email": "a@b.com", "senha": "Senha123",
            })

    def test_senha_nunca_e_serializada(self):
        """load_only=True — a senha não pode voltar numa resposta."""
        assert RegistroSchema().dump({
            "nome": "Teste", "email": "a@b.com", "senha": "Senha123",
        }) == {"nome": "Teste", "email": "a@b.com"}


class TestLoginSchema:

    def test_login_valido(self):
        dados = LoginSchema().load({"email": "a@b.com", "senha": "qualquer"})
        assert dados["senha"] == "qualquer"

    def test_login_nao_valida_forca_da_senha(self):
        """No login a senha só precisa existir — a regra de força é do registro."""
        assert LoginSchema().load({"email": "a@b.com", "senha": "x"})["senha"] == "x"

    def test_campos_obrigatorios(self):
        with pytest.raises(ValidationError):
            LoginSchema().load({"email": "a@b.com"})


class TestRedefinirSenhaSchema:

    def test_dados_validos(self):
        dados = RedefinirSenhaSchema().load({
            "token": "t" * 20, "nova_senha": "NovaSenha9",
        })
        assert dados["nova_senha"] == "NovaSenha9"

    def test_nova_senha_sem_numero_rejeitada(self):
        with pytest.raises(ValidationError, match="número"):
            RedefinirSenhaSchema().load({
                "token": "t" * 20, "nova_senha": "apenasletras",
            })

    def test_nova_senha_sem_letra_rejeitada(self):
        with pytest.raises(ValidationError, match="letra"):
            RedefinirSenhaSchema().load({
                "token": "t" * 20, "nova_senha": "12345678",
            })

    def test_token_curto_rejeitado(self):
        with pytest.raises(ValidationError):
            RedefinirSenhaSchema().load({"token": "curto", "nova_senha": "NovaSenha9"})


class TestGastoSchemas:

    def test_campos_desconhecidos_sao_ignorados(self):
        """Meta.unknown = EXCLUDE protege contra mass assignment."""
        dados = GastoCreateSchema().load({
            "descricao":    "Almoço",
            "valor":        25.0,
            "categoria_id": 1,
            "usuario_id":   999,      # tentativa de forjar o dono
        })
        assert "usuario_id" not in dados

    def test_data_anterior_a_2000_rejeitada(self):
        with pytest.raises(ValidationError):
            GastoCreateSchema().load({
                "descricao": "Antigo", "valor": 10.0,
                "categoria_id": 1, "data": "1999-01-01",
            })

    def test_data_no_futuro_distante_rejeitada(self):
        with pytest.raises(ValidationError):
            GastoCreateSchema().load({
                "descricao": "Futuro", "valor": 10.0,
                "categoria_id": 1, "data": "2200-01-01",
            })

    def test_paginacao_tem_defaults(self):
        filtros = GastoListQuerySchema().load({})
        assert filtros["page"]     == 1
        assert filtros["per_page"] == 20

    def test_per_page_acima_do_maximo_rejeitado(self):
        with pytest.raises(ValidationError):
            GastoListQuerySchema().load({"per_page": 500})


class TestBaseSchemaEmTodaEntrada:
    """
    Todo schema de entrada herda de BaseSchema (unknown = EXCLUDE).

    Faltava justamente nos de auth e em GastoListQuerySchema: um
    `?_=1698` de cache-busting ou um `?utm_source=` colado na URL fazia a
    listagem de gastos responder 400 {"_": ["Unknown field."]}.
    """

    def test_query_de_gastos_ignora_parametro_extra(self):
        from app.schemas.gasto import GastoListQuerySchema

        dados = GastoListQuerySchema().load({"mes": "8", "ano": "2026", "_": "1698"})

        assert dados["mes"] == 8
        assert "_" not in dados

    def test_login_ignora_campo_extra(self):
        from app.schemas.auth import LoginSchema

        dados = LoginSchema().load({
            "email": "a@b.com", "senha": "Senha123", "lembrar": True,
        })

        assert dados == {"email": "a@b.com", "senha": "Senha123"}

    def test_registro_nao_aceita_campo_de_model_por_mass_assignment(self):
        """O campo extra some — nunca chega ao Usuario."""
        from app.schemas.auth import RegistroSchema

        dados = RegistroSchema().load({
            "nome": "Ana", "email": "ana@teste.com", "senha": "Senha123",
            "ativo": False, "id": 99,
        })

        assert set(dados) == {"nome", "email", "senha"}


class TestMensagensEmPortugues:
    """As mensagens padrão do Marshmallow aparecem na tela — têm de sair em pt-BR."""

    @staticmethod
    def _erros(schema, dados):
        with pytest.raises(ValidationError) as erro:
            schema.load(dados)
        return erro.value.messages

    def test_campos_obrigatorios(self):
        erros = self._erros(RegistroSchema(), {})

        assert erros["nome"] == ["Campo obrigatório."]

    def test_tamanho_e_email(self):
        erros = self._erros(RegistroSchema(), {"nome": "A", "email": "semarroba", "senha": "Ab1"})

        assert erros["nome"] == ["O tamanho deve ficar entre 2 e 100."]
        assert "Formato de e-mail inválido." in erros["email"]
        assert erros["senha"][0].startswith("O tamanho deve ficar entre 8")

    def test_numero_data_e_faixa(self):
        erros = self._erros(
            GastoCreateSchema(),
            {"descricao": "x", "valor": -1, "data": "ontem", "categoria_id": "abc"},
        )

        assert erros["valor"][0].startswith("O valor deve ser maior")
        assert erros["data"] == ["Data inválida."]
        assert erros["categoria_id"] == ["Número inteiro inválido."]

    def test_corpo_que_nao_e_objeto(self):
        erros = self._erros(RegistroSchema(), ["lista"])

        assert erros["_schema"] == ["Formato de entrada inválido."]
