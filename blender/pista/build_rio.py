# -*- coding: utf-8 -*-
"""
Circuito do rio (blender/pista/build_rio.py).

A pista segue o contorno que o usuario desenhou em volta da casa (contorno_casa.py), em cima de um cais de
madeira: a casa de palafitas fica dentro de um rio de agua cristalina, encostada na margem da direita; a pista
passa por cima da agua na esquerda, na frente (em volta do pier) e atras, e por cima da terra firme na direita.

- tabuleiro de asfalto com faixas brancas, tracejado, setas amarelas e a faixa quadriculada da largada;
  beirada de tabuas, saia e travessas por baixo;
- meio-fio de blocos vermelhos e brancos dos dois lados (e nele que o carro bate);
- postes quadrados de topo laranja com corda grossa pendurada entre eles, amarras e lodo na linha da agua,
  lampioes acesos, boias salva-vidas, mao-francesa nos trechos altos;
- subidas e descidas: a ponte da reta, a subida da frente, as ondulacoes da direita, o grampo alto do "dedo"
  e a lombada de tras;
- portico de largada com faixa quadriculada, bandeiras e lampioes;
- no fundo do rio: areia clara com ondinhas, corais (galho, cerebro, leque, tubo, mesa), anemonas, ouricos,
  estrelas-do-mar, conchas, algas, pedras com musgo e cardumes de peixes (o jogo anima);
- nas margens: areia, grama, arvores, pinheiros, arbustos, flores, juncos e taboas, pedras;
- na agua: vitorias-regias, ninfeias, boias e folhas que descem com a correnteza (o jogo anima).

Unidades do jogo (a casa e as plantas soltas vem em metros, x K). Saida: colecao COL_Rio (exportada em
pecas.glb) e assets/pista/circuito.json.
"""
import json
import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
from kit import *
import tracado as tr
import contorno_casa as cc
import build_casa as bc
import build_casa_rio as cr

K = cc.K                 # a casa e as plantas soltas: metros x K = unidades do jogo
Y0 = 2.2                 # altura do asfalto acima da agua (no plano)
AGUA = 0.0
ASF, MEIA, ESP = 4.2, cc.MEIA, 0.75      # meia largura do asfalto, do cais, espessura do tabuleiro
D_POSTE = 5.66
PASSO = 1.2              # estacoes ao longo da volta (um bloco do meio-fio por estacao)
CADA = 4                 # um poste a cada 4 estacoes
FLUXO = (0.0, 1.0)       # o rio corre para +z (para a frente da casa)
UP = Vector((0.0, 1.0, 0.0))

# altura do cais pela volta: (u, y) com rampas suaves (cosseno) entre um ponto e o outro
CHAVES = [(0.0, Y0), (34.0, Y0), (52.0, 7.5), (60.0, 7.5), (82.0, Y0),          # ponte da reta da largada
          (166.0, Y0), (184.0, 4.4), (204.0, 4.4), (224.0, Y0),                  # subida da frente da casa
          (280.0, Y0), (300.0, 6.8), (334.0, 6.8), (354.0, Y0),                  # o grampo alto do dedo (em terra)
          (372.0, Y0), (390.0, 8.5), (414.0, 8.5), (436.0, Y0)]                  # a lombada de tras (sobre a agua)
ONDAS = [(232.0, 272.0, 3, 0.55)]        # (u0, u1, quantas, altura): costelas no lado direito
LINHA_U, LARGADA_U = 22.0, 8.0

TOTAL = 0.0
PECAS = []


# ----------------------------------------------------------------- perfil e poses
def perfil_y(u):
    u %= TOTAL
    ch = CHAVES + [(TOTAL, Y0)]
    y = Y0
    for (a, ha), (b, hb) in zip(ch, ch[1:]):
        if a <= u < b:
            t = (u - a) / (b - a)
            y = ha + (hb - ha) * (1 - math.cos(math.pi * t)) / 2
            break
    for u0, u1, n, A in ONDAS:
        if u0 <= u < u1:
            y += A * (1 - math.cos(2 * math.pi * n * (u - u0) / (u1 - u0))) / 2
    return y


def declive(u):
    return (perfil_y(u + 0.3) - perfil_y(u - 0.3)) / 0.6


def pose(u):
    i, s = tr.no_lap(PECAS, u)
    x, z, g = tr.ponto(PECAS[i], s)
    return x, z, g


def curv(u):
    i, s = tr.no_lap(PECAS, u)
    return PECAS[i]["k"]


def eixos(g):
    """(esquerda, frente) de quem anda com rumo g"""
    return Vector((math.cos(g), 0.0, -math.sin(g))), Vector((math.sin(g), 0.0, math.cos(g)))


