"""
Transforma os quadros de cena_moedas.py nas imagens da landing.

    python scripts/montar_moedas.py PASTA_DOS_QUADROS

Precisa de Pillow 11.3 ou mais novo (não é dependência do app). Grava em app/static/landing/: moedas-folha.avif (quadros
lado a lado, que o landing.css percorre conforme a rolagem) e moedas-parada.webp (o último quadro, para
quem pede menos movimento ou usa um navegador sem animação por rolagem).
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

DESTINO = Path(__file__).resolve().parents[1] / "app" / "static" / "landing"
# A folha: COLUNAS x LINHAS quadros. O landing.css repete esses números (.cena__folha).
COLUNAS, LINHAS = 5, 6
QUADRO = (720, 480)
PRIMEIRO = 9               # antes disso a pilha ainda está parada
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


def folha(imagens: list[Image.Image]) -> Image.Image:
    total = COLUNAS * LINHAS
    passo = (len(imagens) - 1 - PRIMEIRO) / (total - 1)
    saida = Image.new("RGBA", (QUADRO[0] * COLUNAS, QUADRO[1] * LINHAS))
    for i in range(total):
        quadro = imagens[round(PRIMEIRO + i * passo)].resize(QUADRO, Image.Resampling.LANCZOS)
        saida.paste(quadro, (i % COLUNAS * QUADRO[0], i // COLUNAS * QUADRO[1]))
    return saida


def main() -> None:
    quadros = sorted(Path(sys.argv[1]).glob("[0-9][0-9][0-9].png"))
    if not quadros:
        sys.exit("Nenhum quadro encontrado.")
    imagens = [tratar(q) for q in quadros]
    imagens[-1].save(DESTINO / "moedas-parada.webp", quality=86, method=6)
    folha(imagens).save(DESTINO / "moedas-folha.avif", quality=50, speed=4)

    for nome in ("moedas-folha.avif", "moedas-parada.webp"):
        print(nome, f"{(DESTINO / nome).stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
