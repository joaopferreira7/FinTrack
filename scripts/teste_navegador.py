"""
Teste dos fluxos do FinTrack pela interface, num Chromium sem janela.

    python scripts/teste_navegador.py                  # só o resultado no terminal
    python scripts/teste_navegador.py --fotos saida/   # grava também capturas das telas

Percorre do cadastro à exclusão da conta, passando por categorias, gastos,
recorrências, alertas, recuperação de senha e o layout de celular.

Não toca em nada seu: sobe o próprio servidor numa porta livre, com um banco
descartável, sem chave da IA, sem SMTP e sem Sentry. Sai com código 1 se
alguma verificação falhar ou se a página lançar erro de JavaScript.

Roda só na sua máquina (a CI não o executa). Precisa das dependências de
desenvolvimento e de um Chrome ou Chromium: o do Playwright
(`npx playwright install chromium`), o instalado no sistema, ou o apontado
pela variável CHROME_PATH.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

RAIZ = Path(__file__).resolve().parent.parent
WINDOWS = sys.platform == "win32"
COMPUTADOR = {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False}
CELULAR = {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True}


class Interrompido(Exception):
    """O roteiro não pode continuar (ambiente quebrado ou elemento que sumiu)."""


# ── processos ─────────────────────────────────────────────

def porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def achar_navegador() -> str:
    if os.environ.get("CHROME_PATH"):
        caminho = Path(os.environ["CHROME_PATH"])
        if not caminho.is_file():
            raise Interrompido(f"CHROME_PATH não aponta para um arquivo: {caminho}")
        return str(caminho)

    casa = Path.home()
    caches = [
        Path(os.environ.get("LOCALAPPDATA", casa / "AppData" / "Local"), "ms-playwright"),
        casa / ".cache" / "ms-playwright",
        casa / "Library" / "Caches" / "ms-playwright",
    ]
    padroes = [
        "chromium-*/chrome-win*/chrome.exe",
        "chromium-*/chrome-linux*/chrome",
        "chromium-*/chrome-mac*/*.app/Contents/MacOS/*",
    ]
    for cache in caches:
        for padrao in padroes:
            achados = sorted(cache.glob(padrao))
            if achados:
                return str(achados[-1])

    for nome in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        if shutil.which(nome):
            return shutil.which(nome)
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        caminho = Path(os.environ.get(base, ""), "Google", "Chrome", "Application", "chrome.exe")
        if os.environ.get(base) and caminho.is_file():
            return str(caminho)
    raise Interrompido("Chrome/Chromium não encontrado. Rode `npx playwright install chromium` "
                       "ou defina CHROME_PATH.")


def iniciar(comando: list[str], **opcoes) -> subprocess.Popen:
    # Grupo próprio: o servidor em modo debug e o Chrome criam processos filhos.
    return subprocess.Popen(comando, start_new_session=not WINDOWS, **opcoes)


def encerrar(processo: subprocess.Popen) -> None:
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(processo.pid)], capture_output=True)
    elif processo.poll() is None:
        os.killpg(processo.pid, signal.SIGKILL)
    processo.wait(timeout=10)


def aguardar(condicao, o_que: str, segundos: float = 30):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        try:
            resultado = condicao()
            if resultado:
                return resultado
        except (OSError, ValueError):
            pass
        time.sleep(0.25)
    raise Interrompido(f"{o_que} não respondeu em {segundos:.0f}s")


def baixar(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=3) as resposta:
        return resposta.read()


# ── página ────────────────────────────────────────────────

def js_texto(valor) -> str:
    return json.dumps(valor)


def tem(ident: str, texto: str) -> str:
    # O Intl separa "R$" do número com um espaço não separável: normaliza antes de comparar.
    return (f"document.getElementById({js_texto(ident)}).innerText.replace(/\\u00a0/g, ' ')"
            f".includes({js_texto(texto)})")


def toast(texto: str) -> str:
    return f"document.getElementById('toast').textContent.includes({js_texto(texto)})"


def aberto(ident: str) -> str:
    return f"document.getElementById({js_texto(ident)}).classList.contains('open')"


def visivel(ident: str) -> str:
    return f"!document.getElementById({js_texto(ident)}).classList.contains('u-hidden')"


def valor(ident: str) -> str:
    return f"document.getElementById({js_texto(ident)}).value"


def opcao(select: str, texto: str) -> str:
    """O value da opção de um <select> cujo rótulo contém `texto`."""
    return (f"[...document.getElementById({js_texto(select)}).options]"
            f".find(o => o.text.includes({js_texto(texto)})).value")


class Pagina:
    """Uma aba do Chrome, pelo protocolo de depuração (CDP)."""

    def __init__(self, ws, fotos: Path | None):
        self.ws, self.fotos = ws, fotos
        self.contador = 0
        self.erros: list[str] = []
        self.total = 0
        self.falhas: list[str] = []

    async def cdp(self, metodo: str, **params) -> dict:
        self.contador += 1
        meu = self.contador
        await self.ws.send(json.dumps({"id": meu, "method": metodo, "params": params}))
        while True:
            msg = json.loads(await asyncio.wait_for(self.ws.recv(), timeout=30))
            if msg.get("method") == "Runtime.exceptionThrown":
                self.erros.append(msg["params"]["exceptionDetails"].get("exception", {}).get("description"))
            if msg.get("method") == "Runtime.consoleAPICalled" and msg["params"]["type"] == "error":
                self.erros.append(" ".join(str(a.get("value", a.get("description"))) for a in msg["params"]["args"]))
            if msg.get("id") == meu:
                if "error" in msg:
                    raise Interrompido(f"{metodo}: {msg['error']}")
                return msg.get("result", {})

    async def js(self, expressao: str):
        r = await self.cdp("Runtime.evaluate", expression=expressao, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            descricao = r["exceptionDetails"].get("exception", {}).get("description", "")
            raise Interrompido(f"{expressao}\n{descricao}")
        return r["result"].get("value")

    async def esperar(self, expressao: str, segundos: float = 8) -> bool:
        limite = time.monotonic() + segundos
        while time.monotonic() < limite:
            try:
                if await self.js(expressao):
                    return True
            except Interrompido:
                pass   # a página pode estar recarregando
            await asyncio.sleep(0.1)
        return False

    def conferir(self, nome: str, ok) -> None:
        self.total += 1
        if not ok:
            self.falhas.append(nome)
        print(f"{'ok    ' if ok else 'FALHOU'} {nome}", flush=True)

    async def preencher(self, **campos) -> None:
        """preencher(auth_email="x") escreve em #auth-email e dispara input e change."""
        for ident, conteudo in campos.items():
            await self.js(f"(() => {{ const e = document.getElementById({js_texto(ident.replace('_', '-'))});"
                          f"e.value = {js_texto(str(conteudo))};"
                          "e.dispatchEvent(new Event('input', {bubbles: true}));"
                          "e.dispatchEvent(new Event('change', {bubbles: true})); })()")

    async def clicar(self, seletor: str) -> None:
        await self.js(f"document.querySelector({js_texto(seletor)}).click()")

    async def acao(self, nome: str) -> None:
        await self.clicar(f"[data-action='{nome}']")

    async def ir(self, pagina: str) -> None:
        await self.clicar(f".sidebar [data-action='mostrar-pagina'][data-page='{pagina}']")
        await asyncio.sleep(0.8)

    async def na_linha(self, lista: str, texto: str, rotulo: str) -> None:
        """Clica no botão cujo aria-label começa com `rotulo`, na linha que contém `texto`."""
        linha = (f"[...document.querySelectorAll('#{lista} .gasto-item')]"
                 f".find(l => l.innerText.includes({js_texto(texto)}))")
        if not await self.esperar(f"!!{linha}"):
            raise Interrompido(f"linha com {texto!r} não apareceu em #{lista}")
        await self.js(f"{linha}.querySelector('button[aria-label^=\"{rotulo}\"]').click()")

    async def abrir(self, url: str) -> None:
        await self.cdp("Page.navigate", url=url)

    async def tela(self, formato: dict) -> None:
        await self.cdp("Emulation.setDeviceMetricsOverride", **formato)

    async def foto(self, nome: str) -> None:
        if self.fotos:
            r = await self.cdp("Page.captureScreenshot", format="png")
            (self.fotos / f"{nome}.png").write_bytes(base64.b64decode(r["data"]))


