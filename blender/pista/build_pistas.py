# -*- coding: utf-8 -*-
"""
Pecas de pista: reta, curva 90, curva 45, rampa, ponte, ondas (lombadas em serie), ladeira (sobe e desce
para a pista elevada) e loop (giro 360).

Cada peca comeca na origem, no meio da pista, virada para +z (coords do jogo),
e termina em SAIDA[nome] = (x, z, giro). Corte transversal (d = lado, + esquerda):
    |d| < 3,6   asfalto            (topo em NIVEL = 0,30)
    3,6 a 4,2   zebra vermelha e branca
    4,2 a 4,8   faixa de pinos onde o muro de blocos encaixa
"""
import math
import bpy
from mathutils import Vector
from kit import *

L_RETA = 12 * P          # 7,2
RC = 16 * P              # raio da curva no meio da pista (9,6)
L_RAMPA = 12 * P
H_RAMPA = 1.9
L_PONTE = 24 * P         # 14,4
H_PONTE = 1.7
L_LOOP = 24 * P
R_LOOP = 4.2             # raio do loop ate o asfalto
LOOP_ZC = 8.4            # onde o loop toca o chao (meio da volta)
LOOP_X = 1.95            # faixa de entrada (+) e de saida (-) do loop
L_LADEIRA = 24 * P       # a ladeira anda 14,4 para a frente...
H_LADEIRA = 5 * BH       # ...e sobe 3,6 (cinco blocos): a altura da pista elevada do jardim
L_ONDAS = 24 * P
H_ONDAS = 0.42           # altura de cada lombada
N_ONDAS = 4              # quantas lombadas na peca

ASF, ZEB, MURO = 3.6, 4.2, 4.8
ESP = 0.06               # espessura do asfalto

SAIDA = {
    "Reta": (0.0, L_RETA, 0.0),
    "Curva90": (RC, RC, math.pi / 2),
    "Curva45": (RC * (1 - math.cos(math.pi / 4)), RC * math.sin(math.pi / 4), math.pi / 4),
    "Rampa": (0.0, L_RAMPA, 0.0),
    "Ponte": (0.0, L_PONTE, 0.0),
    "Loop": (0.0, L_LOOP, 0.0),
}
UP = Vector((0.0, 1.0, 0.0))


# ------------------------------------------------------------- caminhos
class Caminho:
    """s (metros no meio da pista) -> quadro (C, N, U); passos = quantas fatias para varrer"""

    def __init__(self, comp, f, passos_por_m=0.0):
        self.comp, self.f, self.ppm = comp, f, passos_por_m

    def __call__(self, s):
        return self.f(s)

    def n(self, s0, s1, minimo=1):
        return max(minimo, int(math.ceil(abs(s1 - s0) * self.ppm)))


def reto(comp, altura=None):
    """reta; altura(s) opcional (rampa e ponte): o quadro inclina junto com a subida"""
    def f(s):
        if altura is None:
            return Vector((0.0, 0.0, s)), Vector((1.0, 0.0, 0.0)), UP.copy()
        e = 1e-3
        y = altura(s)
        tg = Vector((0.0, altura(s + e) - altura(s - e), 2 * e)).normalized()
        n = Vector((1.0, 0.0, 0.0))
        return Vector((0.0, y, s)), n, tg.cross(n).normalized()
    return Caminho(comp, f, 0.0 if altura is None else 3.0)


def arco(ang, raio=RC):
    """curva para a esquerda (+x), centro em (raio, 0, 0)"""
    def f(s):
        t = s / raio
        return (Vector((raio - raio * math.cos(t), 0.0, raio * math.sin(t))),
                Vector((math.cos(t), 0.0, -math.sin(t))), UP.copy())
    return Caminho(raio * ang, f, 1.0 / (raio * math.radians(2.0)))


# ------------------------------------------------------------- varredura
def perfil(d0, d1, h0, h1, r=0.035, topo_r=None):
    """retangulo arredondado no plano (d, h); topo_r arredonda so as quinas de cima"""
    rb = min(r, 0.45 * (d1 - d0), 0.45 * (h1 - h0))
    rt = rb if topo_r is None else min(topo_r, 0.45 * (d1 - d0), 0.9 * (h1 - h0))
    pts = []

    def quina(cx, cy, rr, a0):
        for i in range(3):
            a = math.radians(a0 + 45 * i)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))

    quina(d1 - rb, h0 + rb, rb, -90)
    quina(d1 - rt, h1 - rt, rt, 0)
    quina(d0 + rt, h1 - rt, rt, 90)
    quina(d0 + rb, h0 + rb, rb, 180)
    return pts


