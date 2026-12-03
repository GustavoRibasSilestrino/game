# blender -b monster_caixa_dirigir.blend -y --python tools/teste_dirigir.py
# confere, sem interface, se o script de direcao registra e se a fisica anda/vira para o lado certo
import bpy, math
mod = bpy.data.texts["dirigir_wasd.py"].as_module()
print("OPERADOR", hasattr(bpy.types, "MONSTER_OT_dirigir"))
c = mod.Carro(bpy.context.scene)
dt = 1 / 60
for i in range(120):
    c.passo(dt, {"W"})
print("FRENTE  v=%.2f y=%.2f (y deve ser negativo) pitch=%.3f" % (c.v, c.y, c.pitch))
for i in range(60):
    c.passo(dt, {"W", "A"})
print("ESQUERDA yaw=%.1fgraus x=%.2f (x deve ser positivo) roll=%.3f esterco=%.1f" % (math.degrees(c.yaw), c.x, c.roll, math.degrees(c.delta)))
bpy.context.view_layer.update()
print("ROOT", tuple(round(v, 2) for v in bpy.data.objects["ROOT"].matrix_world.translation),
      "roda FL rot Z %.1f" % math.degrees(bpy.data.objects["WHEEL_STEER_FL"].rotation_euler.z))
for i in range(90):
    c.passo(dt, {"SPACE"})
print("FREIO v=%.2f" % c.v)
for i in range(60):
    c.passo(dt, {"S"})
print("RE v=%.2f (negativo)" % c.v)
print("ENGINE", bpy.context.scene.render.engine, "CAM", bpy.context.scene.camera.name)
