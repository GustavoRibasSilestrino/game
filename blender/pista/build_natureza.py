# -*- coding: utf-8 -*-
"""
Natureza de desenho animado (blender/pista/build_natureza.py).

Modelos no estilo "toon" da folha de referencia: cores vivas e saturadas, formas fofas e arredondadas
(nada de low-poly facetado). Tudo em coordenadas DO JOGO (y para cima), cada modelo montado na origem.

- arvores redondas (SM_Arvore_A..E): tronco grosso com raizes em aleta abertas no chao, 3 a 5 galhos que
  se abrem para dentro da copa; a copa e um cacho de tufos fofos (bolhas) com a borda de baixo recortada
  em cachos de folha, claro em cima e verde escuro embaixo; tufos de capim e uma pedrinha no pe;
- moitas (SM_Moita, SM_Moita_Flor com flores roxas), tufo de capim (SM_Tufo_Capim);
- pedras redondas cinza-arroxeadas com o tampo de musgo (SM_Pedra_Musgo_1..3);
- vitorias-regias boiando em y = 0 (SM_Nenufar_Flor, SM_Nenufar_Duplo);
- a cachoeira (cachoeira()): paredao de pedras empilhadas com musgo e moitas em cima (SM_Cachoeira),
  a lamina d'agua separada (SM_Cachoeira_Agua, com UV: V ao longo do fluxo, U de lado a lado; o jogo anima
  com um shader proprio) e a espuma do poco (SM_Cachoeira_Espuma).

Uso (pelo construtor principal):
    mats(mt)                      -> poe os materiais em mt["nat"]
    for nome, fn in modelos(mt):  M = Malha(); fn(M); M.objeto(nome, colecao, vivo=VIVO[nome])
    cachoeira(colecao, mt)        -> cria os 3 objetos da cachoeira e devolve os nomes
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from kit import *

UP = Vector((0.0, 1.0, 0.0))

# angulo de suavizacao (vivo) de cada modelo
VIVO = {
    "SM_Arvore_A": 75.0, "SM_Arvore_B": 75.0, "SM_Arvore_C": 75.0, "SM_Arvore_D": 75.0, "SM_Arvore_E": 75.0,
    "SM_Moita": 75.0, "SM_Moita_Flor": 75.0, "SM_Tufo_Capim": 60.0,
    "SM_Pedra_Musgo_1": 50.0, "SM_Pedra_Musgo_2": 50.0, "SM_Pedra_Musgo_3": 50.0,
    "SM_Nenufar_Flor": 60.0, "SM_Nenufar_Duplo": 60.0,
    "SM_Cachoeira": 50.0, "SM_Cachoeira_Agua": 80.0, "SM_Cachoeira_Espuma": 80.0,
}


# ----------------------------------------------------------------- materiais
def mats(mt):
    """acrescenta em mt (chave "nat") os materiais novos; pode ser chamada mais de uma vez"""
    e = lambda n, c, r=0.8: mat(n, c, rug=r)
    mt["nat"] = dict(
        # copa: claro em cima -> sombra embaixo
        copa=[e("MAT_Arvore2_Copa_Clara", "#B5D94A"), e("MAT_Arvore2_Copa", "#9CCB3B"),
              e("MAT_Arvore2_Copa_Escura", "#5E9E2E"), e("MAT_Arvore2_Copa_Sombra", "#3F7A22")],
        tronco=e("MAT_Arvore2_Tronco", "#85532F", 0.85),
        capim=[e("MAT_Capim2", "#5FAE2E"), e("MAT_Capim2_Claro", "#A8D84C")],
        flor=e("MAT_Moita_Flor_Roxa", "#8E4FD6", 0.6),
        miolo=e("MAT_Moita_Flor_Miolo", "#FFD23A", 0.6),
        pedra=[e("MAT_Pedra2_Clara", "#A39BAA", 0.9), e("MAT_Pedra2", "#8C8494", 0.9),
               e("MAT_Pedra2_Escura", "#6E6678", 0.9)],
        musgo=e("MAT_Musgo2", "#7DB83A", 0.9),
        musgo_esc=e("MAT_Musgo2_Escuro", "#5A9A2C", 0.9),
        samambaia=e("MAT_Samambaia2", "#4E9E32", 0.8),
        nenufar=[e("MAT_Nenufar2_Folha", "#4FAE3C", 0.6), e("MAT_Nenufar2_Folha_Clara", "#7CCB4E", 0.6)],
        ninfeia=[e("MAT_Nenufar2_Flor", "#FFF8FB", 0.5), e("MAT_Nenufar2_Flor_Rosa", "#F7A8CB", 0.5)],
        estame=e("MAT_Nenufar2_Estame", "#FFCF2E", 0.5),
        # copa nova: branca no material, a cor vem pintada nos vertices (degrade macio, sem faixas)
        folha=e("MAT_Arvore3_Copa", "#FFFFFF", 0.82),
        agua=mat("MAT_Cachoeira_Agua", "#6FD3FF", rug=0.1),
        espuma=mat("MAT_Cachoeira_Espuma", "#F4FBFF", rug=0.6),
    )
    return mt


# ----------------------------------------------------------------- utilidades
def bezier(p0, p1, p2, n):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    return [p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t for t in (i / (n - 1) for i in range(n))]


def _quadros(pts, cima=False):
    """estacoes (C, N, U) para varrer uma secao ao longo de pts. cima: U sempre o mais perto possivel do +y
    (para as raizes em aleta); senao o quadro e transportado sem torcer"""
    n = len(pts)
    out, Np = [], None
    for k in range(n):
        t = (pts[min(k + 1, n - 1)] - pts[max(k - 1, 0)]).normalized()
        if cima or Np is None:
            ref = UP if abs(t.dot(UP)) < 0.95 else Vector((1.0, 0.0, 0.0))
            N = ref.cross(t).normalized()
        else:
            N = (Np - t * Np.dot(t)).normalized()
        out.append((pts[k], N, t.cross(N)))
        Np = N
    return out


def galho(M, pts, raios, m, lados=7, achata=1.0, cima=False):
    """tubo afinando ao longo de pts (raio por estacao); achata > 1 = mais alto que largo (aleta)"""
    q = _quadros([Vector(p) for p in pts], cima)

    def sec(k):
        r = raios[k]
        return [(r * math.cos(2 * math.pi * j / lados), r * achata * math.sin(2 * math.pi * j / lados))
                for j in range(lados)]
    M.varre(q, sec, [m], lambda j, k: 0)


# ----------------------------------------------------------------- tufo fofo (bolha da copa)
def cor_copa(y):
    """indice da cor da copa pela altura (relativa) na bolha: claro, meio, escuro, sombra"""
    return 0 if y > 0.55 else (1 if y > 0.15 else (2 if y > -0.35 else 3))


def bm_bolha(c, r, h, rng, seg=16, dentes=True, vies=0.0):
    """bolha redonda: cupula macia e ondulada, com a borda de baixo recortada em cachos de folha (dentes) e a
    barriga um pouco para dentro. c = centro, r = raio de lado, h = meia altura (topo em c.y + h).
    A cor vai por faixas horizontais (claro no alto, sombra embaixo); onde a cor muda, a divisa sai em
    zigue-zague (pontas de folha), como o brilho desenhado das copas de desenho. vies > 0 clareia a bolha"""
    bm = bmesh.new()
    c = Vector(c)
    a0 = rng.uniform(0, 2 * math.pi)
    f1, f2, f3 = (rng.uniform(0, 2 * math.pi) for _ in range(3))

    def pto(fr, fy, i):
        az = a0 + 2 * math.pi * i / seg
        k = 1.0 + 0.07 * math.sin(3 * az + f1) * math.cos(2.0 * math.pi * fy + f2) + 0.04 * math.sin(5 * az + f3)
        return bm.verts.new((c.x + r * fr * k * math.cos(az), c.y + h * fy * (0.6 + 0.4 * k),
                             c.z + r * fr * k * math.sin(az)))
    topo = bm.verts.new((c.x + rng.uniform(-0.06, 0.06) * r, c.y + h, c.z + rng.uniform(-0.06, 0.06) * r))
    perfil = [(0.36, 0.95), (0.66, 0.81), (0.87, 0.6), (0.98, 0.32), (1.0, 0.02), (0.95, -0.26)]
    aneis = [[pto(fr, fy, i) for i in range(seg)] for fr, fy in perfil]
    D = []                                   # a borda recortada: ponta de cacho e recorte, alternados
    for i in range(seg):
        if dentes and i % 2 == 0:
            D.append(pto(0.86, -0.56 - rng.uniform(0.0, 0.08), i))
        else:
            D.append(pto(0.8, -0.42, i))
    aneis.append(D)
    aneis.append([pto(0.45, -0.52, i) for i in range(seg)])
    fys = [fy for _, fy in perfil] + [-0.5, -0.55]
    fundo = bm.verts.new((c.x, c.y - 0.46 * h, c.z))
    f = bm.faces.new
    for i in range(seg):
        j = (i + 1) % seg
        f((topo, aneis[0][j], aneis[0][i])).material_index = cor_copa(1.0 + vies)
        for k, (A, B) in enumerate(zip(aneis, aneis[1:])):
            mc, mb = cor_copa(fys[k] + vies), cor_copa(fys[k + 1] + vies)
            if mc == mb:
                f((A[i], A[j], B[j], B[i])).material_index = mc
            elif (i + k) % 2 == 0:           # divisa em zigue-zague: pontas claras descendo
                f((A[i], A[j], B[j])).material_index = mc
                f((A[i], B[j], B[i])).material_index = mb
            else:
                f((A[i], A[j], B[i])).material_index = mc
                f((A[j], B[j], B[i])).material_index = mb
        f((fundo, aneis[-1][i], aneis[-1][j])).material_index = 3
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    return bm


def bolha(M, mats_, c, r, h, rng, seg=16, vies=0.0, dentes=True):
    M.junta(bm_bolha(c, r, h, rng, seg, dentes, vies), mats_, recalc=False)


def _acerta(arvores, ori, d):
    """primeiro ponto (e normal) onde o raio ori -> d bate num dos tufos"""
    melhor = None
    for a in arvores:
        hit = a.ray_cast(ori, d)
        if hit[0] is not None and (melhor is None or hit[3] < melhor[3]):
            melhor = hit
    return melhor


# ----------------------------------------------------------------- copas fofas (nuvem de folhas)
# A copa e UMA superficie macia: a uniao de varias bolas (metaball do Blender), simplificada para poucos triangulos.
# A luz e redonda (a normal de cada vertice puxa para a normal de uma esfera em volta da copa) e a cor vem
# pintada por vertice: sombra embaixo e nas dobras entre os tufos, verde vivo no meio, amarelado no alto.
def _lin(h):
    h = h.lstrip("#")
    return Vector([(int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)])


PALETAS = {
    "verde": [_lin(c) for c in ("#4E8A2A", "#84C23A", "#B5DB4A", "#E4F27E")],
    "oliva": [_lin(c) for c in ("#5C8A2E", "#97C23F", "#C6DD52", "#EEF28C")],
    "escura": [_lin(c) for c in ("#3A7434", "#64AE44", "#97CE52", "#CFE97A")],
    "ipe": [_lin(c) for c in ("#8A2F6B", "#CF4F9A", "#F286BF", "#FFC7E3")],
}
_nmeta = [0]


def _meta_bm(bolas, res, alvo_tris, limiar=0.6):
    """uniao macia das bolas (centro, raio) -> bmesh simplificado (~alvo_tris triangulos), coords do jogo"""
    _nmeta[0] += 1
    nome = "CopaMeta%d" % _nmeta[0]                 # nome sem ponto: cada copa e uma familia de metaball so dela
    mb = bpy.data.metaballs.new(nome)
    mb.resolution = res
    mb.render_resolution = res
    mb.threshold = limiar
    for c, r in bolas:
        e = mb.elements.new(type="BALL")
        e.co = (c[0], c[1], c[2])
        e.radius = r
        e.stiffness = 2.0
    ob = bpy.data.objects.new(nome, mb)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    ob2 = bpy.data.objects.new(nome + "M", me)
    bpy.context.scene.collection.objects.link(ob2)
    if n > alvo_tris:
        d = ob2.modifiers.new("d", "DECIMATE")
        d.ratio = alvo_tris / n
        d.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me2 = bpy.data.meshes.new_from_object(ob2.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me2)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    for o in (ob, ob2):
        bpy.data.objects.remove(o, do_unlink=True)
    for m_ in (me, me2):
        bpy.data.meshes.remove(m_)
    bpy.data.metaballs.remove(mb)
    return bm


def _cores(M):
    lay = M.bm.loops.layers.color.get("Color")
    if lay is None:
        lay = M.bm.loops.layers.color.new("Color")
        M.pintadas = set()
    return lay


def fecha_cores(M):
    """o que nao e copa fica branco (a cor do material passa direto)"""
    lay = M.bm.loops.layers.color.get("Color")
    if lay is None:
        return
    for f in M.bm.faces:
        if f not in M.pintadas:
            for l in f.loops:
                l[lay] = (1.0, 1.0, 1.0, 1.0)


def junta_copa(M, bm, m, c, ry, rng, paleta="verde", redondo=0.55, luz=0.0):
    """poe a copa (bmesh em coords do jogo) na malha M com a normal arredondada e a cor pintada.
    c = centro da copa; ry = achatamento (meia altura / meia largura); luz > 0 clareia"""
    lay = _cores(M)
    pal = PALETAS[paleta]
    c = Vector(c)
    bvh = BVHTree.FromBMesh(bm)
    ys = [v.co.y for v in bm.verts]
    y0, y1 = min(ys), max(ys)
    R = max((v.co - c).length for v in bm.verts)
    G3 = GB.to_3x3()
    dirs = [Vector((math.cos(a) * 0.6, 0.8, math.sin(a) * 0.6)) for a in (0.0, 2.1, 4.2)] + \
           [Vector((math.cos(a), 0.15, math.sin(a))) for a in (1.0, 3.1, 5.2)]
    tom = rng.uniform(-0.05, 0.05)
    novos = {}
    for v in bm.verts:
        p, n = v.co, v.normal
        s = p - c
        s = Vector((s.x, s.y / max(ry, 0.3), s.z))
        s = s.normalized() if s.length > 1e-6 else Vector((0.0, 1.0, 0.0))
        nn = (n * (1.0 - redondo) + s * redondo).normalized()
        # oclusao: quantos raios (no hemisferio da normal) batem na propria copa logo ali
        oc = 0.0
        for d in dirs:
            dd = (d + n * 1.2).normalized()
            hit = bvh.ray_cast(p + n * 0.02 * R, dd, 0.55 * R)
            if hit[0] is not None:
                oc += 1.0 - hit[3] / (0.55 * R)
        oc = min(1.0, oc / 3.0)
        h = (p.y - y0) / max(y1 - y0, 1e-6)
        k = max(0.0, min(1.0, h * 1.25 + 0.25 * n.y - 0.1 + luz))
        if k < 0.5:
            cor = pal[0].lerp(pal[1], k / 0.5)
        else:
            cor = pal[1].lerp(pal[2], (k - 0.5) / 0.5)
        brilho = max(0.0, min(1.0, (n.y - 0.45) / 0.5)) * max(0.0, min(1.0, (h - 0.55) / 0.35))
        cor = cor.lerp(pal[3], 0.75 * brilho)
        cor = cor * (1.0 - 0.35 * oc) * (1.0 + tom)
        nv = M.bm.verts.new(GB @ p)
        nv[M.ln] = G3 @ nn
        novos[v] = (nv, (cor.x, cor.y, cor.z, 1.0))
    mi = M.mi(m)
    for f in bm.faces:
        vs = [novos[v] for v in f.verts]
        try:
            nf = M.bm.faces.new([a for a, _ in vs])
        except ValueError:
            continue
        nf.material_index = mi
        for l, (_, cor) in zip(nf.loops, vs):
            l[lay] = cor
        M.pintadas.add(nf)
    bm.free()


def domo(M, m, c, r, h, rng, paleta="verde", seg=9, aneis=4):
    """copa barata de longe (mata do horizonte): cupula macia e ondulada, ~60 triangulos, normal de esfera e a cor
    pintada (escuro embaixo, claro em cima). c = centro, r = raio de lado, h = altura total"""
    lay = _cores(M)
    pal = PALETAS[paleta]
    G3 = GB.to_3x3()
    c = Vector(c)
    hh = 0.55 * h
    a0 = rng.uniform(0, 2 * math.pi)
    f1, f2, f3 = (rng.uniform(0, 2 * math.pi) for _ in range(3))
    luz = rng.uniform(-0.12, 0.12)

    def vert(phi, az):
        b = 1.0 + 0.11 * math.sin(3 * az + f1) * math.sin(2 * phi + f2) + 0.06 * math.sin(5 * az + f3)
        d = Vector((math.sin(phi) * math.cos(az), math.cos(phi), math.sin(phi) * math.sin(az)))
        p = c + Vector((r * d.x * b, hh * d.y * b, r * d.z * b))
        k = max(0.0, min(1.0, 0.5 + 0.5 * math.cos(phi) + luz))
        cor = pal[0].lerp(pal[1], k / 0.5) if k < 0.5 else pal[1].lerp(pal[2], (k - 0.5) / 0.5)
        cor = cor.lerp(pal[3], 0.5 * max(0.0, (math.cos(phi) - 0.7) / 0.3))
        v = M.bm.verts.new(GB @ p)
        v[M.ln] = G3 @ Vector((d.x / r, d.y / hh, d.z / r)).normalized()
        return v, (cor.x, cor.y, cor.z, 1.0)
    topo = vert(0.0, 0.0)
    an = [[vert(math.pi * 0.62 * k / aneis, a0 + 2 * math.pi * (i + 0.5 * k) / seg) for i in range(seg)]
          for k in range(1, aneis + 1)]
    mi = M.mi(m)

    def face(vs):
        try:
            f = M.bm.faces.new([v for v, _ in vs])
        except ValueError:
            return
        f.material_index = mi
        for l, (_, cor) in zip(f.loops, vs):
            l[lay] = cor
        M.pintadas.add(f)
    for i in range(seg):
        j = (i + 1) % seg
        face((topo, an[0][j], an[0][i]))
        for A, B in zip(an, an[1:]):
            face((A[i], A[j], B[j]))
            face((A[i], B[j], B[i]))


def bolas_copa(tufos, rng, extra=1.0):
    """as bolas da metaball a partir dos tufos (centro, raio, meia altura, camada) + tufinhos na superficie"""
    bolas = []
    for c, r, h, t in tufos:
        bolas.append(((c.x, c.y, c.z), 1.32 * r))
    # tufinhos por cima de cada tufo (a borda da copa fica ondulada como cacho de folhas)
    for c, r, h, t in tufos:
        for _ in range(int(3 * extra)):
            a = rng.uniform(0, 2 * math.pi)
            el = rng.uniform(-0.1, 1.2)
            d = Vector((math.cos(a) * math.cos(el), math.sin(el), math.sin(a) * math.cos(el)))
            bolas.append(((c + d * r * 0.78).to_tuple(), r * rng.uniform(0.5, 0.68)))
    return bolas


# ----------------------------------------------------------------- capim, samambaia, flor
def tufo(M, N, rng, c=(0.0, 0.0, 0.0), alto=1.2, n=10):
    """tufo de capim: laminas pontudas que se abrem para fora"""
    c = Vector(c)
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.3, 0.3)
        r0 = rng.uniform(0.0, 0.12) * alto
        base = c + Vector((r0 * math.cos(a), -0.08 * alto, r0 * math.sin(a)))
        inc = rng.uniform(0.15, 0.6)
        d = Vector((math.cos(a) * inc, 1.0, math.sin(a) * inc)).normalized()
        comp = alto * rng.uniform(0.6, 1.05)
        m = N["capim"][1] if comp > alto * 0.85 or rng.random() < 0.3 else N["capim"][0]
        M.folha(base, d, Vector((math.cos(a), 0.0, math.sin(a))), comp, 0.17 * alto, m,
                dobra=0.25, curva=-0.22, w2=0.5)


def samambaia(M, N, rng, c, tam=1.6, n=5):
    """samambaia: folhas compridas em arco, com os foliolos em pares dos dois lados"""
    c = Vector(c)
    m = N["samambaia"]
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.35, 0.35)
        dh = Vector((math.cos(a), 0.0, math.sin(a)))
        lado = Vector((-math.sin(a), 0.0, math.cos(a)))
        L = tam * rng.uniform(0.8, 1.1)
        sobe = rng.uniform(0.7, 1.0)
        pts = [c + dh * L * t + UP * L * (sobe * t - 0.75 * t * t) for t in (k / 8 for k in range(9))]
        vs, fs = [], []
        for k in range(1, 8):
            p = pts[k]
            fwd = (pts[k + 1] - pts[k - 1]).normalized()
            w = 0.34 * L * (1.0 - k / 9.0) * (0.6 + 0.4 * math.sin(math.pi * k / 8))
            for s in (1, -1):
                b = len(vs)
                vs += [p - fwd * 0.03 * L, p + lado * s * w * 0.5 + fwd * 0.07 * L + UP * 0.03 * L,
                       p + lado * s * w + fwd * 0.12 * L, p + lado * s * w * 0.5 - fwd * 0.02 * L]
                fs.append((b, b + 1, b + 2, b + 3) if s < 0 else (b, b + 3, b + 2, b + 1))
        M.cru(vs, fs, m, normal=(0.0, 1.0, 0.0))
        galho(M, pts[:8], [0.025 * L * (1 - k / 9) + 0.01 for k in range(8)], m, lados=4)


def flor(M, N, p, nn, tam, rng):
    """florzinha de 5 petalas virada para nn, com o miolo amarelo"""
    p, nn = Vector(p), Vector(nn).normalized()
    t1 = nn.cross(UP if abs(nn.y) < 0.9 else Vector((1.0, 0.0, 0.0))).normalized()
    t2 = nn.cross(t1)
    rot = rng.uniform(0, 2 * math.pi)
    for k in range(5):
        th = rot + 2 * math.pi * k / 5
        e = t1 * math.cos(th) + t2 * math.sin(th)
        M.folha(p + nn * 0.04 + e * 0.05, (e + nn * 0.3).normalized(), nn, tam, tam * 0.85, N["flor"], sombra=nn,
                dobra=0.12, curva=0.06, w2=1.05)
    M.esfera(p + nn * 0.1, tam * 0.3, N["miolo"], seg=6, aneis=4, achata=0.7)


# ----------------------------------------------------------------- pedras
def bm_rocha(rng, sx, sy, sz, sub=3):
    """pedra redonda e gorda, com uns planos de corte suaves (cara de pedra) e o fundo achatado.
    Base perto de y = 0, topo em ~1,6 * sy"""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    ondas = [(rng.uniform(1.5, 3.2), Vector([rng.uniform(-1, 1) for _ in range(3)]).normalized(), rng.uniform(0, 6.3),
              rng.uniform(0.03, 0.07)) for _ in range(4)]
    cortes = [(Vector((rng.uniform(-1, 1), rng.uniform(-0.3, 1.0), rng.uniform(-1, 1))).normalized(),
               rng.uniform(0.80, 0.92)) for _ in range(5)]
    for v in bm.verts:
        p = Vector((v.co.x, v.co.z, -v.co.y))       # icosfera do bmesh: z = cima -> y = cima (giro, sem espelhar)
        k = 1.0
        for fr, d, fa, amp in ondas:
            k += amp * math.sin(fr * p.dot(d) + fa)
        p *= k
        for nrm, dist in cortes:                 # facetas largas e macias
            e = p.dot(nrm) - dist
            if e > 0:
                p -= nrm * e * 0.8
        if p.y < -0.55:                          # fundo achatado (assenta no chao)
            p.y = -0.55 + (p.y + 0.55) * 0.15
        v.co = Vector((p.x * sx, (p.y + 0.6) * sy, p.z * sz))
    return bm


def pedra(M, N, rng, c=(0.0, 0.0, 0.0), sx=1.0, sy=1.0, sz=1.0, rot=None, sub=3, musgo=True, lim=0.5, esp=None, cor=None):
    """pedra posta em c (base), girada em y; com tampo de musgo que escorre um pouco pela borda.
    Devolve o ponto mais alto (coords do jogo)"""
    bm = bm_rocha(rng, sx, sy, sz, sub)
    X = T(*c) @ RY(rng.uniform(0, 2 * math.pi) if rot is None else rot)
    bmesh.ops.transform(bm, matrix=X, verts=bm.verts)
    bm.normal_update()
    cor = rng.randrange(2) if cor is None else cor          # uma cor so por pedra (a luz do jogo faz o resto)
    for fc in bm.faces:
        fc.material_index = 2 if fc.normal.y < -0.7 else cor
    alto = max(bm.verts, key=lambda v: v.co.y).co.copy()
    if musgo:
        esp = esp or 0.05 * min(sx, sy, sz) + 0.02
        cap = bmesh.new()
        mapa = {}
        sel = [fc for fc in bm.faces if fc.normal.y > lim]
        for fc in sel:
            for v in fc.verts:
                if v not in mapa:
                    mapa[v] = (cap.verts.new(v.co + v.normal * esp), v.normal.copy())
            cap.faces.new([mapa[v][0] for v in fc.verts])
        for fc in cap.faces:
            fc.material_index = 0
        nor = {cv: n for cv, n in mapa.values()}
        pende = {}

        def baixo(v):                            # a saia: escorre para baixo e um pouco para fora
            if v not in pende:
                n = nor[v]
                hz = Vector((n.x, 0.0, n.z))
                hz = hz.normalized() if hz.length > 1e-4 else Vector((0.0, 0.0, 0.0))
                pende[v] = cap.verts.new(v.co + hz * esp * 0.7 - UP * esp * rng.uniform(1.6, 3.4))
            return pende[v]
        for e in [e for e in cap.edges if len(e.link_faces) == 1]:
            l = e.link_loops[0]
            a, b = l.vert, l.link_loop_next.vert
            fc = cap.faces.new((b, a, baixo(a), baixo(b)))
            fc.material_index = 1
        M.junta(cap, [N["musgo"], N["musgo_esc"]], recalc=False)
    M.junta(bm, N["pedra"], recalc=False)
    return alto


# ----------------------------------------------------------------- arvores
def arvore(M, N, rng, alto, larg, aneis, galhos, raizes, tr, seg=16, nucleo=True, pe=True, lados=10, paleta="verde",
           tris=2600, res=None):
    """
    arvore redonda de desenho.
    alto = topo da copa; larg = diametro da copa; aneis = quantos tufos por camada (de baixo para cima,
    o ultimo e a coroa); galhos = quantos galhos grossos saem da forquilha; tr = raio do tronco.
    """
    copa = N["copa"]
    m_tr = N["tronco"]
    yb = alto * 0.40                         # pontas de baixo da copa
    H = alto - yb
    rb = min(H * 0.40, larg * 0.2)           # raio de um tufo
    hb = rb * 0.82
    rx = larg / 2 - rb
    nc = len(aneis)
    y0, y1 = yb + 0.6 * hb, alto - 0.95 * hb
    tufos = []                               # (centro, raio, meia altura, camada 0..1)
    for k, n in enumerate(aneis):
        t = k / (nc - 1)
        e = rx * math.cos(t * math.pi / 2) ** 0.7
        y = y0 + t * (y1 - y0)
        a0 = rng.uniform(0, 2 * math.pi)
        for i in range(n):
            a = a0 + 2 * math.pi * i / n + (rng.uniform(-0.25, 0.25) if n > 1 else 0.0)
            ee = e * rng.uniform(0.88, 1.05) if n > 1 else rng.uniform(0.0, 0.08) * rx
            s = rng.uniform(0.88, 1.06) * (1.0 if k == 0 or k == nc - 1 else 0.94)
            c = Vector((ee * math.cos(a), y + rng.uniform(-0.12, 0.12) * hb, ee * math.sin(a)))
            tufos.append((c, rb * s, hb * s, t))
    if nucleo:                               # o miolo tapa o buraco de dentro (visto de baixo)
        tufos.append((Vector((0.0, (y0 + y1) / 2, 0.0)), rb * 1.1, hb * 1.0, 0.4))

    # tronco
    R = tr
    yf = yb * 0.62                           # a forquilha
    M.torno([(0.0, -0.4), (1.8 * R, -0.4), (1.5 * R, 0.35 * R), (1.15 * R, 1.4 * R), (1.0 * R, max(3 * R, yf * 0.45)),
             (0.95 * R, yf - 0.4 * R), (1.08 * R, yf + 0.3 * R), (0.7 * R, yf + 1.6 * R), (0.0, yf + 2.2 * R)],
            m_tr, seg=14, ang0=rng.uniform(0, 1))
    # raizes em aleta abertas no chao
    a0 = rng.uniform(0, 2 * math.pi)
    for k in range(raizes):
        a = a0 + 2 * math.pi * k / raizes + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), 0.0, math.sin(a)))
        lr = rng.uniform(0.85, 1.15)
        pts = bezier(d * 0.3 * R + UP * 2.6 * R, d * 1.5 * R + UP * 0.25 * R, d * 3.5 * R * lr - UP * 0.3, 5)
        galho(M, pts, [0.62 * R, 0.52 * R, 0.38 * R, 0.24 * R, 0.1 * R], m_tr, lados=9, achata=1.6, cima=True)
    # galhos da forquilha ate o meio dos tufos de baixo
    base = [tf for tf in tufos if tf[3] == 0.0]
    passo = len(base) / galhos
    for g in range(galhos):
        c = base[int(g * passo)][0]
        alvo = Vector((c.x * 0.8, c.y + 0.1 * hb, c.z * 0.8))
        p0 = Vector((0.0, yf - 0.6 * R, 0.0))
        p1 = Vector((alvo.x * 0.25, yf + 0.6 * (alvo.y - yf), alvo.z * 0.25))
        galho(M, bezier(p0, p1, alvo, 6), [0.62 * R, 0.55 * R, 0.47 * R, 0.4 * R, 0.33 * R, 0.25 * R], m_tr, lados=lados)
    # um galho do meio subindo ate o miolo
    galho(M, bezier((0.0, yf, 0.0), (0.2 * R, (yf + y0) / 2 + 1.0, 0.0), (0.0, (y0 + y1) / 2, 0.0), 4),
          [0.6 * R, 0.5 * R, 0.4 * R, 0.3 * R], m_tr, lados=lados)
    # a copa: uma nuvem macia so
    bolas = bolas_copa(tufos, rng)
    cy = (y0 + y1) / 2
    bm = _meta_bm(bolas, res if res else max(0.35, larg / 34.0), tris)
    junta_copa(M, bm, N["folha"], (0.0, cy, 0.0), (alto - yb) / larg, rng, paleta)
    # o pe: pedrinha e capim
    if pe:
        a = rng.uniform(0, 2 * math.pi)
        s = max(0.35, 0.75 * R)
        pedra(M, N, rng, (2.4 * R * math.cos(a), -0.1, 2.4 * R * math.sin(a)), s * 1.1, s * 0.7, s, sub=2)
        for k in range(2 if R > 0.5 else 1):
            b = a + 2.2 + k * 1.9 + rng.uniform(-0.3, 0.3)
            tufo(M, N, rng, (2.2 * R * math.cos(b), 0.0, 2.2 * R * math.sin(b)), alto=max(0.9, 0.9 * R + 0.4), n=8)


ARVORES = {
    "SM_Arvore_A": dict(alto=26.0, larg=30.0, aneis=(7, 5, 2, 1), galhos=5, raizes=6, tr=1.35, tris=3200),
    "SM_Arvore_B": dict(alto=21.0, larg=23.0, aneis=(6, 4, 2, 1), galhos=4, raizes=5, tr=1.1, tris=2800, paleta="oliva"),
    "SM_Arvore_C": dict(alto=16.0, larg=17.0, aneis=(5, 3, 1), galhos=4, raizes=5, tr=0.85, tris=2200, paleta="escura"),
    "SM_Arvore_D": dict(alto=12.0, larg=12.0, aneis=(4, 3, 1), galhos=3, raizes=4, tr=0.6, tris=1700),
    "SM_Arvore_E": dict(alto=9.0, larg=7.0, aneis=(3, 2, 1), galhos=3, raizes=3, tr=0.36, nucleo=False, lados=7,
                        tris=1300, paleta="ipe"),
}


# ----------------------------------------------------------------- moitas
def moita(M, N, rng, c=(0.0, 0.0, 0.0), esc=1.0, flores=0, seg=14):
    """moita redonda de tufos fofos (~3 de altura com esc = 1); flores = quantas flores roxas por cima"""
    c = Vector(c)
    lst = [(Vector((0.0, 1.45, 0.0)), 1.45, 1.3, 0.3)]
    a0 = rng.uniform(0, 2 * math.pi)
    for i in range(5):
        a = a0 + 2 * math.pi * i / 5 + rng.uniform(-0.25, 0.25)
        e = rng.uniform(1.15, 1.35)
        s = rng.uniform(0.9, 1.08)
        lst.append((Vector((e * math.cos(a), 0.7 * s, e * math.sin(a))), 1.1 * s, 0.95 * s, 0.0))
    lst.append((Vector((rng.uniform(-0.3, 0.3), 2.25, rng.uniform(-0.3, 0.3))), 0.95, 0.8, 1.0))
    tufos = [(c + p * esc, r * esc, h * esc, t) for p, r, h, t in lst]
    bm_m = _meta_bm(bolas_copa(tufos, rng, 0.7), max(0.12, 0.16 * esc), int(700 * min(esc, 2.0)))
    bms = [bm_m]
    pontos = []
    if flores:
        arv = [BVHTree.FromBMesh(bm) for bm in bms]
        tent = 0
        while len(pontos) < flores and tent < 200:
            tent += 1
            k = len(pontos)
            a = a0 + 2 * math.pi * k / flores * 1.0 + rng.uniform(-0.3, 0.3)
            el = rng.uniform(0.1, 0.9) if k % 3 else rng.uniform(0.9, 1.4)
            d = Vector((math.cos(a) * math.cos(el), math.sin(el), math.sin(a) * math.cos(el)))
            alvo = c + Vector((0.0, 1.4 * esc, 0.0))
            hit = _acerta(arv, alvo + d * 6.0 * esc, -d)
            if hit is not None and hit[1].y > -0.2:
                if all((hit[0] - q).length > 0.6 * esc for q, _ in pontos):
                    pontos.append((hit[0], hit[1]))
    junta_copa(M, bm_m, N["folha"], c + Vector((0.0, 1.3 * esc, 0.0)), 0.75, rng, "verde", luz=0.05)
    for p, nn in pontos:
        flor(M, N, p, nn, 0.3 * esc, rng)


# ----------------------------------------------------------------- vitoria-regia
def almofada(M, N, c, raio, rot, m=0):
    """folha redonda boiando com o corte em V, a borda levantadinha e as nervuras claras"""
    c = Vector(c)
    n, a0 = 26, 0.26
    X = T(*c) @ RY(rot)
    ang = [a0 + (2 * math.pi - 2 * a0) * i / n for i in range(n + 1)]
    vs = [(0.0, 0.04, 0.0)]
    vs += [(raio * 0.86 * math.cos(a), 0.035, raio * 0.86 * math.sin(a)) for a in ang]
    vs += [(raio * math.cos(a), 0.085, raio * math.sin(a)) for a in ang]
    fs = [(0, i + 2, i + 1) for i in range(n)]
    M.cru(vs, fs, N["nenufar"][m], M=X, normal=(0.0, 1.0, 0.0))
    fs = [(i + 1, i + 2, n + 1 + i + 2, n + 1 + i + 1) for i in range(n)]
    M.cru(vs, [f[::-1] for f in fs], N["nenufar"][1 - m], M=X)
    # beirada (espessura) por baixo da borda
    vb = [(raio * math.cos(a), 0.085, raio * math.sin(a)) for a in ang] + \
         [(raio * 0.97 * math.cos(a), -0.03, raio * 0.97 * math.sin(a)) for a in ang]
    M.cru(vb, [(i, i + 1, n + 1 + i + 1, n + 1 + i) for i in range(n)], N["nenufar"][m], M=X)
    for i in range(6):                       # nervuras
        a = a0 + (2 * math.pi - 2 * a0) * (i + 0.5) / 6
        d = Vector((math.cos(a), 0.0, math.sin(a)))
        l = Vector((-d.z, 0.0, d.x))
        p0, p1 = Vector((0.0, 0.05, 0.0)), d * raio * 0.84 + Vector((0.0, 0.045, 0.0))
        M.cru([p0 + l * 0.035, p1 + l * 0.012, p1 - l * 0.012, p0 - l * 0.035], [(0, 3, 2, 1)], N["nenufar"][1 - m], M=X,
              normal=(0.0, 1.0, 0.0))


def ninfeia(M, N, c, tam, rng):
    """flor branca de ninfeia: tres camadas de petalas (as de dentro rosadas) e os estames amarelos"""
    c = Vector(c)
    for camada, (n, comp, ab, cor) in enumerate(((10, 0.78, 0.35, 0), (8, 0.66, 0.85, 0), (7, 0.5, 1.5, 1))):
        for j in range(n):
            a = 2 * math.pi * (j + 0.5 * camada) / n + rng.uniform(-0.08, 0.08)
            d = Vector((math.cos(a), ab, math.sin(a))).normalized()
            M.folha(c + Vector((0.06 * math.cos(a), 0.06 + 0.05 * camada, 0.06 * math.sin(a))) * tam, d,
                    (-d.x, 1.0, -d.z), comp * tam, comp * 0.48 * tam, N["ninfeia"][cor],
                    sombra=(0.3 * math.cos(a), 1.0, 0.3 * math.sin(a)), dobra=0.2, curva=0.1, w2=0.8)
    for j in range(10):                      # estames
        a = 2 * math.pi * j / 10
        p0 = c + Vector((0.05 * math.cos(a), 0.15, 0.05 * math.sin(a))) * tam
        p1 = c + Vector((0.17 * math.cos(a), 0.42, 0.17 * math.sin(a))) * tam
        galho(M, [p0, p1], [0.03 * tam, 0.035 * tam], N["estame"], lados=4)
    M.esfera(c + Vector((0.0, 0.22 * tam, 0.0)), 0.13 * tam, N["estame"], seg=8, aneis=4, achata=0.7)


# ----------------------------------------------------------------- os modelos
def m_moita(M, N, rng, flores=0):
    moita(M, N, rng, flores=flores)


def m_tufo(M, N, rng):
    tufo(M, N, rng, alto=1.3, n=11)


def m_pedra_musgo(M, N, rng, var):
    if var == 0:                             # grupo grande: 3 pedras e uma samambaia
        pedra(M, N, rng, (0.0, -0.2, 0.0), 2.6, 1.9, 2.3)
        pedra(M, N, rng, (2.7, -0.2, 1.0), 1.7, 1.25, 1.6)
        pedra(M, N, rng, (-1.6, -0.2, 2.0), 1.15, 0.85, 1.1)
        samambaia(M, N, rng, (1.4, 0.0, 2.6), tam=1.7, n=5)
        tufo(M, N, rng, (-2.6, 0.0, 0.2), alto=1.0, n=8)
    elif var == 1:                           # media: duas pedras
        pedra(M, N, rng, (0.0, -0.15, 0.0), 1.7, 1.3, 1.5)
        pedra(M, N, rng, (1.7, -0.15, 0.8), 0.95, 0.75, 0.9)
        tufo(M, N, rng, (-1.2, 0.0, 1.1), alto=0.8, n=7)
    else:                                    # pequena, sozinha
        pedra(M, N, rng, (0.0, -0.1, 0.0), 1.05, 0.8, 0.95)


def m_nenufar(M, N, rng, flor_=True):
    if flor_:
        almofada(M, N, (0.0, 0.0, 0.0), 1.3, rng.uniform(0, 6.3), 0)
        almofada(M, N, (2.15, 0.0, 0.7), 0.95, rng.uniform(0, 6.3), 1)
        almofada(M, N, (-0.6, 0.0, 2.05), 0.75, rng.uniform(0, 6.3), 0)
        ninfeia(M, N, (0.15, 0.03, -0.1), 1.25, rng)
    else:
        almofada(M, N, (0.0, 0.0, 0.0), 1.2, rng.uniform(0, 6.3), 0)
        almofada(M, N, (1.75, 0.0, 0.9), 0.85, rng.uniform(0, 6.3), 1)


def modelos(mt):
    """-> lista de (nome, funcao(M)) para cada modelo, exceto a cachoeira"""
    mats(mt)
    N = mt["nat"]
    out = []
    for i, (nome, p) in enumerate(ARVORES.items()):
        out.append((nome, lambda M, p=p, s=101 + i: arvore(M, N, random.Random(s), **p)))
    out += [
        ("SM_Moita_Flor", lambda M: m_moita(M, N, random.Random(201), flores=8)),
        ("SM_Moita", lambda M: m_moita(M, N, random.Random(202))),
        ("SM_Tufo_Capim", lambda M: m_tufo(M, N, random.Random(203))),
        ("SM_Pedra_Musgo_1", lambda M: m_pedra_musgo(M, N, random.Random(301), 0)),
        ("SM_Pedra_Musgo_2", lambda M: m_pedra_musgo(M, N, random.Random(302), 1)),
        ("SM_Pedra_Musgo_3", lambda M: m_pedra_musgo(M, N, random.Random(303), 2)),
        ("SM_Nenufar_Flor", lambda M: m_nenufar(M, N, random.Random(401), True)),
        ("SM_Nenufar_Duplo", lambda M: m_nenufar(M, N, random.Random(402), False)),
    ]
    return out


# ----------------------------------------------------------------- cachoeira
L_BORDA = 21.0          # altura da borda de onde a agua cai
W_AGUA = 14.0           # largura da lamina la em cima


def _topo_paredao(x):
    """altura do alto do paredao: mais alto do lado do vao, baixando para as pontas"""
    return 29.0 - max(0.0, abs(x) - 9.0) * 0.5


def paredao(M, N, rng):
    """paredao de pedras redondas empilhadas (fiadas desencontradas, como tijolos), com o vao no meio"""
    topos = []
    for lado in (-1, 1):
        # 1) planeja as fiadas: (x, y, z, sx, sy, sz)
        fiadas = []
        y, k = -2.0, 0
        while y < 27.0:
            fila = []
            x = 10.9 + (1.6 if k % 2 else 0.0) + rng.uniform(-0.4, 0.4)
            sy = rng.uniform(3.0, 3.8)
            while x < 23.5:
                sx = rng.uniform(3.2, 4.4) if x > 13.0 else rng.uniform(3.0, 3.5)
                cx = max(x + sx * 0.8, 11.0 + 0.8 * sx * 0.5)
                yt = _topo_paredao(cx)
                syk = sy * rng.uniform(0.9, 1.1)
                if y + 1.6 * syk * 0.6 < yt:                 # ainda cabe (a ultima encolhe ate o topo)
                    syk = min(syk, (yt - y) / 1.6) if y + 1.6 * syk > yt else syk
                    syk = max(syk, 1.4)
                    fila.append([cx, y, -3.4 - k * 1.05 + rng.uniform(-0.5, 0.5), sx, syk, rng.uniform(4.4, 5.2)])
                x = cx + sx * 0.8
            if not fila:
                break
            fiadas.append(fila)
            y += 1.6 * sy * 0.76
            k += 1
        # 2) quem nao tem pedra em cima e "topo" (ganha musgo e planta)
        for k, fila in enumerate(fiadas):
            cima = fiadas[k + 1] if k + 1 < len(fiadas) else []
            for cx, y, z, sx, sy, sz in fila:
                topo = not any(abs(cx - c2[0]) < 0.6 * (sx + c2[3]) for c2 in cima)
                p = pedra(M, N, rng, (lado * cx, y, z), sx, sy, sz, musgo=topo or rng.random() < 0.35,
                          lim=0.45 if topo else 0.6)
                if topo:
                    topos.append(p)
        # fundo do alto (da volume visto de cima)
        for cx in (13.0, 19.0, 25.0):
            pedra(M, N, rng, (lado * (cx + rng.uniform(-0.8, 0.8)), _topo_paredao(cx) - 8.0, -12.0 + rng.uniform(-0.8, 0.8)),
                  rng.uniform(3.6, 4.2), 3.0, 4.2, musgo=True, sub=2)
    # o vao: pedras recuadas atras da lamina e a laje da borda
    for xc in (-4.7, 0.0, 4.7):
        y, k = -2.0, 0
        while y < L_BORDA - 5.0:
            sy = rng.uniform(2.2, 2.6)
            pedra(M, N, rng, (xc + rng.uniform(-0.4, 0.4), y, -6.2 - k * 0.15), rng.uniform(2.7, 3.1), sy, 3.6,
                  musgo=False, sub=2)
            y += 1.6 * sy * 0.8
            k += 1
        sy = (L_BORDA - 0.25 - y) / 1.6
        pedra(M, N, rng, (xc, y, -4.4), 3.0, max(1.2, sy), 3.9, musgo=False)
    for xc in (-5.0, 0.0, 5.0):              # nascente: pedras la atras, de onde a agua sai
        pedra(M, N, rng, (xc + rng.uniform(-0.5, 0.5), L_BORDA - 2.2, -12.2), rng.uniform(3.0, 3.5), 2.1, 3.6, musgo=True,
              sub=2)
    # pedras soltas no pe, dentro d'agua (dos lados do poco)
    for lado in (-1, 1):
        for x, z, s in ((10.5, 3.2, 1.7), (13.8, 4.2, 1.3), (17.5, 2.8, 1.5), (9.6, 6.0, 0.9)):
            pedra(M, N, rng, (lado * (x + rng.uniform(-0.4, 0.4)), -2.0, z + rng.uniform(-0.4, 0.4)), s * 1.3, s * 1.2,
                  s * 1.1, musgo=True)
    # plantas no alto
    for i, p in enumerate(topos):
        if i % 5 == 4:
            tufo(M, N, rng, (p.x, p.y - 0.15, p.z), alto=1.6, n=9)
            continue
        moita(M, N, rng, (p.x + rng.uniform(-0.6, 0.6), p.y - 0.5, p.z + rng.uniform(-0.6, 0.6)),
              esc=rng.uniform(1.0, 1.4), flores=4 if i % 3 == 1 else 0, seg=10)
        if i % 2 == 0:
            samambaia(M, N, rng, (p.x + rng.uniform(-2.0, 2.0), p.y - 0.6, p.z + 2.0), tam=1.8, n=4)
        else:
            tufo(M, N, rng, (p.x + rng.uniform(-2.0, 2.0), p.y - 0.4, p.z + 1.8), alto=1.3, n=8)


def lamina(M, m):
    """a lamina d'agua: entra la atras (plana), dobra na borda e cai ate y ~ 0 abrindo um pouco.
    Devolve os UV por vertice (U de lado a lado, V ao longo do fluxo: 0 la em cima, 1 embaixo)"""
    L = L_BORDA + 0.25
    R = 1.6
    z0 = -1.4
    # perfil (z, y) do meio da lamina, ao longo do fluxo
    prof = [(-10.0 + 8.6 * i / 5, L + 0.12 * (1 - i / 5)) for i in range(5)]
    for i in range(8):
        th = (math.pi / 2) * i / 7
        prof.append((z0 + R * math.sin(th), L - R + R * math.cos(th)))
    zq, yq = prof[-1]
    nf = 22
    for i in range(1, nf + 1):
        t = i / nf
        prof.append((zq + 2.4 * t ** 1.6, yq - (yq + 0.1) * t))
    # comprimento acumulado -> V
    acc = [0.0]
    for a, b in zip(prof, prof[1:]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    nu = 14
    vs, uv = [], []
    for j, (z, y) in enumerate(prof):
        cai = max(0.0, (yq - y) / yq) if j >= 13 else 0.0
        w = W_AGUA + 3.0 * cai ** 1.3
        for i in range(nu + 1):
            u = i / nu
            s = 2 * u - 1
            x = s * w / 2
            dz = 0.5 * (1 - s * s) * min(1.0, cai * 3)           # barriga para a frente na queda
            dy = 0.35 * s ** 4 if j < 5 else 0.0                    # canal: beiradas um pouco mais altas
            vs.append((x, y + dy, z + dz))
            uv.append((u, acc[j] / acc[-1]))
    fs = []
    for j in range(len(prof) - 1):
        for i in range(nu):
            a = j * (nu + 1) + i
            fs.append((a, a + nu + 1, a + nu + 2, a + 1))
    M.cru(vs, fs, m)
    return uv


def espuma(M, N, rng):
    """espuma do poco: bolhas brancas achatadas em anel em volta de onde a agua bate"""
    m = N["espuma"]
    cz = 3.4
    for i in range(18):                      # anel
        a = 2 * math.pi * i / 18 + rng.uniform(-0.1, 0.1)
        x, z = 9.2 * math.cos(a), cz + 3.6 * math.sin(a)
        if z < 1.2:                          # o lado de tras encosta nas pedras
            z = 1.2 + rng.uniform(0.0, 0.4)
        r = rng.uniform(1.1, 1.8)
        M.esfera((x, 0.05, z), r, m, seg=10, aneis=5, achata=rng.uniform(0.3, 0.42))
    for i in range(9):                       # onde a lamina bate
        x = -7.5 + 15.0 * i / 8 + rng.uniform(-0.4, 0.4)
        r = rng.uniform(1.4, 2.0)
        M.esfera((x, 0.05, cz + rng.uniform(-0.6, 0.6)), r, m, seg=10, aneis=5, achata=rng.uniform(0.38, 0.55))
    # disco de espuma rala no meio
    n = 20
    vs = [(0.0, 0.05, cz)] + [(9.0 * math.cos(2 * math.pi * i / n), 0.05, cz + 3.4 * math.sin(2 * math.pi * i / n))
                              for i in range(n)]
    M.cru(vs, [(0, (i + 1) % n + 1, i + 1) for i in range(n)], m, normal=(0.0, 1.0, 0.0))


def cachoeira(colecao, mt):
    """cria SM_Cachoeira, SM_Cachoeira_Agua e SM_Cachoeira_Espuma na colecao (na origem) e devolve os nomes.
    O pe do paredao fica em y = -2 (dentro do rio, agua em y = 0); a agua cai de frente para +z"""
    mats(mt)
    N = mt["nat"]
    rng = random.Random(77)
    M = Malha()
    paredao(M, N, rng)
    M.objeto("SM_Cachoeira", colecao, vivo=VIVO["SM_Cachoeira"])

    M = Malha()
    uv = lamina(M, N["agua"])
    o = M.objeto("SM_Cachoeira_Agua", colecao, vivo=VIVO["SM_Cachoeira_Agua"])
    me = o.data
    lay = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        lay.data[lp.index].uv = uv[lp.vertex_index]

    M = Malha()
    espuma(M, N, random.Random(78))
    M.objeto("SM_Cachoeira_Espuma", colecao, vivo=VIVO["SM_Cachoeira_Espuma"])
    return ["SM_Cachoeira", "SM_Cachoeira_Agua", "SM_Cachoeira_Espuma"]
