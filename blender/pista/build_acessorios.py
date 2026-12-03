# -*- coding: utf-8 -*-
"""Acessorios de pista: cone, pneus, barreira, portico, placa direcional, placa de parada e bandeira."""
import math
import bpy
from mathutils import Vector
from kit import *

MOSTRA_Y = 137.0
VAO_PORTICO = 11.4      # distancia entre os postes do portico (passa por cima da pista e dos muros)


def mats():
    return dict(
        lar=plastico("Laranja"), bran=plastico("Branco"), verm=plastico("Vermelho"), amar=plastico("Amarelo"),
        preto=plastico("Preto"), cinza=plastico("Cinza"), cinza_cl=plastico("Cinza_Claro"),
        borracha=mat("MAT_Borracha", "#1E1E24", rug=0.78),
        madeira=mat("MAT_Madeira", "#8A4B22", rug=0.55),
        metal=mat("MAT_Metal", "#A9AEB8", rug=0.3, metal=0.85),
        tecido_b=mat("MAT_Tecido_Branco", "#F4F4F4", rug=0.7),
        tecido_p=mat("MAT_Tecido_Preto", "#1C1C22", rug=0.7),
        lampada=mat("MAT_Lampada", "#FFC21A", rug=0.3, emis="#FFB000", forca=1.6),
    )


def cone(M, m):
    M.caixa((-0.42, 0.0, -0.42), (0.42, 0.1, 0.42), m["lar"], r=0.04)
    M.torno([(0.0, 0.1), (0.36, 0.1), (0.34, 0.16), (0.075, 1.0), (0.05, 1.04), (0.0, 1.05)], m["lar"], seg=32)
    for y0, y1 in ((0.42, 0.56), (0.7, 0.8)):
        r0 = 0.34 - (0.34 - 0.075) * (y0 - 0.16) / 0.84 + 0.006
        r1 = 0.34 - (0.34 - 0.075) * (y1 - 0.16) / 0.84 + 0.006
        M.torno([(r0 - 0.012, y0), (r0, y0 + 0.008), (r1, y1 - 0.008), (r1 - 0.012, y1)], m["bran"], seg=32)


def pneu(M, m, y, giro=0.0):
    ro, ri, h, c = 0.55, 0.27, 0.34, 0.09
    perfil = [(ri, 0.02), (ri + 0.02, 0.0), (ro - c, 0.0), (ro - 0.02, c * 0.35), (ro, c), (ro, h - c),
              (ro - 0.02, h - c * 0.35), (ro - c, h), (ri + 0.02, h), (ri, h - 0.02), (ri, 0.02)]
    X = T(0, y, 0) @ RY(giro)
    M.torno(perfil, m["borracha"], seg=32, M=X)
    # aro interno cinza e cravos da banda
    M.torno([(ri - 0.004, 0.04), (ri - 0.004, h - 0.04)], m["cinza"], seg=32, M=X)
    for i in range(20):
        a = 2 * math.pi * i / 20
        Mi = X @ RY(a) @ T(0.0, 0.0, ro - 0.01)
        M.caixa((-0.05, c + 0.01, 0.0), (0.05, h - c - 0.01, 0.035), m["borracha"], r=0.012, seg=1, M=Mi)


def pneus(M, m):
    for i in range(4):
        pneu(M, m, i * 0.345, giro=i * 0.4)


def barreira(M, m):
    M.tijolo(2, 2, m["verm"], M=T(0.0, 0.0, -0.6))
    M.tijolo(2, 2, m["bran"], M=T(0.0, 0.0, 0.6))


def bloco_base(M, m, nx, nz, alturas, y=0.0):
    for k in range(alturas):
        M.tijolo(nx, nz, m, M=T(0.0, y + k * BH, 0.0), pinos=(k == alturas - 1))


