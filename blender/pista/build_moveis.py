# -*- coding: utf-8 -*-
"""
Moveis e brinquedos do quarto, no mesmo desenho das referencias: madeira laranja gorducha com
parafusos a mostra (cama, estante e armario) e o tapete de estradinha com os brinquedos em cima.

Cada funcao desenha a peca em coordenadas locais (y = cima, a frente da peca em +z) e recebe a
matriz X que a poe no lugar dentro do quarto. Tudo entra na mesma malha da casa (M).
"""
import math
from mathutils import Vector, Matrix
from kit import *

ESC = lambda sx, sy, sz: Matrix.Diagonal((sx, sy, sz, 1.0))


def mats():
    e = lambda n, c, r=0.7: mat("MAT_Casa_" + n, c, rug=r)
    return dict(
        mad=e("Madeira_Movel", "#C8621D", 0.5), cl=e("Madeira_Movel_Clara", "#DE7D2D", 0.5),
        esc=e("Madeira_Movel_Escura", "#9A4712", 0.55),
        roxo=mat("MAT_Tecido_Roxo", "#7B2FBE", rug=0.85), roxo_cl=mat("MAT_Tecido_Roxo_Claro", "#9247D8", rug=0.85),
        branco=mat("MAT_Tecido_Branco", "#F4EFE8", rug=0.9),
        paraf=mat("MAT_Casa_Parafuso", "#8F8F9A", rug=0.35, metal=0.8),
        ferro=mat("MAT_Casa_Ferro", "#2B2932", rug=0.4, metal=0.5),
        luz=mat("MAT_Casa_Lanterna", "#FFE08A", rug=0.2, emis="#FFB938", forca=4.5),
        ouro=mat("MAT_Casa_Ouro", "#F0B93A", rug=0.25, metal=1.0),
        papelao=e("Papelao", "#D9A86C", 0.8), papelao_esc=e("Papelao_Escuro", "#B98548", 0.8),
        vaso=e("Vaso", "#D9703A", 0.6), folha=[e("Folha", "#4BA332", 0.8), e("Folha_Clara", "#6CC041", 0.8)],
        tap=e("Tapete_Roxo", "#7A2FB5", 0.95), tap_bege=e("Tapete_Bege", "#EBC790", 0.95),
        tap_rua=e("Tapete_Estrada", "#7D62B4", 0.95), tap_verde=e("Tapete_Verde", "#6FA83C", 0.95),
        tap_estrela=e("Tapete_Estrela", "#F5B92E", 0.95), tap_branco=e("Tapete_Branco", "#F6F1E6", 0.95),
        urso=mat("MAT_Tecido_Urso", "#A9622B", rug=0.95), urso_cl=mat("MAT_Tecido_Urso_Claro", "#E3B079", rug=0.95),
        creme=e("Brinquedo_Creme", "#F3DCA8", 0.6), vidro=e("Brinquedo_Vidro", "#22364F", 0.25),
        cor={c: plastico(c) for c, _ in CORES},
    )


