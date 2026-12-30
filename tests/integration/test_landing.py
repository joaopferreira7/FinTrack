"""A landing (/inicio): página standalone, em seções, com números vindos do mês de demonstração."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from app.landing import DEMO_JSON, RESPOSTA_DA_IA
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
    assert "Pra onde foi seu dinheiro este mês?" in html
    assert 'id="auth-container"' not in html
    assert 'id="app-container"' not in html


def test_convite_para_criar_conta_esta_no_topo_na_abertura_e_no_fim(html):
    topo = html.split('<header class="topo">')[1].split("</header>")[0]
    assert 'href="/#criar-conta"' in topo
    assert 'href="/"' in topo  # quem já tem conta precisa conseguir entrar
    for secao in ('class="abertura ', 'class="chamada '):
        trecho = html.split(secao)[1].split("</section>")[0]
        assert 'href="/#criar-conta"' in trecho


def test_menu_do_topo_aponta_para_secoes_que_existem(html):
    menu = re.search(r'<nav class="topo__menu"[^>]*>(.*?)</nav>', html, re.S).group(1)
    ancoras = re.findall(r'href="#([^"]+)"', menu)
    assert ancoras == ["como-funciona", "planos", "duvidas"]
    for ancora in ancoras:
        assert f'id="{ancora}"' in html


def test_icones_usados_existem_no_conjunto(html):
    usados = set(re.findall(r'<use href="#(i-[a-z]+)">', html))
    assert usados
    for nome in usados:
        assert f'<symbol id="{nome}"' in html


def test_landing_tem_metadados_de_compartilhamento(html):
    assert 'property="og:title"' in html
    assert 'property="og:description"' in html
    assert 'property="og:image" content="http://localhost/static/landing/og.png"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html


def test_imagens_e_favicon_existem(client, html):
    assert 'rel="icon"' in html
    css = client.get("/static/landing/landing.css").get_data(as_text=True)
    caminhos = {"/static/landing/og.png", "/static/favicon.svg"}
    caminhos |= set(re.findall(r'(?:src|srcset)="(/static/[^"]+)"', html))
    caminhos |= {f"/static/landing/{nome}" for nome in re.findall(r'url\("([^"]+)"\)', css)}
    assert "/static/landing/painel-pc.webp" in caminhos
    assert "/static/landing/moedas-folha.avif" in caminhos
    for caminho in caminhos:
        assert client.get(caminho).status_code == 200, caminho


def test_imagem_de_compartilhamento_tem_o_tamanho_declarado():
    cabecalho = (RAIZ / "app" / "static" / "landing" / "og.png").read_bytes()[16:24]
    assert int.from_bytes(cabecalho[:4], "big") == 1200
    assert int.from_bytes(cabecalho[4:], "big") == 630


def test_numeros_de_exemplo_sao_apresentados_como_demonstracao(html):
    abertura = html.split('class="abertura ')[1].split("</section>")[0]
    como = html.split('id="como-funciona"')[1].split("</section>")[0]
    assert "mês de demonstração" in abertura
    assert "mês de demonstração" in como


def test_cena_das_moedas_soma_o_mes_de_demonstracao(html, demo):
    """Se o seed mudar, a cena precisa ser renderizada de novo (scripts/cena_moedas.py)."""
    alt = re.search(r'<img src="[^"]*moedas-parada\.webp"[^>]*alt="([^"]+)"', html, re.S).group(1)
    assert alt == ("Uma pilha de moedas se divide em torres. Sobram 23; as outras vão para Moradia (14), "
                   "Alimentação (8), Roupas (3), Lazer (3), demais categorias (6).")
    assert 14 + 8 + 3 + 3 + 6 == round(demo["gastos"] / 100)


def test_cena_animada_so_vai_para_quem_aceita_movimento(client, html):
    """A folha de quadros só é pedida pelo CSS de quem aceita movimento; a imagem parada está no HTML."""
    assert "moedas-folha" not in html
    css = client.get("/static/landing/landing.css").get_data(as_text=True)
    antes, depois = css.split("@media (prefers-reduced-motion: no-preference)", 1)
    assert "moedas-folha" not in antes
    assert "moedas-folha" in depois


def test_resposta_da_ia_fala_do_mes_de_demonstracao(html, demo):
    """O texto é uma resposta real da IA, guardada em app/landing.py: se o seed mudar, peça outra."""
    for trecho in RESPOSTA_DA_IA.values():
        assert trecho in html
    renda = f"{demo['gastos'] / demo['receitas'] * 100:.1f}%".replace(".", ",")
    assert renda in RESPOSTA_DA_IA["avaliacao"]
    assert "2.344,40" in RESPOSTA_DA_IA["avaliacao"]
    assert f"{demo['categorias']['Roupas']['percentual']}%".replace(".", ",") in RESPOSTA_DA_IA["preocupacao"]


def test_exemplo_da_api_usa_uma_rota_que_existe(client, html):
    assert "<strong>POST</strong> /api/v1/ia/analisar" in html
    assert client.post("/api/v1/ia/analisar", json={}).status_code == 401   # existe e pede login


def test_premium_aparece_como_em_breve_e_nao_esta_a_venda(html):
    planos = html.split('id="planos"')[1].split("</section>")[0]
    assert "Premium" in planos
    assert re.search(r"<button[^>]*disabled[^>]*>\s*Em breve\s*</button>", planos)
    assert "Assinar" not in html


@pytest.mark.parametrize("rascunho", ["PENDENTE", "PROPOSTA", "AJUSTAR", "[INSERIR", "[CONFIRMAR", "[DATA]"])
def test_nenhuma_anotacao_de_rascunho_do_design_foi_publicada(html, rascunho):
    assert rascunho not in html


def test_rodape_nao_tem_link_sem_destino(html):
    assert 'href="#"' not in html


def test_landing_nao_usa_emoji_como_icone_de_categoria(html):
    """O desenho do emoji muda de sistema para sistema. Só a mensagem do alerta, que cita o produto, o traz."""
    sem_alerta = re.sub(r'<p class="alerta__msg">.*?</p>', "", html, flags=re.S)
    assert "🍔" not in sem_alerta


def test_cadastro_tem_a_volta_para_a_landing_fora_do_painel_lateral(client):
    pagina = client.get("/").get_data(as_text=True)
    assert 'class="auth-volta" href="/inicio"' in pagina


def test_spa_continua_em_raiz(client):
    assert 'id="auth-container"' in client.get("/").get_data(as_text=True)


def test_landing_nao_precisa_de_javascript(html):
    assert "<script" not in html


def test_nenhum_handler_inline(html):
    assert not re.search(r"\son[a-z]+=", html)


def test_numeros_do_mes_vem_do_demo_json(html, demo):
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
    assert f"Alerta no dia {alim['dia_aviso']} de {demo['dias_no_mes']}" in html
    assert alim["dia_aviso"] < demo["dias_no_mes"]


def test_demo_json_acompanha_o_seed():
    """O JSON versionado não pode ficar para trás do scripts/seed_demo.py."""
    spec = importlib.util.spec_from_file_location("seed_demo", RAIZ / "scripts" / "seed_demo.py")
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)

    assert json.loads(DEMO_JSON.read_text(encoding="utf-8")) == json.loads(json.dumps(seed.cenario()))