def portico(M, m, vao=VAO_PORTICO):
    alt = 5.6
    for lado in (1, -1):
        x = lado * vao / 2
        for k in range(2):
            M.tijolo(2, 2, m["lar"], M=T(x, k * BH, 0.0), pinos=False)
        M.cilindro((x, 2 * BH - 0.02, 0.0), 0.2, alt - 2 * BH, m["madeira"], seg=20, ch=0.03)
        M.tijolo(1, 1, m["lar"], M=T(x, alt - 0.05, 0.0), alt=0.5)
    # viga de blocos laranja com pinos e a faixa quadriculada pendurada
    n = int(round((vao + 1.2) / P))
    comp = n * P
    M.caixa((-comp / 2, alt - 0.7, -0.3), (comp / 2, alt - 0.05, 0.3), m["lar"], r=0.04)
    for i in range(n):
        for k in (-0.5, 0.5):
            M.pino((i + 0.5 - n / 2) * P, alt - 0.05, k * P * 0.999, m["lar"], seg=12)
    w, h = vao - 0.5, 1.3
    onda = lambda x, y: 0.06 * math.sin(x * 1.3) * (0.4 + 0.6 * (1 - y / h))
    M.pano(w, h, 14, 2, 3, onda, [m["tecido_b"], m["tecido_p"]], M=T(-w / 2, alt - 0.7 - h, 0.0))


def placa_direcional(M, m):
    M.caixa((-0.35, 0.0, -0.35), (0.35, 0.3, 0.35), m["cinza"], r=0.04)
    M.cilindro((0.0, 0.28, -0.15), 0.09, 1.65, m["madeira"], seg=16)
    M.caixa((-0.12, 1.45, -0.1), (0.12, 1.95, -0.05), m["metal"], r=0.01)
    y0, w, h = 1.3, 1.5, 0.85
    M.caixa((-w / 2, y0, -0.06), (w / 2, y0 + h, 0.06), m["preto"], r=0.05)
    M.caixa((-w / 2 + 0.07, y0 + 0.07, 0.0), (w / 2 - 0.07, y0 + h - 0.07, 0.085), m["amar"], r=0.03)
    for lado in (1, -1):
        for i in range(3):
            cx = (i - 1) * 0.38
            # seta ">" vista de frente (+z) aponta para a direita do observador (+x)
            pts = [(cx - 0.17, 0.26), (cx + 0.1, 0.0), (cx - 0.17, -0.26), (cx - 0.02, -0.26), (cx + 0.25, 0.0),
                   (cx - 0.02, 0.26)]
            f = (lambda u, v, w_: (u, v + y0 + h / 2, w_)) if lado > 0 else (lambda u, v, w_: (-u, v + y0 + h / 2, -w_))
            M.prisma(pts, 0.08, 0.1, f, m["preto"], r=0.0)


def placa_pare(M, m):
    M.caixa((-0.35, 0.0, -0.35), (0.35, 0.3, 0.35), m["cinza"], r=0.04)
    M.cilindro((0.0, 0.28, 0.0), 0.07, 1.5, m["metal"], seg=16)
    cy, r = 1.55, 0.55
    oct_ = lambda rr: [(rr * math.cos(math.radians(22.5 + 45 * i)), rr * math.sin(math.radians(22.5 + 45 * i)))
                       for i in range(8)]
    M.prisma(oct_(r), -0.05, 0.05, lambda u, v, w: (u, v + cy, w), m["bran"], r=0.02)
    M.prisma(oct_(r - 0.06), 0.05, 0.07, lambda u, v, w: (u, v + cy, w), m["verm"], r=0.0)
    M.prisma(oct_(r - 0.06), -0.07, -0.05, lambda u, v, w: (u, v + cy, w), m["cinza_cl"], r=0.0)
    M.texto("PARE", 0.36, 0.012, m["bran"], M=T(0.0, cy, 0.082))


def bandeira(M, m):
    M.caixa((-0.3, 0.0, -0.3), (0.3, 0.25, 0.3), m["preto"], r=0.04)
    M.cilindro((0.0, 0.22, 0.0), 0.05, 2.5, m["metal"], seg=14)
    M.esfera((0.0, 2.74, 0.0), 0.08, m["metal"], seg=14, aneis=8)
    w, h = 1.25, 0.85
    onda = lambda x, y: 0.12 * math.sin(x * 3.2 - 0.4) * (x / w)
    M.pano(w, h, 6, 4, 3, onda, [m["tecido_b"], m["tecido_p"]], M=T(0.0, 2.65 - h, 0.0) @ RY(-math.pi / 2))


