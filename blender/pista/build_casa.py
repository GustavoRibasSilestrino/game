# -*- coding: utf-8 -*-
"""
Cabana de desenho animado em "A" (a frente, com a porta e o deque, olha para +x; a cumeeira corre em x).

Vem de uma folha de referencia: telhado bem em pe de telhas grossas cor de laranja com capas redondas na
cumeeira, duas toras macicas formando um "A" em cada empena (com os aneis do corte aparecendo nas pontas),
lampiao pendurado por uma corrente na ponta da tora da cumeeira, porta de tabuas com moldura de madeira,
parede verde-azulada escura, janela alta acesa no lado, deque grosso com dois degraus e toras por baixo,
vaso de barro com uma flor amarela grandona, trevos cobrindo o alto do telhado e moitas de trevo com
florzinhas brancas pelo gramado.

So um comodo existe por dentro: o quarto, por onde a pista de brinquedo atravessa a casa (entra pela janela
da empena dos fundos e sai pela janela do lado +z).
Tambem cria: arbusto, tufo de grama, flor, moita de trevo, caixa de correio e a cerca.
"""
import math, random
import bpy, bmesh
from mathutils import Vector, Matrix
from kit import *
import build_moveis as moveis

# ----------------------------------------------------------------- medidas
YB = 0.5                                 # altura do deque e do assoalho
CX0, CX1 = -8.5, -3.06                   # a cabana vai de x = -8,5 (fundos) a x = -3,06 (frente, com a porta)
CZ0, CZ = -2.24, 4.5                     # e de z = -2,24 a z = 4,5 (os dois lados, por baixo dos beirais)
ZC, MZ = (CZ0 + CZ) / 2, (CZ - CZ0) / 2  # a cumeeira fica por cima de z = ZC; MZ = meia largura da empena
PAR = 3.45                               # altura das paredes dos lados
INCL = math.tan(math.radians(54.0))      # telhado bem em pe: cai INCL para cada 1 que se afasta da cumeeira
BEI = 0.45                               # beiral (para os lados)
BEI_X = 0.6                              # quanto o telhado avanca alem das empenas
ESP_T = 0.22                             # do topo do telhado ate onde as paredes param
Y_CUME = PAR + 0.35 + INCL * MZ
R_P = MZ + BEI
XA, XB = CX0 - BEI_X, CX1 + BEI_X        # as duas pontas do telhado
TORA_R = 0.2                             # raio das toras do "A"
TORA_Y = Y_CUME - 0.15                   # as toras descem de (TORA_Y, ZC) com a inclinacao do telhado...
R_PE = (TORA_Y - 0.5) / INCL             # ...e vao pisar no chao a esta distancia do meio
X_TORA = (XB + 0.05, XA - 0.05)          # o plano das toras: frente e fundos
PES = [(x, ZC + s * R_PE) for x in X_TORA for s in (1, -1)]       # onde as quatro toras pisam (metros)
DECK_L, DECK_MZ = 1.45, 2.75             # deque da frente: quanto avanca e meia largura
DEGRAU_L, DEGRAU_MZ = 0.4, 0.95          # os dois degraus da porta
CORREIO = (14.35, ZC + 1.6)              # a caixa de correio, ao lado do portao
UPV = Vector((0.0, 1.0, 0.0))

# as duas janelas abertas por onde a pista de brinquedo passa: (centro, largura, altura do meio, altura)
F_XC = -5.3
JAN_Y, JAN_H = 2.05, 1.75
JAN_FRENTE = (F_XC, 2.5)                  # na parede do lado +z (z = CZ), em x = F_XC: por ela a pista sai
JAN_LADO = (0.0, 1.9)                     # na empena dos fundos (x = CX0), em z = 0: por ela a pista entra
PEITORIL = JAN_Y - (JAN_H - 0.12) / 2     # beirada de baixo do vao das duas janelas
# o quarto por tras delas (so esse comodo existe por dentro)
TW = 0.14                                 # espessura da parede
QX0, QX1, QZ0, QZ1, QY0, QY1 = CX0 + TW, CX1 - TW, CZ0 + TW, CZ - TW, YB, 3.05
LAMPADA = ((QX0 + QX1) / 2, 2.5, (QZ0 + QZ1) / 2)       # a lampada do lustre (de onde sai a luz do quarto)
ABAJUR = (QX0 + 2.45, QY0 + 0.84, QZ0 + 0.26)          # abajur do criado-mudo
TAPETE = (-7.1, QY0, 2.55)                              # centro do tapete de brincar


def h_tel(z):
    """altura do topo do telhado por cima de z"""
    return Y_CUME - INCL * abs(z - ZC)


def mats():
    e = lambda n, c, r=0.7: mat("MAT_Casa_" + n, c, rug=r)
    return dict(
        parede=e("Parede", "#2C6F74", 0.85), parede_esc=e("Parede_Rodape", "#225A60", 0.85),
        tij=[e("Tijolo", "#EC7A35"), e("Tijolo_Claro", "#F89B54"), e("Tijolo_Escuro", "#DE6427")],
        pedra=[e("Pedra", "#9896A6", 0.9), e("Pedra_Clara", "#B4B2C0", 0.9), e("Pedra_Escura", "#817F8F", 0.9)],
        telha=[e("Telha", "#EE7A2B", 0.55), e("Telha_Escura", "#D8621F", 0.55), e("Telha_Clara", "#F8933F", 0.55),
               e("Telha_Vinho", "#C5521D", 0.55)],
        forro=e("Forro", "#6B3418", 0.7),
        madeira=e("Madeira_Escura", "#6E3A1C", 0.6), porta=e("Madeira", "#A8622C", 0.55),
        porta_cl=e("Madeira_Clara", "#C27C3C", 0.55),
        tora=e("Madeira_Tora", "#8C5026", 0.7), topo=e("Madeira_Topo", "#E8B777", 0.6),
        vidro=[mat("MAT_Casa_Janela", "#FFB44A", rug=0.2, emis="#FF9A2E", forca=2.8),
               mat("MAT_Casa_Janela_Clara", "#FFD27A", rug=0.2, emis="#FFB84A", forca=3.2)],
        garagem=e("Garagem", "#7C768C", 0.5), garagem_esc=e("Garagem_Escura", "#5E596C", 0.6),
        metal=mat("MAT_Casa_Ferro", "#2B2932", rug=0.4, metal=0.5),
        ouro=mat("MAT_Casa_Ouro", "#F0B93A", rug=0.25, metal=1.0),
        luz=mat("MAT_Casa_Lanterna", "#FFC56A", rug=0.2, emis="#FF9A2A", forca=5.0),
        calha=mat("MAT_Casa_Calha", "#A3A2AD", rug=0.4, metal=0.4),
        folha=[e("Folha", "#4BA332", 0.8), e("Folha_Clara", "#6CC041", 0.8), e("Folha_Escura", "#3A8A2C", 0.8),
               e("Folha_Sombra", "#2C7430", 0.9), e("Folha_Broto", "#A8DC4C", 0.75)],
        petala=[e("Flor_Branca", "#FFFFFF", 0.6), e("Flor_Rosa", "#FF7FB0", 0.6), e("Flor_Vermelha", "#F04438", 0.6),
                e("Flor_Amarela", "#FFD23A", 0.6), e("Flor_Lilas", "#9A8BFF", 0.6), e("Flor_Lilas_Clara", "#C6BCFF", 0.6),
                e("Flor_Rosa_Clara", "#FFB7D4", 0.6)],
        risco=e("Pedra_Risco", "#63617A", 0.95),
        cromo=mat("MAT_Casa_Cromo", "#C9CED6", rug=0.22, metal=1.0), correio_b=e("Correio_Branco", "#F4F2EE", 0.3),
        correio_a=e("Correio_Azul", "#1E5BD6", 0.35), correio_p=e("Correio_Porta", "#E0DED8", 0.5),
        papel=e("Papel", "#FFFFFF", 0.7), bandeira=e("Correio_Bandeira", "#E5281C", 0.35),
        ades=[e("Adesivo_Amarelo", "#FFD91E", 0.4), e("Adesivo_Rosa", "#FF8FCB", 0.4), e("Adesivo_Laranja", "#FF7A2E", 0.4),
              e("Adesivo_Preto", "#2A2A30", 0.5), e("Adesivo_Branco", "#FFFFFF", 0.4)],
        fumo=[e("Fumaca_Escura", "#AFA9BC", 0.95), e("Fumaca_Media", "#D2CDDC", 0.95), e("Fumaca", "#F4F1FA", 0.95)],
        miolo=e("Flor_Miolo", "#F6B91C", 0.5), terra=e("Terra", "#5A3A26", 0.9),
        vaso=e("Vaso", "#D9703A", 0.6), fumaca=e("Fumaca", "#F4F1FA", 0.95),
        correio=e("Correio", "#E23B35", 0.4), tapete=e("Tapete", "#C8382A", 0.9),
        grama=[e("Grama", "#4FA83A", 0.85), e("Grama_Clara", "#7BC84A", 0.85), e("Grama_Escura", "#3B8A2E", 0.85)],
        quarto=e("Quarto", "#BFE3F2", 0.9), quarto_b=e("Quarto_Barra", "#8CC8E8", 0.9), teto=e("Quarto_Teto", "#F7F3EA", 0.9),
        branco=e("Quarto_Branco", "#FBFAF6", 0.55),
        piso=[e("Madeira_Piso", "#C98A4B", 0.5), e("Madeira_Piso_Clara", "#D89C5C", 0.5), e("Madeira_Piso_Escura", "#B5773C", 0.5)],
        colcha=e("Quarto_Colcha", "#3D7BE8", 0.85), tapete_q=e("Tapete_Quarto", "#F2C94C", 0.95),
        vidro_ab=mat("MAT_Casa_Vidro", "#CFEFFB", rug=0.08),
        cerca=[e("Madeira_Cerca", "#C58A4E", 0.6), e("Madeira_Cerca_Clara", "#D9A066", 0.6)],
    )


# ----------------------------------------------------------------- utilidades
def viga(M, a, b, larg, alt, m, cima=UPV, r=0.03):
    """caixa de a ate b (eixo), com secao larg (lado) x alt (cima)"""
    a, b = Vector(a), Vector(b)
    Tg = b - a
    comp = Tg.length
    Tg.normalize()
    U = Vector(cima) - Tg * Vector(cima).dot(Tg)
    if U.length < 1e-6:
        U = Vector((1.0, 0.0, 0.0)) - Tg * Tg.x
    U.normalize()
    N = U.cross(Tg)
    M.caixa((-larg / 2, -alt / 2, 0.0), (larg / 2, alt / 2, comp), m, r=r, M=quadro(a, N, U, Tg))


