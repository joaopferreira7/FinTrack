"""A landing (/inicio): página standalone, em seções, com números vindos do mês de demonstração."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from app.landing import DEMO_JSON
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


def test_convite_para_criar_conta_esta_no_topo_na_abertura_e_no_fim(html):
    topo = html.split('<header class="topo">')[1].split("</header>")[0]
    assert 'href="/#criar-conta"' in topo
    assert 'href="/"' in topo
    assert html.count('href="/#criar-conta"') == 3


def test_menu_do_topo_aponta_para_secoes_que_existem(html):
    menu = re.search(r'<nav class="topo__menu"[^>]*>(.*?)</nav>', html, re.S).group(1)
    ancoras = re.findall(r'href="#([^"]+)"', menu)
    assert ancoras == ["como-funciona", "recursos", "dados"]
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
    assert 'src="/static/landing/painel.png"' in html
    assert 'srcset="/static/landing/painel-celular.png"' in html
    for caminho in (
        "/static/landing/painel.png",
        "/static/landing/painel-celular.png",
        "/static/landing/og.png",
        "/static/favicon.svg",
    ):
        assert client.get(caminho).status_code == 200


@pytest.mark.parametrize("arquivo", ["painel.png", "painel-celular.png"])
def test_captura_do_painel_declara_o_tamanho_real(html, arquivo):
    """width/height certos evitam o salto de layout enquanto a imagem carrega."""
    cabecalho = (RAIZ / "app" / "static" / "landing" / arquivo).read_bytes()[16:24]
    largura = int.from_bytes(cabecalho[:4], "big")
    altura = int.from_bytes(cabecalho[4:], "big")
    assert f'width="{largura}" height="{altura}"' in html


def test_numeros_de_exemplo_sao_apresentados_como_demonstracao(html):
    como = html.split('id="como-funciona"')[1].split("</section>")[0]
    assert "mês de demonstração" in como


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
