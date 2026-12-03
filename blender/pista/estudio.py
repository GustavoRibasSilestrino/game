# -*- coding: utf-8 -*-
"""Luz e mundo de estudio para avaliar o kit no Blender (nao vai para o jogo)."""
import bpy, math
from kit import col, lin


def estudio():
    sc = bpy.context.scene
    c = col("COL_Estudio")
    w = sc.world or bpy.data.worlds.new("WRL_Estudio")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (*lin("#8f84c9"), 1.0)
        bg.inputs["Strength"].default_value = 1.0

    def luz(nome, tipo, energia, rot, cor="#FFFFFF", ang=None):
        o = bpy.data.objects.get(nome)
        if o is None:
            d = bpy.data.lights.new(nome, tipo)
            o = bpy.data.objects.new(nome, d)
            c.objects.link(o)
        o.data.energy = energia
        o.data.color = lin(cor)
        o.rotation_euler = [math.radians(a) for a in rot]
        if ang is not None:
            o.data.angle = math.radians(ang)
        return o

    luz("LGT_Sol", "SUN", 4.2, (52, 6, 28), "#FFF2DE", 6)
    luz("LGT_Contra", "SUN", 1.1, (60, 0, 200), "#B48CFF", 12)
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    try:
        sc.eevee.use_shadows = True
    except Exception:
        pass
