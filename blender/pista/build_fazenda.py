# -*- coding: utf-8 -*-
"""
A fazenda no meio do campo (blender/pista/build_fazenda.py).

Modelos em METROS (o jogo poe cada um K vezes maior, como a casa), coordenadas do jogo (y para cima),
cada um montado na origem com a frente para +z:

- SM_Celeiro: celeiro vermelho de telhado holandes (gambrel) de ardosia azul, tabuas verticais com mata-juntas,
  acabamento creme, portas de correr com o X, o vao aberto com feno la dentro, janela do sotao, dois lampioes,
  a lanterna (cupula) no alto com o galo cata-vento, o alpendre do lado esquerdo com barris e fardos redondos e
  a base de pedra. 12 x 8 m, 7,5 m de altura.
- SM_Silo: silo de blocos de pedra creme com duas cintas laranja, base de pedra cinza, domo vermelho com nervuras
  e a escada de marinheiro. 3,5 x 3,5 m, 9 m de altura.
- a roca: SM_Milho, SM_Girassol, SM_Repolho, SM_Abobora, SM_Fardo (rolo de feno), SM_Cerca (um lance de cerca).
- trigal(): os canteiros de trigo (e de terra arada) sao malhas feitas no lugar, que seguem o chao.
"""
import math
import random
import bmesh
from mathutils import Vector, Matrix
from kit import *
import build_natureza as bn

UP = Vector((0.0, 1.0, 0.0))


# ----------------------------------------------------------------- materiais
def mats(mt):
    e = lambda n, c, r=0.75, **k: mat(n, c, rug=r, **k)
    mt["faz"] = dict(
        tabua=e("MAT_Casa_Madeira_Celeiro", "#C23C2C", 0.7),
        creme=e("MAT_Casa_Madeira_Creme", "#F2E0B6", 0.7),
        viga=e("MAT_Casa_Madeira_Viga", "#B9833F", 0.75),
        telha=e("MAT_Casa_Telha_Ardosia", "#5560A2", 0.6),
        telha_cl=e("MAT_Casa_Telha_Ardosia_Clara", "#6C77B8", 0.6),
        pedra=e("MAT_Casa_Pedra_Base", "#A39C93", 0.9),
        pedra_esc=e("MAT_Casa_Pedra_Base_Escura", "#857E77", 0.9),
        dentro=e("MAT_Celeiro_Dentro", "#4A2E1B", 0.9),
        piso=e("MAT_Celeiro_Piso", "#B88A4C", 0.85),
        feno=e("MAT_Feno", "#EEC55A", 0.9),
        feno_esc=e("MAT_Feno_Escuro", "#C99A36", 0.9),
        vidro=e("MAT_Celeiro_Vidro", "#2B2638", 0.25),
        luz=mat("MAT_Lampiao_Luz", "#FFE3A0", rug=0.3, emis="#FFB54A", forca=5.0),
        janela_luz=mat("MAT_Janela_Luz", "#FFD98A", rug=0.3, emis="#FFB040", forca=2.2),
        ferro=e("MAT_Ferro", "#34343E", 0.45, metal=0.6),
        galo=e("MAT_Galo", "#F0A52C", 0.35, metal=0.4),
        barril=e("MAT_Barril", "#9C6634", 0.75),
        silo=e("MAT_Casa_Pedra_Silo", "#EADDC4", 0.85),
        silo_junta=e("MAT_Silo_Junta", "#C9BBA2", 0.9),
        cinta=e("MAT_Silo_Cinta", "#E2953A", 0.5),
        domo=e("MAT_Silo_Domo", "#D8402F", 0.45),
        domo_cl=e("MAT_Silo_Domo_Claro", "#EE5C45", 0.45),
        # roca
        talo=e("MAT_Roca_Talo", "#6FA83A", 0.7),
        folha=e("MAT_Roca_Folha", "#4F9A30", 0.7),
        folha_cl=e("MAT_Roca_Folha_Clara", "#8CC444", 0.7),
        espiga=e("MAT_Milho_Espiga", "#F5CE3E", 0.6),
        palha=e("MAT_Milho_Palha", "#B9D46A", 0.7),
        petala=e("MAT_Girassol_Petala", "#FFC61E", 0.6),
        miolo=e("MAT_Girassol_Miolo", "#6B3B1C", 0.85),
        repolho=e("MAT_Repolho", "#9ED36A", 0.7),
        repolho_esc=e("MAT_Repolho_Escuro", "#5DA544", 0.7),
        abobora=e("MAT_Abobora", "#F08A24", 0.55),
        abobora_cab=e("MAT_Abobora_Cabo", "#6C8A2E", 0.7),
        arada=e("MAT_Terra_Arada", "#8C5A34", 0.95),
        trigo=e("MAT_Trigo", "#FFFFFF", 0.8),
    )
    return mt


# ----------------------------------------------------------------- utilidades
def viga(M, a, b, larg, alt, m, normal=(0.0, 0.0, 1.0), r=0.02):
    """caixa de a ate b (eixo), larg na direcao 'normal' (espessura) e alt na terceira direcao"""
    a, b = Vector(a), Vector(b)
    x = b - a
    L = x.length
    x.normalize()
    z = Vector(normal)
    z = (z - x * z.dot(x)).normalized()
    y = z.cross(x)
    X = Matrix((
        (x.x, y.x, z.x, a.x),
        (x.y, y.y, z.y, a.y),
        (x.z, y.z, z.z, a.z),
        (0.0, 0.0, 0.0, 1.0)))
    M.caixa((0.0, -alt / 2, -larg / 2), (L, alt / 2, larg / 2), m, r=r, seg=1, M=X)


def placa(M, poly, z0, z1, m, r=0.0):
    """poligono no plano xy (u = x, v = y), extrudado em z de z0 a z1"""
    M.prisma(poly, z0, z1, lambda u, v, w: (u, v, w), m, r=r, seg=1)


# perfil do telhado holandes (meia largura W, parede ate HP): (x, y) da beira esquerda ate a direita
W, D, HP = 3.8, 4.0, 3.3
JOELHO = (2.55, 4.95)
CUME = 6.0


def gambrel(x):
    """altura da empena no ponto x (|x| <= W)"""
    ax = abs(x)
    if ax >= JOELHO[0]:
        return HP + (JOELHO[1] - HP) * (W - ax) / (W - JOELHO[0])
    return JOELHO[1] + (CUME - JOELHO[1]) * (JOELHO[0] - ax) / JOELHO[0]


PERFIL = [(-W, HP), (-JOELHO[0], JOELHO[1]), (0.0, CUME), (JOELHO[0], JOELHO[1]), (W, HP)]


def lampiao(M, F, p, para):
    """lampiao de parede: braco de ferro, caixinha de vidro acesa e o chapeu. para = direcao para fora da parede"""
    p, para = Vector(p), Vector(para).normalized()
    c = p + para * 0.32
    viga(M, p + UP * 0.28, c + UP * 0.28, 0.05, 0.05, F["ferro"], normal=UP.cross(para))
    M.caixa((c.x - 0.13, c.y - 0.16, c.z - 0.13), (c.x + 0.13, c.y + 0.16, c.z + 0.13), F["luz"], r=0.02)
    for sx in (-1, 1):
        for sz in (-1, 1):
            M.caixa((c.x + sx * 0.13 - 0.02, c.y - 0.17, c.z + sz * 0.13 - 0.02),
                    (c.x + sx * 0.13 + 0.02, c.y + 0.17, c.z + sz * 0.13 + 0.02), F["ferro"], r=0.0)
    M.torno([(0.0, c.y + 0.17), (0.21, c.y + 0.17), (0.04, c.y + 0.33), (0.0, c.y + 0.35)], F["ferro"], seg=8,
            M=T(c.x, 0.0, c.z))
    M.caixa((c.x - 0.1, c.y - 0.22, c.z - 0.1), (c.x + 0.1, c.y - 0.16, c.z + 0.1), F["ferro"], r=0.01)