# ── roteiro ───────────────────────────────────────────────

EMAIL = "navegador@fintrack.test"


def senha_descartavel() -> str:
    return "Tn" + secrets.token_hex(6) + "1"


async def cadastro(p: Pagina, base: str, senha: str) -> None:
    await p.abrir(base)
    p.conferir("abre na tela de login", await p.esperar(visivel("auth-container")))
    await p.acao("form-registro")
    await p.acao("registrar")
    p.conferir("cadastro vazio marca os campos e leva o foco ao primeiro", await p.js(
        "['reg-nome','reg-email','reg-senha'].every(i => document.getElementById(i).getAttribute('aria-invalid') === 'true')"
        " && document.activeElement.id === 'reg-nome'"))
    await p.preencher(reg_nome="Pessoa Teste", reg_email=EMAIL, reg_senha="abc")
    await p.acao("registrar")
    p.conferir("senha curta diz o que falta no próprio campo", await p.js(
        "document.getElementById('reg-senha-erro').textContent.includes('8 ou mais')"
        " && document.getElementById('reg-nome').getAttribute('aria-invalid') !== 'true'"))
    p.conferir("a mensagem da senha cita só o que falta", await p.js(
        "document.getElementById('reg-senha-erro').textContent === 'Falta: 8 ou mais caracteres e um número.'"))
    await p.preencher(reg_email="ana@")
    await p.js("document.getElementById('reg-email').dispatchEvent(new Event('blur'))")
    p.conferir("e-mail inválido é apontado ao sair do campo", await p.js(
        "document.getElementById('reg-email-erro').textContent.includes('e-mail válido')"))
    await p.clicar("#form-registro [data-action='alternar-senha']")
    p.conferir("mostrar senha troca o tipo do campo", await p.js("document.getElementById('reg-senha').type === 'text'"))
    await p.preencher(reg_nome="Pessoa Teste", reg_email=EMAIL, reg_senha=senha)
    await p.acao("registrar")
    p.conferir("cadastro abre o onboarding", await p.esperar(aberto("modal-onboarding")))
    await p.acao("ob-pular")
    p.conferir("pular fecha o onboarding", await p.esperar(f"!{aberto('modal-onboarding')}"))
    p.conferir("mês sem gasto convida a registrar o primeiro", await p.esperar(
        f"{visivel('d-vazio')} && !{visivel('d-detalhes')}"))
    await p.clicar("#d-vazio button")
    p.conferir("o convite leva ao formulário com o foco na descrição", await p.esperar(
        "document.getElementById('page-registrar').classList.contains('active')"
        " && document.activeElement.id === 'f-desc'"))


