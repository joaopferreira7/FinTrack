import re
from flask import Blueprint, request, jsonify
from app import db
from app.models import Categoria

categorias_bp = Blueprint('categorias', __name__)

_HEX_COLOR_RE = re.compile(r'^#[0-9A-Fa-f]{6}$')
NOME_MAX = 50


def _validar_categoria(data: dict, partial: bool = False) -> str | None:
    """Valida campos de uma categoria. Retorna msg de erro ou None."""
    if 'nome' in data or not partial:
        nome = str(data.get('nome', '')).strip()
        if not nome:
            return 'Campo nome é obrigatório'
        if len(nome) > NOME_MAX:
            return f'Nome muito longo (máximo {NOME_MAX} caracteres)'

    if 'cor' in data:
        cor = str(data['cor']).strip()
        if not _HEX_COLOR_RE.match(cor):
            return 'Cor inválida. Use formato hexadecimal (#RRGGBB)'

    if 'limite_mensal' in data:
        try:
            lim = float(data['limite_mensal'])
        except (TypeError, ValueError):
            return 'Limite mensal inválido'
        if lim < 0:
            return 'Limite mensal não pode ser negativo'
        if lim > 1_000_000:
            return 'Limite mensal muito alto'

    if 'icone' in data:
        icone = str(data['icone'])
        if len(icone) > 4:          # emojis podem ter até 4 bytes
            return 'Ícone inválido (use apenas um emoji)'

    return None


@categorias_bp.route('/', methods=['GET'])
def listar_categorias():
    """Lista todas as categorias disponíveis."""
    cats = Categoria.query.order_by(Categoria.nome).all()
    return jsonify([c.to_dict() for c in cats]), 200


@categorias_bp.route('/<int:id>', methods=['GET'])
def obter_categoria(id):
    """Retorna uma categoria pelo ID."""
    cat = Categoria.query.get_or_404(id)
    return jsonify(cat.to_dict()), 200


@categorias_bp.route('/', methods=['POST'])
def criar_categoria():
    """
    Cria uma nova categoria.
    Body JSON: { nome, icone (emoji), cor (hex), limite_mensal }
    """
    data = request.get_json()
    if not data:
        return jsonify({'erro': 'Dados inválidos'}), 400

    erro = _validar_categoria(data)
    if erro:
        return jsonify({'erro': erro}), 400

    nome = str(data['nome']).strip()
    if Categoria.query.filter_by(nome=nome).first():
        return jsonify({'erro': 'Categoria já existe'}), 409

    cat = Categoria(
        nome=nome,
        icone=str(data.get('icone', '📦')),
        cor=str(data.get('cor', '#6b7280')),
        limite_mensal=float(data.get('limite_mensal', 0)),
    )
    db.session.add(cat)
    db.session.commit()
    return jsonify(cat.to_dict()), 201


@categorias_bp.route('/<int:id>', methods=['PUT'])
def atualizar_categoria(id):
    """Atualiza os dados de uma categoria."""
    cat = Categoria.query.get_or_404(id)
    data = request.get_json()
    if not data:
        return jsonify({'erro': 'Dados inválidos'}), 400

    erro = _validar_categoria(data, partial=True)
    if erro:
        return jsonify({'erro': erro}), 400

    if 'nome' in data:
        nome = str(data['nome']).strip()
        existente = Categoria.query.filter_by(nome=nome).first()
        if existente and existente.id != id:
            return jsonify({'erro': 'Já existe uma categoria com esse nome'}), 409
        cat.nome = nome
    if 'icone' in data:
        cat.icone = str(data['icone'])
    if 'cor' in data:
        cat.cor = str(data['cor'])
    if 'limite_mensal' in data:
        cat.limite_mensal = float(data['limite_mensal'])

    db.session.commit()
    return jsonify(cat.to_dict()), 200


@categorias_bp.route('/<int:id>', methods=['DELETE'])
def deletar_categoria(id):
    """Remove uma categoria (e todos os gastos vinculados via cascade)."""
    cat = Categoria.query.get_or_404(id)
    db.session.delete(cat)
    db.session.commit()
    return jsonify({'mensagem': 'Categoria removida'}), 200