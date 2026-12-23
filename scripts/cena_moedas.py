"""
Cena 3D da abertura da landing: as moedas do mês saem da pilha e vão para as categorias.

Roda dentro do Blender (feito no 5.3) e grava um PNG transparente por quadro:

    blender -b --factory-startup --python scripts/cena_moedas.py -- PASTA [--quadros 0,50,-1] [--amostras 96]

As quantidades vêm de app/static/landing/demo.json: cada moeda vale cerca de R$ 100. O README
("Página de apresentação") traz os comandos que transformam os quadros nas imagens da página.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

RAIZ = Path(__file__).resolve().parents[1]
DEMO = RAIZ / "app" / "static" / "landing" / "demo.json"

VALOR_DA_MOEDA = 100
TORRES_COM_NOME = 4        # as demais categorias dividem a última torre

FPS = 24
LARGURA, ALTURA = 1200, 800

RAIO, ESPESSURA = 0.5, 0.24
PASSO = 1.36               # distância entre as torres
ESPERA, INTERVALO, VOO, DESCANSO = 0.45, 0.075, 0.78, 0.35   # segundos

TERRACOTAS = ("#c67139", "#d07f49", "#b9632d")
SALVIAS = ("#7a8a5e", "#87976b", "#6f7f54")


def linear(hexa: str) -> tuple:
    """Hex sRGB para a cor linear que o Blender espera."""
    canais = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais], 1.0)


def contar_moedas() -> tuple[int, list[tuple[str, int]]]:
    demo = json.loads(DEMO.read_text(encoding="utf-8"))
    moedas = lambda valor: round(valor / VALOR_DA_MOEDA)  # noqa: E731
    por_total = sorted(demo["categorias"].items(), key=lambda c: c[1]["total"], reverse=True)
    torres = [(nome, moedas(c["total"])) for nome, c in por_total[:TORRES_COM_NOME]]
    torres.append(("Demais", sum(moedas(c["total"]) for _, c in por_total[TORRES_COM_NOME:])))
    return moedas(demo["saldo"]), torres


# ── modelagem ────────────────────────────────────────────────

def malha_da_moeda() -> bpy.types.Mesh:
    """Disco de barro: borda alta, miolo rebaixado e arestas bem macias."""
    e = ESPESSURA / 2
    perfil = [(0, e - .045), (RAIO * .66, e - .045), (RAIO * .74, e), (RAIO, e),
              (RAIO, -e), (RAIO * .74, -e), (RAIO * .66, -e + .045), (0, -e + .045)]
    lados = 72
    vertices, faces = [], []
    for raio, z in perfil[1:-1]:
        vertices += [(raio * math.cos(2 * math.pi * k / lados), raio * math.sin(2 * math.pi * k / lados), z)
                     for k in range(lados)]
    aneis = len(perfil) - 2
    for a in range(aneis - 1):
        for k in range(lados):
            n = (k + 1) % lados
            faces.append((a * lados + k, (a + 1) * lados + k, (a + 1) * lados + n, a * lados + n))
    faces.append(tuple(range(lados)))
    faces.append(tuple(reversed(range((aneis - 1) * lados, aneis * lados))))
    malha = bpy.data.meshes.new("moeda")
    malha.from_pydata(vertices, [], faces)
    malha.validate()
    malha.shade_smooth()
    return malha


def barro(nome: str, cor: str) -> bpy.types.Material:
    """Fosco, com um relevo quase imperceptível de coisa feita à mão."""
    material = bpy.data.materials.new(nome)
    material.use_nodes = True
    nos, ligar = material.node_tree.nodes, material.node_tree.links.new
    corpo = next(n for n in nos if n.type == "BSDF_PRINCIPLED")
    corpo.inputs["Base Color"].default_value = linear(cor)
    corpo.inputs["Roughness"].default_value = 0.82
    corpo.inputs["Specular IOR Level"].default_value = 0.25
    coordenada, ruido, relevo = (nos.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeTexNoise", "ShaderNodeBump"))
    ruido.inputs["Scale"].default_value = 7
    ruido.inputs["Detail"].default_value = 3
    relevo.inputs["Strength"].default_value = 0.16
    relevo.inputs["Distance"].default_value = 0.05
    ligar(coordenada.outputs["Object"], ruido.inputs["Vector"])
    ligar(ruido.outputs["Fac"], relevo.inputs["Height"])
    ligar(relevo.outputs["Normal"], corpo.inputs["Normal"])
    return material


# ── coreografia ──────────────────────────────────────────────

def planejar(sobra: int, torres: list) -> tuple[list[dict], list[float]]:
    """Uma entrada por moeda: onde começa, onde termina e quando salta."""
    acaso = random.Random(11)
    folga = lambda: acaso.uniform(-.028, .028)  # noqa: E731
    altura = lambda andar: ESPESSURA * (andar + .5)  # noqa: E731

    total = sobra + sum(n for _, n in torres)
    base = [(-.53, .32), (.53, .32), (0, -.6)]
    centros = [0.0] + [1.95 + PASSO * i for i in range(len(torres))]

    moedas = []
    for i in range(total):
        x, y = base[i % 3]
        moedas.append({"inicio": Vector((x + folga(), y + folga(), altura(i // 3))),
                       "giro": acaso.uniform(0, math.tau), "sobra": i < sobra,
                       "cor": acaso.randrange(3), "faixa": (0, -.95, .95)[i % 3], "fim": None, "salto": None})

    # As torres crescem juntas: a próxima moeda vai para a que está mais atrasada.
    postas = [0] * len(torres)
    for ordem, moeda in enumerate(reversed(moedas[sobra:])):
        t = min((k for k in range(len(torres)) if postas[k] < torres[k][1]),
                key=lambda k: (postas[k] + 1) / torres[k][1])
        moeda["fim"] = Vector((centros[t + 1] + folga(), folga(), altura(postas[t])))
        moeda["salto"] = ESPERA + ordem * INTERVALO
        postas[t] += 1
    return moedas, centros


def posicionar(objeto, moeda: dict, tempo: float) -> None:
    inicio, fim = moeda["inicio"], moeda["fim"]
    objeto.scale = (1, 1, 1)
    p = 0.0 if fim is None else min(max((tempo - moeda["salto"]) / VOO, 0), 1)
    if p == 0:
        objeto.location, objeto.rotation_euler = inicio, (0, 0, moeda["giro"])
        return
    # Parábola que passa acima dos dois pontos: sobe desacelerando e cai acelerando.
    topo = max(inicio.z, fim.z) + .75 + abs(moeda["faixa"]) * .3
    subida, queda = math.sqrt(topo - inicio.z), math.sqrt(topo - fim.z)
    s = p * (subida + queda)
    z = topo - (subida - s) ** 2
    objeto.location = (inicio.x + (fim.x - inicio.x) * p, inicio.y + (fim.y - inicio.y) * p, z)
    # Cada uma voa numa faixa de profundidade: vizinhas não se atravessam.
    objeto.location.y += moeda["faixa"] * math.sin(math.pi * p)
    # Uma volta inteira no ar, que termina assentada.
    volta = p * p * (3 - 2 * p)
    objeto.rotation_euler = (0, math.tau * volta, moeda["giro"])
    if p == 1:
        # O barro cede um pouco ao pousar.
        depois = (tempo - moeda["salto"] - VOO) / .16
        aperto = .16 * math.sin(math.pi * depois) if 0 < depois < 1 else 0
        objeto.scale = (1 + aperto * .3, 1 + aperto * .3, 1 - aperto)
        objeto.location.z = fim.z - ESPESSURA * aperto / 2


# ── cena ─────────────────────────────────────────────────────

def luz(nome: str, local: tuple, alvo: tuple, tamanho: float, energia: float, cor: str) -> None:
    dados = bpy.data.lights.new(nome, "AREA")
    dados.shape, dados.size, dados.energy, dados.color = "DISK", tamanho, energia, linear(cor)[:3]
    objeto = bpy.data.objects.new(nome, dados)
    objeto.location = local
    objeto.rotation_euler = (Vector(alvo) - Vector(local)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(objeto)


def montar(moedas: list[dict], centros: list[float], amostras: int):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    malha = malha_da_moeda()
    tons = {True: [barro(f"salvia{i}", c) for i, c in enumerate(SALVIAS)],
            False: [barro(f"terracota{i}", c) for i, c in enumerate(TERRACOTAS)]}
    objetos = []
    for moeda in moedas:
        objeto = bpy.data.objects.new("moeda", malha.copy())
        objeto.data.materials.append(tons[moeda["sobra"]][moeda["cor"]])
        chanfro = objeto.modifiers.new("chanfro", "BEVEL")
        chanfro.width, chanfro.segments, chanfro.limit_method = .05, 4, "ANGLE"
        bpy.context.collection.objects.link(objeto)
        objetos.append(objeto)

    meio = (centros[0] - 1.05 + centros[-1] + .5) / 2
    bpy.ops.mesh.primitive_plane_add(size=60, location=(meio, 0, 0))
    bpy.context.object.is_shadow_catcher = True

    luz("principal", (meio - 6, -7, 10), (meio, 0, 1.5), 5, 700, "#fff1de")
    luz("contra", (meio + 7, 4, 6), (meio, 0, 1.5), 6, 260, "#ffe1d0")
    mundo = bpy.data.worlds.new("creme")
    mundo.use_nodes = True
    fundo = next(n for n in mundo.node_tree.nodes if n.type == "BACKGROUND")
    fundo.inputs["Color"].default_value = linear("#fbf7ef")
    fundo.inputs["Strength"].default_value = .46
    cena.world = mundo

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.lens = 85
    alvo = Vector((meio, 0, 2.5))
    camera.location = alvo + Vector((0, -25.5, 5.6))
    camera.rotation_euler = (alvo - camera.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(camera)
    cena.camera = camera

    cena.render.engine = "CYCLES"
    preferencias = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            preferencias.compute_device_type = tipo
        except TypeError:
            continue
        preferencias.get_devices()
        if any(d.type == tipo for d in preferencias.devices):
            for d in preferencias.devices:
                d.use = d.type == tipo
            cena.cycles.device = "GPU"
            break
    cena.cycles.samples = amostras
    cena.cycles.use_denoising = True
    cena.cycles.use_animated_seed = False   # ruído igual em todo quadro: não cintila e comprime melhor
    cena.render.use_persistent_data = True
    cena.render.film_transparent = True
    cena.render.resolution_x, cena.render.resolution_y = LARGURA, ALTURA
    cena.render.resolution_percentage = 100
    cena.render.image_settings.file_format = "PNG"
    cena.render.image_settings.color_mode = "RGBA"
    # O padrão do Blender muda as cores da marca; "Standard" as mantém.
    cena.view_settings.view_transform = "Standard"
    cena.view_settings.look = "None"
    return cena, objetos


def main() -> None:
    leitor = argparse.ArgumentParser()
    leitor.add_argument("pasta", type=Path)
    leitor.add_argument("--quadros", help="só estes, separados por vírgula (-1 é o último)")
    leitor.add_argument("--amostras", type=int, default=96)
    opcoes = leitor.parse_args(sys.argv[sys.argv.index("--") + 1:])

    sobra, torres = contar_moedas()
    moedas, centros = planejar(sobra, torres)
    cena, objetos = montar(moedas, centros, opcoes.amostras)

    ultimo = math.ceil((max(m["salto"] for m in moedas if m["salto"]) + VOO + DESCANSO) * FPS)
    quadros = ([int(q) % (ultimo + 1) for q in opcoes.quadros.split(",")] if opcoes.quadros
               else range(ultimo + 1))

    bpy.context.view_layer.update()
    lugares = [world_to_camera_view(cena, cena.camera, Vector((x, 0, 0))).x for x in centros]
    print("MOEDAS", sobra, torres, "| QUADROS", ultimo + 1, "| COLUNAS", [f"{x:.1%}" for x in lugares])

    for q in quadros:
        for objeto, moeda in zip(objetos, moedas, strict=True):
            posicionar(objeto, moeda, q / FPS)
        cena.render.filepath = str((opcoes.pasta / f"{q:03d}.png").resolve())
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