def faixa(M, cam, s0, s1, d0, d1, h0, h1, m, r=0.035, topo_r=None, n=None):
    """varre um perfil retangular (lado d0..d1, altura h0..h1) entre s0 e s1"""
    sec = perfil(d0, d1, h0, h1, r, topo_r)
    n = n or cam.n(s0, s1)
    quadros = [cam(s0 + (s1 - s0) * k / n) for k in range(n + 1)]
    M.varre(quadros, lambda k: sec, [m], lambda j, k: 0)


def s_no_raio(cam, d, s_centro):
    """numa curva o comprimento muda com o lado; aqui so precisamos de passos uniformes no angulo"""
    return s_centro


def comp_lado(cam, d):
    """comprimento do caminho deslocado d para o lado (curva: muda o raio)"""
    a, b = cam(0.0), cam(cam.comp)
    pa, pb = a[0] + a[1] * d, b[0] + b[1] * d
    if cam.ppm == 0.0:
        return cam.comp
    tot, ant = 0.0, pa
    for k in range(1, 33):
        q = cam(cam.comp * k / 32)
        p = q[0] + q[1] * d
        tot += (p - ant).length
        ant = p
    return tot


def em_trechos(cam, d, passo):
    """divide o caminho em trechos de ~passo metros medidos no lado d -> [(s0, s1)]"""
    n = max(1, round(comp_lado(cam, d) / passo))
    return [(cam.comp * i / n, cam.comp * (i + 1) / n) for i in range(n)]


# ------------------------------------------------------------- materiais
def mats_pista(cor_base="Laranja", cor_asf=None):
    base = plastico(cor_base)
    if cor_asf is None:
        asf = mat("MAT_Asfalto", "#34343F", rug=0.62)
    else:
        asf = mat("MAT_Asfalto_" + cor_base, cor_asf, rug=0.4)
    return dict(base=base, asf=asf, verm=plastico("Vermelho"), bran=plastico("Branco"),
                amar=plastico("Amarelo"), escuro=mat("MAT_Sombra", "#1B1424", rug=0.9))


# ------------------------------------------------------------- camadas
def base(M, cam, mt, s0=None, s1=None, d0=-MURO, d1=MURO):
    s0 = FOLGA if s0 is None else s0
    s1 = cam.comp - FOLGA if s1 is None else s1
    faixa(M, cam, s0, s1, d0 + FOLGA, d1 - FOLGA, 0.0, PH, mt["base"], r=0.04)


def asfalto(M, cam, mt, s0=None, s1=None, larg=ASF, h=None):
    s0 = FOLGA if s0 is None else s0
    s1 = cam.comp - FOLGA if s1 is None else s1
    top = NIVEL if h is None else h
    faixa(M, cam, s0, s1, -larg, larg, top - ESP - 0.02, top, mt["asf"], r=0.02)


def zebras(M, cam, mt, h=NIVEL, alt=0.035, d0=ASF, d1=ZEB, base_h=None):
    """blocos vermelhos e brancos alternados dos dois lados, com junta entre eles"""
    hb = (h - ESP - 0.02) if base_h is None else base_h
    for lado in (1, -1):
        dm = lado * (d0 + d1) / 2
        for i, (a, b) in enumerate(em_trechos(cam, dm, 2 * P)):
            m = mt["verm"] if i % 2 == 0 else mt["bran"]
            lo, hi = (d0, d1) if lado > 0 else (-d1, -d0)
            faixa(M, cam, a + FOLGA, b - FOLGA, lo + 0.01, hi - 0.01, hb, h + alt, m, r=0.02, topo_r=0.05)


def tracejado(M, cam, mt, h=NIVEL, larg=0.09):
    n = max(1, round(cam.comp / (4 * P)))
    per = cam.comp / n
    for i in range(n):
        a = i * per + per * 0.25
        faixa(M, cam, a, a + per * 0.5, -larg, larg, h - 0.01, h + 0.006, mt["bran"], r=0.008,
              n=cam.n(a, a + per * 0.5))