# ----------------------------------------------------------------- utilidades
def toro(M, R, r, y, m, X, seg=24, n=10):
    """argola deitada: raio R, grossura r, centro na altura y"""
    perfil = [(R + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    M.torno(perfil, m, seg=seg, M=X)


def chapa(M, pts, m, fora, X):
    """poligono chato (pode ser concavo) virado para "fora" """
    n = Vector((0.0, 0.0, 0.0))
    for a, b in zip(pts, pts[1:] + pts[:1]):
        a, b = Vector(a), Vector(b)
        n += a.cross(b)
    if n.dot(Vector(fora)) < 0:
        pts = pts[::-1]
    M.cru(pts, [tuple(range(len(pts)))], m, M=X, normal=tuple(fora))


def parafuso(M, mm, X, r=0.024):
    """cabeca de parafuso: o eixo y local aponta para fora da madeira"""
    M.cilindro((0.0, -0.004, 0.0), r, 0.016, mm["paraf"], seg=10, ch=0.006, M=X)


PARA_Z = RX(math.pi / 2)                    # y local -> +z
PARA_X = lambda s: RZ(-s * math.pi / 2)     # y local -> +x (s = 1) ou -x (s = -1)


# ----------------------------------------------------------------- cama
def cama(M, mm, X, W=1.12, L=2.12):
    """cama de solteiro: cabeceira em arco (em z = 0), pes mais baixos, colchao, coberta roxa e travesseiro"""
    hw = W / 2
    mad, cl, esc = mm["mad"], mm["cl"], mm["esc"]
    for s in (-1, 1):
        M.caixa((s * hw - 0.075, 0.0, 0.0), (s * hw + 0.075, 1.14, 0.15), mad, r=0.032, M=X)       # postes da cabeceira
        M.caixa((s * hw - 0.08, 0.0, L - 0.16), (s * hw + 0.08, 0.63, L), mad, r=0.032, M=X)      # postes dos pes
        x0, x1 = sorted((s * hw - 0.05, s * hw - 0.005))
        M.caixa((x0, 0.2, 0.1), (x1, 0.41, L - 0.1), cl, r=0.018, M=X)                             # longarinas
        for y in (0.3, 0.92):
            parafuso(M, mm, X @ T(s * (hw + 0.075), y, 0.075) @ PARA_X(s))
        for y in (0.26, 0.48):
            parafuso(M, mm, X @ T(s * (hw + 0.08), y, L - 0.08) @ PARA_X(s))
            parafuso(M, mm, X @ T(s * hw, y, L) @ PARA_Z)
    # cabeceira: painel de tabuas dentro de uma moldura em arco
    a, y0, y1, yt, n = hw - 0.07, 0.34, 0.98, 1.24, 16
    topo = lambda x: y1 + (yt - y1) * math.sqrt(max(0.0, 1.0 - (x / a) ** 2))
    arco = [(a, y0), (a, y1)] + [(a * math.cos(math.pi * i / n), y1 + (yt - y1) * math.sin(math.pi * i / n)) for i in range(1, n)] \
        + [(-a, y1), (-a, y0)]
    M.prisma(arco, 0.05, 0.1, lambda u, v, w: (u, v, w), cl, M=X)
    M.moldura(arco, 0.09, 0.11, mad, M=X @ T(0.0, 0.0, 0.02), r=0.03)
    for k in range(1, 5):
        x = -a + 2 * a * k / 5
        M.caixa((x - 0.007, y0 + 0.05, 0.046), (x + 0.007, topo(x) - 0.05, 0.104), esc, r=0.0, seg=1, M=X)
    # pes: duas tabuas deitadas
    for ya, yb in ((0.2, 0.39), (0.405, 0.57)):
        M.caixa((-hw + 0.06, ya, L - 0.125), (hw - 0.06, yb, L - 0.035), cl, r=0.02, M=X)
    # estrado, colchao, coberta com a dobra e travesseiro
    M.caixa((-hw + 0.03, 0.3, 0.14), (hw - 0.03, 0.37, L - 0.15), esc, r=0.01, seg=1, M=X)
    M.caixa((-hw + 0.035, 0.36, 0.15), (hw - 0.035, 0.585, L - 0.165), mm["branco"], r=0.07, seg=3, M=X)
    M.caixa((-hw - 0.018, 0.23, 0.68), (hw + 0.018, 0.62, L - 0.17), mm["roxo"], r=0.085, seg=3, M=X)
    M.caixa((-hw - 0.024, 0.5, 0.63), (hw + 0.024, 0.64, 0.88), mm["roxo_cl"], r=0.06, seg=3, M=X)
    M.caixa((-0.34, 0.0, -0.2), (0.34, 0.16, 0.2), mm["branco"], r=0.075, seg=3, M=X @ T(0.0, 0.565, 0.4) @ RX(-0.13))


# ----------------------------------------------------------------- estante
def livros(M, mm, rng, X, x0, x1, y, alt, tomba=0):
    """fileira de livros em pe de x0 a x1; tomba = 1 deita o ultimo sobre os outros, -1 deita o primeiro"""
    nomes = ["Vermelho", "Azul", "Verde", "Amarelo", "Roxo", "Laranja", "Azul_Claro", "Rosa"]
    g, k = 0.2, rng.randrange(8)
    cor = lambda: mm["cor"][nomes[k % 8]]
    wt, ht = 0.06, alt * 0.88
    x = x0
    if tomba < 0:
        M.caixa((-wt, 0.0, 0.09), (0.0, ht, 0.3), cor(), r=0.008, seg=1, M=X @ T(x0 + wt, y, 0.0) @ RZ(-g))
        x = x0 + wt + ht * math.sin(g) + 0.004
        k += 3
    fim = x1 - (wt + ht * math.sin(g) + 0.004 if tomba > 0 else 0.0)
    while x < fim - 0.045:
        w = min(rng.uniform(0.045, 0.075), fim - x)
        h = alt * rng.uniform(0.74, 0.97)
        M.caixa((x, y, 0.09), (x + w, y + h, 0.3), cor(), r=0.008, seg=1, M=X)
        M.caixa((x + 0.004, y + h * 0.7, 0.298), (x + w - 0.004, y + h * 0.8, 0.303), mm["creme"], r=0.0, seg=1, M=X)   # etiqueta da lombada
        x += w + 0.005
        k += rng.randrange(1, 4)
    if tomba > 0:
        M.caixa((0.0, 0.0, 0.09), (wt, ht, 0.3), cor(), r=0.008, seg=1, M=X @ T(x + ht * math.sin(g), y, 0.0) @ RZ(g))


def estante(M, mm, rng, X, W=1.15, D=0.36):
    """estante de tres vaos: livros, globo, lanterna acesa, caixa de papelao e uma planta pendurada em cima"""
    hw = W / 2
    mad, cl, esc = mm["mad"], mm["cl"], mm["esc"]
    for s in (-1, 1):
        x0, x1 = sorted((s * (hw + 0.035), s * (hw - 0.15)))
        M.caixa((x0, 0.0, 0.0), (x1, 0.07, D + 0.035), mad, r=0.02, M=X)                    # pes
        x0, x1 = sorted((s * hw, s * (hw - 0.065)))
        M.caixa((x0, 0.15, 0.0), (x1, 1.33, D), mad, r=0.02, M=X)                           # laterais
    M.caixa((-hw - 0.035, 0.045, 0.0), (hw + 0.035, 0.17, D + 0.035), mad, r=0.028, M=X)   # base
    M.caixa((-hw + 0.03, 0.16, 0.0), (hw - 0.03, 1.33, 0.03), esc, r=0.0, seg=1, M=X)       # fundo
    for y in (0.53, 0.93):
        M.caixa((-hw + 0.05, y, 0.02), (hw - 0.05, y + 0.05, D - 0.01), cl, r=0.012, M=X)
    M.caixa((-hw - 0.055, 1.32, 0.0), (hw + 0.055, 1.425, D + 0.055), mad, r=0.032, M=X)   # tampo
    xa, xb = -hw + 0.075, hw - 0.075
    # vao de cima: dois grupos de livros
    livros(M, mm, rng, X, xa, xa + 0.36, 0.98, 0.31, tomba=1)
    livros(M, mm, rng, X, xb - 0.4, xb, 0.98, 0.31, tomba=-1)
    # vao do meio: livros, globo e lanterna
    livros(M, mm, rng, X, xa, xa + 0.17, 0.58, 0.3)
    gx, gy, gz = -0.06, 0.58, 0.19
    M.cilindro((gx, gy, gz), 0.07, 0.022, esc, seg=14, ch=0.008, M=X)
    M.cilindro((gx, gy + 0.02, gz), 0.012, 0.05, mm["ouro"], seg=8, ch=0.0, M=X)
    Xg = X @ T(gx, gy + 0.175, gz) @ RZ(0.4)
    M.esfera((0.0, 0.0, 0.0), 0.105, mm["cor"]["Azul"], seg=18, aneis=12, M=Xg)
    for d in ((0.3, 0.5, 0.8), (-0.6, 0.3, 0.7), (0.7, -0.2, 0.6), (-0.2, -0.5, 0.85), (0.1, 0.9, 0.2), (-0.8, 0.2, -0.5), (0.5, 0.2, -0.8)):
        calota(M, 0.107, rng.uniform(0.28, 0.42), d, mm["cor"]["Verde"], Xg, seg=7)
    toro(M, 0.118, 0.007, 0.0, mm["ouro"], Xg @ RX(math.pi / 2) @ RZ(0.0), seg=20, n=6)
    lx, lz = 0.33, 0.19                                                                    # lanterna
    M.caixa((lx - 0.065, 0.58, lz - 0.065), (lx + 0.065, 0.605, lz + 0.065), mm["ferro"], r=0.008, seg=1, M=X)
    M.caixa((lx - 0.042, 0.605, lz - 0.042), (lx + 0.042, 0.735, lz + 0.042), mm["luz"], r=0.01, seg=1, M=X)
    for sx in (-1, 1):
        for sz in (-1, 1):
            M.caixa((lx + sx * 0.05 - 0.009, 0.6, lz + sz * 0.05 - 0.009), (lx + sx * 0.05 + 0.009, 0.74, lz + sz * 0.05 + 0.009),
                    mm["ferro"], r=0.0, seg=1, M=X)
    M.torno([(0.085, 0.735), (0.085, 0.75), (0.03, 0.8), (0.0, 0.8)], mm["ferro"], seg=4, ang0=math.pi / 4, M=X @ T(lx, 0.0, lz))
    toro(M, 0.022, 0.005, 0.0, mm["ferro"], X @ T(lx, 0.822, lz) @ RX(math.pi / 2), seg=12, n=6)
    # vao de baixo: livros e caixa de papelao
    livros(M, mm, rng, X, xa, xa + 0.5, 0.18, 0.32, tomba=1)
    M.caixa((0.17, 0.18, 0.07), (0.47, 0.36, 0.31), mm["papelao"], r=0.012, M=X)
    M.caixa((0.155, 0.35, 0.055), (0.485, 0.41, 0.325), mm["papelao"], r=0.012, M=X)
    M.caixa((0.27, 0.25, 0.305), (0.37, 0.285, 0.315), mm["papelao_esc"], r=0.008, seg=1, M=X)
    # planta em cima, com um ramo descendo pela lateral
    px, pz = -hw + 0.17, 0.2
    M.torno([(0.0, 1.425), (0.055, 1.425), (0.085, 1.53), (0.07, 1.53), (0.0, 1.52)], mm["vaso"], seg=14, M=X @ T(px, 0.0, pz))
    f = mm["folha"]
    for k in range(11):
        a = 2 * math.pi * k / 11 + rng.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), rng.uniform(0.25, 0.9), math.sin(a)))
        M.folha((px, 1.52, pz), d, (0.0, 1.0, 0.0), rng.uniform(0.13, 0.2), rng.uniform(0.07, 0.1), f[k % 2], M=X)
    p = Vector((px - 0.06, 1.5, pz + 0.05))
    for k in range(9):
        lado = 1 if k % 2 else -1
        d = Vector((-0.5 if k < 2 else -0.12, -0.25 if k < 2 else -1.0, 0.45 * lado))
        M.folha(tuple(p), d, (-1.0, 0.3, 0.0), rng.uniform(0.11, 0.15), rng.uniform(0.07, 0.09), f[k % 2], M=X)
        p += Vector((-0.07 if k < 2 else -0.004, -0.02 if k < 2 else -0.075, 0.0))


