# -*- coding: utf-8 -*-
"""
Monster Caixa - dirigir com W A S D dentro da viewport do Blender.

  W / S (ou setas) ... acelera / freia e da re
  A / D (ou setas) ... vira
  Espaco ............. freio de mao
  R .................. volta ao inicio
  Esc ................ sai do modo de direcao

O carro anda de verdade: as rodas giram e estercam, a carroceria empina ao
acelerar, mergulha ao frear e inclina nas curvas (as molas acompanham).
"""
import bpy, math, time
from mathutils import Vector

TECLAS = {"W", "A", "S", "D", "SPACE", "R", "UP_ARROW", "DOWN_ARROW", "LEFT_ARROW", "RIGHT_ARROW"}
VMAX, VRE, ACEL, FREIO, ARRASTO = 11.0, 5.0, 7.0, 14.0, 1.1
ESTERCO_MAX = math.radians(20)


class Carro:
    def __init__(self, scene):
        ob = scene.objects
        self.root, self.body = ob["ROOT"], ob["BODY_CTRL"]
        self.spins = [ob["WHEEL_SPIN_" + k] for k in ("FL", "FR", "RL", "RR")]
        self.steers = [ob["WHEEL_STEER_FL"], ob["WHEEL_STEER_FR"]]
        self.cam = ob.get("CAM_Dirigir")
        self.wr = float(scene.get("wr", 0.605))
        self.L = float(scene.get("wheelbase", 1.77))
        self.reset()

    def reset(self):
        self.x = self.y = self.yaw = self.v = self.delta = self.ang = 0.0
        self.pitch = self.vpitch = self.roll = self.vroll = 0.0
        self.aplicar()
        if self.cam:
            self.cam.location = self.cam_alvo()

    def frente(self):
        return Vector((math.sin(self.yaw), -math.cos(self.yaw), 0.0))

    def cam_alvo(self):
        return Vector((self.x, self.y, 0.0)) - self.frente() * 7.5 + Vector((0, 0, 3.2))

    def passo(self, dt, teclas):
        dt = max(1e-4, min(dt, 1 / 20))
        acel = (("W" in teclas) or ("UP_ARROW" in teclas)) - (("S" in teclas) or ("DOWN_ARROW" in teclas))
        vira = (("A" in teclas) or ("LEFT_ARROW" in teclas)) - (("D" in teclas) or ("RIGHT_ARROW" in teclas))
        v0 = self.v
        if "SPACE" in teclas:
            dv = FREIO * 1.3 * dt
            self.v = 0.0 if abs(self.v) <= dv else self.v - math.copysign(dv, self.v)
        elif acel > 0:
            self.v += (ACEL if self.v >= -0.1 else FREIO) * dt
        elif acel < 0:
            self.v -= (FREIO if self.v > 0.3 else ACEL * 0.7) * dt
        else:
            self.v -= self.v * min(1.0, ARRASTO * dt)
            if abs(self.v) < 0.03:
                self.v = 0.0
        self.v = max(-VRE, min(VMAX, self.v))
        a_long = (self.v - v0) / dt
        # esterco: menos angulo quanto mais rapido
        dmax = ESTERCO_MAX / (1.0 + abs(self.v) / 9.0)
        self.delta += (vira * dmax - self.delta) * min(1.0, 9.0 * dt)
        wz = self.v / self.L * math.tan(self.delta)
        self.yaw += wz * dt
        f = self.frente()
        self.x += f.x * self.v * dt
        self.y += f.y * self.v * dt
        self.ang += self.v * dt / self.wr
        # carroceria sobre as molas: empina / mergulha / inclina
        a_lat = self.v * wz
        alvo_p = max(-0.13, min(0.13, -0.014 * a_long))
        alvo_r = max(-0.14, min(0.14, -0.013 * a_lat))
        K, C = 90.0, 7.0
        self.vpitch += (K * (alvo_p - self.pitch) - C * self.vpitch) * dt
        self.pitch += self.vpitch * dt
        self.vroll += (K * (alvo_r - self.roll) - C * self.vroll) * dt
        self.roll += self.vroll * dt
        self.aplicar()
        if self.cam:
            k = 1.0 - math.exp(-4.0 * dt)
            self.cam.location = self.cam.location.lerp(self.cam_alvo(), k)

    def aplicar(self):
        self.root.location = (self.x, self.y, 0.0)
        self.root.rotation_euler = (0.0, 0.0, self.yaw)
        self.body.rotation_euler = (self.pitch, self.roll, 0.0)
        for s in self.spins:
            s.rotation_euler = (self.ang, 0.0, 0.0)
        for s in self.steers:
            s.rotation_euler = (0.0, 0.0, self.delta)