def pinos_borda(M, cam, mt, s0=0.0, s1=None):
    """pinos na faixa do muro, dos dois lados"""
    s1 = cam.comp if s1 is None else s1
    for lado in (1, -1):
        d = lado * (MURO - P / 2)
        n = max(1, round(comp_lado(cam, d) * (s1 - s0) / cam.comp / P))
        for i in range(n):
            s = s0 + (s1 - s0) * (i + 0.5) / n
            C, N, U = cam(s)
            p = C + N * d
            M.pino(p.x, PH, p.z, mt["base"], seg=12)


def pista_plana(M, cam, mt, pinos=True, traco=True):
    base(M, cam, mt)
    asfalto(M, cam, mt)
    zebras(M, cam, mt)
    if traco:
        tracejado(M, cam, mt)
    if pinos:
        pinos_borda(M, cam, mt)


# ------------------------------------------------------------- pecas
def peca_reta(M, mt):
    pista_plana(M, reto(L_RETA), mt)


def peca_curva(M, mt, ang):
    pista_plana(M, arco(ang), mt)


def h_rampa(s):
    t = min(1.0, max(0.0, s / L_RAMPA))
    return NIVEL + H_RAMPA * t ** 1.7


def chevron(M, cam, s, m, h, larg=1.6, braco=0.55):
    """seta amarela (>) apontando para a frente, deitada no asfalto"""
    C, N, U = cam(s)
    Tg = N.cross(U)
    pts = [(-larg, -braco), (0.0, braco * 0.6), (larg, -braco), (larg, -braco + 0.5), (0.0, braco * 0.6 + 0.5),
           (-larg, -braco + 0.5)]
    pts = [(-u, v) for u, v in pts]
    Mx = quadro(C, N, U, Tg)
    M.prisma(pts, h - 0.01, h + 0.008, lambda u, v, w: (u, w, v), m, r=0.0, M=Mx)


def poste(M, a, b, lado, m, esp=0.14):
    """viga quadrada de a ate b (coords do jogo)"""
    a, b = Vector(a), Vector(b)
    Tg = (b - a)
    comp = Tg.length
    Tg.normalize()
    ref = Vector((1.0, 0.0, 0.0)) if abs(Tg.x) < 0.9 else Vector((0.0, 1.0, 0.0))
    N = ref - Tg * ref.dot(Tg)
    N.normalize()
    U = N.cross(Tg)
    Mx = quadro(a, N, Tg, U)          # o "cima" local (y) aponta ao longo da viga
    M.caixa((-esp, 0.0, -esp), (esp, comp, esp), m, r=0.03, M=Mx)


def peca_rampa(M, mt):
    chao = reto(L_RAMPA)
    base(M, chao, mt)
    pinos_borda(M, chao, mt)
    deck = reto(L_RAMPA, h_rampa)
    # tabuleiro: asfalto, laje laranja por baixo e guarda-corpo vermelho e branco
    faixa(M, deck, FOLGA, L_RAMPA - FOLGA, -ASF, ASF, -ESP - 0.02, 0.0, mt["asf"], r=0.02)
    faixa(M, deck, 0.25, L_RAMPA - FOLGA, -ZEB, ZEB, -0.34, -ESP - 0.01, mt["base"], r=0.04)
    zebras(M, deck, mt, h=0.0, alt=0.32, base_h=-0.30)
    for i in range(3):
        chevron(M, deck, 1.8 + i * 1.7, mt["amar"], 0.0)
    # estrutura: pilares nos dois lados, diagonais e o X de tras
    for lado in (1, -1):
        d = lado * 3.85
        xs = [2.4, 4.2, 5.8, L_RAMPA - 0.25]
        topo = [h_rampa(s) - 0.33 for s in xs]
        for s, t in zip(xs, topo):
            if t > PH + 0.15:
                poste(M, (d, PH, s), (d, t, s), lado, mt["base"], esp=0.15)
        for (s0, t0), (s1, t1) in zip(zip(xs, topo), list(zip(xs, topo))[1:]):
            if t0 > PH + 0.15:
                poste(M, (d, PH + 0.1, s0), (d, t1 - 0.05, s1), lado, mt["base"], esp=0.08)
    s, t = L_RAMPA - 0.25, h_rampa(L_RAMPA) - 0.33
    poste(M, (3.85, PH + 0.05, s), (-3.85, t - 0.05, s), 1, mt["base"], esp=0.1)
    poste(M, (-3.85, PH + 0.05, s), (3.85, t - 0.05, s), 1, mt["base"], esp=0.1)
    poste(M, (3.85, PH + 0.3, s), (-3.85, PH + 0.3, s), 1, mt["base"], esp=0.12)