def calota(M, R, ang, d, m, X, seg=7):
    """mancha arredondada colada numa esfera de raio R (centro na origem de X), virada para d"""
    d = Vector(d).normalized()
    a = Vector((0.0, 1.0, 0.0)) if abs(d.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    n = d.cross(a).normalized()
    t = n.cross(d)
    perfil = [(R * math.sin(ang * (1 - i / 3)), R * math.cos(ang * (1 - i / 3))) for i in range(3)] + [(0.0, R)]
    M.torno(perfil, m, seg=seg, M=X @ quadro(Vector((0.0, 0.0, 0.0)), n, d, t))


# ----------------------------------------------------------------- armario
def armario(M, mm, X, W=1.28, D=0.58):
    """guarda-roupa de duas portas e duas gavetas, com dobradicas e puxadores de ferro"""
    hw = W / 2
    mad, cl, esc, fe = mm["mad"], mm["cl"], mm["esc"], mm["ferro"]
    for s in (-1, 1):
        x0, x1 = sorted((s * (hw + 0.045), s * (hw - 0.17)))
        M.caixa((x0, 0.0, 0.0), (x1, 0.08, D + 0.045), mad, r=0.02, M=X)                    # pes
    M.caixa((-hw - 0.045, 0.05, 0.0), (hw + 0.045, 0.2, D + 0.045), mad, r=0.03, M=X)      # base
    M.caixa((-hw, 0.19, 0.0), (hw, 1.85, D), mad, r=0.02, M=X)                              # corpo
    M.caixa((-hw - 0.03, 1.83, 0.0), (hw + 0.03, 1.9, D + 0.035), cl, r=0.02, M=X)          # friso
    M.caixa((-hw - 0.065, 1.88, 0.0), (hw + 0.065, 1.99, D + 0.07), mad, r=0.035, M=X)     # tampo
    for ya, yb in ((0.235, 0.42), (0.44, 0.625)):                                           # gavetas
        M.caixa((-hw + 0.06, ya, D - 0.01), (hw - 0.06, yb, D + 0.035), cl, r=0.016, M=X)
        for s in (-1, 1):
            M.cilindro((0.0, 0.0, 0.0), 0.02, 0.03, fe, seg=10, ch=0.006, M=X @ T(s * 0.36, (ya + yb) / 2, D + 0.03) @ PARA_Z)
            M.esfera((s * 0.36, (ya + yb) / 2, D + 0.07), 0.03, fe, seg=12, aneis=8, M=X)
    ya, yb = 0.67, 1.79
    for s in (-1, 1):                                                                       # portas
        xa, xb = sorted((s * 0.012, s * (hw - 0.06)))
        M.caixa((xa, ya, D - 0.01), (xb, yb, D + 0.03), cl, r=0.014, M=X)
        cx, w, h = (xa + xb) / 2, xb - xa, yb - ya
        M.moldura(contorno("ret", w - 0.075, h - 0.075, 0.03, n=3), 0.075, 0.022, mad, M=X @ T(cx, (ya + yb) / 2, D + 0.026), r=0.012)
        for k in (1, 2):
            x = xa + 0.075 + (w - 0.15) * k / 3
            M.caixa((x - 0.006, ya + 0.09, D + 0.024), (x + 0.006, yb - 0.09, D + 0.033), esc, r=0.0, seg=1, M=X)
        # puxador em barra, perto do meio
        px = s * 0.085
        M.cilindro((px, 1.08, D + 0.09), 0.016, 0.26, fe, seg=10, ch=0.008, M=X)
        for y in (1.11, 1.31):
            M.caixa((px - 0.012, y - 0.012, D + 0.03), (px + 0.012, y + 0.012, D + 0.09), fe, r=0.004, seg=1, M=X)
        # dobradicas na beirada de fora
        for y in (0.86, 1.6):
            x0, x1 = sorted((s * (hw - 0.005), s * (hw - 0.13)))
            M.caixa((x0, y - 0.028, D + 0.02), (x1, y + 0.028, D + 0.045), fe, r=0.006, seg=1, M=X)
            M.cilindro((s * (hw - 0.012), y - 0.045, D + 0.04), 0.014, 0.09, fe, seg=8, ch=0.004, M=X)


# ----------------------------------------------------------------- tapete
def tapete(M, mm, rng, X, RW=1.7, RL=2.5):
    """tapete de brincar: borda roxa, miolo bege com a estradinha, os matinhos e a estrela"""
    f = lambda u, v, w: (u, w, v)
    M.prisma(contorno("ret", RW, RL, 0.24, n=6), 0.0, 0.034, f, mm["tap"], r=0.012, M=X)
    M.prisma(contorno("ret", RW - 0.26, RL - 0.26, 0.14, n=6), 0.03, 0.041, f, mm["tap_bege"], M=X)
    # a estradinha: uma volta fechada de tres gomos
    N = 96
    def pt(k):
        t = 2 * math.pi * k / N
        r = 1.0 + 0.22 * math.cos(3 * t + 0.5)
        return Vector((0.47 * r * math.cos(t), 0.0, 0.8 * r * math.sin(t)))
    centro = [pt(k) for k in range(N)]
    lados = []
    for k in range(N):
        tg = (centro[(k + 1) % N] - centro[k - 1]).normalized()
        n = Vector((-tg.z, 0.0, tg.x))
        lados.append((centro[k] + n * 0.105, centro[k] - n * 0.105, centro[k] + n * 0.011, centro[k] - n * 0.011))
    for k in range(N):
        a, b = lados[k], lados[(k + 1) % N]
        quad_y(M, mm["tap_rua"], [a[0], b[0], b[1], a[1]], 0.048, X)
        if k % 4 < 2:
            quad_y(M, mm["tap_branco"], [a[2], b[2], b[3], a[3]], 0.052, X)
    # matinhos e estrela
    for cx, cz, R, fase in ((-0.52, -0.95, 0.16, 0.3), (0.5, 0.98, 0.17, 1.4), (-0.5, 0.86, 0.13, 2.2), (0.52, -0.62, 0.13, 0.9),
                            (-0.62, 0.05, 0.1, 1.9), (0.05, -0.42, 0.09, 2.7)):
        pts = []
        for i in range(20):
            a = 2 * math.pi * i / 20
            r = R * (1 + 0.2 * math.sin(4 * a + fase) + 0.08 * math.sin(7 * a))
            pts.append((cx + r * 1.25 * math.cos(a), 0.044, cz + r * 0.85 * math.sin(a)))
        chapa(M, pts, mm["tap_verde"], (0.0, 1.0, 0.0), X)
    estrela = []
    for i in range(10):
        a = math.pi * i / 5 + 0.3
        r = 0.16 if i % 2 == 0 else 0.068
        estrela.append((0.02 + r * math.sin(a), 0.046, 0.12 + r * math.cos(a)))
    chapa(M, estrela, mm["tap_estrela"], (0.0, 1.0, 0.0), X)


def quad_y(M, m, pts, y, X):
    pts = [(p.x, y, p.z) for p in pts]
    n = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[3]) - Vector(pts[0]))
    M.cru(pts, [(0, 1, 2, 3)] if n.y > 0 else [(3, 2, 1, 0)], m, M=X, normal=(0.0, 1.0, 0.0))


