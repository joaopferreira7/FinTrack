"""
Edição de categorias pela API.

A tela passou a editar categorias; estes testes cobrem o que a API aceita e o
efeito de mudar um limite.
"""
import pytest

from app.models import Alerta, Categoria
from app.services.gasto_service import GastoService
from app.utils import hoje_local

URL = "/api/v1/categorias/"


def _editar(client, headers, categoria, **dados):
    return client.put(f"{URL}{categoria.id}", headers=headers, json=dados)


class TestTextosInvalidos:
    """Um nome só de espaços passava na validação e era gravado vazio."""

    def test_criar_com_nome_em_branco(self, client, auth_headers):
        resp = client.post(URL, headers=auth_headers, json={"nome": "   "})
        assert resp.status_code == 400

    def test_editar_com_nome_em_branco(self, client, auth_headers, categoria_alimentacao):
        assert _editar(client, auth_headers, categoria_alimentacao, nome="   ").status_code == 400

    def test_nome_e_gravado_sem_espacos_nas_pontas(self, client, auth_headers, categoria_alimentacao):
        resp = _editar(client, auth_headers, categoria_alimentacao, nome="  Mercado  ")
        assert resp.get_json()["nome"] == "Mercado"

    # A coluna é VARCHAR(10): no PostgreSQL um ícone maior dava erro 500.
    @pytest.mark.parametrize("icone", ["", "abcdefghijk", "👨‍👩‍👧‍👦👨‍👩‍👧‍👦"],
                             ids=["vazio", "onze_letras", "emojis_demais"])
    def test_icone_invalido_ao_criar(self, client, auth_headers, icone):
        resp = client.post(URL, headers=auth_headers, json={"nome": "Pets", "icone": icone})
        assert resp.status_code == 400

    @pytest.mark.parametrize("icone", ["", "abcdefghijk"], ids=["vazio", "onze_letras"])
    def test_icone_invalido_ao_editar(self, client, auth_headers, categoria_alimentacao, icone):
        assert _editar(client, auth_headers, categoria_alimentacao, icone=icone).status_code == 400

    @pytest.mark.parametrize("icone", ["🏷️", "🇧🇷", "👩‍💻"])
    def test_emojis_compostos_sao_aceitos(self, client, auth_headers, categoria_alimentacao, icone):
        resp = _editar(client, auth_headers, categoria_alimentacao, icone=icone)
        assert resp.status_code == 200
        assert resp.get_json()["icone"] == icone

    def test_cor_vazia_ao_editar(self, client, auth_headers, categoria_alimentacao):
        assert _editar(client, auth_headers, categoria_alimentacao, cor="").status_code == 400


def test_registro_com_nome_em_branco(client):
    resp = client.post("/api/v1/auth/registro",
                       json={"nome": "    ", "email": "novo@teste.com", "senha": "Senha123"})
    assert resp.status_code == 400


