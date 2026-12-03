# -*- coding: utf-8 -*-
"""
Casa de desenho animado (frente para +z; olhando de frente, a garagem fica a direita = +x).

Linguagem cartoon: telhado grande e grosso com o beiral arrebitado e a cumeeira "selada"
(mais alta nas pontas), telhas gordas e desalinhadas, molduras de madeira bem largas,
tijolos e pedras exagerados, chamine afunilada, tudo com quinas bem arredondadas.
Tambem cria: arbusto, tufo de grama, flor, fumaca e caixa de correio.
"""
import math, random
import bpy, bmesh
from mathutils import Vector
from kit import *
import build_moveis as moveis

# ----------------------------------------------------------------- medidas
YB = 0.5                                 # base de pedra
CX0, CX1, CZ = -8.5, 3.0, 4.5            # corpo principal: x de -8,5 a 3; z de -4,5 a 4,5
PAR = 3.6                                # altura da parede
GX1, GZ0, GZ1, GPAR = 9.5, -3.6, 4.2, 3.2    # garagem
G_ZC, G_MZ = (GZ0 + GZ1) / 2, (GZ1 - GZ0) / 2
BEI = 0.8                                # beiral
ESP_T = 0.2                              # do topo do telhado ate o forro

A_P, B_P = 1.05, 0.0571                  # perfil do telhado principal: cai A*r - B*r^2 (arrebita no beiral)
R_P = CZ + BEI
XM, HX = (CX0 + CX1) / 2, (CX1 - CX0) / 2 + 0.6
Y_CUME = PAR + 0.25 + (A_P * CZ - B_P * CZ * CZ)

A_E, B_E = 1.28, 0.075                   # empenas (frente e fundos)
F_XC, F_MW = -5.3, 2.55
T_XC, T_MW = -2.6, 2.2
A_G, B_G = 0.9, 0.05                     # garagem
G_CUME = GPAR + 0.2 + (A_G * G_MZ - B_G * G_MZ * G_MZ)
UPV = Vector((0.0, 1.0, 0.0))
BOCA_CHAMINE = [0.0, 0.0, 0.0]            # preenchido por casa(): de onde sai a fumaca

# as duas janelas abertas por onde a pista de brinquedo passa: (centro, largura, altura do meio, altura)
JAN_Y, JAN_H = 2.05, 1.75
JAN_FRENTE = (F_XC, 2.5)                  # na parede da frente (z = CZ), em x = F_XC
JAN_LADO = (0.0, 1.9)                     # na parede esquerda (x = CX0), em z = 0
PEITORIL = JAN_Y - (JAN_H - 0.12) / 2     # beirada de baixo do vao das duas janelas
# o quarto por tras delas (so esse comodo existe por dentro)
TW = 0.14                                 # espessura da parede
QX0, QX1, QZ0, QZ1, QY0, QY1 = CX0 + TW, -3.2, -2.1, CZ - TW, YB, 3.05
LAMPADA = ((QX0 + QX1) / 2, 2.5, (QZ0 + QZ1) / 2)       # a lampada do lustre (de onde sai a luz do quarto)
ABAJUR = (QX0 + 2.45, QY0 + 0.84, QZ0 + 0.26)          # abajur do criado-mudo
TAPETE = (-7.1, QY0, 2.55)                              # centro do tapete de brincar


def sela(x):
    """cumeeira selada: sobe nas pontas"""
    t = (x - XM) / HX
    return 0.3 * t * t


def h_princ(x, z):
    r = abs(z)
    return Y_CUME + sela(x) - (A_P * r - B_P * r * r)


def topo_emp(mw):
    return PAR + 0.3 + (A_E * mw - B_E * mw * mw)


def h_emp(xc, mw, x):
    r = abs(x - xc)
    return topo_emp(mw) - (A_E * r - B_E * r * r)


def h_gar(z):
    r = abs(z - G_ZC)
    return G_CUME - (A_G * r - B_G * r * r)


def mats():
    e = lambda n, c, r=0.7: mat("MAT_Casa_" + n, c, rug=r)
    return dict(
        parede=e("Parede", "#FCCB8A", 0.85), parede_esc=e("Parede_Rodape", "#F0B271", 0.85),
        tij=[e("Tijolo", "#EC7A35"), e("Tijolo_Claro", "#F89B54"), e("Tijolo_Escuro", "#DE6427")],
        pedra=[e("Pedra", "#9896A6", 0.9), e("Pedra_Clara", "#B4B2C0", 0.9), e("Pedra_Escura", "#817F8F", 0.9)],
        telha=[e("Telha", "#E0452F", 0.5), e("Telha_Escura", "#C8382A", 0.5), e("Telha_Clara", "#F05D41", 0.5),
               e("Telha_Vinho", "#B93328", 0.5)],
        forro=e("Forro", "#7A3A1C", 0.7),
        madeira=e("Madeira_Escura", "#74381A", 0.6), porta=e("Madeira", "#9A5526", 0.55),
        porta_cl=e("Madeira_Clara", "#B36A33", 0.55),
        vidro=[mat("MAT_Casa_Janela", "#FFD257", rug=0.2, emis="#FFC544", forca=2.4),
               mat("MAT_Casa_Janela_Clara", "#FFE89A", rug=0.2, emis="#FFDE7A", forca=3.0)],
        garagem=e("Garagem", "#7C768C", 0.5), garagem_esc=e("Garagem_Escura", "#5E596C", 0.6),
        metal=mat("MAT_Casa_Ferro", "#2B2932", rug=0.4, metal=0.5),
        ouro=mat("MAT_Casa_Ouro", "#F0B93A", rug=0.25, metal=1.0),
        luz=mat("MAT_Casa_Lanterna", "#FFE08A", rug=0.2, emis="#FFB938", forca=4.5),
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


def telhas(M, mt, rng, S, u0, u1, R, vis=lambda p: True, tw=0.72, rh=0.5, esp=0.13):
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
                    r=0.045, seg=1, M=Mx)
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


