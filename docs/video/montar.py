"""
Monta os clipes do vídeo a partir dos quadros de cenas.py.

    python docs/video/montar.py PASTA_DOS_QUADROS

Precisa de Pillow e do ffmpeg no PATH. Escreve assets/abertura.mp4, limite.mp4 e final.mp4: põe o fundo
creme, esquenta a sombra como na landing e repete o quadro anterior onde nada se mexe.
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))
from montar_moedas import tratar  # noqa: E402

FUNDO = (245, 234, 216)     # --bg do app
# cena: (primeiro quadro, último quadro do clipe)
CLIPES = {"abertura": (0, 359), "limite": (-15, 95), "final": (0, 137)}


def main() -> None:
    pasta = Path(sys.argv[1])
    for nome, (primeiro, ultimo) in CLIPES.items():
        quadros = {int(q.stem): q for q in (pasta / nome).glob("*.png")}
        saida = Path(__file__).resolve().parent / "assets" / f"{nome}.mp4"
        ffmpeg = subprocess.Popen([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080",
            "-r", "30", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p",
            "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-g", "15", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", str(saida),
        ], stdin=subprocess.PIPE)
        atual = b""
        for q in range(primeiro, ultimo + 1):
            origem = quadros[min(quadros)] if q == primeiro else quadros.get(q)
            if origem:
                camada = tratar(origem)
                tela = Image.new("RGB", camada.size, FUNDO)
                tela.paste(camada, (0, 0), camada)
                atual = tela.tobytes()
            ffmpeg.stdin.write(atual)
        ffmpeg.stdin.close()
        if ffmpeg.wait():
            sys.exit(f"O ffmpeg falhou em {saida}")
        print(saida.name, ultimo - primeiro + 1, "quadros")


if __name__ == "__main__":
    main()
