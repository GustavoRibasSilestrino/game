# -*- coding: utf-8 -*-
"""
Refaz o circuito do rio e exporta para o jogo. No Blender (aba Scripting):

    import sys; sys.path.insert(0, r"<pasta do repositorio>/blender/pista")
    import build_tudo; build_tudo.tudo()

Saida em assets/pista/: pecas.glb (cais, leito do rio e tudo o que o rio espalha), acessorios.glb (cone, pneus,
barreira), casa.glb (a casa de palafitas e as plantas soltas) e circuito.json.
"""
import importlib
import os
import bpy
import kit
import tracado
import contorno_casa
import build_acessorios
import build_casa
import build_casa_rio
import build_rio

MODULOS = (kit, tracado, contorno_casa, build_acessorios, build_casa, build_casa_rio, build_rio)


def constroi():
    for m in MODULOS:
        importlib.reload(m)
    build_acessorios.build()
    build_casa_rio.build()
    return build_rio.build()


def exporta():
    ob, cols = bpy.data.objects, bpy.data.collections
    casa = ob["SM_Casa"]
    casa.scale = (1.0, 1.0, 1.0)                # a casa vai em metros; o jogo aumenta (escala do circuito)
    lotes = {
        "pecas.glb": list(cols["COL_Rio"].objects),
        "acessorios.glb": [o for o in cols["COL_Acessorios"].objects if o.name in ("SM_Cone", "SM_Pneus", "SM_Barreira")],
        "casa.glb": [ob[n] for n in ("SM_Casa", "SM_Arbusto_Folhas", "SM_Arbusto_Folhao", "SM_Arbusto_Capim",
                                     "SM_Arbusto_Recorte", "SM_Tufo_Grama", "SM_Flor", "SM_Trevo")],
    }
    feitos = {}
    for arq, objs in lotes.items():
        caminho, tam = kit.exporta(objs, arq)
        feitos[arq] = (round(tam / 1024), sum(kit.tris(o) for o in objs), len(objs))
    print("EXPORTADO (KB, triangulos, objetos):", feitos)
    return feitos


def salva():
    """guarda uma copia da cena montada, sem trocar o arquivo que esta aberto"""
    caminho = os.path.join(kit.HERE, "kit_pista.blend")
    bpy.ops.wm.save_as_mainfile(filepath=caminho, copy=True, compress=True)
    return caminho, round(os.path.getsize(caminho) / 1024)


def tudo():
    constroi()
    return exporta()


if __name__ == "__main__":
    tudo()
