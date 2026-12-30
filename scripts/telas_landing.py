"""
Fotografa a Visão geral do app, com o mês de demonstração, para a página de apresentação (/inicio).

    python scripts/telas_landing.py

Sobe o app num banco descartável, com o relógio em 28/11/2026, e grava em app/static/landing/ a tela
inteira e as três peças que se soltam dela, no computador (*-pc.webp) e no celular (*-cel.webp).
Os recortes abaixo estão em px da tela fotografada, e o landing.css repete os do computador: se o painel
mudar de lugar, ajuste os dois. Precisa das dependências de desenvolvimento, de Pillow e de um Chrome.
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

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "app" / "static" / "landing"
sys.path[:0] = [str(RAIZ), str(RAIZ / "scripts")]

# Variável definida (mesmo vazia) vence o .env: nada de IA, e-mail, Redis ou Sentry de verdade.
os.environ.update(FLASK_ENV="development", GROQ_API_KEY="", MAIL_USERNAME="", REDIS_URL="", SENTRY_DSN="")

import seed_demo  # noqa: E402
import teste_navegador as nav  # noqa: E402

AGORA = datetime(2026, 11, 28, 15, 0, tzinfo=UTC)
SENHA = nav.senha_descartavel()
FOTO = 3   # px da foto por px da tela

# nome -> (tamanho da janela, {arquivo: (x, y, largura, altura), escala do arquivo})
APARELHOS = {
    "pc": ({"width": 1024, "height": 700, "mobile": False}, 2, {
        "painel": (0, 0, 1024, 668),
        "sobrou": (760, 116, 224, 146.44),
        "roupas": (292, 481, 680, 88),
        "alimentacao": (292, 569, 680, 88),
    }),
    "cel": ({"width": 390, "height": 1500, "mobile": True}, 2.5, {
        "painel": (0, 0, 390, 458),
        "sobrou": (16, 335.5, 358, 106),
        "roupas": (20, 716, 350, 88),
        "alimentacao": (20, 804, 350, 88),
    }),
}


def servir(banco: str, porta: int) -> None:
    from app import create_app, utils
    atraso = datetime.now(UTC) - AGORA
    utils._relogio = lambda: datetime.now(UTC) - atraso
    seed_demo.popular(banco, SENHA)
    app = create_app({"SQLALCHEMY_DATABASE_URI": banco, "RATELIMIT_ENABLED": False, "GROQ_API_KEY": "",
                      "SECRET_KEY": "v" * 40, "JWT_SECRET_KEY": "w" * 40})
    # O token nasce com o relógio real da biblioteca, por isso o prazo cobre a diferença.
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=1)
    for barulhento in ("werkzeug", "websockets", "asyncio"):
        logging.getLogger(barulhento).setLevel(logging.ERROR)
    threading.Thread(target=make_server("127.0.0.1", porta, app, threaded=True).serve_forever, daemon=True).start()


async def fotografar(porta_app: int, porta_chrome: int) -> None:
    alvo = next(t for t in json.loads(nav.baixar(f"http://127.0.0.1:{porta_chrome}/json")) if t["type"] == "page")
    async with websockets.connect(alvo["webSocketDebuggerUrl"], max_size=None) as ws:
        p = nav.Pagina(ws, None)
        await p.cdp("Page.enable")
        await p.cdp("Runtime.enable")
        await p.cdp("Page.addScriptToEvaluateOnNewDocument", source=f"""(() => {{
            const Real = Date, atraso = Real.now() - {int(AGORA.timestamp() * 1000)};
            window.Date = class extends Real {{
                constructor(...a) {{ if (a.length) super(...a); else super(Real.now() - atraso); }}
                static now() {{ return Real.now() - atraso; }} }}; }})()""")
        await p.abrir(f"http://127.0.0.1:{porta_app}/")
        await p.esperar(nav.visivel("auth-container"))
        await p.preencher(auth_email=seed_demo.EMAIL, auth_senha=SENHA)
        await p.acao("login")
        await p.esperar(nav.tem("d-total", "3.405,60"))   # recarregar antes disso perderia o login

        for aparelho, (janela, escala, recortes) in APARELHOS.items():
            await p.tela({**janela, "deviceScaleFactor": FOTO})
            await p.abrir(f"http://127.0.0.1:{porta_app}/")
            if not await p.esperar(nav.tem("d-total", "3.405,60")):
                raise nav.Interrompido("o painel não mostrou o total do mês de demonstração")
            await asyncio.sleep(1.6)
            r = await p.cdp("Page.captureScreenshot", format="png")
            tela = Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("RGB")
            for nome, (x, y, largura, altura) in recortes.items():
                caixa = [round(v * FOTO) for v in (x, y, x + largura, y + altura)]
                arquivo = DESTINO / f"{nome}-{aparelho}.webp"
                tela.crop(caixa).resize((round(largura * escala), round(altura * escala)),
                                        Image.Resampling.LANCZOS).save(arquivo, quality=84, method=6)
                print(arquivo.name, f"{arquivo.stat().st_size / 1024:.0f} KB")
        await p.cdp("Browser.close")


def main() -> None:
    pasta = Path(tempfile.mkdtemp())
    porta_app, porta_chrome = nav.porta_livre(), nav.porta_livre()
    servir(f"sqlite:///{(pasta / 'telas.db').as_posix()}", porta_app)
    chrome = nav.iniciar([nav.achar_navegador(), "--headless=new", f"--remote-debugging-port={porta_chrome}",
                          f"--user-data-dir={pasta / 'chrome'}", "--no-first-run", "--hide-scrollbars", "about:blank"])
    try:
        nav.aguardar(lambda: nav.baixar(f"http://127.0.0.1:{porta_chrome}/json/version"), "Chrome")
        nav.aguardar(lambda: nav.baixar(f"http://127.0.0.1:{porta_app}/"), "O app")
        asyncio.run(fotografar(porta_app, porta_chrome))
    finally:
        nav.encerrar(chrome)


if __name__ == "__main__":
    main()
