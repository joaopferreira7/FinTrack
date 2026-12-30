"""
Fotografa as telas do vídeo no app de verdade, com o mês de demonstração.

    python docs/video/gravar.py

O dia fica fixado em 24/11/2026, e o banco (descartável) ainda não tem o último gasto do mês: ele é
lançado pela interface, e o aviso de limite que aparece é o que o app gera. Escreve assets/telas/*.webp
(3840 px de largura, para o zoom) e assets/telas/lugares.json (posições em px de uma tela de 1280x720).
Precisa das dependências de desenvolvimento, de Pillow e de um Chrome ou Chromium.
"""
import asyncio
import base64
import io
import json
import logging
import os
import sys
import tempfile
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import websockets
from PIL import Image
from werkzeug.serving import make_server

RAIZ = Path(__file__).resolve().parents[2]
TELAS = Path(__file__).resolve().parent / "assets" / "telas"
sys.path[:0] = [str(RAIZ), str(RAIZ / "scripts")]

# Variável definida (mesmo vazia) vence o .env: nada de IA, e-mail, Redis ou Sentry de verdade.
os.environ.update(FLASK_ENV="development", GROQ_API_KEY="", MAIL_USERNAME="", REDIS_URL="", SENTRY_DSN="")

import seed_demo  # noqa: E402
import teste_navegador as nav  # noqa: E402

AGORA = datetime(2026, 11, 24, 23, 30, tzinfo=UTC)      # 20h30 em São Paulo
DESCRICAO, VALOR, CATEGORIA = "Jantar com a família", "100", "Alimentação"
SENHA = nav.senha_descartavel()


def servir(banco: str, porta: int) -> None:
    from app import create_app, utils
    atraso = datetime.now(UTC) - AGORA
    utils._relogio = lambda: datetime.now(UTC) - atraso

    limite, itens = seed_demo.CATEGORIAS[CATEGORIA]
    seed_demo.CATEGORIAS[CATEGORIA] = (limite, [i for i in itens if i[1] != DESCRICAO])
    seed_demo.popular(banco, SENHA)
    app = create_app({"SQLALCHEMY_DATABASE_URI": banco, "RATELIMIT_ENABLED": False, "GROQ_API_KEY": "",
                      "SECRET_KEY": "v" * 40, "JWT_SECRET_KEY": "w" * 40})
    # O token nasce com o relógio real da biblioteca, por isso o prazo cobre a diferença.
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=1)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    threading.Thread(target=make_server("127.0.0.1", porta, app, threaded=True).serve_forever, daemon=True).start()


async def gravar(porta_app: int, porta_chrome: int) -> None:
    alvo = next(t for t in json.loads(nav.baixar(f"http://127.0.0.1:{porta_chrome}/json")) if t["type"] == "page")
    async with websockets.connect(alvo["webSocketDebuggerUrl"], max_size=None) as ws:
        p = nav.Pagina(ws, None)
        lugares: dict[str, list[int]] = {}

        async def tela(altura: int = 720) -> None:
            await p.tela({"width": 1280, "height": altura, "deviceScaleFactor": 3, "mobile": False})

        async def foto(nome: str) -> None:
            r = await p.cdp("Page.captureScreenshot", format="png")
            Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("RGB").save(
                TELAS / f"{nome}.webp", quality=92, method=6)

        async def lugar(nome: str, seletor: str) -> None:
            lugares[nome] = await p.js(
                f"(() => {{ const r = {seletor}.getBoundingClientRect();"
                "return [r.x, r.y, r.width, r.height].map(Math.round); })()")

        await p.cdp("Page.enable")
        await p.cdp("Runtime.enable")
        await p.cdp("Page.addScriptToEvaluateOnNewDocument", source=f"""(() => {{
            const Real = Date, atraso = Real.now() - {int(AGORA.timestamp() * 1000)};
            window.Date = class extends Real {{
                constructor(...a) {{ if (a.length) super(...a); else super(Real.now() - atraso); }}
                static now() {{ return Real.now() - atraso; }} }}; }})()""")
        await tela()
        await p.abrir(f"http://127.0.0.1:{porta_app}/")
        await p.esperar(nav.visivel("auth-container"))
        await p.preencher(auth_email=seed_demo.EMAIL, auth_senha=SENHA)
        await p.acao("login")
        if not await p.esperar(nav.tem("d-total", "3.305,60")):
            raise nav.Interrompido("o painel não mostrou o total esperado antes do lançamento")
        await asyncio.sleep(1.6)
        await foto("painel-antes")
        await lugar("registrar", "document.querySelector('#page-dashboard .topbar .btn-primary')")

        await p.clicar("#page-dashboard .topbar .btn-primary")
        await asyncio.sleep(.8)
        await foto("form-00")
        await p.js("document.getElementById('f-desc').focus()")
        passo = 0
        for ident, texto in (("f-desc", DESCRICAO), ("f-valor", VALOR)):
            await p.js(f"document.getElementById('{ident}').focus()")
            for letra in texto:
                await p.cdp("Input.insertText", text=letra)
                passo += 1
                if ident == "f-valor" or passo % 2 == 0:
                    await foto(f"form-{passo:02d}")
        await p.preencher(f_cat=await p.js(nav.opcao("f-cat", CATEGORIA)))
        await p.js("document.getElementById('btn-salvar-gasto').focus({preventScroll: true})")
        await foto("form-pronto")
        await lugar("categoria", "document.getElementById('f-cat')")
        await lugar("salvar", "document.getElementById('btn-salvar-gasto')")

        await p.acao("salvar-gasto")
        if not await p.esperar(nav.toast("87% do limite")):
            raise nav.Interrompido("o aviso de limite não apareceu")
        await asyncio.sleep(.6)
        await foto("aviso")
        await lugar("toast", "document.getElementById('toast')")

        await p.esperar("!document.getElementById('toast').classList.contains('show')")
        await tela(1080)
        await p.ir("dashboard")
        await p.esperar(nav.tem("d-total", "3.405,60"))
        await asyncio.sleep(1.6)
        await foto("painel-depois")
        await lugar("limite", "[...document.querySelectorAll('#d-limites li')]"
                              f".find(l => l.innerText.includes('{CATEGORIA}'))")
        (TELAS / "lugares.json").write_text(json.dumps(lugares, indent=1), encoding="utf-8")
        await p.cdp("Browser.close")
        print(lugares, "| erros de JavaScript:", p.erros or "nenhum")


def main() -> None:
    TELAS.mkdir(parents=True, exist_ok=True)
    pasta = Path(tempfile.mkdtemp())
    porta_app, porta_chrome = nav.porta_livre(), nav.porta_livre()
    servir(f"sqlite:///{(pasta / 'video.db').as_posix()}", porta_app)
    chrome = nav.iniciar([nav.achar_navegador(), "--headless=new", f"--remote-debugging-port={porta_chrome}",
                          f"--user-data-dir={pasta / 'chrome'}", "--no-first-run", "--hide-scrollbars", "about:blank"])
    try:
        nav.aguardar(lambda: nav.baixar(f"http://127.0.0.1:{porta_chrome}/json/version"), "Chrome")
        nav.aguardar(lambda: nav.baixar(f"http://127.0.0.1:{porta_app}/"), "O app")
        asyncio.run(gravar(porta_app, porta_chrome))
    finally:
        nav.encerrar(chrome)


if __name__ == "__main__":
    main()