async def categorias_e_alertas(p: Pagina) -> None:
    badge = "document.getElementById('badge-alertas').textContent"

    await p.ir("categorias")
    await p.esperar("document.querySelectorAll('#cats-list .gasto-item').length === 8")
    await p.na_linha("cats-list", "Alimentação", "Editar")
    p.conferir("editar categoria abre preenchido", await p.js(
        f"{aberto('modal-cat')} && {valor('mc-nome')} === 'Alimentação' && {valor('mc-icone')} === '🍔'"
        " && document.getElementById('titulo-modal-cat').textContent === 'Editar categoria'"))
    await p.preencher(mc_limite=500)
    await p.foto("editar-categoria")
    await p.acao("salvar-categoria")
    p.conferir("limite salvo aparece na lista", await p.esperar(tem("cats-list", "limite: R$ 500,00")))
    p.conferir("modal fecha depois de salvar", await p.js(f"!{aberto('modal-cat')}"))

    await p.ir("registrar")
    await p.preencher(f_desc="Mercado", f_valor=450, f_cat=await p.js(opcao("f-cat", "Alimentação")))
    await p.acao("salvar-gasto")
    p.conferir("registra gasto", await p.esperar(toast("Gasto registrado")))
    p.conferir("90% do limite gera 1 alerta", await p.esperar(f"{badge} === '1'"))
    p.conferir("o aviso do limite aparece ao salvar", await p.esperar(toast("90% do limite de Alimentação")))
    await p.ir("gastos")
    p.conferir("o gasto salvo aparece destacado",
               await p.esperar("!!document.querySelector('#gastos-list .item-salvo')"))

    await p.ir("categorias")
    await p.na_linha("cats-list", "Alimentação", "Editar")
    await p.preencher(mc_limite=400)
    await p.acao("salvar-categoria")
    p.conferir("baixar o limite gera o alerta crítico na hora", await p.esperar(f"{badge} === '2'"))

    await p.acao("abrir-modal-categoria")
    p.conferir("nova categoria abre limpa", await p.js(
        f"{valor('mc-id')} === '' && {valor('mc-nome')} === '' && {valor('mc-limite')} === ''"
        " && document.getElementById('titulo-modal-cat').textContent === 'Nova categoria'"))
    p.conferir("campo de emoji aceita bandeira",
               await p.js("document.getElementById('mc-icone').maxLength >= 4"))
    await p.preencher(mc_nome="Viagens", mc_icone="🇧🇷")
    await p.acao("salvar-categoria")
    p.conferir("cria categoria com bandeira", await p.esperar(tem("cats-list", "Viagens")))
    p.conferir("emoji gravado inteiro", await p.js(tem("cats-list", "🇧🇷")))


