"""
Horários e datas no fuso certo.

Duas regras:
  - instantes (criado_em...) são guardados em UTC e saem da API com o offset,
    para o navegador converter para a hora de quem está olhando;
  - "hoje" (data padrão de lançamento, recorrências, mês atual) é o dia em
    São Paulo, não o dia em UTC — senão, depois das 21h, o app já está
    "amanhã".
"""
import json
from datetime import UTC, date, datetime

import pytest

from app import utils
from app.models import Alerta, Gasto, Receita
from app.schemas.common import PeriodoSchema
from app.schemas.gasto import GastoCreateSchema
from app.services.conta_service import ContaService
from app.services.exportacao_service import _nome_arquivo
from app.services.gasto_service import GastoService
from app.services.receita_service import ReceitaService
from app.services.recorrencia_service import RecorrenciaService


@pytest.fixture
def relogio(monkeypatch):
    """Fixa o "agora" da aplicação num instante dado em UTC."""
    def fixar(*partes):
        instante = datetime(*partes, tzinfo=UTC)
        monkeypatch.setattr(utils, "_relogio", lambda: instante)
    return fixar


# 01:30 UTC do dia 10 = 22:30 do dia 9 em São Paulo.
NOITE_DO_DIA_9 = (2026, 3, 10, 1, 30)


class TestHojeLocal:

    def test_de_noite_o_dia_ainda_e_o_de_sao_paulo(self, relogio):
        relogio(*NOITE_DO_DIA_9)
        assert utils.hoje_local() == date(2026, 3, 9)

    def test_utcnow_continua_em_utc_e_sem_tzinfo(self, relogio):
        relogio(*NOITE_DO_DIA_9)
        assert utils.utcnow() == datetime(2026, 3, 10, 1, 30)


class TestDatasPadrao:

    def test_gasto_sem_data_usa_o_dia_local(self, relogio, usuario, categoria_alimentacao):
        relogio(*NOITE_DO_DIA_9)
        criado = GastoService().criar(
            usuario.id, {"descricao": "Jantar", "valor": 10, "categoria_id": categoria_alimentacao.id}
        )
        assert criado["data"] == "2026-03-09"

    def test_receita_sem_data_usa_o_dia_local(self, relogio, usuario):
        relogio(*NOITE_DO_DIA_9)
        criada = ReceitaService().criar(usuario.id, {"descricao": "Venda", "valor": 10})
        assert criada["data"] == "2026-03-09"

    @pytest.mark.parametrize("modelo", [Gasto, Receita])
    def test_padrao_da_coluna_usa_o_dia_local(self, relogio, db, usuario, modelo):
        relogio(*NOITE_DO_DIA_9)
        lancamento = modelo(usuario_id=usuario.id, descricao="x", valor=1)
        db.session.add(lancamento)
        db.session.commit()
        assert lancamento.data == date(2026, 3, 9)


class TestRecorrencias:

    DADOS = {"tipo": "receita", "descricao": "Salário", "valor": 100, "dia": 10,
             "inicio": date(2026, 3, 1)}

    def test_nao_lanca_o_dia_10_na_noite_do_dia_9(self, relogio, usuario):
        relogio(*NOITE_DO_DIA_9)
        RecorrenciaService().criar(usuario.id, dict(self.DADOS))
        RecorrenciaService().materializar(usuario.id)
        assert Receita.query.filter_by(usuario_id=usuario.id).count() == 0

    def test_sem_inicio_comeca_no_dia_local(self, relogio, usuario):
        relogio(*NOITE_DO_DIA_9)
        rec = RecorrenciaService().criar(usuario.id, {**self.DADOS, "inicio": None})
        assert rec["inicio"] == "2026-03-09"

    def test_reativar_na_ultima_noite_do_mes_retoma_o_mes_local(self, relogio, usuario):
        """31/03 às 22h em São Paulo já é abril em UTC: março não pode ser pulado."""
        relogio(2026, 3, 1, 12, 0)
        servico = RecorrenciaService()
        rec = servico.criar(usuario.id, {**self.DADOS, "dia": 31, "ativo": False})

        relogio(2026, 4, 1, 1, 0)
        servico.atualizar(rec["id"], usuario.id, {"ativo": True})

        datas = [r.data for r in Receita.query.filter_by(usuario_id=usuario.id)]
        assert datas == [date(2026, 3, 31)]


class TestPeriodoPadrao:

    def test_mes_atual_e_o_de_sao_paulo(self, relogio):
        relogio(2026, 12, 1, 2, 0)
        assert PeriodoSchema().load({}) == {"mes": 11, "ano": 2026}

    def test_virada_de_ano(self, relogio):
        relogio(2027, 1, 1, 1, 0)
        assert PeriodoSchema().load({}) == {"mes": 12, "ano": 2026}


def test_limite_de_ano_futuro_segue_o_relogio_da_app(relogio):
    relogio(2030, 6, 1, 12, 0)
    dados = GastoCreateSchema().load(
        {"descricao": "x y", "valor": 1, "categoria_id": 1, "data": "2031-01-01"}
    )
    assert dados["data"] == date(2031, 1, 1)


def test_nome_do_csv_usa_o_dia_local(relogio):
    relogio(*NOITE_DO_DIA_9)
    assert _nome_arquivo("gastos", None, None) == "fintrack_gastos_2026-03-09.csv"


class TestInstantesSaemComOffset:

    def test_usuario(self, usuario):
        assert _offset_em_segundos(usuario.to_dict()["criado_em"]) == 0

    @pytest.mark.parametrize("modelo", [Gasto, Receita])
    def test_lancamentos(self, relogio, db, usuario, modelo):
        relogio(*NOITE_DO_DIA_9)
        lancamento = modelo(usuario_id=usuario.id, descricao="x", valor=1)
        db.session.add(lancamento)
        db.session.commit()
        assert lancamento.to_dict()["criado_em"] == "2026-03-10T01:30:00+00:00"

    def test_alerta(self, relogio, db, usuario):
        relogio(*NOITE_DO_DIA_9)
        alerta = Alerta(usuario_id=usuario.id, mensagem="x")
        db.session.add(alerta)
        db.session.commit()
        assert alerta.to_dict()["criado_em"] == "2026-03-10T01:30:00+00:00"

    def test_exportacao_da_conta(self, relogio, usuario):
        relogio(*NOITE_DO_DIA_9)
        dados = json.loads(ContaService().exportar(usuario.id).get_data(as_text=True))
        assert dados["exportado_em"] == "2026-03-10T01:30:00+00:00"


def _offset_em_segundos(iso: str) -> float:
    offset = datetime.fromisoformat(iso).utcoffset()
    assert offset is not None, f"{iso} saiu sem fuso"
    return offset.total_seconds()