class MONSTER_OT_dirigir(bpy.types.Operator):
    """Dirige o Monster Caixa com W A S D (Esc para sair)"""
    bl_idname = "monster.dirigir"
    bl_label = "Dirigir (W A S D)"

    def invoke(self, context, event):
        sc = context.scene
        try:
            self.carro = Carro(sc)
        except KeyError as e:
            self.report({"ERROR"}, "Objeto do rig nao encontrado: %s" % e)
            return {"CANCELLED"}
        self.teclas = set()
        self.t = time.perf_counter()
        if context.area and context.area.type == "VIEW_3D":
            sp = context.area.spaces.active
            if self.carro.cam:
                sc.camera = self.carro.cam
                sp.region_3d.view_perspective = "CAMERA"
            try:
                sp.shading.type = "RENDERED"
            except Exception:
                pass
        wm = context.window_manager
        self._timer = wm.event_timer_add(1 / 60, window=context.window)
        wm.modal_handler_add(self)
        context.workspace.status_text_set("W/S: acelera e re   A/D: vira   Espaco: freio   R: volta ao inicio   Esc: sair")
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "ESC":
            context.window_manager.event_timer_remove(self._timer)
            context.workspace.status_text_set(None)
            return {"FINISHED"}
        if event.type in TECLAS:
            if event.value == "PRESS":
                if event.type == "R":
                    self.carro.reset()
                self.teclas.add(event.type)
            elif event.value == "RELEASE":
                self.teclas.discard(event.type)
            return {"RUNNING_MODAL"}
        if event.type == "TIMER":
            agora = time.perf_counter()
            self.carro.passo(agora - self.t, self.teclas)
            self.t = agora
            for area in context.screen.areas:
                if area.type == "VIEW_3D":
                    area.tag_redraw()
        return {"PASS_THROUGH"}


class MONSTER_PT_painel(bpy.types.Panel):
    bl_label = "Monster Caixa"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Monster Caixa"

    def draw(self, context):
        col = self.layout.column()
        col.operator("monster.dirigir", icon="PLAY")
        col.label(text="W/S acelera e re")
        col.label(text="A/D vira  |  Espaco freia")
        col.label(text="R reinicia  |  Esc sai")


def _auto_inicio():
    """ao abrir o arquivo de pista plana, ja entra dirigindo"""
    try:
        if not bpy.context.scene.get("auto_dirigir"):
            return None
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == "VIEW_3D":
                    reg = next(r for r in area.regions if r.type == "WINDOW")
                    with bpy.context.temp_override(window=win, area=area, region=reg):
                        bpy.ops.monster.dirigir("INVOKE_DEFAULT")
                    return None
    except Exception as e:
        print("Monster Caixa: nao consegui iniciar sozinho:", e)
    return None


CLASSES = (MONSTER_OT_dirigir, MONSTER_PT_painel)


def register():
    for c in CLASSES:
        try:
            bpy.utils.register_class(c)
        except ValueError:
            bpy.utils.unregister_class(c)
            bpy.utils.register_class(c)
    if not bpy.app.background:
        bpy.app.timers.register(_auto_inicio, first_interval=1.5)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()
