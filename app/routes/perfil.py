from flask import Blueprint, jsonify, request
from datetime import datetime
from app import db
from app.models import Perfil

perfil_bp = Blueprint('perfil', __name__)

OBJETIVOS_VALIDOS  = {'economizar', 'dividas', 'investir', 'controlar'}
SITUACOES_VALIDAS  = {'individual', 'casal', 'familia'}
SALARIO_MAX        = 500_000.0


def _get_or_create_perfil():
    perfil = Perfil.query.first()
    if not perfil:
        perfil = Perfil()
        db.session.add(perfil)
        db.session.commit()
    return perfil


@perfil_bp.route('/', methods=['GET'])
def obter_perfil():
    """Retorna o perfil financeiro atual."""
    return jsonify(_get_or_create_perfil().to_dict()), 200


@perfil_bp.route('/', methods=['PUT'])
def atualizar_perfil():
    """
    Atualiza o perfil financeiro.
    Body JSON: { salario?, objetivo?, situacao?, onboarding_completo? }
    """
    data = request.get_json() or {}
    perfil = _get_or_create_perfil()

    if 'salario' in data:
        sal = data['salario']
        if sal is not None:
            try:
                sal = float(sal)
            except (TypeError, ValueError):
                return jsonify({'erro': 'Salário inválido'}), 400
            if sal < 0:
                return jsonify({'erro': 'Salário não pode ser negativo'}), 400
            if sal > SALARIO_MAX:
                return jsonify({'erro': 'Valor de salário muito alto'}), 400
        perfil.salario = sal

    if 'objetivo' in data:
        obj = str(data['objetivo']).strip().lower()
        if obj not in OBJETIVOS_VALIDOS:
            return jsonify({'erro': f'Objetivo inválido. Use: {", ".join(OBJETIVOS_VALIDOS)}'}), 400
        perfil.objetivo = obj

    if 'situacao' in data:
        sit = str(data['situacao']).strip().lower()
        if sit not in SITUACOES_VALIDAS:
            return jsonify({'erro': f'Situação inválida. Use: {", ".join(SITUACOES_VALIDAS)}'}), 400
        perfil.situacao = sit

    if 'onboarding_completo' in data:
        perfil.onboarding_completo = bool(data['onboarding_completo'])

    perfil.atualizado_em = datetime.utcnow()
    db.session.commit()
    return jsonify(perfil.to_dict()), 200