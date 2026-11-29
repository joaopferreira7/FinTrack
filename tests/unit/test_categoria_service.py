"""
Testes unitários — CategoriaService.

Cobre CRUD, regra de nome único por usuário e isolamento multi-tenant
(uma categoria de outro usuário nunca deve ser alcançável).
"""
import pytest

from app.exceptions import ConflictError, NotFoundError
from app.services.categoria_service import CategoriaService


class TestListar:

    def test_lista_categorias_padrao_do_usuario(self, db, usuario):
        cats = CategoriaService().listar(usuario.id)
        nomes = [c["nome"] for c in cats]
        assert nomes == ["Alimentação", "Lazer", "Transporte"]  # ordenado por nome

    def test_nao_lista_categorias_de_outro_usuario(self, db, usuario, outro_usuario):
        cats = CategoriaService().listar(outro_usuario.id)
        assert len(cats) == 1
        assert cats[0]["nome"] == "Alimentação"


class TestObter:

    def test_obter_categoria_propria(self, db, usuario, categoria_alimentacao):
        cat = CategoriaService().obter(categoria_alimentacao.id, usuario.id)
        assert cat["nome"] == "Alimentação"

    def test_obter_categoria_alheia_raise_not_found(
        self, db, usuario, outro_usuario, categoria_alimentacao
    ):
        """A categoria existe, mas não pertence ao usuário — deve ser 404, não 403."""
        with pytest.raises(NotFoundError):
            CategoriaService().obter(categoria_alimentacao.id, outro_usuario.id)


class TestCriar:

    def test_criar_categoria(self, db, usuario):
        cat = CategoriaService().criar(usuario.id, {
            "nome":          "Nova Categoria",
            "icone":         "🎵",
            "cor":           "#ff0000",
            "limite_mensal": 500,
        })
        assert cat["nome"]          == "Nova Categoria"
        assert cat["icone"]         == "🎵"
        assert cat["limite_mensal"] == 500

    def test_criar_aplica_defaults(self, db, usuario):
        """Sem ícone/cor, usa os defaults do service."""
        cat = CategoriaService().criar(usuario.id, {"nome": "Minimalista"})
        assert cat["icone"]         == "📦"
        assert cat["cor"]           == "#6b7280"
        assert cat["limite_mensal"] == 0

    def test_nome_e_normalizado(self, db, usuario):
        cat = CategoriaService().criar(usuario.id, {"nome": "   Com Espaços   "})
        assert cat["nome"] == "Com Espaços"

    def test_nome_duplicado_raise_conflict(self, db, usuario):
        service = CategoriaService()
        service.criar(usuario.id, {"nome": "Única", "cor": "#000000"})

        with pytest.raises(ConflictError):
            service.criar(usuario.id, {"nome": "Única", "cor": "#111111"})

    def test_nome_duplicado_ignora_espacos(self, db, usuario):
        """'Única' e '  Única  ' são o mesmo nome depois do strip."""
        service = CategoriaService()
        service.criar(usuario.id, {"nome": "Única"})

        with pytest.raises(ConflictError):
            service.criar(usuario.id, {"nome": "  Única  "})

    def test_mesmo_nome_em_usuarios_diferentes_e_permitido(
        self, db, usuario, outro_usuario
    ):
        """A unicidade é por usuário, não global."""
        service = CategoriaService()
        # 'Alimentação' já existe para ambos via fixtures — cria um nome novo nos dois
        service.criar(usuario.id, {"nome": "Pets"})
        cat = service.criar(outro_usuario.id, {"nome": "Pets"})
        assert cat["nome"] == "Pets"


class TestAtualizar:

    def test_atualiza_campos(self, db, usuario, categoria_alimentacao):
        cat = CategoriaService().atualizar(categoria_alimentacao.id, usuario.id, {
            "nome":          "Comida",
            "icone":         "🍕",
            "cor":           "#123456",
            "limite_mensal": 999,
        })
        assert cat["nome"]          == "Comida"
        assert cat["icone"]         == "🍕"
        assert cat["cor"]           == "#123456"
        assert cat["limite_mensal"] == 999

    def test_atualizacao_parcial_preserva_demais_campos(
        self, db, usuario, categoria_alimentacao
    ):
        cat = CategoriaService().atualizar(
            categoria_alimentacao.id, usuario.id, {"limite_mensal": 1234}
        )
        assert cat["limite_mensal"] == 1234
        assert cat["nome"]          == "Alimentação"   # inalterado
        assert cat["icone"]         == "🍔"            # inalterado

    def test_renomear_para_nome_existente_raise_conflict(self, db, usuario, categoria_alimentacao):
        with pytest.raises(ConflictError):
            CategoriaService().atualizar(
                categoria_alimentacao.id, usuario.id, {"nome": "Transporte"}
            )

    def test_manter_o_proprio_nome_nao_e_conflito(
        self, db, usuario, categoria_alimentacao
    ):
        """Salvar sem trocar o nome não pode disparar conflito consigo mesma."""
        cat = CategoriaService().atualizar(
            categoria_alimentacao.id, usuario.id,
            {"nome": "Alimentação", "limite_mensal": 700},
        )
        assert cat["nome"]          == "Alimentação"
        assert cat["limite_mensal"] == 700

    def test_atualizar_categoria_alheia_raise_not_found(
        self, db, usuario, outro_usuario, categoria_alimentacao
    ):
        with pytest.raises(NotFoundError):
            CategoriaService().atualizar(
                categoria_alimentacao.id, outro_usuario.id, {"nome": "Hackeada"}
            )


class TestDeletar:

    def test_deleta_categoria_propria(self, db, usuario, categoria_alimentacao):
        service = CategoriaService()
        service.deletar(categoria_alimentacao.id, usuario.id)

        with pytest.raises(NotFoundError):
            service.obter(categoria_alimentacao.id, usuario.id)

    def test_deletar_categoria_alheia_raise_not_found(
        self, db, usuario, outro_usuario, categoria_alimentacao
    ):
        with pytest.raises(NotFoundError):
            CategoriaService().deletar(categoria_alimentacao.id, outro_usuario.id)

    def test_deletar_categoria_remove_gastos_vinculados(
        self, db, usuario, categoria_alimentacao, gasto_fixture
    ):
        """cascade='all, delete-orphan' na relação Categoria.gastos."""
        from app.models import Gasto

        gasto_id = gasto_fixture.id
        CategoriaService().deletar(categoria_alimentacao.id, usuario.id)

        assert db.session.get(Gasto, gasto_id) is None