def tabeira(M, S, u, R, m, fora, larg=0.16, alt=0.34, r0=0.0, n=14, baixo=0.05):
    """tabua grossa acompanhando a borda do telhado (na ponta u), da cumeeira ao beiral"""
    quadros = []
    for j in range(n + 1):
        r = r0 + (R + 0.06 - r0) * j / n
        p, N, nn, D = quadro_sup(S, u, max(0.03, min(R - 0.03, r)))
        p = S(u, r)
        quadros.append((p - nn * (alt / 2 + baixo) + Vector(fora) * (larg / 2 - 0.02), Vector(fora), nn))
    sec = perfil_ret(-larg / 2, larg / 2, -alt / 2, alt / 2, 0.045)
    M.varre(quadros, lambda k: sec, [m], lambda j, k: 0)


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


def corpo(M, x0, x1, pts_fn, m, n=10):
    """solido varrido ao longo de x; pts_fn(x) -> [(z, y)]"""
    quadros = [(Vector((x0 + (x1 - x0) * k / n, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), UPV.copy()) for k in range(n + 1)]
    M.varre(quadros, lambda k: pts_fn(x0 + (x1 - x0) * k / n), [m], lambda j, k: 0)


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


def corpo_principal(M, mt):
    """as paredes do corpo principal, com o vao das duas janelas abertas, e o forro inclinado por baixo do telhado"""
    m = mt["parede"]
    xs = [CX0 + (CX1 - CX0) * i / 12 for i in range(13)]
    zs = [-CZ + 2 * CZ * i / 16 for i in range(17)]
    topo = lambda x, z: h_princ(x, z) - ESP_T - 0.02
    painel(M, m, lambda u, v: (u, v, CZ), xs, 0.25, lambda u: topo(u, CZ), (0, 0, 1), [furo_janela(*JAN_FRENTE)])
    painel(M, m, lambda u, v: (u, v, -CZ), xs, 0.25, lambda u: topo(u, -CZ), (0, 0, -1))
    painel(M, m, lambda u, v: (CX0, v, u), zs, 0.25, lambda u: topo(CX0, u), (-1, 0, 0), [furo_janela(*JAN_LADO)])
    painel(M, m, lambda u, v: (CX1, v, u), zs, 0.25, lambda u: topo(CX1, u), (1, 0, 0))
    for xa, xb in zip(xs, xs[1:]):
        for za, zb in zip(zs, zs[1:]):
            quad(M, m, [(xa, topo(xa, za), za), (xa, topo(xa, zb), zb), (xb, topo(xb, zb), zb), (xb, topo(xb, za), za)],
                 (0, 1, 0), plano=False)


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
    M.caixa((QX1 - 0.05, QY0, 1.25), (QX1 - 0.005, QY0 + 2.08, 2.25), mt["branco"], r=0.02, seg=1)
    M.caixa((QX1 - 0.07, QY0 + 0.1, 1.35), (QX1 - 0.04, QY0 + 0.95, 2.15), mt["teto"], r=0.02, seg=1)
    M.caixa((QX1 - 0.07, QY0 + 1.05, 1.35), (QX1 - 0.04, QY0 + 1.98, 2.15), mt["teto"], r=0.02, seg=1)
    M.esfera((QX1 - 0.1, QY0 + 1.0, 1.36), 0.04, mt["ouro"], seg=10, aneis=6)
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


def floreira(M, mt, rng, P, u, y, w):
    X = P.em(u, y)
    M.caixa((-w / 2, -0.42, 0.3), (w / 2, 0.0, 0.75), mt["porta"], r=0.06, M=X)
    M.caixa((-w / 2 + 0.07, -0.06, 0.36), (w / 2 - 0.07, 0.02, 0.69), mt["terra"], r=0.02, M=X)
    for s in (-1, 1):
        M.caixa((s * (w / 2 - 0.25) - 0.05, -0.44, 0.28), (s * (w / 2 - 0.25) + 0.05, 0.02, 0.77), mt["madeira"], r=0.02, M=X)
    n = int(w / 0.3)
    for i in range(n):
        x = -w / 2 + 0.22 + (w - 0.44) * i / max(1, n - 1)
        z = 0.52 + rng.uniform(-0.08, 0.08)
        f0 = rng.uniform(0, 6.28)
        for k in range(8):               # roseta de folhas; as da frente caem por cima da floreira
            a = f0 + k * 0.785 + rng.uniform(-0.2, 0.2)
            ca, sa = math.cos(a), math.sin(a)
            sobe = 0.25 if sa > 0.5 else rng.uniform(0.5, 1.0)
            M.folha((x + 0.04 * ca, 0.0, z + 0.04 * sa), (ca, sobe, sa), (-ca * sobe, 1.0, -sa * sobe),
                    rng.uniform(0.24, 0.34), 0.15, mt["folha"][(i + k) % 3], sombra=(0.5 * ca, 1.0, 0.5 * sa), curva=0.3, M=X)
        if i % 2 == 0 or rng.random() < 0.5:
            hh = rng.uniform(0.3, 0.48)
            M.cilindro((x, 0.0, z), 0.018, hh, mt["folha"][2], seg=6, ch=0.0, M=X)
            flor_leve(M, mt, X @ T(x, hh, z) @ RX(rng.uniform(0.3, 0.9)), mt["petala"][1 + (i // 2) % 3], 0.1, n=6)


def flor(M, mt, X, m_pet, r=0.07):
    """margarida: 6 petalas em volta do miolo; o eixo y local aponta para fora da flor"""
    for j in range(6):
        a = 2 * math.pi * j / 6
        M.esfera((r * 1.15 * math.cos(a), 0.0, r * 1.15 * math.sin(a)), r * 0.85, m_pet, seg=8, aneis=4, achata=0.4, M=X)
    M.esfera((0.0, 0.015, 0.0), r * 0.7, mt["miolo"], seg=8, aneis=5, achata=0.75, M=X)


def porta(M, mt, P, u, y0, w=1.25, h=2.2):
    X = P.em(u, y0 + h / 2)
    cont = contorno("arco", w, h, 0.05)
    M.moldura(cont, 0.3, 0.26, mt["madeira"], M=X, r=0.07)
    folha = encolhe("arco", w, h, 0.12, 0.05)
    M.prisma(folha, 0.02, 0.1, lambda a, b, c: (a, b, c), mt["porta"], M=X)
    wi = w - 0.3
    r = w / 2 - 0.15
    for k in range(5):                 # tabuas em relevo, alternando dois tons
        a0, a1 = -wi / 2 + wi * k / 5, -wi / 2 + wi * (k + 1) / 5
        am = (a0 + a1) / 2
        topo = h / 2 - w / 2 + math.sqrt(max(0.0, r * r - am * am)) - 0.03
        M.caixa((a0 + 0.012, -h / 2 + 0.16, 0.08), (a1 - 0.012, topo, 0.135), mt["porta"] if k % 2 else mt["porta_cl"],
                r=0.03, seg=1, M=X)
    for yy in (-h / 2 + 0.55, h / 2 - w / 2 - 0.15):      # dobradicas de ferro
        M.caixa((-wi / 2 - 0.03, yy - 0.07, 0.12), (wi / 2 - 0.25, yy + 0.07, 0.17), mt["metal"], r=0.03, M=X)
        M.esfera((-wi / 2 + 0.08, yy, 0.17), 0.05, mt["metal"], seg=10, aneis=6, M=X)
    M.esfera((wi / 2 - 0.18, -0.18, 0.21), 0.09, mt["ouro"], seg=16, aneis=10, M=X)
    M.cilindro((0, 0, 0), 0.04, 0.1, mt["ouro"], seg=10, M=X @ T(wi / 2 - 0.18, -0.18, 0.1) @ RX(math.pi / 2))
    # pedra-chave no alto do arco
    M.prisma([(-0.17, 0.0), (0.17, 0.0), (0.24, 0.36), (-0.24, 0.36)], 0.0, 0.34, lambda a, b, c: (a, b + h / 2 + 0.0, c),
             mt["pedra"][1], r=0.05, M=X)
    # olho magico em forma de janelinha
    M.moldura(contorno("circ", 0.3, 0), 0.07, 0.1, mt["madeira"], M=X @ T(0.0, h / 2 - w / 2 + 0.05, 0.1), r=0.03)
    M.cilindro((0, 0, 0), 0.125, 0.03, mt["vidro"][1], seg=16, ch=0.0, M=X @ T(0.0, h / 2 - w / 2 + 0.05, 0.13) @ RX(math.pi / 2))


def lanterna(M, mt, P, u, y):
    X = P.em(u, y)
    M.caixa((-0.11, -0.2, 0.0), (0.11, 0.56, 0.07), mt["metal"], r=0.03, M=X)
    M.caixa((-0.045, 0.4, 0.05), (0.045, 0.49, 0.42), mt["metal"], r=0.025, M=X)
    M.cilindro((0.0, 0.0, 0.0), 0.03, 0.1, mt["metal"], seg=8, M=X @ T(0.0, 0.33, 0.36))
    c = T(0.0, -0.32, 0.36)
    M.caixa((-0.17, 0.0, -0.17), (0.17, 0.4, 0.17), mt["luz"], r=0.04, M=X @ c)
    for dx in (-0.17, 0.17):
        for dz in (-0.17, 0.17):
            M.caixa((dx - 0.03, -0.02, dz - 0.03), (dx + 0.03, 0.42, dz + 0.03), mt["metal"], r=0.012, seg=1, M=X @ c)
    M.caixa((-0.22, -0.07, -0.22), (0.22, 0.02, 0.22), mt["metal"], r=0.03, M=X @ c)
    M.torno([(0.0, 0.4), (0.29, 0.4), (0.25, 0.46), (0.06, 0.62), (0.05, 0.68), (0.0, 0.69)], mt["metal"], seg=4,
            M=X @ c, ang0=math.pi / 4)


def porta_garagem(M, mt, P, u, w, h, y0):
    X = P.em(u, y0 + h / 2)
    M.moldura(contorno("ret", w + 0.3, h + 0.3, 0.14), 0.3, 0.24, mt["madeira"], M=X, r=0.07)
    M.caixa((-w / 2, -h / 2, 0.02), (w / 2, h / 2, 0.07), mt["garagem_esc"], r=0.0, M=X)
    n = 5
    for i in range(n):
        a = -h / 2 + 0.03 + (h - 0.06) * i / n
        b = -h / 2 + 0.03 + (h - 0.06) * (i + 1) / n
        M.caixa((-w / 2 + 0.03, a + 0.025, 0.04), (w / 2 - 0.03, b - 0.025, 0.15), mt["garagem"], r=0.05, M=X)
        if i == n - 1:                 # janelinhas na fiada de cima
            for k in range(4):
                c = -w / 2 + w * (k + 0.5) / 4
                M.moldura(contorno("ret", 0.62, 0.3, 0.07), 0.07, 0.05, mt["garagem_esc"], M=X @ T(c, (a + b) / 2, 0.14), r=0.02)
                M.caixa((c - 0.28, (a + b) / 2 - 0.12, 0.13), (c + 0.28, (a + b) / 2 + 0.12, 0.16), mt["vidro"][k % 2], r=0.02,
                        seg=1, M=X)
    M.caixa((-0.4, -h / 2 + 0.34, 0.15), (0.4, -h / 2 + 0.44, 0.24), mt["metal"], r=0.04, M=X)
    for s in (-1, 1):
        M.caixa((s * 0.34 - 0.04, -h / 2 + 0.34, 0.12), (s * 0.34 + 0.04, -h / 2 + 0.44, 0.2), mt["metal"], r=0.02, M=X)


# ----------------------------------------------------------------- paredes
def pedras(M, mt, rng, p0, p1, altura=YB, fora=0.12, pula=()):
    """duas fiadas de pedras grandes e arredondadas ao longo da parede (lado de fora = direita de p0 -> p1)"""
    p0, p1 = Vector(p0), Vector(p1)
    eixo = p1 - p0
    comp = eixo.length
    eixo.normalize()
    Tg = UPV.cross(eixo)                     # para fora da parede
    corte = altura * rng.uniform(0.45, 0.58)
    for linha, (y0, y1) in enumerate(((0.0, corte), (corte, altura + 0.06))):
        s = -rng.uniform(0.0, 0.4) if linha else 0.0
        while s < comp:
            ln = rng.uniform(0.55, 1.05)
            a, b = max(0.0, s), min(comp, s + ln)
            s += ln
            if b - a < 0.18 or any(a < q1 and b > q0 for q0, q1 in pula):
                continue
            c = p0 + eixo * ((a + b) / 2)
            Mx = quadro(c, -eixo, UPV, Tg)
            sal = fora + rng.uniform(-0.03, 0.04)
            M.caixa((-(b - a) / 2 + 0.02, y0 + 0.015, -0.3), ((b - a) / 2 - 0.02, y1 - 0.015 + rng.uniform(-0.02, 0.03), sal),
                    mt["pedra"][rng.randrange(3)], r=0.085, seg=2, M=Mx)


def tijolinhos(M, mt, rng, P, u0, u1, y0, y1, n_grupos, evita=()):
    """grupos de tijolos grandes saltados do reboco"""
    feitos = 0
    tent = 0
    while feitos < n_grupos and tent < 200:
        tent += 1
        u = rng.uniform(u0 + 0.6, u1 - 0.6)
        y = rng.uniform(y0 + 0.3, y1 - 0.5)
        if any(a - 0.7 < u < b + 0.7 and c - 0.5 < y < d + 0.5 for a, b, c, d in evita):
            continue
        feitos += 1
        for k in range(rng.randint(2, 4)):
            yy = y + k * 0.3
            if yy > y1 - 0.2:
                break
            uu = u + (0.3 if k % 2 else 0.0) + rng.uniform(-0.04, 0.04)
            for j in range(rng.randint(1, 2)):
                ua = uu + j * 0.62
                if ua + 0.3 > u1 - 0.1 or ua - 0.3 < u0 + 0.1:
                    continue
                P.cx(M, ua - 0.29, yy - 0.125, ua + 0.29, yy + 0.125, -0.03, 0.06 + rng.uniform(0.0, 0.02),
                     mt["tij"][rng.randrange(3)], r=0.045)


def cunhais(M, mt, rng, x, z, y0, y1, dx, dz):
    """tijolos grandes abracando a quina (x, z); dx, dz = +-1 dizem para onde as paredes vao"""
    k, y = 0, y0 + 0.04
    while y + 0.26 < y1:
        la, lb = (0.72, 0.42) if k % 2 == 0 else (0.42, 0.72)
        xa, xb = sorted((x + dx * 0.07, x - dx * la))
        za, zb = sorted((z + dz * 0.07, z - dz * lb))
        # duas placas em L (uma em cada parede): por dentro da casa a quina fica livre para o quarto
        m = mt["tij"][(k + rng.randrange(2)) % 3]
        M.caixa((xa, y, min(z + dz * 0.07, z - dz * 0.06)), (xb, y + 0.26, max(z + dz * 0.07, z - dz * 0.06)), m, r=0.05)
        M.caixa((min(x + dx * 0.07, x - dx * 0.06), y, za), (max(x + dx * 0.07, x - dx * 0.06), y + 0.26, zb), m, r=0.05)
        y += 0.3
        k += 1


def rodape(M, mt, P, u0, u1):
    P.cx(M, u0, YB - 0.02, u1, YB + 0.5, -0.05, 0.02, mt["parede_esc"], r=0.02, seg=1)


# ----------------------------------------------------------------- casa
def casa(M, mt, rng):
    zs = [-CZ + 2 * CZ * i / 16 for i in range(17)]
    # corpo principal: paredes + sotao, com o topo acompanhando a sela do telhado
    corpo_principal(M, mt)
    quarto(M, mt, rng)
    gz = [GZ0 + (GZ1 - GZ0) * i / 12 for i in range(13)]
    corpo(M, CX1 - 0.2, GX1, lambda x: [(GZ0, 0.25)] + [(z, h_gar(z) - ESP_T - 0.02) for z in gz] + [(GZ1, 0.25)],
          mt["parede"], n=2)

    # empenas (frente e fundos): saem 12 cm da parede, com uma viga na base
    def empena_corpo(xc, mw, z0, z1):
        pts = [(xc - mw, PAR - 0.5)]
        for i in range(13):
            x = xc - mw + 2 * mw * i / 12
            pts.append((x, h_emp(xc, mw, x) - ESP_T - 0.02))
        pts.append((xc + mw, PAR - 0.5))
        M.prisma(pts, z0, z1, lambda u, v, w: (u, v, w), mt["parede"], r=0.05)

    empena_corpo(F_XC, F_MW, 0.6, CZ + 0.12)
    empena_corpo(T_XC, T_MW, -CZ - 0.12, -0.6)
    viga(M, (F_XC - F_MW - 0.1, PAR - 0.42, CZ + 0.16), (F_XC + F_MW + 0.1, PAR - 0.42, CZ + 0.16), 0.2, 0.3, mt["madeira"],
         r=0.06)
    viga(M, (T_XC - T_MW - 0.1, PAR - 0.42, -CZ - 0.16), (T_XC + T_MW + 0.1, PAR - 0.42, -CZ - 0.16), 0.2, 0.3,
         mt["madeira"], r=0.06)

    # ---- base de pedra em toda a volta
    volta = [(CX0, CZ), (CX0, -CZ), (CX1, -CZ), (CX1, GZ0), (GX1, GZ0), (GX1, GZ1), (CX1, GZ1), (CX1, CZ), (CX0, CZ)]
    gu = (CX1 + GX1) / 2 + 0.05
    for (xa, za), (xb, zb) in zip(volta, volta[1:]):
        pula = ((GX1 - gu - 2.7, GX1 - gu + 2.7),) if (za == GZ1 and zb == GZ1) else ()
        pedras(M, mt, rng, (xa, 0, za), (xb, 0, zb), pula=pula)
    for x, z in volta[:-1]:               # pedra de quina
        M.caixa((x - 0.2, 0.0, z - 0.2), (x + 0.2, YB + 0.1, z + 0.2), mt["pedra"][2], r=0.09)

    # ---- superficies dos telhados
    xa, xb = CX0 - 0.6, CX1 + 0.6
    S_f = lambda u, r: Vector((u, h_princ(u, r), r))
    S_t = lambda u, r: Vector((u, h_princ(u, r), -r))
    f_top, t_top = topo_emp(F_MW), topo_emp(T_MW)
    R_f, R_t = F_MW + 0.6, T_MW + 0.6
    zf0, zf1 = 0.4, CZ + 0.12 + 0.6
    S_fe = lambda u, r: Vector((F_XC - r, f_top - (A_E * r - B_E * r * r), u))
    S_fd = lambda u, r: Vector((F_XC + r, f_top - (A_E * r - B_E * r * r), u))
    S_te = lambda u, r: Vector((T_XC - r, t_top - (A_E * r - B_E * r * r), -u))
    S_td = lambda u, r: Vector((T_XC + r, t_top - (A_E * r - B_E * r * r), -u))
    gxa, gxb = CX1 - 0.1, GX1 + 0.6
    R_g = G_MZ + 0.65
    S_gf = lambda u, r: Vector((u, G_CUME - (A_G * r - B_G * r * r), G_ZC + r))
    S_gt = lambda u, r: Vector((u, G_CUME - (A_G * r - B_G * r * r), G_ZC - r))

    def sob_empena(p):
        if p.z > 0 and abs(p.x - F_XC) < R_f and p.y < h_emp(F_XC, F_MW, p.x) - 0.12:
            return True
        return p.z < 0 and abs(p.x - T_XC) < R_t and p.y < h_emp(T_XC, T_MW, p.x) - 0.12

    vis_p = lambda p: not sob_empena(p)
    vis_e = lambda p: p.y > h_princ(p.x, p.z) - 0.12
    vis_g = lambda p: p.x > xb - 0.05 or p.y > h_princ(min(p.x, xb), p.z) - 0.1

    n = 0
    for S in (S_f, S_t):
        laje(M, S, xa, xb, R_P, mt["forro"])
        n += telhas(M, mt, rng, S, xa, xb, R_P, vis_p)
    for S in (S_fe, S_fd, S_te, S_td):
        R = R_f if S in (S_fe, S_fd) else R_t
        laje(M, S, zf0, zf1, R, mt["forro"], nu=6, nr=8)
        n += telhas(M, mt, rng, S, zf0, zf1, R, vis_e, tw=0.66, rh=0.48)
    for S in (S_gf, S_gt):
        laje(M, S, gxa, gxb, R_g, mt["forro"], nu=6, nr=8)
        n += telhas(M, mt, rng, S, gxa, gxb, R_g, vis_g)

    # cumeeiras
    cumeeira(M, mt, rng, [(xa - 0.05 + (xb - xa + 0.1) * i / 22, h_princ(xa + (xb - xa) * i / 22, 0.0) + 0.05, 0.0)
                          for i in range(23)])
    zr_f = 0.75
    cumeeira(M, mt, rng, [(F_XC, f_top + 0.05, zf1 + 0.05 - (zf1 + 0.05 - zr_f) * i / 9) for i in range(10)], r=0.18)
    cumeeira(M, mt, rng, [(T_XC, t_top + 0.05, -(zf1 + 0.05) + (zf1 + 0.05 - 1.0) * i / 8) for i in range(9)], r=0.18)
    cumeeira(M, mt, rng, [(gxb + 0.05 - (gxb + 0.05 - xb + 0.3) * i / 12, G_CUME + 0.05, G_ZC) for i in range(13)], r=0.18)

    # tabeiras grossas nas bordas dos telhados e caibros aparentes sob o beiral
    for S in (S_f, S_t):
        tabeira(M, S, xa, R_P, mt["madeira"], (-1, 0, 0))
        tabeira(M, S, xb, R_P, mt["madeira"], (1, 0, 0))
    for S, sg in ((S_fe, 1), (S_fd, 1), (S_te, -1), (S_td, -1)):
        R = R_f if sg > 0 else R_t
        tabeira(M, S, zf1, R, mt["madeira"], (0, 0, sg))
    for S in (S_gf, S_gt):
        tabeira(M, S, gxb, R_g, mt["madeira"], (1, 0, 0))
    for sg, S in ((1, S_f), (-1, S_t)):
        x = xa + 0.5
        while x < xb - 0.3:
            if not (abs(x - (F_XC if sg > 0 else T_XC)) < (R_f if sg > 0 else R_t) + 0.2):
                a = S(x, CZ - 0.25) - UPV * 0.3
                b = S(x, R_P - 0.04) - UPV * 0.27
                viga(M, a, b, 0.16, 0.2, mt["madeira"], r=0.04)
            x += 0.85
    for sg, S in ((1, S_gf), (-1, S_gt)):
        x = CX1 + 0.9
        while x < gxb - 0.2:
            viga(M, S(x, G_MZ - 0.25) - UPV * 0.3, S(x, R_g - 0.04) - UPV * 0.27, 0.16, 0.2, mt["madeira"], r=0.04)
            x += 0.85
    # calha da garagem
    viga(M, S_gf(CX1 + 0.5, R_g + 0.06) - UPV * 0.32, S_gf(gxb - 0.1, R_g + 0.06) - UPV * 0.32, 0.22, 0.18, mt["calha"],
         r=0.07)
    viga(M, (GX1 + 0.16, 0.2, GZ1 + 0.16), (GX1 + 0.16, GPAR - 0.25, GZ1 + 0.16), 0.15, 0.15, mt["calha"],
         cima=(1, 0, 0), r=0.06)
    viga(M, (GX1 + 0.16, GPAR - 0.3, GZ1 + 0.1), S_gf(GX1 + 0.16, R_g + 0.06) - UPV * 0.36, 0.14, 0.14, mt["calha"],
         cima=(1, 0, 0), r=0.05)

    # ---- chamine afunilada, com cinta, chapeu e cano
    chx, chz = -0.9, -1.5
    yb_ch = h_princ(chx, chz) - 0.6
    yt = Y_CUME + 1.9
    quadros, secs = [], []
    for k in range(7):
        t = k / 6
        hl = 0.82 - 0.17 * t
        quadros.append((Vector((chx + 0.05 * t, yb_ch + (yt - yb_ch) * t, chz)), Vector((1, 0, 0)), Vector((0, 0, 1))))
        secs.append(perfil_ret(-hl, hl, -hl * 0.9, hl * 0.9, 0.09))
    M.varre(quadros, lambda k: secs[k], [mt["parede"]], lambda j, k: 0)
    for face, pl, a, b in (("+z", chz + 0.62, chx - 0.6, chx + 0.6), ("-x", chx - 0.68, chz - 0.55, chz + 0.55),
                           ("+x", chx + 0.74, -chz - 0.55, -chz + 0.55), ("-z", chz - 0.62, -chx - 0.6, -chx + 0.6)):
        Pc = Parede(face, pl)
        yy = Y_CUME + 0.25
        for k in range(4):
            uu = (a + b) / 2 + (0.28 if k % 2 else -0.22) * (1 if k < 2 else -1)
            Pc.cx(M, uu - 0.27, yy - 0.11, uu + 0.27, yy + 0.11, -0.06, 0.07, mt["tij"][k % 3], r=0.045)
            yy += 0.3 if k != 1 else 0.55
    M.caixa((chx - 0.85, yt - 0.02, chz - 0.8), (chx + 0.95, yt + 0.34, chz + 0.8), mt["madeira"], r=0.11)
    M.caixa((chx - 0.72, yt + 0.28, chz - 0.66), (chx + 0.82, yt + 0.52, chz + 0.66), mt["tij"][2], r=0.09)
    M.torno([(0.0, yt + 0.5), (0.34, yt + 0.5), (0.3, yt + 0.86), (0.36, yt + 0.9), (0.36, yt + 1.0), (0.26, yt + 1.02),
             (0.24, yt + 0.8), (0.0, yt + 0.8)], mt["tij"][0], seg=18, M=T(chx + 0.05, 0.0, chz))
    M.cilindro((chx + 0.05, yt + 0.8, chz), 0.24, 0.02, mt["metal"], seg=18, ch=0.0)
    BOCA_CHAMINE[:] = [chx + 0.05, yt + 1.0, chz]

    # ---- frente
    F = Parede("+z", CZ)
    FE = Parede("+z", CZ + 0.12)
    rodape(M, mt, F, CX0, CX1)
    janela_aberta(M, mt, F, JAN_FRENTE[0], JAN_Y, JAN_FRENTE[1], JAN_H)
    janela(M, mt, FE, F_XC, PAR + 1.3, 1.25, 1.55, tipo="arco", cruz=(2, 2), peitoril=True, verga=False)
    du = -0.9
    porta(M, mt, F, du, YB)
    lanterna(M, mt, F, du - 1.25, 2.5)
    lanterna(M, mt, F, du + 1.25, 2.5)
    tijolinhos(M, mt, rng, F, CX0 + 0.8, CX1 - 0.8, YB + 0.5, PAR - 0.2, 5,
               evita=((F_XC - 1.6, F_XC + 1.6, 0.5, 3.6), (du - 1.9, du + 1.9, 0.0, 4.0)))
    # degraus de pedra e capacho
    laje_pedra(M, mt, rng, 2.4, 1.1, 0.26, T(du, 0.0, CZ + 0.47))
    laje_pedra(M, mt, rng, 1.9, 0.72, 0.5, T(du, 0.0, CZ + 0.3))
    M.caixa((du - 0.5, 0.49, CZ + 0.12), (du + 0.5, 0.56, CZ + 0.56), mt["tapete"], r=0.03)
    # garagem
    G = Parede("+z", GZ1)
    rodape(M, mt, G, CX1, GX1)
    porta_garagem(M, mt, G, gu, 4.7, 2.45, YB - 0.38)
    lanterna(M, mt, G, gu, 3.25)
    for k in (-1, 0, 1):                 # soleira da garagem: tres lajes de pedra
        laje_pedra(M, mt, rng, 1.86, 1.2, 0.13, T(gu + k * 1.82, 0.0, GZ1 + 0.62))

    # ---- fundos
    B = Parede("-z", -CZ)
    rodape(M, mt, B, -CX1, -CX0)
    janela(M, mt, B, 6.3, 2.15, 1.7, 1.55)
    floreira(M, mt, rng, B, 6.3, 2.15 - 0.78 - 0.3, 1.9)
    janela(M, mt, B, 2.6, 2.05, 1.7, 1.5, verga=False)
    janela(M, mt, Parede("-z", -CZ - 0.12), -T_XC, PAR + 1.2, 1.1, 0, tipo="circ", cruz=(2, 2), peitoril=False)
    janela(M, mt, B, -0.9, 2.3, 1.1, 1.2)
    tijolinhos(M, mt, rng, B, -CX1 + 0.6, -CX0 - 0.8, YB + 0.5, PAR - 0.2, 6,
               evita=((5.3, 7.3, 0.8, 3.6), (1.6, 3.6, 0.8, 3.6), (-1.6, -0.2, 1.4, 3.2)))
    BG = Parede("-z", GZ0)
    rodape(M, mt, BG, -GX1, -CX1)
    janela(M, mt, BG, -(CX1 + GX1) / 2, 2.0, 1.5, 1.2)
    tijolinhos(M, mt, rng, BG, -GX1 + 0.8, -CX1 - 0.3, YB + 0.5, GPAR - 0.3, 2, evita=((-7.4, -5.1, 1.0, 3.0),))

    # ---- lado esquerdo (x = CX0): empena alta com janela, respiro redondo e lanterna
    E = Parede("-x", CX0)
    rodape(M, mt, E, -CZ, CZ)
    janela_aberta(M, mt, E, JAN_LADO[0], JAN_Y, JAN_LADO[1], JAN_H)
    janela(M, mt, E, 0.0, PAR + 1.75, 1.0, 0, tipo="circ", cruz=(2, 2), peitoril=False)
    lanterna(M, mt, E, 2.6, 2.7)
    tijolinhos(M, mt, rng, E, -CZ + 0.8, CZ - 0.8, YB + 0.5, PAR - 0.1, 4, evita=((-1.2, 1.2, 0.6, 3.4), (2.2, 3.0, 2.0, 3.2)))
    tijolinhos(M, mt, rng, E, -2.2, 2.2, PAR + 0.2, PAR + 1.0, 1, evita=((-0.7, 0.7, PAR + 1.0, PAR + 2.5),))

    # ---- lado direito (garagem, x = GX1) e o pedaco de empena principal por cima da garagem
    D = Parede("+x", GX1)
    rodape(M, mt, D, -GZ1, -GZ0)
    janela(M, mt, D, -G_ZC, 2.0, 1.5, 1.35)
    janela(M, mt, D, -G_ZC, GPAR + 1.15, 0.8, 0, tipo="circ", cruz=(2, 2), peitoril=False)
    tijolinhos(M, mt, rng, D, -GZ1 + 0.8, -GZ0 - 0.8, YB + 0.5, GPAR - 0.2, 3, evita=((-1.4, 0.8, 0.9, 3.1),))

    # ---- cunhais (tijolos de quina)
    for x, z, dx, dz, y1 in ((CX0, CZ, -1, 1, PAR), (CX0, -CZ, -1, -1, PAR), (CX1, -CZ, 1, -1, PAR),
                             (GX1, GZ0, 1, -1, GPAR), (GX1, GZ1, 1, 1, GPAR), (CX1, CZ, 1, 1, PAR)):
        cunhais(M, mt, rng, x, z, YB + 0.08, y1 + 0.05, dx, dz)

    # ---- cata-vento na ponta da cumeeira
    vx = xa + 1.4
    vy = h_princ(vx, 0.0) + 0.2
    M.cilindro((vx, vy, 0.0), 0.035, 1.5, mt["metal"], seg=8)
    M.esfera((vx, vy + 0.55, 0.0), 0.1, mt["ouro"], seg=12, aneis=8)
    for a in (0.0, math.pi / 2):
        viga(M, Vector((vx, vy + 0.85, 0.0)) - Vector((math.cos(a), 0, math.sin(a))) * 0.45,
             Vector((vx, vy + 0.85, 0.0)) + Vector((math.cos(a), 0, math.sin(a))) * 0.45, 0.04, 0.04, mt["metal"], r=0.01)
    Xv = T(vx, vy + 1.3, 0.0) @ RY(0.5)
    M.prisma([(-0.75, -0.04), (0.25, -0.04), (0.25, -0.2), (0.75, 0.0), (0.25, 0.2), (0.25, 0.04), (-0.75, 0.04),
              (-0.95, 0.22), (-0.6, 0.0), (-0.95, -0.22)], -0.025, 0.025, lambda u, v, w: (u, v, w), mt["ouro"], M=Xv)
    M.esfera((vx, vy + 1.52, 0.0), 0.07, mt["ouro"], seg=10, aneis=6)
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


def flor_solta(M, mt, cor=1):
    M.cilindro((0, 0, 0), 0.02, 0.42, mt["folha"][2], seg=6, ch=0.0)
    M.esfera((0.07, 0.16, 0.0), 0.07, mt["folha"][1], seg=8, aneis=4, achata=0.35)
    flor(M, mt, T(0, 0.42, 0) @ RX(0.5), mt["petala"][cor], 0.09)


def fumaca(M, mt, rng):
    """coluna de fumaca: nasce estreita e escura na boca da chamine, sobe torcendo com o vento, vai abrindo em
    rolos cada vez maiores e mais claros e se desfaz em tufos soltos la em cima. Origem = boca da chamine."""
    centro = lambda t: Vector((2.3 * t ** 1.6 + 0.22 * math.sin(6.5 * t), 5.4 * t, 0.55 * t + 0.2 * math.sin(4.2 * t + 1.0)))
    n = 15
    for i in range(n):
        t = (i / (n - 1)) ** 0.85
        c = centro(t)
        r = 0.2 + 0.78 * t ** 0.8
        tom = mt["fumo"][0 if t < 0.22 else (1 if t < 0.55 else 2)]
        solto = t > 0.82                       # no alto a coluna se rasga em tufos separados
        if solto:
            c = c + Vector((rng.uniform(-0.5, 0.7), rng.uniform(-0.1, 0.4), rng.uniform(-0.6, 0.6)))
            r *= 0.55
        M.esfera(c, r, tom, seg=12, aneis=7, achata=rng.uniform(0.82, 0.96))
        for _ in range(4 if not solto else 2):               # rolos menores em volta: tiram a cara de bola
            a, b = rng.uniform(0, 6.28), rng.uniform(-0.5, 0.9)
            o = Vector((math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)))
            rr = r * rng.uniform(0.42, 0.68)
            M.esfera(c + o * (r * 0.72), rr, tom if rng.random() < 0.7 else mt["fumo"][2], seg=10, aneis=6,
                     achata=rng.uniform(0.8, 1.0))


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


# cercas-vivas presas a casa: (x, z, giro, (comprimento, altura, largura), estilo)
JARDIM = [
    (-7.75, CZ + 0.95, 0.0, (2.2, 1.05, 1.0), "folhas"),
    (CX0 - 0.9, 3.1, math.pi / 2, (1.8, 0.95, 0.95), "recorte"),
]
ESTILOS = ("folhas", "folhao", "capim", "recorte")


def build():
    c = col("COL_Casa")
    limpa(c)
    mt = mats()
    rng = random.Random(11)
    M = Malha()
    n = casa(M, mt, rng)
    # jardim preso a casa: cercas-vivas, vasos, caminho de lajes e uma unica caixa de correio
    for x, z, giro, dims, estilo in JARDIM:
        tmp = Malha()
        arbusto(tmp, mt, rng, dims, estilo)
        M.anexa(tmp, T(x, 0.0, z) @ RY(giro))
    for x in (-2.55, 0.75):
        tmp = Malha()
        vaso(tmp, mt, rng)
        M.anexa(tmp, T(x, 0.0, CZ + 0.52))
    du = -0.9
    for i in range(7):                   # caminho de lajes: da pista de brinquedo ate o portao da cerca
        laje_pedra(M, mt, rng, rng.uniform(1.15, 1.45), rng.uniform(0.7, 0.85), 0.12,
                   T(du + 0.22 * math.sin(i * 1.9), 0.0, CZ + 2.6 + i * 0.98) @ RY(rng.uniform(-0.16, 0.16)))
    tmp = Malha()
    correio(tmp, mt)
    M.anexa(tmp, T(du + 1.8, 0.0, CZ + 6.3) @ RY(0.45) @ Matrix.Diagonal((1.2, 1.2, 1.2, 1.0)))
    o = M.objeto("SM_Casa", c, vivo=42.0)

    # pecas soltas para o jogo espalhar no gramado; no Blender ficam numa fileira afastada da casa
    # (a fumaca fica no lugar dela, saindo da chamine)
    bx, by, bz = BOCA_CHAMINE
    soltos = [("SM_Arbusto_" + e.capitalize(), (lambda e_: lambda m_: arbusto(m_, mt, random.Random(3), (1.8, 1.0, 1.0), e_))(e),
               (26.0 + 3.0 * i, 0.0, 0.0)) for i, e in enumerate(ESTILOS)]
    soltos += [
        ("SM_Laje_Pedra", lambda m_: laje_pedra(m_, mt, random.Random(8), 1.3, 0.8), (38.5, 0.0, 0.0)),
        ("SM_Tufo_Grama", lambda m_: tufo(m_, mt, random.Random(5)), (40.5, 0.0, 0.0)),
        ("SM_Flor", lambda m_: flor_solta(m_, mt), (42.0, 0.0, 0.0)),
        ("SM_Correio", lambda m_: correio(m_, mt), (44.0, 0.0, 0.0)),
        ("SM_Fumaca", lambda m_: fumaca(m_, mt, random.Random(2)), (bx, -bz, by - 0.05)),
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