def h_ponte(s):
    t = min(1.0, max(0.0, s / L_PONTE))
    return NIVEL + H_PONTE * (1 - math.cos(2 * math.pi * t)) / 2


def peca_ponte(M, mt):
    chao = reto(L_PONTE)
    pe = 3.0
    for s0, s1 in ((FOLGA, pe), (L_PONTE - pe, L_PONTE - FOLGA)):
        base(M, chao, mt, s0, s1)
        pinos_borda(M, chao, mt, s0, s1)
    deck = reto(L_PONTE, h_ponte)
    faixa(M, deck, FOLGA, L_PONTE - FOLGA, -ASF, ASF, -ESP - 0.02, 0.0, mt["asf"], r=0.02)
    faixa(M, deck, 0.6, L_PONTE - 0.6, -ZEB, ZEB, -0.36, -ESP - 0.01, mt["base"], r=0.04)
    tracejado(M, deck, mt, h=0.0)
    # laterais laranja com o arco vazado
    meio, ab, ah = L_PONTE / 2, 3.9, 1.15
    poly = [(pe - 0.2, 0.0)]
    for i in range(25):
        a = math.pi - math.pi * i / 24
        s = meio + ab * math.cos(a)
        y = min(ah * math.sin(a), h_ponte(s) - 0.62)
        poly.append((s, max(0.0, y)))
    poly.append((L_PONTE - pe + 0.2, 0.0))
    for i in range(24, -1, -1):
        s = (pe - 0.2) + (L_PONTE - 2 * pe + 0.4) * i / 24
        poly.append((s, h_ponte(s) - 0.33))
    poly2 = []
    for p in poly:
        if not poly2 or (Vector(p) - Vector(poly2[-1])).length > 1e-4:
            poly2.append(p)
    for lado in (1, -1):
        d0, d1 = (3.55, ZEB - 0.02) if lado > 0 else (-ZEB + 0.02, -3.55)
        M.prisma(poly2, d0, d1, lambda u, v, w: (w, v, u), mt["base"], r=0.025)
        # pes: blocos 2x2 nas quatro pontas
        for s in (1.2, L_PONTE - 1.2):
            M.tijolo(2, 2, mt["base"], M=T(lado * 3.6, PH, s))
    # guarda-corpo e arco vermelhos
    for lado in (1, -1):
        d = lado * 3.92
        trilho = reto(L_PONTE, lambda s: h_ponte(s) + 0.95)
        faixa(M, trilho, 0.15, L_PONTE - 0.15, d - 0.1, d + 0.1, -0.08, 0.08, mt["verm"], r=0.05,
              n=48)
        arco_y = lambda s: NIVEL + 0.35 + (H_PONTE + 1.55) * math.sin(math.pi * min(1, max(0, s / L_PONTE)))
        arc = reto(L_PONTE, arco_y)
        faixa(M, arc, 0.25, L_PONTE - 0.25, d - 0.13, d + 0.13, -0.13, 0.13, mt["verm"], r=0.06, n=60)
        for i in range(1, 12):
            s = L_PONTE * i / 12
            poste(M, (d, h_ponte(s) - 0.02, s), (d, arco_y(s), s), lado, mt["verm"], esp=0.06)


def loop_quadro(th):
    """ponto do loop (th de 0 a 2pi): sobe, da a volta e desce deslocado para o outro lado"""
    x = LOOP_X - 2 * LOOP_X * (th - math.sin(th)) / (2 * math.pi)
    C = Vector((x, NIVEL + 0.015 + R_LOOP - R_LOOP * math.cos(th), LOOP_ZC + R_LOOP * math.sin(th)))
    e = 1e-3
    x2 = LOOP_X - 2 * LOOP_X * ((th + e) - math.sin(th + e)) / (2 * math.pi)
    C2 = Vector((x2, NIVEL + 0.015 + R_LOOP - R_LOOP * math.cos(th + e), LOOP_ZC + R_LOOP * math.sin(th + e)))
    Tg = (C2 - C).normalized()
    centro = Vector((x, NIVEL + R_LOOP, LOOP_ZC))
    U = centro - C
    U = (U - Tg * U.dot(Tg)).normalized()
    N = U.cross(Tg).normalized()
    return C, N, U


