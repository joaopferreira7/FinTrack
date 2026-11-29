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