class Parede:
    """uma face da casa. Sistema local: u = direita de quem olha de fora, y = cima, s = para fora"""

    def __init__(self, face, plano):
        self.face, self.plano = face, plano
        e, sg = face[1], (1 if face[0] == "+" else -1)
        if e == "z":
            self.X = T(0.0, 0.0, plano) @ RY(0.0 if sg > 0 else math.pi)
        else:
            self.X = T(plano, 0.0, 0.0) @ RY(math.pi / 2 * sg)

    def cx(self, M, u0, y0, u1, y1, s0, s1, m, r=0.03, seg=2):
        M.caixa((u0, y0, s0), (u1, y1, s1), m, r=r, seg=seg, M=self.X)

    def em(self, u, y, s=0.0):
        return self.X @ T(u, y, s)


def tora(M, mt, a, b, r=TORA_R, pontas=(True, True), seg=14):
    """tora rolica de a ate b; nas pontas pedidas aparece o corte claro com os aneis da madeira"""
    a, b = Vector(a), Vector(b)
    eixo = b - a
    comp = eixo.length
    eixo.normalize()
    ref = UPV if abs(eixo.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    ref = (ref - eixo * ref.dot(eixo)).normalized()
    N = ref.cross(eixo)
    X = quadro(a, N, eixo, N.cross(eixo))
    c = min(0.04, r * 0.25)
    M.torno([(0.0, 0.0), (r - c, 0.0), (r, c), (r, comp - c), (r - c, comp), (0.0, comp)], mt["tora"], seg=seg, M=X)
    for tem, y, sg in ((pontas[0], 0.0, -1.0), (pontas[1], comp, 1.0)):
        if not tem:
            continue
        y0, y1 = sorted((y, y + sg * 0.014))
        M.torno([(0.0, y0), (r * 0.86, y0), (r * 0.86, y1), (0.0, y1)], mt["topo"], seg=seg, M=X)
        for q in (0.3, 0.58):                # aneis
            ya, yb = sorted((y + sg * 0.014, y + sg * 0.022))
            M.torno([(r * q - 0.014, ya), (r * q + 0.014, ya), (r * q + 0.014, yb), (r * q - 0.014, yb), (r * q - 0.014, ya)],
                    mt["madeira"], seg=seg, M=X)


def trevinho(M, c, n, t, raio, m, sombra=None):
    """um trevo de tres folhas deitado no plano de normal n (t = uma direcao qualquer desse plano)"""
    n = Vector(n).normalized()
    t = Vector(t) - n * Vector(t).dot(n)
    t = t.normalized() if t.length > 1e-4 else tang(n, random)
    s = n.cross(t)
    c = Vector(c)
    for k in range(3):
        a = 2.0944 * k
        d = t * math.cos(a) + s * math.sin(a)
        l = n.cross(d)
        p = lambda u, v, h=0.0: c + d * (u * raio) + l * (v * raio) + n * (h * raio)
        M.cru([p(0.05, 0.0), p(0.5, -0.42, 0.1), p(0.95, -0.3, 0.14), p(0.8, 0.0, 0.05), p(0.95, 0.3, 0.14), p(0.5, 0.42, 0.1)],
              [(0, 1, 2, 3), (0, 3, 4, 5)], m, normal=sombra if sombra is not None else n)


def desloca(pts, u, y):
    return [(a + u, b + y) for a, b in pts]


def encolhe(tipo, w, h, d, rc):
    return contorno(tipo, w - 2 * d, h - 2 * d, max(0.02, rc - d))


# ----------------------------------------------------------------- telhado
def quadro_sup(S, u, r, e=0.04):
    """quadro local de uma superficie S(u, r): D = sobe o telhado, n = normal para cima"""
    p = S(u, r)
    D = (S(u, r - e) - S(u, r + e)).normalized()          # r menor = mais perto da cumeeira
    a = (S(u + e, r) - S(u - e, r)).normalized()
    n = D.cross(a)
    if n.y < 0:
        n = -n
    return p, n.cross(D), n, D


def telhas(M, mt, rng, S, u0, u1, R, vis=lambda p: True, tw=0.72, rh=0.5, esp=0.13, ch=0.045):
    """cobre a superficie S(u, r) (r = 0 na cumeeira, R no beiral) com telhas gordas, do beiral para cima"""
    um = (u0 + u1) / 2
    n = 80
    rs = [R - R * i / n for i in range(n + 1)]
    arc = [0.0]
    for i in range(n):
        arc.append(arc[-1] + (S(um, rs[i + 1]) - S(um, rs[i])).length)
    Ls = arc[-1]

    def r_em(s):
        s = min(max(s, 0.0), Ls)
        for i in range(n):
            if arc[i + 1] >= s:
                t = (s - arc[i]) / max(1e-9, arc[i + 1] - arc[i])
                return rs[i] + (rs[i + 1] - rs[i]) * t
        return 0.0

    linhas = max(1, int(round(Ls / rh)))
    passo = Ls / linhas
    cont = 0
    for k in range(linhas):
        r0, r1 = r_em(k * passo - 0.03), r_em((k + 1) * passo + 0.14)
        u = u0 - ((k % 2) * tw / 2 + rng.uniform(0.0, 0.08))
        while u < u1:
            ua, ub = max(u0, u), min(u1, u + tw)
            u += tw
            if ub - ua < 0.22:
                continue
            uc = (ua + ub) / 2
            p, q = S(uc, r0), S(uc, r1)
            if not vis((p + q) / 2):
                continue
            c, N, nn, D = quadro_sup(S, uc, (r0 + r1) / 2)
            comp = (q - p).length
            D = (q - p).normalized()
            N = nn.cross(D).normalized()
            nn = D.cross(N)
            w = (ub - ua) / 2 - 0.02
            cai = rng.uniform(0.0, 0.07)
            Mx = quadro(q, N, nn, D) @ RX(0.085 + rng.uniform(-0.015, 0.02)) @ RZ(rng.uniform(-0.02, 0.02)) \
                @ T(0.0, 0.0, -comp)
            M.caixa((-w, 0.0, -cai), (w, esp + rng.uniform(0.0, 0.035), comp), mt["telha"][rng.choice((0, 0, 1, 2, 2, 3))],
                    r=ch, seg=1, M=Mx)
            cont += 1
    return cont


def laje(M, S, u0, u1, R, m, esp=0.16, nu=14, nr=12, fundo=0.02):
    """forro de madeira por baixo das telhas (da a espessura do beiral)"""
    bm = bmesh.new()
    top, bot = {}, {}
    for i in range(nu + 1):
        for j in range(nr + 1):
            u, r = u0 + (u1 - u0) * i / nu, R * j / nr
            p, N, n, D = quadro_sup(S, u, max(0.02, min(R - 0.02, r)))
            p = S(u, r)
            top[i, j] = bm.verts.new(p - n * fundo)
            bot[i, j] = bm.verts.new(p - n * (fundo + esp))
    for i in range(nu):
        for j in range(nr):
            bm.faces.new([top[i, j], top[i + 1, j], top[i + 1, j + 1], top[i, j + 1]])
            bm.faces.new([bot[i, j + 1], bot[i + 1, j + 1], bot[i + 1, j], bot[i, j]])
    for i in range(nu):
        for j in (0, nr):
            bm.faces.new([top[i, j], bot[i, j], bot[i + 1, j], top[i + 1, j]])
    for j in range(nr):
        for i in (0, nu):
            bm.faces.new([top[i, j], top[i, j + 1], bot[i, j + 1], bot[i, j]])
    M.junta(bm, [m])


def cumeeira(M, mt, rng, pts, r=0.2):
    """capas arredondadas e gordinhas ao longo da cumeeira (lista de pontos)"""
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        eixo = b - a
        comp = eixo.length
        eixo.normalize()
        ref = (UPV - eixo * UPV.dot(eixo)).normalized()
        N = ref.cross(eixo)
        Mx = quadro(a - eixo * 0.04, N, eixo, N.cross(eixo)) @ RX(0.0)
        rr = r + rng.uniform(-0.015, 0.02)
        perfil = [(0.0, 0.0), (rr - 0.05, 0.0), (rr, 0.05), (rr + 0.02, comp), (rr - 0.03, comp + 0.06), (0.0, comp + 0.06)]
        M.torno(perfil, mt["telha"][(1, 3, 0)[i % 3]], seg=14, M=Mx)


def trevo_telhado(M, mt, rng, lados):
    """trevos e hera cobrindo o alto do telhado: uma manta escura por baixo, trevos por cima e linguas escorrendo
    pelos dois lados. lados = as duas superficies S(u, r) do telhado"""
    fl = mt["folha"]
    alt = 0.25                               # a manta fica por cima das telhas
    u0, u1 = XA + 0.02, XB - 0.02
    nu, nr = 44, 4
    topo = {}
    for S in lados:
        f1, f2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)

        def borda(u, f1=f1, f2=f2):
            t = (u - u0) / (u1 - u0)
            fim = max(0.0, min(1.0, t / 0.1, (1 - t) / 0.1))
            return (1.15 + 0.5 * math.sin(u * 2.1 + f1) + 0.32 * math.sin(u * 5.3 + f2)) * fim ** 0.6

        n = quadro_sup(S, (u0 + u1) / 2, 1.0)[2]
        desce = (S(u0, 1.0) - S(u0, 0.0)).normalized()
        vs, fs = [], []
        for i in range(nu + 1):
            u = u0 + (u1 - u0) * i / nu
            b = borda(u)
            for j in range(nr + 1):
                vs.append(S(u, b * j / nr) + n * (alt * (1.0 if j < nr else 0.3)))
        k0 = (nu // 2) * (nr + 1)             # (no meio: nas pontas a manta fecha num ponto)
        vira = (vs[k0 + nr + 1] - vs[k0]).cross(vs[k0 + 1] - vs[k0]).dot(n) < 0
        for i in range(nu):
            for j in range(nr):
                a = i * (nr + 1) + j
                q = (a, a + nr + 1, a + nr + 2, a + 1)
                fs.append(q[::-1] if vira else q)
        M.cru(vs, fs, fl[3], normal=n)
        topo[id(S)] = [vs[i * (nr + 1)] for i in range(nu + 1)]
        luz = n * 0.75 + UPV * 0.25
        for _ in range(430):                 # os trevos
            u = rng.uniform(u0, u1)
            b = borda(u)
            if b < 0.05:
                continue
            r = max(0.0, b * rng.random() ** 0.75 + rng.uniform(-0.04, 0.12))
            c = S(u, r) + n * (alt + rng.uniform(0.005, 0.05))
            trevinho(M, c, (n + tang(n, rng) * rng.uniform(0.0, 0.35)).normalized(), tang(n, rng), rng.uniform(0.11, 0.2),
                     fl[rng.choice((0, 0, 1, 1, 4, 2))], sombra=luz)
        for _ in range(9):                   # linguas de hera escorrendo pelas telhas
            u = rng.uniform(u0 + 0.5, u1 - 0.5)
            r, du = borda(u), 0.0
            for k in range(rng.randrange(3, 8)):
                r += rng.uniform(0.11, 0.17)
                du += rng.uniform(-0.07, 0.07)
                c = S(u + du, r) + n * (alt - 0.02)
                M.folha(c - desce * 0.02, desce + tang(n, rng) * 0.5, n, rng.uniform(0.16, 0.24), rng.uniform(0.1, 0.15),
                        fl[rng.choice((0, 1, 2))], sombra=luz)
                if rng.random() < 0.6:
                    trevinho(M, c + n * 0.02, n, tang(n, rng), rng.uniform(0.08, 0.13), fl[rng.choice((1, 4))], sombra=luz)
    # por cima da cumeeira: um lombo de folhas ligando as duas mantas
    a, b = topo[id(lados[0])], topo[id(lados[1])]
    vs, fs = [], []
    for i in range(nu + 1):
        t = i / nu
        fim = max(0.0, min(1.0, t / 0.1, (1 - t) / 0.1)) ** 0.6
        meio = Vector(((a[i].x + b[i].x) / 2, Y_CUME + 0.05 + 0.36 * fim, ZC))
        vs += [a[i], meio, b[i]]
    for i in range(nu):
        k = 3 * i
        fs += [(k, k + 1, k + 4, k + 3), (k + 1, k + 2, k + 5, k + 4)]
    if (vs[3] - vs[0]).cross(vs[1] - vs[0]).y > 0:
        fs = [f[::-1] for f in fs]
    M.cru(vs, fs, fl[3], normal=(0.0, 1.0, 0.0))
    for _ in range(150):
        u = rng.uniform(u0 + 0.5, u1 - 0.5)
        c = Vector((u, Y_CUME + 0.43 + rng.uniform(-0.03, 0.02), ZC + rng.uniform(-0.16, 0.16)))
        c.y -= abs(c.z - ZC) * 0.9
        nn = (UPV + Vector((0.0, 0.0, (c.z - ZC) * 3.0)) + tang(UPV, rng) * 0.2).normalized()
        trevinho(M, c, nn, tang(nn, rng), rng.uniform(0.12, 0.2), fl[rng.choice((0, 1, 1, 4))], sombra=UPV)


# ----------------------------------------------------------------- aberturas
def janela_aberta(M, mt, P, u, y, w, h, fr=0.2):
    """janela escancarada: moldura em U (sem a travessa de baixo, por onde a pista passa) e as duas folhas
    abertas para fora, quase encostadas na parede"""
    X = P.em(u, y)
    cont = contorno("ret", w, h, 0.16)
    n = 6
    pts = [(w / 2, -h / 2 - 0.12)] + cont[n:len(cont) - n] + [(-w / 2, -h / 2 - 0.12)]
    quadros = []
    for i, p in enumerate(pts):
        a = Vector((*pts[max(0, i - 1)], 0.0))
        b = Vector((*pts[min(len(pts) - 1, i + 1)], 0.0))
        t = (b - a).normalized()
        quadros.append((Vector((*p, 0.0)), Vector((-t.y, t.x, 0.0)), Vector((0.0, 0.0, 1.0))))
    sec = perfil_ret(-fr / 2, fr / 2, 0.0, 0.2, 0.055)
    M.varre(quadros, lambda k: sec, [mt["madeira"]], lambda j, k: 0, M=X)
    lw, hi = (w - fr) / 2 - 0.03, h - fr - 0.04
    for sg in (1, -1):
        Xl = X @ T(sg * (w / 2 - fr / 2), 0.0, 0.2) @ RY(-sg * math.radians(22))
        cx = lambda a0, y0, a1, y1, s0, s1, m, r=0.025: M.caixa((min(sg * a0, sg * a1), y0, s0), (max(sg * a0, sg * a1), y1, s1),
                                                              m, r=r, seg=1, M=Xl)
        cx(0.0, -hi / 2, 0.09, hi / 2, 0.0, 0.07, mt["madeira"])
        cx(lw - 0.09, -hi / 2, lw, hi / 2, 0.0, 0.07, mt["madeira"])
        for yy in (-hi / 2, -0.045, hi / 2 - 0.09):
            cx(0.0, yy, lw, yy + 0.09, 0.0, 0.07, mt["madeira"])
        cx(0.06, -hi / 2 + 0.06, lw - 0.06, hi / 2 - 0.06, 0.025, 0.045, mt["vidro_ab"], r=0.0)
        M.esfera((sg * (lw - 0.045), -0.25, 0.1), 0.045, mt["ouro"], seg=10, aneis=6, M=Xl)


def quad(M, m, pts, fora, plano=True):
    """um quadrilatero virado para "fora" """
    n = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[3]) - Vector(pts[0]))
    M.cru(pts, [(0, 1, 2, 3)] if n.dot(Vector(fora)) > 0 else [(3, 2, 1, 0)], m, normal=tuple(fora) if plano else None)