# ----------------------------------------------------------------- brinquedos
def urso(M, mm, X):
    """ursinho sentado, de gravata borboleta (a frente e +z)"""
    p, cl, pt, vm = mm["urso"], mm["urso_cl"], mm["cor"]["Preto"], mm["cor"]["Vermelho"]
    bola = lambda c, r, m, e=(1, 1, 1), R=None: M.esfera((0.0, 0.0, 0.0), r, m, seg=16, aneis=10,
                                                         M=X @ T(*c) @ (R if R is not None else Matrix.Identity(4)) @ ESC(*e))
    bola((0.0, 0.17, 0.0), 0.15, p, (1.0, 1.12, 0.95))                    # corpo
    bola((0.0, 0.17, 0.085), 0.1, cl, (0.9, 1.0, 0.75))                   # barriga
    bola((0.0, 0.42, 0.02), 0.13, p, (1.05, 0.95, 0.95))                  # cabeca
    for s in (-1, 1):
        bola((s * 0.1, 0.525, 0.0), 0.05, p, (1.0, 1.0, 0.6))             # orelhas
        bola((s * 0.1, 0.525, 0.018), 0.03, cl, (1.0, 1.0, 0.5))
        bola((s * 0.05, 0.455, 0.125), 0.017, pt)                         # olhos
        bola((s * 0.165, 0.24, 0.05), 0.052, p, (1.0, 1.75, 1.0), RZ(s * 0.55))     # bracos
        bola((s * 0.105, 0.065, 0.15), 0.065, p, (1.0, 1.0, 1.5), RY(s * 0.3))      # pernas
        bola((s * 0.13, 0.07, 0.245), 0.042, cl, (1.0, 1.0, 0.3), RY(s * 0.3))      # sola
        bola((s * 0.05, 0.3, 0.125), 0.042, vm, (1.0, 0.75, 0.45), RZ(s * 0.25))    # gravata
    bola((0.0, 0.385, 0.125), 0.058, cl, (1.0, 0.8, 0.85))                # focinho
    bola((0.0, 0.405, 0.172), 0.021, pt, (1.2, 0.85, 0.8))                # nariz
    bola((0.0, 0.3, 0.135), 0.02, vm)