def barra(M, a, b, larg, alt, m, r=0.03):
    """viga arredondada de a ate b"""
    a, b = Vector(a), Vector(b)
    Tg = b - a
    comp = Tg.length
    Tg.normalize()
    ref = Vector((1.0, 0.0, 0.0)) if abs(Tg.x) < 0.9 else Vector((0.0, 0.0, 1.0))
    N = (ref - Tg * ref.dot(Tg)).normalized()
    M.caixa((-larg / 2, -alt / 2, 0.0), (larg / 2, alt / 2, comp), m, r=r, M=quadro(a, N, Tg.cross(N), Tg))


def recorta_x(poly, x0, x1):
    """corta um poligono 2D para caber entre x0 e x1"""
    for lim, sg in ((x0, 1), (x1, -1)):
        out = []
        for i in range(len(poly)):
            a, b = poly[i - 1], poly[i]
            da, db = sg * (a[0] - lim), sg * (b[0] - lim)
            if da >= 0:
                out.append(a)
            if (da >= 0) != (db >= 0):
                t = da / (da - db)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        poly = out
    return poly


def cavalete(M, m):
    """cavalete de obra: tabua laranja com listras brancas na diagonal, pes abertos e duas lampadas amarelas"""
    lar = m["lar"]
    M.caixa((-1.2, 0.76, -0.075), (1.2, 1.38, 0.075), lar, r=0.065, seg=3)
    y0, y1 = 0.82, 1.32
    for i in range(6):
        xb = -1.75 + i * 0.64
        tira = recorta_x([(xb, y0), (xb + 0.32, y0), (xb + 0.82, y1), (xb + 0.5, y1)], -1.13, 1.13)
        if len(tira) >= 3:
            M.prisma(tira, 0.07, 0.083, lambda u, v, w: (u, v, w), m["bran"])
            M.prisma(tira, 0.07, 0.083, lambda u, v, w: (-u, v, -w), m["bran"])
    for sx in (-1, 1):
        for sz in (-1, 1):
            barra(M, (sx * 0.93, 1.02, sz * 0.06), (sx * 1.06, 0.0, sz * 0.52), 0.17, 0.13, lar, r=0.05)
        barra(M, (sx * 1.02, 0.34, -0.37), (sx * 1.02, 0.34, 0.37), 0.1, 0.1, lar, r=0.04)
        # lampada: pezinho e o farol redondo
        M.cilindro((sx * 0.72, 1.36, 0.0), 0.07, 0.12, m["madeira"], seg=12)
        M.cilindro((0.0, 0.0, 0.0), 0.21, 0.2, m["lampada"], seg=24, ch=0.05, M=T(sx * 0.72, 1.66, -0.1) @ RX(math.pi / 2))
    for sz in (-1, 1):
        barra(M, (-1.02, 0.34, sz * 0.37), (1.02, 0.34, sz * 0.37), 0.1, 0.1, lar, r=0.04)


ACESSORIOS = {
    "Cone": cone, "Pneus": pneus, "Barreira": barreira, "Portico": portico,
    "Placa_Direcional": placa_direcional, "Placa_Pare": placa_pare, "Bandeira": bandeira, "Cavalete": cavalete,
}


def build():
    c = col("COL_Acessorios")
    limpa(c)
    m = mats()
    feitos = {}
    x = 0.0
    for nome, fn in ACESSORIOS.items():
        M = Malha()
        fn(M, m)
        o = M.objeto("SM_" + nome, c)
        larg = 13.0 if nome == "Portico" else 2.6
        o.location = (x + larg / 2, MOSTRA_Y, 0.0)
        x += larg
        feitos[nome] = o
    print("ACESSORIOS", {n: tris(o) for n, o in feitos.items()})
    return feitos


if __name__ == "__main__":
    build()