def painel(M, m, f, us, v0, v1, fora, furos=()):
    """parede em grade no plano (u, v): f(u, v) -> ponto; v0 e v1 = base e topo (numero ou funcao de u);
    furos = [(ua, ub, va, vb)] ficam vazados; fora = para onde a parede olha"""
    fn = lambda g: g if callable(g) else (lambda u, g=g: g)
    v0, v1 = fn(v0), fn(v1)
    us = sorted(set([round(u, 6) for u in us] + [round(a, 6) for fu in furos for a in fu[:2]]))
    for ua, ub in zip(us, us[1:]):
        tiras, lo = [], v0
        for a, b, va, vb in sorted(furos, key=lambda q: q[2]):
            if a - 1e-6 <= ua and ub <= b + 1e-6:
                tiras.append((lo, fn(va)))
                lo = fn(vb)
        tiras.append((lo, v1))
        for g0, g1 in tiras:
            if g1(ua) - g0(ua) < 1e-5 and g1(ub) - g0(ub) < 1e-5:
                continue
            quad(M, m, [f(ua, g0(ua)), f(ub, g0(ub)), f(ub, g1(ub)), f(ua, g1(ua))], fora)


def furo_janela(centro, w):
    return (centro - (w - 0.12) / 2, centro + (w - 0.12) / 2, PEITORIL, JAN_Y + (JAN_H - 0.12) / 2)


def corpo_cabana(M, mt):
    """as quatro paredes da cabana, com o vao das duas janelas abertas; as empenas sobem ate o telhado"""
    m = mt["parede"]
    xs = [CX0 + (CX1 - CX0) * i / 8 for i in range(9)]
    zs = [CZ0 + (CZ - CZ0) * i / 12 for i in range(13)]
    topo = lambda z: h_tel(z) - ESP_T
    lado = topo(CZ)
    painel(M, m, lambda u, v: (u, v, CZ), xs, 0.2, lado, (0, 0, 1), [furo_janela(*JAN_FRENTE)])
    painel(M, m, lambda u, v: (u, v, CZ0), xs, 0.2, lado, (0, 0, -1))
    painel(M, m, lambda u, v: (CX0, v, u), zs, 0.2, topo, (-1, 0, 0), [furo_janela(*JAN_LADO)])
    painel(M, m, lambda u, v: (CX1, v, u), zs, 0.2, topo, (1, 0, 0))


