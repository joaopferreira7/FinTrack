"""
Testes unitários — DashboardService.

Foco nas agregações (que rodam como GROUP BY no banco, não em Python)
e no ciclo de vida dos alertas.
"""
from datetime import UTC, date, datetime

import pytest

from app.exceptions import NotFoundError
from app.extensions import db as _db
from app.models import Alerta, Categoria, Gasto, Receita, Recorrencia
from app.services.dashboard_service import DashboardService
from app.utils import hoje_local


class TestResumoMensal:

    def test_mes_sem_gastos_zera_indicadores(self, db, usuario):
        resumo = DashboardService().resumo_mensal(usuario.id, mes=1, ano=2000)
        assert resumo["total_mes"]         == 0
        assert resumo["quantidade_gastos"] == 0
        assert resumo["por_categoria"]     == []
        assert resumo["por_dia"]           == []

    def test_total_e_quantidade(self, db, usuario, gastos_do_mes):
        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        assert resumo["total_mes"]         == gastos_do_mes["total"]
        assert resumo["quantidade_gastos"] == 5

    def test_eco_do_periodo_solicitado(self, db, usuario, gastos_do_mes):
        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        assert resumo["mes"] == gastos_do_mes["mes"]
        assert resumo["ano"] == gastos_do_mes["ano"]

    def test_por_categoria_agrega_e_ordena_por_total_desc(
        self, db, usuario, gastos_do_mes
    ):
        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        por_cat = resumo["por_categoria"]

        nomes   = [c["categoria"]["nome"] for c in por_cat]
        totais  = [c["total"] for c in por_cat]

        assert nomes  == ["Alimentação", "Transporte", "Lazer"]
        assert totais == [680.0, 360.0, 50.0]

    def test_por_categoria_conta_quantidade_de_lancamentos(
        self, db, usuario, gastos_do_mes
    ):
        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        qtd_por_nome = {
            c["categoria"]["nome"]: c["qtd"] for c in resumo["por_categoria"]
        }
        assert qtd_por_nome == {"Alimentação": 3, "Transporte": 1, "Lazer": 1}

    def test_uso_limite_pct_calculado(self, db, usuario, gastos_do_mes):
        """Limites da fixture: Alimentação 800, Transporte 400, Lazer 300."""
        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        pct = {c["categoria"]["nome"]: c["uso_limite_pct"] for c in resumo["por_categoria"]}

        assert pct["Alimentação"] == 85.0    # 680 / 800
        assert pct["Transporte"]  == 90.0    # 360 / 400
        assert pct["Lazer"]       == 16.7    # 50 / 300, arredondado

    def test_categoria_sem_limite_tem_pct_zero(self, db, usuario, gastos_do_mes):
        """Categoria com limite 0 não deve gerar divisão por zero."""
        from app.models import Categoria, Gasto

        cat = Categoria(usuario_id=usuario.id, nome="Sem Limite", limite_mensal=0)
        _db.session.add(cat)
        _db.session.flush()
        _db.session.add(Gasto(
            usuario_id=usuario.id, descricao="Avulso", valor=10,
            data=hoje_local().replace(day=5),
            categoria_id=cat.id,
        ))
        _db.session.commit()

        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        sem_limite = next(
            c for c in resumo["por_categoria"] if c["categoria"]["nome"] == "Sem Limite"
        )
        assert sem_limite["uso_limite_pct"] == 0

    def test_evolucao_diaria_agrupa_por_dia(self, db, usuario, gastos_do_mes):
        """Dois gastos no mesmo dia viram uma linha só, somada."""
        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        por_dia = resumo["por_dia"]

        assert len(por_dia) == 4                      # 4 dias distintos, não 5 gastos
        assert [d["total"] for d in por_dia] == [500.0, 180.0, 360.0, 50.0]

    def test_nao_mistura_dados_de_outro_usuario(
        self, db, usuario, outro_usuario, gastos_do_mes
    ):
        resumo = DashboardService().resumo_mensal(
            outro_usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        assert resumo["total_mes"]     == 0
        assert resumo["por_categoria"] == []

    def test_conta_apenas_alertas_nao_lidos(self, db, usuario, gastos_do_mes):
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="novo",  lido=False))
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="visto", lido=True))
        _db.session.commit()

        resumo = DashboardService().resumo_mensal(
            usuario.id, gastos_do_mes["mes"], gastos_do_mes["ano"]
        )
        assert resumo["alertas_pendentes"] == 1


