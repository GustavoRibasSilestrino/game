# blender -b monster_caixa.blend --python render_previews.py -- [nomes...] [--samples N] [--scale P]
import bpy, os, sys
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
scene = bpy.context.scene
out = os.path.join(os.path.dirname(bpy.data.filepath), "previews")
os.makedirs(out, exist_ok=True)
samples, scale, names = 48, 60, []
i = 0
while i < len(argv):
    if argv[i] == "--samples": samples = int(argv[i + 1]); i += 2
    elif argv[i] == "--scale": scale = int(argv[i + 1]); i += 2
    else: names.append(argv[i]); i += 1
scene.cycles.samples = samples
scene.render.resolution_percentage = scale
shots = {
    "hero": ("CAM_Hero", 1), "frente": ("CAM_Frente", 1), "costas": ("CAM_Costas", 1),
    "esquerda": ("CAM_Lado_Esquerdo", 1), "direita": ("CAM_Lado_Direito", 1), "tras34": ("CAM_Tras_34", 1),
    "suspensao": ("CAM_Suspensao", 1),
    "susp_comprimida": ("CAM_Suspensao", scene["frame_compressao"]),
    "rolagem": ("CAM_Frente", scene["frame_rolagem"]),
    "lombada_lado": ("CAM_Lado_Esquerdo", scene["frame_compressao"]),
}
for n in (names or list(shots)):
    cam, frame = shots[n]
    scene.camera = bpy.data.objects[cam]
    scene.frame_set(int(frame))
    scene.render.filepath = os.path.join(out, n + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDER", n, frame)