def quarto(M, mt, rng):
    """o quarto de crianca atras das janelas abertas: e por ele que a pista atravessa a casa"""
    ff, fe = furo_janela(*JAN_FRENTE), furo_janela(*JAN_LADO)
    xs = [QX0 + (QX1 - QX0) * i / 6 for i in range(7)]
    zs = [QZ0 + (QZ1 - QZ0) * i / 8 for i in range(9)]
    barra = QY0 + 0.95
    for m, y0, y1 in ((mt["quarto_b"], QY0, barra), (mt["quarto"], barra, QY1)):
        cf = [(a, b, max(c, y0), min(d, y1)) for a, b, c, d in (ff,) if c < y1 and d > y0]
        ce = [(a, b, max(c, y0), min(d, y1)) for a, b, c, d in (fe,) if c < y1 and d > y0]
        painel(M, m, lambda u, v: (u, v, QZ1), xs, y0, y1, (0, 0, -1), cf)
        painel(M, m, lambda u, v: (u, v, QZ0), xs, y0, y1, (0, 0, 1))
        painel(M, m, lambda u, v: (QX0, v, u), zs, y0, y1, (1, 0, 0), ce)
        painel(M, m, lambda u, v: (QX1, v, u), zs, y0, y1, (-1, 0, 0))
    quad(M, mt["teto"], [(QX0, QY1, QZ0), (QX1, QY1, QZ0), (QX1, QY1, QZ1), (QX0, QY1, QZ1)], (0, -1, 0))
    # assoalho de tabuas
    z, k = QZ0, 0
    while z < QZ1 - 1e-6:
        zb = min(QZ1, z + 0.24)
        x = QX0 - rng.uniform(0.0, 1.2)
        while x < QX1:
            xb = min(QX1, x + rng.uniform(1.3, 2.1))
            xa = max(QX0, x)
            if xb - xa > 0.02:
                quad(M, mt["piso"][(k + rng.randrange(3)) % 3], [(xa + 0.004, QY0, z + 0.004), (xb - 0.004, QY0, z + 0.004),
                                                               (xb - 0.004, QY0, zb - 0.004), (xa + 0.004, QY0, zb - 0.004)], (0, 1, 0))
            x = xb
            k += 1
        z = zb
    quad(M, mt["madeira"], [(QX0, QY0 - 0.01, QZ0), (QX1, QY0 - 0.01, QZ0), (QX1, QY0 - 0.01, QZ1), (QX0, QY0 - 0.01, QZ1)], (0, 1, 0))
    # espessura da parede no vao das janelas
    a, b, c, d = ff
    for pts, fora in (([(a, c, QZ1), (b, c, QZ1), (b, c, CZ), (a, c, CZ)], (0, 1, 0)),
                      ([(a, d, QZ1), (b, d, QZ1), (b, d, CZ), (a, d, CZ)], (0, -1, 0)),
                      ([(a, c, QZ1), (a, d, QZ1), (a, d, CZ), (a, c, CZ)], (1, 0, 0)),
                      ([(b, c, QZ1), (b, d, QZ1), (b, d, CZ), (b, c, CZ)], (-1, 0, 0))):
        quad(M, mt["branco"], pts, fora)
    a, b, c, d = fe
    for pts, fora in (([(QX0, c, a), (QX0, c, b), (CX0, c, b), (CX0, c, a)], (0, 1, 0)),
                      ([(QX0, d, a), (QX0, d, b), (CX0, d, b), (CX0, d, a)], (0, -1, 0)),
                      ([(QX0, c, a), (QX0, d, a), (CX0, d, a), (CX0, c, a)], (0, 0, 1)),
                      ([(QX0, c, b), (QX0, d, b), (CX0, d, b), (CX0, c, b)], (0, 0, -1))):
        quad(M, mt["branco"], pts, fora)
    # rodape e a faixa que separa as duas cores da parede
    for y0, y1, s in ((QY0, QY0 + 0.13, 0.035), (barra - 0.035, barra + 0.035, 0.025)):
        M.caixa((QX0, y0, QZ0), (QX1, y1, QZ0 + s), mt["branco"], r=0.01, seg=1)
        M.caixa((QX1 - s, y0, QZ0), (QX1, y1, QZ1), mt["branco"], r=0.01, seg=1)
        M.caixa((QX0, y0, QZ1 - s), (ff[0] - 0.1, y1, QZ1), mt["branco"], r=0.01, seg=1)
        M.caixa((ff[1] + 0.1, y0, QZ1 - s), (QX1, y1, QZ1), mt["branco"], r=0.01, seg=1)
        M.caixa((QX0, y0, QZ0), (QX0 + s, y1, fe[0] - 0.1), mt["branco"], r=0.01, seg=1)
        M.caixa((QX0, y0, fe[1] + 0.1), (QX0 + s, y1, QZ1), mt["branco"], r=0.01, seg=1)
    # moveis das referencias: cama no canto do fundo, criado-mudo com abajur, estante e armario
    mm = moveis.mats()
    moveis.cama(M, mm, T(QX0 + 0.03, QY0, QZ0 + 0.03 + 0.64) @ RY(math.pi / 2))
    cx, cz = ABAJUR[0], ABAJUR[2]
    M.caixa((cx - 0.24, QY0, cz - 0.22), (cx + 0.24, QY0 + 0.52, cz + 0.22), mm["mad"], r=0.03)
    M.caixa((cx - 0.17, QY0 + 0.28, cz + 0.2), (cx + 0.17, QY0 + 0.46, cz + 0.255), mm["cl"], r=0.02, seg=1)
    M.esfera((cx, QY0 + 0.37, cz + 0.27), 0.025, mm["ferro"], seg=10, aneis=6)
    M.cilindro((cx, QY0 + 0.52, cz), 0.09, 0.04, mt["metal"], seg=12)
    M.cilindro((cx, QY0 + 0.55, cz), 0.018, 0.2, mt["metal"], seg=8, ch=0.0)
    M.torno([(0.0, QY0 + 0.72), (0.17, QY0 + 0.72), (0.1, QY0 + 0.95), (0.0, QY0 + 0.95)], mt["luz"], seg=14, M=T(cx, 0.0, cz))
    moveis.estante(M, mm, rng, T(-4.92, QY0, QZ0 + 0.02))
    moveis.armario(M, mm, T(QX1 - 0.02, QY0, QZ0 + 0.82) @ RY(-math.pi / 2))
    # porta (fechada) para o resto da casa
    pa, pb = ZC - 0.5, ZC + 0.5
    M.caixa((QX1 - 0.05, QY0, pa), (QX1 - 0.005, QY0 + 2.08, pb), mt["branco"], r=0.02, seg=1)
    M.caixa((QX1 - 0.07, QY0 + 0.1, pa + 0.1), (QX1 - 0.04, QY0 + 0.95, pb - 0.1), mt["teto"], r=0.02, seg=1)
    M.caixa((QX1 - 0.07, QY0 + 1.05, pa + 0.1), (QX1 - 0.04, QY0 + 1.98, pb - 0.1), mt["teto"], r=0.02, seg=1)
    M.esfera((QX1 - 0.1, QY0 + 1.0, pa + 0.11), 0.04, mt["ouro"], seg=10, aneis=6)
    # bau de brinquedos, tapete, torre de blocos e bola
    M.caixa((QX1 - 0.8, QY0, 2.7), (QX1 - 0.06, QY0 + 0.42, 3.9), mt["correio"], r=0.05)
    M.caixa((QX1 - 0.83, QY0 + 0.4, 2.67), (QX1 - 0.04, QY0 + 0.52, 3.93), mt["correio_a"], r=0.05)
    M.caixa((QX1 - 0.86, QY0 + 0.2, 3.2), (QX1 - 0.8, QY0 + 0.32, 3.4), mt["ouro"], r=0.02, seg=1)
    # tapete de estradinha com os brinquedos
    Xt = T(*TAPETE)
    moveis.tapete(M, mm, rng, Xt)
    moveis.brinquedos(M, mm, rng, Xt)
    # quadros em cima da cama e o lustre pendurado no meio do quarto
    for x, w, h, m in ((QX0 + 0.85, 0.6, 0.75, mt["correio_a"]), (QX0 + 1.7, 0.75, 0.55, mt["tapete_q"])):
        M.caixa((x - w / 2 - 0.05, 2.1 - h / 2 - 0.05, QZ0), (x + w / 2 + 0.05, 2.1 + h / 2 + 0.05, QZ0 + 0.04), mm["mad"], r=0.02, seg=1)
        M.caixa((x - w / 2, 2.1 - h / 2, QZ0 + 0.03), (x + w / 2, 2.1 + h / 2, QZ0 + 0.05), m, r=0.0)
    lx, ly, lz = LAMPADA
    M.cilindro((lx, QY1 - 0.04, lz), 0.09, 0.04, mt["branco"], seg=14)
    M.cilindro((lx, ly + 0.1, lz), 0.012, QY1 - ly - 0.12, mt["metal"], seg=8, ch=0.0)
    M.torno([(0.3, ly - 0.07), (0.31, ly - 0.06), (0.06, ly + 0.2), (0.04, ly + 0.2), (0.04, ly + 0.17), (0.285, ly - 0.06), (0.3, ly - 0.07)],
            mt["tapete_q"], seg=20, M=T(lx, 0.0, lz))
    M.esfera((lx, ly, lz), 0.085, mt["luz"], seg=16, aneis=10)


def janela(M, mt, P, u, y, w, h, tipo="ret", peitoril=True, verga=True, cruz=(2, 2), fr=0.2):
    """moldura larga e arredondada, vidros acesos em dois tons e travessas"""
    X = P.em(u, y)
    rc = 0.16
    if tipo == "circ":
        h = w
    cont = contorno(tipo, w, h, rc)
    M.moldura(cont, fr, 0.2, mt["madeira"], M=X, r=0.055)
    dentro = encolhe(tipo, w, h, fr / 2 - 0.02, rc) if tipo != "circ" else contorno("circ", w - fr + 0.04, 0)
    M.prisma(dentro, 0.03, 0.06, lambda a, b, c: (a, b, c), mt["vidro"][0], M=X)
    wi, hi = w - fr, h - fr
    nx, ny = cruz
    if tipo == "ret":
        for i in range(nx):
            for j in range(ny):
                a0, a1 = -wi / 2 + wi * i / nx, -wi / 2 + wi * (i + 1) / nx
                b0, b1 = -hi / 2 + hi * j / ny, -hi / 2 + hi * (j + 1) / ny
                M.caixa((a0 + 0.05, b0 + 0.05, 0.05), (a1 - 0.05, b1 - 0.05, 0.085), mt["vidro"][(i + j + 1) % 2],
                        r=0.03, seg=1, M=X)
    alt_cruz = hi if tipo != "arco" else hi - 0.04
    for i in range(1, nx):
        a = -wi / 2 + wi * i / nx
        M.caixa((a - 0.055, -hi / 2 - 0.02, 0.05), (a + 0.055, -hi / 2 + alt_cruz + 0.02, 0.17), mt["madeira"], r=0.03, M=X)
    for j in range(1, ny):
        b = -hi / 2 + hi * j / ny
        M.caixa((-wi / 2 - 0.02, b - 0.055, 0.05), (wi / 2 + 0.02, b + 0.055, 0.17), mt["madeira"], r=0.03, M=X)
    if peitoril:
        M.caixa((-w / 2 - 0.3, -h / 2 - 0.3, -0.02), (w / 2 + 0.3, -h / 2 - 0.06, 0.4), mt["madeira"], r=0.07, M=X)
        for s in (-1, 1):       # maos-francesas
            M.caixa((s * (w / 2 - 0.05) - 0.07, -h / 2 - 0.55, -0.02), (s * (w / 2 - 0.05) + 0.07, -h / 2 - 0.25, 0.22),
                    mt["madeira"], r=0.04, M=X)
    if verga and tipo == "ret":
        M.caixa((-w / 2 - 0.38, h / 2 + 0.05, -0.02), (w / 2 + 0.38, h / 2 + 0.4, 0.3), mt["madeira"], r=0.08, M=X)


def flor(M, mt, X, m_pet, r=0.07):
    """margarida: 6 petalas em volta do miolo; o eixo y local aponta para fora da flor"""
    for j in range(6):
        a = 2 * math.pi * j / 6
        M.esfera((r * 1.15 * math.cos(a), 0.0, r * 1.15 * math.sin(a)), r * 0.85, m_pet, seg=8, aneis=4, achata=0.4, M=X)
    M.esfera((0.0, 0.015, 0.0), r * 0.7, mt["miolo"], seg=8, aneis=5, achata=0.75, M=X)


def porta_tabuas(M, mt, P, u, y0, w=1.15, h=2.12):
    """porta de tabuas em pe, com travessas, dobradicas de ferro, argola e moldura grossa de madeira"""
    X = P.em(u, y0)
    n = 5
    for k in range(n):
        a0, a1 = -w / 2 + w * k / n, -w / 2 + w * (k + 1) / n
        M.caixa((a0 + 0.008, 0.02, 0.02), (a1 - 0.008, h - 0.02, 0.1), mt["porta"] if k % 2 else mt["porta_cl"], r=0.025, seg=1, M=X)
    for yy in (0.32, h - 0.44):
        M.caixa((-w / 2 + 0.03, yy, 0.09), (w / 2 - 0.03, yy + 0.16, 0.15), mt["madeira"], r=0.03, seg=1, M=X)
        M.caixa((-w / 2 - 0.02, yy + 0.03, 0.14), (w / 2 - 0.32, yy + 0.13, 0.18), mt["metal"], r=0.025, seg=1, M=X)
        M.esfera((-w / 2 + 0.07, yy + 0.08, 0.18), 0.045, mt["metal"], seg=10, aneis=6, M=X)
    # argola de ferro
    M.moldura(contorno("circ", 0.17, 0), 0.03, 0.03, mt["metal"], M=X @ T(w / 2 - 0.2, h * 0.48, 0.15), r=0.01)
    M.esfera((w / 2 - 0.2, h * 0.48 + 0.085, 0.165), 0.035, mt["metal"], seg=8, aneis=5, M=X)
    # moldura: dois esteios e a verga
    for sg in (-1, 1):
        a = sorted((sg * (w / 2 + 0.01), sg * (w / 2 + 0.25)))
        M.caixa((a[0], 0.0, -0.02), (a[1], h + 0.06, 0.22), mt["madeira"], r=0.05, M=X)
    M.caixa((-w / 2 - 0.4, h + 0.03, -0.02), (w / 2 + 0.4, h + 0.33, 0.28), mt["madeira"], r=0.07, M=X)


