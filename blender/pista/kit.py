# -*- coding: utf-8 -*-
"""
Kit da pista de blocos - biblioteca comum (medidas, materiais e geometria).

Toda a geometria e pensada nas coordenadas DO JOGO (three.js):
    x = esquerda, y = cima, z = frente.
A conversao para o Blender (x, -z, y) acontece num unico lugar: Malha.junta().
Assim o .glb exportado (Y para cima) cai no jogo exatamente como foi escrito aqui.
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

# ----------------------------------------------------------------- medidas
P = 0.6            # passo entre pinos (1 "pino" = 0,6 m no mundo do jogo)
BH = 0.72          # altura de um bloco
PH = 0.24          # altura de uma placa (1/3 de bloco)
PINO_R, PINO_H = 0.19, 0.15
NIVEL = 0.30       # altura do asfalto acima do chao
FOLGA = 0.008      # folga lateral entre blocos vizinhos (deixa a junta aparecer)

HERE = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(HERE))
SAIDA = os.path.join(RAIZ, "assets", "pista")

# jogo -> blender
GB = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))

CORES = [
    ("Vermelho", "#D81E1E"), ("Laranja", "#FF7A14"), ("Amarelo", "#FFC21A"), ("Verde", "#2FB32A"),
    ("Azul", "#1F58E0"), ("Azul_Claro", "#3FB4F0"), ("Roxo", "#7C3AED"), ("Rosa", "#FF6FA8"),
    ("Branco", "#F2F2F2"), ("Cinza_Claro", "#B9BBC2"), ("Cinza", "#787A84"), ("Preto", "#2A2A30"),
]
HEX = dict(CORES)


def T(x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z))


def RY(a):
    """giro em torno de Y, igual ao rotation.y do three.js: +z local vira (sen a, 0, cos a)"""
    return Matrix.Rotation(a, 4, "Y")


def RX(a):
    return Matrix.Rotation(a, 4, "X")


def RZ(a):
    return Matrix.Rotation(a, 4, "Z")


def quadro(C, N, U, Tg):
    """matriz (jogo) cujo x local = N (esquerda), y = U (cima), z = Tg (frente), origem em C"""
    M = Matrix.Identity(4)
    for i in range(3):
        M[i][0], M[i][1], M[i][2], M[i][3] = N[i], U[i], Tg[i], C[i]
    return M


def lin(h):
    """#RRGGBB (sRGB) -> rgb linear"""
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def mat(nome, cor, rug=0.45, metal=0.0, emis=None, forca=0.0, alfa=1.0):
    """material Principled simples (vai direto para o glTF)"""
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(b.outputs[0], out.inputs[0])
    rgb = lin(cor) if isinstance(cor, str) else tuple(cor)
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Metallic"].default_value = metal
    if emis:
        b.inputs["Emission Color"].default_value = (*lin(emis), 1.0)
        b.inputs["Emission Strength"].default_value = forca
    if alfa < 1.0:
        b.inputs["Alpha"].default_value = alfa
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    m.diffuse_color = (*rgb, alfa)
    m.roughness = rug
    m.metallic = metal
    return m


def plastico(cor):
    """plastico brilhante de bloco de montar, numa das 12 cores"""
    return mat("MAT_Plastico_" + cor, HEX[cor], rug=0.30)


# -------------------------------------------------------------- colecoes
def col(nome, pai=None):
    c = bpy.data.collections.get(nome)
    if c is None:
        c = bpy.data.collections.new(nome)
        (pai or bpy.context.scene.collection).children.link(c)
    return c


def limpa(c):
    """apaga os objetos de uma colecao (e as malhas que ficarem sem uso)"""
    for o in list(c.all_objects):
        me = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)


# ------------------------------------------------- primitivas (coords do jogo)
def bm_caixa(c0, c1, r=0.03, seg=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    s = [c1[i] - c0[i] for i in range(3)]
    M = Matrix.Translation([(c0[i] + c1[i]) / 2 for i in range(3)]) @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    if r > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(r, 0.45 * min(abs(v) for v in s)), segments=seg,
                        profile=0.5, affect="EDGES")
    return bm


