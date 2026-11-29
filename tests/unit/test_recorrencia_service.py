"""
Testes unitários — geração de lançamentos recorrentes.

Não há agendador: `materializar(usuario_id, hoje)` cria o que estiver
pendente até `hoje`. Os testes passam `hoje` explicitamente para controlar
o calendário.
"""
from datetime import date

import pytest

from app.extensions import db as _db
from app.models import Alerta, Gasto, Receita, Recorrencia
from app.services.recorrencia_service import RecorrenciaService


def _recorrencia(usuario, categoria=None, **kw):
    dados = {
        "tipo": "gasto", "descricao": "Aluguel", "valor": 1500, "dia": 10,
        "inicio": date(2026, 1, 15), "categoria_id": categoria.id if categoria else None,
    }
    dados.update(kw)
    r = Recorrencia(usuario_id=usuario.id, **dados)
    _db.session.add(r)
    _db.session.commit()
    return r


def _datas_gastos(usuario):
    return [g.data for g in Gasto.query.filter_by(usuario_id=usuario.id).order_by(Gasto.data)]


@pytest.fixture
def servico():
    return RecorrenciaService()


class TestCalendario:

    def test_gera_meses_pendentes_desde_o_inicio(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao)       # dia 10, início 15/01

        servico.materializar(usuario.id, hoje=date(2026, 3, 12))

        # 10/01 é antes do início; 10/02 e 10/03 já chegaram.
        assert _datas_gastos(usuario) == [date(2026, 2, 10), date(2026, 3, 10)]

    def test_nao_gera_dia_que_ainda_nao_chegou(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao)

        servico.materializar(usuario.id, hoje=date(2026, 3, 9))

        assert _datas_gastos(usuario) == [date(2026, 2, 10)]

    def test_dia_31_vira_ultimo_dia_do_mes(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao, dia=31, inicio=date(2028, 1, 1))

        servico.materializar(usuario.id, hoje=date(2028, 4, 30))

        assert _datas_gastos(usuario) == [
            date(2028, 1, 31), date(2028, 2, 29), date(2028, 3, 31), date(2028, 4, 30),
        ]

    def test_virada_de_ano(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao, dia=5, inicio=date(2026, 11, 1))

        servico.materializar(usuario.id, hoje=date(2027, 1, 6))

        assert _datas_gastos(usuario) == [date(2026, 11, 5), date(2026, 12, 5), date(2027, 1, 5)]


class TestIdempotencia:

    def test_chamar_duas_vezes_nao_duplica(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao)

        servico.materializar(usuario.id, hoje=date(2026, 3, 12))
        servico.materializar(usuario.id, hoje=date(2026, 3, 12))

        assert len(_datas_gastos(usuario)) == 2

    def test_lancamento_ja_criado_por_outra_requisicao_nao_quebra(
        self, db, usuario, categoria_alimentacao, servico
    ):
        """Duas abas abertas: a outra gerou o mês primeiro. A UNIQUE segura."""
        rec = _recorrencia(usuario, categoria_alimentacao, inicio=date(2026, 2, 1))
        _db.session.add(Gasto(usuario_id=usuario.id, descricao="Aluguel", valor=1500,
                              data=date(2026, 2, 10), categoria_id=categoria_alimentacao.id,
                              recorrencia_id=rec.id))
        _db.session.commit()

        servico.materializar(usuario.id, hoje=date(2026, 3, 12))

        assert _datas_gastos(usuario) == [date(2026, 2, 10), date(2026, 3, 10)]

    def test_lancamento_apagado_pelo_usuario_nao_volta(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao)
        servico.materializar(usuario.id, hoje=date(2026, 3, 12))

        Gasto.query.filter_by(data=date(2026, 2, 10)).delete()
        _db.session.commit()
        servico.materializar(usuario.id, hoje=date(2026, 3, 12))

        assert _datas_gastos(usuario) == [date(2026, 3, 10)]