def lampiao(M, mt, topo, corrente=0.8, esc=1.25):
    """lampiao aceso pendurado por uma corrente; topo = onde a corrente prende"""
    x, y, z = topo
    n = max(2, round(corrente / 0.1))
    for k in range(n):
        yy = y - corrente * (k + 0.5) / n
        d = (0.035, 0.012) if k % 2 else (0.012, 0.035)
        M.caixa((x - d[0], yy - 0.06, z - d[1]), (x + d[0], yy + 0.06, z + d[1]), mt["metal"], r=0.01, seg=1)
    X = T(x, y - corrente - 0.69 * esc, z) @ Matrix.Diagonal((esc, esc, esc, 1.0))
    M.caixa((-0.17, 0.0, -0.17), (0.17, 0.4, 0.17), mt["luz"], r=0.04, M=X)
    for dx in (-0.17, 0.17):
        for dz in (-0.17, 0.17):
            M.caixa((dx - 0.03, -0.02, dz - 0.03), (dx + 0.03, 0.42, dz + 0.03), mt["metal"], r=0.012, seg=1, M=X)
    M.caixa((-0.22, -0.07, -0.22), (0.22, 0.02, 0.22), mt["metal"], r=0.03, M=X)
    M.torno([(0.0, 0.4), (0.29, 0.4), (0.25, 0.46), (0.06, 0.62), (0.05, 0.68), (0.0, 0.69)], mt["metal"], seg=4,
            M=X, ang0=math.pi / 4)


# ----------------------------------------------------------------- casa
def casa(M, mt, rng):
    corpo_cabana(M, mt)
    quarto(M, mt, rng)
    md = mt["madeira"]

    # ---- telhado: duas aguas bem em pe, telhas grossas, capas na cumeeira e os trevos por cima
    S_f = lambda u, r: Vector((u, Y_CUME - INCL * r, ZC + r))
    S_t = lambda u, r: Vector((u, Y_CUME - INCL * r, ZC - r))
    n = 0
    for S in (S_f, S_t):
        laje(M, S, XA, XB, R_P, mt["forro"], nu=6, nr=6)
        n += telhas(M, mt, rng, S, XA, XB, R_P, tw=0.84, rh=0.64, esp=0.19, ch=0.07)
    cumeeira(M, mt, rng, [(XA - 0.06 + (XB - XA + 0.12) * i / 11, Y_CUME + 0.06, ZC) for i in range(12)], r=0.25)
    trevo_telhado(M, mt, rng, (S_f, S_t))

    # ---- toras: a da cumeeira, as quatro pernas do "A", as travessas e os tocos onde elas pisam
    yc = Y_CUME - 0.34
    tora(M, mt, (XA - 0.4, yc, ZC), (XB + 0.55, yc, ZC), r=0.22)
    r1 = (TORA_Y - 0.4) / INCL                # a ponta de baixo some dentro do toco
    yt = 4.35
    rt = (TORA_Y - yt) / INCL + 0.5
    for xg in X_TORA:
        for sg in (1, -1):
            tora(M, mt, (xg, TORA_Y - INCL * 0.02, ZC + sg * 0.02), (xg, 0.4, ZC + sg * r1), pontas=(False, False))
            X = T(xg, 0.0, ZC + sg * R_PE)
            M.torno([(0.0, 0.0), (0.3, 0.0), (0.32, 0.04), (0.3, 0.5), (0.26, 0.55), (0.0, 0.55)], mt["tora"], seg=14, M=X)
            M.torno([(0.0, 0.55), (0.21, 0.55), (0.21, 0.562), (0.0, 0.562)], mt["topo"], seg=14, M=X)
        tora(M, mt, (xg, yt, ZC - rt), (xg, yt, ZC + rt), r=0.17)

    # ---- madeiramento: esteios nas quinas, toras deitadas na base e travessas nas empenas
    alto = h_tel(CZ) - ESP_T + 0.05
    for x, z in ((CX0, CZ0), (CX0, CZ), (CX1, CZ0), (CX1, CZ)):
        M.caixa((x - 0.13, 0.2, z - 0.13), (x + 0.13, alto, z + 0.13), md, r=0.04)
    for z in (CZ, CZ0):                       # (raio pequeno: a pista que desce pela parede passa rente a ela)
        tora(M, mt, (CX0 - 0.42, 0.3, z), (CX1 + 0.42, 0.3, z), r=0.15)
    tora(M, mt, (CX0, 0.33, CZ0 - 0.42), (CX0, 0.33, CZ + 0.42), r=0.15)
    E = Parede("+x", CX1)                     # frente
    F = Parede("-x", CX0)                     # fundos
    for z in (ZC - 1.9, ZC + 1.9):
        E.cx(M, -z - 0.09, YB, -z + 0.09, h_tel(z) - 0.32, -0.02, 0.07, md, r=0.03)
    E.cx(M, -CZ + 0.12, 3.02, -CZ0 - 0.12, 3.18, -0.02, 0.07, md, r=0.03)
    F.cx(M, CZ0 + 0.12, 3.3, CZ - 0.12, 3.46, -0.02, 0.07, md, r=0.03)

    # ---- frente: porta de tabuas, janelinha redonda la no alto e o lampiao na ponta da tora da cumeeira
    porta_tabuas(M, mt, E, -ZC, YB)
    janela(M, mt, E, -ZC, 5.25, 1.05, 0, tipo="circ", cruz=(2, 2), peitoril=False)
    lampiao(M, mt, (XB + 0.36, yc - 0.2, ZC), corrente=0.75)

    # ---- deque grosso de tabuas com toras por baixo e dois degraus
    x0, x1, nb = CX1, CX1 + DECK_L, 7
    for k in range(nb):
        a, b = x0 + DECK_L * k / nb, x0 + DECK_L * (k + 1) / nb
        M.caixa((a + 0.008, 0.33, ZC - DECK_MZ - rng.uniform(0.0, 0.05)), (b - 0.008, YB, ZC + DECK_MZ + rng.uniform(0.0, 0.05)),
                mt["porta_cl"] if k % 2 else mt["porta"], r=0.03, seg=1)
    for z in (-2.4, -1.35, 1.35, 2.4):
        tora(M, mt, (x0 - 0.05, 0.17, ZC + z), (x1 + 0.14, 0.17, ZC + z), r=0.165, pontas=(False, True))
    for k, alt in enumerate((0.335, 0.17)):
        M.caixa((x1 + k * DEGRAU_L + 0.01, 0.0, ZC - DEGRAU_MZ + 0.05 * k), (x1 + (k + 1) * DEGRAU_L, alt, ZC + DEGRAU_MZ - 0.05 * k),
                mt["porta_cl"], r=0.05)

    # ---- lado +z: a janela aberta por onde a pista sai
    janela_aberta(M, mt, Parede("+z", CZ), JAN_FRENTE[0], JAN_Y, JAN_FRENTE[1], JAN_H)
    # ---- lado -z: a janela alta e acesa
    B = Parede("-z", CZ0)
    janela(M, mt, B, -(CX0 + CX1) / 2, 2.0, 1.05, 2.2, cruz=(2, 3), verga=False)
    for x in (-7.45, -4.1):
        B.cx(M, -x - 0.09, YB, -x + 0.09, alto - 0.1, -0.02, 0.07, md, r=0.03)
    # ---- fundos: a janela aberta por onde a pista entra e um respiro redondo
    janela_aberta(M, mt, F, JAN_LADO[0], JAN_Y, JAN_LADO[1], JAN_H)
    janela(M, mt, F, ZC, 5.25, 1.0, 0, tipo="circ", cruz=(2, 2), peitoril=False)
    return n


# ----------------------------------------------------------------- jardim
def tang(n, rng):
    """um vetor qualquer encostado no plano de normal n"""
    ref = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
    t = ref - n * ref.dot(n)
    if t.length < 1e-3:
        t = Vector((1.0, 0.0, 0.0)) - n * n.x
    return t.normalized()


def base_em(p, n):
    """matriz com origem em p e y local = n (para flores)"""
    ref = UPV if abs(n.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    N = (ref - n * ref.dot(n)).normalized()
    return quadro(p, N, n, N.cross(n))


def flor_leve(M, mt, X, m_pet, r=0.08, n=5):
    """margarida de petalas finas (poucos triangulos); o eixo y local aponta para fora da flor"""
    for j in range(n):
        a = 2 * math.pi * j / n
        ca, sa = math.cos(a), math.sin(a)
        M.folha((0.2 * r * ca, 0.0, 0.2 * r * sa), (ca, 0.3, sa), (-0.3 * ca, 1.0, -0.3 * sa), r * 1.5, r * 1.05, m_pet,
                sombra=(0.35 * ca, 1.0, 0.35 * sa), dobra=0.1, curva=0.1, w2=1.12, M=X)
    M.esfera((0.0, 0.03 * r, 0.0), r * 0.48, mt["miolo"], seg=7, aneis=4, achata=0.7, M=X)


# ---- cerca-viva: blocos de folhagem aparados, em quatro estilos
def arred(q, n=5.0):
    k = (abs(q[0]) ** n + abs(q[1]) ** n + abs(q[2]) ** n) ** (1.0 / n)
    return q[0] / k, q[1] / k, q[2] / k


def ponto_bloco(C0, hd, q):
    """ponto e normal do bloco arredondado (meias-medidas hd) para um ponto q da casca do cubo [-1, 1]"""
    r = arred(q)
    p = C0 + Vector((hd[0] * r[0], hd[1] * r[1], hd[2] * r[2]))
    n = Vector([math.copysign(abs(r[i]) ** 4, r[i]) / hd[i] for i in range(3)]).normalized()
    return p, n


def miolo_bloco(M, C0, hd, m_lado, m_topo, res=5, ondas=0.0):
    """o bloco arredondado em si (fecha os vaos entre as folhas)"""
    bm = bmesh.new()
    for eixo in range(3):
        for sg in (-1, 1):
            g = {}
            for i in range(res + 1):
                for j in range(res + 1):
                    u, v = -1 + 2 * i / res, -1 + 2 * j / res
                    q = [0.0, 0.0, 0.0]
                    q[eixo], q[(eixo + 1) % 3], q[(eixo + 2) % 3] = sg, u, v
                    p, n = ponto_bloco(C0, hd, q)
                    if ondas:
                        p = p + n * (ondas * math.sin(p.x * 7.0 + p.y * 5.0) * math.cos(p.z * 6.0 + p.y * 3.0))
                    g[i, j] = bm.verts.new(p)
            for i in range(res):
                for j in range(res):
                    f = bm.faces.new([g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]])
                    f.material_index = 1 if (eixo == 1 and sg > 0) else 0
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    M.junta(bm, [m_lado, m_topo])