def janela(M, F, cx, cy, w, h, z, sinal=1, luz=False, cruz=True):
    """janela de moldura creme e cruz no meio, na parede de normal +z (sinal = 1) ou -z"""
    zf = z + sinal * 0.03
    M.caixa((cx - w / 2, cy - h / 2, min(z, zf) - 0.01), (cx + w / 2, cy + h / 2, max(z, zf) + 0.01),
            F["janela_luz"] if luz else F["vidro"], r=0.0)
    t, s = 0.12, sinal * 0.1
    za, zb = sorted((z, z + s))
    M.caixa((cx - w / 2 - t, cy + h / 2, za), (cx + w / 2 + t, cy + h / 2 + t, zb), F["creme"], r=0.02)
    M.caixa((cx - w / 2 - t - 0.06, cy - h / 2 - t, za), (cx + w / 2 + t + 0.06, cy - h / 2, zb + sinal * 0.04), F["creme"], r=0.02)
    for sx in (-1, 1):
        M.caixa((cx + sx * (w / 2 + t / 2) - t / 2, cy - h / 2, za), (cx + sx * (w / 2 + t / 2) + t / 2, cy + h / 2, zb),
                F["creme"], r=0.02)
    if cruz:
        M.caixa((cx - 0.04, cy - h / 2, za), (cx + 0.04, cy + h / 2, zb - sinal * 0.02), F["creme"], r=0.01)
        M.caixa((cx - w / 2, cy - 0.04, za), (cx + w / 2, cy + 0.04, zb - sinal * 0.02), F["creme"], r=0.01)


def porta_x(M, F, x0, x1, y0, y1, z, sinal=1):
    """porta de tabua vermelha com a moldura creme e o X"""
    za, zb = sorted((z, z + sinal * 0.09))
    M.caixa((x0, y0, za), (x1, y1, zb), F["tabua"], r=0.02)
    t = 0.14
    zc = (z + sinal * 0.09, z + sinal * 0.16)
    zc = sorted(zc)
    for a, b in (((x0, y0), (x1, y0 + t)), ((x0, y1 - t), (x1, y1)), ((x0, y0), (x0 + t, y1)), ((x1 - t, y0), (x1, y1))):
        M.caixa((a[0], a[1], zc[0]), (b[0], b[1], zc[1]), F["creme"], r=0.025)
    zm = (zc[0] + zc[1]) / 2
    for (xa, ya), (xb, yb) in (((x0 + t, y0 + t), (x1 - t, y1 - t)), ((x0 + t, y1 - t), (x1 - t, y0 + t))):
        viga(M, (xa, ya, zm), (xb, yb, zm), zc[1] - zc[0], 0.13, F["creme"], normal=(0, 0, 1))


def telhado_plano(M, F, a, b, comp_z, z0, rng, fileiras=None, esp=0.12):
    """uma agua do telhado de ardosia: do ponto a (baixo) ate b (alto) no plano xy, de z0 ate z0 + comp_z.
    Fileiras de telhas em degrau (cada uma por cima da de baixo), cortadas em placas com junta desencontrada"""
    a, b = Vector(a), Vector(b)
    s = b - a
    L = s.length
    s.normalize()
    n = Vector((-s.y, s.x))                                          # normal para fora (para cima)
    if n.y < 0:
        n = -n
    # a laje
    p0, p1 = a, b
    poly = [(p0.x, p0.y), (p1.x, p1.y), (p1.x - n.x * esp, p1.y - n.y * esp), (p0.x - n.x * esp, p0.y - n.y * esp)]
    M.prisma(poly, z0, z0 + comp_z, lambda u, v, w: (u, v, w), F["telha"], r=0.0)
    k = fileiras or max(2, int(L / 0.42))
    passo = L / k
    for i in range(k):
        t0 = i * passo - 0.06
        base = a + s * t0 + n * 0.03
        alto = a + s * (t0 + passo + 0.08) + n * 0.03
        largura = 0.62
        nz = max(1, int(comp_z / largura))
        dz = comp_z / nz
        des = (i % 2) * dz * 0.5
        zz = z0 - des
        j = 0
        while zz < z0 + comp_z - 1e-3:
            za, zb = max(z0, zz + 0.03), min(z0 + comp_z, zz + dz - 0.03)
            if zb - za > 0.08:
                m = F["telha_cl"] if rng.random() < 0.22 else F["telha"]
                lev = 0.05 + 0.02 * rng.random()
                q = [(base.x, base.y), (alto.x, alto.y), (alto.x + n.x * 0.04, alto.y + n.y * 0.04),
                     (base.x + n.x * lev, base.y + n.y * lev)]
                M.prisma(q, za, zb, lambda u, v, w: (u, v, w), m, r=0.012, seg=1)
            zz += dz
            j += 1


