"""
Transforma os quadros de cena_moedas.py nas imagens da abertura da landing.

    python scripts/montar_moedas.py PASTA_DOS_QUADROS

Precisa de Pillow e do ffmpeg no PATH (nenhum dos dois é dependência do app). Grava em
app/static/landing/: moedas.avif (animação, toca uma vez) e moedas-parada.webp (o último quadro, para
quem pede menos movimento ou usa um navegador que não lê AVIF).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

DESTINO = Path(__file__).resolve().parents[1] / "app" / "static" / "landing"
FPS = 24
SOMBRA = (84, 50, 24)      # a sombra do Blender é preta; na página ela é quente
MARGEM = 70                # em quantos pixels a sombra some antes da borda


def vinheta(tamanho: tuple[int, int]) -> Image.Image:
    mascara = Image.new("L", tamanho, 0)
    ImageDraw.Draw(mascara).rectangle(
        (MARGEM, MARGEM, tamanho[0] - MARGEM, tamanho[1] - MARGEM), fill=255)
    return mascara.filter(ImageFilter.GaussianBlur(MARGEM / 2.6))


def tratar(quadro: Path) -> Image.Image:
    """Esquenta a sombra e a dissolve antes da borda. As moedas ficam como vieram."""
    imagem = Image.open(quadro).convert("RGBA")
    r, g, b, alfa = imagem.split()
    # Pixel de sombra é preto; o de moeda, não.
    claro = ImageChops.lighter(ImageChops.lighter(r, g), b)
    moeda = claro.point(lambda v: min(255, v * 5))
    cor = Image.composite(imagem.convert("RGB"), Image.new("RGB", imagem.size, SOMBRA), moeda)
    alfa_da_sombra = ImageChops.multiply(alfa, vinheta(imagem.size))
    cor.putalpha(Image.composite(alfa, alfa_da_sombra, moeda))
    return cor


def main() -> None:
    quadros = sorted(Path(sys.argv[1]).glob("[0-9][0-9][0-9].png"))
    if not quadros:
        sys.exit("Nenhum quadro encontrado.")
    imagens = [tratar(q) for q in quadros]
    imagens[-1].save(DESTINO / "moedas-parada.webp", quality=86, method=6)

    with tempfile.TemporaryDirectory() as pasta:
        for i, imagem in enumerate(imagens):
            imagem.save(Path(pasta) / f"{i:03d}.png", compress_level=1)
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{pasta}/%03d.png",
            "-filter_complex", ("[0:v]format=rgba,split[c0][t];[t]alphaextract,format=gray,"
                                "setparams=range=full:colorspace=bt709[a];"
                                "[c0]scale=out_color_matrix=bt709:out_range=full,format=yuv420p,"
                                "setparams=range=full:colorspace=bt709:color_primaries=bt709:"
                                "color_trc=iec61966-2-1[c]"),
            "-map", "[c]", "-map", "[a]", "-c:v", "libaom-av1", "-crf", "30", "-cpu-used", "6",
            "-row-mt", "1", "-loop", "1",
            str(DESTINO / "moedas.avif"),
        ], check=True)

    for nome in ("moedas.avif", "moedas-parada.webp"):
        print(nome, f"{(DESTINO / nome).stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
