# -*- coding: utf-8 -*-
"""
01 - Monster Caixa (v2)  |  monster truck de papelao, com suspensao funcional.
Rodar:  blender -b --python build_monster_caixa.py
Frente do carro = -Y, esquerda do carro = +X, Z = cima.

As proporcoes da carroceria, cabine, para-lamas e postura vem de REF, em
MULTIPLOS DO RAIO DO PNEU (R), medidas na arte de referencia (pasta referencia/).
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix, Euler

import sys
HERE = os.path.dirname(os.path.abspath(__file__))
# "-- dirigir" monta a versao de pista plana com controle WASD (sem a animacao das lombadas)
DRIVE = "dirigir" in sys.argv
# "-- leve": o mesmo carro com as rodas em menos segmentos (os rivais do jogo usam esse)
LEVE = "leve" in sys.argv
BLEND = os.path.join(HERE, "monster_caixa_leve.blend" if LEVE else "monster_caixa_dirigir.blend" if DRIVE else "monster_caixa.blend")
RES = (lambda n, m: m) if LEVE else (lambda n, m: n)       # RES(normal, leve)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "MonsterCaixa"
PI = math.pi

# ----------------------------------------------------------------- medidas
WR = 0.605          # raio total do pneu (com cravos), em metros

REF = dict(
    # --- postura
    half_wheelbase=1.46, half_track=1.76, tire_width=1.42,
    # --- carroceria (y: negativo = frente, a partir do meio entre os eixos; z: altura do chao)
    body_hw=1.25,
    y_fascia=-2.11, y_rear=2.02,
    z_fascia_bot=2.00, z_hood=2.72, z_belt=2.72, z_bed=2.83, z_door_bot=1.78, z_rear_bot=2.18,
    bed_depth=0.42,
    y_door_f=-0.72, y_door_r=0.68,
    # --- arcos das rodas (borda interna, onde o para-lama nasce)
    z_arch_f=2.30, z_arch_r=2.38,
    fa_foot=-1.83, fa_flat1=-1.10, fa_diag=-0.49, fa_corner_r=0.20,
    ra_diag=0.44, ra_flat0=0.97, ra_flat1=1.60, ra_foot=1.71,
    # --- para-lamas (tira de papelao dobrada sobre o arco)
    fender_w=0.44, fender_tilt=16.0,
    # --- cabine
    y_cowl=-0.79, y_roof_f=-0.47, y_roof_r=0.57, y_cab_rear=0.74,
    z_roof=3.46, roof_t=0.15, roof_visor=0.05,
    cab_base_hw=1.18, cab_roof_hw=0.89,
    apillar_b=0.10, apillar_t=0.055,      # largura da coluna A (fracao da largura da face do para-brisa)
    sidepillar_a=0.13, sidepillar_c=0.10,  # colunas na face lateral (fracao do comprimento)
    # --- frente (fracoes da meia largura / altura da frente)
    headlight_x=0.73, headlight_r=0.17, grille_hw=0.42, grille_h=0.25,
    stripe_hw=0.21,
    mouth_hw=0.93, z_mouth_bot=1.50, mouth_depth=0.11,
    # --- porta
    crown_door_w=0.82, crown_door_y=0.02, crown_door_z=2.30,
    # --- aerofolio / bandeira
    wing_y0=1.37, wing_y1=2.39, wing_z0=3.38, wing_z1=3.76, wing_hw=0.92,
    flag_top=4.10,
)


def RM(k):
    """multiplo do raio -> metros"""
    return REF[k] * WR


WX, WY = RM("half_track"), RM("half_wheelbase")
TIRE_W = RM("tire_width")
BW = RM("body_hw")       # meia largura da carroceria
TC = 0.022               # espessura do papelao dos paineis
PITCH = 0.013            # passo das ondas visiveis no corte do papelao

# ------------------------------------------------------------ colecoes/util
_cols = {}
def coll(name):
    if name not in _cols:
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        _cols[name] = c
    return _cols[name]

def new_obj(name, data, cname, mats=None, parent=None):
    o = bpy.data.objects.new(name, data)
    coll(cname).objects.link(o)
    if mats is not None and data is not None:
        if not isinstance(mats, (list, tuple)):
            mats = [mats]
        for m in mats:
            data.materials.append(m)
    if parent is not None:
        o.parent = parent
    return o

def empty(name, loc=(0, 0, 0), parent=None, cname="Rig", size=0.15, shape="PLAIN_AXES"):
    e = new_obj(name, None, cname, None, parent)
    e.empty_display_type = shape
    e.empty_display_size = size
    e.location = loc
    return e

def bm_obj(bm, name, cname, mats=None, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return new_obj(name, me, cname, mats, parent)

def add_bevel(o, w=0.012, segs=2):
    m = o.modifiers.new("Bevel", "BEVEL")
    m.width = w
    m.segments = segs
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(40)
    try:
        m.harden_normals = True
    except Exception:
        pass
    for p in o.data.polygons:
        p.use_smooth = True
    return m

def box_bm(bm, c, s, rot=None):
    r = bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix.Diagonal((s[0], s[1], s[2], 1.0))
    if rot:
        M = Euler(rot).to_matrix().to_4x4() @ M
    M = Matrix.Translation(Vector(c)) @ M
    bmesh.ops.transform(bm, matrix=M, verts=r["verts"])

def box(name, c, s, mat, cname="Carroceria", parent=None, bevel=0.012, rot=None):
    bm = bmesh.new()
    box_bm(bm, c, s, rot)
    o = bm_obj(bm, name, cname, mat, parent)
    if bevel:
        add_bevel(o, bevel)
    return o

def box2(name, lo, hi, mat, cname="Carroceria", parent=None, bevel=0.012):
    lo, hi = Vector(lo), Vector(hi)
    a = Vector((min(lo.x, hi.x), min(lo.y, hi.y), min(lo.z, hi.z)))
    b = Vector((max(lo.x, hi.x), max(lo.y, hi.y), max(lo.z, hi.z)))
    return box(name, (a + b) / 2, b - a, mat, cname, parent, bevel)

def cut_uv(bm, faces, n, origin, thick):
    """UV das faces de corte: u ao longo da borda (em ondas), v atraves da espessura"""
    uvl = bm.loops.layers.uv.verify()
    for f in faces:
        f.normal_update()
        d = n.cross(f.normal)
        if d.length < 1e-6:
            continue
        d.normalize()
        for lp in f.loops:
            co = lp.vert.co
            lp[uvl].uv = (co.dot(d) / PITCH, (co - origin).dot(n) / (thick if abs(thick) > 1e-6 else 1.0))

def poly_bm(bm, pts, origin, u, v, thick, cut=None, cut_if=None):
    """poligono plano (pts em coordenadas u,v) extrudado na normal u x v.
    cut = indice do material das faces de borda (papelao cortado)."""
    origin, u, v = Vector(origin), Vector(u), Vector(v)
    n = u.cross(v).normalized()
    old = set(bm.faces) if cut is not None else None
    vs = [bm.verts.new(origin + u * p[0] + v * p[1]) for p in pts]
    f = bm.faces.new(vs)
    if thick:
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        nv = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=n * thick, verts=nv)
        if cut is not None:
            rim = []
            for g in bm.faces:
                if g in old:
                    continue
                g.normal_update()
                if abs(g.normal.dot(n)) < 0.5 and (cut_if is None or cut_if(g)):
                    g.material_index = cut
                    rim.append(g)
            cut_uv(bm, rim, n, origin, thick)
    return f

def poly(name, pts, origin, u, v, thick, mat, cname="Carroceria", parent=None, bevel=0.0, cut=False, cut_if=None):
    bm = bmesh.new()
    poly_bm(bm, pts, origin, u, v, thick, 1 if cut else None, cut_if)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = bm_obj(bm, name, cname, [mat, MAT["corte"]] if cut else mat, parent)
    if bevel:
        add_bevel(o, bevel, 2)
    return o

def side_profile(name, pts_yz, x0, x1, mat, cname="Carroceria", parent=None, bevel=0.012, cut=False, cut_if=None):
    """perfil no plano (y,z) extrudado em X de x0 ate x1"""
    xa, xb = min(x0, x1), max(x0, x1)
    return poly(name, pts_yz, (xa, 0, 0), (0, 1, 0), (0, 0, 1), xb - xa, mat, cname, parent, bevel, cut, cut_if)

def slab3d(name, pts3, thick, mat, out, cname="Carroceria", parent=None, bevel=0.0, cut=False, offset=0.0):
    """placa a partir de pontos 3D coplanares, extrudada na normal que aponta para 'out'"""
    pts3 = [Vector(p) for p in pts3]
    o = pts3[0]
    u = (pts3[1] - o).normalized()
    n = Vector((0, 0, 0))
    for i in range(len(pts3)):
        n += (pts3[i] - o).cross(pts3[(i + 1) % len(pts3)] - o)
    n.normalize()
    if n.dot(Vector(out)) < 0:
        n = -n
    v = n.cross(u)
    p2 = [((p - o).dot(u), (p - o).dot(v)) for p in pts3]
    return poly(name, p2, o + n * offset, u, v, thick, mat, cname, parent, bevel, cut)

def quad_pt(q, s, t):
    """ponto bilinear num quadrilatero q = (BL, BR, TR, TL)"""
    return (q[0] * (1 - s) + q[1] * s) * (1 - t) + (q[3] * (1 - s) + q[2] * s) * t

def cyl_bm(bm, p0, p1, r, segs=16, r2=None):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    M = Matrix.Translation((p0 + p1) / 2) @ rot
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r, radius2=(r if r2 is None else r2), depth=L, matrix=M)

def cyl(name, p0, p1, r, mat, cname="Carroceria", parent=None, segs=20, smooth=True, r2=None):
    bm = bmesh.new()
    cyl_bm(bm, p0, p1, r, segs, r2)
    o = bm_obj(bm, name, cname, mat, parent)
    if smooth:
        add_bevel(o, min(0.006, r * 0.3), 2)
    return o

def circle_pts(cx, cy, r, n=28):
    return [(cx + r * math.cos(2 * PI * i / n), cy + r * math.sin(2 * PI * i / n)) for i in range(n)]

def crown_pts(w=1.0, cx=0.0, cy=0.0, flip=False):
    P = [(-0.48, 0.0), (0.48, 0.0), (0.50, 0.20), (0.60, 0.72), (0.27, 0.40),
         (0.0, 0.86), (-0.27, 0.40), (-0.60, 0.72), (-0.50, 0.20)]
    out = []
    for x, y in P:
        y = (y - 0.40) * (-1 if flip else 1)
        out.append((cx + x * w, cy + y * w))
    if flip:
        out.reverse()
    return out

def crown_bm(bm, origin, u, v, w, thick):
    poly_bm(bm, crown_pts(w), origin, u, v, thick)
    for (tx, ty) in ((0.60, 0.72), (0.0, 0.86), (-0.60, 0.72)):
        poly_bm(bm, circle_pts(tx * w, (ty - 0.40) * w, 0.075 * w, 14), origin, u, v, thick)
    poly_bm(bm, [(-0.50 * w, -0.52 * w), (0.50 * w, -0.52 * w), (0.50 * w, -0.44 * w), (-0.50 * w, -0.44 * w)],
            origin, u, v, thick)

def crown(name, origin, u, v, w, mat, thick=0.004, cname="Decals", parent=None):
    bm = bmesh.new()
    crown_bm(bm, origin, u, v, w, thick)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm_obj(bm, name, cname, mat, parent)

def fillet(pts, radii, segs=6):
    """arredonda cantos de uma polilinha 2D (radii por vertice; 0 = canto vivo)"""
    out, n = [], len(pts)
    for i, p in enumerate(pts):
        r = radii[i] if i < len(radii) else 0.0
        if r <= 0 or i == 0 or i == n - 1:
            out.append((p[0], p[1]))
            continue
        P, A, B = Vector(p), Vector(pts[i - 1]), Vector(pts[i + 1])
        d1 = P - A; l1 = d1.length; d1.normalize()
        d2 = B - P; l2 = d2.length; d2.normalize()
        cross = d1.x * d2.y - d1.y * d2.x
        ang = math.acos(max(-1.0, min(1.0, d1.dot(d2))))
        if ang < 1e-3:
            out.append((p[0], p[1]))
            continue
        lim1 = l1 * (0.95 if (i - 1 == 0 or radii[i - 1] <= 0) else 0.48)
        lim2 = l2 * (0.95 if (i + 1 == n - 1 or radii[i + 1] <= 0) else 0.48)
        t = min(r * math.tan(ang / 2), lim1, lim2)
        rr = t / math.tan(ang / 2)
        s = P - d1 * t
        sign = 1.0 if cross > 0 else -1.0
        c = s + Vector((-d1.y, d1.x)) * sign * rr
        a0 = math.atan2(s.y - c.y, s.x - c.x)
        for k in range(segs + 1):
            a = a0 + sign * ang * k / segs
            out.append((c.x + rr * math.cos(a), c.y + rr * math.sin(a)))
    return out

def z_at(line, y):
    for (y0, z0), (y1, z1) in zip(line, line[1:]):
        if y1 > y0 and y0 <= y <= y1:
            return z0 + (z1 - z0) * (y - y0) / (y1 - y0)
    return line[-1][1] if y > line[-1][0] else line[0][1]

def ribbon(name, line, x0, x1, thick, mat, cname="Decals", parent=None):
    """faixa fina que acompanha uma polilinha (y,z); engrossa para a esquerda do sentido de marcha"""
    pts = [Vector(p) for p in line]
    off = []
    for i in range(len(pts)):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        t = (b - a).normalized()
        off.append(pts[i] + Vector((-t.y, t.x)) * thick)
    return side_profile(name, [tuple(p) for p in pts] + [tuple(p) for p in reversed(off)], x0, x1, mat, cname, parent, 0)

# --------------------------------------------------------------- materiais
def sock(sockets, name, typ):
    for s in sockets:
        if s.name == name and s.type == typ:
            return s
    raise KeyError(name)

def set_in(node, name, val):
    if name in node.inputs:
        node.inputs[name].default_value = val

def new_mat(name, view_color):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    m.diffuse_color = (*view_color, 1.0)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (600, 0)
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    return m, nt, bsdf

def mix_rgb(nt, blend, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    fs = n.inputs[0]
    A = sock(n.inputs, "A", "RGBA")
    B = sock(n.inputs, "B", "RGBA")
    for s, val in ((fs, fac), (A, a), (B, b)):
        if isinstance(val, bpy.types.NodeSocket):
            nt.links.new(val, s)
        elif isinstance(val, (int, float)):
            s.default_value = val
        else:
            s.default_value = (*val, 1.0)
    return sock(n.outputs, "Result", "RGBA")

def ramp(nt, fac, stops):
    n = nt.nodes.new("ShaderNodeValToRGB")
    els = n.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for e, (pos, col) in zip(els, stops):
        e.position = pos
        e.color = (*col, 1.0) if len(col) == 3 else col
    nt.links.new(fac, n.inputs[0])
    return n.outputs[0]

def noise(nt, vec, scale, detail=4.0, rough=0.55):
    n = nt.nodes.new("ShaderNodeTexNoise")
    set_in(n, "Scale", scale)
    set_in(n, "Detail", detail)
    set_in(n, "Roughness", rough)
    nt.links.new(vec, n.inputs["Vector"])
    return n.outputs[0]

def fmath(nt, op, a, b=None, c=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, val in enumerate((a, b, c)):
        if val is None:
            continue
        if isinstance(val, bpy.types.NodeSocket):
            nt.links.new(val, n.inputs[i])
        else:
            n.inputs[i].default_value = val
    return n.outputs[0]

def cardboard_height(nt, vec, flute=16.0, amount=1.0):
    """relevo: ondulado (flautas) + fibras"""
    w = nt.nodes.new("ShaderNodeTexWave")
    w.wave_type = "BANDS"
    w.bands_direction = "Z"
    w.wave_profile = "SIN"
    set_in(w, "Scale", flute)
    set_in(w, "Distortion", 0.6)
    set_in(w, "Detail", 1.0)
    set_in(w, "Detail Scale", 2.0)
    nt.links.new(vec, w.inputs["Vector"])
    w2 = nt.nodes.new("ShaderNodeTexWave")
    w2.wave_type = "BANDS"
    w2.bands_direction = "X"
    w2.wave_profile = "SIN"
    set_in(w2, "Scale", flute)
    set_in(w2, "Distortion", 0.6)
    nt.links.new(vec, w2.inputs["Vector"])
    fib = noise(nt, vec, 240.0, 3.0, 0.7)
    crumple = noise(nt, vec, 9.0, 5.0, 0.6)
    a = fmath(nt, "MULTIPLY_ADD", w.outputs["Fac"], 0.35 * amount, fib)
    a2 = fmath(nt, "MULTIPLY_ADD", w2.outputs["Fac"], 0.12 * amount, a)
    b = fmath(nt, "MULTIPLY_ADD", crumple, 1.6, a2)
    return b, fib, w.outputs["Fac"]

def add_bump(nt, bsdf, height, strength, dist=0.004):
    bp = nt.nodes.new("ShaderNodeBump")
    set_in(bp, "Strength", strength)
    set_in(bp, "Distance", dist)
    nt.links.new(height, bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])

def mat_cardboard(name, c_dark, c_light, edge_dark=0.55, vary=True):
    m, nt, bsdf = new_mat(name, c_light)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vec = tc.outputs["Object"]
    blot = noise(nt, vec, 2.6, 6.0, 0.6)
    col = ramp(nt, blot, [(0.30, c_dark), (0.72, c_light)])
    height, fib, flute = cardboard_height(nt, vec)
    fibc = ramp(nt, fib, [(0.35, (0.72, 0.72, 0.72)), (0.70, (1, 1, 1))])
    col = mix_rgb(nt, "MULTIPLY", 0.55, col, fibc)
    fl = ramp(nt, flute, [(0.0, (0.70, 0.70, 0.70)), (1.0, (1, 1, 1))])
    col = mix_rgb(nt, "MULTIPLY", 0.45, col, fl)
    stain = ramp(nt, noise(nt, vec, 1.1, 8.0, 0.7), [(0.52, (1, 1, 1)), (0.80, (0.62, 0.52, 0.42))])
    col = mix_rgb(nt, "MULTIPLY", 0.55, col, stain)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    set_in(ao, "Distance", 0.10)
    ao.samples = 8
    aoc = ramp(nt, ao.outputs["AO"], [(0.35, (edge_dark,) * 3), (0.85, (1, 1, 1))])
    col = mix_rgb(nt, "MULTIPLY", 1.0, col, aoc)
    if vary:
        oi = nt.nodes.new("ShaderNodeObjectInfo")
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.88
        mr.inputs["To Max"].default_value = 1.08
        nt.links.new(oi.outputs["Random"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], hsv.inputs["Value"])
        nt.links.new(col, hsv.inputs["Color"])
        col = hsv.outputs["Color"]
    nt.links.new(col, bsdf.inputs["Base Color"])
    set_in(bsdf, "Roughness", 0.86)
    set_in(bsdf, "Specular IOR Level", 0.25)
    set_in(bsdf, "Sheen Weight", 0.08)
    set_in(bsdf, "Sheen Roughness", 0.6)
    add_bump(nt, bsdf, height, 0.85, 0.005)
    return m

def mat_cut_edge(name, c_liner, c_hole):
    """borda cortada do papelao ondulado: furos escuros das flautas entre as duas capas (usa UV)"""
    m, nt, bsdf = new_mat(name, c_liner)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs[0])
    wav = fmath(nt, "SINE", fmath(nt, "MULTIPLY", sep.outputs[0], 2 * PI))
    hole = fmath(nt, "GREATER_THAN", wav, -0.25)
    inside = fmath(nt, "MULTIPLY", fmath(nt, "GREATER_THAN", sep.outputs[1], 0.20), fmath(nt, "LESS_THAN", sep.outputs[1], 0.80))
    mask = fmath(nt, "MULTIPLY", hole, inside)
    col = mix_rgb(nt, "MIX", mask, c_liner, c_hole)
    nt.links.new(col, bsdf.inputs["Base Color"])
    set_in(bsdf, "Roughness", 0.9)
    add_bump(nt, bsdf, fmath(nt, "SUBTRACT", 1.0, mask), 0.8, 0.004)
    return m

def mat_ink(name, color, rough=0.7):
    """tinta impressa/pintada no papelao: guarda o relevo do papelao"""
    m, nt, bsdf = new_mat(name, color)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vec = tc.outputs["Object"]
    height, fib, flute = cardboard_height(nt, vec, amount=0.8)
    wear = ramp(nt, noise(nt, vec, 14.0, 6.0, 0.7), [(0.30, (0.70, 0.70, 0.70)), (0.62, (1, 1, 1))])
    col = mix_rgb(nt, "MULTIPLY", 0.6, color, wear)
    nt.links.new(col, bsdf.inputs["Base Color"])
    set_in(bsdf, "Roughness", rough)
    add_bump(nt, bsdf, height, 0.40, 0.004)
    return m

def mat_simple(name, color, rough=0.5, metal=0.0, coat=0.0, emit=None, emit_str=0.0,
               bump_scale=0.0, bump_str=0.0):
    m, nt, bsdf = new_mat(name, color)
    set_in(bsdf, "Base Color", (*color, 1.0))
    set_in(bsdf, "Roughness", rough)
    set_in(bsdf, "Metallic", metal)
    set_in(bsdf, "Coat Weight", coat)
    if emit:
        set_in(bsdf, "Emission Color", (*emit, 1.0))
        set_in(bsdf, "Emission Strength", emit_str)
    if bump_scale:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        h = noise(nt, tc.outputs["Object"], bump_scale, 5.0, 0.6)
        add_bump(nt, bsdf, h, bump_str, 0.01)
    return m

MAT = {}
MAT["card"] = mat_cardboard("Papelao", (0.47, 0.22, 0.055), (0.80, 0.43, 0.11))
MAT["card_dark"] = mat_cardboard("Papelao_Interno", (0.17, 0.09, 0.035), (0.30, 0.16, 0.06), vary=False)
MAT["corte"] = mat_cut_edge("Papelao_Corte", (0.74, 0.44, 0.15), (0.085, 0.045, 0.02))
MAT["red"] = mat_ink("Tinta_Vermelha", (0.72, 0.035, 0.030), 0.55)
MAT["ink"] = mat_ink("Tinta_Escura", (0.075, 0.050, 0.045), 0.75)
MAT["white"] = mat_ink("Papel_Branco", (0.90, 0.87, 0.80), 0.6)
MAT["brow"] = mat_ink("Papel_Cinza_Escuro", (0.060, 0.058, 0.062), 0.7)
MAT["glass"] = mat_ink("Papel_Preto_Vidro", (0.020, 0.018, 0.022), 0.5)
MAT["tape"] = mat_simple("Fita_Adesiva", (0.44, 0.44, 0.43), 0.38, 0.0, 0.2, bump_scale=30.0, bump_str=0.35)
MAT["rubber"] = mat_simple("Borracha", (0.028, 0.024, 0.026), 0.72, bump_scale=120.0, bump_str=0.25)
MAT["rim"] = mat_simple("Aro_Vermelho", (0.62, 0.02, 0.02), 0.28, 0.0, 0.6)
MAT["metal"] = mat_simple("Metal_Escuro", (0.09, 0.09, 0.10), 0.45, 1.0, bump_scale=80.0, bump_str=0.08)
MAT["chrome"] = mat_simple("Cromado", (0.85, 0.85, 0.88), 0.12, 1.0)
MAT["spring"] = mat_simple("Mola_Vermelha", (0.75, 0.04, 0.03), 0.3, 0.6, 0.5)
MAT["lamp"] = mat_simple("Farol", (1.0, 0.80, 0.35), 0.2, emit=(1.0, 0.72, 0.28), emit_str=7.0)
MAT["lamp_ring"] = mat_simple("Farol_Aro", (0.95, 0.42, 0.06), 0.35, emit=(1.0, 0.35, 0.03), emit_str=1.2)
MAT["tail"] = mat_simple("Lanterna_Vermelha", (1.0, 0.05, 0.03), 0.2, emit=(1.0, 0.04, 0.02), emit_str=9.0)
MAT["tail_in"] = mat_simple("Lanterna_Miolo", (1.0, 0.55, 0.12), 0.2, emit=(1.0, 0.50, 0.08), emit_str=10.0)
MAT["flag"] = mat_simple("Bandeira", (0.75, 0.03, 0.03), 0.8, bump_scale=300.0, bump_str=0.2)
MAT["flagw"] = mat_simple("Bandeira_Coroa", (0.92, 0.90, 0.85), 0.8)
MAT["ground"] = mat_simple("Chao", (0.045, 0.022, 0.085), 0.55, bump_scale=6.0, bump_str=0.15)
C = MAT["card"]

# ---------------------------------------------------------------------- rig
ROOT = empty("ROOT", (0, 0, 0), None, "Rig", 1.2, "ARROWS")
BODY = empty("BODY_CTRL", (0, 0, 0), ROOT, "Rig", 0.6, "CUBE")
CORNERS = {"FL": (WX, -WY), "FR": (-WX, -WY), "RL": (WX, WY), "RR": (-WX, WY)}
WC, SPIN = {}, {}
for k, (x, y) in CORNERS.items():
    WC[k] = empty("WHEEL_CTRL_" + k, (x, y, WR), ROOT, "Rig", 0.12, "SPHERE")
    WC[k].lock_location = (True, True, False)
    par = WC[k]
    if k in ("FL", "FR"):      # rodas da frente estercam (rotacao Z)
        par = empty("WHEEL_STEER_" + k, (0, 0, 0), WC[k], "Rig", 0.1)
    SPIN[k] = empty("WHEEL_SPIN_" + k, (0, 0, 0), par, "Rig", 0.1)

AXLE = {}
for ax, (l, r) in {"F": ("FL", "FR"), "R": ("RL", "RR")}.items():
    e = empty("AXLE_" + ax, (0, 0, 0), None, "Rig", 0.25, "SINGLE_ARROW")
    c = e.constraints.new("COPY_LOCATION"); c.target = WC[l]
    c = e.constraints.new("COPY_LOCATION"); c.target = WC[r]; c.influence = 0.5
    c = e.constraints.new("DAMPED_TRACK"); c.target = WC[l]; c.track_axis = "TRACK_X"
    AXLE[ax] = e

# -------------------------------------------------------------------- rodas
def superellipse(cx, cy, ax, ay, n, steps):
    pts = []
    for i in range(steps):
        t = 2 * PI * i / steps
        c, s = math.cos(t), math.sin(t)
        pts.append((cx + ax * math.copysign(abs(c) ** (2 / n), c),
                    cy + ay * math.copysign(abs(s) ** (2 / n), s)))
    return pts

def tag_all(bm):
    for v in bm.verts: v.tag = True
    for f in bm.faces: f.tag = True

def finish_part(bm, idx, smooth=True):
    for f in bm.faces:
        if not f.tag:
            f.material_index = idx
            f.smooth = smooth
    tag_all(bm)

def spin_into(bm, prof, steps, closed=True):
    vs = [bm.verts.new((a, 0.0, r)) for a, r in prof]
    n = len(vs)
    es = [bm.edges.new((vs[i], vs[(i + 1) % n])) for i in range(n if closed else n - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(1, 0, 0), angle=2 * PI, steps=steps, use_duplicate=False)
    newv = [v for v in bm.verts if not v.tag]
    bmesh.ops.remove_doubles(bm, verts=newv, dist=1e-5)

T_AX, T_AY, T_C, T_N = 0.235, 0.13, 0.43, 3.2
TIRE_BUILD_W = 0.504     # largura do pneu como construido (antes de alargar)
def tire_surface(a):
    q = min(abs(a) / T_AX, 0.995)
    return T_C + T_AY * (1 - q ** T_N) ** (1 / T_N)

def cyl_pt(a, th, r):
    return (a, r * math.sin(th), r * math.cos(th))

def lug(bm, th0, a0, a1, hw, skew, top=0.062, n=7):
    n = n if not LEVE else max(1, n // 3)
    rings = []
    for j in range(n + 1):
        a = a0 + (a1 - a0) * j / n
        thc = th0 + skew * abs(a)
        r0 = tire_surface(a) - 0.012
        r1 = min(WR, r0 + top + 0.012)
        ht = hw * 0.78
        rings.append([bm.verts.new(cyl_pt(a, thc - hw, r0)), bm.verts.new(cyl_pt(a, thc + hw, r0)),
                      bm.verts.new(cyl_pt(a, thc + ht, r1)), bm.verts.new(cyl_pt(a, thc - ht, r1))])
    for j in range(n):
        A, B = rings[j], rings[j + 1]
        for q in range(4):
            bm.faces.new((A[q], A[(q + 1) % 4], B[(q + 1) % 4], B[q]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))

def build_wheel_mesh():
    bm = bmesh.new()
    # --- pneu
    spin_into(bm, superellipse(0, T_C, T_AX, T_AY, T_N, RES(56, 22)), RES(96, 36))
    finish_part(bm, 0, True)
    NL = 16
    for k in range(NL):
        th = 2 * PI * k / NL
        lug(bm, th, 0.012, 0.250, 0.070, 0.62)
        lug(bm, th + PI / NL * 0.15, -0.012, -0.250, 0.070, 0.62)
        lug(bm, th + PI / NL + 0.10, 0.150, 0.252, 0.038, 0.62, 0.045, 3)
        lug(bm, th + PI / NL + 0.10, -0.150, -0.252, 0.038, 0.62, 0.045, 3)
    newf = [f for f in bm.faces if not f.tag]
    bmesh.ops.recalc_face_normals(bm, faces=newf)
    finish_part(bm, 0, False)
    for a in (0.228, -0.228):
        for rr in (0.37, 0.395):
            spin_into(bm, [(a - 0.012, rr - 0.006), (a + 0.012, rr - 0.006), (a + 0.012, rr + 0.006), (a - 0.012, rr + 0.006)], RES(64, 24))
    finish_part(bm, 0, True)
    # --- aro vermelho (com rebaixo onde a calota encaixa)
    rim = [(-0.20, 0.29), (-0.20, 0.335), (-0.17, 0.342), (-0.165, 0.305), (0.10, 0.305), (0.105, 0.345),
           (0.20, 0.340), (0.205, 0.316), (0.19, 0.308), (0.118, 0.308), (0.118, 0.05), (0.09, 0.05),
           (0.09, 0.26), (-0.17, 0.283)]
    spin_into(bm, rim, RES(64, 28))
    finish_part(bm, 1, True)
    # pneu "balao": alarga pneu e aro no eixo ate a largura da referencia
    AXS = TIRE_W / TIRE_BUILD_W
    bmesh.ops.scale(bm, vec=(AXS, 1.0, 1.0), verts=bm.verts[:])
    SH = 0.205 * AXS - 0.180          # calota quase rente a borda do aro
    # --- calota de papelao (raio ~0.49 R, como na referencia)
    cap = [(SH + 0.122, 0.002), (SH + 0.122, 0.297), (SH + 0.150, 0.302), (SH + 0.172, 0.294), (SH + 0.175, 0.002)]
    spin_into(bm, cap, RES(56, 24))
    finish_part(bm, 2, True)
    # --- coroa da calota
    crown_bm(bm, (SH + 0.1752, 0, 0.010), (0, 1, 0), (0, 0, 1), 0.285, 0.004)
    newf = [f for f in bm.faces if not f.tag]
    bmesh.ops.recalc_face_normals(bm, faces=newf)
    finish_part(bm, 3, False)
    # --- parafusos, cubo e disco de freio
    for i in range(8):
        t = 2 * PI * i / 8 + 0.2
        M = Matrix.Translation((0.204 * AXS, 0.327 * math.sin(t), 0.327 * math.cos(t))) @ Matrix.Rotation(PI / 2, 4, "Y")
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.010, radius2=0.008, depth=0.010, matrix=M)
    spin_into(bm, [(-0.26, 0.03), (-0.26, 0.11), (-0.20, 0.13), (0.15, 0.13), (0.15, 0.03)], RES(32, 12))
    spin_into(bm, [(-0.215, 0.13), (-0.215, 0.235), (-0.195, 0.235), (-0.195, 0.13)], RES(48, 16))
    newf = [f for f in bm.faces if not f.tag]
    bmesh.ops.recalc_face_normals(bm, faces=newf)
    finish_part(bm, 4, True)
    me = bpy.data.meshes.new("Roda")
    bm.to_mesh(me)
    bm.free()
    for mm in (MAT["rubber"], MAT["rim"], MAT["card"], MAT["ink"], MAT["metal"]):
        me.materials.append(mm)
    return me

wheel_mesh = build_wheel_mesh()
for k, (x, y) in CORNERS.items():
    o = new_obj("Roda_" + k, wheel_mesh, "Rodas", None, SPIN[k])
    if x < 0:
        o.scale = (-1, 1, 1)

# ------------------------------------------------- perfis da carroceria
yF, yRr = RM("y_fascia"), RM("y_rear")
zFB, zH, zB, zBed = RM("z_fascia_bot"), RM("z_hood"), RM("z_belt"), RM("z_bed")
zDB, zRB = RM("z_door_bot"), RM("z_rear_bot")
zAF, zAR = RM("z_arch_f"), RM("z_arch_r")
yDf, yDr = RM("y_door_f"), RM("y_door_r")
y_cw, y_rf, y_rr, y_cr = RM("y_cowl"), RM("y_roof_f"), RM("y_roof_r"), RM("y_cab_rear")
z_roof = RM("z_roof")
z_ct = z_roof - RM("roof_t")          # topo da caixa da cabine (por baixo da laje do teto)
z_floor = zBed - RM("bed_depth")      # piso da cacamba
cb, cr = RM("cab_base_hw"), RM("cab_roof_hw")
SEAM = 0.008

# borda interna dos arcos, da frente para tras (o poco da roda fica por baixo)
ARCH_F = fillet([(RM("fa_foot"), zFB), (RM("fa_foot"), zAF), (RM("fa_flat1"), zAF), (RM("fa_diag"), zDB)],
                [0, RM("fa_corner_r"), 0.07 * WR, 0], 7)
ARCH_R = fillet([(RM("ra_diag"), zDB), (RM("ra_flat0"), zAR), (RM("ra_flat1"), zAR), (RM("ra_foot"), zRB)],
                [0, 0.10 * WR, 0.05 * WR, 0], 6)

# ------------------------------------------------------------------- chassi
CH = "Chassi"
for sx in (1, -1):
    box("Longarina_%s" % ("E" if sx > 0 else "D"), (sx * 0.34, 0, 0.90), (0.08, 2.30, 0.12), MAT["metal"], CH, BODY, 0.01)
for i, y in enumerate((-1.08, -0.55, 0.0, 0.55, 1.08)):
    box("Travessa_%d" % i, (0, y, 0.90), (0.68, 0.07, 0.08), MAT["metal"], CH, BODY, 0.01)
box("Caixa_Transferencia", (0, 0, 0.86), (0.26, 0.42, 0.22), MAT["metal"], CH, BODY, 0.03)
box("Protetor_Carter", (0, 0, 0.74), (0.5, 0.7, 0.02), MAT["metal"], CH, BODY, 0.005)
cyl("Escapamento", (-0.24, 0.2, 0.80), (-0.24, yRr + 0.04, 0.80), 0.035, MAT["chrome"], CH, BODY)
# bloco de papelao do chassi que aparece por baixo das portas (vistas laterais da referencia)
box2("Chassi_Caixa", (-0.43, -0.25 * WR, 0.845), (0.43, 0.36 * WR, zDB + 0.004), MAT["card_dark"], CH, BODY, 0.01)
# paredes internas das caixas de roda (fecham a visao por dentro dos arcos)
for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    box2("Caixa_Roda_Diant_%s" % n, (sx * 0.385, yF + TC, 0.88), (sx * 0.405, RM("fa_diag") - 0.02, zAF - 0.004), MAT["card_dark"], CH, BODY, 0)
    box2("Caixa_Roda_Tras_%s" % n, (sx * 0.385, RM("ra_diag") + 0.02, 0.88), (sx * 0.405, yRr - TC, zAR - 0.004), MAT["card_dark"], CH, BODY, 0)

# eixos rigidos
SUS = "Suspensao"
def build_axle(name, parent, front):
    bm = bmesh.new()
    cyl_bm(bm, (-0.82, 0, 0), (0.82, 0, 0), 0.05, 20)
    for sx in (1, -1):
        cyl_bm(bm, (sx * 0.80, 0, 0), (sx * 0.86, 0, 0), 0.10, 20)
        cyl_bm(bm, (sx * 0.20, 0, 0), (sx * 0.12, 0, 0), 0.075, 20)
        box_bm(bm, (sx * 0.58, 0, 0.045), (0.05, 0.36, 0.05))
        box_bm(bm, (sx * 0.30, 0, -0.05), (0.04, 0.07, 0.10))
    s = -1 if front else 1
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.15,
                              matrix=Matrix.Diagonal((0.95, 1.0, 1.0, 1.0)))
    cyl_bm(bm, (0, 0, 0), (0, -s * 0.20, 0.03), 0.06, 16)
    cyl_bm(bm, (0, s * 0.10, 0), (0, s * 0.17, 0), 0.12, 20)
    box_bm(bm, (0, 0, 0.12), (0.10, 0.08, 0.10))
    o = bm_obj(bm, name, SUS, MAT["metal"], parent, smooth=False)
    add_bevel(o, 0.006, 2)
    return o
build_axle("Eixo_Dianteiro", AXLE["F"], True)
build_axle("Eixo_Traseiro", AXLE["R"], False)

def coil_mesh(name, radius=0.052, wire=0.0095, turns=7.5, seg=14, ring=8):
    """mola helicoidal ao longo de +Y, comprimento 1 (Stretch To escala)"""
    bm = bmesh.new()
    N = int(turns * seg)
    rings = []
    for i in range(N + 1):
        f = i / N
        ff = f - 0.035 * math.sin(2 * PI * f)
        t = 2 * PI * turns * f
        c = Vector((radius * math.cos(t), 0.03 + 0.94 * ff, radius * math.sin(t)))
        tan = Vector((-radius * math.sin(t) * 2 * PI * turns, 0.94, radius * math.cos(t) * 2 * PI * turns)).normalized()
        rad = Vector((math.cos(t), 0, math.sin(t)))
        bi = tan.cross(rad).normalized()
        rings.append([bm.verts.new(c + (rad * math.cos(2 * PI * j / ring) + bi * math.sin(2 * PI * j / ring)) * wire) for j in range(ring)])
    for i in range(N):
        A, B = rings[i], rings[i + 1]
        for j in range(ring):
            bm.faces.new((A[j], A[(j + 1) % ring], B[(j + 1) % ring], B[j]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(MAT["spring"])
    return me

def shock_upper_mesh():
    bm = bmesh.new()
    cyl_bm(bm, (0, 0.035, 0), (0, 0.30, 0), 0.032, 20)
    finish_part(bm, 0, True)
    cyl_bm(bm, (0, 0.045, 0), (0, 0.060, 0), 0.070, 24)
    cyl_bm(bm, (0, 0.0, 0), (0, 0.04, 0), 0.020, 12)
    cyl_bm(bm, (-0.03, 0, 0), (0.03, 0, 0), 0.024, 14)
    cyl_bm(bm, (0.045, 0.06, 0.03), (0.045, 0.22, 0.03), 0.020, 14)
    box_bm(bm, (0.025, 0.14, 0.02), (0.04, 0.03, 0.03))
    finish_part(bm, 1, True)
    me = bpy.data.meshes.new("Amortecedor_Corpo")
    bm.to_mesh(me); bm.free()
    me.materials.append(MAT["chrome"]); me.materials.append(MAT["metal"])
    return me

def shock_lower_mesh():
    bm = bmesh.new()
    cyl_bm(bm, (0, 0.03, 0), (0, 0.34, 0), 0.012, 12)
    finish_part(bm, 0, True)
    cyl_bm(bm, (0, 0.040, 0), (0, 0.055, 0), 0.070, 24)
    cyl_bm(bm, (0, 0.0, 0), (0, 0.045, 0), 0.020, 12)
    cyl_bm(bm, (-0.03, 0, 0), (0.03, 0, 0), 0.024, 14)
    finish_part(bm, 1, True)
    me = bpy.data.meshes.new("Amortecedor_Haste")
    bm.to_mesh(me); bm.free()
    me.materials.append(MAT["chrome"]); me.materials.append(MAT["metal"])
    return me

def bar_mesh(name, r=0.02):
    bm = bmesh.new()
    cyl_bm(bm, (0, 0, 0), (0, 1, 0), r, 12)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(MAT["metal"])
    return me

COIL, SHU, SHL = coil_mesh("Mola"), shock_upper_mesh(), shock_lower_mesh()
BAR, SHAFT = bar_mesh("Braco", 0.02), bar_mesh("Cardan", 0.032)

def stretch(o, target):
    c = o.constraints.new("STRETCH_TO")
    c.target = target
    c.rest_length = 1.0
    c.volume = "NO_VOLUME"
    c.keep_axis = "PLANE_X"

def track(o, target):
    c = o.constraints.new("DAMPED_TRACK")
    c.target = target
    c.track_axis = "TRACK_Y"

def add_shock(tag, up_pos, axle, low_local):
    up = empty("MNT_UP_" + tag, up_pos, BODY, "Rig", 0.04, "CUBE")
    lo = empty("MNT_LO_" + tag, low_local, axle, "Rig", 0.04, "CUBE")
    box("Suporte_" + tag, (up_pos[0], up_pos[1], up_pos[2] + 0.02), (0.07, 0.07, 0.09), MAT["metal"], CH, BODY, 0.008)
    s = new_obj("Mola_" + tag, COIL, SUS, None, up); stretch(s, lo)
    a = new_obj("Amort_Corpo_" + tag, SHU, SUS, None, up); track(a, lo)
    b = new_obj("Amort_Haste_" + tag, SHL, SUS, None, lo); track(b, up)

def add_bar(tag, mesh, body_pos, axle, low_local):
    up = empty("LNK_UP_" + tag, body_pos, BODY, "Rig", 0.03, "CUBE")
    lo = empty("LNK_LO_" + tag, low_local, axle, "Rig", 0.03, "CUBE")
    o = new_obj(tag, mesh, SUS, None, up); stretch(o, lo)

for ax, ysign in (("F", -1), ("R", 1)):
    yw = ysign * WY
    for sx, sname in ((1, "E"), (-1, "D")):
        for j, dy in enumerate((-0.14, 0.14)):
            add_shock("%s%s%d" % (ax, sname, j), (sx * 0.44, yw + dy, 0.985), AXLE[ax], (sx * 0.58, dy, 0.06))
        add_bar("Braco_Inf_%s%s" % (ax, sname), BAR, (sx * 0.34, ysign * 0.18, 0.84), AXLE[ax], (sx * 0.30, 0, -0.08))
        add_bar("Braco_Sup_%s%s" % (ax, sname), BAR, (sx * 0.30, ysign * 0.33, 0.95), AXLE[ax], (sx * 0.05, 0, 0.17))
    add_bar("Cardan_%s" % ax, SHAFT, (0, ysign * 0.21, 0.86), AXLE[ax], (0, -ysign * 0.20, 0.03))

# --------------------------------------------------------------- carroceria
B = "Carroceria"
XI = BW - TC          # face interna dos paineis laterais

# nucleo escuro (o "miolo" da caixa): perfil lateral completo com os recortes das rodas
core = ([(yF + TC, zFB), (yF + TC, zH), (y_cr, zH), (y_cr, z_floor), (yRr - TC, z_floor), (yRr - TC, zRB)]
        + list(reversed(ARCH_R)) + list(reversed(ARCH_F)))
side_profile("Casco_Nucleo", core, -XI, XI, MAT["card_dark"], B, BODY, 0)

for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    xa, xb = sx * XI, sx * BW
    # painel dianteiro (lateral do capo), ate a costura da porta
    yq = yDf - SEAM
    pts = ([(yF + TC, zH), (yq, zH), (yq, z_at(ARCH_F, yq))]
           + list(reversed([p for p in ARCH_F if p[0] < yq - 1e-4])) + [(yF + TC, zFB)])
    side_profile("Lateral_Diant_%s" % n, pts, xa, xb, C, B, BODY, 0.004, cut=True)
    # porta (cantos de baixo chanfrados pelos arcos)
    pts = ([(yDf, zB), (yDr, zB), (yDr, z_at(ARCH_R, yDr))]
           + [p for p in reversed(ARCH_R) if p[0] < yDr - 1e-4]
           + [p for p in reversed(ARCH_F) if p[0] > yDf + 1e-4] + [(yDf, z_at(ARCH_F, yDf))])
    side_profile("Porta_%s" % n, pts, xa, xb + sx * 0.003, C, B, BODY, 0.004, cut=True)
    # painel traseiro (lateral da cacamba)
    yq = yDr + SEAM
    pts = ([(yq, z_at(ARCH_R, yq)), (yq, zBed), (yRr - TC, zBed), (yRr - TC, zRB)]
           + [p for p in reversed(ARCH_R) if p[0] > yq + 1e-4])
    side_profile("Lateral_Tras_%s" % n, pts, xa, xb, C, B, BODY, 0.004, cut=True)

# frente (dobrada, sem corte aparente nos cantos; corte so na borda de baixo)
poly("Frente", [(-BW, zFB), (BW, zFB), (BW, zH), (-BW, zH)], (0, yF + TC, 0), (1, 0, 0), (0, 0, 1), TC, C, B, BODY, 0.006,
     cut=True, cut_if=lambda f: f.normal.z < -0.5)
# tampa do capo (uma folha por cima; a borda cortada aparece na frente e nos lados)
LID = 0.014
poly("Capo", [(-BW - 0.004, yF - 0.008), (BW + 0.004, yF - 0.008), (BW + 0.004, y_cw + 0.02), (-BW - 0.004, y_cw + 0.02)],
     (0, 0, zH), (1, 0, 0), (0, 1, 0), LID, C, B, BODY, 0.003, cut=True)
for sx in (1, -1):
    box2("Capo_Vinco_%s" % ("E" if sx > 0 else "D"), (sx * 0.55 * BW - 0.003, yF + 0.02, zH + LID - 0.001),
         (sx * 0.55 * BW + 0.003, y_cw - 0.01, zH + LID + 0.0012), MAT["card_dark"], B, BODY, 0)
# folha da cintura (por baixo da cabine, cobre o topo das portas)
poly("Cintura", [(-BW - 0.003, y_cw + 0.02), (BW + 0.003, y_cw + 0.02), (BW + 0.003, yDr), (-BW - 0.003, yDr)],
     (0, 0, zB), (1, 0, 0), (0, 1, 0), 0.012, C, B, BODY, 0.003, cut=True)
# cacamba
box2("Cacamba_Piso", (-XI, y_cr, z_floor), (XI, yRr - TC, z_floor + 0.012), C, B, BODY, 0)
poly("Cacamba_Tampa", [(-BW, zRB), (BW, zRB), (BW, zBed), (-BW, zBed)], (0, yRr, 0), (1, 0, 0), (0, 0, 1), TC, C, B, BODY, 0.006,
     cut=True, cut_if=lambda f: f.normal.z > 0.5)

# ------------------------------------------------------------------ cabine
def cabp(sx, front, top):
    return Vector(((cr if top else cb) * sx,
                   (y_rf if front else y_rr) if top else (y_cw if front else y_cr),
                   z_ct if top else zB + 0.012))

# bloco escuro (os "vidros" de papel preto)
bm = bmesh.new()
V8 = {(sx, fr, tp): bm.verts.new(cabp(sx, fr, tp)) for sx in (1, -1) for fr in (True, False) for tp in (True, False)}
def cface(*keys):
    bm.faces.new([V8[k] for k in keys])
cface((1, True, False), (-1, True, False), (-1, True, True), (1, True, True))          # para-brisa
cface((1, False, False), (1, False, True), (-1, False, True), (-1, False, False))      # traseira
cface((1, True, False), (1, True, True), (1, False, True), (1, False, False))          # esquerda
cface((-1, True, False), (-1, False, False), (-1, False, True), (-1, True, True))      # direita
cface((1, True, True), (-1, True, True), (-1, False, True), (1, False, True))          # topo
cface((1, True, False), (1, False, False), (-1, False, False), (-1, True, False))      # base
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm_obj(bm, "Cabine_Vidros", "Vidros", MAT["glass"], BODY)

PT = 0.016      # espessura das colunas de papelao sobre o vidro
Q_FRONT = (cabp(-1, True, False), cabp(1, True, False), cabp(1, True, True), cabp(-1, True, True))
Q_REAR = (cabp(1, False, False), cabp(-1, False, False), cabp(-1, False, True), cabp(1, False, True))
ab, at = REF["apillar_b"], REF["apillar_t"]
sa, sc = REF["sidepillar_a"], REF["sidepillar_c"]
OUT_F = (0, -1, 0.4)
slab3d("Coluna_A_Frente_D", [quad_pt(Q_FRONT, s, t) for s, t in ((0, 0), (ab, 0), (at, 1), (0, 1))], PT, C, OUT_F, B, BODY, 0.004, cut=True)
slab3d("Coluna_A_Frente_E", [quad_pt(Q_FRONT, s, t) for s, t in ((1 - ab, 0), (1, 0), (1, 1), (1 - at, 1))], PT, C, OUT_F, B, BODY, 0.004, cut=True)
for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    Q = (cabp(sx, True, False), cabp(sx, False, False), cabp(sx, False, True), cabp(sx, True, True))
    OUT = (sx, 0, 0.3)
    slab3d("Coluna_A_Lado_%s" % n, [quad_pt(Q, s, t) for s, t in ((0, 0), (sa, 0), (sa * 0.95, 1), (0, 1))], PT, C, OUT, B, BODY, 0.004, cut=True)
    slab3d("Coluna_C_Lado_%s" % n, [quad_pt(Q, s, t) for s, t in ((1 - sc, 0), (1, 0), (1, 1), (1 - sc * 1.05, 1))], PT, C, OUT, B, BODY, 0.004, cut=True)
    # soleira fina e divisorias da janela
    slab3d("Janela_Soleira_%s" % n, [quad_pt(Q, s, t) for s, t in ((sa, 0), (1 - sc, 0), (1 - sc, 0.05), (sa, 0.05))], PT * 0.6, C, OUT, B, BODY, 0.002)
    for j, s0 in enumerate((0.60, 0.74)):
        slab3d("Janela_Divisoria_%s%d" % (n, j), [quad_pt(Q, s, t) for s, t in ((s0, 0.05), (s0 + 0.012, 0.05), (s0 + 0.012, 1), (s0, 1))],
               0.004, MAT["brow"], OUT, "Vidros", BODY)
# parede traseira da cabine com vigia
slab3d("Cabine_Traseira", [quad_pt(Q_REAR, s, t) for s, t in ((0, 0), (1, 0), (1, 1), (0, 1))], PT, C, (0, 1, 0.2), B, BODY, 0.004)
slab3d("Janela_Traseira", [quad_pt(Q_REAR, s, t) for s, t in ((0.16, 0.22), (0.84, 0.22), (0.82, 0.84), (0.18, 0.84))], 0.004,
       MAT["glass"], (0, 1, 0.2), "Vidros", BODY, 0.0, False, PT + 0.001)

# teto: laje com viseira na frente + aba fina por baixo (a borda cortada aparece no pe da laje)
RT = RM("roof_t")
ov_f, ov_s, ov_r = RM("roof_visor"), 0.03 * WR, 0.03 * WR
roof_prof = [(y_rf - ov_f, z_ct), (y_rf - ov_f, z_ct + RT * 0.50), (y_rf + 0.14 * WR, z_roof),
             (y_rr + ov_r - 0.03 * WR, z_roof), (y_rr + ov_r, z_ct + RT * 0.6), (y_rr + ov_r, z_ct)]
side_profile("Teto", roof_prof, -(cr + ov_s), cr + ov_s, C, B, BODY, 0.018)
poly("Teto_Aba", [(-(cr + ov_s + 0.008), y_rf - ov_f - 0.008), (cr + ov_s + 0.008, y_rf - ov_f - 0.008),
                  (cr + ov_s + 0.008, y_rr + ov_r + 0.008), (-(cr + ov_s + 0.008), y_rr + ov_r + 0.008)],
     (0, 0, z_ct - 0.006), (1, 0, 0), (0, 1, 0), 0.016, C, B, BODY, 0.002, cut=True)

# plano do para-brisa (para os olhos)
WS_O = Vector((0, y_cw, zB + 0.012))
WS_V = Vector((0, y_rf - y_cw, z_ct - zB - 0.012))
WS_L = WS_V.length
WS_V.normalize()
WS_U = Vector((1, 0, 0))
WS_N = WS_U.cross(WS_V)

def eye_shape(cx, cy, rx, ry, line, vmin, n=48):
    """elipse cortada por cima pela linha da sobrancelha (line(u) -> v maximo) e por baixo por vmin"""
    pts = []
    for i in range(n):
        t = 2 * PI * i / n
        x, y = cx + rx * math.cos(t), cy + ry * math.sin(t)
        y = max(vmin, min(y, line(x)))
        if not pts or (Vector((x, y)) - Vector(pts[-1])).length > 1e-4:
            pts.append((x, y))
    return pts

for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    # sobrancelha: desce de fora (alto) para o nariz (baixo)
    u_in, v_in, u_out, v_out = 0.05 * WR, 0.20 * WS_L, 0.74 * WR, 0.84 * WS_L
    def brow(u):
        return v_in + (abs(u) - u_in) * (v_out - v_in) / (u_out - u_in)
    eo = WS_O + WS_N * 0.0015
    white = eye_shape(sx * 0.42 * WR, 0.34 * WS_L, 0.36 * WR, 0.44 * WS_L, brow, 0.012)
    poly("Olho_Branco_%s" % n, white, eo, WS_U, WS_V, 0.004, MAT["white"], "Decals", BODY)
    iris = eye_shape(sx * 0.33 * WR, 0.30 * WS_L, 0.115 * WR, 0.115 * WR, lambda u: brow(u) - 0.004, 0.012, 28)
    poly("Olho_Iris_%s" % n, iris, eo + WS_N * 0.0042, WS_U, WS_V, 0.0025, MAT["brow"], "Decals", BODY)
    pup = eye_shape(sx * 0.32 * WR, 0.30 * WS_L, 0.062 * WR, 0.062 * WR, lambda u: brow(u) - 0.006, 0.012, 22)
    poly("Olho_Pupila_%s" % n, pup, eo + WS_N * 0.0068, WS_U, WS_V, 0.0015, MAT["ink"], "Decals", BODY)
    # barra da sobrancelha (papel cinza escuro)
    bt = 0.10 * WS_L
    d = Vector((u_out - u_in, v_out - v_in)).normalized()
    nb = Vector((-d.y, d.x))
    p0, p1 = Vector((u_in - 0.03 * WR, v_in - 0.03 * WS_L)), Vector((u_out + 0.05 * WR, v_out + 0.045 * WS_L))
    quad = [p0, p1, p1 + nb * bt, p0 + nb * bt]
    quad = [(sx * q.x, min(q.y, WS_L - 0.004)) for q in quad]
    if sx < 0:
        quad.reverse()
    poly("Sobrancelha_%s" % n, quad, eo + WS_N * 0.0042, WS_U, WS_V, 0.003, MAT["brow"], "Decals", BODY)

# faixas vermelhas (capo dobra sobre a frente; teto desce pela viseira)
SW = REF["stripe_hw"] * BW
ribbon("Faixa_Capo", [(yF - 0.0085, zH - 0.13 * WR), (yF - 0.0085, zH + LID + 0.0005), (y_cw + 0.02, zH + LID + 0.0005)],
       -SW, SW, 0.0035, MAT["red"], "Decals", BODY)
ribbon("Faixa_Teto", [(y_rf - ov_f - 0.0005, z_ct + 0.012), (y_rf - ov_f - 0.0005, z_ct + RT * 0.50),
                      (y_rf + 0.14 * WR, z_roof + 0.0005), (y_rr + ov_r - 0.03 * WR, z_roof + 0.0005)],
       -SW, SW, 0.0035, MAT["red"], "Decals", BODY)

# portas: coroa, macaneta
for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    U, V = (0, sx, 0), (0, 0, 1)
    X = sx * (BW + 0.003)
    cw = RM("crown_door_w") / 1.35
    crown("Coroa_Porta_%s" % n, (X + sx * 0.0005, RM("crown_door_y"), RM("crown_door_z")), U, V, cw, MAT["red"], 0.004, "Decals", BODY)
    box2("Macaneta_%s" % n, (X, 0.33 * WR, zB - 0.145 * WR), (X + sx * 0.014, 0.53 * WR, zB - 0.095 * WR), MAT["tape"], B, BODY, 0.006)
    cyl("Fechadura_%s" % n, (X, 0.36 * WR, zDB + 0.18 * WR), (X + sx * 0.004, 0.36 * WR, zDB + 0.18 * WR), 0.012, MAT["ink"], B, BODY, 12, False)

# frente: grade, farois
FH = zH - zFB
gz = zFB + FH * 0.60
ghw, gh = REF["grille_hw"] * BW, REF["grille_h"] * WR
YFf = yF          # plano da frente
box2("Grade_Fundo", (-ghw, YFf - 0.004, gz - gh / 2), (ghw, YFf + 0.002, gz + gh / 2), MAT["ink"], B, BODY, 0)
fr = 0.030
for nm, lo, hi in (("Cima", (-ghw - fr, gz + gh / 2), (ghw + fr, gz + gh / 2 + fr)), ("Baixo", (-ghw - fr, gz - gh / 2 - fr), (ghw + fr, gz - gh / 2)),
                   ("E", (ghw, gz - gh / 2), (ghw + fr, gz + gh / 2)), ("D", (-ghw - fr, gz - gh / 2), (-ghw, gz + gh / 2))):
    box2("Grade_Moldura_%s" % nm, (lo[0], YFf - 0.014, lo[1]), (hi[0], YFf + 0.002, hi[1]), C, B, BODY, 0.004)
poly("Grade_Barra", [(-ghw, gz - gh * 0.13), (ghw, gz - gh * 0.13), (ghw, gz + gh * 0.13), (-ghw, gz + gh * 0.13)],
     (0, YFf - 0.004, 0), (1, 0, 0), (0, 0, 1), 0.012, C, B, BODY, 0.002, cut=True)
hx, hr, hz = REF["headlight_x"] * BW, REF["headlight_r"] * WR, zFB + FH * 0.52
for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    cyl("Farol_Aro_%s" % n, (sx * hx, YFf + 0.002, hz), (sx * hx, YFf - 0.010, hz), hr * 1.13, MAT["lamp_ring"], B, BODY, 36)
    cyl("Farol_Lente_%s" % n, (sx * hx, YFf - 0.004, hz), (sx * hx, YFf - 0.016, hz), hr, MAT["lamp"], B, BODY, 36, True, hr * 0.93)

# boca: parede de tras escura, mandibula em U, dentes brancos de baixo, presas de fita em cima
mhw, zMB = REF["mouth_hw"] * BW, RM("z_mouth_bot")
MH = zFB - zMB
MD = RM("mouth_depth")
ZS = zMB + 0.55 * MH
def jaw_curve(hw, drop, n=20):
    """meia elipse de baixo, da direita (+x) para a esquerda"""
    return [(hw * math.cos(PI * i / n), ZS - drop * math.sin(PI * i / n)) for i in range(n + 1)]
FU, FV = (1, 0, 0), (0, 0, 1)     # normal -Y
outer = [(-mhw, zFB + 0.01), (mhw, zFB + 0.01)] + jaw_curve(mhw, 0.55 * MH)
poly("Boca_Fundo", outer, (0, yF + TC, 0), FU, FV, TC, C, B, BODY, 0.004)
jb = 0.17 * MH                      # espessura da mandibula
cav = [(-mhw + jb, zFB - 0.004), (mhw - jb, zFB - 0.004)] + jaw_curve(mhw - jb, 0.55 * MH - jb)
poly("Boca_Cavidade", cav, (0, yF - 0.001, 0), FU, FV, 0.002, MAT["ink"], "Decals", BODY)
jaw = ([(mhw, zFB - 0.02)] + jaw_curve(mhw, 0.55 * MH) + [(-mhw, zFB - 0.02), (-mhw + jb, zFB - 0.02)]
       + list(reversed(jaw_curve(mhw - jb, 0.55 * MH - jb))) + [(mhw - jb, zFB - 0.02)])
poly("Boca_Mandibula", jaw, (0, yF, 0), FU, FV, MD, C, B, BODY, 0.006)
def jaw_in(x):
    hw, dr = mhw - jb, 0.55 * MH - jb
    q = max(-1.0, min(1.0, x / hw))
    return ZS - dr * math.sqrt(1 - q * q)
bm = bmesh.new()
tw = (mhw - jb) * 0.185
for i, (fx, hf) in enumerate(((-0.74, 0.30), (-0.38, 0.44), (0.0, 0.48), (0.38, 0.44), (0.74, 0.30))):
    x = fx * (mhw - jb)
    base = min(jaw_in(x - tw), jaw_in(x + tw)) - 0.03
    poly_bm(bm, [(x - tw, base), (x + tw, base), (x + tw * 0.06, jaw_in(x) + hf * MH), (x - tw * 0.06, jaw_in(x) + hf * MH)],
            (0, yF - MD * 0.62, 0), FU, FV, 0.012)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm_obj(bm, "Dentes", "Decals", MAT["white"], BODY)
bm = bmesh.new()
for fx in (-0.42, 0.40):
    x = fx * mhw
    poly_bm(bm, [(x - 0.10 * mhw, zFB + 0.03), (x + 0.12 * mhw, zFB + 0.035), (x + 0.10 * mhw, zFB - 0.06 * MH), (x + 0.02 * mhw, zFB - 0.30 * MH),
                 (x - 0.08 * mhw, zFB - 0.08 * MH)], (0, yF - MD * 0.5, 0), FU, FV, 0.004)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm_obj(bm, "Presas", "Decals", MAT["white"], BODY)

# traseira: lanternas, remendo de fita, para-choque
TU, TV = (-1, 0, 0), (0, 0, 1)      # normal +Y
RHt = zBed - zRB
for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    cx, cz = sx * 0.70 * BW, zBed - 0.32 * RHt
    cwid, chei = 0.37 * BW, 0.44 * RHt
    box2("Lanterna_Moldura_%s" % n, (cx - cwid / 2, yRr - 0.002, cz - chei / 2), (cx + cwid / 2, yRr + 0.012, cz + chei / 2), MAT["tail"], B, BODY, 0.006)
    for j, dx in enumerate((-0.24, 0.24)):
        box2("Lanterna_%s%d" % (n, j), (cx + (dx - 0.19) * cwid, yRr + 0.010, cz - chei * 0.34), (cx + (dx + 0.19) * cwid, yRr + 0.018, cz + chei * 0.34),
             MAT["tail_in"], B, BODY, 0.005)
box2("Parachoque_Traseiro", (-0.46 * BW, yRr - 0.02, zRB - 0.20 * WR), (0.46 * BW, yRr + 0.035, zRB + 0.02), C, B, BODY, 0.010)

# ------------------------------------------------------------- para-lamas
FW, FTILT = RM("fender_w"), math.radians(REF["fender_tilt"])
FT = TC * 0.8
def fender_band(name, arch, sx):
    """tira de papelao que nasce na borda do arco e avanca para fora, caindo um pouco sobre o pneu"""
    npt = len(arch)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    X3 = Vector((sx, 0, 0))
    rings, s_len = [], [0.0]
    for i, (y, z) in enumerate(arch):
        if i:
            s_len.append(s_len[-1] + (Vector(arch[i]) - Vector(arch[i - 1])).length)
        a, b = Vector(arch[max(i - 1, 0)]), Vector(arch[min(i + 1, npt - 1)])
        t = (b - a).normalized()
        N3 = Vector((0, -t.y, t.x))                       # para fora do poco (para cima no trecho plano)
        out_dir = X3 * math.cos(FTILT) - N3 * math.sin(FTILT)
        up_dir = N3 * math.cos(FTILT) + X3 * math.sin(FTILT)
        rb = Vector((sx * (BW - 0.006), y, z))
        ob = rb + out_dir * (FW + 0.006)
        rings.append([bm.verts.new(p) for p in (rb, ob, ob + up_dir * FT, rb + up_dir * FT)])
    for i in range(npt - 1):
        A, Bq = rings[i], rings[i + 1]
        for q in range(4):
            f = bm.faces.new((A[q], A[(q + 1) % 4], Bq[(q + 1) % 4], Bq[q]))
            if q == 1:                                     # borda de fora: papelao cortado
                f.material_index = 1
                for lp in f.loops:
                    k = i if lp.vert in A else i + 1
                    lp[uvl].uv = (s_len[k] / PITCH, 0.0 if lp.vert in (A[1], Bq[1]) else 1.0)
    for ring, cap in ((rings[0], bm.faces.new(rings[0])), (rings[-1], bm.faces.new(list(reversed(rings[-1]))))):
        cap.material_index = 1
        for lp in cap.loops:
            idx = ring.index(lp.vert)
            lp[uvl].uv = ((0.0 if idx in (0, 3) else FW / PITCH), (0.0 if idx in (0, 1) else 1.0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = bm_obj(bm, name, "Paralamas", [C, MAT["corte"]], BODY)
    add_bevel(o, 0.003, 2)
    return o

for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    # as tiras param um pouco antes do pe da porta (nao passam da borda de baixo)
    fa = ARCH_F[:-1] + [tuple(Vector(ARCH_F[-2]).lerp(Vector(ARCH_F[-1]), 0.86))]
    ra = [tuple(Vector(ARCH_R[1]).lerp(Vector(ARCH_R[0]), 0.86))] + ARCH_R[1:]
    fender_band("Paralama_Diant_%s" % n, fa, sx)
    fender_band("Paralama_Tras_%s" % n, ra, sx)

# ---------------------------------------------------------------- aerofolio
wy0, wy1, wz0, wz1 = RM("wing_y0"), RM("wing_y1"), RM("wing_z0"), RM("wing_z1")
whw = REF["wing_hw"] * BW
WT = 0.035
WD = Vector((0, wy1 - wy0, wz1 - wz0))
WLEN = WD.length
WD.normalize()
WN = Vector((1, 0, 0)).cross(WD)                      # normal de cima da asa
poly("Aerofolio_Asa", [(-whw, 0), (whw, 0), (whw, WLEN), (-whw, WLEN)], (0, wy0, wz0), (1, 0, 0), WD, WT, C, B, BODY, 0.005, cut=True)
def wing_pt(f, h):
    """ponto no perfil lateral da asa: f ao longo da corda (0..1), h acima (m) da face de baixo"""
    return (wy0 + WD.y * WLEN * f - WD.z * h, wz0 + WD.z * WLEN * f + WD.y * h)
for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    ep = [wing_pt(-0.04, -0.07), wing_pt(-0.02, WT + 0.02), wing_pt(1.03, WT + 0.13), wing_pt(1.06, -0.02), wing_pt(0.80, -0.20), wing_pt(0.25, -0.14)]
    side_profile("Aerofolio_Lateral_%s" % n, ep, sx * whw, sx * (whw + 0.03), C, B, BODY, 0.004, cut=True)
    lx = sx * 0.50 * BW
    lb0, lb1 = yRr - 0.62 * WR, yRr - 0.30 * WR
    leg = [(lb0, z_floor), (lb1, z_floor), wing_pt(0.72, 0.004), wing_pt(0.44, 0.004)]
    side_profile("Aerofolio_Haste_%s" % n, leg, lx - 0.03, lx + 0.03, C, B, BODY, 0.004, cut=True)
crown("Coroa_Aerofolio", Vector((0, wy0, wz0)) + WD * (WLEN * 0.50) + WN * (WT + 0.002), (1, 0, 0), WD, 0.62 * whw, MAT["ink"], 0.004, "Decals", BODY)

# ------------------------------------------------------------------ bandeira
FLAG_P = Vector((-0.74 * BW, y_cr + 0.10, 0.0))
ZFT = RM("flag_top")
cyl("Bandeira_Haste", (FLAG_P.x, FLAG_P.y, z_floor), (FLAG_P.x, FLAG_P.y, ZFT), 0.013, MAT["metal"], B, BODY, 12)
cyl("Bandeira_Base", (FLAG_P.x, FLAG_P.y, z_floor), (FLAG_P.x, FLAG_P.y, z_floor + 0.06), 0.035, C, B, BODY, 16)
cyl("Bandeira_Ponta", (FLAG_P.x, FLAG_P.y, ZFT), (FLAG_P.x, FLAG_P.y, ZFT + 0.04), 0.02, MAT["metal"], B, BODY, 12, True, 0.004)
FL_L, FL_H = 0.36, 0.27
FLAG_M = Matrix(((0, 0, -1, FLAG_P.x), (1, 0, 0, FLAG_P.y + 0.012), (0, -1, 0, ZFT - 0.02), (0, 0, 0, 1)))
def flag_part(name, bm, mat):
    o = bm_obj(bm, name, B, mat, BODY)
    o.matrix_basis = FLAG_M
    vg = o.vertex_groups.new(name="onda")
    for v in o.data.vertices:
        vg.add([v.index], max(0.0, min(1.0, v.co.x / FL_L)) ** 1.3, "REPLACE")
    w = o.modifiers.new("Onda", "WAVE")
    w.use_x, w.use_y, w.use_cyclic = True, False, True
    w.height, w.width, w.narrowness, w.speed = 0.035, 0.22, 1.2, 0.045
    w.vertex_group = "onda"
    return o
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=28, y_segments=16, size=0.5,
                      matrix=Matrix.Translation((FL_L / 2, FL_H / 2, 0)) @ Matrix.Diagonal((FL_L, FL_H, 1, 1)))
fo = flag_part("Bandeira", bm, MAT["flag"])
for p in fo.data.polygons: p.use_smooth = True
sol = fo.modifiers.new("Espessura", "SOLIDIFY"); sol.thickness = 0.004; sol.offset = 0
for side, dz in (("A", 0.0035), ("B", -0.0035)):
    bm = bmesh.new()
    w = 0.19
    O = (FL_L / 2, FL_H / 2, dz)
    poly_bm(bm, crown_pts(w, flip=True), O, (1, 0, 0), (0, 1, 0), 0)
    for (tx, ty) in ((0.60, 0.72), (0.0, 0.86), (-0.60, 0.72)):
        poly_bm(bm, circle_pts(tx * w, -(ty - 0.40) * w, 0.075 * w, 12), O, (1, 0, 0), (0, 1, 0), 0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=2, use_grid_fill=True)
    flag_part("Bandeira_Coroa_" + side, bm, MAT["flagw"])

# ---------------------------------------------------------- fitas adesivas
def tape(name, c, u, v, L, W, ang=0.0):
    c, u, v = Vector(c), Vector(u).normalized(), Vector(v).normalized()
    ca, sa_ = math.cos(ang), math.sin(ang)
    uu, vv = u * ca + v * sa_, -u * sa_ + v * ca
    hl, hw, k = L / 2, W / 2, 5
    pts = [(-hl, -hw), (hl, -hw)]
    for i in range(1, k):
        pts.append((hl + (0.010 if i % 2 else -0.006), -hw + 2 * hw * i / k))
    pts += [(hl, hw), (-hl, hw)]
    for i in range(1, k):
        pts.append((-hl + (-0.010 if i % 2 else 0.006), hw - 2 * hw * i / k))
    return poly(name, pts, c, uu, vv, 0.0035, MAT["tape"], "Fitas", BODY)

def tape_wrap(name, e, n1, n2, along, L1, L2, W):
    """fita dobrada sobre uma aresta: L1 na face de normal n1, L2 na face de normal n2"""
    e, n1, n2, al = Vector(e), Vector(n1).normalized(), Vector(n2).normalized(), Vector(along).normalized()
    for i, (na, nb, Lx) in enumerate(((n1, n2, L1), (n2, n1, L2))):
        u, v = nb.copy(), al.copy()
        if u.cross(v).dot(na) < 0:
            v = -v
        tape("%s_%d" % (name, i), e - nb * (Lx / 2 - 0.008) + na * 0.0015, u, v, Lx, W)

def band_tape(name, arch, sx, y_c, w_tape, up_len):
    """fita que desce pelo painel lateral e dobra por cima da tira do para-lama (trecho plano em y_c)"""
    z = z_at(arch, y_c)
    X3, N3, T3 = Vector((sx, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))
    tape(name + "_a", (sx * (BW + 0.002), y_c, z + up_len / 2 + FT), (0, sx, 0), (0, 0, 1), up_len, w_tape, PI / 2)
    out_dir = X3 * math.cos(FTILT) - N3 * math.sin(FTILT)
    up_dir = N3 * math.cos(FTILT) + X3 * math.sin(FTILT)
    cpt = Vector((sx * BW, y_c, z)) + out_dir * (FW * 0.44) + up_dir * (FT + 0.002)
    v = T3 if out_dir.cross(T3).dot(up_dir) > 0 else -T3
    tape(name + "_b", cpt, out_dir, v, FW * 0.86, w_tape * 0.97)

def x_tape(name, c, sx, L, W, a=0.62):
    tape(name + "_1", c, (0, sx, 0), (0, 0, 1), L, W, a)
    tape(name + "_2", Vector(c) + Vector((sx * 0.004, 0, 0)), (0, sx, 0), (0, 0, 1), L, W, -a + 0.2)

UP, FRN, BKN = (0, 0, 1), (0, -1, 0), (0, 1, 0)
zTop = zH + LID
# cantos da frente do capo (dobram para a frente)
tape_wrap("Fita_Capo_Frente_E", (0.66 * BW, yF - 0.008, zTop), UP, FRN, (1, 0, 0), 0.17, 0.11, 0.16)
tape_wrap("Fita_Capo_Frente_D", (-0.64 * BW, yF - 0.008, zTop), UP, FRN, (1, 0, 0), 0.14, 0.13, 0.15)
for sx in (1, -1):
    n = "E" if sx > 0 else "D"
    SD = (sx, 0, 0)
    yfc = (RM("fa_foot") + RM("fa_corner_r") + RM("fa_flat1")) / 2 - 0.02 * sx
    # fita larga: topo do capo -> lateral -> para-lama dianteiro
    tape_wrap("Fita_Capo_Lado_%s" % n, (sx * (BW + 0.004), yfc, zTop), UP, SD, (0, 1, 0), 0.20, 0.06, 0.35 * WR)
    band_tape("Fita_Paralama_Diant_%s" % n, ARCH_F, sx, yfc, 0.35 * WR, zH - zAF - 0.03)
    # fita sobre o para-lama traseiro
    yrc = (RM("ra_flat0") + RM("ra_flat1")) / 2 - 0.05 * WR
    band_tape("Fita_Paralama_Tras_%s" % n, ARCH_R, sx, yrc, 0.31 * WR, 0.24 * WR)
    # fitas em X onde os arcos encontram a porta
    x_tape("Fita_X_Tras_%s" % n, (sx * (BW + 0.005), yDr + 0.06 * WR, zAR - 0.12 * WR), sx, 0.46 * WR, 0.14 * WR)
    x_tape("Fita_X_Diant_%s" % n, (sx * (BW + 0.005), yDf - 0.10 * WR, zAF - 0.14 * WR), sx, 0.40 * WR, 0.13 * WR, 0.75)
    # fita no capo junto ao para-brisa
    tape("Fita_Capo_Cowl_%s" % n, (sx * 0.72 * BW, y_cw - 0.16 * WR, zTop + 0.001), (1, 0, 0), (0, 1, 0), 0.34 * WR, 0.15 * WR, 0.12 * sx)
    # juntas do aerofolio
    tape("Fita_Aerofolio_%s" % n, Vector((sx * 0.72 * whw, wy0, wz0)) + WD * (WLEN * 0.22) + WN * (WT + 0.001), (1, 0, 0), WD, 0.13, 0.07, 0.3 * sx)
# traseira: remendo grande, fita por cima, fita no canto, para-choque
tape("Fita_Tampa_Remendo", (0.0, yRr + 0.0015, zRB + 0.50 * RHt), TU, TV, 0.80 * BW, 0.74 * RHt, 0.02)
tape_wrap("Fita_Tampa_Topo", (0.02, yRr, zBed), BKN, UP, (1, 0, 0), 0.13, 0.03, 0.36 * BW)
tape("Fita_Tampa_Canto", (-0.62 * BW, yRr + 0.0015, zRB + 0.16 * RHt), TU, TV, 0.34 * BW, 0.20 * RHt, -0.05)
tape("Fita_Parachoque_T1", (0.26 * BW, yRr + 0.0365, zRB - 0.09 * WR), TU, TV, 0.15, 0.10, 0.04)
tape("Fita_Parachoque_T2", (-0.20 * BW, yRr + 0.0365, zRB - 0.10 * WR), TU, TV, 0.12, 0.10, -0.06)
# boca: fita grande no canto direito do carro
tape("Fita_Boca_Canto", (-(mhw - 0.07), yF - MD - 0.0015, ZS - 0.02), FU, FV, 0.50 * MH, 0.34 * MH, 1.25)

# ------------------------------------------------------------- cenario
def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)

def bump(y, y0, h, w):
    d = abs(y - y0)
    return h * math.cos(PI * d / (2 * w)) ** 2 if d < w else 0.0

def ground(x, y):
    if DRIVE:
        return 0.0                       # pista plana para dirigir
    wl = smoothstep(-0.35, 0.35, x)      # +X = lado esquerdo do carro
    wr = 1.0 - wl
    g = bump(y, -8.0, 0.22, 1.0) + bump(y, -10.2, 0.13, 0.7)
    g += wl * bump(y, -15.0, 0.20, 0.75) + wr * bump(y, -16.6, 0.10, 0.6)
    g += wr * bump(y, -20.5, 0.20, 0.75) + wl * bump(y, -22.0, 0.10, 0.6)
    if -33.0 < y < -26.0:
        env = math.sin(PI * (y + 33.0) / 7.0)
        g += env * 0.07 * (wl * (0.5 + 0.5 * math.sin(2 * PI * y / 1.5)) + wr * (0.5 + 0.5 * math.sin(2 * PI * y / 1.5 + PI)))
    g += bump(y, -38.5, 0.26, 1.2)
    return g

bm = bmesh.new()
NXg, Y0g, Y1g, DYg = 40, 8.0, -62.0, 0.07
NYg = int((Y0g - Y1g) / DYg)
GX = [-300.0, -40.0, -8.0] + [-3.2 + 6.4 * i / NXg for i in range(NXg + 1)] + [8.0, 40.0, 300.0]
NXg = len(GX) - 1
rows = [[bm.verts.new((gx, 300.0, 0.0)) for gx in GX]]
for j in range(NYg + 1):
    y = Y0g - j * DYg
    rows.append([bm.verts.new((gx, y, ground(gx, y))) for gx in GX])
rows.append([bm.verts.new((gx, -360.0, 0.0)) for gx in GX])
for j in range(len(rows) - 1):
    for i in range(NXg):
        bm.faces.new((rows[j][i], rows[j + 1][i], rows[j + 1][i + 1], rows[j][i + 1]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
gr = bm_obj(bm, "Pista", "Cenario", MAT["ground"], None, smooth=True)

def mat_grid(name):
    """chao quadriculado com linhas a cada 2 m e 10 m, para dar nocao de velocidade"""
    m, nt, bsdf = new_mat(name, (0.07, 0.045, 0.15))
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    def line(axis, step, w):
        fr_ = fmath(nt, "FRACT", fmath(nt, "DIVIDE", axis, step))
        return fmath(nt, "LESS_THAN", fmath(nt, "ABSOLUTE", fmath(nt, "SUBTRACT", fr_, 0.5)), w)
    mask = fmath(nt, "MAXIMUM", fmath(nt, "MAXIMUM", line(sep.outputs[0], 2.0, 0.012), line(sep.outputs[1], 2.0, 0.012)),
                 fmath(nt, "MAXIMUM", line(sep.outputs[0], 10.0, 0.008), line(sep.outputs[1], 10.0, 0.008)))
    chk = nt.nodes.new("ShaderNodeTexChecker")
    set_in(chk, "Scale", 0.25)
    chk.inputs["Color1"].default_value = (0.050, 0.028, 0.105, 1)
    chk.inputs["Color2"].default_value = (0.078, 0.046, 0.155, 1)
    nt.links.new(tc.outputs["Object"], chk.inputs["Vector"])
    col = mix_rgb(nt, "MIX", mask, chk.outputs["Color"], (0.42, 0.32, 0.78))
    nt.links.new(col, bsdf.inputs["Base Color"])
    set_in(bsdf, "Roughness", 0.7)
    return m
if DRIVE:
    gr.data.materials[0] = mat_grid("Chao_Quadriculado")

# ---------------------------------------------- simulacao da suspensao
FPS, NF, SUB = 24, 312, 24
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, NF
T_END = NF / FPS
VMAX, T_ACC, T_BRK = 4.4, 2.0, 1.5

def speed(t):
    if t < 0.4: return 0.0
    if t < 0.4 + T_ACC: return VMAX * smoothstep(0, 1, (t - 0.4) / T_ACC)
    if t > T_END - 0.6: return 0.0
    if t > T_END - 0.6 - T_BRK: return VMAX * smoothstep(0, 1, (T_END - 0.6 - t) / T_BRK)
    return VMAX

OFFS = [(-0.42 + 0.84 * i / 16) for i in range(17)]
def wheel_z(x, yworld):
    """centro da roda encostando o pneu no chao"""
    return max(ground(x, yworld + o) + math.sqrt(WR * WR - o * o) for o in OFFS)

K, CD, MASS, I_TH, I_PH, HCG = 30.0, 2.3, 1.0, 0.75, 0.30, 2.2
XS = 0.60
BUMP_STOP, DROOP = 0.10, -0.14
keys = list(CORNERS.keys())
z = vz = th = vth = ph = vph = 0.0
dist = 0.0
dt = 1.0 / (FPS * SUB)
prev_w = {k: WR for k in keys}
try:
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
except Exception:
    pass
stats = {"comp": (0, 0), "roll": (0, 0), "pitch": (0, 0)}
for f in range(1, NF + 1):
    for s in range(SUB):
        t = (f - 1) / FPS + s * dt
        v = speed(t)
        acc = (speed(t + dt) - v) / dt
        dist += v * dt
        Fz = Tth = Tph = 0.0
        cur = {}
        for k in keys:
            x, y = CORNERS[k]
            wz = wheel_z(x, y - dist)
            cur[k] = wz
            vw = (wz - prev_w[k]) / dt
            xs = XS if x > 0 else -XS
            comp = (wz - WR) - (z + y * th - xs * ph)
            dcomp = vw - (vz + y * vth - xs * vph)
            F = K * comp + CD * dcomp
            if comp > BUMP_STOP: F += 900.0 * (comp - BUMP_STOP) + 6.0 * max(dcomp, 0)
            if comp < DROOP: F += 900.0 * (comp - DROOP)
            Fz += F; Tth += F * y; Tph += F * (-xs)
        prev_w = cur
        Tth += -MASS * acc * HCG
        vz += Fz / MASS * dt; z += vz * dt
        vth += Tth / I_TH * dt; th += vth * dt
        vph += Tph / I_PH * dt; ph += vph * dt
    ROOT.location = (0, -dist, 0)
    ROOT.keyframe_insert("location", index=1, frame=f)
    BODY.location = (0, 0, z)
    BODY.rotation_euler = (th, ph, 0)
    BODY.keyframe_insert("location", index=2, frame=f)
    BODY.keyframe_insert("rotation_euler", frame=f)
    for k in keys:
        x, y = CORNERS[k]
        WC[k].location = (x, y, cur[k])
        WC[k].keyframe_insert("location", index=2, frame=f)
        SPIN[k].rotation_euler = (dist / WR, 0, 0)
        SPIN[k].keyframe_insert("rotation_euler", index=0, frame=f)
        xs = XS if x > 0 else -XS
        comp = (cur[k] - WR) - (z + y * th - xs * ph)
        if comp > stats["comp"][0]: stats["comp"] = (comp, f)
    if abs(ph) > stats["roll"][0]: stats["roll"] = (abs(ph), f)
    if abs(th) > stats["pitch"][0]: stats["pitch"] = (abs(th), f)
print("SIM distancia=%.2f comp_max=%.3f@%d roll_max=%.2fdeg@%d pitch_max=%.2fdeg@%d" % (
    dist, stats["comp"][0], stats["comp"][1], math.degrees(stats["roll"][0]), stats["roll"][1],
    math.degrees(stats["pitch"][0]), stats["pitch"][1]))
scene["frame_compressao"] = stats["comp"][1]
scene["frame_rolagem"] = stats["roll"][1]
scene["wr"] = WR
scene["wheelbase"] = 2 * WY
if DRIVE:
    # sem animacao: o carro fica parado na origem esperando o controle
    for o in [ROOT, BODY] + list(WC.values()) + list(SPIN.values()):
        o.animation_data_clear()
    ROOT.location = (0, 0, 0)
    BODY.location = (0, 0, 0)
    BODY.rotation_euler = (0, 0, 0)
    for k in keys:
        WC[k].location = (CORNERS[k][0], CORNERS[k][1], WR)
        SPIN[k].rotation_euler = (0, 0, 0)
    scene.frame_end = 1
    scene["auto_dirigir"] = 1

# ------------------------------------------------------------ luz e camera
world = bpy.data.worlds.new("Mundo")
try:
    world.use_nodes = True
except Exception:
    pass
scene.world = world
wn = world.node_tree
wn.nodes.clear()
wo = wn.nodes.new("ShaderNodeOutputWorld")
bg = wn.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (0.030, 0.012, 0.060, 1)
bg.inputs[1].default_value = 1.0
wn.links.new(bg.outputs[0], wo.inputs[0])

TARGET = empty("ALVO_CAMERA", (0, -0.05, 1.22), ROOT, "Rig", 0.1)
def look(o, target=TARGET):
    c = o.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"

def light(name, loc, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.size, ld.color = energy, size, color
    o = new_obj(name, ld, "Luzes", None, ROOT)
    o.location = loc
    look(o)
    return o
if DRIVE:
    # luz fixa no mundo (o carro anda e gira por baixo dela)
    sd = bpy.data.lights.new("Sol", "SUN")
    sd.energy, sd.angle, sd.color = 3.2, math.radians(4), (1.0, 0.95, 0.88)
    so = new_obj("Sol", sd, "Luzes")
    so.rotation_euler = (math.radians(52), 0, math.radians(35))
    s2 = bpy.data.lights.new("Sol_Contra", "SUN")
    s2.energy, s2.color = 1.1, (0.70, 0.50, 1.0)
    so2 = new_obj("Sol_Contra", s2, "Luzes")
    so2.rotation_euler = (math.radians(60), 0, math.radians(215))
    bg.inputs[0].default_value = (0.10, 0.07, 0.19, 1)
else:
    light("Luz_Principal", (4.5, -5.0, 6.0), 1000, 4.0, (1.0, 0.95, 0.88))
    light("Luz_Preenchimento", (-5.5, -4.0, 2.5), 260, 5.0, (0.75, 0.70, 1.0))
    light("Luz_Contra", (-3.5, 5.5, 4.5), 1300, 3.0, (0.70, 0.45, 1.0))
    light("Luz_Baixa", (2.5, -3.0, 0.35), 70, 2.0, (1.0, 0.85, 0.7))
for sx in (1, -1):   # facho dos farois
    ld = bpy.data.lights.new("Farol_Luz", "SPOT")
    ld.energy, ld.spot_size, ld.color, ld.shadow_soft_size = 200, math.radians(70), (1.0, 0.78, 0.4), 0.05
    o = new_obj("Farol_Luz_%s" % ("E" if sx > 0 else "D"), ld, "Luzes", None, BODY)
    o.location = (sx * hx, yF - 0.12, hz)
    o.rotation_euler = (math.radians(80), 0, 0)

def camera(name, loc, lens=50, target=TARGET):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    o = new_obj(name, cd, "Cameras", None, ROOT)
    o.location = loc
    look(o, target)
    return o
CAMS = {
    "hero": camera("CAM_Hero", (3.30, -4.20, 2.75), 42),
    "frente": camera("CAM_Frente", (0, -11.0, 1.75), 75),
    "costas": camera("CAM_Costas", (0, 11.0, 1.75), 75),
    "esquerda": camera("CAM_Lado_Esquerdo", (16.0, 0, 1.50), 110),
    "direita": camera("CAM_Lado_Direito", (-16.0, 0, 1.50), 110),
    "tras34": camera("CAM_Tras_34", (-4.6, 5.4, 2.7), 50),
}
T_SUS = empty("ALVO_SUSPENSAO", (0.45, -0.85, 0.80), ROOT, "Rig", 0.1)
CAMS["suspensao"] = camera("CAM_Suspensao", (0.1, -3.9, 0.42), 40, T_SUS)
scene.camera = CAMS["hero"]
if DRIVE:
    # camera de perseguicao: solta no mundo, o script de direcao a leva atras do carro
    cd = bpy.data.cameras.new("CAM_Dirigir")
    cd.lens = 32
    cd.clip_end = 2000
    camd = new_obj("CAM_Dirigir", cd, "Cameras")
    camd.location = (0, 7.5, 3.2)
    look(camd)
    scene.camera = camd
    src = open(os.path.join(HERE, "dirigir_wasd.py"), encoding="utf-8").read()
    tx = bpy.data.texts.new("dirigir_wasd.py")
    tx.write(src)
    tx.use_module = True

# ------------------------------------------------------------------ render
scene.render.engine = "CYCLES"
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices: d.use = True
                scene.cycles.device = "GPU"
                print("GPU:", dev)
                break
        except Exception:
            continue
except Exception as e:
    print("sem GPU", e)

txt = bpy.data.texts.new("LEIA-ME")
txt.write("""01 - MONSTER CAIXA (v2)
Frente = -Y | lado esquerdo do carro = +X