# ----------------------------------------------------------------- celeiro
def celeiro(M, mt, rng):
    F = mt["faz"]
    # --- base de pedra (blocos desencontrados) em volta do corpo principal, menos no vao da porta
    def fiada(xa, za, xb, zb, h=0.5, pula=None):
        L = math.hypot(xb - xa, zb - za)
        ux, uz = (xb - xa) / L, (zb - za) / L
        t = 0.0
        while t < L - 0.05:
            w = min(rng.uniform(0.6, 1.05), L - t)
            if pula is None or not (pula[0] < xa + ux * (t + w / 2) < pula[1] and za > 0):
                cx0, cz0 = xa + ux * t, za + uz * t
                cx1, cz1 = xa + ux * (t + w - 0.05), za + uz * (t + w - 0.05)
                nx, nz = -uz, ux
                p = [(cx0 - nx * 0.14, cz0 - nz * 0.14), (cx1 - nx * 0.14, cz1 - nz * 0.14),
                     (cx1 + nx * 0.14, cz1 + nz * 0.14), (cx0 + nx * 0.14, cz0 + nz * 0.14)]
                hh = h * rng.uniform(0.9, 1.08)
                M.prisma(p, -0.1, hh, lambda u, v, w: (u, w, v),
                         F["pedra"] if rng.random() < 0.7 else F["pedra_esc"], r=0.05, seg=1)
            t += w
    fiada(-W - 0.05, D + 0.05, W + 0.05, D + 0.05, pula=(-1.75, 1.75))
    fiada(W + 0.05, D + 0.05, W + 0.05, -D - 0.05)
    fiada(W + 0.05, -D - 0.05, -W - 0.05, -D - 0.05)
    fiada(-W - 0.05, -D - 0.05, -W - 0.05, D + 0.05)

    y0 = 0.42
    e = 0.14                                  # espessura da parede
    # --- paredes laterais
    for sx in (-1, 1):
        x = sx * W
        M.caixa((min(x, x - sx * e), y0, -D), (max(x, x - sx * e), HP, D), F["tabua"], r=0.0)
    # --- empenas (frente com o vao da porta, fundo inteiro)
    PV = 1.75                                 # meia largura do vao
    HV = 3.05
    gab = [(-W, HP)] + [(x, y) for x, y in PERFIL[1:-1]] + [(W, HP)]
    for sz in (1, -1):
        z = sz * D
        za, zb = sorted((z, z - sz * e))
        placa(M, gab, za, zb, F["tabua"])
        if sz > 0:
            M.caixa((-W, y0, za), (-PV, HP, zb), F["tabua"], r=0.0)
            M.caixa((PV, y0, za), (W, HP, zb), F["tabua"], r=0.0)
            M.caixa((-PV, HV, za), (PV, HP, zb), F["tabua"], r=0.0)
        else:
            M.caixa((-W, y0, za), (W, HP, zb), F["tabua"], r=0.0)
    # --- mata-juntas (ripas verticais): as tabuas em pe
    passo = 0.42
    for sz in (1, -1):
        z = sz * D
        x = -W + 0.3
        while x < W - 0.25:
            topo = gambrel(x) - 0.12
            if sz > 0 and -PV - 0.05 < x < PV + 0.05:
                if topo > HV + 0.2:
                    M.caixa((x - 0.035, HV + 0.12, z), (x + 0.035, topo, z + sz * 0.03), F["tabua"], r=0.0)
            else:
                M.caixa((x - 0.035, y0, min(z, z + sz * 0.03)), (x + 0.035, topo, max(z, z + sz * 0.03)), F["tabua"], r=0.0)
            x += passo
    for sx in (-1, 1):
        z = -D + 0.3
        while z < D - 0.25:
            M.caixa((min(sx * W, sx * (W + 0.03)), y0, z - 0.035), (max(sx * W, sx * (W + 0.03)), HP - 0.12, z + 0.035),
                    F["tabua"], r=0.0)
            z += passo
    # --- acabamento creme: cantos, faixa do sotao, beiral da empena e moldura do vao
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (W + 0.02), sz * (D + 0.02)
            M.caixa((x - 0.14, y0 - 0.05, z - 0.14), (x + 0.14, HP + 0.02, z + 0.14), F["creme"], r=0.03)
    for sz in (1, -1):
        z = sz * (D + 0.06)
        M.caixa((-W, HP - 0.08, z - 0.06), (W, HP + 0.12, z + 0.06), F["creme"], r=0.03)
        for (xa, ya), (xb, yb) in zip(PERFIL, PERFIL[1:]):
            viga(M, (xa * 1.06, ya - 0.12, z + sz * 0.12), (xb * 1.06 if xb else 0.0, yb + 0.02, z + sz * 0.12),
                 0.16, 0.32, F["creme"], normal=(0, 0, 1))
    zf = D + 0.04
    M.caixa((-PV - 0.2, y0 - 0.1, zf - 0.05), (-PV, HV + 0.18, zf + 0.12), F["creme"], r=0.03)
    M.caixa((PV, y0 - 0.1, zf - 0.05), (PV + 0.2, HV + 0.18, zf + 0.12), F["creme"], r=0.03)
    M.caixa((-PV - 0.35, HV, zf - 0.05), (PV + 0.35, HV + 0.24, zf + 0.14), F["creme"], r=0.03)
    M.esfera((0.0, HV + 0.12, zf + 0.17), 0.08, F["galo"], seg=8, aneis=4)
    # trilho e portas de correr (abertas, encostadas dos lados do vao)
    M.caixa((-W + 0.1, HV + 0.3, zf + 0.12), (W - 0.1, HV + 0.42, zf + 0.2), F["ferro"], r=0.02)
    porta_x(M, F, -W + 0.12, -PV - 0.05, y0 + 0.02, HV + 0.28, zf + 0.15)
    porta_x(M, F, PV + 0.05, W - 0.12, y0 + 0.02, HV + 0.28, zf + 0.15)
    # --- por dentro: piso de tabua, fundo escuro e o feno empilhado
    M.caixa((-W + e, 0.0, -D + e), (W - e, y0, D), F["piso"], r=0.0)
    M.caixa((-W + e, y0, -D + e), (W - e, HP + 1.5, -D + e + 0.05), F["dentro"], r=0.0)
    for sx in (-1, 1):
        M.caixa((min(sx * (W - e), sx * (W - e - 0.05)), y0, -D), (max(sx * (W - e), sx * (W - e - 0.05)), HP, D - e),
                F["dentro"], r=0.0)
    M.caixa((-W + e, HP + 0.05, -D + e), (W - e, HP + 0.2, D - e), F["dentro"], r=0.0)       # o forro do sotao
    for i, (x, z, y) in enumerate(((-1.0, 1.4, 0), (0.25, 1.1, 0), (1.3, 0.2, 0), (-0.4, 0.0, 0), (0.6, -1.2, 0),
                                   (-0.9, -0.9, 1), (0.9, -0.5, 1), (-0.1, 0.9, 1))):
        yb = y0 + y * 0.62
        M.caixa((x - 0.6, yb, z - 0.4), (x + 0.6, yb + 0.6, z + 0.4), F["feno"] if i % 3 else F["feno_esc"], r=0.08, seg=2)
    # --- janela do sotao e lampioes
    janela(M, F, 0.0, 4.25, 1.25, 0.95, D + 0.02, 1)
    janela(M, F, 0.0, 4.25, 1.25, 0.95, -D - 0.02, -1, luz=True)
    lampiao(M, F, (0.0, 5.15, D + 0.12), (0, 0, 1))
    lampiao(M, F, (W - 0.2, 2.75, D + 0.12), (0, 0, 1))
    # --- telhado holandes (4 aguas de ardosia + cumeeira)
    zt = D + 0.45
    beira = 0.45
    for sx in (-1, 1):
        a = Vector((sx * (W + beira), HP - beira * 0.95))
        k = Vector((sx * JOELHO[0], JOELHO[1]))
        c = Vector((0.0, CUME))
        for p, q in ((a, k), (k, c)):
            telhado_plano(M, F, p, q, 2 * zt, -zt, rng)
    M.caixa((-0.16, CUME - 0.05, -zt - 0.04), (0.16, CUME + 0.16, zt + 0.04), F["telha_cl"], r=0.05)
    # --- a lanterna no alto (cupula) e o galo
    cy0 = CUME - 0.25
    s = 0.6
    M.caixa((-s, cy0, -s), (s, cy0 + 0.95, s), F["tabua"], r=0.02)
    for sx in (-1, 1):
        for sz in (-1, 1):
            M.caixa((sx * s - 0.08, cy0, sz * s - 0.08), (sx * s + 0.08, cy0 + 0.98, sz * s + 0.08), F["creme"], r=0.02)
    for sz in (-1, 1):
        janela(M, F, 0.0, cy0 + 0.5, 0.6, 0.45, sz * (s + 0.01), sz, cruz=True)
    for sx in (-1, 1):
        M.caixa((min(sx * s, sx * (s + 0.02)), cy0 + 0.3, -0.3), (max(sx * s, sx * (s + 0.02)), cy0 + 0.72, 0.3), F["vidro"], r=0.0)
    ct = cy0 + 0.95
    M.caixa((-s - 0.12, ct, -s - 0.12), (s + 0.12, ct + 0.1, s + 0.12), F["creme"], r=0.03)
    M.torno([(0.0, ct + 0.1), (1.0, ct + 0.1), (0.0, ct + 0.75)], F["telha"], seg=4, ang0=math.pi / 4)
    M.cilindro((0.0, ct + 0.6, 0.0), 0.03, 0.75, F["ferro"], seg=6)
    M.esfera((0.0, ct + 0.78, 0.0), 0.06, F["galo"], seg=8, aneis=4)
    # galo de perfil (no plano xy), dourado
    galo = [(-0.34, 0.0), (-0.12, 0.02), (0.1, 0.0), (0.2, 0.08), (0.24, 0.22), (0.3, 0.3), (0.36, 0.28), (0.33, 0.36),
            (0.27, 0.42), (0.22, 0.38), (0.19, 0.26), (0.08, 0.18), (-0.08, 0.2), (-0.22, 0.3), (-0.36, 0.48),
            (-0.44, 0.36), (-0.4, 0.18)]
    yg = ct + 1.32
    M.prisma(galo, -0.035, 0.035, lambda u, v, w: (u * 1.3, yg + v * 1.3, w), F["galo"], r=0.012, seg=1)
    M.caixa((-0.15, yg - 0.02, -0.03), (0.15, yg + 0.03, 0.03), F["galo"], r=0.01)
    viga(M, (0.0, yg - 0.22, 0.0), (0.0, yg + 0.02, 0.0), 0.04, 0.04, F["ferro"], normal=(0, 0, 1))
    for d in ((0.32, 0, 0), (-0.32, 0, 0), (0, 0, 0.32), (0, 0, -0.32)):
        viga(M, (0.0, yg - 0.2, 0.0), (d[0], yg - 0.2, d[2]), 0.025, 0.025, F["ferro"], normal=UP)
    # --- o alpendre do lado esquerdo
    xa, xb = -W, -W - 4.0
    ya, yb = HP - 0.15, 2.45
    za = D - 0.2
    for z in (-za, 0.0, za):
        M.caixa((xb + 0.15, 0.0, z - 0.25), (xb + 0.65, 0.22, z + 0.25), F["pedra"], r=0.05, seg=1)
        M.caixa((xb + 0.28, 0.2, z - 0.12), (xb + 0.52, yb, z + 0.12), F["viga"], r=0.03)
        viga(M, (xb + 0.4, yb - 0.9, z + 0.0), (xb + 1.3, yb - 0.02, z), 0.14, 0.14, F["viga"], normal=(0, 0, 1))
    M.caixa((xb + 0.2, yb - 0.12, -za - 0.3), (xb + 0.6, yb + 0.12, za + 0.3), F["viga"], r=0.03)
    for z in (-za, 0.0, za):
        viga(M, (xb + 0.3, yb + 0.05, z), (xa, ya - 0.1, z), 0.14, 0.18, F["viga"], normal=(0, 0, 1))
    telhado_plano(M, F, (xb - 0.15, yb - 0.02), (xa + 0.2, ya + 0.3), 2 * (za + 0.5), -za - 0.5, rng)
    # janela acesa na parede de dentro do alpendre (parede x = -W, normal -x): moldura girada
    Mj = Malha()
    janela(Mj, F, 0.0, 1.85, 0.8, 0.7, 0.0, 1, luz=True)
    M.anexa(Mj, T(-W - 0.02, 0.0, 1.2) @ RY(-math.pi / 2))
    # barris e fardos debaixo do alpendre
    for x, z in ((-W - 2.9, 2.2), (-W - 2.1, 2.85)):
        barril(M, F, (x, 0.0, z), 0.42, 1.0)
    for x, z, y in ((-W - 1.3, 2.6, 0.0), (-W - 1.3, 1.2, 0.0), (-W - 1.3, 1.9, 0.95)):
        fardo(M, F, (x, y, z), 0.5, 1.0, eixo="x")
    fardo(M, F, (-W - 2.6, 0.0, -1.0), 0.5, 1.0, eixo="x")


