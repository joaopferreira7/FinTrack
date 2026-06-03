import json
import requests
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from app import db
from app.models import Gasto, Categoria, Perfil

ia_bp = Blueprint('ia', __name__)

GROQ_API_URL = 'https://api.groq.com/openai/v1/chat/completions'
GROQ_MODEL   = 'llama-3.3-70b-versatile'
MSG_MAX_LEN  = 1000


def _chamar_groq(messages: list, max_tokens: int = 1000) -> str:
    api_key = current_app.config.get('GROQ_API_KEY', '')
    if not api_key:
        return '⚠️ Configure a variável GROQ_API_KEY no arquivo .env para usar análises com IA.'
    try:
        resp = requests.post(
            GROQ_API_URL,
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'},
            json={'model': GROQ_MODEL, 'max_tokens': max_tokens, 'messages': messages},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()['choices'][0]['message']['content']
    except requests.HTTPError as e:
        status = getattr(e.response, 'status_code', '?')
        if status == 401: return '❌ Chave de API inválida. Verifique GROQ_API_KEY no .env.'
        if status == 429: return '⏳ Limite de requisições atingido. Tente novamente em alguns segundos.'
        return f'❌ Erro ao chamar a IA (código {status}). Tente novamente.'
    except requests.Timeout:
        return '⏱️ A IA demorou demais para responder. Tente novamente.'
    except Exception:
        return '❌ Não foi possível conectar à IA. Verifique sua conexão.'


def _montar_contexto_financeiro(mes: int, ano: int) -> dict:
    gastos = Gasto.query.filter(
        db.extract('month', Gasto.data) == mes,
        db.extract('year',  Gasto.data) == ano,
    ).all()

    total = sum(g.valor for g in gastos)
    por_cat = {}
    for g in gastos:
        nome = g.categoria.nome
        por_cat[nome] = por_cat.get(nome, 0) + g.valor

    categorias_texto = '\n'.join(
        f'  - {nome}: R${valor:.2f} ({valor/total*100:.1f}%)'
        for nome, valor in sorted(por_cat.items(), key=lambda x: -x[1])
    ) if total > 0 else '  Nenhum gasto registrado.'

    limites = {c.nome: c.limite_mensal for c in Categoria.query.all() if c.limite_mensal > 0}
    alertas = [
        f'{nome}: {valor/limites[nome]*100:.0f}% do limite utilizado'
        for nome, valor in por_cat.items()
        if nome in limites and limites[nome] > 0 and valor/limites[nome] >= 0.8
    ]

    return {
        'mes': mes, 'ano': ano, 'total': total,
        'qtd': len(gastos), 'por_cat_texto': categorias_texto, 'alertas': alertas,
    }


def _texto_perfil(perfil) -> str:
    """Monta linha de contexto do perfil para incluir nos prompts da IA."""
    if not perfil:
        return ''
    partes = []
    if perfil.salario:
        partes.append(f'renda líquida mensal de R${perfil.salario:.2f}')
    objetivo_label = {
        'economizar': 'economizar dinheiro',
        'dividas':    'quitar dívidas',
        'investir':   'investir',
        'controlar':  'controlar os gastos',
    }.get(perfil.objetivo or 'controlar', 'controlar os gastos')
    partes.append(f'objetivo: {objetivo_label}')
    situacao_label = {
        'individual': 'pessoa solteira/individual',
        'casal':      'casal (renda combinada)',
        'familia':    'família com dependentes',
    }.get(perfil.situacao or 'individual', 'individual')
    partes.append(f'situação: {situacao_label}')
    return 'Perfil do usuário: ' + ', '.join(partes) + '.'


# ── ENDPOINTS ────────────────────────────────────────────────

@ia_bp.route('/analisar', methods=['POST'])
def analisar_gastos():
    body = request.get_json() or {}
    agora = datetime.utcnow()
    mes = int(body.get('mes', agora.month))
    ano = int(body.get('ano', agora.year))
    if not (1 <= mes <= 12) or not (2000 <= ano <= 2100):
        return jsonify({'erro': 'Mês ou ano inválido'}), 400

    ctx    = _montar_contexto_financeiro(mes, ano)
    perfil = Perfil.query.first()

    if ctx['total'] == 0:
        return jsonify({'analise': 'Nenhum gasto registrado neste mês para analisar.'}), 200

    # Adiciona contexto de % da renda quando salário disponível
    renda_ctx = ''
    if perfil and perfil.salario:
        pct_renda = ctx['total'] / perfil.salario * 100
        renda_ctx = f'\nPercentual da renda comprometido: {pct_renda:.1f}% (R${ctx["total"]:.2f} de R${perfil.salario:.2f})'

    system_msg = (
        'Você é um consultor financeiro pessoal amigável e direto. '
        'Responda sempre em português brasileiro. Não use markdown excessivo.'
    )
    user_msg = f"""Analise os gastos de {mes:02d}/{ano}:

{_texto_perfil(perfil)}

Total gasto: R${ctx['total']:.2f}{renda_ctx}
Transações: {ctx['qtd']}

Por categoria:
{ctx['por_cat_texto']}

{('Limites próximos ou ultrapassados: ' + ', '.join(ctx['alertas'])) if ctx['alertas'] else 'Todos os limites sob controle.'}

Forneça:
1. Avaliação geral considerando o perfil (2-3 frases)
2. Ponto mais preocupante (1-2 frases)
3. 2 dicas práticas para economizar alinhadas ao objetivo do usuário
4. Mensagem motivacional curta"""

    analise = _chamar_groq([
        {'role': 'system', 'content': system_msg},
        {'role': 'user',   'content': user_msg},
    ])
    return jsonify({'analise': analise, 'mes': mes, 'ano': ano}), 200


@ia_bp.route('/dica', methods=['GET'])
def dica_do_dia():
    perfil = Perfil.query.first()
    contexto = _texto_perfil(perfil) if perfil else ''
    dica = _chamar_groq([{
        'role': 'user',
        'content': (
            f'{contexto}\n' if contexto else ''
        ) + (
            'Dê uma dica financeira prática e objetiva em 2-3 frases, '
            'em português brasileiro informal. Seja criativo e útil.'
        )
    }], max_tokens=300)
    return jsonify({'dica': dica}), 200


@ia_bp.route('/chat', methods=['POST'])
def chat():
    body     = request.get_json() or {}
    agora    = datetime.utcnow()
    mes      = int(body.get('mes', agora.month))
    ano      = int(body.get('ano', agora.year))
    historico = body.get('historico', [])
    mensagem  = str(body.get('mensagem', '')).strip()

    if not mensagem:
        return jsonify({'erro': 'Mensagem vazia'}), 400
    if len(mensagem) > MSG_MAX_LEN:
        return jsonify({'erro': f'Mensagem muito longa (máximo {MSG_MAX_LEN} caracteres)'}), 400
    if not (1 <= mes <= 12) or not (2000 <= ano <= 2100):
        return jsonify({'erro': 'Mês ou ano inválido'}), 400

    ctx    = _montar_contexto_financeiro(mes, ano)
    perfil = Perfil.query.first()

    renda_linha = ''
    if perfil and perfil.salario and ctx['total'] > 0:
        renda_linha = f'\n- Percentual da renda usado: {ctx["total"]/perfil.salario*100:.1f}%'

    system_msg = f"""Você é o FinBot, assistente financeiro pessoal do FinTrack. \
Responda sempre em português brasileiro de forma clara e amigável. \
Não use markdown excessivo.

{_texto_perfil(perfil)}

Contexto financeiro atual ({mes:02d}/{ano}):
- Total gasto: R${ctx['total']:.2f} em {ctx['qtd']} transações{renda_linha}
- Por categoria:
{ctx['por_cat_texto']}
{('- Alertas: ' + '; '.join(ctx['alertas'])) if ctx['alertas'] else '- Todos os limites sob controle.'}

Responda perguntas sobre finanças pessoais, análise de gastos e dicas de economia."""

    messages = [{'role': 'system', 'content': system_msg}]
    for h in historico[-10:]:
        role    = h.get('role', '')
        content = str(h.get('content', '')).strip()
        if role in ('user', 'assistant') and content:
            messages.append({'role': role, 'content': content[:MSG_MAX_LEN]})
    messages.append({'role': 'user', 'content': mensagem})

    resposta = _chamar_groq(messages, max_tokens=600)
    return jsonify({'resposta': resposta}), 200


@ia_bp.route('/sugerir-limites', methods=['POST'])
def sugerir_limites():
    """
    Recebe o perfil e pede à IA para sugerir limites mensais por categoria.
    Body JSON: { salario, objetivo, situacao }
    Retorna: { sugestoes: { "nome_categoria": valor }, explicacao: str }
    """
    body = request.get_json() or {}

    try:
        salario = float(body.get('salario', 0))
    except (TypeError, ValueError):
        return jsonify({'erro': 'Salário inválido'}), 400

    objetivo  = str(body.get('objetivo', 'controlar'))
    situacao  = str(body.get('situacao', 'individual'))
    categorias = Categoria.query.order_by(Categoria.nome).all()

    if not categorias:
        return jsonify({'erro': 'Nenhuma categoria cadastrada'}), 400

    nomes_cats = ', '.join(c.nome for c in categorias)

    objetivo_label = {
        'economizar': 'economizar o máximo possível',
        'dividas':    'quitar dívidas (ser conservador nos gastos)',
        'investir':   'sobrar dinheiro para investir',
        'controlar':  'apenas controlar e entender os gastos',
    }.get(objetivo, 'controlar os gastos')

    situacao_label = {
        'individual': 'pessoa solteira morando sozinha ou com família',
        'casal':      'casal (a renda informada já é a combinada)',
        'familia':    'família com filhos/dependentes',
    }.get(situacao, 'individual')

    salario_texto = f'R${salario:.2f}' if salario > 0 else 'não informada (use valores relativos razoáveis)'

    prompt = f"""Você é um consultor financeiro especialista em finanças pessoais brasileiras.

Perfil do usuário:
- Renda líquida mensal: {salario_texto}
- Objetivo financeiro: {objetivo_label}
- Situação: {situacao_label}
- Categorias de gastos cadastradas: {nomes_cats}

Sua tarefa:
1. Sugira um limite mensal em reais para CADA categoria listada.
2. Use a regra 50/30/20 como base, adaptando ao objetivo e situação.
3. Se o objetivo for quitar dívidas ou economizar, seja mais conservador em lazer e roupas.
4. Considere a realidade de custos brasileiros (aluguel, alimentação, transporte, etc).
5. Se a renda não foi informada, use valores absolutos razoáveis para uma renda média brasileira.

Responda APENAS com um JSON válido, sem texto antes ou depois, sem markdown, no formato:
{{
  "sugestoes": {{
    "nome_exato_da_categoria": valor_numerico_sem_simbolo,
    ...
  }},
  "explicacao": "2-3 frases explicando a lógica usada, em português informal"
}}

Os nomes das categorias no JSON devem ser EXATAMENTE iguais aos listados acima."""

    raw = _chamar_groq([{'role': 'user', 'content': prompt}], max_tokens=800)

    # Tenta extrair e parsear o JSON da resposta
    try:
        # Remove possíveis blocos de markdown ```json ... ```
        limpo = raw.strip()
        if '```' in limpo:
            limpo = limpo.split('```')[1]
            if limpo.startswith('json'):
                limpo = limpo[4:]
        parsed = json.loads(limpo)
        sugestoes = parsed.get('sugestoes', {})
        explicacao = parsed.get('explicacao', '')

        # Valida que os valores são numéricos e positivos
        sugestoes_validas = {}
        for nome, valor in sugestoes.items():
            try:
                v = float(valor)
                if v > 0:
                    sugestoes_validas[nome] = round(v, 2)
            except (TypeError, ValueError):
                pass

        return jsonify({'sugestoes': sugestoes_validas, 'explicacao': explicacao}), 200

    except (json.JSONDecodeError, KeyError, IndexError):
        # Se a IA não retornou JSON válido, devolve a resposta bruta como explicação
        return jsonify({
            'sugestoes': {},
            'explicacao': raw,
            'erro_parse': True,
        }), 200


@ia_bp.route('/aplicar-limites', methods=['POST'])
def aplicar_limites():
    """
    Aplica os limites sugeridos nas categorias e salva o perfil.
    Body JSON: { limites: {"nome": valor}, salario?, objetivo?, situacao? }
    """
    body   = request.get_json() or {}
    limites = body.get('limites', {})

    if not limites:
        return jsonify({'erro': 'Nenhum limite informado'}), 400

    atualizadas = 0
    for cat in Categoria.query.all():
        if cat.nome in limites:
            try:
                novo = float(limites[cat.nome])
                if novo >= 0:
                    cat.limite_mensal = round(novo, 2)
                    atualizadas += 1
            except (TypeError, ValueError):
                pass

    # Atualiza perfil junto
    from app.models import Perfil
    perfil = Perfil.query.first()
    if not perfil:
        perfil = Perfil()
        db.session.add(perfil)

    if 'salario' in body and body['salario'] is not None:
        try:
            perfil.salario = float(body['salario'])
        except (TypeError, ValueError):
            pass
    if 'objetivo' in body:
        perfil.objetivo = str(body['objetivo'])
    if 'situacao' in body:
        perfil.situacao = str(body['situacao'])
    perfil.onboarding_completo = True

    db.session.commit()
    return jsonify({'atualizadas': atualizadas, 'mensagem': f'{atualizadas} categorias atualizadas'}), 200