async def recorrencias(p: Pagina) -> None:
    await p.ir("recorrencias")
    dia = await p.js("new Date().getDate()")
    moradia = await p.js(opcao("rec-cat", "Moradia"))
    await p.preencher(rec_desc="Aluguel", rec_valor=1000, rec_dia=dia, rec_cat=moradia)
    await p.acao("salvar-recorrencia")
    p.conferir("cria recorrência de gasto", await p.esperar(tem("recorrencias-list", "Aluguel")))
    await p.preencher(rec_tipo="receita")
    await p.preencher(rec_desc="Salário", rec_valor=5000, rec_dia=dia)
    await p.acao("salvar-recorrencia")
    p.conferir("cria recorrência de receita", await p.esperar(tem("recorrencias-list", "Salário")))

    await p.na_linha("recorrencias-list", "Aluguel", "Editar")
    p.conferir("editar recorrência abre preenchido", await p.js(
        f"{aberto('modal-edit-recorrencia')} && {valor('edit-rec-desc')} === 'Aluguel'"
        f" && {valor('edit-rec-valor')} === '1000' && {valor('edit-rec-cat')} === {js_texto(moradia)}"
        f" && {visivel('edit-rec-cat-grupo')}"))
    await p.preencher(edit_rec_valor=1100, edit_rec_dia=2,
                      edit_rec_cat=await p.js(opcao("edit-rec-cat", "Outros")))
    await p.foto("editar-recorrencia")
    await p.acao("salvar-edicao-recorrencia")
    p.conferir("recorrência atualizada na lista", await p.esperar(
        f"{tem('recorrencias-list', '1.100,00')} && {tem('recorrencias-list', 'Outros · todo dia 2')}"))
    await p.na_linha("recorrencias-list", "Salário", "Editar")
    p.conferir("edição de receita esconde categoria", await p.js(f"!{visivel('edit-rec-cat-grupo')}"))
    await p.preencher(edit_rec_valor=5200)
    await p.acao("salvar-edicao-recorrencia")
    p.conferir("receita recorrente atualizada", await p.esperar(tem("recorrencias-list", "5.200,00")))

    await p.ir("gastos")
    p.conferir("lançamento já feito não muda", await p.esperar(
        f"{tem('gastos-list', 'Aluguel')} && {tem('gastos-list', '1.000,00')}"
        f" && !{tem('gastos-list', '1.100,00')}"))