def barril(M, F, c, r, h):
    c = Vector(c)
    perfil = [(0.0, 0.0), (r * 0.86, 0.0), (r, h * 0.5), (r * 0.86, h), (0.0, h)]
    M.torno(perfil, F["barril"], seg=14, M=T(*c))
    for y in (0.14, 0.86):
        rr = r * (0.86 + 0.14 * math.sin(math.pi * y)) + 0.02
        M.torno([(rr, y * h - 0.04), (rr, y * h + 0.04)], F["ferro"], seg=14, M=T(*c))


def fardo(M, F, c, r, comp, eixo="x"):
    """rolo de feno deitado (eixo x ou z), apoiado no chao em c"""
    c = Vector(c)
    X = T(c.x, c.y + r, c.z) @ (RZ(math.pi / 2) if eixo == "x" else RX(math.pi / 2)) @ T(0.0, -comp / 2, 0.0)
    perfil = [(0.0, 0.0), (r * 0.9, 0.0), (r, 0.08), (r, comp - 0.08), (r * 0.9, comp), (0.0, comp)]
    M.torno(perfil, F["feno"], seg=16, M=X)
    for k in range(3):                                   # a espiral na tampa
        rr = r * (0.3 + 0.22 * k)
        for y in (-0.005, comp + 0.005):
            M.torno([(rr - 0.03, y), (rr + 0.03, y)], F["feno_esc"], seg=16, M=X)


def m_celeiro(M, mt):
    celeiro(M, mt, random.Random(5))


def m_silo(M, mt):
    F = mt["faz"]
    rng = random.Random(6)
    R0, H0, HT = 1.6, 0.75, 7.15
    # base de pedra cinza
    n = 12
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n + 0.02, 2 * math.pi * (i + 1) / n - 0.02
        bloco(M, R0 + 0.05, R0 + 0.32, a0, a1, -0.1, H0 * rng.uniform(0.95, 1.05), F["pedra"] if i % 3 else F["pedra_esc"])
    # miolo (atras dos blocos) e os blocos creme em fiadas desencontradas
    M.torno([(0.0, H0 - 0.05), (R0 - 0.02, H0 - 0.05), (R0 - 0.02, HT), (0.0, HT)], F["silo_junta"], seg=24)
    fiadas = 11
    hf = (HT - H0) / fiadas
    n = 14
    for k in range(fiadas):
        off = (k % 2) * 0.5
        for i in range(n):
            a0, a1 = 2 * math.pi * (i + off) / n + 0.012, 2 * math.pi * (i + off + 1) / n - 0.012
            y = H0 + k * hf
            bloco(M, R0 - 0.06, R0 + 0.06, a0, a1, y + 0.012, y + hf - 0.012, F["silo"], seg=3)
    # cintas laranja
    for y in (2.55, 5.25):
        M.torno([(R0 + 0.03, y - 0.16), (R0 + 0.13, y - 0.13), (R0 + 0.13, y + 0.13), (R0 + 0.03, y + 0.16)],
                F["cinta"], seg=32)
    # beirada e domo vermelho com nervuras
    M.torno([(R0 - 0.1, HT - 0.05), (R0 + 0.22, HT - 0.02), (R0 + 0.26, HT + 0.18), (R0 - 0.1, HT + 0.2)], F["domo"], seg=32)
    Rd = R0 + 0.12
    perfil = []
    for i in range(11):
        a = math.pi / 2 * i / 10
        perfil.append((Rd * math.cos(a), HT + 0.18 + 0.95 * Rd * math.sin(a)))
    perfil[-1] = (0.0, perfil[-1][1])
    M.torno(perfil, F["domo"], seg=32)
    for j in range(12):                                  # nervuras
        az = 2 * math.pi * j / 12
        pts = [Vector((math.cos(az) * r * 1.02, y + 0.02, math.sin(az) * r * 1.02)) for r, y in perfil[:-1]]
        for p, q in zip(pts, pts[1:]):
            nn = Vector((math.cos(az), 0.0, math.sin(az)))
            viga(M, p, q, 0.06, 0.08, F["domo_cl"], normal=nn.cross(UP))
    M.cilindro((0.0, HT + 0.18 + 0.95 * Rd - 0.05, 0.0), 0.28, 0.14, F["domo_cl"], seg=12)
    M.esfera((0.0, HT + 0.18 + 0.95 * Rd + 0.12, 0.0), 0.1, F["domo_cl"], seg=8, aneis=5)
    # escada de marinheiro na frente (+z), com a alca curva por cima da beirada
    zl = R0 + 0.3
    for sx in (-1, 1):
        viga(M, (sx * 0.24, 0.3, zl), (sx * 0.24, HT + 0.35, zl), 0.07, 0.07, F["viga"], normal=(1, 0, 0))
        for k in range(6):
            a = math.pi / 2 * k / 5
            p = Vector((sx * 0.24, HT + 0.35 + 0.42 * math.sin(a), zl - 0.42 * (1 - math.cos(a))))
            a2 = math.pi / 2 * (k + 1) / 5
            q = Vector((sx * 0.24, HT + 0.35 + 0.42 * math.sin(a2), zl - 0.42 * (1 - math.cos(a2))))
            if k < 5:
                viga(M, p, q, 0.07, 0.07, F["viga"], normal=(1, 0, 0))
        for y in (1.6, 4.0, 6.4):                       # presilhas na parede
            viga(M, (sx * 0.24, y, R0 + 0.04), (sx * 0.24, y, zl), 0.05, 0.05, F["ferro"], normal=(1, 0, 0))
    y = 0.6
    while y < HT + 0.2:
        viga(M, (-0.24, y, zl), (0.24, y, zl), 0.05, 0.05, F["viga"], normal=(0, 0, 1))
        y += 0.34


