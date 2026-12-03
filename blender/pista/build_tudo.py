# -*- coding: utf-8 -*-
"""
Refaz o kit inteiro e exporta para o jogo. No Blender (aba Scripting):

    import sys; sys.path.insert(0, r"<pasta do repositorio>/blender/pista")
    import build_tudo; build_tudo.tudo()

Saida em assets/pista/: pecas.glb, blocos.glb, acessorios.glb, casa.glb e circuito.json.
"""
import importlib
import os
import bpy
import kit
import estudio
import build_blocos
import build_pistas
import build_acessorios
import build_casa
import build_circuito

MODULOS = (kit, estudio, build_blocos, build_pistas, build_acessorios, build_casa, build_circuito)


def constroi():
    for m in MODULOS:
        importlib.reload(m)
    estudio.estudio()
    build_blocos.build()
    build_pistas.build()
    build_acessorios.build()
    build_casa.build()
    return build_circuito.build()


def exporta():
    ob, cols = bpy.data.objects, bpy.data.collections
    lotes = {
        "pecas.glb": list(cols["COL_Pistas"].objects) + list(cols["COL_Pistas_Cores"].objects),
        "blocos.glb": list(cols["COL_Muro"].objects),
        "acessorios.glb": list(cols["COL_Acessorios"].objects),
        "casa.glb": [ob[n] for n in ("SM_Casa", "SM_Gramado", "SM_Arbusto_Folhas", "SM_Arbusto_Folhao", "SM_Arbusto_Capim",
                                     "SM_Arbusto_Recorte", "SM_Tufo_Grama", "SM_Flor", "SM_Cerca", "SM_Cerca_Poste")],
    }
    feitos = {}
    for arq, objs in lotes.items():
        caminho, tam = kit.exporta(objs, arq)
        feitos[arq] = (round(tam / 1024), sum(kit.tris(o) for o in objs))
    print("EXPORTADO (KB, triangulos):", feitos)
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