async def gastos(p: Pagina) -> None:
    anos = await p.js("[...document.getElementById('sel-ano-gastos').options].map(o => +o.value)")
    ano = await p.js("new Date().getFullYear()")
    mes = await p.js("new Date().getMonth() + 1")
    p.conferir("ano vai do próximo até 2000", anos[0] == ano + 1 and anos[-1] == 2000)
    p.conferir("começa no ano atual", await p.js(valor("sel-ano-gastos")) == str(ano))

    await p.preencher(f_desc="Passagem", f_valor=300, f_data=f"{ano + 1}-01-10",
                      f_cat=await p.js(opcao("f-cat", "Alimentação")))
    await p.acao("salvar-gasto")
    await p.esperar(toast("Gasto registrado"))
    await p.preencher(sel_ano_gastos=ano + 1)
    await p.preencher(sel_mes_gastos=1)
    p.conferir("lançamento do ano que vem é alcançável", await p.esperar(tem("gastos-list", "Passagem")))
    await p.preencher(sel_ano_gastos=ano)
    await p.preencher(sel_mes_gastos=mes)

    await p.na_linha("gastos-list", "Mercado", "Editar")
    await p.preencher(edit_valor=455.5)
    await p.acao("salvar-edicao")
    p.conferir("edita gasto", await p.esperar(tem("gastos-list", "455,50")))
    await p.preencher(busca_gastos="alug")
    p.conferir("busca filtra", await p.esperar(
        f"{tem('gastos-list', 'Aluguel')} && !{tem('gastos-list', 'Mercado')}"))
    await p.preencher(busca_gastos="")
    await p.na_linha("gastos-list", "Mercado", "Remover")
    p.conferir("pede confirmação para excluir", await p.js(aberto("modal-delete")))
    await p.acao("confirmar-exclusao")
    p.conferir("exclui gasto", await p.esperar(f"!{tem('gastos-list', 'Mercado')}"))


async def exclusoes_e_alertas(p: Pagina) -> None:
    await p.ir("categorias")
    await p.na_linha("cats-list", "Viagens", "Remover")
    p.conferir("aviso de exclusão cita recorrências", await p.js(tem("delete-subtitle", "recorrências")))
    await p.acao("confirmar-exclusao")
    p.conferir("exclui categoria", await p.esperar(f"!{tem('cats-list', 'Viagens')}"))

    await p.ir("recorrencias")
    await p.na_linha("recorrencias-list", "Salário", "Pausar")
    p.conferir("pausa recorrência", await p.esperar(tem("recorrencias-list", "pausado")))
    await p.na_linha("recorrencias-list", "Salário", "Remover")
    await p.acao("confirmar-exclusao")
    p.conferir("exclui recorrência", await p.esperar(f"!{tem('recorrencias-list', 'Salário')}"))

    itens = "document.querySelectorAll('#alertas-list .alerta-item').length"
    await p.ir("alertas")
    await p.esperar(f"{itens} > 0")
    total = await p.js(itens)
    await p.acao("marcar-alerta-lido")
    p.conferir("marca alerta como lido", await p.esperar("!!document.querySelector('.alerta-item.lido')"))
    await p.acao("limpar-alertas")
    p.conferir("limpa os lidos", await p.esperar(f"{itens} === {total - 1}"))


def enter(ident: str, repetida: bool = False) -> str:
    return (f"document.getElementById({js_texto(ident)}).dispatchEvent(new KeyboardEvent('keydown',"
            f" {{key: 'Enter', bubbles: true, cancelable: true, repeat: {str(repetida).lower()}}}))")