RIG DA SUSPENSAO
  ROOT ............ move o carro inteiro
  BODY_CTRL ....... carroceria + chassi (sobe/desce, inclina)
  WHEEL_CTRL_xx ... mova em Z: a roda sobe/desce, o eixo rigido inclina,
                    molas esticam/comprimem e amortecedores telescopam
  WHEEL_SPIN_xx ... giro da roda (rotacao X)

A animacao (frames 1-312) foi calculada por uma simulacao massa-mola-amortecedor
passando por lombadas. Para posar na mao, apague os keyframes dos controles.
Cameras: CAM_Hero, CAM_Frente, CAM_Costas, CAM_Lado_*, CAM_Tras_34, CAM_Suspensao.

As proporcoes (cabine, para-lamas, bitola, entre-eixos) estao no dicionario REF
do script build_monster_caixa.py, em multiplos do raio do pneu.
""")

if DRIVE:
    # tempo real na viewport: EEVEE
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            break
        except Exception:
            continue
    txt.write("""
DIRIGIR (este arquivo): abra o Blender com scripts automaticos ligados (dirigir.bat) ou,
na aba Scripting, rode o texto dirigir_wasd.py. Depois: painel N > Monster Caixa > Dirigir.
  W / S ........ acelera / freia e da re
  A / D ........ vira
  Espaco ....... freio de mao
  R ............ volta ao inicio
  Esc .......... sai do modo de direcao
""")
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SALVO", BLEND, "objetos:", len(bpy.data.objects))