def casca(rng, C0, hd, passo, topo=True, lados=True, solto=0.35):
    """pontos espalhados na casca do bloco -> (ponto, normal, 'y' ou 'l', altura de -1 a 1)"""
    faces = ([("y", 1)] if topo else []) + ([("x", 1), ("x", -1), ("z", 1), ("z", -1)] if lados else [])
    out = []
    for eixo, sg in faces:
        du, dv = (hd[0], hd[2]) if eixo == "y" else ((hd[2], hd[1]) if eixo == "x" else (hd[0], hd[1]))
        nu, nv = max(2, round(2 * du / passo)), max(2, round(2 * dv / passo))
        for i in range(nu):
            for j in range(nv):
                u = -1 + 2 * (i + 0.5 + rng.uniform(-solto, solto)) / nu
                v = -1 + 2 * (j + 0.5 + rng.uniform(-solto, solto)) / nv
                q = (u, sg, v) if eixo == "y" else ((sg, v, u) if eixo == "x" else (u, v, sg))
                p, n = ponto_bloco(C0, hd, q)
                out.append((p, n, "y" if eixo == "y" else "l", q[1]))
    return out


def sobe(n):
    """direcao 'para cima' encostada na superficie de normal n"""
    c = UPV - n * n.y
    return c.normalized() if c.length > 1e-3 else Vector((1.0, 0.0, 0.0))


def arbusto(M, mt, rng, dims=(1.8, 1.0, 1.0), estilo="folhas"):
    """
    bloco de cerca-viva aparada (comprimento, altura, largura), com a base no chao e o centro na origem.
    estilos: "folhas"  - coberto de folhas pontudas em escamas, claras em cima e escuras em baixo
             "folhao"  - rosetas de folhas grandes em cima e folhas largas caindo pelos lados
             "capim"   - laminas finas espetadas, como um tufo aparado
             "recorte" - bloco liso com franja de folhas recortadas nas bordas
    """
    cx, alt, lz = dims
    hd = (cx / 2, alt / 2, lz / 2)
    C0 = Vector((0.0, alt / 2, 0.0))
    fl = mt["folha"]
    k = min(1.0, (min(dims) / 0.9) ** 0.7)
    if estilo == "folhas":
        miolo_bloco(M, C0, [h * 0.93 for h in hd], fl[3], fl[2])
        for p, n, face, h in casca(rng, C0, hd, 0.17 * k):
            if face == "y":
                t = tang(n, rng)
                tom = 4 if rng.random() < 0.14 else (0 if rng.random() < 0.2 else 1)
            else:
                t = sobe(n) + tang(n, rng) * 0.85
                t = (t - n * t.dot(n)).normalized()
                u = h + rng.uniform(-0.35, 0.35)
                tom = (1 if rng.random() < 0.45 else 0) if u > 0.5 else ((0 if rng.random() < 0.55 else 2) if u > -0.3
                                                                         else (2 if rng.random() < 0.6 else 3))
            ang = rng.uniform(0.35, 0.75)
            d = t * math.cos(ang) + n * math.sin(ang)
            cima = n * math.cos(ang) - t * math.sin(ang)
            comp = 0.3 * k * rng.uniform(0.85, 1.2)
            M.folha(p - d * (comp * 0.35), d, cima, comp, comp * 0.62, fl[tom], sombra=n * 0.7 + cima * 0.3, w2=0.9)
    elif estilo == "folhao":
        miolo_bloco(M, C0, [h * 0.9 for h in hd], fl[3], fl[2])
        for p, n, face, h in casca(rng, C0, hd, 0.3 * k, topo=False, solto=0.3):       # folhas largas caindo
            t = -sobe(n) + tang(n, rng) * 0.35
            t = (t - n * t.dot(n)).normalized()
            ang = rng.uniform(0.2, 0.45)
            d = t * math.cos(ang) + n * math.sin(ang)
            cima = n * math.cos(ang) - t * math.sin(ang)
            u = h + rng.uniform(-0.3, 0.3)
            comp = 0.55 * k * rng.uniform(0.85, 1.15)
            M.folha(p - d * (comp * 0.3), d, cima, comp, comp * 0.6, fl[0 if u > 0.2 else (2 if u > -0.5 else 3)],
                    sombra=n * 0.75 + cima * 0.25, w2=0.95, curva=0.28)
        for p, n, face, h in casca(rng, C0, hd, 0.52 * k, lados=False, solto=0.2):     # rosetas no topo
            f0 = rng.uniform(0, 6.28)
            for j in range(6):
                a = f0 + j * 1.047 + rng.uniform(-0.15, 0.15)
                rad = Vector((math.cos(a), 0.0, math.sin(a)))
                d = (rad + UPV * 0.42).normalized()
                comp = 0.5 * k * rng.uniform(0.85, 1.1)
                M.folha(p - UPV * 0.03 + rad * 0.03, d, UPV * 1.0 - rad * 0.42, comp, comp * 0.6, fl[1 if j % 2 else 0],
                        sombra=UPV * 0.8 + rad * 0.2, w2=0.95, curva=0.3)
            for j in range(3):                # folhinhas novas no meio da roseta
                a = f0 + 0.5 + j * 2.09
                rad = Vector((math.cos(a), 0.0, math.sin(a)))
                M.folha(p, (rad * 0.5 + UPV).normalized(), UPV * 0.5 - rad, 0.24 * k, 0.15 * k, fl[4], sombra=UPV)
    elif estilo == "capim":
        gr = mt["grama"]
        miolo_bloco(M, C0, [h * 0.92 for h in hd], gr[2], gr[0])
        for p, n, face, h in casca(rng, C0, hd, 0.07 * k, solto=0.5):
            if face == "y":
                d = (UPV + tang(n, rng) * 0.55).normalized()
            else:
                d = (sobe(n) * 0.9 + n * 0.4 + tang(n, rng) * 0.35).normalized()
            comp = k * rng.uniform(0.15, 0.3)
            lado = d.cross(n)
            lado = lado.normalized() if lado.length > 1e-3 else tang(d, rng)
            w = 0.045 * k
            u = h + rng.uniform(-0.3, 0.3) + (0.6 if face == "y" else 0.0)
            tom = 1 if u > 0.55 else (0 if u > -0.2 else 2)
            ponta = p + d * comp + n * (comp * 0.18) - UPV * (comp * 0.08)
            M.cru([p - lado * w - d * 0.05, p + lado * w - d * 0.05, p + d * (comp * 0.55) + lado * (w * 0.6), ponta,
                   p + d * (comp * 0.55) - lado * (w * 0.6)], [(0, 1, 2, 4), (4, 2, 3)], gr[tom],
                  normal=n * 0.6 + UPV * 0.4)
    else:                                      # recorte
        miolo_bloco(M, C0, hd, fl[0], fl[1], res=7, ondas=0.018)
        # franja clara escorrendo do topo e franja escura subindo do chao
        for p, n, face, h in casca(rng, C0, hd, 0.2 * k, topo=False, solto=0.25):
            if abs(h) < 0.72:
                if rng.random() < 0.3:        # algumas folhinhas soltas pelo lado
                    t = (sobe(n) + tang(n, rng) * 0.6).normalized()
                    M.folha(p + n * 0.01, t, n, 0.16 * k, 0.1 * k, fl[1 if h > 0 else 2], sombra=n, dobra=0.05, curva=0.02)
                continue
            de_cima = h > 0
            q = (p.x / hd[0] if abs(n.x) < 0.5 else math.copysign(1, n.x), 0.9 if de_cima else -0.9,
                 p.z / hd[2] if abs(n.z) < 0.5 else math.copysign(1, n.z))
            b, nb = ponto_bloco(C0, hd, q)
            t = (-sobe(nb) if de_cima else sobe(nb)) + tang(nb, rng) * 0.2
            t = (t - nb * t.dot(nb)).normalized()
            comp = k * rng.uniform(0.2, 0.36)
            M.folha(b + nb * 0.012 - t * (comp * 0.3), t, nb, comp, 0.2 * k, fl[1 if de_cima else 2], sombra=nb, dobra=0.04,
                    curva=0.03, w2=0.8)
        for p, n, face, h in casca(rng, C0, hd, 0.3 * k, lados=False):       # brotinhos no topo
            if rng.random() < 0.5:
                d = (UPV + tang(n, rng) * 0.7).normalized()
                M.folha(p, d, tang(d, rng), 0.17 * k, 0.11 * k, fl[4], sombra=UPV)


# ---- pedras do chao: lajes de borda lascada, com chanfro claro, riscos e furinhos
def contorno_pedra(rng, w, d):
    cant = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    cant = [(x + rng.uniform(-0.06, 0.06) * w, z + rng.uniform(-0.06, 0.06) * d) for x, z in cant]
    pts = []
    for i in range(4):
        a, b = Vector(cant[i]), Vector(cant[(i + 1) % 4])
        e = b - a
        comp = e.length
        fora = Vector((e.y, -e.x)) / comp
        bojo = rng.uniform(-0.015, 0.05) * min(w, d)
        n_seg = max(3, int(comp / 0.24))
        lasca = rng.randrange(1, n_seg) if rng.random() < 0.7 else -1
        for k in range(n_seg):
            f = k / n_seg
            pts.append(tuple(a + e * f + fora * (bojo * math.sin(math.pi * f) + (rng.uniform(-0.012, 0.012) if k else 0.0))))
            if k == lasca:                    # lasca: um dente para dentro
                prof = rng.uniform(0.035, 0.075)
                for df, pk in ((0.3, 1.0), (0.62, 0.3)):
                    f2 = f + df / n_seg
                    pts.append(tuple(a + e * f2 + fora * (bojo * math.sin(math.pi * f2) - prof * pk)))
    return pts