async def atalhos_de_teclado(p: Pagina) -> None:
    linhas = ("[...document.querySelectorAll('#gastos-list .gasto-item')]"
              ".filter(l => l.innerText.includes('Padaria')).length")

    await p.ir("registrar")
    await p.preencher(f_desc="Padaria", f_valor=20, f_data=await p.js(
        "new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)"),
        f_cat=await p.js(opcao("f-cat", "Alimentação")))
    await p.js(enter("f-valor", repetida=True))
    # Dois Enter seguidos: o segundo chega com o botão ocupado e é ignorado.
    await p.js(f"{enter('f-valor')}; {enter('f-valor')}")
    await p.esperar(toast("Gasto registrado"))
    await p.ir("gastos")
    await p.esperar(f"{linhas} > 0")
    p.conferir("Enter salva o gasto uma vez só", await p.js(f"{linhas} === 1"))

    await p.na_linha("gastos-list", "Padaria", "Editar")
    p.conferir("edição abre com o foco na descrição", await p.js("document.activeElement.id === 'edit-desc'"))
    await p.preencher(edit_valor=22.5)
    await p.js(enter("edit-valor"))
    p.conferir("Enter salva a edição e fecha o modal", await p.esperar(
        f"{tem('gastos-list', '22,50')} && !{aberto('modal-edit')}"))


async def dashboard_e_ia(p: Pagina) -> None:
    await p.ir("dashboard")
    p.conferir("painel mostra as receitas",
               await p.esperar("document.getElementById('d-receitas').innerText.includes('5.000')"))
    p.conferir("painel mostra limites e últimos gastos", await p.esperar(
        "document.querySelectorAll('#d-limites li').length > 0"
        " && document.querySelectorAll('#d-ultimos li').length > 0"))
    p.conferir("o gráfico diário vai do dia 1 até hoje, sem pular dias", await p.js(
        "(() => { const g = Chart.getChart(document.getElementById('chart-linha'));"
        " return g.data.labels[0] === 1 && g.data.labels.every((d, i) => d === i + 1)"
        " && g.data.labels.length >= new Date().getDate(); })()"))
    await p.foto("painel")
    await p.ir("ia")
    await p.acao("analisar-ia")
    p.conferir("IA sem chave avisa em vez de quebrar", await p.esperar(tem("ia-response", "GROQ_API_KEY")))


async def conta_e_sessao(p: Pagina, antiga: str, nova: str) -> None:
    await p.ir("conta")
    await p.esperar(f"{valor('conta-email')} === {js_texto(EMAIL)}")
    await p.preencher(conta_nome="Nome Novo")
    await p.acao("salvar-nome")
    p.conferir("troca o nome", await p.esperar(tem("user-nome", "Nome Novo")))
    await p.preencher(conta_senha_atual=antiga, conta_senha_nova=nova, conta_senha_confirma=nova)
    await p.acao("trocar-senha")
    p.conferir("troca a senha", await p.esperar(toast("Senha trocada")))
    await p.cdp("Page.reload")
    await asyncio.sleep(2)
    p.conferir("continua logado após trocar a senha", await p.esperar(tem("user-nome", "Nome Novo")))

    await p.acao("logout")
    await asyncio.sleep(1.5)
    p.conferir("sair volta ao login com os campos vazios", await p.esperar(
        f"{visivel('auth-container')} && {valor('auth-email')} === '' && {valor('auth-senha')} === ''"))
    await p.preencher(auth_email=EMAIL, auth_senha=antiga)
    await p.acao("login")
    p.conferir("senha antiga é recusada", await p.esperar(tem("auth-erro", "incorretos")))
    await p.preencher(auth_senha=nova)
    await p.acao("login")
    p.conferir("entra com a senha nova", await p.esperar(visivel("app-container")))
    await asyncio.sleep(1)
    p.conferir("onboarding não reaparece", await p.js(f"!{aberto('modal-onboarding')}"))
    await p.acao("logout")
    await asyncio.sleep(1.5)