def peca_loop(M, mt):
    chao = reto(L_LOOP)
    pista_plana(M, chao, mt)
    ring = Caminho(2 * math.pi, loop_quadro, 120 / (2 * math.pi))
    a, z, r = 1.32, 1.62, 1.86
    faixa(M, ring, 0.0, 2 * math.pi, -a, a, -ESP, 0.0, mt["asf"], r=0.015)
    faixa(M, ring, 0.0, 2 * math.pi, -r, r, -0.26, -ESP + 0.005, mt["base"], r=0.05)
    for lado in (1, -1):
        lo, hi = (a, z) if lado > 0 else (-z, -a)
        for i, (s0, s1) in enumerate(em_trechos(ring, lado * (a + z) / 2, 2 * P)):
            faixa(M, ring, s0 + 0.004, s1 - 0.004, lo + 0.005, hi - 0.005, -ESP, 0.05,
                  mt["verm"] if i % 2 == 0 else mt["bran"], r=0.015, topo_r=0.04)
        lo, hi = (z, r) if lado > 0 else (-r, -z)
        faixa(M, ring, 0.0, 2 * math.pi, lo, hi, -0.26, 0.3, mt["base"], r=0.04)
    # sapatas: blocos laranja que prendem o loop no chao, nos dois lados
    for lado in (1, -1):
        for s in (LOOP_ZC - 1.8, LOOP_ZC + 1.8):
            M.tijolo(1, 4, mt["base"], M=T(lado * 4.5, PH, s), alt=BH)
            M.tijolo(1, 4, mt["base"], M=T(lado * 4.5, PH + BH, s), alt=BH)
        M.tijolo(1, 2, mt["base"], M=T(lado * 4.5, PH, LOOP_ZC), alt=3 * BH)


# ------------------------------------------------------------- ladeira e ondas
def h_ladeira(s, desce=False):
    """sobe (ou desce) H_LADEIRA em S, saindo e chegando deitada"""
    t = min(1.0, max(0.0, s / L_LADEIRA))
    if desce:
        t = 1.0 - t
    return NIVEL + H_LADEIRA * (1 - math.cos(math.pi * t)) / 2


def h_ondas(s):
    t = min(1.0, max(0.0, s / L_ONDAS))
    return NIVEL + H_ONDAS * (1 - math.cos(2 * math.pi * N_ONDAS * t)) / 2


def pilar_em(M, z, altura, cores=("Azul", "Amarelo", "Vermelho", "Verde"), fase=0, travessa=True):
    """dois pilares de blocos 2x2 (um de cada lado) no ponto z da peca; o topo fica em y = altura"""
    n = max(1, int(altura / BH))
    resto = altura - n * BH
    for lado in (1, -1):
        y = 0.0
        for k in range(n):
            m = plastico(cores[(k + fase + (0 if lado > 0 else 2)) % len(cores)])
            alt = BH + (resto if k == 0 else 0.0)
            M.caixa((lado * 3.6 - P + FOLGA, y, z - P + FOLGA), (lado * 3.6 + P - FOLGA, y + alt, z + P - FOLGA), m, r=0.04, seg=1)
            y += alt
    if travessa and altura > 2.5 * BH:
        M.caixa((-3.6 - P, altura - 2 * BH, z - 0.28), (3.6 + P, altura - 2 * BH + PH, z + 0.28), plastico("Laranja"), r=0.04, seg=1)


def peca_ladeira(M, mt, desce=False):
    """rampa comprida, com corrimao, que leva a pista do chao ate H_LADEIRA (ou de la para o chao)"""
    L = L_LADEIRA
    deck = reto(L, lambda s: h_ladeira(s, desce))
    faixa(M, deck, FOLGA, L - FOLGA, -ASF, ASF, -ESP - 0.02, 0.0, mt["asf"], r=0.02, n=48)
    faixa(M, deck, FOLGA, L - FOLGA, -MURO + FOLGA, MURO - FOLGA, -NIVEL, -ESP - 0.01, mt["base"], r=0.04, n=48)
    zebras(M, deck, mt, h=0.0, alt=0.34, base_h=-NIVEL + 0.02)
    for lado in (1, -1):               # corrimao laranja por fora da zebra
        lo, hi = (ZEB, MURO - 0.05) if lado > 0 else (-MURO + 0.05, -ZEB)
        faixa(M, deck, 0.3, L - 0.3, lo, hi, -NIVEL + 0.02, 0.5, mt["base"], r=0.06, n=48)
    tracejado(M, deck, mt, h=0.0)
    for s in (L / 2 - 2.2, L / 2, L / 2 + 2.2):
        chevron(M, deck, s, mt["amar"], 0.0)
    # pilares de blocos por baixo, onde ja ha altura para eles
    for k, t in enumerate((0.42, 0.62, 0.8, 0.97)):
        s = L * (1 - t if desce else t)
        alt = h_ladeira(s, desce) - NIVEL - 0.02
        if alt > 0.5:
            pilar_em(M, s, alt, fase=k)