def foguete(M, mm, X):
    """foguete branco de ponta e aletas vermelhas, com a escotilha azul virada para +z"""
    br, vm, az = mm["cor"]["Branco"], mm["cor"]["Vermelho"], mm["cor"]["Azul_Claro"]
    M.torno([(0.0, 0.0), (0.065, 0.0), (0.085, 0.03), (0.06, 0.085), (0.0, 0.085)], vm, seg=16, M=X)
    M.torno([(0.0, 0.07), (0.085, 0.07), (0.118, 0.17), (0.122, 0.29), (0.108, 0.4), (0.08, 0.49), (0.0, 0.5)], br, seg=18, M=X)
    M.torno([(0.0, 0.48), (0.083, 0.485), (0.058, 0.56), (0.028, 0.61), (0.0, 0.63)], vm, seg=18, M=X)
    aleta = [(0.085, 0.33), (0.2, 0.1), (0.21, 0.0), (0.155, 0.0), (0.1, 0.11)]
    for k in range(3):
        M.prisma(aleta, -0.016, 0.016, lambda u, v, w: (u, v, w), vm, r=0.008, M=X @ RY(2 * math.pi * k / 3 + math.pi / 6))
    M.cilindro((0.0, 0.0, 0.0), 0.052, 0.02, vm, seg=16, ch=0.008, M=X @ T(0.0, 0.33, 0.108) @ PARA_Z)
    M.esfera((0.0, 0.0, 0.0), 0.037, az, seg=14, aneis=8, M=X @ T(0.0, 0.33, 0.118) @ ESC(1.0, 1.0, 0.45))


