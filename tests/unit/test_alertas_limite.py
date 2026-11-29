"""
Testes unitários — alertas de limite gerados por GastoService.

Regra: no máximo UM alerta por (categoria, mês, nível). O usuário é avisado
ao cruzar 80% e de novo ao cruzar 100% — não a cada lançamento acima disso.
Antes, cada gasto lançado com a categoria acima de 80% criava um alerta
novo e idêntico.

Limites da fixture `usuario`: Alimentação 800 · Transporte 400 · Lazer 300.
"""
from datetime import date

from app.models import Alerta
from app.services.gasto_service import GastoService
from app.utils import hoje_local


def _lancar(usuario, categoria, valor, data=None):
    return GastoService().criar(usuario.id, {
        "descricao":    "teste",
        "valor":        valor,
        "categoria_id": categoria.id,
        "data":         data or hoje_local(),
    })


def _alertas(usuario):
    return Alerta.query.filter_by(usuario_id=usuario.id).order_by(Alerta.id).all()


class TestDeduplicacao:

    def test_cinco_gastos_acima_de_80_geram_um_alerta(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 650)          # 81%
        for _ in range(4):
            _lancar(usuario, categoria_alimentacao, 5)        # segue entre 80% e 100%

        alertas = _alertas(usuario)
        assert [a.tipo for a in alertas] == ["aviso"]

    def test_cruzar_100_gera_um_critico_alem_do_aviso(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 700)          # 87% → aviso
        _lancar(usuario, categoria_alimentacao, 200)          # 112% → crítico
        _lancar(usuario, categoria_alimentacao, 50)           # segue estourado

        assert [a.tipo for a in _alertas(usuario)] == ["aviso", "critico"]

    def test_pular_direto_para_100_gera_so_o_critico(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 900)

        assert [a.tipo for a in _alertas(usuario)] == ["critico"]

    def test_mes_seguinte_alerta_de_novo(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 700, date(2026, 5, 10))
        _lancar(usuario, categoria_alimentacao, 700, date(2026, 6, 10))

        alertas = _alertas(usuario)
        assert [(a.mes, a.ano) for a in alertas] == [(5, 2026), (6, 2026)]

    def test_categorias_diferentes_alertam_separado(
        self, db, usuario, categoria_alimentacao
    ):
        from app.models import Categoria
        transporte = Categoria.query.filter_by(usuario_id=usuario.id, nome="Transporte").first()

        _lancar(usuario, categoria_alimentacao, 700)
        _lancar(usuario, transporte, 350)

        assert {a.categoria_id for a in _alertas(usuario)} == {categoria_alimentacao.id, transporte.id}

    def test_alerta_guarda_categoria_e_periodo(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 700, date(2026, 3, 2))

        alerta = _alertas(usuario)[0]
        assert (alerta.categoria_id, alerta.mes, alerta.ano) == (categoria_alimentacao.id, 3, 2026)


class TestEdicaoReavaliaLimite:
    """Aumentar um gasto existente também pode estourar o limite."""

    def test_aumentar_valor_gera_alerta(self, db, usuario, categoria_alimentacao):
        gasto = _lancar(usuario, categoria_alimentacao, 100)
        assert _alertas(usuario) == []

        GastoService().atualizar(gasto["id"], usuario.id, {"valor": 850})

        assert [a.tipo for a in _alertas(usuario)] == ["critico"]

    def test_mover_para_categoria_com_limite_gera_alerta(self, db, usuario, categoria_alimentacao):
        from app.models import Categoria
        lazer = Categoria.query.filter_by(usuario_id=usuario.id, nome="Lazer").first()
        gasto = _lancar(usuario, categoria_alimentacao, 290)   # 36% de 800

        GastoService().atualizar(gasto["id"], usuario.id, {"categoria_id": lazer.id})  # 97% de 300

        alertas = _alertas(usuario)
        assert [(a.tipo, a.categoria_id) for a in alertas] == [("aviso", lazer.id)]

    def test_editar_descricao_nao_duplica(self, db, usuario, categoria_alimentacao):
        gasto = _lancar(usuario, categoria_alimentacao, 700)
        GastoService().atualizar(gasto["id"], usuario.id, {"descricao": "outra"})

        assert len(_alertas(usuario)) == 1


class TestPeriodoNaResposta:
    """A tela precisa dizer de qual mês é o alerta: outubro e novembro são iguais no texto."""

    def test_to_dict_informa_o_mes_do_alerta(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 700, date(2026, 3, 2))

        dados = _alertas(usuario)[0].to_dict()
        assert (dados["mes"], dados["ano"]) == (3, 2026)


class TestMensagem:

    def test_valores_saem_no_formato_brasileiro(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 650)

        assert "R$ 650,00 / R$ 800,00" in _alertas(usuario)[0].mensagem

    def test_milhar_usa_ponto_no_alerta_critico(self, db, usuario, categoria_alimentacao):
        _lancar(usuario, categoria_alimentacao, 1234.5)

        assert "R$ 1.234,50 de R$ 800,00" in _alertas(usuario)[0].mensagem