class TestTipos:

    def test_receita_recorrente_gera_receitas(self, db, usuario, servico):
        _recorrencia(usuario, tipo="receita", descricao="Salário", valor=5000, dia=5)

        servico.materializar(usuario.id, hoje=date(2026, 2, 6))

        receitas = Receita.query.filter_by(usuario_id=usuario.id).all()
        assert [(r.descricao, float(r.valor), r.data) for r in receitas] == [("Salário", 5000.0, date(2026, 2, 5))]
        assert _datas_gastos(usuario) == []

    def test_gasto_gerado_guarda_origem_e_categoria(self, db, usuario, categoria_alimentacao, servico):
        rec = _recorrencia(usuario, categoria_alimentacao)
        servico.materializar(usuario.id, hoje=date(2026, 2, 10))

        gasto = Gasto.query.filter_by(usuario_id=usuario.id).one()
        assert (gasto.recorrencia_id, gasto.categoria_id, gasto.descricao) == (
            rec.id, categoria_alimentacao.id, "Aluguel"
        )

    def test_gasto_gerado_dispara_alerta_de_limite(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao, valor=900, inicio=date(2026, 2, 1))  # limite 800

        servico.materializar(usuario.id, hoje=date(2026, 2, 10))

        assert [a.tipo for a in Alerta.query.filter_by(usuario_id=usuario.id)] == ["critico"]


class TestEstado:

    def test_inativa_nao_gera(self, db, usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao, ativo=False)
        servico.materializar(usuario.id, hoje=date(2026, 3, 12))
        assert _datas_gastos(usuario) == []

    def test_reativar_nao_gera_meses_que_ficou_pausada(self, db, usuario, categoria_alimentacao, servico):
        """Pausar e reativar retoma do mês corrente — não lança o período pausado."""
        rec = _recorrencia(usuario, categoria_alimentacao, inicio=date(2026, 1, 1))
        servico.materializar(usuario.id, hoje=date(2026, 1, 10))

        servico.atualizar(rec.id, usuario.id, {"ativo": False}, hoje=date(2026, 1, 20))
        servico.atualizar(rec.id, usuario.id, {"ativo": True}, hoje=date(2026, 4, 2))
        servico.materializar(usuario.id, hoje=date(2026, 4, 12))

        assert _datas_gastos(usuario) == [date(2026, 1, 10), date(2026, 4, 10)]

    def test_novo_valor_vale_para_os_proximos_meses(self, db, usuario, categoria_alimentacao, servico):
        rec = _recorrencia(usuario, categoria_alimentacao)
        servico.materializar(usuario.id, hoje=date(2026, 2, 10))

        servico.atualizar(rec.id, usuario.id, {"valor": 1600}, hoje=date(2026, 2, 11))
        servico.materializar(usuario.id, hoje=date(2026, 3, 10))

        valores = [float(g.valor) for g in Gasto.query.order_by(Gasto.data)]
        assert valores == [1500.0, 1600.0]

    def test_so_gera_do_proprio_usuario(self, db, usuario, outro_usuario, categoria_alimentacao, servico):
        _recorrencia(usuario, categoria_alimentacao)
        servico.materializar(outro_usuario.id, hoje=date(2026, 3, 12))
        assert _datas_gastos(usuario) == []


def test_corrida_entre_select_e_insert_e_absorvida(db, usuario, categoria_alimentacao):
    """
    A outra requisição grava entre a checagem e o INSERT: a UNIQUE recusa,
    o rollback limpa a sessão e a geração segue sem duplicar nem quebrar.
    """
    from unittest.mock import patch

    rec = _recorrencia(usuario, categoria_alimentacao, inicio=date(2026, 2, 1))
    _db.session.add(Gasto(usuario_id=usuario.id, descricao="Aluguel", valor=1500,
                          data=date(2026, 2, 10), categoria_id=categoria_alimentacao.id,
                          recorrencia_id=rec.id))
    _db.session.commit()

    with patch.object(RecorrenciaService, "_ja_lancado", return_value=False):
        criados = RecorrenciaService().materializar(usuario.id, hoje=date(2026, 3, 12))

    assert criados == 1                       # só março; fevereiro já existia
    assert _datas_gastos(usuario) == [date(2026, 2, 10), date(2026, 3, 10)]