class TestAlertas:

    def test_lista_vazia_sem_alertas(self, db, usuario):
        assert DashboardService().listar_alertas(usuario.id) == []

    def test_lista_alertas_do_usuario(self, db, usuario):
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="a", tipo="aviso"))
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="b", tipo="critico"))
        _db.session.commit()

        alertas = DashboardService().listar_alertas(usuario.id)
        assert len(alertas) == 2
        assert {a["mensagem"] for a in alertas} == {"a", "b"}

    def test_nao_lista_alertas_de_outro_usuario(self, db, usuario, outro_usuario):
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="do joao"))
        _db.session.commit()

        assert DashboardService().listar_alertas(outro_usuario.id) == []

    def test_marcar_lido(self, db, usuario):
        alerta = Alerta(usuario_id=usuario.id, mensagem="pendente")
        _db.session.add(alerta)
        _db.session.commit()

        DashboardService().marcar_lido(alerta.id, usuario.id)
        assert alerta.lido is True

    def test_marcar_lido_alerta_inexistente_raise_not_found(self, db, usuario):
        with pytest.raises(NotFoundError):
            DashboardService().marcar_lido(99999, usuario.id)

    def test_marcar_lido_alerta_alheio_raise_not_found(self, db, usuario, outro_usuario):
        alerta = Alerta(usuario_id=usuario.id, mensagem="do joao")
        _db.session.add(alerta)
        _db.session.commit()

        with pytest.raises(NotFoundError):
            DashboardService().marcar_lido(alerta.id, outro_usuario.id)

    def test_limpar_lidos_remove_apenas_os_lidos(self, db, usuario):
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="lido 1",  lido=True))
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="lido 2",  lido=True))
        _db.session.add(Alerta(usuario_id=usuario.id, mensagem="pendente", lido=False))
        _db.session.commit()

        service   = DashboardService()
        removidos = service.limpar_lidos(usuario.id)

        assert removidos == 2
        restantes = service.listar_alertas(usuario.id)
        assert len(restantes) == 1
        assert restantes[0]["mensagem"] == "pendente"

    def test_limpar_lidos_nao_afeta_outro_usuario(self, db, usuario, outro_usuario):
        _db.session.add(Alerta(usuario_id=outro_usuario.id, mensagem="da maria", lido=True))
        _db.session.commit()

        assert DashboardService().limpar_lidos(usuario.id) == 0
        assert len(DashboardService().listar_alertas(outro_usuario.id)) == 1


class TestSaldoEMesAnterior:

    @staticmethod
    def _gasto(usuario, valor, data):
        cat = Categoria.query.filter_by(usuario_id=usuario.id).first()
        _db.session.add(Gasto(usuario_id=usuario.id, descricao="g", valor=valor,
                              data=data, categoria_id=cat.id))

    @staticmethod
    def _receita(usuario, valor, data):
        _db.session.add(Receita(usuario_id=usuario.id, descricao="r", valor=valor, data=data))

    def test_saldo_e_receitas_menos_gastos(self, db, usuario):
        self._receita(usuario, 3000, date(2026, 6, 5))
        self._gasto(usuario, 1250.5, date(2026, 6, 10))
        _db.session.commit()

        resumo = DashboardService().resumo_mensal(usuario.id, 6, 2026)
        assert resumo["receitas_mes"] == 3000
        assert resumo["saldo"] == 1749.5

    def test_saldo_negativo(self, db, usuario):
        self._receita(usuario, 100, date(2026, 6, 5))
        self._gasto(usuario, 300, date(2026, 6, 6))
        _db.session.commit()
        assert DashboardService().resumo_mensal(usuario.id, 6, 2026)["saldo"] == -200

    def test_compara_com_mes_anterior(self, db, usuario):
        self._gasto(usuario, 400, date(2026, 5, 20))
        self._receita(usuario, 2000, date(2026, 5, 5))
        self._gasto(usuario, 500, date(2026, 6, 20))
        self._receita(usuario, 1500, date(2026, 6, 5))
        _db.session.commit()

        resumo = DashboardService().resumo_mensal(usuario.id, 6, 2026)
        anterior = resumo["mes_anterior"]
        assert (anterior["mes"], anterior["ano"]) == (5, 2026)
        assert anterior["total_mes"] == 400
        assert anterior["receitas_mes"] == 2000
        assert anterior["saldo"] == 1600
        assert resumo["variacao_pct"] == {"gastos": 25.0, "receitas": -25.0}

    def test_janeiro_compara_com_dezembro_do_ano_anterior(self, db, usuario):
        self._gasto(usuario, 100, date(2025, 12, 31))
        _db.session.commit()
        anterior = DashboardService().resumo_mensal(usuario.id, 1, 2026)["mes_anterior"]
        assert (anterior["mes"], anterior["ano"], anterior["total_mes"]) == (12, 2025, 100)

    def test_sem_mes_anterior_a_variacao_e_nula(self, db, usuario):
        self._gasto(usuario, 100, date(2026, 6, 1))
        _db.session.commit()
        resumo = DashboardService().resumo_mensal(usuario.id, 6, 2026)
        assert resumo["variacao_pct"] == {"gastos": None, "receitas": None}

    def test_lanca_recorrencias_pendentes(self, db, usuario):
        hoje = hoje_local()
        _db.session.add(Recorrencia(usuario_id=usuario.id, tipo="receita", descricao="Salário",
                                    valor=4000, dia=1, inicio=hoje.replace(day=1)))
        _db.session.commit()
        resumo = DashboardService().resumo_mensal(usuario.id, hoje.month, hoje.year)
        assert resumo["receitas_mes"] == 4000