def bm_torno(perfil, seg=16, ang0=0.0):
    """solido de revolucao em torno de Y. perfil = [(raio, y)], de baixo para cima pelo lado de fora"""
    bm = bmesh.new()
    aneis = []
    for r, y in perfil:
        if r < 1e-6:
            aneis.append([bm.verts.new((0.0, y, 0.0))])
        else:
            aneis.append([bm.verts.new((r * math.cos(ang0 + 2 * math.pi * j / seg), y,
                                        r * math.sin(ang0 + 2 * math.pi * j / seg))) for j in range(seg)])
    for a, b in zip(aneis, aneis[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for j in range(seg):
            k = (j + 1) % seg
            if len(a) == 1:
                bm.faces.new([a[0], b[j], b[k]])
            elif len(b) == 1:
                bm.faces.new([a[j], b[0], a[k]])
            else:
                bm.faces.new([a[j], b[j], b[k], a[k]])
    return bm


def bm_prisma(poly, a, b, f, r=0.0, seg=2):
    """poligono 2D [(u, v)] extrudado de w=a ate w=b; f(u, v, w) -> (x, y, z) do jogo"""
    bm = bmesh.new()
    va = [bm.verts.new(f(u, v, a)) for u, v in poly]
    vb = [bm.verts.new(f(u, v, b)) for u, v in poly]
    n = len(poly)
    bm.faces.new(va)
    bm.faces.new(vb[::-1])
    for i in range(n):
        bm.faces.new([va[i], vb[i], vb[(i + 1) % n], va[(i + 1) % n]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if r > 0:
        bm.normal_update()
        vivas = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(25)]
        bmesh.ops.bevel(bm, geom=vivas, offset=r, segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
    return bm


def perfil_ret(d0, d1, h0, h1, r=0.03):
    """retangulo de quinas arredondadas no plano (d, h), 3 pontos por quina"""
    r = min(r, 0.45 * (d1 - d0), 0.45 * (h1 - h0))
    pts = []
    for cx, cy, a0 in ((d1 - r, h0 + r, -90), (d1 - r, h1 - r, 0), (d0 + r, h1 - r, 90), (d0 + r, h0 + r, 180)):
        for i in range(3):
            a = math.radians(a0 + 45 * i)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def contorno(tipo, w, h, rc=0.15, n=6):
    """contorno 2D fechado (sentido anti-horario), centrado na origem.
    tipo 'ret' = retangulo arredondado; 'arco' = topo em meio circulo; 'circ' = circulo (w = diametro)"""
    pts = []
    if tipo == "circ":
        k = max(16, n * 4)
        return [(w / 2 * math.cos(2 * math.pi * i / k), w / 2 * math.sin(2 * math.pi * i / k)) for i in range(k)]
    rc = min(rc, w / 2 - 1e-3, h / 2 - 1e-3)

    def quina(cx, cy, a0):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + rc * math.cos(a), cy + rc * math.sin(a)))

    quina(w / 2 - rc, -h / 2 + rc, -90)
    if tipo == "arco":
        r = w / 2
        k = 4 * n
        for i in range(k + 1):
            a = math.pi * i / k
            pts.append((r * math.cos(a), h / 2 - r + r * math.sin(a)))
    else:
        quina(w / 2 - rc, h / 2 - rc, 0)
        quina(-w / 2 + rc, h / 2 - rc, 90)
    quina(-w / 2 + rc, -h / 2 + rc, 180)
    return pts


def bm_varre(quadros, secao, mat_fn, tampas=True, fechado=True, laco=False):
    """
    Varre uma secao ao longo de um caminho.
    quadros: [(C, N, U)] em coords do jogo;  secao(k) -> [(d, h)] (d = esquerda, h = cima),
    listada da esquerda para a direita por cima (e de volta por baixo, se fechado);
    mat_fn(j, k) -> indice do material do trecho j entre as estacoes k e k+1.
    """
    bm = bmesh.new()
    grade = []
    for k, (C, N, U) in enumerate(quadros):
        grade.append([bm.verts.new(C + N * d + U * h) for d, h in secao(k)])
    if laco:                      # caminho fechado: o fim emenda no comeco
        grade.append(grade[0])
        tampas = False
    m = len(grade[0])
    for k in range(len(grade) - 1):
        for j in range(m if fechado else m - 1):
            j2 = (j + 1) % m
            f = bm.faces.new([grade[k][j], grade[k][j2], grade[k + 1][j2], grade[k + 1][j]])
            f.material_index = mat_fn(j, k)
    if tampas and fechado:
        for vs in (grade[0][::-1], grade[-1]):
            f = bm.faces.new(vs)
            f.material_index = mat_fn(-1, 0)
    return bm


# ----------------------------------------------------------------- Malha
class Malha:
    """junta varias primitivas (cada uma com seu material) num unico objeto"""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []
        self._i = {}
        # normal de sombreamento imposta por vertice (zero = calcular pela area, como no resto)
        self.ln = self.bm.verts.layers.float_vector.new("nfix")

    def mi(self, m):
        if m.name not in self._i:
            self._i[m.name] = len(self.mats)
            self.mats.append(m)
        return self._i[m.name]

    def junta(self, tmp, mats, M=None, recalc=True):
        if recalc:
            bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces[:])
        X = GB @ M if M is not None else GB
        espelha = X.to_3x3().determinant() < 0
        vm = {v: self.bm.verts.new(X @ v.co) for v in tmp.verts}
        idx = [self.mi(m) for m in mats]
        for f in tmp.faces:
            vs = [vm[v] for v in f.verts]
            try:
                nf = self.bm.faces.new(vs[::-1] if espelha else vs)
            except ValueError:
                continue
            nf.material_index = idx[min(f.material_index, len(idx) - 1)]
        tmp.free()

    # ---- primitivas
    def caixa(self, c0, c1, m, r=0.03, seg=2, M=None):
        self.junta(bm_caixa(c0, c1, r, seg), [m], M)

    def torno(self, perfil, m, seg=16, M=None, ang0=0.0):
        self.junta(bm_torno(perfil, seg, ang0), [m], M)

    def prisma(self, poly, a, b, f, m, r=0.0, M=None, seg=2):
        self.junta(bm_prisma(poly, a, b, f, r, seg), [m], M, recalc=False)

    def varre(self, quadros, secao, mats, mat_fn, tampas=True, fechado=True, laco=False, M=None):
        self.junta(bm_varre(quadros, secao, mat_fn, tampas, fechado, laco), mats, M,
                   recalc=(tampas and fechado) or laco)

    def moldura(self, contorno2d, larg, prof, m, M=None, r=0.03, s0=0.0):
        """varre um perfil arredondado (larg no plano x prof para fora) ao longo de um contorno 2D fechado"""
        n = len(contorno2d)
        quadros = []
        for i in range(n):
            p0 = Vector((*contorno2d[i - 1], 0.0))
            p1 = Vector((*contorno2d[i], 0.0))
            p2 = Vector((*contorno2d[(i + 1) % n], 0.0))
            t = ((p1 - p0).normalized() + (p2 - p1).normalized())
            t = t.normalized() if t.length > 1e-6 else (p2 - p1).normalized()
            nn = Vector((-t.y, t.x, 0.0))
            # corrige a largura nas quinas para o perfil nao afinar
            c = max(0.5, nn.dot(Vector((-(p2 - p1).normalized().y, (p2 - p1).normalized().x, 0.0))))
            quadros.append((p1, nn / c, Vector((0.0, 0.0, 1.0))))
        sec = perfil_ret(-larg / 2, larg / 2, s0, s0 + prof, r)
        self.varre(quadros, lambda k: sec, [m], lambda j, k: 0, laco=True, M=M)

    def esfera(self, c, r, m, seg=16, aneis=10, achata=1.0, M=None):
        perfil = [(0.0, -r * achata)]
        for i in range(1, aneis):
            a = -math.pi / 2 + math.pi * i / aneis
            perfil.append((r * math.cos(a), r * achata * math.sin(a)))
        perfil.append((0.0, r * achata))
        X = T(*c) if M is None else M @ T(*c)
        self.junta(bm_torno(perfil, seg), [m], X)

    def cilindro(self, c, r, h, m, seg=16, ch=0.02, M=None):
        """cilindro em pe, base em c, com chanfro nas duas bordas"""
        ch = min(ch, r * 0.5, h * 0.4)
        perfil = [(0.0, 0.0), (r - ch, 0.0), (r, ch), (r, h - ch), (r - ch, h), (0.0, h)]
        X = T(*c) if M is None else M @ T(*c)
        self.junta(bm_torno(perfil, seg), [m], X)

    def texto(self, txt, tam, extr, m, M=None, arq=None):
        self.junta(bm_texto(txt, tam, extr, arq), [m], M, recalc=False)

    def pano(self, w, h, nx, ny, sub, onda, mats, M=None, esp=0.025):
        self.junta(bm_pano(w, h, nx, ny, sub, onda, esp), mats, M, recalc=False)

    def pino(self, x, y, z, m, M=None, seg=16):
        c = 0.03
        perfil = [(PINO_R, -0.02), (PINO_R, PINO_H - c), (PINO_R - c, PINO_H), (0.0, PINO_H)]
        X = T(x, y, z) if M is None else M @ T(x, y, z)
        self.junta(bm_torno(perfil, seg), [m], X)

    def tijolo(self, nx, nz, m, M=None, alt=BH, pinos=True, seg=16):
        """bloco de nx pinos (em x) por nz pinos (em z); origem no centro da base"""
        hx, hz = nx * P / 2 - FOLGA, nz * P / 2 - FOLGA
        self.caixa((-hx, 0.0, -hz), (hx, alt, hz), m, r=0.035, M=M)
        if pinos:
            for i in range(nx):
                for k in range(nz):
                    self.pino((i + 0.5 - nx / 2) * P, alt, (k + 0.5 - nz / 2) * P, m, M, seg)

    def cru(self, verts, faces, m, M=None, normal=None):
        """malha crua: verts em coords do jogo, faces = tuplas de indices (anti-horario visto de fora).
        normal = um vetor (ou uma lista, um por vertice) que passa a valer como normal de sombreamento"""
        X = GB @ M if M is not None else GB
        X3 = X.to_3x3()
        vira = X3.determinant() < 0
        mi = self.mi(m)
        vs = []
        for i, p in enumerate(verts):
            v = self.bm.verts.new(X @ Vector(p))
            if normal is not None:
                n = normal[i] if isinstance(normal, list) else normal
                v[self.ln] = (X3 @ Vector(n)).normalized()
            vs.append(v)
        for f in faces:
            try:
                nf = self.bm.faces.new([vs[i] for i in (f[::-1] if vira else f)])
            except ValueError:
                continue
            nf.material_index = mi

    def folha(self, base, d, n, comp, larg, m, sombra=None, dobra=0.22, curva=0.18, w2=0.84, M=None):
        """folha pontuda com nervura central dobrada: nasce em base, cresce na direcao d, face de cima = n"""
        d = Vector(d).normalized()
        n = Vector(n)
        n = (n - d * n.dot(d)).normalized()
        s = d.cross(n)
        B = Vector(base)
        f, c = dobra * larg, curva * comp
        pt = lambda a, b, h: B + s * a + d * b + n * h
        vs = [pt(0, 0, 0), pt(0.5 * larg, 0.34 * comp, f), pt(0.5 * larg * w2, 0.68 * comp, f * 0.8 - 0.35 * c),
              pt(0, comp, -c), pt(-0.5 * larg * w2, 0.68 * comp, f * 0.8 - 0.35 * c), pt(-0.5 * larg, 0.34 * comp, f),
              pt(0, 0.3 * comp, 0), pt(0, 0.68 * comp, -0.35 * c)]
        self.cru(vs, [(0, 1, 6), (1, 2, 7, 6), (2, 3, 7), (3, 4, 7), (4, 5, 6, 7), (5, 0, 6)], m, M, sombra)

    def anexa(self, outra, M=None):
        """junta outra Malha ja pronta, movida pela matriz M (coords do jogo)"""
        X = (GB @ M @ GB.inverted()) if M is not None else Matrix.Identity(4)
        X3 = X.to_3x3()
        mapa = {}
        for v in outra.bm.verts:
            nv = self.bm.verts.new(X @ v.co)
            fx = v[outra.ln]
            if fx.length_squared > 0.25:
                nv[self.ln] = X3 @ fx
            mapa[v] = nv
        for f in outra.bm.faces:
            nf = self.bm.faces.new([mapa[v] for v in f.verts])
            nf.material_index = self.mi(outra.mats[f.material_index])
        outra.bm.free()

    # ---- objeto final
    def objeto(self, nome, colecao, vivo=38.0, pai=None):
        bm = self.bm
        lay = bm.loops.layers.color.get("Color")
        if lay is not None:                       # cor pintada so nas copas: o resto fica branco (vale o material)
            pint = getattr(self, "pintadas", set())
            for f in bm.faces:
                if f not in pint:
                    for l in f.loops:
                        l[lay] = (1.0, 1.0, 1.0, 1.0)
        bm.normal_update()
        lim = math.radians(vivo)
        coslim = math.cos(lim)
        for e in bm.edges:
            e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < lim
        area = {}
        for f in bm.faces:
            f.smooth = True
            area[f] = f.calc_area()
        # normais ponderadas pela area (o mesmo efeito do modificador Weighted Normal, ja gravado na malha):
        # as faces grandes ficam planas e so os chanfros fazem a transicao
        normais = []
        ln = self.ln
        for f in bm.faces:
            fn = f.normal
            for l in f.loops:
                fx = l.vert[ln]
                if fx.length_squared > 0.25:
                    normais.append(fx.normalized())
                    continue
                n = Vector((0.0, 0.0, 0.0))
                for g in l.vert.link_faces:
                    if g.normal.dot(fn) >= coslim:
                        n += g.normal * area[g]
                normais.append(n.normalized() if n.length > 1e-12 else fn.copy())
        me = bpy.data.meshes.new(nome)
        bm.verts.layers.float_vector.remove(ln)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(m)
        me.normals_split_custom_set(normais)
        o = bpy.data.objects.new(nome, me)
        colecao.objects.link(o)
        if pai is not None:
            o.parent = pai
        return o


def fonte(arq=None):
    """primeira fonte que existir: arq (um caminho ou uma lista deles) e depois as de reserva"""
    lista = [arq] if isinstance(arq, str) else list(arq or [])
    for f in lista + ["C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/arialbd.ttf"]:
        if os.path.exists(f):
            return bpy.data.fonts.load(f, check_existing=True)
    return None


def bm_texto(txt, tam, extr, arq=None, offset=0.0, res=4):
    """texto em malha: le da esquerda (+x) para a direita olhando de +z; centrado na origem.
    extr = 0 da uma chapa so (para pintura); offset engorda (ou afina) as letras"""
    cu = bpy.data.curves.new("TMP_Texto", "FONT")
    cu.body = txt
    cu.size = tam
    cu.extrude = extr
    cu.offset = offset
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.resolution_u = res
    f = fonte(arq)
    if f:
        cu.font = f
    ob = bpy.data.objects.new("TMP_Texto", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if extr == 0:                      # fica uma face so por lugar, virada para +z
        bm.normal_update()
        vistos, sobra = set(), []
        for fc in bm.faces:
            c = fc.calc_center_median()
            k = (round(c.x, 5), round(c.y, 5))
            if k in vistos:
                sobra.append(fc)
            else:
                vistos.add(k)
        if sobra:
            bmesh.ops.delete(bm, geom=sobra, context="FACES")
        for fc in bm.faces:
            if fc.normal.z < 0:
                fc.normal_flip()
    return bm


def bm_pano(w, h, nx, ny, sub, onda, esp=0.025):
    """
    painel fino (bandeira/faixa) de w x h no plano x-y, ondulando em z.
    material = quadriculado nx x ny (0 e 1). onda(x, y) -> deslocamento em z.
    """
    bm = bmesh.new()
    cx, cy = nx * sub, ny * sub
    grade = {}
    for lado, dz in ((0, esp / 2), (1, -esp / 2)):
        for i in range(cx + 1):
            for j in range(cy + 1):
                x, y = w * i / cx, h * j / cy
                grade[lado, i, j] = bm.verts.new((x, y, onda(x, y) + dz))
    for i in range(cx):
        for j in range(cy):
            m = ((i // sub) + (j // sub)) % 2
            f = bm.faces.new([grade[0, i, j], grade[0, i + 1, j], grade[0, i + 1, j + 1], grade[0, i, j + 1]])
            f.material_index = m
            f = bm.faces.new([grade[1, i, j + 1], grade[1, i + 1, j + 1], grade[1, i + 1, j], grade[1, i, j]])
            f.material_index = m
    borda = [(i, 0) for i in range(cx)] + [(cx, j) for j in range(cy)] + \
            [(i, cy) for i in range(cx, 0, -1)] + [(0, j) for j in range(cy, 0, -1)]
    for k, (i, j) in enumerate(borda):
        i2, j2 = borda[(k + 1) % len(borda)]
        f = bm.faces.new([grade[0, i, j], grade[1, i, j], grade[1, i2, j2], grade[0, i2, j2]])
        f.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def exporta(colecao, arquivo, extras=()):
    """exporta os objetos da colecao para assets/pista/<arquivo>, cada raiz na origem"""
    os.makedirs(SAIDA, exist_ok=True)
    objs = (list(colecao.all_objects) if hasattr(colecao, "all_objects") else list(colecao)) + list(extras)
    guarda = {o.name: (o.location.copy(), o.rotation_euler.copy()) for o in objs if o.parent is None}
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        if o.parent is None:
            o.location = (0, 0, 0)
            o.rotation_euler = (0, 0, 0)
        o.select_set(True)
    caminho = os.path.join(SAIDA, arquivo)
    bpy.ops.export_scene.gltf(filepath=caminho, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_animations=False, export_cameras=False,
                              export_lights=False, export_extras=False,
                              export_vertex_color="NAME", export_vertex_color_name="Color",
                              export_active_vertex_color_when_no_material=False,
                              # comprimido (Draco): o jogo baixa bem menos. 16 bits de posicao = erro de ~5 cm no leito inteiro
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_draco_position_quantization=16, export_draco_normal_quantization=10,
                              export_draco_texcoord_quantization=12, export_draco_color_quantization=10)
    for o in objs:
        o.select_set(False)
        if o.name in guarda:
            o.location, o.rotation_euler = guarda[o.name]
    return caminho, os.path.getsize(caminho)