def peca_ondas(M, mt):
    """lombadas em serie: o asfalto vira uma fileira de morrinhos pintados de amarelo no alto"""
    L = L_ONDAS
    chao = reto(L)
    base(M, chao, mt)
    pinos_borda(M, chao, mt)
    deck = reto(L, h_ondas)
    fundo = -(H_ONDAS + 0.05)
    faixa(M, deck, FOLGA, L - FOLGA, -ASF, ASF, -ESP - 0.02, 0.0, mt["asf"], r=0.02, n=96)
    faixa(M, deck, FOLGA, L - FOLGA, -ZEB + 0.02, ZEB - 0.02, fundo, -ESP - 0.01, mt["base"], r=0.02, n=96)
    zebras(M, deck, mt, h=0.0, base_h=-ESP - 0.03)
    tracejado(M, deck, mt, h=0.0)
    for k in range(N_ONDAS):
        s = L * (k + 0.5) / N_ONDAS
        for d0, d1 in ((-ASF + 0.25, -0.35), (0.35, ASF - 0.25)):
            faixa(M, deck, s - 0.3, s + 0.3, d0, d1, -0.012, 0.008, mt["amar"], r=0.0, n=6)


# ------------------------------------------------------------- pista na parede
R1_PAR, R2_PAR = 4.0, 3.0      # raios da subida: embaixo (a pista deita na parede) e em cima (entra pela janela)
L_PAREDE = R1_PAR + R2_PAR     # quanto a peca anda para a frente


def s_parede(y0):
    """comprimento do caminho que sobe y0: arco, trecho em pe e arco"""
    return (R1_PAR + R2_PAR) * math.pi / 2 + (y0 - R1_PAR - R2_PAR)


def caminho_parede(y0, desce=False):
    """sai deitada no chao, sobe em pe encostada na parede e deita de novo la em cima, y0 mais alto.
    desce=True e a mesma peca ao contrario: comeca em cima e termina no chao"""
    S = s_parede(y0)
    a1 = R1_PAR * math.pi / 2
    lv = y0 - R1_PAR - R2_PAR
    N = Vector((1.0, 0.0, 0.0))

    def sobe(s):
        s = min(S, max(0.0, s))
        if s < a1:
            t = s / R1_PAR
            C = Vector((0.0, NIVEL + R1_PAR * (1 - math.cos(t)), R1_PAR * math.sin(t)))
            Tg = Vector((0.0, math.sin(t), math.cos(t)))
        elif s < a1 + lv:
            C = Vector((0.0, NIVEL + R1_PAR + (s - a1), R1_PAR))
            Tg = Vector((0.0, 1.0, 0.0))
        else:
            t = (s - a1 - lv) / R2_PAR
            C = Vector((0.0, NIVEL + y0 - R2_PAR + R2_PAR * math.sin(t), R1_PAR + R2_PAR - R2_PAR * math.cos(t)))
            Tg = Vector((0.0, math.cos(t), math.sin(t)))
        return C, N.copy(), Tg.cross(N).normalized()

    def f(s):
        if not desce:
            return sobe(s)
        C, n, U = sobe(S - s)
        return Vector((C.x, C.y, L_PAREDE - C.z)), n, Vector((U.x, U.y, -U.z))

    return Caminho(S, f, 3.0)


