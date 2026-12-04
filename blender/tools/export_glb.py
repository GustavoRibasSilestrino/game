# blender -b monster_caixa_dirigir.blend --python tools/export_glb.py
# Exporta o carrinho (sem chao, luzes e cameras) para ../assets/monster_caixa.glb.
# Os materiais procedurais do Blender nao existem no glTF: aqui cada material vira um
# Principled simples (cor/rugosidade/metal/emissao) e o jogo recria o papelao por shader.
import bpy, os

HERE = os.path.dirname(bpy.data.filepath)
import sys
OUT = os.path.join(os.path.dirname(HERE), "assets", "monster_caixa_rival.glb" if "rival" in sys.argv else "monster_caixa.glb")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

# nome: (cor ou None para usar a cor de viewport, rugosidade, metal, emissao, forca)
SPEC = {
    "Papelao": ((0.72, 0.42, 0.13), 0.86, 0.0, None, 0),
    "Papelao_Interno": ((0.22, 0.12, 0.05), 0.9, 0.0, None, 0),
    "Papelao_Corte": ((0.74, 0.44, 0.15), 0.9, 0.0, None, 0),
    "Tinta_Vermelha": (None, 0.6, 0.0, None, 0),
    "Tinta_Escura": (None, 0.75, 0.0, None, 0),
    "Papel_Branco": (None, 0.65, 0.0, None, 0),
    "Papel_Cinza_Escuro": (None, 0.7, 0.0, None, 0),
    "Papel_Preto_Vidro": (None, 0.5, 0.0, None, 0),
    "Fita_Adesiva": (None, 0.4, 0.0, None, 0),
    "Borracha": ((0.035, 0.03, 0.033), 0.78, 0.0, None, 0),
    "Aro_Vermelho": (None, 0.3, 0.0, None, 0),
    "Metal_Escuro": (None, 0.45, 1.0, None, 0),
    "Cromado": (None, 0.15, 1.0, None, 0),
    "Mola_Vermelha": (None, 0.3, 0.6, None, 0),
    "Farol": (None, 0.2, 0.0, (1.0, 0.72, 0.28), 4.0),
    "Farol_Aro": (None, 0.35, 0.0, (1.0, 0.35, 0.03), 1.0),
    "Lanterna_Vermelha": (None, 0.2, 0.0, (1.0, 0.04, 0.02), 3.0),
    "Lanterna_Miolo": (None, 0.2, 0.0, (1.0, 0.50, 0.08), 4.0),
    "Bandeira": (None, 0.8, 0.0, None, 0),
    "Bandeira_Coroa": (None, 0.8, 0.0, None, 0),
}

for m in bpy.data.materials:
    spec = SPEC.get(m.name, (None, 0.6, 0.0, None, 0))
    col = spec[0] or tuple(m.diffuse_color)[:3]
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Roughness"].default_value = spec[1]
    b.inputs["Metallic"].default_value = spec[2]
    if spec[3]:
        b.inputs["Emission Color"].default_value = (*spec[3], 1.0)
        b.inputs["Emission Strength"].default_value = spec[4]

for o in list(bpy.data.objects):
    if o.type in {"CAMERA", "LIGHT"} or o.name in {"Pista", "ALVO_CAMERA", "ALVO_SUSPENSAO"}:
        bpy.data.objects.remove(o, do_unlink=True)

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_apply=True, export_animations=False,
                          export_cameras=False, export_lights=False)
print("GLB", OUT, round(os.path.getsize(OUT) / 1e6, 2), "MB", "objetos:", len(bpy.data.objects))
