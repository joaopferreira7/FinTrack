import re
from flask import Blueprint, request, jsonify
from datetime import datetime, date
from app import db
from app.models import Gasto, Categoria, Alerta

gastos_bp = Blueprint('gastos', __name__)

# ── Limites de validação ──
DESC_MAX  = 200
DESC_MIN  = 1
VALOR_MAX = 1_000_000.0


def _validar_gasto(data: dict, partial: bool = False) -> str | None:
    """
    Valida campos de um gasto.
    partial=True: só valida campos presentes (para PUT).
    Retorna string de erro ou None se válido.
    """
    if 'descricao' in data or not partial:
        desc = str(data.get('descricao', '')).strip()
        if len(desc) < DESC_MIN:
            return 'Descrição não pode ser vazia'
        if len(desc) > DESC_MAX:
            return f'Descrição muito longa (máximo {DESC_MAX} caracteres)'

    if 'valor' in data or not partial:
        try:
            valor = float(data.get('valor', 0))
        except (TypeError, ValueError):
            return 'Valor inválido'
        if valor <= 0:
            return 'Valor deve ser maior que zero'
        if valor > VALOR_MAX:
            return f'Valor muito alto (máximo R$ {VALOR_MAX:,.2f})'

    if 'data' in data:
        try:
            d = datetime.strptime(data['data'], '%Y-%m-%d').date()
        except ValueError:
            return 'Formato de data inválido. Use YYYY-MM-DD'
        if d.year < 2000 or d.year > date.today().year + 1:
            return 'Data fora do intervalo permitido'

    return None


@gastos_bp.route('/', methods=['GET'])
def listar_gastos():
    """
    Lista todos os gastos com filtros opcionais.
    Query params: mes (int), ano (int), categoria_id (int)
    """
    query = Gasto.query

    mes = request.args.get('mes', type=int)
    ano = request.args.get('ano', type=int)
    categoria_id = request.args.get('categoria_id', type=int)

    if mes and 1 <= mes <= 12:
        query = query.filter(db.extract('month', Gasto.data) == mes)
    if ano and 2000 <= ano <= 2100:
        query = query.filter(db.extract('year', Gasto.data) == ano)
    if categoria_id:
        query = query.filter_by(categoria_id=categoria_id)

    gastos = query.order_by(Gasto.data.desc()).limit(500).all()
    return jsonify([g.to_dict() for g in gastos]), 200


@gastos_bp.route('/<int:id>', methods=['GET'])
def obter_gasto(id):
    """Retorna um gasto específico pelo ID."""
    gasto = Gasto.query.get_or_404(id)
    return jsonify(gasto.to_dict()), 200


@gastos_bp.route('/', methods=['POST'])
def criar_gasto():
    """
    Cria um novo gasto.
    Body JSON: { descricao, valor, data (YYYY-MM-DD), categoria_id }
    """
    data = request.get_json()
    if not data:
        return jsonify({'erro': 'Dados inválidos'}), 400

    for campo in ['descricao', 'valor', 'categoria_id']:
        if campo not in data:
            return jsonify({'erro': f'Campo obrigatório ausente: {campo}'}), 400

    erro = _validar_gasto(data)
    if erro:
        return jsonify({'erro': erro}), 400

    if not Categoria.query.get(data['categoria_id']):
        return jsonify({'erro': 'Categoria não encontrada'}), 404

    data_gasto = datetime.strptime(
        data.get('data', datetime.utcnow().strftime('%Y-%m-%d')), '%Y-%m-%d'
    ).date()

    gasto = Gasto(
        descricao=str(data['descricao']).strip(),
        valor=float(data['valor']),
        data=data_gasto,
        categoria_id=int(data['categoria_id']),
    )
    db.session.add(gasto)
    db.session.commit()

    _verificar_limite(gasto)

    return jsonify(gasto.to_dict()), 201


@gastos_bp.route('/<int:id>', methods=['PUT'])
def atualizar_gasto(id):
    """Atualiza um gasto existente."""
    gasto = Gasto.query.get_or_404(id)
    data = request.get_json()
    if not data:
        return jsonify({'erro': 'Dados inválidos'}), 400

    erro = _validar_gasto(data, partial=True)
    if erro:
        return jsonify({'erro': erro}), 400

    if 'descricao' in data:
        gasto.descricao = str(data['descricao']).strip()
    if 'valor' in data:
        gasto.valor = float(data['valor'])
    if 'data' in data:
        gasto.data = datetime.strptime(data['data'], '%Y-%m-%d').date()
    if 'categoria_id' in data:
        if not Categoria.query.get(data['categoria_id']):
            return jsonify({'erro': 'Categoria não encontrada'}), 404
        gasto.categoria_id = int(data['categoria_id'])

    db.session.commit()
    return jsonify(gasto.to_dict()), 200


@gastos_bp.route('/<int:id>', methods=['DELETE'])
def deletar_gasto(id):
    """Remove um gasto pelo ID."""
    gasto = Gasto.query.get_or_404(id)
    db.session.delete(gasto)
    db.session.commit()
    return jsonify({'mensagem': 'Gasto removido com sucesso'}), 200


def _verificar_limite(gasto: Gasto):
    """Gera alertas automáticos quando o limite mensal for ultrapassado."""
    cat = gasto.categoria
    if not cat or cat.limite_mensal <= 0:
        return

    mes = gasto.data.month
    ano = gasto.data.year

    total = db.session.query(db.func.sum(Gasto.valor)).filter(
        Gasto.categoria_id == cat.id,
        db.extract('month', Gasto.data) == mes,
        db.extract('year',  Gasto.data) == ano,
    ).scalar() or 0

    pct = (total / cat.limite_mensal) * 100

    if pct >= 100:
        msg = (f'{cat.icone} Limite ESTOURADO em {cat.nome}! '
               f'Gasto R${total:.2f} de R${cat.limite_mensal:.2f} ({pct:.0f}%)')
        db.session.add(Alerta(mensagem=msg, tipo='critico'))
        db.session.commit()
    elif pct >= 80:
        msg = (f'{cat.icone} Atenção! Você usou {pct:.0f}% do limite de {cat.nome} '
               f'(R${total:.2f} / R${cat.limite_mensal:.2f})')
        db.session.add(Alerta(mensagem=msg, tipo='aviso'))
        db.session.commit()