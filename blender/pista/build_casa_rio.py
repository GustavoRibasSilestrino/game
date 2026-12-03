# -*- coding: utf-8 -*-
"""
Casa do rio (blender/pista/build_casa_rio.py): uma cabana de pedra sobre palafitas, no meio do rio.

Segue a folha de referencia: paredes de pedra bege em fiadas, frente de tabuas com porta em arco, duas vigas
grossas formando um "A" em cada empena com os discos de tora nas pontas e o anel da cumeeira (de onde pende
um lampiao aceso), telhado bem em pe de telhas gordas laranja-avermelhadas com capas redondas na cumeeira,
trevos cobrindo o alto do telhado, uma agua-furtada com janela em arco acesa em cada lado, janelas acesas nas
paredes, deque de tabuas com postes de topo quadrado e corda grossa fazendo de guarda-corpo, escada descendo
ate um pier na agua, barco a remo amarrado, caixotes, barril, vaso com flor amarela, boia e vara de pescar.

Medidas em metros; no jogo a casa entra K vezes maior (ver build_rio.K). A frente (porta) olha para +z e
x cresce para a direita de quem olha a frente de fora. A agua fica em y = 0.
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
from kit import *
import build_casa as bc

# ----------------------------------------------------------------- medidas
YD = 0.62                                # tampo do deque
DX0, DX1, DZ0, DZ1 = -3.0, 3.0, -2.5, 2.9  # deque
BX = 1.85                                # meia largura da casa (paredes de pedra em x = +-BX)
BZ0, BZ1 = -1.75, 1.15                   # parede dos fundos e da frente
EAVE = YD + 1.75                         # onde as paredes dos lados acabam
INCL = math.tan(math.radians(50.0))      # inclinacao do telhado
YR = EAVE + 0.2 + INCL * BX              # cumeeira (corre em z)
RB = BX + 0.42                           # o telhado avanca ate aqui para os lados
UF, UB = BZ1 + 0.75, BZ0 - 0.35          # e para a frente / para tras
ZF, ZB = UF - 0.04, UB + 0.06            # plano das vigas do "A" (frente e fundos)
FUNDO_M = -0.6                           # leito do rio (em metros)
YP = 0.16                                # tampo do pier
PIER = (-3.15, -1.05, DZ1 + 1.15, DZ1 + 2.45)   # x0, x1, z0, z1
ESCADA = (-2.62, -1.58)                  # a escada desce do deque ate o pier (largura em x)
BARCO = (-5.45, DZ1 + 1.6)              # do lado de fora da pista (a pista passa entre o barco e o pier)
DORMER_Z = -0.35                         # centro das aguas-furtadas
AMARRA_BARCO = (-4.39, 0.27)              # poste de fora da reta da esquerda (x, y em metros)
PEGADA = (-4.75, -3.6, 4.35, 4.4)        # tudo o que a casa ocupa na agua (x0, z0, x1, z1) - para a pista passar longe
PASSA = 0.62                             # a pista atravessa a casa no corredor x em [-PASSA, PASSA] (porta da frente e dos fundos)
PORTA_W, PORTA_H = 0.94, 1.58
# frestas na parede de pedra virada para o sol (+x): o sol da tarde entra por elas em fachos ate o assoalho.
# (z0, z1, y0, y1) em metros, na parede x = +BX
FRESTAS = [(0.36, 0.41, YD + 0.32, YD + 1.52), (0.58, 0.625, YD + 0.42, YD + 1.6), (0.8, 0.85, YD + 0.3, YD + 1.45),
           (-0.95, -0.905, YD + 0.4, YD + 1.58), (-1.17, -1.12, YD + 0.3, YD + 1.5), (-1.42, -1.38, YD + 0.45, YD + 1.55)]
UPV = Vector((0.0, 1.0, 0.0))


def mats():
    mt = bc.mats()
    e = lambda n, c, r=0.75: mat("MAT_Casa_" + n, c, rug=r)
    mt["pedra"] = [e("Pedra_Bege", "#B9AC9C", 0.9), e("Pedra_Bege_Clara", "#C9BEAF", 0.9), e("Pedra_Bege_Escura", "#A3968A", 0.9),
                   e("Pedra_Bege_Cinza", "#ABA399", 0.9)]
    mt["reboco"] = e("Reboco", "#E9DCC3", 0.95)
    mt["forro"] = e("Madeira_Forro", "#8E5528", 0.7)
    mt["pote"] = [e("Pote_Azul", "#4F7FB8", 0.4), e("Pote_Verde", "#6E9F4A", 0.4), e("Pote_Barro", "#C0693A", 0.6)]
    mt["rejunte"] = e("Pedra_Rejunte", "#6E655D", 0.95)
    mt["telha"] = [e("Telha", "#E2582C", 0.55), e("Telha_Escura", "#C8461F", 0.55), e("Telha_Clara", "#F0703A", 0.55),
                   e("Telha_Vinho", "#B53C1D", 0.55)]
    mt["viga"] = e("Madeira_Viga", "#9A5A2A", 0.65)
    mt["tabua"] = [e("Madeira", "#A8622C", 0.6), e("Madeira_Clara", "#BD7639", 0.6), e("Madeira_Media", "#965423", 0.6)]
    mt["deque"] = [e("Madeira_Deque", "#C07A3C", 0.6), e("Madeira_Deque_Clara", "#D08A48", 0.6),
                   e("Madeira_Deque_Escura", "#A8662F", 0.6)]
    mt["corda"] = mat("MAT_Cais_Corda", "#D9B47A", rug=0.85)
    mt["lodo"] = mat("MAT_Cais_Lodo", "#3E6B3A", rug=0.9)
    mt["barco"] = [e("Barco", "#3F8FD0", 0.5), e("Barco_Branco", "#F2EEE6", 0.5)]
    mt["boia"] = [plastico("Vermelho"), plastico("Branco")]
    mt["capacho"] = e("Tapete", "#8C5A2E", 0.95)
    return mt


# ----------------------------------------------------------------- utilidades
def corda(M, m, a, b, flecha=0.1, r=0.035, n=8, lados=6):
    """corda pendurada de a ate b (cai flecha no meio)"""
    a, b = Vector(a), Vector(b)
    pts = []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t)
        p.y -= flecha * 4 * t * (1 - t)
        pts.append(p)
    quadros = []
    for i, p in enumerate(pts):
        tg = (pts[min(n, i + 1)] - pts[max(0, i - 1)]).normalized()
        ref = UPV if abs(tg.y) < 0.95 else Vector((1.0, 0.0, 0.0))
        N = ref.cross(tg).normalized()
        U = tg.cross(N).normalized()
        quadros.append((p, N, U))
    sec = [(r * math.cos(2 * math.pi * k / lados), r * math.sin(2 * math.pi * k / lados)) for k in range(lados)]
    M.varre(quadros, lambda k: sec, [m], lambda j, k: 0, tampas=True, fechado=True)


def viga(M, a, b, larg, alt, m, cima=UPV, r=0.03):
    bc.viga(M, a, b, larg, alt, m, cima=cima, r=r)


def disco_tora(M, mt, c, r, comp, eixo=(0.0, 0.0, 1.0)):
    """o toco de tora que aparece nas pontas das vigas: cilindro curto com os aneis na face"""
    c, ex = Vector(c), Vector(eixo).normalized()
    bc.tora(M, mt, c - ex * comp / 2, c + ex * comp / 2, r=r, pontas=(True, True), seg=18)


def bloco_pedra(M, mt, rng, f, a0, a1, y0, y1, s1):
    """uma pedra arredondada; f(a, y, s) -> ponto do jogo (parede alinhada com os eixos)"""
    p = f(a0, y0, -0.03)
    q = f(a1, y1, s1)
    c0 = tuple(min(p[i], q[i]) for i in range(3))
    c1 = tuple(max(p[i], q[i]) for i in range(3))
    M.caixa(c0, c1, mt["pedra"][rng.randrange(4)], r=min(0.06, 0.3 * (y1 - y0)), seg=2)


def parede_pedra(M, mt, rng, f, a0, a1, y0, y1, furos=(), h=0.235, esp=0.15, pontas=(True, True)):
    """fiadas de pedras na face de uma parede. f(a, y, s): a = ao longo, s = para fora.
    furos = [(a0, a1, y0, y1)] ficam livres (janelas, porta)"""
    linhas = max(1, int(round((y1 - y0) / h)))
    h = (y1 - y0) / linhas
    for i in range(linhas):
        yb, yt = y0 + i * h, y0 + (i + 1) * h
        trechos = [(a0, a1)]
        for fa0, fa1, fy0, fy1 in furos:
            if yt > fy0 + 0.02 and yb < fy1 - 0.02:
                novo = []
                for t0, t1 in trechos:
                    if fa1 <= t0 or fa0 >= t1:
                        novo.append((t0, t1))
                        continue
                    if fa0 > t0:
                        novo.append((t0, fa0))
                    if fa1 < t1:
                        novo.append((fa1, t1))
                trechos = novo
        for t0, t1 in trechos:
            a = t0
            primeiro = True
            while a < t1 - 0.05:
                L = rng.uniform(0.34, 0.62)
                if primeiro and i % 2:
                    L *= 0.55
                primeiro = False
                b = min(t1, a + L)
                if t1 - b < 0.18:
                    b = t1
                bloco_pedra(M, mt, rng, f, a + 0.012, b - 0.012, yb + 0.012, yt - 0.012, esp * rng.uniform(0.75, 1.15))
                a = b


def janela_arco(M, mt, X, w, h, prof=0.14, peitoril=True, cruz=(1, 1)):
    """janela em arco acesa: vidro que brilha, moldura grossa, cruz de madeira e peitoril. X = centro de baixo, na face"""
    md = mt["madeira"]
    cont = contorno("arco", w, h, 0.04)
    Xc = X @ T(0.0, h / 2, 0.0)
    M.prisma(cont, -0.06, 0.005, lambda u, v, s: (u, v, s), mt["vidro"][0], M=Xc)
    M.moldura(contorno("arco", w + 0.09, h + 0.045, 0.06), 0.13, prof, md, M=Xc, r=0.035)
    nx, ny = cruz
    r = w / 2
    for i in range(1, nx + 1):
        x = -w / 2 + w * i / (nx + 1)
        ytop = h / 2 - r + math.sqrt(max(0.0, r * r - x * x)) - 0.02
        M.caixa((x - 0.035, -h / 2, -0.02), (x + 0.035, ytop, 0.05), md, r=0.012, seg=1, M=Xc)
    for j in range(1, ny + 1):
        y = -h / 2 + (h - r) * j / (ny + 0.5)
        M.caixa((-w / 2, y - 0.035, -0.02), (w / 2, y + 0.035, 0.05), md, r=0.012, seg=1, M=Xc)
    if peitoril:
        M.caixa((-w / 2 - 0.14, -0.09, -0.02), (w / 2 + 0.14, 0.0, prof + 0.08), md, r=0.025, M=X)


def porta_arco(M, mt, X, w=0.94, h=1.58, aberta=False):
    """porta de tabuas em arco com duas faixas de ferro, rebites, argola e uma moldura grossa.
    aberta = a folha gira na dobradica da esquerda e fica encostada na parede, do lado de fora (o vao fica livre)"""
    cont = contorno("arco", w, h, 0.03)
    # a moldura nao mexe; com a porta aberta ela desce ate debaixo do assoalho (nada atravessado no chao do vao)
    desce = 0.32 if aberta else 0.0
    Xm = X @ T(0.0, h / 2 - desce, 0.0)
    if aberta:
        X = X @ T(-w / 2, 0.0, 0.0) @ RY(math.radians(-168)) @ T(w / 2, 0.0, 0.07)
    Xc = X @ T(0.0, h / 2, 0.0)
    M.prisma(cont, -0.04, 0.03, lambda u, v, s: (u, v, s), mt["tabua"][0], M=Xc)
    r = w / 2
    for x in (-0.235, 0.0, 0.235):           # frestas entre as tabuas
        ytop = h / 2 - r + math.sqrt(max(0.0, r * r - x * x)) - 0.05
        M.caixa((x - 0.012, -h / 2 + 0.02, 0.025), (x + 0.012, ytop, 0.04), mt["madeira"], r=0.004, seg=1, M=Xc)
    for x0, x1, k in ((-r, -0.235, 1), (0.235, r, 2)):
        M.caixa((x0 + 0.02, -h / 2 + 0.02, 0.028), (x1 - 0.02, h / 2 - r * 0.8, 0.034), mt["tabua"][k], r=0.004, seg=1, M=Xc)
    for y in (0.3, 1.0):
        M.caixa((-w / 2 + 0.05, y - 0.05, 0.03), (w / 2 - 0.05, y + 0.05, 0.07), mt["metal"], r=0.02, seg=1, M=X)
        for x in (-0.3, -0.1, 0.1, 0.3):
            M.esfera((x, y, 0.075), 0.022, mt["metal"], seg=8, aneis=4, M=X)
    M.moldura(contorno("circ", 0.15, 0), 0.026, 0.026, mt["metal"], M=X @ T(w / 2 - 0.2, 0.78, 0.09), r=0.008)
    M.esfera((w / 2 - 0.2, 0.855, 0.085), 0.03, mt["metal"], seg=8, aneis=5, M=X)
    M.moldura(contorno("arco", w + 0.1, h + 0.05 + 2 * desce, 0.05), 0.17, 0.16, mt["viga"], M=Xm, r=0.04)


def tabuas_empena(M, mt, rng, z, sg, x0, x1, y0, ytop, furos=(), larg=0.21):
    """tabuas em pe na frente (sg = +1) ou nos fundos (sg = -1); ytop(x) = ate onde sobe; furos = [(x0, x1, y_ate)]"""
    n = max(1, int(round((x1 - x0) / larg)))
    w = (x1 - x0) / n
    for k in range(n):
        a, b = x0 + k * w + 0.006, x0 + (k + 1) * w - 0.006
        base = y0
        for fa, fb, fy in furos:
            if b > fa and a < fb:
                base = max(base, fy)
        ya, yb = ytop(a), ytop(b)
        if min(ya, yb) <= base + 0.05:
            continue
        poly = [(a, base), (b, base), (b, yb), (a, ya)]
        s0, s1 = (z, z + sg * 0.06) if sg > 0 else (z + sg * 0.06, z)
        M.prisma(poly, min(s0, s1), max(s0, s1), lambda u, v, s: (u, v, s), mt["tabua"][rng.randrange(3)], r=0.012, seg=1)


# ----------------------------------------------------------------- telhado
def S_lado(sg):
    return lambda u, r: Vector((sg * r, YR - INCL * r, u))


def fora_dormer(p):
    return not (abs(p.z - DORMER_Z) < 0.62 and abs(p.x) > 0.35 and abs(p.x) < 1.62)


def manta_trevo(M, mt, rng, S, uc, rc, au, ar, n_trevos):
    """mancha de trevos sobre o telhado: um tapete escuro abaulado e os trevos por cima"""
    fl = mt["folha"]
    alt = 0.24
    nn = bc.quadro_sup(S, uc, max(0.05, rc))[2]
    na, nr = 18, 5
    vs, fs = [], []
    centro = S(uc, max(0.0, rc)) + nn * (alt + 0.06)
    vs.append(centro)
    for i in range(1, nr + 1):
        t = i / nr
        for j in range(na):
            a = 2 * math.pi * j / na
            ond = 1.0 + 0.16 * math.sin(3 * a + uc * 4.0) + 0.08 * math.sin(5 * a + rc * 7.0)
            u = uc + au * t * ond * math.cos(a)
            r = max(0.02, rc + ar * t * ond * math.sin(a))
            vs.append(S(u, r) + nn * (alt * (1.0 - 0.75 * t ** 3) + 0.06 * (1 - t)))
    for j in range(na):
        fs.append((0, 1 + j, 1 + (j + 1) % na))
    for i in range(nr - 1):
        for j in range(na):
            a, b = 1 + i * na + j, 1 + i * na + (j + 1) % na
            fs.append((a, a + na, b + na, b))
    # vira para fora (normal para o lado do telhado)
    v0 = (vs[2] - vs[0]).cross(vs[1] - vs[0])
    if v0.dot(nn) < 0:
        fs = [f[::-1] for f in fs]
    M.cru(vs, fs, fl[3], normal=nn)
    luz = nn * 0.75 + UPV * 0.25
    for _ in range(n_trevos):
        a = rng.uniform(0, 2 * math.pi)
        t = math.sqrt(rng.random()) * 0.96
        u = uc + au * t * math.cos(a)
        r = max(0.0, rc + ar * t * math.sin(a))
        c = S(u, r) + nn * (alt * (1.0 - 0.75 * t ** 3) + 0.03 + rng.uniform(0.0, 0.05))
        d = (nn + bc.tang(nn, rng) * rng.uniform(0.0, 0.45)).normalized()
        bc.trevinho(M, c, d, bc.tang(nn, rng), rng.uniform(0.13, 0.25), fl[rng.choice((0, 1, 1, 1, 4, 4, 2))], sombra=luz)


def hera(M, mt, rng, S, u, r0, n):
    """lingua de folhas escorrendo telhado abaixo"""
    fl = mt["folha"]
    nn = bc.quadro_sup(S, u, max(0.05, r0))[2]
    desce = (S(u, r0 + 0.1) - S(u, r0)).normalized()
    r, du = r0, 0.0
    for k in range(n):
        r += rng.uniform(0.1, 0.16)
        du += rng.uniform(-0.06, 0.06)
        c = S(u + du, r) + nn * 0.22
        M.folha(c - desce * 0.02, desce + bc.tang(nn, rng) * 0.5, nn, rng.uniform(0.15, 0.23), rng.uniform(0.1, 0.14),
                fl[rng.choice((0, 1, 2))], sombra=nn)
        if rng.random() < 0.6:
            bc.trevinho(M, c + nn * 0.02, nn, bc.tang(nn, rng), rng.uniform(0.08, 0.13), fl[rng.choice((1, 4))], sombra=nn)


def telhado(M, mt, rng):
    n = 0
    for sg in (1, -1):
        S = S_lado(sg)
        bc.laje(M, S, UB, UF, RB, mt["forro"], nu=8, nr=6)
        n += bc.telhas(M, mt, rng, S, UB, UF, RB, vis=fora_dormer, tw=0.6, rh=0.5, esp=0.2, ch=0.085)
    pts = [(0.0, YR + 0.07, UB - 0.06 + (UF - UB + 0.12) * i / 9) for i in range(10)]
    bc.cumeeira(M, mt, rng, pts, r=0.27)
    # trevos: manchas nos dois lados, puxando para a cumeeira, e um lombo por cima dela
    for sg, manchas in ((1, [(-1.15, 0.55, 0.62, 0.5), (0.55, 0.62, 0.85, 0.55), (1.45, 0.4, 0.45, 0.35)]),
                        (-1, [(-1.3, 0.45, 0.55, 0.4), (0.2, 0.7, 0.9, 0.6), (1.5, 0.35, 0.4, 0.3)])):
        S = S_lado(sg)
        for uc, rc, au, ar in manchas:
            manta_trevo(M, mt, rng, S, uc, rc, au, ar, int(190 * au * ar) + 30)
            for _ in range(2):
                hera(M, mt, rng, S, uc + rng.uniform(-au * 0.6, au * 0.6), rc + ar * 0.8, rng.randrange(3, 6))
    fl = mt["folha"]
    for _ in range(120):                       # trevos montados na cumeeira, onde as manchas se encontram
        u = rng.uniform(-1.7, 2.0)
        if not (-1.85 < u < -0.45 or -0.1 < u < 1.75):
            continue
        c = Vector((rng.uniform(-0.18, 0.18), YR + 0.32 + rng.uniform(-0.03, 0.03), u))
        c.y -= abs(c.x) * 0.8
        nn = (UPV + Vector((c.x * 3.0, 0.0, 0.0)) + bc.tang(UPV, rng) * 0.25).normalized()
        bc.trevinho(M, c, nn, bc.tang(nn, rng), rng.uniform(0.15, 0.25), fl[rng.choice((0, 1, 1, 4))], sombra=UPV)
    return n


def agua_furtada(M, mt, rng, sg):
    """janelinha que sai do telhado: parede da frente com janela em arco acesa, bochechas e telhadinho de duas aguas"""
    zc, meia = DORMER_Z, 0.5
    xf = sg * 1.5                              # parede da frente (vertical, olha para sg*x)
    y_base = YR - INCL * 1.5 - 0.06
    y_beiral, y_pico = y_base + 0.82, y_base + 1.3
    incl_d = (y_pico - y_beiral) / meia
    r_fundo = (YR - y_pico) / INCL             # onde o pico do telhadinho encontra o telhado grande
    P = bc.Parede("+x" if sg > 0 else "-x", xf)
    # parede da frente: tabuas em pe ate o arco do telhadinho
    for k in range(5):
        a, b = -meia + 2 * meia * k / 5 + 0.005, -meia + 2 * meia * (k + 1) / 5 - 0.005
        topo = lambda u: y_beiral + (y_pico - y_beiral) * (1 - abs(u) / meia)
        poly = [(a, y_base), (b, y_base), (b, topo(b)), (a, topo(a))]
        M.prisma(poly, -0.02, 0.05, lambda u, v, s: (u, v, s), mt["tabua"][k % 3], r=0.01, seg=1, M=P.X @ T(-zc * sg, 0.0, 0.0))
    janela_arco(M, mt, P.em(-zc * sg, y_base + 0.17, 0.05), 0.5, 0.62, prof=0.12, peitoril=True)
    # bochechas (triangulos de tabua dos dois lados)
    for t in (-1, 1):
        z = zc + t * meia
        x_a = xf
        x_b = sg * ((YR - y_beiral) / INCL)
        poly = [(x_a, y_base), (x_a, y_beiral), (x_b, y_beiral)]
        if sg < 0:
            poly = poly[::-1]
        M.prisma(poly, z - 0.04, z + 0.04, lambda u, v, s: (u, v, s), mt["tabua"][2], r=0.01, seg=1)
    # telhadinho
    u0, u1 = sg * r_fundo * 0.9, xf + sg * 0.22
    for t in (1, -1):
        Sd = (lambda t_: lambda u, r: Vector((u, y_pico - incl_d * r, zc + t_ * r)))(t)
        ua, ub = sorted((u0, u1))
        bc.laje(M, Sd, ua, ub, meia + 0.16, mt["forro"], nu=4, nr=3)
        bc.telhas(M, mt, rng, Sd, ua, ub, meia + 0.16, tw=0.38, rh=0.34, esp=0.14, ch=0.06)
    bc.cumeeira(M, mt, rng, [(u0 + (u1 + sg * 0.05 - u0) * i / 3, y_pico + 0.05, zc) for i in range(4)], r=0.16)
    # vigas do "A" pequeno na frente do telhadinho
    for t in (1, -1):
        viga(M, (xf + sg * 0.16, y_pico + 0.12, zc), (xf + sg * 0.16, y_beiral - 0.12, zc + t * (meia + 0.2)), 0.12, 0.12,
             mt["viga"], cima=(1.0, 0.0, 0.0), r=0.03)


def vigas_a(M, mt, z, lampiao=False):
    """o "A" de vigas grossas na empena, com os discos de tora nas pontas e o anel da cumeeira"""
    yt = YR + 0.28
    pe = RB + 0.32
    yp = YR - INCL * pe - 0.12
    for sg in (1, -1):
        viga(M, (-sg * 0.2, yt + 0.2 * INCL, z), (sg * pe, yp, z), 0.3, 0.32, mt["viga"], cima=(0.0, 0.0, 1.0), r=0.07)
        disco_tora(M, mt, (sg * pe, yp - 0.02, z), 0.25, 0.4)
    # a tora da cumeeira: atravessa a casa e aparece nas duas empenas com o anel do corte
    disco_tora(M, mt, (0.0, YR + 0.02, z), 0.34, 0.42)
    M.moldura(contorno("circ", 0.42, 0), 0.07, 0.04, mt["madeira"], M=T(0.0, YR + 0.02, z + 0.21 * (1 if z > 0 else -1)) @
              (Matrix.Identity(4) if z > 0 else RY(math.pi)), r=0.02)
    if lampiao:
        zz = z + 0.08
        M.moldura(contorno("circ", 0.13, 0), 0.03, 0.03, mt["metal"], M=T(0.0, YR - 0.36, zz + 0.12) @ RY(math.pi / 2), r=0.01)
        bc.lampiao(M, mt, (0.0, YR - 0.42, zz + 0.12), corrente=0.12, esc=0.72)


def corpo(M, mt, rng):
    md = mt["madeira"]
    # a casa e oca (a pista passa por dentro): forro de reboco nas paredes, teto de tabuas e o triangulo das empenas
    interior(M, mt, rng)
    tri = [(-BX + 0.04, EAVE), (BX - 0.04, EAVE), (0.0, EAVE + INCL * (BX - 0.04))]
    M.prisma(tri, BZ0 + 0.04, BZ1 - 0.04, lambda u, v, s: (u, v, s), mt["rejunte"])
    # paredes de pedra dos lados (com a janela acesa) e dos fundos
    jan_z = (-0.25 - 0.42, -0.25 + 0.42)
    for sg in (1, -1):
        f = (lambda sg_: lambda a, y, s: (sg_ * (BX + s), y, a))(sg)
        parede_pedra(M, mt, rng, f, BZ0 - 0.16, BZ1 + 0.02, YD, EAVE, furos=[(jan_z[0], jan_z[1], YD + 0.55, YD + 1.62)] +
                     (FRESTAS if sg > 0 else []))
        P = bc.Parede("+x" if sg > 0 else "-x", sg * BX)
        janela_arco(M, mt, P.em(0.25 * sg, YD + 0.62, 0.0), 0.62, 0.92, prof=0.18, cruz=(1, 1))
    f = lambda a, y, s: (a, y, BZ0 - s)
    parede_pedra(M, mt, rng, f, -BX + 0.02, BX - 0.02, YD, EAVE, furos=[(-PORTA_W / 2 - 0.06, PORTA_W / 2 + 0.06, YD, YD + PORTA_H + 0.06)])
    porta_arco(M, mt, bc.Parede("-z", BZ0).em(0.0, YD, 0.02), aberta=True)
    # frente: pilares de pedra nas quinas e tabuas no meio e na empena
    for sg in (1, -1):
        f = (lambda sg_: lambda a, y, s: (a, y, BZ1 + s))(sg)
        a0, a1 = (BX - 0.46, BX + 0.16) if sg > 0 else (-BX - 0.16, -BX + 0.46)
        parede_pedra(M, mt, rng, f, a0, a1, YD, EAVE)
    ytop = lambda x: YR - INCL * abs(x) - 0.3
    tabuas_empena(M, mt, rng, BZ1, 1, -BX + 0.46, BX - 0.46, YD, lambda x: EAVE + 0.02, furos=[(-0.55, 0.55, EAVE)])
    tabuas_empena(M, mt, rng, BZ1, 1, -BX, BX, EAVE, ytop)
    tabuas_empena(M, mt, rng, BZ0, -1, -BX, BX, EAVE, ytop)
    # verga sobre a porta e a viga que corre na altura do beiral
    viga(M, (-BX - 0.1, EAVE + 0.06, BZ1 + 0.1), (BX + 0.1, EAVE + 0.06, BZ1 + 0.1), 0.2, 0.18, mt["viga"], cima=UPV, r=0.05)
    viga(M, (-BX - 0.1, EAVE + 0.06, BZ0 - 0.12), (BX + 0.1, EAVE + 0.06, BZ0 - 0.12), 0.2, 0.18, mt["viga"], cima=UPV, r=0.05)
    for sg in (1, -1):
        viga(M, (sg * (BX + 0.08), EAVE + 0.04, BZ0 - 0.2), (sg * (BX + 0.08), EAVE + 0.04, BZ1 + 0.2), 0.18, 0.16, mt["viga"],
             cima=UPV, r=0.05)
    Pf = bc.Parede("+z", BZ1)
    porta_arco(M, mt, Pf.em(0.0, YD, 0.02), aberta=True)
    janela_arco(M, mt, Pf.em(0.0, EAVE + 0.55, 0.06), 0.46, 0.0001 + 0.5, prof=0.12, peitoril=False)
    # (sem capacho nem soleira: a pista entra por ali)


def forro(M, m, X, a0, a1, y0, y1, furos=(), esp=0.05):
    """painel liso no plano local (a, y) de X (s para dentro do comodo), com vaos retangulares [(a0, a1, y0, y1)]"""
    tiras = [(a0, a1)]
    cortes = sorted(set([y0, y1] + [v for f in furos for v in (f[2], f[3]) if y0 < v < y1]))
    for ya, yb in zip(cortes, cortes[1:]):
        livres = [(a0, a1)]
        for fa0, fa1, fy0, fy1 in furos:
            if fy0 < yb - 1e-4 and fy1 > ya + 1e-4:
                novo = []
                for t0, t1 in livres:
                    if fa1 <= t0 or fa0 >= t1:
                        novo.append((t0, t1))
                        continue
                    if fa0 > t0:
                        novo.append((t0, fa0))
                    if fa1 < t1:
                        novo.append((fa1, t1))
                livres = novo
        for t0, t1 in livres:
            if t1 - t0 > 0.01:
                M.caixa((t0, ya, 0.0), (t1, yb, esp), m, r=0.004, seg=1, M=X)


def interior(M, mt, rng):
    """o comodo por dentro: reboco nas paredes (com os vaos das janelas e das portas), teto de tabuas com vigas,
    lampioes pendurados em cima do caminho e, pelos cantos, mesa, banquinhos, prateleiras com potes, barris,
    caixotes e remos. O meio (x em [-PASSA, PASSA]) fica livre para a pista."""
    xi, z0, z1 = BX - 0.035, BZ0 + 0.035, BZ1 - 0.035
    jan = (-0.25 - 0.42, -0.25 + 0.42, YD + 0.55, YD + 1.62)
    porta = (-PORTA_W / 2 - 0.02, PORTA_W / 2 + 0.02, YD, YD + PORTA_H + 0.02)
    # paredes dos lados (a = z) e da frente / fundos (a = x); s sempre para dentro
    for sg in (1, -1):
        X = T(sg * xi, 0.0, 0.0) @ RY(-sg * math.pi / 2)        # a = z (sg > 0) ou -z (sg < 0); s para dentro
        a0, a1 = (z0, z1) if sg > 0 else (-z1, -z0)
        ja = (jan[0], jan[1]) if sg > 0 else (-jan[1], -jan[0])
        fr = [(f[0], f[1], f[2], f[3]) for f in FRESTAS] if sg > 0 else []
        forro(M, mt["reboco"], X, a0, a1, YD, EAVE, furos=[(ja[0], ja[1], jan[2], jan[3])] + fr)
    forro(M, mt["reboco"], T(0.0, 0.0, z1) @ RY(math.pi), -xi, xi, YD, EAVE, furos=[porta])
    forro(M, mt["reboco"], T(0.0, 0.0, z0), -xi, xi, YD, EAVE, furos=[porta])
    # rodape escuro
    for sg in (1, -1):
        M.caixa((sg * xi - 0.07 * sg, YD, z0), (sg * xi, YD + 0.09, z1), mt["forro"], r=0.01, seg=1)
    # teto de tabuas e vigas atravessadas
    M.caixa((-xi, EAVE - 0.03, z0), (xi, EAVE + 0.05, z1), mt["forro"], r=0.0, seg=1)
    for z in (-1.35, -0.6, 0.15, 0.85):
        viga(M, (-xi, EAVE - 0.1, z), (xi, EAVE - 0.1, z), 0.14, 0.13, mt["viga"], cima=UPV, r=0.03)
    # lampioes pendurados em cima do caminho
    for z in (-0.95, 0.5):
        bc.lampiao(M, mt, (0.0, EAVE - 0.2, z), corrente=0.12, esc=0.62)
    # mesa com banquinhos e um lampiao em cima (direita de quem entra pela frente = -x)
    mx, mz = -1.32, -0.35
    M.caixa((mx - 0.34, YD + 0.62, mz - 0.5), (mx + 0.34, YD + 0.68, mz + 0.5), mt["tabua"][1], r=0.015)
    for dx in (-0.27, 0.27):
        for dz in (-0.42, 0.42):
            M.caixa((mx + dx - 0.035, YD, mz + dz - 0.035), (mx + dx + 0.035, YD + 0.62, mz + dz + 0.035), mt["tabua"][2], r=0.012, seg=1)
    for dz in (-0.7, 0.7):
        M.cilindro((mx + 0.05, YD + 0.0, mz + dz), 0.05, 0.4, mt["tabua"][2], seg=8)
        M.cilindro((mx + 0.05, YD + 0.4, mz + dz), 0.17, 0.05, mt["tabua"][0], seg=12)
    M.cilindro((mx, YD + 0.68, mz + 0.18), 0.07, 0.03, mt["metal"], seg=12)          # vela acesa no pires
    M.cilindro((mx, YD + 0.71, mz + 0.18), 0.032, 0.13, mt["luz"], seg=10)
    for k, dz in enumerate((-0.3, -0.12)):
        M.cilindro((mx - 0.12, YD + 0.68, mz + dz), 0.05, 0.12, mt["pote"][k], seg=10)
    # prateleiras com potes na parede da esquerda (+x)
    for y in (YD + 0.85, YD + 1.25):
        M.caixa((xi - 0.26, y, -1.4), (xi - 0.02, y + 0.04, -0.2), mt["tabua"][0], r=0.01, seg=1)
        z = -1.32
        while z < -0.3:
            h = rng.uniform(0.1, 0.22)
            r = rng.uniform(0.045, 0.08)
            M.cilindro((xi - 0.13, y + 0.04, z + r), r, h, mt["pote"][rng.randrange(3)], seg=10)
            z += 2 * r + rng.uniform(0.02, 0.08)
    # barris e caixotes nos cantos do fundo, remos encostados
    barril(M, mt, (1.45, YD, -1.38))
    barril(M, mt, (1.0, YD, -1.45), h=0.5, r=0.2)
    caixote(M, mt, (-1.42, YD, -1.33), 0.48, 0.15)
    caixote(M, mt, (-1.42, YD + 0.48, -1.33), 0.38, -0.3)
    caixote(M, mt, (1.4, YD, 0.7), 0.46, 0.5)
    for k, x in enumerate((1.62, 1.7)):
        viga(M, (x, YD + 0.02, 0.15 + 0.12 * k), (xi - 0.04, YD + 1.65, 0.05 + 0.12 * k), 0.05, 0.03, mt["tabua"][2], cima=UPV, r=0.01)


def poste_cerca(M, mt, x, z, h=0.62, lado=0.2):
    M.caixa((x - lado / 2, YD - 0.3, z - lado / 2), (x + lado / 2, YD + h, z + lado / 2), mt["tabua"][2], r=0.035)
    M.caixa((x - lado / 2 - 0.035, YD + h, z - lado / 2 - 0.035), (x + lado / 2 + 0.035, YD + h + 0.09, z + lado / 2 + 0.035),
            mt["tabua"][1], r=0.03)
    M.caixa((x - lado / 2 + 0.03, YD + h + 0.09, z - lado / 2 + 0.03), (x + lado / 2 - 0.03, YD + h + 0.13, z + lado / 2 - 0.03),
            mt["tabua"][1], r=0.02)
    # duas voltas de corda onde a corda do guarda-corpo prende
    for yy in (YD + h - 0.17, YD + h - 0.1):
        M.torno([(lado * 0.7, yy - 0.025), (lado * 0.76, yy), (lado * 0.7, yy + 0.025)], mt["corda"], seg=10)


def palafita(M, mt, x, z, y1, lado=0.26):
    """estaca da agua ate o deque, com amarra de corda e lodo na linha da agua"""
    M.caixa((x - lado / 2, FUNDO_M, z - lado / 2), (x + lado / 2, y1, z + lado / 2), mt["viga"], r=0.03)
    M.caixa((x - lado / 2 - 0.012, -0.08, z - lado / 2 - 0.012), (x + lado / 2 + 0.012, 0.03, z + lado / 2 + 0.012), mt["lodo"], r=0.02)
    for yy in (0.08, 0.13, 0.18):
        M.torno([(lado * 0.7, yy - 0.025), (lado * 0.78, yy), (lado * 0.7, yy + 0.025)], mt["corda"], seg=10)


def deque(M, mt, rng):
    md = mt["madeira"]
    # tabuas correndo em x, com uma fresta entre elas
    n = int(round((DZ1 - DZ0) / 0.3))
    w = (DZ1 - DZ0) / n
    for k in range(n):
        z0, z1 = DZ0 + k * w + 0.012, DZ0 + (k + 1) * w - 0.012
        a = DX0 - rng.uniform(0.0, 0.05)
        b = DX1 + rng.uniform(0.0, 0.05)
        M.caixa((a, YD - 0.1, z0), (b, YD, z1), mt["deque"][rng.randrange(3)], r=0.025, seg=1)
        for x in (DX0 + 0.12, -1.0, 1.0, DX1 - 0.12):    # pregos
            M.esfera((x, YD + 0.003, (z0 + z1) / 2), 0.018, mt["metal"], seg=6, aneis=3, achata=0.4)
    # vigamento e saia
    for x in (DX0 + 0.1, -1.0, 1.0, DX1 - 0.1):
        M.caixa((x - 0.09, YD - 0.32, DZ0), (x + 0.09, YD - 0.1, DZ1), md, r=0.03)
    for z in (DZ0 + 0.02, DZ1 - 0.02):
        M.caixa((DX0 - 0.06, YD - 0.34, z - 0.05), (DX1 + 0.06, YD + 0.01, z + 0.05), mt["tabua"][2], r=0.03)
    for x in (DX0 - 0.02, DX1 + 0.02):
        M.caixa((x - 0.05, YD - 0.34, DZ0 - 0.06), (x + 0.05, YD + 0.01, DZ1 + 0.06), mt["tabua"][2], r=0.03)
    # palafitas
    for x in (DX0 + 0.15, -1.0, 1.0, DX1 - 0.15):
        for z in (DZ0 + 0.15, -0.6, 1.2, DZ1 - 0.15):
            palafita(M, mt, x, z, YD - 0.3)
    # mao-francesa entre as palafitas de fora
    for z in (DZ0 + 0.15, DZ1 - 0.15):
        for xa, xb in ((DX0 + 0.15, -1.0), (1.0, DX1 - 0.15)):
            viga(M, (xa, YD - 0.33, z), (xb, 0.12, z), 0.1, 0.1, md, cima=(0.0, 0.0, 1.0), r=0.02)
    # guarda-corpo: postes de topo quadrado e corda grossa entre eles (com o vao da escada)
    cantos = [(DX0 + 0.1, DZ0 + 0.1), (DX1 - 0.1, DZ0 + 0.1), (DX1 - 0.1, DZ1 - 0.1), (DX0 + 0.1, DZ1 - 0.1)]
    postes = []
    for i in range(4):
        a, b = Vector((cantos[i][0], 0, cantos[i][1])), Vector((cantos[(i + 1) % 4][0], 0, cantos[(i + 1) % 4][1]))
        n = max(1, int(round((b - a).length / 1.2)))
        for k in range(n):
            postes.append(a.lerp(b, k / n))
    vao = lambda p: (p.z > DZ1 - 0.3 and ESCADA[0] - 0.1 < p.x < ESCADA[1] + 0.1) or (abs(p.x) < PASSA + 0.12 and
                                                                                    (p.z > DZ1 - 0.3 or p.z < DZ0 + 0.3))
    postes = [p for p in postes if not vao(p)]
    postes += [Vector((ESCADA[0] - 0.1, 0, DZ1 - 0.1)), Vector((ESCADA[1] + 0.1, 0, DZ1 - 0.1))]
    postes += [Vector((sx * (PASSA + 0.14), 0, z)) for sx in (-1, 1) for z in (DZ1 - 0.1, DZ0 + 0.1)]
    postes.sort(key=lambda p: math.atan2(p.x - 0.0, p.z - 0.2))
    for p in postes:
        poste_cerca(M, mt, p.x, p.z)
    for i, p in enumerate(postes):
        q = postes[(i + 1) % len(postes)]
        meio = Vector(((p.x + q.x) / 2, 0, (p.z + q.z) / 2))
        if (q - p).length > 1.6 or (vao(meio) and abs(p.z - q.z) < 0.05):
            continue
        corda(M, mt["corda"], (p.x, YD + 0.47, p.z), (q.x, YD + 0.47, q.z), flecha=0.12, r=0.035)
    # lanternas nos dois cantos da frente (poste mais alto)
    for x in (DX0 + 0.1, DX1 - 0.1):
        z = DZ1 - 0.1
        M.caixa((x - 0.1, YD + 0.6, z - 0.1), (x + 0.1, YD + 1.05, z + 0.1), mt["tabua"][2], r=0.03)
        X = T(x, YD + 1.05, z) @ Matrix.Diagonal((0.6, 0.6, 0.6, 1.0))
        M.caixa((-0.17, 0.0, -0.17), (0.17, 0.4, 0.17), mt["luz"], r=0.04, M=X)
        for dx in (-0.17, 0.17):
            for dz in (-0.17, 0.17):
                M.caixa((dx - 0.03, -0.02, dz - 0.03), (dx + 0.03, 0.42, dz + 0.03), mt["metal"], r=0.012, seg=1, M=X)
        M.torno([(0.0, 0.4), (0.29, 0.4), (0.25, 0.46), (0.06, 0.62), (0.05, 0.68), (0.0, 0.69)], mt["metal"], seg=4, M=X,
                ang0=math.pi / 4)
        M.moldura(contorno("circ", 0.12, 0), 0.025, 0.025, mt["metal"], M=X @ T(0.0, 0.74, 0.0) @ RY(math.pi / 2), r=0.008)


def escada_pier(M, mt, rng):
    x0, x1 = ESCADA
    n = 4
    z_top, z_bot = DZ1, PIER[2]
    passo = (z_bot - z_top) / n
    for k in range(n):
        y = YD - (YD - YP) * (k + 1) / (n + 1)
        za = z_top + k * passo
        M.caixa((x0 + 0.06, y - 0.07, za + 0.02), (x1 - 0.06, y, za + passo + 0.03), mt["deque"][k % 3], r=0.025)
    for x in (x0 + 0.02, x1 - 0.02):        # banzos
        viga(M, (x, YD - 0.02, z_top - 0.05), (x, YP - 0.05, z_bot + 0.05), 0.07, 0.22, mt["tabua"][2], cima=UPV, r=0.025)
    # pier na agua
    px0, px1, pz0, pz1 = PIER
    n = int(round((px1 - px0) / 0.28))
    for k in range(n):
        a, b = px0 + (px1 - px0) * k / n + 0.01, px0 + (px1 - px0) * (k + 1) / n - 0.01
        M.caixa((a, YP - 0.08, pz0 - rng.uniform(0, 0.04)), (b, YP, pz1 + rng.uniform(0, 0.04)), mt["deque"][rng.randrange(3)],
                r=0.025, seg=1)
    for z in (pz0 + 0.08, pz1 - 0.08):
        M.caixa((px0, YP - 0.22, z - 0.07), (px1, YP - 0.08, z + 0.07), mt["madeira"], r=0.02)
    for x in (px0 + 0.12, px1 - 0.12):
        for z in (pz0 + 0.12, pz1 - 0.12):
            palafita(M, mt, x, z, YP - 0.08, lado=0.2)
    # cabeco de amarrar o barco
    M.cilindro((px0 + 0.2, YP, pz0 + 0.55), 0.07, 0.26, mt["viga"], seg=12, ch=0.02)
    M.torno([(0.1, YP + 0.24), (0.12, YP + 0.27), (0.1, YP + 0.3), (0.0, YP + 0.3)], mt["viga"], seg=12,
            M=T(px0 + 0.2, 0.0, pz0 + 0.55))
    for yy in (YP + 0.1, YP + 0.15):
        M.torno([(0.085, yy - 0.025), (0.105, yy), (0.085, yy + 0.025)], mt["corda"], seg=10, M=T(px0 + 0.2, 0.0, pz0 + 0.55))


def barco(M, mt, rng):
    """barco a remo boiando ao lado do pier, amarrado no cabeco"""
    bx, bz = BARCO
    L, meia, fundo = 2.2, 0.48, 0.34
    n = 14
    quadros, secs = [], []
    for i in range(n + 1):
        t = i / n
        z = bz - L / 2 + L * t
        w = meia * max(0.06, (1 - (2 * t - 1) ** 2) ** 0.55) if t > 0.5 else meia * (0.62 + 0.38 * math.sin(math.pi * t) ** 0.6)
        d = fundo * (0.75 + 0.25 * math.sin(math.pi * t))
        yr = 0.22 + 0.1 * max(0.0, 2 * t - 1) ** 2
        quadros.append((Vector((bx, yr, z)), Vector((1.0, 0.0, 0.0)), UPV))
        secs.append((w, d))
    def secao(k):
        w, d = secs[k]
        fora = [(w * math.cos(math.pi * j / 8), -d * math.sin(math.pi * j / 8)) for j in range(9)]
        dentro = [((w - 0.045) * math.cos(math.pi * j / 8), -(d - 0.045) * math.sin(math.pi * j / 8)) for j in range(8, -1, -1)]
        return fora + dentro
    M.varre(quadros, secao, [mt["barco"][0], mt["barco"][1]], lambda j, k: 0 if j < 9 else 1, tampas=True, fechado=True)
    # borda (verdugo), bancos e remos
    borda = []
    for k in range(n + 1):
        C, _, _ = quadros[k]
        borda.append(C + Vector((secs[k][0] - 0.02, 0.02, 0.0)))
    for sg in (1, -1):
        for a, b in zip(borda, borda[1:]):
            a2, b2 = Vector((bx + sg * (a.x - bx), a.y, a.z)), Vector((bx + sg * (b.x - bx), b.y, b.z))
            viga(M, a2, b2, 0.06, 0.05, mt["madeira"], cima=UPV, r=0.015)
    for zf, w in ((-0.45, 0.42), (0.25, 0.4)):
        M.caixa((bx - w, 0.05, bz + zf - 0.1), (bx + w, 0.1, bz + zf + 0.1), mt["tabua"][1], r=0.02)
    for sg in (1, -1):
        a = Vector((bx + sg * 0.22, 0.14, bz - 0.85))
        b = Vector((bx - sg * 0.05, 0.18, bz + 0.65))
        viga(M, a, b, 0.04, 0.04, mt["tabua"][1], cima=UPV, r=0.015)
        M.caixa((b.x - 0.07, b.y - 0.015, b.z - 0.05), (b.x + 0.07, b.y + 0.015, b.z + 0.32), mt["tabua"][1], r=0.02)
    # corda do barco ate um poste do cais da pista
    corda(M, mt["corda"], (bx + 0.3, 0.3, bz - 0.55), (AMARRA_BARCO[0], AMARRA_BARCO[1], bz - 0.75), flecha=0.12, r=0.022)


def caixote(M, mt, c, lado=0.5, giro=0.0):
    X = T(*c) @ RY(giro)
    h = lado / 2
    M.caixa((-h, 0.0, -h), (h, lado, h), mt["tabua"][1], r=0.02, M=X)
    for s in (-1, 1):
        for eixo in ("x", "z"):
            # quadro e a diagonal de cada face
            if eixo == "z":
                Xf = X @ T(0.0, h, s * (h + 0.012))
            else:
                Xf = X @ T(s * (h + 0.012), h, 0.0) @ RY(math.pi / 2)
            for a, b in (((-h, -h), (h, -h)), ((h, -h), (h, h)), ((h, h), (-h, h)), ((-h, h), (-h, -h))):
                viga(M, Xf @ Vector((a[0] * 0.92, a[1] * 0.92, 0.0)), Xf @ Vector((b[0] * 0.92, b[1] * 0.92, 0.0)), 0.07, 0.03,
                     mt["tabua"][2], cima=(Xf.to_3x3() @ Vector((0.0, 0.0, 1.0))), r=0.01)
            viga(M, Xf @ Vector((-h * 0.85, -h * 0.85, 0.0)), Xf @ Vector((h * 0.85, h * 0.85, 0.0)), 0.07, 0.03, mt["tabua"][2],
                 cima=(Xf.to_3x3() @ Vector((0.0, 0.0, 1.0))), r=0.01)
    M.caixa((-h - 0.01, lado - 0.06, -h - 0.01), (h + 0.01, lado + 0.005, h + 0.01), mt["tabua"][2], r=0.015, M=X)


def barril(M, mt, c, h=0.62, r=0.24):
    x, y, z = c
    perfil = [(0.0, 0.0), (r * 0.82, 0.0), (r * 0.86, 0.02)]
    for i in range(1, 8):
        t = i / 8
        perfil.append((r * (0.86 + 0.14 * math.sin(math.pi * t)), h * t))
    perfil += [(r * 0.86, h), (r * 0.8, h - 0.01), (0.0, h - 0.01)]
    M.torno(perfil, mt["tabua"][0], seg=20, M=T(x, y, z))
    for t in (0.14, 0.4, 0.6, 0.86):
        rr = r * (0.86 + 0.14 * math.sin(math.pi * t)) + 0.008
        M.torno([(rr, h * t - 0.025), (rr + 0.012, h * t), (rr, h * t + 0.025)], mt["metal"], seg=20, M=T(x, y, z))
    M.cilindro((x, y + h - 0.012, z), r * 0.8, 0.012, mt["tabua"][2], seg=16, ch=0.0)


def boia(M, mt, X, r=0.3, t=0.085):
    """boia salva-vidas (anel vermelho e branco) no plano x-y local"""
    n = 8
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        quadros = []
        for k in range(5):
            a = a0 + (a1 - a0) * k / 4
            C = Vector((r * math.cos(a), r * math.sin(a), 0.0))
            N = Vector((math.cos(a), math.sin(a), 0.0))
            quadros.append((C, N, Vector((0.0, 0.0, 1.0))))
        sec = [(t * math.cos(2 * math.pi * j / 10), t * math.sin(2 * math.pi * j / 10)) for j in range(10)]
        M.varre(quadros, lambda k: sec, [mt["boia"][i % 2]], lambda j, k: 0, tampas=True, fechado=True, M=X)
    for a in (0.4, 2.0, 3.5, 5.1):              # cordinha em volta
        p = Vector((r * math.cos(a), r * math.sin(a), 0.0))
        M.torno([(t * 1.08, -0.02), (t * 1.18, 0.0), (t * 1.08, 0.02)], mt["corda"], seg=8,
                M=X @ T(*p) @ RZ(a))


def vara_pescar(M, mt, base, ponta, boia_em):
    base, ponta = Vector(base), Vector(ponta)
    eixo = (ponta - base)
    L = eixo.length
    viga(M, base, base + eixo * 0.25, 0.05, 0.05, mt["metal"], cima=UPV, r=0.02)
    viga(M, base + eixo * 0.25, ponta, 0.026, 0.026, mt["tabua"][1], cima=UPV, r=0.01)
    M.torno([(0.0, -0.03), (0.05, -0.03), (0.05, 0.03), (0.0, 0.03)], mt["metal"], seg=10, M=T(*(base + eixo * 0.18)))
    corda(M, mt["papel"], ponta, (boia_em[0], boia_em[1] + 0.05, boia_em[2]), flecha=0.25, r=0.005, n=10, lados=4)
    M.esfera((boia_em[0], boia_em[1], boia_em[2]), 0.05, mt["boia"][0], seg=10, aneis=6)
    M.esfera((boia_em[0], boia_em[1] + 0.045, boia_em[2]), 0.035, mt["boia"][1], seg=10, aneis=5)


def rolo_corda(M, mt, c, r=0.22):
    x, y, z = c
    for k in range(4):
        rr = r - 0.035 * k
        M.torno([(rr - 0.03, 0.0), (rr, 0.03), (rr - 0.03, 0.06), (rr - 0.06, 0.03), (rr - 0.03, 0.0)], mt["corda"], seg=16,
                M=T(x, y + 0.055 * k * 0.3, z))


def casa(M, mt, rng):
    corpo(M, mt, rng)
    n = telhado(M, mt, rng)
    for sg in (1, -1):
        agua_furtada(M, mt, rng, sg)
    vigas_a(M, mt, ZF, lampiao=True)
    vigas_a(M, mt, ZB)
    # a tora da cumeeira por baixo das capas, de uma empena a outra
    bc.tora(M, mt, (0.0, YR + 0.02, ZB), (0.0, YR + 0.02, ZF), r=0.3, pontas=(False, False), seg=16)
    deque(M, mt, rng)
    escada_pier(M, mt, rng)
    barco(M, mt, rng)
    # coisas no deque
    caixote(M, mt, (-2.35, YD, 2.25), 0.56, 0.12)
    caixote(M, mt, (-2.32, YD + 0.565, 2.25), 0.42, -0.25)
    caixote(M, mt, (-2.5, YD, 1.55), 0.44, 0.4)
    barril(M, mt, (2.35, YD, 2.25))
    barril(M, mt, (2.55, YD, 1.62), h=0.5, r=0.2)
    tmp = Malha()
    bc.vaso_flor(tmp, mt, rng)
    M.anexa(tmp, T(1.15, YD, 1.75) @ Matrix.Diagonal((0.62, 0.62, 0.62, 1.0)))
    tmp = Malha()
    bc.vaso_flor(tmp, mt, random.Random(2))
    M.anexa(tmp, T(-1.05, YD, 1.72) @ RY(0.5) @ Matrix.Diagonal((0.5, 0.5, 0.5, 1.0)))
    rolo_corda(M, mt, (1.5, YD, -2.1))
    boia(M, mt, T(DX1 + 0.04, YD + 0.32, -0.6) @ RY(math.pi / 2))
    boia(M, mt, T(-1.9, YD + 0.32, DZ0 - 0.04) @ RY(math.pi))
    vara_pescar(M, mt, (2.6, YD + 0.05, -2.15), (3.05, YD + 1.0, -2.75), (3.15, 0.02, -2.9))
    return n


def build():
    c = col("COL_Casa")
    limpa(c)
    mt = mats()
    rng = random.Random(21)
    M = Malha()
    n = casa(M, mt, rng)
    o = M.objeto("SM_Casa", c, vivo=42.0)
    # pecas soltas que o jogo espalha nas margens do rio
    soltos = [("SM_Arbusto_" + e.capitalize(), (lambda e_: lambda m_: bc.arbusto(m_, mt, random.Random(3), (1.8, 1.0, 1.0), e_))(e),
               (26.0 + 3.0 * i, 0.0, 0.0)) for i, e in enumerate(bc.ESTILOS)]
    soltos += [
        ("SM_Tufo_Grama", lambda m_: bc.tufo(m_, mt, random.Random(5)), (40.5, 0.0, 0.0)),
        ("SM_Flor", lambda m_: bc.flor_solta(m_, mt), (42.0, 0.0, 0.0)),
        ("SM_Trevo", lambda m_: bc.moita_trevo(m_, mt, random.Random(6)), (43.2, 0.0, 0.0)),
    ]
    extras = {}
    for nome, fn, pos in soltos:
        Mx = Malha()
        fn(Mx)
        e = Mx.objeto(nome, c, vivo=60.0)
        e.location = pos
        extras[nome] = e
    print("CASA DO RIO", n, "telhas;", {x.name: tris(x) for x in [o] + list(extras.values())})
    return o


if __name__ == "__main__":
    build()
