"""O HTML servido pela SPA."""
import pytest


@pytest.fixture
def html(client):
    return client.get("/").get_data(as_text=True)


def test_saudacao_do_chat_nao_tem_espacos_sobrando(html):
    """.chat-msg usa pre-wrap: quebra de linha e indentação do template aparecem na tela."""
    abertura = '<div class="chat-msg chat-assistant">'
    inicio = html.index(abertura) + len(abertura)
    conteudo = html[inicio:html.index("</div>", inicio)]

    assert conteudo == conteudo.strip()
    assert len(conteudo.splitlines()) == 1


@pytest.mark.parametrize("pagina", ["dashboard", "gastos", "receitas", "ia"])
def test_telas_que_dependem_do_mes_mostram_o_seletor(html, pagina):
    secao = html.split(f'id="page-{pagina}"')[1].split("</section>")[0]

    assert 'data-periodo="mes"' in secao
    assert 'data-periodo="ano"' in secao


def test_ids_dos_seletores_nao_se_repetem(html):
    for pagina in ["dashboard", "gastos", "receitas", "ia"]:
        assert html.count(f'id="sel-mes-{pagina}"') == 1
        assert html.count(f'id="sel-ano-{pagina}"') == 1


def _elemento(html, id_):
    """A tag de abertura do elemento com esse id."""
    posicao = html.index(f'id="{id_}"')
    return html[html.rindex("<", 0, posicao):html.index(">", posicao) + 1]


def test_campo_de_emoji_nao_corta_emojis_compostos(html):
    """maxlength conta unidades UTF-16: 🏷️ ocupa 3 e uma bandeira, 4. O limite real é do servidor."""
    assert 'maxlength="10"' in _elemento(html, "mc-icone")


def test_modal_de_categoria_sabe_se_esta_editando(html):
    assert 'type="hidden"' in _elemento(html, "mc-id")


@pytest.mark.parametrize("campo", ["id", "desc", "valor", "dia", "cat"])
def test_existe_formulario_de_edicao_de_recorrencia(html, campo):
    assert html.count(f'id="edit-rec-{campo}"') == 1


def test_pagina_de_redefinicao_nao_envia_referer(client):
    """O token está na URL: os arquivos da página não podem recebê-lo no Referer."""
    resposta = client.get("/redefinir-senha?token=abc")

    assert resposta.headers["Referrer-Policy"] == "no-referrer"
    assert client.get("/").headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


@pytest.mark.parametrize("campo, valor", [("senha", "x" * 129), ("email", "a" * 250 + "@x.com")])
def test_login_recusa_entrada_enorme(client, db, campo, valor):
    corpo = {"email": "alguem@exemplo.com", "senha": "Senha123", campo: valor}

    assert client.post("/api/v1/auth/login", json=corpo).status_code == 400


@pytest.mark.parametrize("acao, campos", [
    ("salvar-gasto", ["f-desc", "f-valor", "f-data"]),
    ("salvar-recorrencia", ["rec-desc", "rec-valor", "rec-dia"]),
    ("salvar-categoria", ["mc-nome", "mc-icone", "mc-limite"]),
    ("salvar-edicao", ["edit-desc", "edit-valor", "edit-data"]),
    ("salvar-edicao-receita", ["edit-r-desc", "edit-r-valor", "edit-r-data"]),
    ("salvar-edicao-recorrencia", ["edit-rec-desc", "edit-rec-valor", "edit-rec-dia"]),
])
def test_enter_salva_o_formulario(html, acao, campos):
    for campo in campos:
        assert f'data-action-enter="{acao}"' in _elemento(html, campo)
    # O botão tem id: é ele (e não o campo) que fica ocupado enquanto salva.
    assert f'data-action="{acao}"' in _elemento(html, f"btn-{acao}")


@pytest.mark.parametrize("onde", ['<aside class="sidebar">', '<nav class="bottombar"'])
def test_novo_gasto_esta_sempre_a_mao(html, onde):
    bloco = html.split(onde)[1].split("</nav>")[0]
    assert 'data-page="registrar"' in bloco
    assert "Novo gasto" in bloco


@pytest.mark.parametrize("pagina, nome", [
    ("dashboard", "Visão geral"), ("gastos", "Meus gastos"), ("receitas", "Receitas"),
    ("recorrencias", "Recorrentes"), ("ia", "FinBot (IA)"), ("alertas", "Alertas"),
    ("categorias", "Categorias"), ("conta", "Minha conta"),
])
def test_cada_tela_tem_o_mesmo_nome_no_menu_e_no_titulo(html, pagina, nome):
    menu = html.split('<aside class="sidebar">')[1].split("</aside>")[0]
    item = menu.split(f'data-page="{pagina}"')[-1].split("</button>")[0]
    secao = html.split(f'id="page-{pagina}"')[1].split("</section>")[0]

    assert f"<span>{nome}</span>" in item
    assert f">{nome}</h1>" in secao


def test_nomes_antigos_de_tela_nao_sobraram(html):
    for antigo in ("Dashboard<", "Painel</", "Análise IA", "Análise com IA</", "Registrar gasto</h1>",
                   "Lançamentos recorrentes</h1>"):
        assert antigo not in html


def test_painel_mostra_saldo_e_limites_antes_do_grafico_e_da_lista(html):
    painel = html.split('id="page-dashboard"')[1].split("</section>")[0]
    ordem = [painel.index(f'id="{i}"') for i in ("d-saldo", "d-limites", "chart-linha", "d-ultimos")]
    assert ordem == sorted(ordem)