def argolas(M, mm, X):
    """torre de argolas coloridas num pino de madeira"""
    y = 0.0
    for R, r, cor in ((0.105, 0.04, "Azul"), (0.09, 0.037, "Verde"), (0.076, 0.034, "Amarelo"), (0.062, 0.031, "Laranja"), (0.05, 0.028, "Vermelho")):
        toro(M, R, r, y + r, mm["cor"][cor], X, seg=22, n=10)
        y += 2 * r * 0.9
    M.cilindro((0.0, 0.0, 0.0), 0.024, y + 0.1, mm["cl"], seg=12, ch=0.02, M=X)


def blocos_abc(M, mm, X):
    """tres cubos de letras: B e C no chao, A em cima"""
    def cubo(Xc, s, cor, letra):
        m = mm["cor"][cor]
        M.caixa((-s / 2, 0.0, -s / 2), (s / 2, s, s / 2), m, r=0.014, M=Xc)
        faces = [Xc @ T(0.0, s / 2, 0.0) @ RY(k * math.pi / 2) for k in range(4)] + [Xc @ T(0.0, s / 2, 0.0) @ RX(-math.pi / 2)]
        for k, F in enumerate(faces):
            M.caixa((-s / 2 + 0.024, -s / 2 + 0.024, s / 2 - 0.004), (s / 2 - 0.024, s / 2 - 0.024, s / 2 + 0.004), mm["creme"], r=0.004, seg=1, M=F)
            if k in (0, 1, 4):
                M.texto(letra, s * 0.62, 0.005, m, M=F @ T(0.0, 0.0, s / 2 + 0.004))
    s = 0.17
    cubo(X @ T(-0.095, 0.0, 0.0) @ RY(0.25), s, "Azul", "B")
    cubo(X @ T(0.1, 0.0, 0.03) @ RY(-0.2), s, "Amarelo", "C")
    cubo(X @ T(0.0, s, 0.0) @ RY(0.1), s, "Vermelho", "A")