class TestComparacaoDoMesEmAndamento:
    """No mês atual, a variação compara o mesmo trecho dos dois meses."""

    @staticmethod
    def _hoje(monkeypatch, ano, mes, dia):
        monkeypatch.setattr("app.utils._relogio", lambda: datetime(ano, mes, dia, 15, tzinfo=UTC))

    @staticmethod
    def _gasto(usuario, valor, data):
        categoria = Categoria.query.filter_by(usuario_id=usuario.id).first()
        _db.session.add(Gasto(usuario_id=usuario.id, categoria_id=categoria.id,
                              descricao="g", valor=valor, data=data))

    def test_compara_ate_o_dia_de_hoje(self, db, usuario, monkeypatch):
        self._hoje(monkeypatch, 2026, 6, 6)
        self._gasto(usuario, 100, date(2026, 5, 3))
        self._gasto(usuario, 900, date(2026, 5, 20))
        self._gasto(usuario, 120, date(2026, 6, 2))
        self._gasto(usuario, 500, date(2026, 6, 25))
        _db.session.add(Receita(usuario_id=usuario.id, descricao="r", valor=2000, data=date(2026, 5, 5)))
        _db.session.add(Receita(usuario_id=usuario.id, descricao="r", valor=1500, data=date(2026, 6, 5)))
        _db.session.commit()

        resumo = DashboardService().resumo_mensal(usuario.id, 6, 2026)

        assert resumo["comparacao_ate_dia"] == 6
        assert resumo["variacao_pct"] == {"gastos": 20.0, "receitas": -25.0}
        # Os totais exibidos continuam sendo os dos meses inteiros.
        assert resumo["total_mes"] == 620
        assert resumo["mes_anterior"]["total_mes"] == 1000

    def test_mes_passado_compara_meses_inteiros(self, db, usuario, monkeypatch):
        self._hoje(monkeypatch, 2026, 8, 6)
        assert DashboardService().resumo_mensal(usuario.id, 6, 2026)["comparacao_ate_dia"] is None

    def test_no_ultimo_dia_o_mes_ja_esta_completo(self, db, usuario, monkeypatch):
        self._hoje(monkeypatch, 2026, 6, 30)
        assert DashboardService().resumo_mensal(usuario.id, 6, 2026)["comparacao_ate_dia"] is None

    def test_mes_anterior_mais_curto_vai_ate_o_ultimo_dia_dele(self, db, usuario, monkeypatch):
        self._hoje(monkeypatch, 2026, 3, 30)
        self._gasto(usuario, 100, date(2026, 2, 28))
        self._gasto(usuario, 100, date(2026, 3, 30))
        _db.session.commit()

        resumo = DashboardService().resumo_mensal(usuario.id, 3, 2026)

        assert resumo["comparacao_ate_dia"] == 30
        assert resumo["variacao_pct"]["gastos"] == 0.0