class TestMudarLimiteReavaliaAlertas:
    """Baixar o limite para menos do que já se gastou no mês precisa avisar."""

    @pytest.fixture
    def gasto_de_500(self, usuario, categoria_alimentacao):
        """500 de um limite de 800: 62%, ainda sem alerta."""
        GastoService().criar(usuario.id, {
            "descricao": "Mercado", "valor": 500,
            "categoria_id": categoria_alimentacao.id, "data": hoje_local(),
        })
        assert Alerta.query.count() == 0

    def test_limite_estourado_gera_critico_do_mes(
        self, client, auth_headers, categoria_alimentacao, gasto_de_500
    ):
        _editar(client, auth_headers, categoria_alimentacao, limite_mensal=400)

        hoje = hoje_local()
        assert [(a.tipo, a.mes, a.ano) for a in Alerta.query] == [("critico", hoje.month, hoje.year)]

    def test_limite_quase_atingido_gera_aviso(
        self, client, auth_headers, categoria_alimentacao, gasto_de_500
    ):
        _editar(client, auth_headers, categoria_alimentacao, limite_mensal=600)
        assert [a.tipo for a in Alerta.query] == ["aviso"]

    def test_salvar_de_novo_nao_duplica(
        self, client, auth_headers, categoria_alimentacao, gasto_de_500
    ):
        for _ in range(2):
            _editar(client, auth_headers, categoria_alimentacao, limite_mensal=400)
        assert Alerta.query.count() == 1

    def test_aumentar_o_limite_nao_avisa(
        self, client, auth_headers, categoria_alimentacao, gasto_de_500
    ):
        _editar(client, auth_headers, categoria_alimentacao, limite_mensal=2000)
        assert Alerta.query.count() == 0

    def test_mudar_so_o_nome_nao_avisa(self, client, auth_headers, db, categoria_alimentacao, gasto_de_500):
        # Limite já abaixo do gasto, sem passar pela API: renomear não é o momento de avisar.
        db.session.get(Categoria, categoria_alimentacao.id).limite_mensal = 100
        db.session.commit()

        _editar(client, auth_headers, categoria_alimentacao, nome="Mercado")
        assert Alerta.query.count() == 0

    def test_categoria_de_outro_usuario_continua_404(
        self, client, auth_headers_outro, categoria_alimentacao, gasto_de_500
    ):
        resp = _editar(client, auth_headers_outro, categoria_alimentacao, limite_mensal=1)
        assert resp.status_code == 404
        assert Alerta.query.count() == 0


class TestLimiteNovoVoltaAAvisar:
    """
    O alerta vale para o limite que estava em vigor. Antes, um crítico emitido
    com limite 400 calava a categoria no mês inteiro, mesmo depois de o limite
    subir para 600 e ser estourado de novo.
    """

    @pytest.fixture
    def lancar(self, usuario, categoria_alimentacao):
        def _lancar(valor):
            GastoService().criar(usuario.id, {
                "descricao": "Mercado", "valor": valor,
                "categoria_id": categoria_alimentacao.id, "data": hoje_local(),
            })
        return _lancar

    @pytest.fixture
    def mudar_limite(self, client, auth_headers, categoria_alimentacao):
        def _mudar(limite):
            resp = _editar(client, auth_headers, categoria_alimentacao, limite_mensal=limite)
            assert resp.status_code == 200
        return _mudar

    @staticmethod
    def _tipos():
        return [a.tipo for a in Alerta.query.order_by(Alerta.id)]

    def test_estourar_o_limite_novo_gera_outro_critico(self, lancar, mudar_limite):
        mudar_limite(400)
        lancar(500)                       # estoura 400
        mudar_limite(1000)                # 50%: nada a avisar
        lancar(600)                       # 1100: estoura 1000

        assert self._tipos() == ["critico", "critico"]

    def test_chegar_a_80_do_limite_novo_gera_outro_aviso(self, lancar, mudar_limite):
        lancar(700)                       # 87% de 800
        mudar_limite(2000)
        lancar(1000)                      # 85% de 2000

        assert self._tipos() == ["aviso", "aviso"]

    def test_aumento_que_continua_perto_do_limite_avisa_na_hora(self, lancar, mudar_limite):
        mudar_limite(400)
        lancar(500)
        mudar_limite(600)                 # 83% do novo limite

        assert self._tipos() == ["critico", "aviso"]

    def test_voltar_a_um_limite_ja_avisado_nao_repete(self, lancar, mudar_limite):
        mudar_limite(400)
        lancar(500)
        mudar_limite(1000)
        mudar_limite(400)

        assert self._tipos() == ["critico"]

    def test_alerta_antigo_sem_limite_gravado_continua_valendo(self, db, lancar):
        """Alertas anteriores à coluna não podem se repetir no próximo gasto."""
        lancar(700)
        Alerta.query.update({"limite": None})
        db.session.commit()

        lancar(5)

        assert self._tipos() == ["aviso"]