def bola(M, mm, X, R=0.12):
    """bola de futebol: branca com os gomos pretos"""
    Xb = X @ T(0.0, R, 0.0) @ RX(0.4) @ RZ(0.3)
    M.esfera((0.0, 0.0, 0.0), R, mm["cor"]["Branco"], seg=20, aneis=14, M=Xb)
    g = (1 + 5 ** 0.5) / 2
    for a in (-1, 1):
        for b in (-1, 1):
            for d in ((0.0, a, b * g), (a, b * g, 0.0), (a * g, 0.0, b)):
                calota(M, R + 0.002, 0.37, d, mm["cor"]["Preto"], Xb, seg=5)


def pecas_montar(M, mm, X, s=0.105):
    """montinho de blocos de montar grandes"""
    h = BH * s
    for x, y, z, g, nx, nz, cor in ((0.0, 0.0, 0.0, 0.3, 2, 4, "Vermelho"), (0.17, 0.0, 0.1, -0.5, 2, 4, "Amarelo"),
                                    (-0.03, 0.0, 0.22, 1.25, 2, 4, "Azul"), (0.02, h, 0.03, 0.3, 2, 2, "Amarelo"),
                                    (0.16, h, 0.12, -0.5, 2, 2, "Vermelho"), (-0.17, 0.0, 0.08, 0.1, 2, 2, "Azul")):
        M.tijolo(nx, nz, mm["cor"][cor], M=X @ T(x, y, z) @ RY(g) @ ESC(s, s, s), seg=10)