def decalque(M, pts, y, m, X=None):
    """poligono chato deitado no chao (y), virado para cima"""
    ar = 0.5 * sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))
    if ar > 0:
        pts = pts[::-1]
    M.cru([(x, y, z) for x, z in pts], [tuple(range(len(pts)))], m, M=X, normal=(0.0, 1.0, 0.0))


def laje_pedra(M, mt, rng, w, d, h=0.12, X=None):
    pts = contorno_pedra(rng, w, d)
    n = len(pts)
    cx, cz = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    ch = min(0.07, 0.3 * h + 0.02)
    kx, kz = 1 - 2 * ch / w, 1 - 2 * ch / d
    bm = bmesh.new()
    r0 = [bm.verts.new((cx + (x - cx) * 0.97, 0.0, cz + (z - cz) * 0.97)) for x, z in pts]
    r1 = [bm.verts.new((x, h - ch * 0.75, z)) for x, z in pts]
    r2 = [bm.verts.new((cx + (x - cx) * kx, h, cz + (z - cz) * kz)) for x, z in pts]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([r0[i], r0[j], r1[j], r1[i]]).material_index = 2
        bm.faces.new([r1[i], r1[j], r2[j], r2[i]]).material_index = 1
    bm.faces.new(r2).material_index = 0
    M.junta(bm, mt["pedra"], X)
    # mancha mais clara, riscos saindo da borda e furinhos
    y = h + 0.004
    f0 = rng.uniform(0, 6.28)
    decalque(M, [(cx + rng.uniform(-0.08, 0.08) * w + 0.27 * w * (1 + 0.2 * math.sin(3 * a + f0)) * math.cos(a),
                  cz + 0.24 * d * (1 + 0.2 * math.sin(2 * a + f0)) * math.sin(a)) for a in
                 (2 * math.pi * i / 14 for i in range(14))], h + 0.002, mt["pedra"][1], X)
    for _ in range(rng.randrange(2, 5)):
        px, pz = pts[rng.randrange(n)]
        a = Vector((cx + (px - cx) * 0.88, cz + (pz - cz) * 0.88))
        dirr = (Vector((cx, cz)) - a).normalized()
        dirr = (dirr + Vector((-dirr.y, dirr.x)) * rng.uniform(-0.9, 0.9)).normalized()
        comp = min(w, d) * rng.uniform(0.16, 0.34)
        lado = Vector((-dirr.y, dirr.x)) * rng.uniform(0.008, 0.015)
        m_ = a + dirr * (comp * 0.4)
        decalque(M, [tuple(a + lado * 1.3), tuple(m_ + lado), tuple(a + dirr * comp), tuple(m_ - lado),
                     tuple(a - lado * 1.3)], y, mt["risco"], X)
    for _ in range(rng.randrange(1, 4)):
        ox, oz = cx + rng.uniform(-0.32, 0.32) * w, cz + rng.uniform(-0.3, 0.3) * d
        ra, rb, g = rng.uniform(0.018, 0.03), rng.uniform(0.01, 0.017), rng.uniform(0, 3.14)
        decalque(M, [(ox + ra * math.cos(a) * math.cos(g) - rb * math.sin(a) * math.sin(g),
                      oz + ra * math.cos(a) * math.sin(g) + rb * math.sin(a) * math.cos(g)) for a in
                     (2 * math.pi * i / 9 for i in range(9))], y, mt["risco"], X)


def tufo(M, mt, rng, n=9):
    """tufo de grama: laminas finas curvadas, tres tons"""
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.3, 0.3)
        r0, h, incl = rng.uniform(0.0, 0.12), rng.uniform(0.3, 0.55), rng.uniform(0.15, 0.5)
        base = Vector((r0 * math.cos(a), 0.0, r0 * math.sin(a)))
        dirr = Vector((math.cos(a), 0.0, math.sin(a)))
        lado = UPV.cross(dirr).normalized()
        w = rng.uniform(0.04, 0.06)
        bm = bmesh.new()
        vs = []
        for k in range(4):
            t = k / 3
            p = base + dirr * (incl * h * t * t) + UPV * (h * t)
            ww = w * (1 - t) + 0.004
            vs.append((bm.verts.new(p - lado * ww), bm.verts.new(p + lado * ww), bm.verts.new(p + dirr * ww * 0.6)))
        for k in range(3):
            for a_, b_ in ((0, 1), (1, 2), (2, 0)):
                bm.faces.new([vs[k][a_], vs[k][b_], vs[k + 1][b_], vs[k + 1][a_]])
        M.junta(bm, [mt["grama"][rng.randrange(3)]])


def flor_solta(M, mt, cor=0):
    M.cilindro((0, 0, 0), 0.02, 0.42, mt["folha"][2], seg=6, ch=0.0)
    M.esfera((0.07, 0.16, 0.0), 0.07, mt["folha"][1], seg=8, aneis=4, achata=0.35)
    flor(M, mt, T(0, 0.42, 0) @ RX(0.5), mt["petala"][cor], 0.09)


def correio(M, mt):
    """caixa de correio arredondada: corpo branco com faixa azul, porta com carta saindo, bandeira vermelha num
    pino cromado, adesivos colados no lado e poste cromado de pe largo. A porta fica virada para +z."""
    cr, br = mt["cromo"], mt["correio_b"]
    M.torno([(0.0, 0.0), (0.3, 0.0), (0.32, 0.03), (0.3, 0.07), (0.2, 0.1), (0.13, 0.14), (0.09, 0.2), (0.075, 0.27),
             (0.075, 0.92), (0.12, 0.95), (0.12, 1.0), (0.0, 1.0)], cr, seg=22)
    yb, r, hr, z0, z1 = 1.0, 0.27, 0.24, -0.46, 0.46
    arco = lambda rr, y0: [(-rr, y0), (rr, y0), (rr, hr)] + [(rr * math.cos(math.pi * i / 14), hr + rr * math.sin(math.pi * i / 14))
                                                           for i in range(1, 14)] + [(-rr, hr)]
    sobe_y = lambda u, v, w: (u, v + yb, w)
    M.prisma(arco(r, 0.0), z0, z1, sobe_y, br, r=0.025, seg=3)
    M.prisma([(-r - 0.012, -0.012), (r + 0.012, -0.012), (r + 0.012, 0.1), (-r - 0.012, 0.1)], z0 - 0.012, z1 + 0.012, sobe_y,
             mt["correio_a"], r=0.022, seg=3)
    for sx in (-1, 1):
        for z in (-0.34, 0.34):
            M.esfera((sx * (r + 0.014), yb + 0.045, z), 0.02, cr, seg=8, aneis=5)
    # porta: aro, folha, dois frisos, fenda e a carta saindo
    M.moldura(contorno("arco", 2 * r - 0.05, hr + r - 0.13, 0.03), 0.035, 0.03, br, M=T(0.0, yb + 0.1 + (hr + r - 0.13) / 2, z1),
              r=0.012)
    M.prisma(arco(r - 0.045, 0.115), z1, z1 + 0.014, sobe_y, mt["correio_p"])
    for y in (0.15, 0.215):
        M.caixa((-0.16, yb + y, z1 + 0.008), (0.16, yb + y + 0.036, z1 + 0.036), mt["correio_p"], r=0.015)
    M.caixa((-0.135, yb + 0.315, z1 + 0.01), (0.135, yb + 0.352, z1 + 0.02), mt["ades"][3], r=0.004)
    vs, fs = [], []
    for i in range(7):                         # a carta: uma folha que sai da fenda e enrola para baixo
        t = i / 6
        for k, x in enumerate((-0.12, -0.05, 0.02)):
            cai = 0.1 * t * t * (1.0 + 1.2 * (1 - k / 2))
            vs.append((x - 0.05 * t * (2 - k), yb + 0.334 + 0.035 * math.sin(math.pi * t) - cai, z1 + 0.012 + 0.2 * t))
    for i in range(6):
        for k in range(2):
            a = i * 3 + k
            fs.append((a, a + 1, a + 4, a + 3))
    M.cru(vs, fs, mt["papel"])
    # bandeira: pino cromado e a haste com a bandeirinha
    for rr, hh in ((0.075, 0.03), (0.045, 0.05), (0.02, 0.064)):
        M.cilindro((0.0, 0.0, 0.0), rr, hh, cr, seg=18, ch=0.008, M=T(r - 0.005, yb + 0.3, 0.12) @ RZ(-math.pi / 2))
    M.caixa((r + 0.03, yb + 0.27, 0.085), (r + 0.052, yb + 0.74, 0.155), mt["bandeira"], r=0.01)
    M.caixa((r + 0.03, yb + 0.58, 0.085), (r + 0.052, yb + 0.74, 0.34), mt["bandeira"], r=0.02)

    # adesivos: desenhados em 2D (a = ao longo da caixa, b = para cima) e colados acompanhando a curva da caixa
    def cola(pts, a0, s0, m, folga):
        vs, ns = [], []
        for a, b in pts:
            s = s0 - b                          # s = distancia medida pela superficie a partir do alto da caixa
            if s <= r * math.pi / 2:
                ph = s / r
                nn = Vector((math.sin(ph), math.cos(ph), 0.0))
                p = Vector((0.0, yb + hr, a0 + a)) + nn * r
            else:
                nn = Vector((1.0, 0.0, 0.0))
                p = Vector((r, yb + hr - (s - r * math.pi / 2), a0 + a))
            vs.append(p + nn * folga)
            ns.append(nn)
        ordem = list(range(len(pts)))
        nrm = sum(((vs[i] - vs[0]).cross(vs[i + 1] - vs[0]) for i in range(1, len(vs) - 1)), Vector((0.0, 0.0, 0.0)))
        if nrm.dot(ns[0]) < 0:
            ordem = ordem[::-1]
        M.cru([vs[i] for i in ordem], [tuple(range(len(vs)))], m, normal=[ns[i] for i in ordem])

    def disco(a0, s0, raio, m, folga, ach=1.0, n=14):
        # em gomos (cada um um triangulo a partir do centro) para acompanhar a curva sem dobrar errado
        for i in range(n):
            t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            cola([(0.0, 0.0), (raio * math.cos(t0), raio * ach * math.sin(t0)), (raio * math.cos(t1), raio * ach * math.sin(t1))],
                 a0, s0, m, folga)

    ad = mt["ades"]
    lado = r * math.pi / 2                      # onde a curva vira parede reta
    # florzinha rosa (no alto do lado), sorriso amarelo (mais em baixo) e adesivo laranja listrado (em cima)
    fa, fs_ = -0.1, lado - 0.07
    for j in range(5):
        t = 2 * math.pi * j / 5 + 0.3
        disco(fa + 0.058 * math.cos(t), fs_ - 0.058 * math.sin(t), 0.05, ad[1], 0.004, n=10)
    disco(fa, fs_, 0.034, ad[4], 0.006, n=10)
    sa, ss = -0.2, lado + 0.035
    disco(sa, ss, 0.105, ad[0], 0.008, n=18)
    for dx in (-0.036, 0.036):
        disco(sa + dx, ss - 0.03, 0.013, ad[3], 0.01, ach=1.7, n=8)
    for i in range(8):                          # a boca: um arco em pedacinhos
        t0, t1 = math.radians(205 + 130 * i / 8), math.radians(205 + 130 * (i + 1) / 8)
        cola([(0.064 * math.cos(t0), 0.064 * math.sin(t0)), (0.064 * math.cos(t1), 0.064 * math.sin(t1)),
              (0.05 * math.cos(t1), 0.05 * math.sin(t1)), (0.05 * math.cos(t0), 0.05 * math.sin(t0))], sa, ss, ad[3], 0.01)
    la, ls = 0.2, 0.14
    disco(la, ls, 0.1, ad[2], 0.004, n=16)
    for k in (-0.045, 0.0, 0.045):
        for i in range(6):
            x0, x1 = -0.08 + 0.16 * i / 6, -0.08 + 0.16 * (i + 1) / 6
            f = lambda x: k + 0.02 * math.sin(x * 22.0)
            if x0 * x0 + k * k < 0.0075 and x1 * x1 + k * k < 0.0075:
                cola([(x0, f(x0) - 0.007), (x1, f(x1) - 0.007), (x1, f(x1) + 0.007), (x0, f(x0) + 0.007)], la, ls, ad[4], 0.006)


