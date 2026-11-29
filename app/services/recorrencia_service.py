"""
Serviço de lançamentos recorrentes.

Sem agendador (cron, Celery): os lançamentos de cada mês são criados sob
demanda, quando o usuário abre o dashboard ou uma listagem. Assim não há
processo extra para manter no ar, e quem fica um mês sem abrir o app
encontra tudo lançado na volta — cada lançamento com a data certa.

Garantias:
  - cada (recorrência, data) é lançado uma única vez — a UNIQUE no banco
    segura até duas requisições gerando ao mesmo tempo;
  - lançamento apagado pelo usuário não volta (`ultima_geracao` já passou);
  - dia 29–31 vira o último dia em meses mais curtos;
  - pausar e reativar retoma do mês corrente, sem lançar o período pausado.
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from app.exceptions import NotFoundError
from app.extensions import db
from app.models import Categoria, Gasto, Receita, Recorrencia
from app.utils import utcnow


def _proximo_mes(d: date) -> date:
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def _mes_anterior(d: date) -> date:
    return date(d.year - (d.month == 1), (d.month - 2) % 12 + 1, 1)


def _data_no_mes(primeiro_dia: date, dia: int) -> date:
    ultimo = monthrange(primeiro_dia.year, primeiro_dia.month)[1]
    return primeiro_dia.replace(day=min(dia, ultimo))


def datas_pendentes(rec: Recorrencia, hoje: date) -> list[date]:
    """Datas que já chegaram e ainda não foram lançadas para `rec`."""
    mes = _proximo_mes(rec.ultima_geracao) if rec.ultima_geracao else rec.inicio.replace(day=1)
    limite = hoje.replace(day=1)
    datas = []
    while mes <= limite:
        data = _data_no_mes(mes, rec.dia)
        if rec.inicio <= data <= hoje:
            datas.append(data)
        mes = _proximo_mes(mes)
    return datas


class RecorrenciaService:

    # ── geração ───────────────────────────────────────────

    def materializar(self, usuario_id: int, hoje: date | None = None) -> int:
        """Lança tudo o que estiver pendente até `hoje`. Devolve quantos foram criados."""
        hoje = hoje or utcnow().date()
        criados = 0
        ids = [
            r.id for r in
            Recorrencia.query.filter_by(usuario_id=usuario_id, ativo=True)
            .with_entities(Recorrencia.id).all()
        ]
        for rec_id in ids:
            rec = db.session.get(Recorrencia, rec_id)
            for data in datas_pendentes(rec, hoje):
                if self._lancar(rec, data):
                    criados += 1
                # Avança mesmo quando outra requisição lançou primeiro.
                rec = db.session.get(Recorrencia, rec_id)
                rec.ultima_geracao = data.replace(day=1)
                db.session.commit()
        return criados

    def _lancar(self, rec: Recorrencia, data: date) -> bool:
        modelo = Gasto if rec.tipo == "gasto" else Receita
        if self._ja_lancado(modelo, rec.id, data):
            return False

        campos = {
            "usuario_id":     rec.usuario_id,
            "descricao":      rec.descricao,
            "valor":          rec.valor,
            "data":           data,
            "recorrencia_id": rec.id,
        }
        if modelo is Gasto:
            campos["categoria_id"] = rec.categoria_id
        lancamento = modelo(**campos)

        db.session.add(lancamento)
        try:
            db.session.commit()
        except IntegrityError:
            # Corrida: outra requisição lançou entre o SELECT e o INSERT.
            db.session.rollback()
            return False

        if modelo is Gasto:
            from app.services.gasto_service import GastoService
            GastoService().verificar_limite(lancamento)
        return True

    @staticmethod
    def _ja_lancado(modelo, recorrencia_id: int, data: date) -> bool:
        return db.session.query(
            modelo.query.filter_by(recorrencia_id=recorrencia_id, data=data).exists()
        ).scalar()

    # ── CRUD ──────────────────────────────────────────────

    def listar(self, usuario_id: int) -> list[dict]:
        recs = (
            Recorrencia.query.filter_by(usuario_id=usuario_id)
            .order_by(Recorrencia.tipo, Recorrencia.dia, Recorrencia.descricao)
            .all()
        )
        return [r.to_dict() for r in recs]

    def criar(self, usuario_id: int, dados: dict, hoje: date | None = None) -> dict:
        hoje = hoje or utcnow().date()
        if dados["tipo"] == "gasto":
            self._validar_categoria(dados["categoria_id"], usuario_id)

        rec = Recorrencia(
            usuario_id   = usuario_id,
            tipo         = dados["tipo"],
            descricao    = dados["descricao"].strip(),
            valor        = Decimal(str(dados["valor"])),
            categoria_id = dados.get("categoria_id") if dados["tipo"] == "gasto" else None,
            dia          = dados["dia"],
            inicio       = dados.get("inicio") or hoje,
            ativo        = dados.get("ativo", True),
        )
        db.session.add(rec)
        db.session.commit()

        self.materializar(usuario_id, hoje)
        return db.session.get(Recorrencia, rec.id).to_dict()

    def atualizar(self, id: int, usuario_id: int, dados: dict, hoje: date | None = None) -> dict:
        hoje = hoje or utcnow().date()
        rec  = self._obter(id, usuario_id)

        if "categoria_id" in dados and rec.tipo == "gasto":
            self._validar_categoria(dados["categoria_id"], usuario_id)
            rec.categoria_id = dados["categoria_id"]
        if "descricao" in dados: rec.descricao = dados["descricao"].strip()
        if "valor"     in dados: rec.valor     = Decimal(str(dados["valor"]))
        if "dia"       in dados: rec.dia       = dados["dia"]

        if "ativo" in dados:
            reativando = dados["ativo"] and not rec.ativo
            rec.ativo = dados["ativo"]
            if reativando:
                # Retoma do mês corrente: o período pausado não é lançado.
                retomada = _mes_anterior(hoje)
                if not rec.ultima_geracao or rec.ultima_geracao < retomada:
                    rec.ultima_geracao = retomada

        db.session.commit()
        self.materializar(usuario_id, hoje)
        return db.session.get(Recorrencia, id).to_dict()

    def deletar(self, id: int, usuario_id: int) -> None:
        """Apaga a recorrência; os lançamentos já feitos ficam (recorrencia_id vira NULL)."""
        rec = self._obter(id, usuario_id)
        db.session.delete(rec)
        db.session.commit()

    # ── helpers ───────────────────────────────────────────

    def _obter(self, id: int, usuario_id: int) -> Recorrencia:
        rec = Recorrencia.query.filter_by(id=id, usuario_id=usuario_id).first()
        if not rec:
            raise NotFoundError("Recorrência não encontrada.")
        return rec

    @staticmethod
    def _validar_categoria(categoria_id: int | None, usuario_id: int) -> None:
        if not categoria_id or not Categoria.query.filter_by(id=categoria_id, usuario_id=usuario_id).first():
            raise NotFoundError(f"Categoria {categoria_id} não encontrada.")