def caminhonete(M, mm, X):
    """caminhonete de brinquedo de rodas grandes, vermelha com chamas (a frente e +z)"""
    vm, pt, cz, lj, am = (mm["cor"][c] for c in ("Vermelho", "Preto", "Cinza_Claro", "Laranja", "Amarelo"))
    for sx in (-1, 1):
        for z in (-0.135, 0.135):
            Xr = X @ T(sx * 0.135, 0.085, z) @ PARA_X(sx)                  # y local = para fora
            M.torno([(0.0, -0.04), (0.07, -0.04), (0.085, -0.025), (0.085, 0.025), (0.07, 0.04), (0.0, 0.04)], pt, seg=18, M=Xr)
            M.cilindro((0.0, 0.03, 0.0), 0.042, 0.018, lj, seg=12, ch=0.006, M=Xr)
            M.cilindro((0.0, 0.04, 0.0), 0.016, 0.014, cz, seg=8, ch=0.004, M=Xr)
    M.caixa((-0.09, 0.07, -0.19), (0.09, 0.14, 0.19), pt, r=0.012, M=X)                       # chassi
    M.caixa((-0.118, 0.135, -0.215), (0.118, 0.235, 0.215), vm, r=0.026, M=X)                 # carroceria
    M.caixa((-0.108, 0.225, -0.07), (0.108, 0.335, 0.1), vm, r=0.03, M=X)                     # cabine
    M.caixa((-0.088, 0.25, 0.088), (0.088, 0.318, 0.106), mm["vidro"], r=0.008, seg=1, M=X)   # para-brisa
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.1, sx * 0.112))
        M.caixa((x0, 0.25, -0.045), (x1, 0.318, 0.075), mm["vidro"], r=0.004, seg=1, M=X)
        M.esfera((sx * 0.085, 0.195, 0.214), 0.02, am, seg=10, aneis=6, M=X)                  # farois
        # chamas na lateral
        for pts, m, dx in ((((0.2, 0.15), (0.2, 0.226), (0.07, 0.222), (-0.06, 0.212), (0.03, 0.198), (-0.13, 0.182), (0.0, 0.172), (-0.09, 0.15)), lj, 0.1195),
                           (((0.2, 0.158), (0.2, 0.212), (0.1, 0.208), (0.0, 0.2), (0.07, 0.19), (-0.04, 0.178), (0.05, 0.17), (0.0, 0.158)), am, 0.1205)):
            chapa(M, [(sx * dx, y, z) for z, y in pts], m, (sx, 0.0, 0.0), X)
    M.caixa((-0.085, 0.152, 0.205), (0.085, 0.22, 0.226), cz, r=0.008, seg=1, M=X)            # grade
    for k in range(-2, 3):
        M.caixa((k * 0.03 - 0.006, 0.158, 0.224), (k * 0.03 + 0.006, 0.214, 0.23), pt, r=0.0, seg=1, M=X)
    M.caixa((-0.125, 0.095, 0.2), (0.125, 0.14, 0.24), cz, r=0.012, M=X)                      # para-choque
    M.caixa((-0.125, 0.095, -0.235), (0.125, 0.135, -0.2), cz, r=0.012, M=X)
    M.caixa((-0.1, 0.23, -0.2), (0.1, 0.25, -0.085), pt, r=0.004, seg=1, M=X)                 # cacamba
    M.caixa((-0.085, 0.332, 0.02), (0.085, 0.348, 0.05), pt, r=0.004, seg=1, M=X)             # barra de luzes
    for k in range(4):
        M.esfera((-0.06 + 0.04 * k, 0.352, 0.035), 0.015, am if k % 2 else lj, seg=8, aneis=6, M=X)


def brinquedos(M, mm, rng, X):
    """os brinquedos espalhados em cima do tapete (X = matriz do tapete; a pista passa do lado de -z e de +x)"""
    urso(M, mm, X @ T(-0.5, 0.041, -0.82) @ RY(2.5))
    foguete(M, mm, X @ T(0.45, 0.041, -0.95) @ RY(2.3))
    argolas(M, mm, X @ T(0.55, 0.041, 0.2))
    blocos_abc(M, mm, X @ T(0.42, 0.041, 0.88) @ RY(2.2))
    bola(M, mm, X @ T(-0.2, 0.041, 0.98))
    pecas_montar(M, mm, X @ T(-0.58, 0.041, 0.25) @ RY(0.4))
    caminhonete(M, mm, X @ T(-0.02, 0.05, -0.38) @ RY(2.0))