async def recuperacao_de_senha(p: Pagina, log: Path, senha: str) -> None:
    await p.esperar(visivel("auth-container"))
    await p.acao("abrir-esqueci")
    await p.preencher(esqueci_email=EMAIL)
    await p.acao("enviar-reset")
    p.conferir("pedido de redefinição confirmado", await p.esperar(
        "document.getElementById('esqueci-msg').classList.contains('auth-sucesso')"))
    await asyncio.sleep(1)
    links = re.findall(r"http://\S+/redefinir-senha\?token=\S+",
                       log.read_text(encoding="utf-8", errors="replace"))
    p.conferir("link aparece no log de desenvolvimento", links)
    if not links:
        raise Interrompido("sem o link de redefinição não dá para continuar")

    await p.abrir(links[-1])
    await p.esperar("!!document.getElementById('nova-senha')")
    await asyncio.sleep(0.8)
    await p.preencher(nova_senha=senha, confirmar_senha=senha)
    await p.clicar("#btn-redefinir")
    p.conferir("redefine a senha", await p.esperar(tem("msg", "Senha redefinida")))
    p.conferir("volta ao login", await p.esperar(
        "location.pathname === '/' && !!document.getElementById('auth-email')", 10))
    await asyncio.sleep(1.5)
    await p.preencher(auth_email=EMAIL, auth_senha=senha)
    await p.acao("login")
    p.conferir("entra com a senha redefinida", await p.esperar(visivel("app-container")))