def bloco(M, r0, r1, a0, a1, y0, y1, m, seg=2):
    """bloco curvo (pedaco de anel) com quinas arredondadas"""
    n = seg + 1
    poly = []
    for i in range(n):
        a = a0 + (a1 - a0) * i / seg
        poly.append((r1 * math.cos(a), r1 * math.sin(a)))
    for i in range(n):
        a = a1 - (a1 - a0) * i / seg
        poly.append((r0 * math.cos(a), r0 * math.sin(a)))
    M.prisma(poly, y0, y1, lambda u, v, w: (u, w, v), m, r=0.04, seg=1)


# ----------------------------------------------------------------- roca
def m_milho(M, mt, rng):
    F = mt["faz"]
    h = 2.2
    pts = [Vector((0.02 * math.sin(k), h * k / 4, 0.02 * math.cos(k * 1.3))) for k in range(5)]
    bn.galho(M, pts, [0.05 - 0.007 * k for k in range(5)], F["talo"], lados=5)
    for k in range(6):                                   # folhas compridas caindo em arco
        a = rng.uniform(0, 2 * math.pi) if k else 0.0
        a = k * 2.4 + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), rng.uniform(0.6, 1.1), math.sin(a))).normalized()
        y = 0.35 + k * 0.27
        M.folha((0.0, y, 0.0), d, (-d.x, 0.4, -d.z), rng.uniform(0.7, 1.0), 0.12,
                F["folha"] if k % 2 else F["folha_cl"], dobra=0.25, curva=0.42, w2=0.7)
    for y, a in ((1.15, 0.7), (0.9, 3.6)):                # espigas com a palha aberta
        d = Vector((math.cos(a) * 0.45, 1.0, math.sin(a) * 0.45)).normalized()
        c = Vector((0.0, y, 0.0)) + d * 0.2 + Vector((math.cos(a), 0, math.sin(a))) * 0.05
        X = T(*c) @ Matrix(alinha_y(d))
        M.esfera((0.0, 0.0, 0.0), 0.08, F["espiga"], seg=6, aneis=4, achata=2.6, M=X)
        for j in range(2):
            b = 2 * math.pi * j / 2 + a
            n = Vector((math.cos(b), 0.0, math.sin(b)))
            M.folha(c - d * 0.18, (d + n * 0.25).normalized(), n, 0.32, 0.11, F["palha"], dobra=0.3, curva=-0.15, w2=0.8)
    for j in range(3):                                   # pendao no alto
        b = 2 * math.pi * j / 3
        M.folha((0.0, h - 0.02, 0.0), (math.cos(b) * 0.6, 1.0, math.sin(b) * 0.6), (0, 1, 0), 0.32, 0.05, F["espiga"],
                dobra=0.1, curva=0.35, w2=0.5)


def alinha_y(d):
    """matriz 4x4 que leva o eixo y para d"""
    d = Vector(d).normalized()
    x = UP.cross(d) if abs(d.y) < 0.99 else Vector((1.0, 0.0, 0.0))
    x.normalize()
    z = x.cross(d)
    return ((x.x, d.x, z.x, 0.0), (x.y, d.y, z.y, 0.0), (x.z, d.z, z.z, 0.0), (0.0, 0.0, 0.0, 1.0))


def m_girassol(M, mt, rng):
    F = mt["faz"]
    h = 1.75
    pts = [Vector((0.03 * math.sin(k * 1.2), h * k / 4, 0.04 * k / 4)) for k in range(5)]
    bn.galho(M, pts, [0.045 - 0.006 * k for k in range(5)], F["talo"], lados=5)
    for k in range(4):
        a = k * 2.6
        d = Vector((math.cos(a), 0.35, math.sin(a))).normalized()
        M.folha((0.0, 0.4 + k * 0.28, 0.0), d, (0, 1, 0), 0.46, 0.32, F["folha"], dobra=0.18, curva=0.2, w2=0.95)
    c = Vector((0.0, h + 0.02, 0.12))
    fr = Vector((0.0, 0.25, 1.0)).normalized()          # a flor olha para a frente e um pouco para cima
    X = T(*c) @ Matrix(alinha_y(fr))
    M.torno([(0.0, -0.06), (0.2, -0.05), (0.24, 0.0), (0.2, 0.05), (0.0, 0.07)], F["miolo"], seg=10, M=X)
    M.torno([(0.0, -0.1), (0.22, -0.07), (0.0, -0.05)], F["talo"], seg=8, M=X)
    s1 = fr.cross(UP).normalized()
    s2 = fr.cross(s1)
    for camada, (n, comp) in enumerate(((14, 0.25),)):
        for j in range(n):
            b = 2 * math.pi * (j + 0.5 * camada) / n
            e = s1 * math.cos(b) + s2 * math.sin(b)
            M.folha(c + e * 0.2 - fr * 0.01 * camada, (e - fr * 0.15).normalized(), fr, comp, 0.09, F["petala"],
                    dobra=0.12, curva=0.06, w2=0.85)


def m_repolho(M, mt, rng):
    F = mt["faz"]
    M.esfera((0.0, 0.2, 0.0), 0.2, F["repolho"], seg=12, aneis=8, achata=0.85)
    for j in range(7):
        a = 2 * math.pi * j / 7 + rng.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), 0.55, math.sin(a))).normalized()
        M.folha((math.cos(a) * 0.06, 0.04, math.sin(a) * 0.06), d, (-d.x, 0.8, -d.z), 0.38, 0.34,
                F["repolho_esc"] if j % 2 else F["repolho"], dobra=0.3, curva=-0.2, w2=1.1)


def m_abobora(M, mt, rng):
    """abobora de gomos fundos com o cabo torto, deitada numa rama: ramos pelo chao e folhas largas em volta"""
    F = mt["faz"]
    perfil = []
    for i in range(11):
        a = -math.pi / 2 + math.pi * i / 10
        perfil.append((0.44 * max(0.0, math.cos(a)) ** 0.8, 0.3 + 0.3 * math.sin(a)))
    perfil[0] = (0.0, perfil[0][1] + 0.03)
    perfil[-1] = (0.0, perfil[-1][1] - 0.07)
    tmp = bm_torno(perfil, seg=30)
    for v in tmp.verts:                                  # dez gomos bem marcados
        a = math.atan2(v.co.z, v.co.x)
        k = 1.0 - 0.17 * abs(math.cos(5 * a)) ** 2.5
        v.co.x *= k
        v.co.z *= k
    M.junta(tmp, [F["abobora"]])
    # cabo torto e grosso
    bn.galho(M, [Vector((0.0, 0.5, 0.0)), Vector((0.02, 0.62, 0.01)), Vector((0.08, 0.72, 0.03)), Vector((0.17, 0.76, 0.05))],
             [0.06, 0.045, 0.04, 0.035], F["abobora_cab"], lados=6)
    # a rama: tres ramos pelo chao, cada um com folhas largas de talo em pe
    for j in range(3):
        a = 2 * math.pi * j / 3 + rng.uniform(-0.5, 0.5)
        pts = []
        for k in range(5):
            r = 0.3 + 0.32 * k
            aa = a + 0.25 * math.sin(k * 1.3 + j)
            pts.append(Vector((math.cos(aa) * r, 0.03 + 0.03 * math.sin(k * 2.0), math.sin(aa) * r)))
        bn.galho(M, pts, [0.03, 0.028, 0.025, 0.02, 0.014], F["talo"], lados=5)
        for k in (1, 2, 3, 4):
            p = pts[k]
            lado = 1 if k % 2 else -1
            d = Vector((-math.sin(a) * lado, 0.0, math.cos(a) * lado))
            topo = p + Vector((d.x * 0.1, rng.uniform(0.2, 0.34), d.z * 0.1))
            bn.galho(M, [p, topo], [0.014, 0.011], F["talo"], lados=4)
            dd = (d + Vector((0.0, rng.uniform(0.1, 0.35), 0.0))).normalized()
            M.folha(topo, dd, (0, 1, 0), rng.uniform(0.34, 0.46), rng.uniform(0.36, 0.46),
                    F["folha"] if (j + k) % 2 else F["folha_cl"], dobra=0.2, curva=0.12, w2=1.15)