def peca_parede(M, mt, y0, desce=False):
    cam = caminho_parede(y0, desce)
    S = cam.comp
    faixa(M, cam, FOLGA, S - FOLGA, -ASF, ASF, -ESP - 0.02, 0.0, mt["asf"], r=0.02)
    faixa(M, cam, FOLGA, S - FOLGA, -MURO + FOLGA, MURO - FOLGA, -NIVEL, -ESP - 0.01, mt["base"], r=0.04)
    zebras(M, cam, mt, h=0.0, alt=0.34, base_h=-NIVEL + 0.02)
    for lado in (1, -1):               # corrimao laranja por fora da zebra
        lo, hi = (ZEB, MURO - 0.05) if lado > 0 else (-MURO + 0.05, -ZEB)
        faixa(M, cam, 0.3, S - 0.3, lo, hi, -NIVEL + 0.02, 0.5, mt["base"], r=0.06)
    tracejado(M, cam, mt, h=0.0)
    a1 = R1_PAR * math.pi / 2
    meio = a1 + (y0 - R1_PAR - R2_PAR) / 2
    for s in (meio - 2.2, meio, meio + 2.2):
        chevron(M, cam, (S - s) if desce else s, mt["amar"], 0.0)
    # garras que prendem a pista na parede
    zp = R1_PAR if not desce else L_PAREDE - R1_PAR
    sg = 1.0 if not desce else -1.0
    for y in (R1_PAR + 3.0, y0 - R2_PAR - 1.2):
        for d in (-2.6, 2.6):
            a, b = sorted((zp + sg * 0.28, zp + sg * 2.4))
            M.caixa((d - 0.7, y, a), (d + 0.7, y + 0.6, b), mt["base"], r=0.08)
            M.caixa((d - 1.0, y - 0.25, zp + sg * 2.4 - 0.12), (d + 1.0, y + 0.85, zp + sg * 2.4 + 0.12), mt["bran"], r=0.08)


def peca_pilar(M, altura, cores=("Azul", "Amarelo", "Vermelho", "Verde")):
    """dois pilares de blocos 2x2 com uma travessa: seguram a pista elevada. O topo fica em y = altura"""
    pilar_em(M, 0.0, altura, cores)


def sob_medida(nome, fn):
    """peca feita na hora para o circuito (reta de um comprimento qualquer, subida de uma altura qualquer...)"""
    c = col("COL_Pistas")
    velho = bpy.data.objects.get("SM_Pista_" + nome)
    if velho is not None:
        me = velho.data
        bpy.data.objects.remove(velho, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    M = Malha()
    fn(M)
    o = M.objeto("SM_Pista_" + nome, c)
    o.location = (-18.0 - 12.0 * (len(c.objects) % 12), MOSTRA_Y - 30.0 - 18.0 * (len(c.objects) // 12), 0.0)
    return o


PECAS = {
    "Reta": peca_reta,
    "Curva90": lambda M, mt: peca_curva(M, mt, math.pi / 2),
    "Curva45": lambda M, mt: peca_curva(M, mt, math.pi / 4),
    "Rampa": peca_rampa,
    "Ponte": peca_ponte,
    "Loop": peca_loop,
    "Ondas": peca_ondas,
    "Ladeira_Sobe": lambda M, mt: peca_ladeira(M, mt, False),
    "Ladeira_Desce": lambda M, mt: peca_ladeira(M, mt, True),
}

# variacoes de cor (base, asfalto) como na folha de referencia
VARIACOES = [("Laranja", None), ("Azul", "#3E6FE8"), ("Verde", "#45C23F"), ("Amarelo", "#F2B31C"),
             ("Roxo", "#8E55F0")]

MOSTRA_Y = 100.0


def build():
    c = col("COL_Pistas")
    cv = col("COL_Pistas_Cores")
    limpa(c)
    limpa(cv)
    feitos = {}
    mt = mats_pista()
    for i, (nome, fn) in enumerate(PECAS.items()):
        M = Malha()
        fn(M, mt)
        o = M.objeto("SM_Pista_" + nome, c)
        o.location = (i * 18.0, MOSTRA_Y, 0.0)
        feitos[nome] = o
    for i, (cor, asf) in enumerate(VARIACOES):
        M = Malha()
        m2 = mats_pista(cor, asf)
        if asf:
            m2["verm"] = m2["base"]
        peca_reta(M, m2)
        o = M.objeto("SM_Pista_Reta_" + cor, cv)
        o.location = (i * 12.0, MOSTRA_Y + 22.0, 0.0)
    print("PISTAS", {n: tris(o) for n, o in feitos.items()})
    return feitos


if __name__ == "__main__":
    build()