async def celular(p: Pagina) -> None:
    await p.tela(CELULAR)
    await p.cdp("Page.reload")
    await asyncio.sleep(2.5)
    for pagina, lista in (("categorias", "cats-list"), ("recorrencias", "recorrencias-list")):
        await p.acao("abrir-mais")
        await p.clicar(f"#modal-mais [data-page='{pagina}']")
        await p.esperar(f"document.querySelectorAll('#{lista} .gasto-item').length > 0")
        await asyncio.sleep(0.5)
        p.conferir(f"celular: {pagina} sem rolagem lateral",
                   await p.js("document.documentElement.scrollWidth <= innerWidth"))
        p.conferir(f"celular: {pagina} com os botões visíveis", await p.js(
            f"[...document.querySelectorAll('#{lista} .gasto-actions button')].every(b => {{"
            "const r = b.getBoundingClientRect(); return r.width > 0 && r.right <= innerWidth; })"))
        await p.foto(f"celular-{pagina}")
        await p.clicar(f"#{lista} button[aria-label^='Editar']")
        await asyncio.sleep(0.6)
        await p.foto(f"celular-editar-{pagina}")
        await p.js("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
    await p.tela(COMPUTADOR)


async def exclusao_da_conta(p: Pagina, senha: str) -> None:
    await p.ir("conta")
    await p.acao("abrir-excluir-conta")
    await p.preencher(excluir_conta_senha=senha)
    await p.acao("confirmar-excluir-conta")
    await asyncio.sleep(1.5)
    p.conferir("exclui a conta e avisa",
               await p.esperar(f"{visivel('auth-container')} && {toast('excluídos')}"))


async def percorrer(p: Pagina, base: str, log: Path) -> None:
    primeira, segunda, terceira = senha_descartavel(), senha_descartavel(), senha_descartavel()
    await p.cdp("Runtime.enable")
    await p.cdp("Page.enable")
    # O mesmo fuso do servidor: "hoje" precisa ser o mesmo dos dois lados.
    await p.cdp("Emulation.setTimezoneOverride", timezoneId="America/Sao_Paulo")
    await p.tela(COMPUTADOR)

    await cadastro(p, base, primeira)
    await categorias_e_alertas(p)
    await recorrencias(p)
    await gastos(p)
    await exclusoes_e_alertas(p)
    await atalhos_de_teclado(p)
    await dashboard_e_ia(p)
    await conta_e_sessao(p, primeira, segunda)
    await recuperacao_de_senha(p, log, terceira)
    await celular(p)
    await exclusao_da_conta(p, terceira)


async def executar(temporaria: Path, fotos: Path | None) -> int:
    porta = porta_livre()
    base = f"http://127.0.0.1:{porta}"
    # Variável definida (mesmo vazia) vence o .env: nada de IA, e-mail, Redis ou Sentry de verdade.
    ambiente = dict(
        os.environ,
        DATABASE_URL=f"sqlite:///{(temporaria / 'navegador.db').as_posix()}",
        FLASK_ENV="development", FLASK_APP="run.py", FLASK_HOST="127.0.0.1", FLASK_PORT=str(porta),
        FRONTEND_URL=base, GROQ_API_KEY="", MAIL_USERNAME="", REDIS_URL="", SENTRY_DSN="",
        PYTHONIOENCODING="utf-8",
    )
    navegador = achar_navegador()
    migracao = subprocess.run([sys.executable, "-m", "flask", "db", "upgrade"],
                              cwd=RAIZ, env=ambiente, capture_output=True, text=True, errors="replace")
    if migracao.returncode:
        raise Interrompido(f"`flask db upgrade` falhou:\n{migracao.stderr[-2000:]}")

    log = temporaria / "servidor.log"
    processos = []
    with log.open("w", encoding="utf-8") as saida:
        try:
            processos.append(iniciar([sys.executable, "run.py"], cwd=RAIZ, env=ambiente,
                                     stdout=saida, stderr=saida))
            perfil = temporaria / "perfil"
            processos.append(iniciar(
                [navegador, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                 "--lang=pt-BR", "--no-first-run", "about:blank"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

            aguardar(lambda: baixar(f"{base}/api/v1/health/"), "o servidor")
            # Com a porta 0, o Chrome escolhe uma livre e a anota neste arquivo.
            porta_cdp = aguardar(lambda: (perfil / "DevToolsActivePort").read_text().split()[0], "o Chrome")
            alvo = aguardar(lambda: next(
                (a for a in json.loads(baixar(f"http://127.0.0.1:{porta_cdp}/json/list")) if a["type"] == "page"),
                None), "a aba do Chrome")

            async with websockets.connect(alvo["webSocketDebuggerUrl"], max_size=None) as ws:
                pagina = Pagina(ws, fotos)
                try:
                    await percorrer(pagina, base, log)
                except (Interrompido, TimeoutError) as e:
                    pagina.conferir(f"roteiro interrompido: {e}", False)
        except Interrompido:
            saida.flush()
            print(log.read_text(encoding="utf-8", errors="replace")[-2000:], file=sys.stderr)
            raise
        finally:
            for processo in reversed(processos):
                encerrar(processo)

    print(f"\n{pagina.total - len(pagina.falhas)}/{pagina.total} verificações passaram")
    print("erros de JavaScript:", pagina.erros or "nenhum")
    return 1 if pagina.falhas or pagina.erros else 0


def main() -> int:
    argumentos = argparse.ArgumentParser(description="Testa os fluxos do FinTrack num Chromium sem janela.")
    argumentos.add_argument("--fotos", type=Path, help="pasta onde gravar capturas das telas")
    opcoes = argumentos.parse_args()
    if opcoes.fotos:
        opcoes.fotos.mkdir(parents=True, exist_ok=True)
    sys.stdout.reconfigure(encoding="utf-8")

    # O Chrome pode demorar a soltar arquivos do perfil no Windows: erro ao limpar não é falha.
    with tempfile.TemporaryDirectory(prefix="fintrack-navegador-", ignore_cleanup_errors=True) as pasta:
        try:
            return asyncio.run(executar(Path(pasta), opcoes.fotos))
        except Interrompido as e:
            print(f"Não foi possível rodar o teste: {e}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main())