def m_fardo(M, mt):
    fardo(M, mt["faz"], (0.0, 0.0, 0.0), 0.65, 1.2, eixo="x")


def m_cerca(M, mt):
    """um lance de cerca de 3 m (dois mouroes e duas travessas), de x = 0 a x = 3"""
    F = mt["faz"]
    for x in (0.0, 3.0):
        M.caixa((x - 0.08, -0.2, -0.08), (x + 0.08, 1.15, 0.08), F["viga"], r=0.03)
        M.torno([(0.0, 1.15), (0.11, 1.15), (0.0, 1.26)], F["viga"], seg=4, M=T(x, 0.0, 0.0) @ RY(math.pi / 4))
    for y in (0.45, 0.88):
        M.caixa((-0.02, y - 0.07, 0.08), (3.02, y + 0.07, 0.15), F["viga"], r=0.02)


def modelos(mt):
    mats(mt)
    return [
        ("SM_Celeiro", lambda M: m_celeiro(M, mt), 40.0),
        ("SM_Silo", lambda M: m_silo(M, mt), 40.0),
        ("SM_Milho", lambda M: m_milho(M, mt, random.Random(61)), 60.0),
        ("SM_Girassol", lambda M: m_girassol(M, mt, random.Random(62)), 60.0),
        ("SM_Repolho", lambda M: m_repolho(M, mt, random.Random(63)), 70.0),
        ("SM_Abobora", lambda M: m_abobora(M, mt, random.Random(64)), 60.0),
        ("SM_Fardo", lambda M: m_fardo(M, mt), 50.0),
        ("SM_Cerca", lambda M: m_cerca(M, mt), 40.0),
    ]


# ----------------------------------------------------------------- o campo em volta (no mundo do jogo)
def _cor(h):
    return bn._lin(h)


TRIGO = [_cor(c) for c in ("#C08F3A", "#E6BC4E", "#F7D96E", "#FFF0B0")]
ARADA = [_cor(c) for c in ("#6E4326", "#8E5B33", "#A9713F")]
PALHA = [_cor(c) for c in ("#8A6A30", "#B08A40", "#CDAA58")]      # o chao do trigal (o trigo mesmo o jogo planta)
TRIGAIS = []                 # [x, z, giro, comp, larg, y00, y10, y01, y11] de cada canteiro de trigo, para o jogo


def _canteiro(M, m, P, ex, ez, comp, larg, alt_chao, tipo, rng):
    """canteiro retangular (centro P, eixos ex/ez no chao, comp ao longo de ex, larg ao longo de ez) feito de
    leiras paralelas a ex. tipo 'trigo' = leiras altas e fofas, douradas; 'arada' = sulcos baixos de terra"""
    lay = bn._cores(M)
    G3 = GB.to_3x3()
    alto = 11.0 if tipo == "trigo" else 1.3
    esp = 5.6 if tipo == "trigo" else 3.2 if tipo == "palha" else 5.0
    n_l = max(1, int(larg / esp))
    esp = larg / n_l
    secao = [(-0.52, 0.0), (-0.46, 0.45), (-0.36, 0.8), (-0.2, 0.97), (0.0, 1.03), (0.2, 0.97), (0.36, 0.8), (0.46, 0.45),
             (0.52, 0.0)]
    passo = 4.0
    n_c = max(2, int(comp / passo))
    mi = M.mi(m)
    topos = []
    for l in range(n_l):
        d0 = -larg / 2 + esp * (l + 0.5)
        f1, f2 = rng.uniform(0, 6.3), rng.uniform(0, 6.3)
        grade = []
        for k in range(n_c + 1):
            t = -comp / 2 + comp * k / n_c
            fim = min(1.0, (comp / 2 - abs(t)) / 3.0) if tipo == "trigo" else 1.0     # as pontas descem arredondadas
            fim = 0.35 + 0.65 * math.sqrt(max(0.0, fim))
            lin = []
            for j, (sd, sh) in enumerate(secao):
                ruido = 1.0 + (0.09 * math.sin(t * 0.55 + f1 + j) + 0.06 * math.sin(t * 1.7 + f2)) * (sh > 0.5)
                d = d0 + sd * esp * (1.08 if tipo == "trigo" else 1.0)
                p = P + ex * t + ez * d
                y = alt_chao(p.x, p.z) - 0.3 + sh * alto * ruido * fim
                v = M.bm.verts.new(GB @ Vector((p.x, y, p.z)))
                # normal: a da secao (redonda), sem contar a rampa do chao
                nn = (ez * (sd * 2.2) + UP * (1.2 - abs(sd))).normalized() if 0 < j < len(secao) - 1 else UP
                v[M.ln] = G3 @ nn
                if tipo == "trigo":
                    k_ = min(1.0, sh * ruido)
                    cor = TRIGO[0].lerp(TRIGO[1], min(1.0, k_ / 0.5)) if k_ < 0.5 else TRIGO[1].lerp(TRIGO[2], (k_ - 0.5) / 0.5)
                    if sh > 0.9 and ruido > 1.04:
                        cor = cor.lerp(TRIGO[3], 0.6)
                elif tipo == "palha":
                    cor = PALHA[0].lerp(PALHA[2], sh) if j % 2 == 0 else PALHA[0].lerp(PALHA[1], sh)
                else:
                    cor = ARADA[0].lerp(ARADA[2], sh) if j % 2 == 0 else ARADA[0].lerp(ARADA[1], sh)
                lin.append((v, (cor.x, cor.y, cor.z, 1.0)))
            grade.append(lin)
            if k % 2 == 1:
                topos.append((P + ex * t + ez * d0, alt_chao((P + ex * t + ez * d0).x, (P + ex * t + ez * d0).z) + alto * 0.95))
        if tipo == "trigo":                               # as espigas espetadas por cima da leira
            t = -comp / 2 + 1.2
            while t < comp / 2 - 1.2:
                for sd in (-0.24, 0.0, 0.24):
                    tt = t + rng.uniform(-0.5, 0.5)
                    fim = 0.35 + 0.65 * math.sqrt(max(0.0, min(1.0, (comp / 2 - abs(tt)) / 3.0)))
                    ruido = 1.0 + 0.09 * math.sin(tt * 0.55 + f1 + 4) + 0.06 * math.sin(tt * 1.7 + f2)
                    sh = 1.0 - 1.4 * sd * sd
                    p = P + ex * tt + ez * (d0 + sd * esp + rng.uniform(-0.3, 0.3))
                    yb = alt_chao(p.x, p.z) - 0.3 + sh * alto * ruido * fim - 0.5
                    alt_e = rng.uniform(1.6, 2.6)
                    inc = ez * rng.uniform(-0.5, 0.5) + ex * rng.uniform(-0.4, 0.4)
                    ponta = Vector((p.x, yb + alt_e, p.z)) + inc
                    a0 = rng.uniform(0, 2 * math.pi)
                    base = [Vector((p.x + 0.42 * math.cos(a0 + 2.094 * q), yb, p.z + 0.42 * math.sin(a0 + 2.094 * q))) for q in range(3)]
                    cb = TRIGO[2].lerp(TRIGO[1], rng.random() * 0.5)
                    cp = TRIGO[3]
                    vb = []
                    for q in base:
                        v = M.bm.verts.new(GB @ q)
                        v[M.ln] = G3 @ ((q - Vector((p.x, yb, p.z))).normalized() + UP).normalized()
                        vb.append(v)
                    vp = M.bm.verts.new(GB @ ponta)
                    vp[M.ln] = G3 @ UP
                    for q in range(3):
                        try:
                            f = M.bm.faces.new([vb[q], vp, vb[(q + 1) % 3]])
                        except ValueError:
                            continue
                        f.material_index = mi
                        for lp, cor in zip(f.loops, (cb, cp, cb)):
                            lp[lay] = (cor.x, cor.y, cor.z, 1.0)
                        M.pintadas.add(f)
                t += 1.7
        for a, b in zip(grade, grade[1:]):
            for j in range(len(secao) - 1):
                vs = [a[j], a[j + 1], b[j + 1], b[j]]
                try:
                    f = M.bm.faces.new([v for v, _ in vs])
                except ValueError:
                    continue
                f.material_index = mi
                for lp, (_, cor) in zip(f.loops, vs):
                    lp[lay] = cor
                M.pintadas.add(f)
    return topos


