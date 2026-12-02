"""A landing (/inicio): página standalone, com números vindos do mês de demonstração."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from app.landing import DEMO_JSON, DIA_FIM_LANCAR
from app.services.gasto_service import GastoService

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def html(client):
    resp = client.get("/inicio")
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


@pytest.fixture(scope="module")
def demo():
    return json.loads(DEMO_JSON.read_text(encoding="utf-8"))


def test_landing_e_uma_pagina_propria_e_nao_o_spa(html):
    assert "Veja o mês antes que ele acabe." in html
    assert 'id="auth-container"' not in html
    assert 'id="app-container"' not in html


def test_convite_para_criar_conta_nao_espera_o_fim_da_pagina(html):
    """O cabeçalho da primeira dobra e o botão que acompanha a rolagem levam ao cadastro."""
    topo = html.split('<header class="topo">')[1].split("</header>")[0]
    assert 'href="/#criar-conta"' in topo
    assert 'id="cta-fixo"' in html
    # O fechamento mantém o botão grande: são três convites, não só o do fim.
    assert html.count('href="/#criar-conta"') == 3


def test_landing_tem_metadados_de_compartilhamento(html):
    assert 'property="og:title"' in html
    assert 'property="og:description"' in html
    assert 'property="og:image" content="http://localhost/static/landing/og.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html


def test_imagem_de_compartilhamento_e_favicon_existem(client, html):
    assert 'rel="icon"' in html
    for caminho in ("/static/landing/og.png", "/static/favicon.svg"):
        assert client.get(caminho).status_code == 200


def test_rotulos_decorativos_nao_voltam(html):
    """O `.rotulo` só legenda dado de demonstração: nunca antecede um título."""
    rotulos = re.findall(r'<(?:p|figcaption) class="rotulo">[^<]*', html)
    assert rotulos, "as legendas dos dados de demonstração sumiram"
    for trecho in rotulos:
        assert "demonstração" in trecho


def test_landing_nao_usa_emoji_como_icone_de_categoria(html):
    """O desenho do emoji muda de sistema para sistema. Só a mensagem do alerta, que cita o produto, o traz."""
    sem_alerta = re.sub(r'<p class="alerta__msg">.*?</p>', "", html, flags=re.S)
    assert "🍔" not in sem_alerta


def test_convite_fixo_leva_tambem_o_entrar(html):
    fixo = re.search(r'<div class="cta-fixo" id="cta-fixo">(.*?)</div>', html, re.S).group(1)
    assert 'href="/"' in fixo and 'href="/#criar-conta"' in fixo


def test_ficha_tecnica_tem_uma_linha_por_fato(html):
    """Cinco fatos em linhas, não em grade de duas colunas (que deixava um órfão)."""
    lista = re.search(r'<dl class="ficha__lista">(.*?)</dl>', html, re.S).group(1)
    assert lista.count("<dt>") == lista.count("<dd>") == 5


def test_cadastro_tem_a_volta_para_a_landing_fora_do_painel_lateral(client):
    pagina = client.get("/").get_data(as_text=True)
    assert 'class="auth-volta" href="/inicio"' in pagina


def test_spa_continua_em_raiz(client):
    assert 'id="auth-container"' in client.get("/").get_data(as_text=True)


def test_nenhum_script_inline_por_causa_da_csp(html):
    """script-src 'self': só vale <script src> e blocos de dados (application/json)."""
    executaveis = [
        tag for tag in re.findall(r"<script\b[^>]*>", html)
        if "src=" not in tag and "application/json" not in tag
    ]
    assert executaveis == []


def test_nenhum_handler_inline(html):
    assert not re.search(r"\son[a-z]+=", html)


def test_numeros_do_cartao_vem_do_demo_json(html, demo):
    esperado = {
        "receitas": "R$ 5.750,00",
        "gastos": "R$ 3.405,60",
        "saldo": "R$ 2.344,40",
    }
    for chave, texto in esperado.items():
        assert round(demo[chave], 2) == float(texto[3:].replace(".", "").replace(",", "."))
        assert texto in html


def test_alerta_usa_a_mensagem_que_o_servico_gera(html, demo):
    alim = demo["categorias"]["Alimentação"]
    cat = type("Cat", (), {"icone": "🍔", "nome": "Alimentação"})
    mensagem, tipo = GastoService._montar_alerta(cat, alim["total"], alim["limite"], alim["percentual"])

    assert tipo == "aviso"
    assert mensagem in html
    assert f"O aviso chega no dia {alim['dia_aviso']}" in html


def test_o_aviso_cai_antes_do_fim_do_mes_e_depois_do_trecho_de_lancar(demo):
    dia = demo["categorias"]["Alimentação"]["dia_aviso"]
    assert DIA_FIM_LANCAR < dia < demo["dias_no_mes"]


def test_dados_do_calendario_chegam_ao_javascript(html, demo):
    bloco = re.search(r'<script type="application/json" id="demo-dados">(.*?)</script>', html, re.S)
    assert bloco is not None
    assert json.loads(bloco.group(1))["lancamentos"] == demo["lancamentos"]


def test_regua_tem_um_ponto_por_lancamento(html, demo):
    assert len(re.findall(r'class="regua__ponto[ "]', html)) == len(demo["lancamentos"])


def test_ficha_tecnica_conta_as_rotas_ao_vivo(client, html):
    rotas = sum(1 for r in client.application.url_map.iter_rules() if r.rule.startswith("/api/v1/"))
    assert f'data-fx-fim="{rotas}"' in html


def test_demo_json_acompanha_o_seed():
    """O JSON versionado não pode ficar para trás do scripts/seed_demo.py."""
    spec = importlib.util.spec_from_file_location("seed_demo", RAIZ / "scripts" / "seed_demo.py")
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)

    assert json.loads(DEMO_JSON.read_text(encoding="utf-8")) == json.loads(json.dumps(seed.cenario()))