class Perto:
    """distancia de um ponto ate a linha do meio da pista (e o u do ponto mais perto)"""

    def __init__(self):
        self.a = tr.amostras(PECAS, 1.0)
        self.cel = {}
        for i, (x, z, u) in enumerate(self.a):
            self.cel.setdefault((int(x // 16), int(z // 16)), []).append(i)

    def perto(self, x, z, alcance=2):
        cx, cz = int(x // 16), int(z // 16)
        d, uu = 1e9, 0.0
        for dx in range(-alcance, alcance + 1):
            for dz in range(-alcance, alcance + 1):
                for i in self.cel.get((cx + dx, cz + dz), ()):
                    p = self.a[i]
                    dd = math.hypot(p[0] - x, p[1] - z)
                    if dd < d:
                        d, uu = dd, p[2]
        return d, uu

    def dist(self, x, z, alcance=2):
        return self.perto(x, z, alcance)[0]


# ----------------------------------------------------------------- o rio
def _liso(tab, z):
    if z <= tab[0][0]:
        return tab[0][1]
    for (a, va), (b, vb) in zip(tab, tab[1:]):
        if z < b:
            t = (z - a) / (b - a)
            t = t * t * (3 - 2 * t)
            return va + (vb - va) * t
    return tab[-1][1]


# margem da direita: encosta no deque da casa (as palafitas da direita ficam na beirinha da agua), deixa o lado
# direito da pista e o dedo em terra e abre para a frente (a curva da frente e a lombada de tras ficam na agua)
MARGEM_D = [(-1700.0, 170.0), (-420.0, 130.0), (-170.0, 74.0), (-92.0, 30.0), (-50.0, 30.0), (-33.0, 39.0),
            (30.0, 39.0), (48.0, 58.0), (90.0, 86.0), (200.0, 112.0), (420.0, 96.0), (1700.0, 150.0)]
MARGEM_E = [(-1700.0, -250.0), (-420.0, -232.0), (-140.0, -196.0), (0.0, -178.0), (130.0, -204.0),
            (420.0, -246.0), (1700.0, -230.0)]


def margem_d(z):
    return _liso(MARGEM_D, z) + 2.5 * math.sin(z / 23.0 + 1.3) * min(1.0, abs(z) / 120.0)


def margem_e(z):
    return _liso(MARGEM_E, z) + 9.0 * math.sin(z / 61.0 + 0.4) + 4.0 * math.sin(z / 17.0)


def terra(x, z):
    """> 0 em terra firme (distancia ate a beira), < 0 na agua"""
    return max(x - margem_d(z), margem_e(z) - x)


def alt_chao(x, z):
    e = terra(x, z)
    if e > 0.0:
        t = min(1.0, e / 7.0)
        y = -0.5 + 1.6 * t * t * (3 - 2 * t)
        morro = 6.0 * max(0.0, math.sin(x / 83.0 + 1.0) * math.sin(z / 67.0)) + 3.0 * max(0.0, math.sin(x / 37.0) * math.cos(z / 45.0 + 0.4))
        return y + morro * min(1.0, max(0.0, (e - 16.0) / 70.0))
    d = -e
    t = min(1.0, d / 46.0)
    y = -0.5 - 12.0 * t * t * (3 - 2 * t)
    # leito com montinhos e ondinhas de areia (a correnteza risca o fundo de traves)
    y += (1.6 * math.sin(x / 13.0 + 0.3) * math.sin(z / 11.0) + 0.9 * math.sin(x / 7.0 + z / 9.0)) * min(1.0, d / 10.0)
    y += 0.22 * math.sin(z * 0.9 + 0.35 * math.sin(x * 0.21)) * min(1.0, d / 6.0)
    return min(y, -0.35)


# ----------------------------------------------------------------- materiais
def mats_rio():
    mt = cr.mats()
    e = lambda n, c, r=0.75: mat(n, c, rug=r)
    mt.update(
        asf=e("MAT_Asfalto_Cais", "#4A4D59", 0.85),
        cais=[e("MAT_Cais_Madeira", "#A05F2D", 0.7), e("MAT_Cais_Madeira_Clara", "#B8733A", 0.7),
              e("MAT_Cais_Madeira_Escura", "#6F3E1F", 0.75), e("MAT_Cais_Madeira_Velha", "#8B5530", 0.75)],
        tinta=e("MAT_Cais_Pintura_Branca", "#F4F1EA", 0.6), tinta_am=e("MAT_Cais_Pintura_Amarela", "#FFC21A", 0.55),
        tinta_pr=e("MAT_Cais_Pintura_Preta", "#26262C", 0.6),
        verm=plastico("Vermelho"), bran=plastico("Branco"), laranja=plastico("Laranja"), amar=plastico("Amarelo"),
        preto=plastico("Preto"), azul=plastico("Azul"),
        ferro=mat("MAT_Cais_Ferro", "#2B2932", rug=0.45, metal=0.6),
        leito=[e("MAT_Rio_Leito", "#E9DAAA", 0.95), e("MAT_Rio_Leito_Escuro", "#D3C08C", 0.95)],
        areia=e("MAT_Rio_Areia", "#E8CF98", 0.95),
        grama=[e("MAT_Gramado_Rio", "#5DAA3C", 0.9), e("MAT_Gramado_Rio_Escuro", "#4E9A33", 0.9)],
        rocha=[e("MAT_Rio_Pedra", "#A69D8F", 0.85), e("MAT_Rio_Pedra_Clara", "#BEB5A5", 0.85),
               e("MAT_Rio_Pedra_Escura", "#877F73", 0.9)],
        musgo=e("MAT_Rio_Musgo", "#5E8F3A", 0.9),
        tronco=e("MAT_Casa_Madeira_Tronco", "#7A4A2A", 0.85),
        copa=[e("MAT_Casa_Folha_Copa", "#58A83A", 0.8), e("MAT_Casa_Folha_Copa_Clara", "#76C246", 0.8),
              e("MAT_Casa_Folha_Copa_Escura", "#3F8A30", 0.8), e("MAT_Casa_Folha_Pinho", "#2E7A3A", 0.8)],
        arv=[e("MAT_Arvore_Copa_Clara", "#C5E03A", 0.85), e("MAT_Arvore_Copa", "#8CC02A", 0.85),
             e("MAT_Arvore_Copa_Escura", "#5D9A22", 0.9)],
        arv_tronco=e("MAT_Arvore_Tronco", "#8A5A3A", 0.9),
        junco=[e("MAT_Casa_Folha_Junco", "#6FAE3E", 0.8), e("MAT_Casa_Folha_Junco_Seco", "#A7B856", 0.8)],
        taboa=e("MAT_Casa_Taboa", "#6B4226", 0.9),
        nenufar=[e("MAT_Casa_Folha_Nenufar", "#4FA640", 0.6), e("MAT_Casa_Folha_Nenufar_Claro", "#6CC04E", 0.6)],
        ninfeia=[e("MAT_Casa_Flor_Ninfeia", "#FFF4F8", 0.5), e("MAT_Casa_Flor_Ninfeia_Rosa", "#FFB3CF", 0.5)],
        outono=[e("MAT_Casa_Folha_Outono", "#F2A23A", 0.7), e("MAT_Casa_Folha_Outono_Verm", "#E0602E", 0.7)],
        coral=dict(
            rosa=e("MAT_Coral_Rosa", "#FF6FA8", 0.6), rosa_cl=e("MAT_Coral_Rosa_Claro", "#FFC0DA", 0.6),
            roxo=e("MAT_Coral_Roxo", "#8E5BD8", 0.6), roxo_cl=e("MAT_Coral_Roxo_Claro", "#C9A6FF", 0.6),
            laranja=e("MAT_Coral_Laranja", "#FF8A3D", 0.6), amarelo=e("MAT_Coral_Amarelo", "#FFD34D", 0.6),
            verde=e("MAT_Coral_Verde", "#A6D86A", 0.65), verde_esc=e("MAT_Coral_Verde_Escuro", "#6FAE4A", 0.65),
            turq=e("MAT_Coral_Turquesa", "#3CC8C0", 0.6), turq_cl=e("MAT_Coral_Turquesa_Claro", "#9CF0E6", 0.6),
            verm=e("MAT_Coral_Vermelho", "#E8453C", 0.6), creme=e("MAT_Coral_Creme", "#FFF1D6", 0.6),
        ),
        ourico=e("MAT_Coral_Ourico", "#3B2B55", 0.5), ourico_ponta=e("MAT_Coral_Ourico_Ponta", "#7A5FB0", 0.5),
        concha=[e("MAT_Coral_Concha", "#F6E3C8", 0.5), e("MAT_Coral_Concha_Rosa", "#F7B9A6", 0.5)],
        estrela=[e("MAT_Coral_Estrela", "#FF7A3A", 0.6), e("MAT_Coral_Estrela_Vermelha", "#E8453C", 0.6)],
        alga=[e("MAT_Alga", "#3E9A4A", 0.7), e("MAT_Alga_Clara", "#6DBE55", 0.7), e("MAT_Alga_Marrom", "#8A9A3A", 0.7)],
        peixe=dict(
            laranja=e("MAT_Peixe_Laranja", "#FF7A1F", 0.35), branco=e("MAT_Peixe_Branco", "#FFFFFF", 0.35),
            preto=e("MAT_Peixe_Preto", "#1A1A22", 0.3), azul=e("MAT_Peixe_Azul", "#2F6FE0", 0.35),
            amarelo=e("MAT_Peixe_Amarelo", "#FFD21F", 0.35), olho=e("MAT_Peixe_Olho", "#F7F7F7", 0.2),
        ),
    )
    return mt


# ----------------------------------------------------------------- utilidades de forma
def alinha(a, b):
    """matriz que leva o eixo y local para o segmento a -> b (origem em a)"""
    a, b = Vector(a), Vector(b)
    d = b - a
    q = d.normalized().to_track_quat("Y", "Z")
    return Matrix.Translation(a) @ q.to_matrix().to_4x4(), d.length


def tubo(M, a, b, r0, r1, m, seg=8, ponta=None, mp=None):
    X, L = alinha(a, b)
    if ponta:          # a ponta redonda fecha o tubo: sem tampa embaixo nem em cima
        M.torno([(r0, 0.0), (r1, L)], m, seg=seg, M=X)
        M.esfera((0.0, L, 0.0), ponta, mp or m, seg=seg, aneis=4, M=X)
    else:
        M.torno([(r0, 0.0), (r1, L), (0.0, L + r1 * 0.2)], m, seg=seg, M=X)


def corda(M, m, a, b, flecha=0.3, r=0.07, n=7, lados=6):
    cr.corda(M, m, a, b, flecha=flecha, r=r, n=n, lados=lados)


# ----------------------------------------------------------------- pecas do cais
def m_zebra(M, mt, m):
    M.caixa((-0.32, -0.3, -0.575), (0.32, 0.42, 0.575), m, r=0.13, seg=3)


def amarra(M, mt, y0, raio, n=3, x=0.0):
    """voltas de corda em volta de um poste (de eixo vertical em x)"""
    for k in range(n):
        yy = y0 + 0.12 * k
        M.torno([(raio - 0.05, yy - 0.06), (raio + 0.03, yy - 0.03), (raio + 0.05, yy), (raio + 0.03, yy + 0.03),
                 (raio - 0.05, yy + 0.06)], mt["corda"], seg=12, M=T(x, 0.0, 0.0))


def m_poste_topo(M, mt, alto=1.0):
    M.caixa((-0.28, -1.0, -0.28), (0.28, alto, 0.28), mt["cais"][0], r=0.06, seg=2)
    M.caixa((-0.35, alto, -0.35), (0.35, alto + 0.2, 0.35), mt["laranja"], r=0.07, seg=2)
    M.caixa((-0.25, alto + 0.2, -0.25), (0.25, alto + 0.28, 0.25), mt["laranja"], r=0.05, seg=2)
    amarra(M, mt, alto - 0.38, 0.33)
    for y in (-0.55, 0.05):                   # cabecas de parafuso dos dois lados
        for x in (-0.3, 0.3):
            M.cilindro((0.0, 0.0, 0.0), 0.07, 0.04, mt["ferro"], seg=8, ch=0.01,
                       M=T(x, y, 0.0) @ RZ(-math.pi / 2 if x > 0 else math.pi / 2))


def m_poste_haste(M, mt):
    M.caixa((-0.28, 0.0, -0.28), (0.28, 1.0, 0.28), mt["cais"][0], r=0.05, seg=1)


def m_amarra(M, mt):
    M.caixa((-0.31, -0.5, -0.31), (0.31, 0.12, 0.31), mt["lodo"], r=0.05, seg=1)
    amarra(M, mt, 0.24, 0.34)


def m_travessa(M, mt):
    M.caixa((-5.95, -1.14, -0.24), (5.95, -0.74, 0.24), mt["cais"][2], r=0.05)
    for sg in (-1, 1):
        M.caixa((sg * 3.0 - 0.22, -1.08, -0.3), (sg * 3.0 + 0.22, -0.74, 0.3), mt["cais"][3], r=0.04)


def m_lampiao(M, mt):
    """poste alto de cais com braco e lampiao aceso pendurado (o braco aponta para -x, para a pista)"""
    M.caixa((-0.3, -1.0, -0.3), (0.3, 3.7, 0.3), mt["cais"][0], r=0.06, seg=2)
    M.caixa((-0.37, 3.7, -0.37), (0.37, 3.92, 0.37), mt["laranja"], r=0.07, seg=2)
    M.caixa((-0.26, 3.92, -0.26), (0.26, 4.0, 0.26), mt["laranja"], r=0.05, seg=2)
    amarra(M, mt, 0.62, 0.35)
    bc.viga(M, (-0.25, 3.35, 0.0), (-2.0, 3.35, 0.0), 0.2, 0.22, mt["cais"][2], r=0.05)
    bc.viga(M, (-0.25, 2.45, 0.0), (-1.15, 3.3, 0.0), 0.14, 0.14, mt["cais"][2], cima=(0.0, 0.0, 1.0), r=0.04)
    bc.lampiao(M, mt, (-1.75, 3.25, 0.0), corrente=0.3, esc=1.5)


def m_boia_poste(M, mt):
    cr.boia(M, mt, T(0.45, 0.2, 0.0) @ RY(math.pi / 2), r=0.52, t=0.15)
    M.caixa((0.28, 0.62, -0.06), (0.36, 0.78, 0.06), mt["ferro"], r=0.02, seg=1)


def m_seta(M, mt):
    poly = [(-1.25, 0.0), (-0.72, 0.0), (0.0, 0.62), (0.72, 0.0), (1.25, 0.0), (0.0, 1.08)]
    for dz in (0.0, 1.35):
        M.prisma(poly, 0.004, 0.02, lambda u, v, w, dz=dz: (u, w, v + dz - 1.2), mt["tinta_am"])


def m_largada(M, mt):
    n = 12
    for i in range(n):
        for j in range(3):
            x0 = -ASF + 2 * ASF * i / n
            M.caixa((x0, 0.004, -1.05 + 0.7 * j), (x0 + 2 * ASF / n, 0.02, -1.05 + 0.7 * (j + 1)),
                    mt["tinta_pr"] if (i + j) % 2 else mt["tinta"], r=0.0)


def m_portico(M, mt, fundo):
    """portico de largada; fundo = altura do leito (relativa ao asfalto) onde os pilares se enterram"""
    md = mt["cais"]
    for sg in (1, -1):
        x = sg * 6.35
        M.caixa((x - 0.38, fundo, -0.38), (x + 0.38, 7.0, 0.38), md[0], r=0.07, seg=2)
        M.caixa((x - 0.46, 7.0, -0.46), (x + 0.46, 7.28, 0.46), mt["laranja"], r=0.08, seg=2)
        M.caixa((x - 0.32, 7.28, -0.32), (x + 0.32, 7.38, 0.32), mt["laranja"], r=0.05, seg=2)
        M.caixa((x - 0.42, -Y0 - 0.5, -0.42), (x + 0.42, -Y0 + 0.12, 0.42), mt["lodo"], r=0.05, seg=1)
        amarra(M, mt, -Y0 + 0.3, 0.45, x=x)
        amarra(M, mt, 0.4, 0.45, x=x)
        # mastro e bandeira vermelha
        M.cilindro((x, 7.38, 0.0), 0.06, 1.9, mt["ferro"], seg=10, ch=0.02)
        M.esfera((x, 9.3, 0.0), 0.11, mt["amar"], seg=10, aneis=6)
        M.pano(1.4, 0.8, 2, 1, 6, lambda a, b: 0.12 * math.sin(a * 3.0) * a, [mt["verm"], mt["verm"]],
               M=T(x, 8.35, 0.0) @ RY(-sg * math.pi / 2), esp=0.03)
        # mao-francesa
        bc.viga(M, (x - sg * 0.3, 5.1, 0.0), (x - sg * 1.7, 6.2, 0.0), 0.24, 0.24, md[2], cima=(0.0, 0.0, 1.0), r=0.05)
    M.caixa((-7.0, 6.1, -0.34), (7.0, 6.85, 0.34), md[2], r=0.07)
    M.caixa((-6.8, 6.85, -0.2), (6.8, 6.95, 0.2), md[3], r=0.03)
    # faixa quadriculada pendurada
    M.pano(11.2, 1.35, 16, 2, 2, lambda a, b: 0.06 * math.sin(a * 1.7), [mt["tinta_pr"], mt["tinta"]], M=T(-5.6, 4.72, 0.0), esp=0.04)
    for x in (-5.6, -2.8, 0.0, 2.8, 5.6):
        M.cilindro((x, 6.0, 0.0), 0.04, 0.12, mt["ferro"], seg=6, ch=0.0)
    for lado in (1, -1):                    # letreiro nas duas faces da viga
        M.texto("MONSTER CAIXA", 0.5, 0.03, mt["amar"], M=T(0.0, 6.47, lado * 0.355) @ RY(0.0 if lado > 0 else math.pi))
    for sg in (1, -1):
        bc.lampiao(M, mt, (sg * 5.2, 6.1, 0.0), corrente=0.25, esc=1.2)


def m_barril(M, mt):
    cr.barril(M, mt, (0.0, 0.0, 0.0), h=1.3, r=0.55)


def m_caixote(M, mt):
    cr.caixote(M, mt, (0.0, 0.0, 0.0), 1.15)


def m_boia_cubo(M, mt):
    M.caixa((-0.62, -0.5, -0.62), (0.62, 0.72, 0.62), mt["amar"], r=0.22, seg=3)
    M.caixa((-0.66, 0.05, -0.66), (0.66, 0.28, 0.66), mt["preto"], r=0.08, seg=2)
    M.moldura(contorno("circ", 0.42, 0), 0.08, 0.08, mt["ferro"], M=T(0.0, 0.92, 0.0) @ RY(math.pi / 4), r=0.03)


def m_barril_boiando(M, mt):
    tmp = Malha()
    cr.barril(tmp, mt, (0.0, 0.0, 0.0), h=1.3, r=0.55)
    M.anexa(tmp, T(0.0, 0.12, 0.0) @ RX(math.pi / 2) @ T(0.0, -0.65, 0.0))


# ----------------------------------------------------------------- plantas da agua e da margem
def nenufar(M, mt, raio, m=0):
    """folha redonda de vitoria-regia com o corte em V e as nervuras"""
    n = 26
    a0 = 0.32
    vs, fs = [(0.0, 0.05, 0.0)], []
    for i in range(n + 1):
        a = a0 + (2 * math.pi - 2 * a0) * i / n
        vs.append((raio * math.cos(a), 0.03, raio * math.sin(a)))
    for i in range(n):
        fs.append((0, i + 2, i + 1))
    M.cru(vs, fs, mt["nenufar"][m], normal=(0.0, 1.0, 0.0))
    for i in range(7):
        a = a0 + (2 * math.pi - 2 * a0) * (i + 0.5) / 7
        d = Vector((math.cos(a), 0.0, math.sin(a)))
        l = Vector((-d.z, 0.0, d.x))
        p0, p1 = Vector((0.0, 0.055, 0.0)), d * raio * 0.9 + Vector((0.0, 0.045, 0.0))
        M.cru([p0 + l * 0.04, p1 + l * 0.015, p1 - l * 0.015, p0 - l * 0.04], [(0, 3, 2, 1)], mt["nenufar"][1 - m],
              normal=(0.0, 1.0, 0.0))


def m_nenufar(M, mt):
    nenufar(M, mt, 1.15)


def m_ninfeia(M, mt):
    nenufar(M, mt, 0.95, m=1)
    for camada, (n, comp, ab, cor) in enumerate(((9, 0.62, 0.55, 0), (7, 0.5, 1.0, 1), (6, 0.36, 1.4, 0))):
        for j in range(n):
            a = 2 * math.pi * (j + 0.5 * camada) / n
            d = Vector((math.cos(a), ab, math.sin(a))).normalized()
            M.folha((0.05 * math.cos(a), 0.08 + 0.04 * camada, 0.05 * math.sin(a)), d, (-d.x, 1.0, -d.z), comp, comp * 0.5,
                    mt["ninfeia"][cor], sombra=(0.3 * math.cos(a), 1.0, 0.3 * math.sin(a)), dobra=0.18, curva=0.12)
    M.esfera((0.0, 0.2, 0.0), 0.14, mt["miolo"], seg=10, aneis=6, achata=0.6)


def m_folha_boiando(M, mt, m):
    M.folha((0.0, 0.02, -0.55), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), 1.15, 0.62, m, sombra=(0.0, 1.0, 0.0), dobra=0.12, curva=-0.05)
    tubo(M, (0.0, 0.03, -0.55), (0.0, 0.05, -0.85), 0.03, 0.02, mt["tronco"], seg=5)


def bm_pedra(rng, achata=0.7):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    f = [(rng.uniform(1.2, 2.4), rng.uniform(0, 6.3), rng.uniform(0.08, 0.16)) for _ in range(5)]
    for v in bm.verts:
        p = v.co
        k = 1.0
        for fr, fa, amp in f:
            k += amp * math.sin(fr * p.x + fa) * math.cos(fr * p.y * 1.3 + fa * 0.7) * math.sin(fr * p.z + fa * 1.9)
        q = p * k
        q.z *= achata
        if q.z < -0.25:
            q.z = -0.25 - (q.z + 0.25) * 0.15
        v.co = q
    return bm


def m_pedra(M, mt, rng, achata, cor):
    M.junta(bm_pedra(rng, achata), [mt["rocha"][cor]], M=GB.inverted())     # (o bmesh ja esta em z = cima)
    tmp = bm_pedra(random.Random(rng.random()), achata * 0.5)
    bmesh.ops.scale(tmp, vec=(0.78, 0.78, 0.6), verts=tmp.verts)
    bmesh.ops.translate(tmp, vec=(0.06, -0.04, achata * 0.52), verts=tmp.verts)
    M.junta(tmp, [mt["musgo"]], M=GB.inverted())


def m_seixos(M, mt, rng):
    """montinho de seixos redondos"""
    for i in range(9):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.0, 1.1)
        s = rng.uniform(0.22, 0.5)
        tmp = bm_pedra(random.Random(rng.random()), 0.55)
        bmesh.ops.scale(tmp, vec=(s * rng.uniform(1.0, 1.4), s, s), verts=tmp.verts)
        bmesh.ops.rotate(tmp, cent=(0, 0, 0), matrix=Matrix.Rotation(rng.uniform(0, 6.28), 3, "Z"), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=(r * math.cos(a), r * math.sin(a), s * 0.2), verts=tmp.verts)
        M.junta(tmp, [mt["rocha"][rng.randrange(3)]], M=GB.inverted())


def m_junco(M, mt, rng):
    for i in range(16):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(0.0, 0.55)
        h = rng.uniform(2.4, 4.4)
        base = Vector((r0 * math.cos(a), -0.4, r0 * math.sin(a)))
        d = Vector((math.cos(a) * rng.uniform(0.1, 0.35), 1.0, math.sin(a) * rng.uniform(0.1, 0.35))).normalized()
        M.folha(base, d, Vector((-math.sin(a), 0.0, math.cos(a))), h, rng.uniform(0.18, 0.28), mt["junco"][rng.randrange(2)],
                dobra=0.25, curva=0.22, w2=0.6)
    for i in range(4):                       # taboas
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(0.0, 0.4)
        h = rng.uniform(3.6, 4.8)
        x, z = r0 * math.cos(a), r0 * math.sin(a)
        M.cilindro((x, -0.4, z), 0.04, h, mt["junco"][1], seg=6, ch=0.0)
        M.torno([(0.0, h - 1.25), (0.13, h - 1.2), (0.16, h - 0.95), (0.16, h - 0.55), (0.12, h - 0.38), (0.0, h - 0.34)],
                mt["taboa"], seg=10, M=T(x, -0.4, z))


def _copa(M, mats, c, r, h, rng, n=8):
    """um tufo da copa low-poly: cupula facetada de n lados com a saia de baixo recortada em dentes.
    A cor vai pela face: o que olha para cima e claro, o lado e o verde do meio, a barriga e escura."""
    bm = bmesh.new()
    a0 = rng.uniform(0.0, 2 * math.pi)
    c = Vector(c)

    def anel(k, y, rr, desl=0.0, jit=0.07):
        out = []
        for i in range(k):
            a = a0 + 2 * math.pi * (i + desl) / k
            s = rr * (1.0 + rng.uniform(-jit, jit))
            out.append(bm.verts.new((c.x + s * math.cos(a), c.y + y + rng.uniform(-jit, jit) * h * 0.35, c.z + s * math.sin(a))))
        return out
    topo = bm.verts.new((c.x + rng.uniform(-0.1, 0.1) * r, c.y + h, c.z + rng.uniform(-0.1, 0.1) * r))
    A = anel(n, 0.80 * h, 0.56 * r, 0.5)
    B = anel(n, 0.42 * h, 0.93 * r)
    C = anel(n, 0.02 * h, 1.0 * r, 0.5)
    Z = []                                   # a saia: um dente comprido embaixo de cada canto, um recorte entre eles
    for i in range(2 * n):
        baixo = i % 2 == 0
        a = a0 + 2 * math.pi * (i / 2 + 0.5) / n
        s = r * (0.93 if baixo else 0.84) * (1.0 + rng.uniform(-0.05, 0.05))
        y = (-0.44 - rng.uniform(0.0, 0.12)) * h if baixo else -0.12 * h
        Z.append(bm.verts.new((c.x + s * math.cos(a), c.y + y, c.z + s * math.sin(a))))
    U = anel(n, -0.24 * h, 0.5 * r, 0.5, jit=0.04)
    fundo = bm.verts.new((c.x, c.y - 0.16 * h, c.z))
    f = bm.faces.new
    for i in range(n):
        j = (i + 1) % n
        f((topo, A[i], A[j]))
        f((A[i], B[i], B[j])); f((A[i], B[j], A[j]))
        f((B[j], C[i], C[j])); f((B[i], C[i], B[j]))
        z0, z1, z2 = Z[2 * i], Z[2 * i + 1], Z[(2 * i + 2) % (2 * n)]
        f((C[i], z0, z1)); f((C[i], z1, C[j])); f((C[j], z1, z2))
        f((U[i], z1, z0)); f((U[i], U[j], z1)); f((U[j], z2, z1))
        f((fundo, U[j], U[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    for fc in bm.faces:
        ny = fc.normal.y
        fc.material_index = 0 if ny > 0.52 else (2 if ny < -0.3 else 1)
    # folhinhas em cruz (4 petalas) grudadas na superficie, e umas folhas soltas espetadas para fora
    from mathutils.bvhtree import BVHTree
    arvo = BVHTree.FromBMesh(bm)
    pontos = []
    for _ in range(int(6 + r * 1.4)):
        d = Vector((rng.uniform(-1, 1), rng.uniform(-0.15, 1.0), rng.uniform(-1, 1))).normalized()
        alvo = c + Vector((d.x * r, d.y * h, d.z * r)) * 0.4
        hit = arvo.ray_cast(alvo + d * (r + h) * 1.5, -d)
        if hit[0] is not None:
            pontos.append((hit[0], hit[1]))
    M.junta(bm, mats, M=None, recalc=False)
    for p, nn in pontos:
        nn = nn.normalized()
        t1 = nn.cross(Vector((0.0, 1.0, 0.0)) if abs(nn.y) < 0.9 else Vector((1.0, 0.0, 0.0))).normalized()
        t2 = nn.cross(t1)
        s = rng.uniform(0.55, 0.85) * (r / 5.0) ** 0.5
        m = mats[1] if nn.y > 0.52 else mats[0]
        q = p + nn * 0.05
        rot = rng.uniform(0, math.pi)
        vs, fs = [], []
        for k in range(4):
            th = rot + k * math.pi / 2
            e = t1 * math.cos(th) + t2 * math.sin(th)
            g = t1 * -math.sin(th) + t2 * math.cos(th)
            b = len(vs)
            vs += [q + e * 0.1 * s, q + e * 0.55 * s - g * 0.3 * s, q + e * 1.05 * s, q + e * 0.55 * s + g * 0.3 * s]
            fs.append((b, b + 1, b + 2, b + 3))
        M.cru(vs, fs, m, normal=nn)
    for p, nn in pontos[:2]:
        if nn.y < -0.2:
            continue
        d = (nn + Vector((0.0, 0.6, 0.0))).normalized()
        M.folha(p - d * 0.3, d, Vector((0.0, 1.0, 0.0)), 1.3 * (r / 5.0) ** 0.5, 0.75 * (r / 5.0) ** 0.5, mats[0],
                dobra=0.25, curva=0.15, w2=0.8)


def m_arvore_lp(M, mt, rng, var=0):
    """arvore low-poly de desenho: tronco grosso facetado que se abre em galhos, copa de tufos facetados"""
    tr_ = mt["arv_tronco"]
    alto = (7.0, 8.0, 6.2)[var]
    M.torno([(0.0, -0.6), (2.1, -0.6), (1.5, 0.5), (1.1, 2.3), (0.95, alto - 1.5), (1.15, alto), (0.0, alto + 0.6)], tr_, seg=7,
            ang0=rng.uniform(0, 1))
    for k in range(4):                       # raizes
        a = 2 * math.pi * k / 4 + rng.uniform(-0.4, 0.4)
        tubo(M, (0.0, 1.0, 0.0), (2.6 * math.cos(a), -0.45, 2.6 * math.sin(a)), 0.62, 0.22, tr_, seg=5)
    # tufos: (angulo, afastamento, altura, raio, alto do tufo)
    topo_y = alto + (7.2, 7.6, 6.0)[var]
    tufos = [(0.0, 0.0, topo_y, (7.0, 6.4, 7.6)[var], (6.2, 6.6, 5.4)[var])]
    lados = (5, 4, 6)[var]
    for k in range(lados):
        a = 2 * math.pi * k / lados + rng.uniform(-0.35, 0.35)
        tufos.append((a, rng.uniform(5.2, 6.8), alto + rng.uniform(2.8, 4.6), rng.uniform(4.0, 5.2), rng.uniform(3.6, 4.6)))
    if var != 2:
        tufos.append((rng.uniform(0, 6.28), 1.6, topo_y + (4.8, 5.4)[var], 3.8, 3.4))
    mats = mt["arv"]
    for a, e, y, r, h in tufos:
        cx, cz = e * math.cos(a), e * math.sin(a)
        if e > 0.5:                          # galho do tronco ate o tufo (sobe por dentro dele)
            tubo(M, (0.0, alto - 1.6, 0.0), (cx * 0.85, y + 0.2 * h, cz * 0.85), 0.62, 0.32, tr_, seg=5)
        _copa(M, mats, (cx, y, cz), r, h, rng)


# ----------------------------------------------------------------- fundo do rio
def m_coral_galho(M, mt, rng, m, mp):
    """coral de galhos (chifre de veado): galhos que se dividem, com pontas mais claras"""
    def galho(p, d, L, r, nivel):
        q = p + d * L
        tubo(M, p, q, r, r * 0.78, m, seg=5, ponta=r * 0.95 if nivel == 0 else r * 0.8, mp=mp if nivel == 0 else m)
        if nivel == 0:
            return
        for _ in range(rng.choice((2, 2, 3))):
            eixo = Vector((rng.uniform(-1, 1), 0.0, rng.uniform(-1, 1))).normalized()
            nd = (d + eixo * rng.uniform(0.45, 0.9)).normalized()
            nd.y = max(nd.y, 0.3)
            galho(q, nd.normalized(), L * rng.uniform(0.62, 0.8), r * 0.74, nivel - 1)
    for i in range(3):
        a = 2 * math.pi * i / 3 + rng.uniform(-0.4, 0.4)
        d = Vector((0.35 * math.cos(a), 1.0, 0.35 * math.sin(a))).normalized()
        galho(Vector((0.25 * math.cos(a), -0.2, 0.25 * math.sin(a))), d, rng.uniform(1.0, 1.3), 0.2, 3)


def m_coral_cerebro(M, mt, rng, m, m2):
    """coral cerebro: cupula com sulcos em labirinto"""
    def cupula(s, cx, cz, mm, fase):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        for v in bm.verts:
            p = v.co.copy()
            sulco = abs(math.sin(7.0 * p.x + 2.2 * math.sin(5.0 * p.y + fase))) * abs(math.sin(7.0 * p.y + 2.2 * math.sin(5.0 * p.z + fase)))
            q = p * (1.0 + 0.13 * sulco ** 0.5)
            q.z = q.z * 0.62 if q.z > -0.1 else -0.06 + (q.z + 0.1) * 0.15
            v.co = q * s + Vector((cx, cz, 0.0))
        M.junta(bm, [mm], M=GB.inverted())
    cupula(1.5, 0.0, 0.0, m, rng.uniform(0, 6))
    cupula(0.8, 1.6, 0.7, m2, rng.uniform(0, 6))


def m_coral_leque(M, mt, rng, m, mp):
    """leque-do-mar: rede de galhos finos num plano so"""
    def ramo(p, a, L, r, nivel):
        q = p + Vector((math.cos(a), math.sin(a), 0.0)) * L
        tubo(M, (p.x, p.y, 0.0), (q.x, q.y, 0.0), r, r * 0.8, m if nivel > 0 else mp, seg=5)
        if nivel == 0:
            return
        abre = rng.uniform(0.28, 0.45)
        for s in (-1, 1):
            ramo(q, a + s * abre + rng.uniform(-0.08, 0.08), L * rng.uniform(0.7, 0.85), r * 0.8, nivel - 1)
    M.torno([(0.0, -0.2), (0.32, -0.2), (0.22, 0.25), (0.14, 0.45), (0.0, 0.5)], m, seg=10)
    ramo(Vector((0.0, 0.3, 0.0)), math.pi / 2, 1.1, 0.12, 5)


def m_coral_tubo(M, mt, rng, m, mi):
    """esponjas em tubo, abertas em cima (da para ver o oco por dentro)"""
    for i in range(rng.randrange(5, 8)):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.0, 0.9)
        h, r = rng.uniform(1.0, 2.6), rng.uniform(0.25, 0.42)
        x, z = d * math.cos(a), d * math.sin(a)
        X = T(x, -0.2, z) @ RZ(rng.uniform(-0.25, 0.25)) @ RX(rng.uniform(-0.25, 0.25))
        M.torno([(0.0, 0.0), (r * 0.9, 0.0), (r, h * 0.4), (r * 1.18, h), (r * 0.92, h + 0.02), (r * 0.8, h * 0.55),
                 (0.0, h * 0.5)], m, seg=14, M=X)
        M.torno([(r * 0.92 - 0.01, h + 0.01), (r * 0.8, h * 0.55 + 0.01), (0.0, h * 0.5 + 0.01)], mi, seg=14, M=X)


def m_coral_mesa(M, mt, rng, m, m2):
    """coral-mesa: pe curto e um prato largo de borda ondulada"""
    M.torno([(0.0, -0.2), (0.45, -0.2), (0.3, 0.4), (0.26, 0.9), (0.0, 0.95)], m2, seg=10)
    n, an = 36, 7
    R = rng.uniform(1.8, 2.3)
    vs, fs = [], []
    for i in range(an + 1):
        rr = max(0.05, R * i / an)
        for j in range(n):
            a = 2 * math.pi * j / n
            y = 0.95 + 0.25 * (rr / R) ** 2 + 0.16 * math.sin(5 * a) * (rr / R) ** 2
            vs.append((rr * math.cos(a), y, rr * math.sin(a)))
    for i in range(an):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            fs.append((a, b, b + n, a + n))
    M.cru(vs, fs, m)
    M.cru([(x, y - 0.12, z) for x, y, z in vs], [f[::-1] for f in fs], m2)
    for i, (x, y, z) in enumerate(vs[-n:]):          # bolinhas claras na borda
        if i % 3 == 0:
            M.esfera((x, y, z), 0.09, mt["coral"]["creme"], seg=6, aneis=4)


def m_anemona(M, mt, rng, m, mp):
    M.torno([(0.0, -0.2), (0.62, -0.2), (0.5, 0.5), (0.58, 0.85), (0.0, 0.9)], mp, seg=14)
    for i in range(26):
        a = 2 * math.pi * i / 26 + rng.uniform(-0.05, 0.05)
        r0 = rng.uniform(0.15, 0.5)
        p = Vector((r0 * math.cos(a), 0.88, r0 * math.sin(a)))
        d1 = Vector((math.cos(a) * 0.5, 1.0, math.sin(a) * 0.5)).normalized()
        q = p + d1 * rng.uniform(0.35, 0.55)
        d2 = Vector((math.cos(a) * 1.1, 0.6, math.sin(a) * 1.1)).normalized()
        w = q + d2 * rng.uniform(0.35, 0.6)
        tubo(M, p, q, 0.07, 0.06, m, seg=5)
        tubo(M, q, w, 0.06, 0.035, m, seg=5, ponta=0.055, mp=mp)


def m_ourico(M, mt, rng):
    M.esfera((0.0, 0.1, 0.0), 0.45, mt["ourico"], seg=14, aneis=8, achata=0.8)
    for i in range(46):
        z = rng.uniform(-0.25, 1.0)
        a = rng.uniform(0, 6.28)
        r = math.sqrt(max(0.0, 1 - z * z))
        d = Vector((r * math.cos(a), z, r * math.sin(a))).normalized()
        p = Vector((0.0, 0.1, 0.0)) + d * 0.4
        tubo(M, p, p + d * rng.uniform(0.55, 0.85), 0.035, 0.008, mt["ourico"], seg=3, ponta=0.022, mp=mt["ourico_ponta"])


def m_estrela(M, mt, rng, m):
    pts = []
    for i in range(10):
        a = math.pi / 2 + 2 * math.pi * i / 10
        r = 0.85 if i % 2 == 0 else 0.3
        pts.append((r * math.cos(a), r * math.sin(a)))
    M.prisma(pts, 0.0, 0.14, lambda u, v, w: (u, w, v), m, r=0.05, seg=2)
    for i in range(5):                           # bolinhas no dorso
        a = math.pi / 2 + 2 * math.pi * i / 5
        for t in (0.25, 0.45, 0.62):
            M.esfera((t * math.cos(a), 0.15, t * math.sin(a)), 0.05, mt["coral"]["creme"], seg=6, aneis=4)


def m_concha(M, mt, rng, m):
    """vieira: leque de costelas, com a dobradica"""
    n, an = 24, 6
    vs, fs = [], []
    for i in range(an + 1):
        rr = 0.12 + 0.75 * i / an
        for j in range(n + 1):
            a = -1.15 + 2.3 * j / n
            y = 0.25 * (1 - (i / an) ** 2) * math.cos(a * 0.8) + 0.045 * abs(math.sin(j * math.pi / 2)) * (i / an)
            vs.append((rr * math.sin(a), y, rr * math.cos(a)))
    for i in range(an):
        for j in range(n):
            a, b = i * (n + 1) + j, i * (n + 1) + j + 1
            fs.append((a, a + n + 1, b + n + 1, b))
    M.cru(vs, fs, m)
    M.cru([(x, 0.0, z) for x, y, z in vs], [f[::-1] for f in fs], m)
    M.caixa((-0.18, 0.0, -0.05), (0.18, 0.1, 0.16), m, r=0.03)


def m_alga(M, mt, rng):
    """tufo de algas compridas (fitas que sobem e pendem com a correnteza)"""
    for i in range(rng.randrange(6, 10)):
        a, r0 = rng.uniform(0, 6.28), rng.uniform(0.0, 0.5)
        base = Vector((r0 * math.cos(a), -0.3, r0 * math.sin(a)))
        h = rng.uniform(3.0, 6.5)
        d = Vector((rng.uniform(-0.18, 0.18), 1.0, 0.25 + rng.uniform(0.0, 0.25))).normalized()      # pende para +z
        M.folha(base, d, Vector((math.cos(a), 0.0, math.sin(a))), h, rng.uniform(0.35, 0.6), mt["alga"][rng.randrange(3)],
                dobra=0.15, curva=0.25, w2=0.9)


def m_peixe(M, mt, tipo):
    """peixinho (nariz para +z, 1,6 de comprimento)"""
    p = mt["peixe"]
    corpo, risca, cauda = {1: (p["laranja"], p["branco"], p["laranja"]), 2: (p["azul"], p["preto"], p["amarelo"]),
                           3: (p["amarelo"], p["preto"], p["amarelo"])}[tipo]
    alto = {1: 1.05, 2: 1.35, 3: 1.6}[tipo]
    X = Matrix.Diagonal((0.48, alto, 1.0, 1.0)) @ RX(math.pi / 2)
    perfil = [(0.0, -0.8), (0.12, -0.7), (0.27, -0.42), (0.37, -0.05), (0.35, 0.25), (0.24, 0.6), (0.1, 0.76), (0.0, 0.8)]
    M.torno(perfil, corpo, seg=14, M=X)
    for zc in {1: (0.38, -0.05, -0.45), 2: (), 3: (0.2,)}[tipo]:
        rr = max(r for r, y in perfil if abs(y - zc) < 0.3) * (0.98 if zc != -0.45 else 0.8)
        M.torno([(rr * 0.96, zc - 0.07), (rr + 0.02, zc - 0.05), (rr + 0.02, zc + 0.05), (rr * 0.96, zc + 0.07)], risca, seg=14, M=X)
    if tipo == 2:                                 # a faixa escura do dorso
        M.torno([(0.33, -0.35), (0.375, -0.05), (0.33, 0.3)], risca, seg=14, M=X)
    M.prisma([(-0.66, 0.0), (-1.12, 0.42), (-1.0, 0.0), (-1.12, -0.42)], -0.025, 0.025, lambda u, v, w: (w, v * alto * 0.85, u), cauda)
    M.prisma([(-0.35, 0.3), (0.25, 0.3), (-0.1, 0.6 if tipo != 3 else 0.75)], -0.02, 0.02, lambda u, v, w: (w, v * alto, u), cauda)
    M.prisma([(-0.3, -0.25), (0.05, -0.28), (-0.2, -0.48)], -0.02, 0.02, lambda u, v, w: (w, v * alto, u), cauda)
    for s in (1, -1):
        M.esfera((s * 0.13, 0.09 * alto, 0.5), 0.085, p["olho"], seg=10, aneis=6)
        M.esfera((s * 0.175, 0.09 * alto, 0.53), 0.045, p["preto"], seg=8, aneis=5)
        M.prisma([(0.15, -0.05), (0.38, -0.12), (0.32, -0.25)], 0.0, 0.015,
                 lambda u, v, w, s=s: (s * (0.17 + w + 0.12 * (u - 0.15)), v * alto, u), cauda)


# ----------------------------------------------------------------- cais
def secao_cais(k):
    return [(MEIA, 0.0), (ASF, 0.0), (-ASF, 0.0), (-MEIA, 0.0), (-MEIA, -ESP), (MEIA, -ESP)]


def quadros(lista):
    out = []
    for e in lista:
        N, _ = eixos(e["g"])
        out.append((Vector((e["x"], e["y"], e["z"])), N, UP))
    return out


def faixa(M, m, lista, d0, d1, h=0.012):
    """tira pintada no asfalto entre d0 e d1 (d1 < d0) ao longo das estacoes"""
    M.varre(quadros(lista), lambda k: [(d0, h), (d1, h)], [m], lambda j, k: 0, tampas=False, fechado=False)


def cais(colecao, mt, est, passo, rng):
    n = len(est)
    laco = est + [dict(est[0], u=TOTAL, k=n)]       # a ultima estacao repete a primeira (a volta fecha)
    for e in laco:
        e["incl"] = math.atan(declive(e["u"]))
    inst = {}
    put = lambda nome, *v: inst.setdefault(nome, []).append([round(float(a), 4) for a in v])

    # setas amarelas: nas retas planas, longe da largada
    setas = []
    u = 0.0
    while u < TOTAL:
        ok = all(abs(declive(u + du)) < 0.01 and abs(curv(u + du)) < 1 / 45 for du in (-2.0, 0.0, 2.0))
        if ok and not (LINHA_U - 20 < u < LINHA_U + 12):
            setas.append(u)
            u += 34.0
        else:
            u += 3.0
    sem_traco = lambda u: any(abs(u - s) < 3.2 for s in setas) or abs(u - LINHA_U) < 2.0

    ult_lamp, ult_boia, lado_lamp = -1e9, -1e9, 1
    for j in range(n):
        e, f = laco[j], laco[j + 1]
        k = e["k"]
        N, _ = eixos(e["g"])
        C = Vector((e["x"], e["y"], e["z"]))
        # bloco do meio-fio entre esta estacao e a proxima
        x, z, g = pose(e["u"] + passo / 2)
        y = (e["y"] + f["y"]) / 2
        Nm, _ = eixos(g)
        for sg in (1, -1):
            p = Vector((x, y, z)) + Nm * (sg * (ASF + 0.33))
            put("SM_Cais_Zebra" if k % 2 == 0 else "SM_Cais_Zebra_B", p.x, p.y, p.z, g, 1, 1, 1, math.atan((f["y"] - e["y"]) / passo))
        if k % CADA:
            continue
        put("SM_Cais_Travessa", C.x, C.y, C.z, e["g"], 1, 1, 1, e["incl"])
        lamp = None                          # lampiao a cada ~46, do lado de fora da curva
        if e["u"] - ult_lamp > 46 and abs(e["u"] - LINHA_U) > 6 and e["u"] < TOTAL - 20:
            kc = curv(e["u"] + 6)
            lamp = -1 if kc > 1 / 80 else 1 if kc < -1 / 80 else lado_lamp
            lado_lamp = -lado_lamp
            ult_lamp = e["u"]
        for sg in (1, -1):
            p = C + N * (sg * D_POSTE)
            giro = e["g"] if sg > 0 else e["g"] + math.pi
            if abs(e["u"] - LINHA_U) < 1.5:
                continue                     # o portico ocupa esse lugar
            put("SM_Cais_Lampiao" if lamp == sg else "SM_Cais_Poste_Topo", p.x, p.y, p.z, giro)
            chao = alt_chao(p.x, p.z)
            pe = chao - 1.5
            put("SM_Cais_Poste_Haste", p.x, pe, p.z, giro, 1, p.y - 1.0 - pe, 1)
            if chao < AGUA - 0.4:
                put("SM_Cais_Amarra", p.x, AGUA, p.z, giro)
            if lamp != sg and e["u"] - ult_boia > 90 and sg == (-1 if curv(e["u"]) > 0 else 1) and chao < AGUA and rng.random() < 0.6:
                put("SM_Cais_Boia", p.x, p.y, p.z, giro)
                ult_boia = e["u"]
    for u in setas:
        x, z, g = pose(u)
        put("SM_Cais_Seta", x, perfil_y(u), z, g)
    x, z, g = pose(LINHA_U)
    put("SM_Cais_Largada", x, perfil_y(LINHA_U), z, g)
    put("SM_Cais_Portico", x, perfil_y(LINHA_U), z, g)

    # o tabuleiro, as pinturas, as cordas e as maos-francesas, em trechos (o jogo desenha so o que aparece)
    nomes = []
    TAM = 40
    mats = [mt["cais"][0], mt["cais"][1], mt["asf"], mt["cais"][2], mt["cais"][3]]
    for c0 in range(0, n, TAM):
        lista = laco[c0:c0 + TAM + 1]
        M = Malha()
        M.varre(quadros(lista), secao_cais, mats,
                lambda j, k, k0=lista[0]["k"]: (k + k0) % 2 if j in (0, 2) else {1: 2, 3: 3, 4: 4, 5: 3}.get(j, 3),
                tampas=False, fechado=True)
        faixa(M, mt["tinta"], lista, 3.95, 3.75)
        faixa(M, mt["tinta"], lista, -3.75, -3.95)
        for j in range(len(lista) - 2):
            if lista[j]["k"] % 4 == 0 and not sem_traco(lista[j]["u"]):
                faixa(M, mt["tinta"], lista[j:j + 3], 0.11, -0.11)
        pos = [i for i, e in enumerate(lista) if e["k"] % CADA == 0]
        for a, b in zip(pos, pos[1:]):
            ea, eb = lista[a], lista[b]
            Na, _ = eixos(ea["g"])
            Nb, _ = eixos(eb["g"])
            for sg in (1, -1):
                if abs(ea["u"] - LINHA_U) < 1.5 or abs(eb["u"] - LINHA_U) < 1.5:
                    continue
                pa = Vector((ea["x"], ea["y"] + 0.74, ea["z"])) + Na * (sg * D_POSTE)
                pb = Vector((eb["x"], eb["y"] + 0.74, eb["z"])) + Nb * (sg * D_POSTE)
                corda(M, mt["corda"], pa, pb, flecha=0.32, r=0.075)
                if min(ea["y"], eb["y"]) > 4.2:          # mao-francesa em X nos trechos altos
                    qa = Vector((ea["x"], 0.0, ea["z"])) + Na * (sg * (D_POSTE + 0.36))
                    qb = Vector((eb["x"], 0.0, eb["z"])) + Nb * (sg * (D_POSTE + 0.36))
                    ya, yb = ea["y"] - 1.2, eb["y"] - 1.2
                    ba = max(0.7, alt_chao(qa.x, qa.z) + 0.7)
                    bb = max(0.7, alt_chao(qb.x, qb.z) + 0.7)
                    bc.viga(M, qa + UP * ya, qb + UP * bb, 0.2, 0.2, mt["cais"][2], cima=Na * sg, r=0.04)
                    bc.viga(M, qb + UP * yb, qa + UP * ba, 0.2, 0.2, mt["cais"][2], cima=Na * sg, r=0.04)
                    bc.viga(M, qa + UP * (ba - 0.15), qb + UP * (bb - 0.15), 0.22, 0.22, mt["cais"][3], cima=UP, r=0.04)
        nome = "SM_Cais_%03d" % (c0 // TAM)
        M.objeto(nome, colecao, vivo=40.0)
        nomes.append(nome)
    return nomes, inst


# ----------------------------------------------------------------- leito e margens
def leito(colecao, mt, perto):
    def eixo(a, b, fino, grosso, f0, f1):
        vs, v = [], a
        while v < b:
            vs.append(v)
            v += fino if f0 <= v <= f1 else grosso
        vs.append(b)
        return vs
    xs = eixo(-760.0, 760.0, 3.0, 18.0, -150.0, 150.0)
    zs = eixo(-1700.0, 1700.0, 3.0, 20.0, -160.0, 160.0)
    bm = bmesh.new()
    vs = {}
    alts = {}
    for i, z in enumerate(zs):
        for j, x in enumerate(xs):
            y = alt_chao(x, z)
            if terra(x, z) > -4.0 and abs(x) < 200 and abs(z) < 200:     # em terra, o chao nao sobe ate o cais
                d, u = perto.perto(x, z, 1)
                if d < MEIA + 7.0:
                    y = min(y, perfil_y(u) - 1.3 - max(0.0, d - MEIA) * 0.05)
            alts[i, j] = y
            vs[i, j] = bm.verts.new(GB @ Vector((x, y, z)))
    for i in range(len(zs) - 1):
        for j in range(len(xs) - 1):
            f = bm.faces.new([vs[i, j], vs[i + 1, j], vs[i + 1, j + 1], vs[i, j + 1]])
            y = (alts[i, j] + alts[i, j + 1] + alts[i + 1, j] + alts[i + 1, j + 1]) / 4
            xm, zm = (xs[j] + xs[j + 1]) / 2, (zs[i] + zs[i + 1]) / 2
            e = terra(xm, zm)
            if e < -2.0 and y < -0.6:
                f.material_index = 0
            elif e < 7.0:
                f.material_index = 2
            else:
                f.material_index = 3
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    me = bpy.data.meshes.new("SM_Rio_Leito")
    bm.to_mesh(me)
    bm.free()
    for m in (mt["leito"][0], mt["leito"][1], mt["areia"], mt["grama"][0], mt["grama"][1]):
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("SM_Rio_Leito", me)
    colecao.objects.link(o)
    return o


# ----------------------------------------------------------------- tudo
def build():
    global TOTAL, PECAS
    c = col("COL_Rio")
    limpa(c)
    mt = mats_rio()
    rng = random.Random(7)
    PECAS, TOTAL, info = cc.tracado()
    n = int(round(TOTAL / PASSO))
    passo = TOTAL / n
    est = []
    for k in range(n):
        u = k * passo
        x, z, g = pose(u)
        est.append({"k": k, "u": u, "x": x, "z": z, "g": g, "y": perfil_y(u)})
    perto = Perto()

    # modelos soltos (no Blender ficam numa fileira longe do rio)
    fila = [0.0]

    tam = {}                                 # nome -> (raio em planta, altura do topo), para nada passar por cima da pista

    def novo(nome, fn, vivo=45.0):
        M = Malha()
        fn(M)
        o = M.objeto(nome, c, vivo=vivo)
        o.location = (fila[0], 2200.0, 0.0)
        fila[0] += 30.0
        vs = o.data.vertices
        tam[nome] = (max(math.hypot(v.co.x, v.co.y) for v in vs), max(v.co.z for v in vs))
        return o

    xl, zl, gl = pose(LINHA_U)
    cd = mt["coral"]
    novo("SM_Cais_Zebra", lambda M: m_zebra(M, mt, mt["verm"]))
    novo("SM_Cais_Zebra_B", lambda M: m_zebra(M, mt, mt["bran"]))
    novo("SM_Cais_Poste_Topo", lambda M: m_poste_topo(M, mt))
    novo("SM_Cais_Poste_Haste", lambda M: m_poste_haste(M, mt))
    novo("SM_Cais_Amarra", lambda M: m_amarra(M, mt))
    novo("SM_Cais_Travessa", lambda M: m_travessa(M, mt))
    novo("SM_Cais_Lampiao", lambda M: m_lampiao(M, mt))
    novo("SM_Cais_Boia", lambda M: m_boia_poste(M, mt))
    novo("SM_Cais_Seta", lambda M: m_seta(M, mt))
    novo("SM_Cais_Largada", lambda M: m_largada(M, mt))
    novo("SM_Cais_Portico", lambda M: m_portico(M, mt, alt_chao(xl, zl) - perfil_y(LINHA_U) - 0.6))
    novo("SM_Barril", lambda M: m_barril(M, mt))
    novo("SM_Caixote", lambda M: m_caixote(M, mt))
    novo("SM_Boia_Cubo", lambda M: m_boia_cubo(M, mt))
    novo("SM_Barril_Boiando", lambda M: m_barril_boiando(M, mt))
    novo("SM_Nenufar", lambda M: m_nenufar(M, mt), vivo=70.0)
    novo("SM_Ninfeia", lambda M: m_ninfeia(M, mt), vivo=70.0)
    novo("SM_Folha_Boiando", lambda M: m_folha_boiando(M, mt, mt["outono"][0]), vivo=70.0)
    novo("SM_Folha_Boiando_B", lambda M: m_folha_boiando(M, mt, mt["nenufar"][1]), vivo=70.0)
    for i, (ach, cor) in enumerate(((0.62, 0), (0.8, 1), (0.5, 2))):
        novo("SM_Pedra_%d" % (i + 1), lambda M, i=i, ach=ach, cor=cor: m_pedra(M, mt, random.Random(40 + i), ach, cor), vivo=70.0)
    novo("SM_Seixos", lambda M: m_seixos(M, mt, random.Random(12)), vivo=70.0)
    novo("SM_Junco", lambda M: m_junco(M, mt, random.Random(9)), vivo=70.0)
    for v in range(3):                       # arvores low-poly facetadas (sombreamento chapado: vivo baixo)
        novo("SM_Arvore_%d" % (v + 1), lambda M, v=v: m_arvore_lp(M, mt, random.Random(1 + v), v), vivo=4.0)
    # as plantas da casa (em metros) tambem entram na conta do tamanho
    for nome in ("Arbusto_Folhas", "Arbusto_Folhao", "Arbusto_Capim", "Arbusto_Recorte", "Flor", "Trevo"):
        o = bpy.data.objects.get("SM_" + nome)
        if o is not None:
            tam[nome] = (max(math.hypot(v.co.x, v.co.y) for v in o.data.vertices) * K, 0.0)
    # fundo do rio
    corais = [
        ("SM_Coral_Galho_Rosa", lambda M: m_coral_galho(M, mt, random.Random(21), cd["rosa"], cd["rosa_cl"])),
        ("SM_Coral_Galho_Roxo", lambda M: m_coral_galho(M, mt, random.Random(22), cd["roxo"], cd["roxo_cl"])),
        ("SM_Coral_Galho_Laranja", lambda M: m_coral_galho(M, mt, random.Random(23), cd["laranja"], cd["amarelo"])),
        ("SM_Coral_Cerebro", lambda M: m_coral_cerebro(M, mt, random.Random(24), cd["verde"], cd["amarelo"])),
        ("SM_Coral_Cerebro_B", lambda M: m_coral_cerebro(M, mt, random.Random(25), cd["rosa"], cd["turq"])),
        ("SM_Coral_Leque", lambda M: m_coral_leque(M, mt, random.Random(26), cd["roxo"], cd["roxo_cl"])),
        ("SM_Coral_Leque_B", lambda M: m_coral_leque(M, mt, random.Random(27), cd["verm"], cd["laranja"])),
        ("SM_Coral_Tubo", lambda M: m_coral_tubo(M, mt, random.Random(28), cd["laranja"], cd["amarelo"])),
        ("SM_Coral_Tubo_B", lambda M: m_coral_tubo(M, mt, random.Random(29), cd["roxo_cl"], cd["rosa_cl"])),
        ("SM_Coral_Mesa", lambda M: m_coral_mesa(M, mt, random.Random(30), cd["turq"], cd["turq_cl"])),
        ("SM_Anemona", lambda M: m_anemona(M, mt, random.Random(31), cd["rosa"], cd["roxo"])),
        ("SM_Anemona_B", lambda M: m_anemona(M, mt, random.Random(32), cd["verde"], cd["turq"])),
    ]
    for nome, fn in corais:
        novo(nome, fn, vivo=55.0)
    novo("SM_Ourico", lambda M: m_ourico(M, mt, random.Random(33)), vivo=55.0)
    novo("SM_Estrela", lambda M: m_estrela(M, mt, random.Random(34), mt["estrela"][0]), vivo=40.0)
    novo("SM_Estrela_B", lambda M: m_estrela(M, mt, random.Random(35), mt["estrela"][1]), vivo=40.0)
    novo("SM_Concha", lambda M: m_concha(M, mt, random.Random(36), mt["concha"][0]), vivo=50.0)
    novo("SM_Concha_B", lambda M: m_concha(M, mt, random.Random(37), mt["concha"][1]), vivo=50.0)
    novo("SM_Alga", lambda M: m_alga(M, mt, random.Random(38)), vivo=70.0)
    novo("SM_Alga_B", lambda M: m_alga(M, mt, random.Random(39)), vivo=70.0)
    for t in (1, 2, 3):
        novo("SM_Peixe_%d" % t, lambda M, t=t: m_peixe(M, mt, t), vivo=60.0)

    trechos, inst = cais(c, mt, est, passo, rng)
    leito(c, mt, perto)
    trechos.append("SM_Rio_Leito")
    put = lambda nome, *v: inst.setdefault(nome, []).append([round(float(a), 4) for a in v])
    na_casa = lambda x, z, f=0.0: any(x0 * K - f < x < x1 * K + f and z0 * K - f < z < z1 * K + f for x0, z0, x1, z1 in cc.CASA)
    barco = (cr.BARCO[0] * K, cr.BARCO[1] * K)
    livre_agua = lambda x, z, f: (terra(x, z) < -f and perto.dist(x, z, 1) > MEIA + f and not na_casa(x, z, f)
                                  and math.hypot(x - barco[0], z - barco[1]) > 16 + f)

    # ---- margens: arvores, juncos, pedras; e plantas soltas (em metros) para a grama
    jardim = {nome: [] for nome in ("Arbusto_Folhas", "Arbusto_Folhao", "Arbusto_Capim", "Arbusto_Recorte", "Tufo_Grama", "Flor", "Trevo")}
    jput = lambda nome, x, z, giro, esc: jardim[nome].append(
        [round(x / K, 3), round(z / K, 3), round(giro, 3), round(esc, 3), round(alt_chao(x, z) / K, 4)])
    arvores = []
    # folga de cada coisa ate o meio da pista: a meia largura do cais + o raio dela naquela escala + uma sobra
    folga_ok = lambda x, z, raio, sobra=1.5: perto.dist(x, z, 3) > MEIA + raio + sobra
    nomes_arv = ("SM_Arvore_1", "SM_Arvore_2", "SM_Arvore_3")
    for lado in (1, -1):
        z = -1300.0
        while z < 1300.0:
            z += rng.uniform(16.0, 34.0)
            for _ in range(2):
                e = rng.uniform(55.0, 300.0) * (1.0 if rng.random() < 0.75 else 1.8)
                x = (margem_d(z) + e) if lado > 0 else (margem_e(z) - e)
                nome = rng.choice(nomes_arv)
                es = rng.uniform(4.2, 6.4)
                if perto.dist(x, z, 4) < max(70, tam[nome][0] * es * 0.8 + 10) or any(math.hypot(x - a, z - b) < 46 for a, b in arvores[-60:]):
                    continue
                arvores.append((x, z))
                put(nome, x, alt_chao(x, z) - 0.6, z, rng.uniform(0, 6.28), es, es * rng.uniform(0.9, 1.15), es)
        # arvores menores mais perto da pista (no lugar das moitas grandes que avancavam sobre o cais)
        z = -700.0
        while z < 700.0:
            z += rng.uniform(14.0, 34.0)
            e = rng.uniform(16.0, 75.0)
            x = (margem_d(z) + e) if lado > 0 else (margem_e(z) - e)
            nome = rng.choice(nomes_arv)
            es = rng.uniform(1.7, 2.8)
            if terra(x, z) < 4.0 or not folga_ok(x, z, tam[nome][0] * es, 3.0) or \
                    any(math.hypot(x - a, z - b) < 26 + es * 6 for a, b in arvores[-80:]):
                continue
            arvores.append((x, z))
            put(nome, x, alt_chao(x, z) - 0.3, z, rng.uniform(0, 6.28), es, es * rng.uniform(0.9, 1.12), es)
        z = -1000.0
        while z < 1000.0:                        # juncos e taboas na beira
            z += rng.uniform(2.5, 7.0) if abs(z) < 300 else rng.uniform(6.0, 16.0)
            e = rng.uniform(-6.0, 3.0)
            x = (margem_d(z) + e) if lado > 0 else (margem_e(z) - e)
            es = rng.uniform(2.2, 3.8)
            if not folga_ok(x, z, tam["SM_Junco"][0] * es) or na_casa(x, z, 2.0):
                continue
            put("SM_Junco", x, max(alt_chao(x, z), -1.2), z, rng.uniform(0, 6.28), es, es * rng.uniform(0.8, 1.2), es)
            if rng.random() < 0.18:
                e2 = rng.uniform(-8.0, 9.0)
                x2 = (margem_d(z) + e2) if lado > 0 else (margem_e(z) - e2)
                es = rng.uniform(2.5, 8.0)
                pedra = "SM_Pedra_%d" % rng.randrange(1, 4)
                if folga_ok(x2, z, tam[pedra][0] * es * 1.2):
                    put(pedra, x2, max(alt_chao(x2, z), -2.0) - es * 0.2, z + rng.uniform(-2, 2),
                        rng.uniform(0, 6.28), es, es * rng.uniform(0.7, 1.1), es * rng.uniform(0.8, 1.2))
        # plantas soltas pela grama (a grama mesmo e feita no jogo, fio a fio)
        for _ in range(1400 if lado > 0 else 700):
            z = rng.uniform(-420.0, 420.0) if rng.random() < 0.8 else rng.uniform(-900.0, 900.0)
            e = rng.uniform(2.0, 110.0)
            x = (margem_d(z) + e) if lado > 0 else (margem_e(z) - e)
            r = rng.random()
            if r < 0.6:                          # (as moitas grandes viraram as arvores low-poly, plantadas acima)
                continue
            elif r < 0.85:
                nome, es = "Flor", rng.uniform(0.8, 1.4)
            else:
                nome, es = "Trevo", rng.uniform(0.8, 1.4)
            giro = rng.uniform(0, 6.28)
            if not folga_ok(x, z, tam[nome][0] * es, 2.0) or any(math.hypot(x - a, z - b) < 12 for a, b in arvores[-200:]):
                continue
            jput(nome, x, z, giro, es)

    # ---- fundo do rio: corais, anemonas, ouricos, estrelas, conchas, algas, pedras e seixos
    def espalha(nomes, quantos, raio, prof_min, esc, folga=1.5, perto_casa=0.0):
        feitos, tent = 0, 0
        while feitos < quantos and tent < quantos * 30:
            tent += 1
            if perto_casa and rng.random() < perto_casa:
                x, z = rng.uniform(-90, 90), rng.uniform(-90, 110)
            else:
                a, r = rng.uniform(0, 6.28), raio * math.sqrt(rng.random())
                x, z = r * math.cos(a) - 30.0, r * math.sin(a) * 1.4
            y = alt_chao(x, z)
            nome = rng.choice(nomes)
            s, sy = rng.uniform(*esc), rng.uniform(0.85, 1.2)
            raio, topo = tam.get(nome, (1.0, 1.0))
            s = min(s, (-0.8 - y) / max(0.1, topo * sy - 0.1))          # a ponta fica sempre debaixo d'agua
            if y > -prof_min or s < esc[0] * 0.55 or not livre_agua(x, z, folga + raio * s):
                continue
            put(nome, x, y - 0.1 * s, z, rng.uniform(0, 6.28), s, s * sy, s)
            feitos += 1
    espalha(["SM_Coral_Galho_Rosa", "SM_Coral_Galho_Roxo", "SM_Coral_Galho_Laranja"], 260, 300, 3.0, (2.3, 4.6), perto_casa=0.35)
    espalha(["SM_Coral_Cerebro", "SM_Coral_Cerebro_B"], 140, 300, 3.0, (1.6, 3.5), perto_casa=0.35)
    espalha(["SM_Coral_Leque", "SM_Coral_Leque_B"], 120, 300, 3.5, (2.4, 4.5), perto_casa=0.3)
    espalha(["SM_Coral_Tubo", "SM_Coral_Tubo_B"], 120, 300, 3.0, (1.8, 3.5), perto_casa=0.3)
    espalha(["SM_Coral_Mesa"], 60, 300, 4.0, (1.8, 3.2), perto_casa=0.25)
    espalha(["SM_Anemona", "SM_Anemona_B"], 110, 300, 2.5, (1.6, 2.8), perto_casa=0.4)
    espalha(["SM_Ourico"], 70, 260, 2.0, (0.8, 1.3), folga=0.5, perto_casa=0.4)
    espalha(["SM_Estrela", "SM_Estrela_B"], 90, 260, 1.0, (0.8, 1.4), folga=0.5, perto_casa=0.5)
    espalha(["SM_Concha", "SM_Concha_B"], 90, 260, 1.0, (0.8, 1.4), folga=0.5, perto_casa=0.5)
    espalha(["SM_Alga", "SM_Alga_B"], 320, 320, 2.0, (1.0, 2.2), folga=0.8, perto_casa=0.3)
    espalha(["SM_Pedra_1", "SM_Pedra_2", "SM_Pedra_3"], 180, 320, 1.0, (1.2, 5.0), folga=1.0, perto_casa=0.3)
    espalha(["SM_Seixos"], 160, 300, 0.8, (1.0, 2.2), folga=0.5, perto_casa=0.4)

    # ---- cardumes (o jogo faz os peixes nadarem em roda): [tipo, cx, cz, raio, y, vel, quantos]
    peixes = []
    tent = 0
    while len(peixes) < 22 and tent < 3000:
        tent += 1
        x, z = rng.uniform(-200, 30), rng.uniform(-220, 260)
        y = alt_chao(x, z)
        if y > -5.0 or terra(x, z) > -12:
            continue
        peixes.append([rng.randrange(1, 4), round(x, 2), round(z, 2), round(rng.uniform(6.0, 16.0), 2),
                       round(rng.uniform(y + 1.8, min(-1.2, y + 5.5)), 2), round(rng.uniform(1.5, 3.4) * rng.choice((1, -1)), 2),
                       rng.randrange(4, 10)])

    # ---- na agua: vitorias-regias e ninfeias nos remansos, boias perto da pista, barris boiando
    flut = {}
    putf = lambda nome, *v: flut.setdefault(nome, []).append([round(float(a), 4) for a in v])
    grupos, tent = 0, 0
    while grupos < 30 and tent < 4000:
        tent += 1
        z = rng.uniform(-420, 420)
        lado = rng.choice((1, -1))
        x = (margem_d(z) - rng.uniform(6, 30)) if lado > 0 else (margem_e(z) + rng.uniform(6, 40))
        if not livre_agua(x, z, 8.0):
            continue
        grupos += 1
        for _ in range(rng.randrange(5, 13)):
            px, pz = x + rng.gauss(0, 6.0), z + rng.gauss(0, 6.0)
            if not livre_agua(px, pz, 2.5):
                continue
            es = rng.uniform(1.6, 3.0)
            putf("SM_Ninfeia" if rng.random() < 0.2 else "SM_Nenufar", px, pz, rng.uniform(0, 6.28), es, rng.uniform(0, 6.28))
    for _ in range(600):
        if len(flut.get("SM_Boia_Cubo", [])) >= 14:
            break
        u = rng.uniform(0, TOTAL)
        x, z, g = pose(u)
        N, _ = eixos(g)
        p = Vector((x, 0, z)) + N * (rng.choice((-1, 1)) * rng.uniform(10.0, 16.0))
        if livre_agua(p.x, p.z, 3.0):
            putf("SM_Boia_Cubo", p.x, p.z, rng.uniform(0, 6.28), rng.uniform(0.9, 1.25), rng.uniform(0, 6.28))
    for _ in range(400):
        if len(flut.get("SM_Barril_Boiando", [])) >= 6:
            break
        x, z = rng.uniform(-170, 30), rng.uniform(-200, 220)
        if livre_agua(x, z, 6.0):
            putf("SM_Barril_Boiando", x, z, rng.uniform(0, 6.28), 1.0, rng.uniform(0, 6.28))

    # ---- obstaculos: brinquedos, barris e caixotes na entrada de algumas curvas fechadas
    obst = []
    grupos = [(150.0, "cones", 1), (296.0, "barris", -1), (376.0, "caixotes", 1), (456.0, "pneus", -1), (208.0, "barreira", -1)]
    for u0, t, lado in grupos:
        itens = {"cones": [("Cone", 0.0, lado * 1.6), ("Cone", 2.4, lado * -0.2), ("Cone", 4.8, lado * 1.6)],
                 "pneus": [("Pneus", 0.0, lado * 2.3), ("Pneus", 1.4, lado * 2.9)],
                 "barris": [("Barril", 0.0, lado * 2.2), ("Barril", 0.9, lado * 2.9)],
                 "caixotes": [("Caixote", 0.0, lado * 2.4), ("Caixote", 3.0, lado * -2.2)],
                 "barreira": [("Barreira", 0.0, lado * 2.6)]}[t]
        for nome, du, d in itens:
            x, z, g = pose(u0 + du)
            N, _ = eixos(g)
            p = Vector((x, 0.0, z)) + N * d
            obst.append([nome, round(p.x, 3), round(p.z, 3), round(g + rng.uniform(-0.4, 0.4), 3), round(perfil_y(u0 + du), 3)])

    # ---- json
    pecas_js = []
    for p in PECAS:
        pecas_js.append({"tipo": p["tipo"], "modelo": "", "x": round(p["x"], 4), "z": round(p["z"], 4), "y": 0.0,
                         "giro": round(p["giro"], 6), "comp": round(p["comp"], 5), "ang": round(p["ang"], 6), "esp": p["esp"],
                         "r": round(p["r"], 4)})
    np_ = int(math.ceil(TOTAL / 0.5)) + 1
    il, sl = tr.no_lap(PECAS, LINHA_U)
    xs, zs, gs = pose(LARGADA_U)
    D = {
        "versao": "rio",
        "escala": K,
        "medidas": {"ZEB": ASF, "MURO": MEIA, "NIVEL": 0.0, "RC": 9.6, "AGUA_Y": AGUA, "Y0": Y0},
        "pecas": pecas_js,
        "total": round(TOTAL, 4),
        "perfil": {"passo": 0.5, "y": [round(perfil_y(j * 0.5), 4) for j in range(np_)]},
        "largada": [round(xs, 4), round(zs, 4), round(gs, 6)],
        "largada_u": LARGADA_U,
        "linha": {"peca": il, "s": round(sl, 4)},
        "trechos": trechos,
        "instancias": inst,
        "flutuantes": flut,
        "peixes": peixes,
        "folhas": {"quantas": 150, "x0": -170.0, "x1": 30.0, "z0": -260.0, "z1": 260.0},
        "obstaculos": obst,
        "acessorios": [], "muros": {}, "cores": [], "extras": [],
        "agua": {"y": AGUA, "x0": -320.0, "x1": 200.0, "z0": -1700.0, "z1": 1700.0, "fluxo": list(FLUXO), "vel": 2.2},
        "casa": {"pos": [0.0, 0.0, 0.0], "quarto": None, "chamine": None, "cerca": None, "jardim": jardim},
    }
    arq = os.path.join(SAIDA, "circuito.json")
    with open(arq, "w", encoding="utf-8") as f:
        json.dump(D, f, separators=(",", ":"))
    print("RIO: %d pecas, volta %.1f, %d trechos de cais" % (len(PECAS), TOTAL, len(trechos)))
    print("instancias", {k: len(v) for k, v in inst.items()})
    print("flutuantes", {k: len(v) for k, v in flut.items()}, "peixes", len(peixes), "obstaculos", len(obst),
          "jardim", {k: len(v) for k, v in jardim.items()}, "->", arq, os.path.getsize(arq), "bytes")
    return D


if __name__ == "__main__":
    build()