def campo(colecao, mt, rng, perto, terra, alt_chao, put, tam, evita):
    """a fazenda (celeiro, silo, cerca, fardos) e a colcha de canteiros em volta.
    evita = [(x, z, raio)] onde nada de plantacao entra. Devolve (nomes das malhas, funcao livre(x, z))"""
    mats(mt)
    F = mt["faz"]
    KK = 9.0                                  # a fazenda um pouco menor que a escala da casa
    cx0, cz0 = 0.0, -40.0

    def longe(x, z, d):
        return perto.dist(x, z, int(d // 16) + 2) > d

    # ---- onde fica a fazenda: em terra, longe da pista, o mais perto possivel dela (para aparecer bem)
    melhor = None
    for gx in range(-560, 561, 20):
        for gz in range(-600, 521, 20):
            if math.hypot(gx - cx0, gz - cz0) > 520 or terra(gx, gz) < 150:
                continue
            if any(math.hypot(gx - a, gz - b) < r + 160 for a, b, r in evita):
                continue
            d = perto.dist(gx, gz, 14)
            if d < 165:
                continue
            if melhor is None or d < melhor[0]:
                melhor = (d, gx, gz)
    _, fx, fz = melhor
    # de frente para o ponto mais perto da pista
    best = min(perto.a, key=lambda p: (p[0] - fx) ** 2 + (p[1] - fz) ** 2)
    giro = math.atan2(best[0] - fx, best[1] - fz)
    fr = Vector((math.sin(giro), 0.0, math.cos(giro)))
    ld = Vector((fr.z, 0.0, -fr.x))
    y0 = alt_chao(fx, fz)
    put("SM_Celeiro", fx, y0 - 0.3, fz, giro, KK, KK, KK)
    ps = Vector((fx, 0.0, fz)) + ld * (-11.5 * KK) + fr * (-1.0 * KK)
    put("SM_Silo", ps.x, alt_chao(ps.x, ps.z) - 0.3, ps.z, giro + 0.3, KK, KK, KK)
    # cerca em volta do terreiro (com a porteira aberta na frente)
    cerca = []
    meio_x, meio_z = 13.5 * KK, 9.5 * KK
    cen = Vector((fx, 0.0, fz)) + ld * (-3.0 * KK) + fr * (1.5 * KK)
    lance = 3.0 * KK
    cantos = [(-meio_x, -meio_z), (meio_x, -meio_z), (meio_x, meio_z), (-meio_x, meio_z)]
    for (ax, az), (bx, bz) in zip(cantos, cantos[1:] + cantos[:1]):
        a = cen + ld * ax + fr * az
        b = cen + ld * bx + fr * bz
        L = (b - a).length
        n = int(round(L / lance))
        dv = (b - a) / n
        g = math.atan2(-dv.z, dv.x)
        for i in range(n):
            p = a + dv * i
            meio = p + dv * 0.5
            if az == meio_z and bz == meio_z and abs((meio - cen).dot(ld)) < lance * 1.2:
                continue                                  # a porteira (na frente)
            if perto.dist(meio.x, meio.z, 4) < 40.0:
                continue                                  # nunca encosta na pista
            put("SM_Cerca", p.x, alt_chao(p.x, p.z) - 0.2, p.z, g, dv.length / 3.0, KK, KK)
            cerca.append((p.x, p.z))
    # fardos de feno pelo terreiro e na beira dos canteiros
    for k in range(9):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(9.0, 14.0) * KK
        p = cen + ld * (math.cos(a) * r * 1.2) + fr * (math.sin(a) * r * 0.8)
        if abs((p - cen).dot(ld)) > meio_x - 30 or abs((p - cen).dot(fr)) > meio_z - 30:
            continue
        if (p - Vector((fx, 0.0, fz))).length < 8.5 * KK or (p - ps).length < 3.5 * KK:
            continue
        put("SM_Fardo", p.x, alt_chao(p.x, p.z) - 0.2, p.z, rng.uniform(0, 6.28), KK, KK, KK)
    terreiro = (cen.x, cen.z, math.hypot(meio_x, meio_z) + 30.0)

    # ---- a colcha de canteiros: grade girada, com corredores de grama entre eles
    ang = giro + 0.08
    ex = Vector((math.cos(ang), 0.0, -math.sin(ang)))
    ez = Vector((math.sin(ang), 0.0, math.cos(ang)))
    CW, CL, CORR = 70.0, 52.0, 12.0
    fatias = [Malha() for _ in range(8)]
    canteiros = []
    TRIGAIS.clear()
    tipos = ["trigo"] * 9 + ["milho"] * 3 + ["girassol"] * 3 + ["repolho"] * 2 + ["abobora"] * 2 + ["arada"] * 2
    for i in range(-12, 13):
        for j in range(-14, 15):
            P = Vector((fx, 0.0, fz)) + ex * (i * (CW + CORR)) + ez * (j * (CL + CORR))
            P += ex * rng.uniform(-3, 3) + ez * rng.uniform(-3, 3)
            w, l = CW * rng.uniform(0.85, 1.0), CL * rng.uniform(0.85, 1.0)
            pts = [P + ex * (sa * w / 2) + ez * (sb * l / 2) for sa in (-1, 0, 1) for sb in (-1, 0, 1)]
            if any(math.hypot(p.x - cx0, p.z - cz0) > 600 for p in pts):
                continue
            if any(terra(p.x, p.z) < 14.0 for p in pts):
                continue
            if any(math.hypot(p.x - terreiro[0], p.z - terreiro[1]) < terreiro[2] for p in pts):
                continue
            if any(math.hypot(p.x - a, p.z - b) < r for p in pts for a, b, r in evita):
                continue
            if any(not longe(p.x, p.z, 46.0) for p in pts):
                continue
            tipo = rng.choice(tipos)
            Mf = fatias[int(((math.atan2(P.z - cz0, P.x - cx0)) % (2 * math.pi)) / (2 * math.pi) * 8) % 8]
            canteiros.append((P, w, l))
            if tipo == "trigo":
                # so o chao de palha: os pes de trigo (com espiga e vento) o jogo planta por cima
                _canteiro(Mf, F["trigo"], P, ex, ez, w, l, alt_chao, "palha", rng)
                cant = [P + ex * (sa * w / 2) + ez * (sb * l / 2) for sb in (-1, 1) for sa in (-1, 1)]
                TRIGAIS.append([round(v, 2) for v in (P.x, P.z, ang, w, l, *(alt_chao(q.x, q.z) for q in cant))])
                continue
            topos = _canteiro(Mf, F["trigo"], P, ex, ez, w, l, alt_chao, "arada", rng)
            if tipo == "arada":
                continue
            nome, passo, es = {"milho": ("SM_Milho", 1, (0.9, 1.12)), "girassol": ("SM_Girassol", 1, (0.85, 1.1)),
                               "repolho": ("SM_Repolho", 1, (0.9, 1.2)), "abobora": ("SM_Abobora", 2, (0.8, 1.3))}[tipo]
            for k, (p, y) in enumerate(topos):
                if k % passo or (tipo == "abobora" and rng.random() < 0.35):
                    continue
                for dd in ((-0.25, 0.25) if tipo != "abobora" else (0.0,)):
                    q = p + ex * (dd * 8.0 + rng.uniform(-0.6, 0.6)) + ez * rng.uniform(-0.6, 0.6)
                    s = KK * rng.uniform(*es)
                    g = rng.uniform(-0.4, 0.4) + (giro if tipo == "girassol" else rng.uniform(0, 6.28))
                    put(nome, q.x, alt_chao(q.x, q.z) + 0.2, q.z, g, s, s, s)
    nomes = []
    for i, Mf in enumerate(fatias):
        if not Mf.bm.faces:
            Mf.bm.free()
            continue
        nome = "SM_Campo_%d" % i
        Mf.objeto(nome, colecao, vivo=80.0)
        nomes.append(nome)

    def livre(x, z, folga=0.0):
        """fora dos canteiros e do terreiro"""
        if math.hypot(x - terreiro[0], z - terreiro[1]) < terreiro[2] + folga:
            return False
        for P, w, l in canteiros:
            dx, dz = x - P.x, z - P.z
            if abs(dx * ex.x + dz * ex.z) < w / 2 + folga and abs(dx * ez.x + dz * ez.z) < l / 2 + folga:
                return False
        return True
    print("FAZENDA em", round(fx), round(fz), "canteiros", len(canteiros))
    return nomes, livre


# ----------------------------------------------------------------- as colinas em volta de tudo
# (no lugar da serra: morros baixos e redondos de lavoura, uma colcha de retalhos com fileiras de arvores nas divisas)
RETALHOS = [_cor(c) for c in ("#C9A04A", "#D9B45E", "#B8923E", "#86A64C", "#6E9A42", "#9AA552", "#8A6440", "#A7B65E")]
SEBE = [_cor(c) for c in ("#3E6B2E", "#4F7E34")]


def colinas(colecao, mt, rng, alt_chao):
    """anel de colinas baixas (360 graus) de R0 a R1: ondulado macio, cada face pintada com a cor do retalho de
    lavoura em que cai (trigo, pasto, terra arada...), as divisas escurecidas como cerca-viva e arvores redondas
    nas divisas e em capoes. Sem sombra (o jogo desliga); 8 fatias para o jogo nao desenhar o que fica atras"""
    mats(mt)
    m = mt["faz"]["trigo"]
    cx, cz = 0.0, -40.0
    NA, NR = 720, 34
    R0, R1 = 720.0, 2300.0
    f = [rng.uniform(0, 6.3) for _ in range(8)]

    def alt(a, r):
        t = (r - R0) / (R1 - R0)
        sob = min(1.0, t / 0.18) ** 1.6 if t < 0.18 else 1.0
        h = (26.0 + 14.0 * math.sin(a * 3 + f[0]) + 10.0 * math.sin(a * 8 + f[1] + r / 300.0)
             + 9.0 * math.sin(r / 140.0 + a * 5 + f[2]) * math.sin(a * 11 + f[3])
             + 5.0 * math.sin(r / 60.0 + a * 19 + f[4]))
        return max(2.0, h * (0.55 + 0.45 * t)) * sob

    # os retalhos: uma grade girada de lotes de tamanho variado, cada um com sua cor
    G = 110.0
    cache = {}

    def lote(x, z):
        u, v = x * 0.8 + z * 0.6, -x * 0.6 + z * 0.8
        i, j = math.floor(u / G), math.floor(v / (G * 0.8))
        if (i, j) not in cache:
            r2 = random.Random(i * 7919 + j * 104729)
            cache[(i, j)] = (r2.choice(RETALHOS), r2.random())
        cor, k = cache[(i, j)]
        fu, fv = u / G - i, v / (G * 0.8) - j
        borda = min(fu, 1 - fu, fv, 1 - fv) * G           # distancia ate a divisa
        return cor, k, borda

    Rk = [R0 + (R1 - R0) * (k / NR) ** 1.35 for k in range(NR + 1)]
    H = [[alt(2 * math.pi * i / NA, Rk[k]) for i in range(NA)] for k in range(NR + 1)]
    fatias = [Malha() for _ in range(8)]
    G3 = GB.to_3x3()
    nomes = []
    for s_, M in enumerate(fatias):
        lay = bn._cores(M)
        i0, i1 = s_ * NA // 8, (s_ + 1) * NA // 8
        vs = {}
        for k in range(NR + 1):
            for i in range(i0, i1 + 1):
                ii = i % NA
                a = 2 * math.pi * i / NA
                r = Rk[k]
                x, z = cx + r * math.cos(a), cz + r * math.sin(a)
                y = alt_chao(x, z) - 1.0 + H[k][ii] if k == 0 else 1.0 + H[k][ii]
                hx = (H[k][(ii + 1) % NA] - H[k][(ii - 1) % NA]) / (2 * r * 2 * math.pi / NA)
                kk0, kk1 = max(0, k - 1), min(NR, k + 1)
                hr = (H[kk1][ii] - H[kk0][ii]) / max(1.0, Rk[kk1] - Rk[kk0])
                rad = Vector((math.cos(a), 0.0, math.sin(a)))
                tan = Vector((-math.sin(a), 0.0, math.cos(a)))
                n = (UP - rad * hr - tan * hx).normalized()
                v = M.bm.verts.new(GB @ Vector((x, y, z)))
                v[M.ln] = G3 @ n
                vs[(k, i)] = (v, x, z)
        mi = M.mi(m)
        for k in range(NR):
            for i in range(i0, i1):
                q = [vs[(k, i)], vs[(k, i + 1)], vs[(k + 1, i + 1)], vs[(k + 1, i)]]
                try:
                    fc = M.bm.faces.new([v for v, _, _ in q])
                except ValueError:
                    continue
                fc.material_index = mi
                mx_, mz_ = sum(p[1] for p in q) / 4, sum(p[2] for p in q) / 4
                cor, kk, borda = lote(mx_, mz_)
                cor = cor.lerp(Vector((cor.x * 0.8, cor.y * 0.85, cor.z * 0.8)), kk * 0.5)
                if borda < 7.0:
                    cor = cor.lerp(SEBE[0], 0.75)
                for lp in fc.loops:
                    lp[lay] = (cor.x, cor.y, cor.z, 1.0)
                M.pintadas.add(fc)
        # arvores nas divisas e capoes (copas redondas baratas)
        for _ in range(260):
            a = 2 * math.pi * (i0 + rng.random() * (i1 - i0)) / NA
            t = rng.random() ** 0.8
            r = R0 + 40.0 + (R1 - R0 - 300.0) * t
            x, z = cx + r * math.cos(a), cz + r * math.sin(a)
            cor, kk, borda = lote(x, z)
            if borda > 9.0 and rng.random() > 0.08:
                continue
            ii, k = int(a / (2 * math.pi) * NA) % NA, min(NR, max(0, int(NR * t ** (1 / 1.35))))
            y = 1.0 + H[k][ii]
            hh = rng.uniform(14.0, 26.0)
            for b in range(rng.choice((1, 2, 3))):
                ox, oz = rng.uniform(-9, 9) * (b > 0), rng.uniform(-9, 9) * (b > 0)
                bn.domo(M, m, (x + ox, y - 2.0, z + oz), hh * rng.uniform(0.4, 0.55), hh, rng, "escura" if rng.random() < 0.5 else "verde",
                        seg=7, aneis=3)
        nome = "SM_Colina_%d" % s_
        M.objeto(nome, colecao, vivo=80.0)
        nomes.append(nome)
    return nomes