CERCA_L, CERCA_H = 2.0, 1.05


def mourao(M, mt, h=CERCA_H + 0.2, esp=0.075):
    M.caixa((-esp, 0.0, -esp), (esp, h, esp), mt["porta"], r=0.02, seg=1)
    M.torno([(esp * 1.5, h), (esp * 1.5, h + 0.04), (0.0, h + 0.16)], mt["porta"], seg=4, ang0=math.pi / 4)


def cerca(M, mt, rng):
    """um modulo da cerca de ripas: vai de x = 0 (onde fica o mourao) ate x = CERCA_L"""
    mourao(M, mt)
    for y in (0.28, 0.78):
        M.caixa((0.0, y - 0.045, -0.02), (CERCA_L, y + 0.045, 0.02), mt["porta"], r=0.012, seg=1)
    n = 9
    for k in range(n):
        x = CERCA_L * (k + 0.5 + 0.5) / (n + 1)
        w, h = 0.065, CERCA_H + rng.uniform(-0.03, 0.03)
        poly = [(-w, 0.04), (w, 0.04), (w, h - 0.11), (0.0, h), (-w, h - 0.11)]
        M.prisma(poly, 0.02, 0.05, lambda a, b, c: (a, b, c), mt["cerca"][k % 2], r=0.008, seg=1,
                 M=T(x, 0.0, 0.0) @ RZ(rng.uniform(-0.02, 0.02)))


def vaso(M, mt, rng):
    M.torno([(0.0, 0.0), (0.26, 0.0), (0.28, 0.03), (0.36, 0.5), (0.4, 0.52), (0.4, 0.62), (0.34, 0.63), (0.32, 0.56),
             (0.0, 0.56)], mt["vaso"], seg=18)
    M.cilindro((0.0, 0.5, 0.0), 0.32, 0.07, mt["terra"], seg=14, ch=0.0)
    tmp = Malha()
    arbusto(tmp, mt, rng, (0.62, 0.55, 0.62), "folhas")
    M.anexa(tmp, T(0.0, 0.5, 0.0))
    for a in (0.4, 2.5, 4.4):
        p = Vector((0.2 * math.cos(a), 1.06, 0.2 * math.sin(a)))
        flor_leve(M, mt, base_em(p, (UPV + Vector((math.cos(a), 0.0, math.sin(a))) * 0.5).normalized()), mt["petala"][2], 0.075)


def moita_trevo(M, mt, rng):
    """moita baixinha de trevos com duas florzinhas brancas (as bolinhas do trevo)"""
    fl = mt["folha"]
    M.esfera((0.0, 0.0, 0.0), 0.4, fl[2], seg=8, aneis=4, achata=0.16)
    for k in range(11):
        a, r = rng.uniform(0, 6.283), 0.36 * math.sqrt(rng.random())
        fora = Vector((math.cos(a), 0.0, math.sin(a)))
        nn = (UPV + fora * rng.uniform(0.0, 0.5)).normalized()
        trevinho(M, fora * r + UPV * rng.uniform(0.06, 0.13), nn, tang(nn, rng), rng.uniform(0.1, 0.17),
                 fl[rng.choice((0, 1, 1, 4))], sombra=UPV)
    for k in range(2):
        a, r, h = rng.uniform(0, 6.283), rng.uniform(0.05, 0.28), rng.uniform(0.17, 0.25)
        x, z = r * math.cos(a), r * math.sin(a)
        M.cilindro((x, 0.0, z), 0.009, h, fl[2], seg=4, ch=0.0)
        M.esfera((x, h, z), 0.038, mt["petala"][0], seg=6, aneis=4)


def vaso_flor(M, mt, rng):
    """vaso de barro com uma flor amarela grandona (a cara dela olha para +z)"""
    fl = mt["folha"]
    M.torno([(0.0, 0.0), (0.26, 0.0), (0.28, 0.03), (0.36, 0.5), (0.4, 0.52), (0.4, 0.62), (0.34, 0.63), (0.32, 0.56),
             (0.0, 0.56)], mt["vaso"], seg=18)
    M.cilindro((0.0, 0.5, 0.0), 0.32, 0.07, mt["terra"], seg=14, ch=0.0)
    pts = [(0.0, 0.55, 0.0), (0.03, 0.9, 0.02), (0.0, 1.2, 0.05), (-0.03, 1.42, 0.11)]
    for a, b in zip(pts, pts[1:]):
        viga(M, a, b, 0.05, 0.05, fl[2], cima=(0.0, 0.0, 1.0), r=0.02)
    M.folha((0.02, 0.78, 0.01), (1.0, 0.45, 0.25), (-0.45, 1.0, 0.0), 0.44, 0.24, fl[0], curva=0.3)
    M.folha((0.0, 1.0, 0.03), (-1.0, 0.5, 0.3), (0.5, 1.0, 0.0), 0.38, 0.21, fl[1], curva=0.3)
    for k in range(5):                         # folhagem na boca do vaso
        a = 1.257 * k + 0.4
        d = Vector((math.cos(a), 0.55, math.sin(a)))
        M.folha((0.12 * math.cos(a), 0.55, 0.12 * math.sin(a)), d, (-d.x, 1.0, -d.z), 0.3, 0.17, fl[k % 3], curva=0.3)
    X = T(-0.03, 1.46, 0.13) @ RX(1.15)
    for j in range(13):
        a = 2 * math.pi * j / 13
        ca, sa = math.cos(a), math.sin(a)
        M.folha((0.08 * ca, 0.0, 0.08 * sa), (ca, 0.18, sa), (-0.18 * ca, 1.0, -0.18 * sa), 0.3, 0.15, mt["petala"][3],
                sombra=(0.3 * ca, 1.0, 0.3 * sa), dobra=0.1, curva=0.14, w2=1.05, M=X)
    M.esfera((0.0, 0.02, 0.0), 0.13, mt["miolo"], seg=12, aneis=6, achata=0.55, M=X)


ESTILOS = ("folhas", "folhao", "capim", "recorte")


def build():
    c = col("COL_Casa")
    limpa(c)
    mt = mats()
    rng = random.Random(11)
    M = Malha()
    n = casa(M, mt, rng)
    # preso a casa: o vaso da porta, a laje no pe dos degraus, o caminho do portao e a caixa de correio
    tmp = Malha()
    vaso_flor(tmp, mt, rng)
    M.anexa(tmp, T(CX1 + 0.5, YB, ZC - 1.45) @ RY(math.pi / 2))
    xp = CX1 + DECK_L + 2 * DEGRAU_L
    laje_pedra(M, mt, rng, 0.72, 1.5, 0.1, T(xp + 0.41, 0.0, ZC))
    for i in range(4):
        laje_pedra(M, mt, rng, rng.uniform(0.7, 0.8), rng.uniform(1.15, 1.4), 0.12,
                   T(12.55 + 0.86 * i, 0.0, ZC + 0.12 * math.sin(i * 1.9)) @ RY(rng.uniform(-0.12, 0.12)))
    tmp = Malha()
    correio(tmp, mt)
    M.anexa(tmp, T(CORREIO[0], 0.0, CORREIO[1]) @ RY(-math.pi / 2 + 0.35) @ Matrix.Diagonal((1.2, 1.2, 1.2, 1.0)))
    o = M.objeto("SM_Casa", c, vivo=42.0)

    # pecas soltas para o jogo espalhar no gramado; no Blender ficam numa fileira afastada da casa
    soltos = [("SM_Arbusto_" + e.capitalize(), (lambda e_: lambda m_: arbusto(m_, mt, random.Random(3), (1.8, 1.0, 1.0), e_))(e),
               (26.0 + 3.0 * i, 0.0, 0.0)) for i, e in enumerate(ESTILOS)]
    soltos += [
        ("SM_Laje_Pedra", lambda m_: laje_pedra(m_, mt, random.Random(8), 1.3, 0.8), (38.5, 0.0, 0.0)),
        ("SM_Tufo_Grama", lambda m_: tufo(m_, mt, random.Random(5)), (40.5, 0.0, 0.0)),
        ("SM_Flor", lambda m_: flor_solta(m_, mt), (42.0, 0.0, 0.0)),
        ("SM_Trevo", lambda m_: moita_trevo(m_, mt, random.Random(6)), (43.2, 0.0, 0.0)),
        ("SM_Correio", lambda m_: correio(m_, mt), (44.5, 0.0, 0.0)),
        ("SM_Cerca", lambda m_: cerca(m_, mt, random.Random(4)), (46.0, 0.0, 0.0)),
        ("SM_Cerca_Poste", lambda m_: mourao(m_, mt, CERCA_H + 0.45, 0.095), (49.5, 0.0, 0.0)),
    ]
    extras = {}
    for nome, fn, pos in soltos:
        Mx = Malha()
        fn(Mx)
        e = Mx.objeto(nome, c, vivo=60.0)
        e.location = pos
        extras[nome] = e
    print("CASA", n, "telhas;", {x.name: tris(x) for x in [o] + list(extras.values())})
    return o


if __name__ == "__main__":
    build()
