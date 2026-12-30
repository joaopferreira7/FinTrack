"""
As três cenas em 3D do vídeo de apresentação. Usa as moedas de scripts/cena_moedas.py.

    blender -b --factory-startup --python docs/video/cenas.py -- PASTA [--cenas abertura,limite,final]
            [--quadros 0,90] [--amostras 48]

Grava PASTA/<cena>/<quadro>.png só para os quadros em que algo se mexe, e pula os que já
existem; o montar.py repete os parados. Quadro negativo é o que vem antes do tempo zero da cena.
Imprime onde cada torre fica na tela (px, 1920x1080), para as legendas do index.html.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import cena_moedas as base  # noqa: E402

FPS = 30
QUEDA = 0.42
# Em segundos, contados do começo de cada cena. index.html e trilha.json usam os mesmos tempos.
SALTOS, INTERVALO, PANORAMICA = 4.9, 0.065, (4.7, 6.5)
POUSOS_DO_LIMITE = (0.1, 0.34, 0.58, 0.83)


def suave(t: float, inicio: float, fim: float) -> float:
    p = min(max((t - inicio) / (fim - inicio), 0), 1)
    return p * p * (3 - 2 * p)


def cair(objeto, lugar: Vector, giro: float, tempo: float, pouso: float, altura: float = 7) -> None:
    """Cai de fora do quadro e pousa em `pouso`."""
    p = (tempo - pouso + QUEDA) / QUEDA
    objeto.hide_render = p < 0
    objeto.scale = (1, 1, 1)
    q = min(max(p, 0), 1)
    objeto.location = lugar + Vector((0, 0, altura * (1 - q * q)))
    objeto.rotation_euler = ((1 - q) * 1.1, (1 - q) * .8, giro)
    depois = (tempo - pouso) / .16
    if 0 < depois < 1:
        aperto = .16 * math.sin(math.pi * depois)
        objeto.scale = (1 + aperto * .3, 1 + aperto * .3, 1 - aperto)
        objeto.location.z = lugar.z - base.ESPESSURA * aperto / 2


def camera(cena, alvo: Vector, distancia: float, subida: float) -> None:
    c = cena.camera
    c.location = alvo + Vector((0, -distancia, subida))
    c.rotation_euler = (alvo - c.location).to_track_quat("-Z", "Y").to_euler()


def na_tela(cena, ponto: tuple) -> tuple[int, int]:
    bpy.context.view_layer.update()
    v = world_to_camera_view(cena, cena.camera, Vector(ponto))
    return round(v.x * 1920), round((1 - v.y) * 1080)


def abertura(amostras: int):
    base.INTERVALO, base.ESPERA = INTERVALO, SALTOS
    sobra, torres = base.contar_moedas()
    moedas, centros = base.planejar(sobra, torres)
    cena, objetos = base.montar(moedas, centros, amostras)
    meio = (centros[0] - 1.05 + centros[-1] + .5) / 2

    def pose(t: float) -> None:
        for i, (objeto, moeda) in enumerate(zip(objetos, moedas, strict=True)):
            if t < SALTOS:
                cair(objeto, moeda["inicio"], moeda["giro"], t, .5 + i * .029)
            else:
                objeto.hide_render = False
                base.posicionar(objeto, moeda, t)
        camera(cena, Vector((meio * suave(t, *PANORAMICA), 0, 2.95)), 29.5, 6.4)

    pose(9)
    for (nome, n), x in zip([("Sobrou", 8), *torres], centros, strict=True):
        print("LUGAR", nome, "topo", na_tela(cena, (x, 0, n * base.ESPESSURA)), "base", na_tela(cena, (x, -.5, 0)))
    ultimo = SALTOS + INTERVALO * sum(n for _, n in torres) + base.VOO + .25
    return cena, pose, [*range(0, 72), *range(141, math.ceil(ultimo * FPS) + 1)]


def limite(amostras: int):
    """Alimentação: limite de R$ 900 (9 moedas), gasto de R$ 781,70 (8). O aviso sai aos 80%."""
    moedas, centros = base.planejar(0, [("Alimentação", 8)])
    cena, objetos = base.montar(moedas, centros, amostras)
    x = centros[1]
    aro_altura = 9 * base.ESPESSURA
    bpy.ops.mesh.primitive_torus_add(major_radius=.74, minor_radius=.035, major_segments=96,
                                     location=(x, 0, aro_altura))
    aro = bpy.context.object
    aro.data.shade_smooth()
    tinta = base.barro("aro", "#201e1d")
    aro.data.materials.append(tinta)
    cor = next(n for n in tinta.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"]
    escuro, ambar = base.linear("#201e1d"), base.linear("#d4922b")
    lugares = sorted(((m["fim"], m["giro"]) for m in moedas), key=lambda m: m[0].z)
    camera(cena, Vector((x - 1.75, 0, 1.32)), 14, 2.5)

    def pose(t: float) -> None:
        for i, (objeto, (lugar, giro)) in enumerate(zip(objetos, lugares, strict=True)):
            cair(objeto, lugar, giro, t, -9 if i < 4 else POUSOS_DO_LIMITE[i - 4], 5)
        k = suave(t, POUSOS_DO_LIMITE[-1], POUSOS_DO_LIMITE[-1] + .2)
        cor.default_value = [a + (b - a) * k for a, b in zip(escuro, ambar, strict=True)]
        pulso = math.sin(math.pi * min(max((t - POUSOS_DO_LIMITE[-1]) / .35, 0), 1))
        aro.scale = (1 + .12 * pulso, 1 + .12 * pulso, 1)

    print("LUGAR aro", na_tela(cena, (x + .74, 0, aro_altura)), "topo", na_tela(cena, (x, 0, 8 * base.ESPESSURA)))
    return cena, pose, list(range(-11, 38))


def final(amostras: int):
    """O que sobrou: as 23 moedas em sálvia, com as torres dos gastos ao fundo."""
    sobra, torres = base.contar_moedas()
    moedas, centros = base.planejar(sobra, torres)
    cena, objetos = base.montar(moedas, centros, amostras)
    camera(cena, Vector((-1.9, 0, 1.55)), 16.5, 3.4)

    def pose(t: float) -> None:
        for i, (objeto, moeda) in enumerate(zip(objetos, moedas, strict=True)):
            if moeda["sobra"]:
                cair(objeto, moeda["inicio"], moeda["giro"], t, .45 + i * .035, 5)
            else:
                objeto.hide_render = True

    return cena, pose, list(range(0, 44))


CENAS = {"abertura": abertura, "limite": limite, "final": final}


def main() -> None:
    leitor = argparse.ArgumentParser()
    leitor.add_argument("pasta", type=Path)
    leitor.add_argument("--cenas", default="abertura,limite,final")
    leitor.add_argument("--quadros")
    leitor.add_argument("--amostras", type=int, default=48)
    opcoes = leitor.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for nome in opcoes.cenas.split(","):
        cena, pose, quadros = CENAS[nome](opcoes.amostras)
        cena.render.resolution_x, cena.render.resolution_y = 1920, 1080
        cena.cycles.denoising_use_gpu = True    # no processador, a redução de ruído leva mais que o quadro
        if opcoes.quadros:
            quadros = [int(q) for q in opcoes.quadros.split(",")]
        for q in quadros:
            arquivo = (opcoes.pasta / nome / f"{q:03d}.png").resolve()
            if arquivo.exists():        # dá para parar e continuar
                continue
            pose(q / FPS)
            cena.render.filepath = str(arquivo)
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
