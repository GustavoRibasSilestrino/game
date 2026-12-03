# -*- coding: utf-8 -*-
"""
Circuito oficial: uma pista de BRINQUEDO colada nas paredes da casa. Ela da a volta na casa inteira,
sobe em pe pela parede esquerda, entra pela janela do quarto, atravessa o quarto la no alto, sai pela
janela da frente e desce pela parede de novo.

A casa e o jardim estao em tamanho real (metros). A pista, os blocos, os acessorios e os carrinhos sao
brinquedos: ESCALA vezes menores. O arquivo do circuito fica nas "unidades de pista" e a casa entra no
jogo multiplicada por ESCALA. No Blender e o contrario: a casa fica em metros e cada peca da pista entra
dividida por ESCALA.

O tracado e uma linha quebrada (VERTICES, o meio da pista) com as quinas arredondadas pela curva do kit;
cada trecho reto tem uma RECEITA de pecas e as sobras viram retas sob medida.

Daqui saem duas coisas a partir do MESMO tracado:
  - a montagem no Blender (colecao COL_Circuito), com copias ligadas das pecas do kit;
  - assets/pista/circuito.json, que o jogo le para montar a pista e fazer a fisica.

Coords do jogo: x = esquerda de quem anda para +z, y = cima. giro = rotation.y do three.js.
O carro anda com a casa sempre a esquerda.
"""
import json
import math
import os
import random
import bpy
import bmesh
from mathutils import Vector
from kit import *
import build_pistas as bp
import build_casa as bc

ESCALA = 12.0                        # quantas vezes a pista de brinquedo e menor que a casa
AF = 0.62                            # do meio da pista ate a parede, nos trechos colados nela (metros)
FACE = 0.2                           # do trecho em pe ate a parede que ele sobe (metros)
ALTURA_MURO = 2                      # fiadas de blocos
LOTE = (-0.25, 1.4, 16.25, 12.4, 2.0)    # o gramado: centro x, centro z, meia largura, meio comprimento, raio da quina (metros)
CERCA_REC = 0.9                      # a cerca fica recuada da beira do gramado
PORTAO = (-0.9, 0.95)                # meio e meia largura do portao, na frente
LARGADA_S = 3.0                      # onde o carro nasce, dentro da peca da largada
LINHA_S = 0.6                        # a linha de chegada (e o portico), dentro da peca da linha: em frente a porta
Y_ALTO = round(bc.PEITORIL * ESCALA + 0.48, 3)     # altura da pista elevada (a que passa pelas janelas)
PISO = bc.QY0 * ESCALA               # o chao do quarto, em unidades de pista
CORES_MURO = ["Vermelho", "Laranja", "Amarelo", "Verde", "Azul", "Azul_Claro", "Roxo", "Rosa", "Branco"]
CICLO_RETAS = [None, "Azul", None, "Verde", None, "Amarelo", None, "Roxo"]      # de duas em duas
FIXO = {"R": bp.L_RETA, "Rampa": bp.L_RAMPA, "Ponte": bp.L_PONTE, "Loop": bp.L_LOOP, "Sobe": bp.L_PAREDE, "Desce": bp.L_PAREDE}


def vertices():
    """as quinas do meio da pista (unidades de pista), na ordem da volta"""
    K = ESCALA
    xe, xd = (bc.CX0 - AF) * K, (bc.GX1 + AF) * K            # lado esquerdo e lado direito (garagem)
    zt, zg = (-bc.CZ - AF) * K, (bc.GZ0 - AF) * K            # fundos do corpo e fundos da garagem
    jf, jl = bc.JAN_FRENTE[0] * K, bc.JAN_LADO[0] * K        # janelas: x da da frente, z da do lado
    x_sobe = (bc.CX0 - FACE) * K - bp.R1_PAR                 # onde a subida comeca, na parede esquerda
    x0 = x_sobe - bp.L_RETA - bp.RC                          # a pista abre para fora, vira e pega uma reta de embalo
    z_desce = (bc.CZ + FACE) * K - bp.R2_PAR                 # onde a descida comeca, ja dentro da janela da frente
    zf = z_desce + bp.L_PAREDE + 2.4 + bp.RC                 # a reta da frente (livra os degraus da porta)
    xq = 4.5 * K                                             # onde a pista desvia da quina do corpo, nos fundos
    return [
        (jf, zf),                          # 0  saiu da janela da frente: vira para a reta da largada
        (xd, zf),                          # 1  canto da frente com o lado da garagem
        (xd, zg),                          # 2  canto dos fundos da garagem
        (xq, zg), (xq - (zg - zt), zt),    # 3, 4  desvio de 45 graus: os fundos do corpo sao mais para tras
        (xe, zt),                          # 5  canto dos fundos com o lado esquerdo
        (xe, -3.4 * K), (x0, -3.4 * K + (xe - x0)),      # 6, 7  abre para fora, para chegar de frente na parede
        (x0, jl),                          # 8  vira para a parede esquerda: embalo e subida ate a janela
        (jf, jl),                          # 9  dentro do quarto, la no alto: vira para a janela da frente
    ]


# o que vai em cada trecho reto ("~" = retas ate encher; um numero = reta desse comprimento)
RECEITA = [
    ["R", "R", "R", "R", "largada", "R", "R", "linha", "R", "R", "Rampa", "R", "R", "R", "Loop", "R", "R", "~", "Ponte", "~"],
    ["~", "Rampa", "R", "R", "~", "Ponte", "~"],
    ["~", "Loop", "R", "~"],
    ["~"],
    ["~", "Rampa", "R", "R", "~", "Ponte", "~", "Rampa", "R", "R", "~"],
    ["~"],
    ["~"],
    ["~"],
    ["R", "Sobe", "~"],
    ["~", "Desce", 2.4],
]
PISTA = []                # preenchida por tracado(): uma entrada por peca
MARCAS = {}               # "linha" e "largada": indice da peca


# ----------------------------------------------------------------- tracado (unidades de pista)
def mundo(pose, lx, lz):
    """ponto local da peca (lx = esquerda, lz = frente) -> (x, z) do mundo"""
    x, z, a = pose
    return x + lx * math.cos(a) + lz * math.sin(a), z - lx * math.sin(a) + lz * math.cos(a)


def local_sd(p, s, d):
    """(s ao longo do meio da pista, d para a esquerda de quem anda) -> ponto local e giro local"""
    if p["ang"] > 0:
        if p["esp"]:
            d = -d
        th = s / bp.RC
        r = bp.RC - d
        lx, lz = bp.RC - r * math.cos(th), r * math.sin(th)
        return (-lx, lz, -th) if p["esp"] else (lx, lz, th)
    return d, s, 0.0


def enche(sobra, receita):
    """troca os "~" da receita por retas: as de tamanho padrao e UMA sob medida com o que sobrar"""
    usado = sum(FIXO[t] if t in FIXO else (t if isinstance(t, float) else 0.0) for t in receita)
    flex = sobra - usado
    vaos = [i for i, t in enumerate(receita) if t == "~"]
    if not vaos:
        assert abs(flex) < 1e-6, "a receita nao cabe certinho no trecho: sobram %.4f" % flex
        return list(receita)
    assert flex > 1.2, "faltou espaco no trecho: %.3f" % flex
    n = 0 if flex < 3.6 else int((flex - 3.6) // bp.L_RETA)
    resto = flex - n * bp.L_RETA
    por = [n // len(vaos) + (1 if j < n % len(vaos) else 0) for j in range(len(vaos))]
    out = []
    for i, t in enumerate(receita):
        if t != "~":
            out.append(t)
            continue
        j = vaos.index(i)
        out += ["R"] * por[j]
        if j == len(vaos) - 1:
            out.append(float(resto))
    return out


def tracado():
    """monta PISTA: [dict(tipo, cor, esp, comp, ang, y, modelo, x, z, giro)]"""
    V = vertices()                       # contas em precisao dupla (o Vector do Blender e de precisao simples)
    n = len(V)
    seg = [(V[(k + 1) % n][0] - V[k][0], V[(k + 1) % n][1] - V[k][1]) for k in range(n)]
    comps = [math.hypot(dx, dz) for dx, dz in seg]
    dirs = [(dx / c, dz / c) for (dx, dz), c in zip(seg, comps)]
    rumo = [math.atan2(dx, dz) for dx, dz in dirs]
    vira = [math.atan2(math.sin(rumo[k] - rumo[k - 1]), math.cos(rumo[k] - rumo[k - 1])) for k in range(n)]   # + = esquerda
    tg = [bp.RC * math.tan(abs(a) / 2) for a in vira]
    PISTA.clear()
    MARCAS.clear()
    ini = (V[0][0] + dirs[0][0] * tg[0], V[0][1] + dirs[0][1] * tg[0])
    pose = (ini[0], ini[1], rumo[0])
    estado = dict(y=0.0, retas=0)

    def poe(tipo, comp, ang=0.0, esp=False, modelo=None, cor=None):
        nonlocal pose
        y = estado["y"]
        if tipo == "Desce":
            y = 0.0
        PISTA.append(dict(tipo=tipo, cor=cor, esp=esp, comp=comp, ang=ang, y=y, modelo=modelo or tipo,
                          x=pose[0], z=pose[1], giro=pose[2]))
        if ang > 0:
            ex, ez, da = bp.RC * (1 - math.cos(ang)), bp.RC * math.sin(ang), ang
            if esp:
                ex, da = -ex, -da
        else:
            ex, ez, da = 0.0, comp, 0.0
        x, z = mundo(pose, ex, ez)
        pose = (x, z, pose[2] + da)
        if tipo == "Sobe":
            estado["y"] = Y_ALTO
        if tipo == "Desce":
            estado["y"] = 0.0

    for k in range(n):
        sobra = comps[k] - tg[k] - tg[(k + 1) % n]
        for t in enche(sobra, RECEITA[k]):
            if t in ("linha", "largada"):
                MARCAS[t] = len(PISTA)
            elif t == "R":
                cor = CICLO_RETAS[(estado["retas"] // 2) % len(CICLO_RETAS)]
                estado["retas"] += 1
                poe("Reta", bp.L_RETA, modelo="Reta" + ("_" + cor if cor else ""), cor=cor)
            elif isinstance(t, float):
                poe("Reta", t, modelo="Reta_L%04d" % round(t * 100))
            else:
                poe(t, FIXO[t])
        a = vira[(k + 1) % n]
        graus = round(math.degrees(abs(a)))
        assert abs(math.degrees(abs(a)) - graus) < 1e-6 and graus in (45, 90), "so ha curvas de 45 e 90 no kit: %r" % a
        poe("Curva", bp.RC * abs(a), ang=abs(a), esp=a < 0, modelo="Curva%d" % graus)
    erro = math.hypot(pose[0] - ini[0], pose[1] - ini[1])
    assert erro < 1e-6 and abs(pose[2] - rumo[0] - 2 * math.pi) < 1e-6, "o circuito nao fecha: %r" % (pose,)
    assert estado["y"] == 0.0
    return PISTA


def pose_em(i, s, d, giro=0.0):
    """pose do mundo no ponto (s, d) da peca i"""
    p = PISTA[i]
    lx, lz, th = local_sd(p, s, d)
    x, z = mundo((p["x"], p["z"], p["giro"]), lx, lz)
    return x, z, p["giro"] + th + giro


def linha_central(passo=0.5):
    pts = []
    for i, p in enumerate(PISTA):
        n = max(2, int(p["comp"] / passo))
        for k in range(n):
            x, z, _ = pose_em(i, p["comp"] * k / n, 0.0)
            pts.append((x, z))
    return pts


def na_casa(x, z, folga=0.3):
    """o ponto (unidades de pista) cai dentro das paredes da casa?"""
    x, z = x / ESCALA, z / ESCALA
    if bc.CX0 - folga < x < bc.CX1 + folga and -bc.CZ - folga < z < bc.CZ + folga:
        return True
    return bc.CX1 - folga < x < bc.GX1 + folga and bc.GZ0 - folga < z < bc.GZ1 + folga


# ----------------------------------------------------------------- muros de blocos
def pinos():
    """os pinos da faixa do muro, na ordem do circuito, dos dois lados (+1 = esquerda/casa, -1 = direita/fora)"""
    lados = {1: [], -1: []}
    for i, p in enumerate(PISTA):
        tipo = p["tipo"]
        for lado in (1, -1):
            d = lado * (bp.MURO - P / 2)
            if tipo == "Curva":
                d_un = -d if p["esp"] else d                  # d na peca sem espelhar
                n = max(1, round((bp.RC - d_un) * p["ang"] / P))
                cat = "int" if d_un > 0 else "ext"
            else:
                n = max(1, round(p["comp"] / P))
                cat = "reta"
            for k in range(n):
                s = p["comp"] * (k + 0.5) / n
                livre = tipo not in ("Sobe", "Desce")        # a pista da parede tem o corrimao dela
                if tipo == "Loop" and bp.LOOP_ZC - 3.0 < s < bp.LOOP_ZC + 3.0:
                    livre = False            # ali ficam as sapatas do loop
                if tipo == "Ponte" and 3.0 < s < p["comp"] - 3.0:
                    livre = False            # a ponte nao tem faixa de pinos no vao
                x, z, a = pose_em(i, s, d)
                lados[lado].append(dict(x=x, z=z, y=p["y"], giro=a, cat=cat, livre=livre, fim=(k == n - 1)))
    return lados


def muros(rng):
    """blocos empilhados em cima dos pinos: {tipo: [[x, y, z, giro, indice da cor], ...]}
    a fiada de cima usa os blocos com pinos; as de baixo, os "_Liso" (os pinos ficariam escondidos)"""
    out = {}

    def poe(tipo, fila, a, b, y, cor, vira=0.0):
        pa, pb = fila[a], fila[b]
        giro = math.atan2(pb["x"] - pa["x"], pb["z"] - pa["z"]) if a != b else pa["giro"]
        out.setdefault(tipo, []).append([round((pa["x"] + pb["x"]) / 2, 4), round(y + pa["y"], 4), round((pa["z"] + pb["z"]) / 2, 4),
                                         round(giro + vira, 5), cor])

    for lado, fila in pinos().items():
        n = len(fila)
        k0 = next(k for k in range(n) if not fila[k]["livre"])       # comeca num vao para nao cortar um trecho
        fila = fila[k0:] + fila[:k0]
        for fiada in range(ALTURA_MURO):
            y = PH + fiada * BH
            suf = "" if fiada == ALTURA_MURO - 1 else "_Liso"
            usado = [not f["livre"] for f in fila]
            ult = -1
            if fiada == 0:                 # um conector laranja em cada emenda de pecas
                for k in range(n - 1):
                    a, b = fila[k], fila[k + 1]
                    if a["fim"] and not usado[k] and not usado[k + 1] and a["cat"] != "int" and b["cat"] != "int":
                        poe("Conector_Liso", fila, k, k + 1, y, CORES_MURO.index("Laranja"), math.pi / 2)
                        usado[k] = usado[k + 1] = True
            k = 0
            comeco = True
            while k < n:
                if usado[k]:
                    k += 1
                    comeco = True
                    continue
                cat = fila[k]["cat"]
                maximo = {"reta": 4, "ext": 2, "int": 1}[cat]
                if fiada % 2 == 1 and comeco and cat == "ext":
                    maximo = 1             # desencontra as juntas da fiada de cima
                tam = 1
                for t in (4, 2):
                    if t <= maximo and k + t <= n and all(not usado[j] and fila[j]["cat"] == cat for j in range(k, k + t)):
                        tam = t
                        break
                cor = rng.randrange(len(CORES_MURO))
                while cor == ult:
                    cor = rng.randrange(len(CORES_MURO))
                ult = cor
                tipo = "Redondo" if cat == "int" else {4: "1x4", 2: "1x2", 1: "1x1"}[tam]
                poe(tipo + suf, fila, k, k + tam - 1, y, cor)
                for j in range(k, k + tam):
                    usado[j] = True
                k += tam
                comeco = False
    return out


# ----------------------------------------------------------------- acessorios (unidades de pista)
def acessorios():
    """[nome, x, z, giro, espelhado] -- tudo fora do caminho do carro (e fora das paredes da casa)"""
    A = []

    def poe(nome, i, s, d, giro=0.0, esp=False):
        x, z, g = pose_em(i, s, d, giro)
        if not na_casa(x, z):
            A.append([nome, round(x, 4), round(z, 4), round(g, 4), esp])

    solto = lambda nome, x, z, giro=0.0: A.append([nome, round(x * ESCALA, 3), round(z * ESCALA, 3), giro, False])
    # largada: portico em frente a porta da casa e bandeiras
    li = MARCAS["linha"]
    poe("Portico", li, LINHA_S, 0.0)
    for s in (LINHA_S - 2.2, LINHA_S + 2.2):
        for d in (5.5, -5.5):
            poe("Bandeira", li, s, d, math.pi / 2 if d > 0 else -math.pi / 2)
    fi = math.atan2(4.0, 4.45)
    for i, p in enumerate(PISTA):
        tipo = p["tipo"]
        if p["y"] > 0 or tipo in ("Sobe", "Desce"):
            continue
        fora = 1.0 if p["esp"] else -1.0     # lado de fora da curva (d)
        if tipo == "Loop":                   # funil de cavaletes: o loop entra pela esquerda da pista
            for t in (0.2, 0.72):
                poe("Cavalete", i, 0.2 + 4.0 * t, -4.55 + 4.45 * t, -fi)
            poe("Cone", i, 4.95, -0.5)
            poe("Cone", i, 5.75, -0.55)
        if tipo == "Curva" and p["ang"] > 1.5:
            # placa de seta antes da curva, do lado de fora (espelhada quando a curva e para a esquerda)
            poe("Placa_Direcional", i, 2.2, fora * 6.2, math.pi, not p["esp"])
            for th in (0.5, 0.78, 1.06):
                poe("Pneus", i, bp.RC * th, fora * 6.3, 0.4 * th)
        if tipo == "Curva" and p["ang"] < 1.5:
            poe("Pneus", i, bp.RC * math.pi / 8, fora * 6.3, 0.3)
        if tipo == "Rampa":
            for d in (5.9, -5.9):
                poe("Barreira", i, 0.9, d)
                poe("Cone", i, 2.6, d)
        if tipo == "Ponte":
            for d in (5.8, -5.8):
                poe("Cone", i, 1.2, d)
                poe("Cone", i, bp.L_PONTE - 1.2, d)
    # brinquedos largados no gramado, no canto da frente: cavalete, cones e a placa de PARE
    solto("Cavalete", -7.6, 7.7, 0.5)
    solto("Cone", -8.1, 7.3)
    solto("Cone", -7.0, 7.95)
    solto("Placa_Pare", -6.5, 7.55, 2.6)
    solto("Barreira", -8.5, 7.9, 0.9)
    return A


def pilares():
    """[modelo, x, y, z, giro] -- os pilares de blocos que seguram a pista elevada dentro do quarto"""
    E = []
    for i, p in enumerate(PISTA):
        if p["y"] <= 0 or p["tipo"] not in ("Reta", "Curva"):
            continue
        n = max(1, round(p["comp"] / 9.6))
        for k in range(n):
            x, z, g = pose_em(i, p["comp"] * (k + 0.5) / n, 0.0)
            E.append(["Pilar", round(x, 4), round(PISO, 4), round(z, 4), round(g, 4)])
    return E


def obstaculos():
    """[nome, x, z, giro, y] -- brinquedos soltos EM CIMA da pista, que o carro derruba ao bater.
    Ficam nas duplas de retas lisas (nunca no pouso de uma rampa nem na entrada de um loop)."""
    O = []
    n = len(PISTA)

    def poe(nome, i, s, d, giro=0.0):
        x, z, g = pose_em(i, s, d, giro)
        O.append([nome, round(x, 4), round(z, 4), round(g, 4), round(PISTA[i]["y"] + NIVEL, 4)])

    lisa = lambda i: PISTA[i % n]["tipo"] == "Reta" and PISTA[i % n]["cor"] is None and abs(PISTA[i % n]["comp"] - bp.L_RETA) < 1e-6
    perto = {MARCAS["linha"], MARCAS["largada"]}
    k = 0
    for i in range(n):
        if not (lisa(i) and lisa(i + 1)) or lisa(i - 1):
            continue
        if PISTA[i - 1]["tipo"] in ("Rampa", "Desce", "Sobe") or PISTA[(i + 2) % n]["tipo"] in ("Loop", "Sobe", "Desce"):
            continue
        j = (i + 1) % n
        if i in perto or j in perto:
            continue
        if k % 3 == 0:                       # ziguezague de cones
            for q, s, d in ((i, 1.8, 2.0), (i, 5.4, -2.0), (j, 1.8, 2.0), (j, 5.4, -2.0)):
                poe("Cone", q, s, d)
        elif k % 3 == 1:                     # duas pilhas de pneus apertando a passagem
            poe("Pneus", i, 3.6, 2.9)
            poe("Pneus", j, 3.6, -2.9)
            poe("Cone", i, 6.6, 0.4)
        else:                                # barreira de blocos fechando um lado, com cones avisando
            poe("Barreira", j, 2.4, -2.6, math.pi / 2)
            poe("Cone", i, 4.6, -3.2)
            poe("Cone", i, 6.8, -1.9)
        k += 1
    return O


# ----------------------------------------------------------------- jardim e cerca (metros da casa)
def cerca_ret():
    cx, cz, hx, hz, r = LOTE
    return cx - hx + CERCA_REC, cx + hx - CERCA_REC, cz - hz + CERCA_REC, cz + hz - CERCA_REC


def livre_no_gramado(x, z, linha, folga):
    """o ponto esta no gramado? (longe da pista, fora da casa e do caminho, dentro da cerca)"""
    if na_casa(x * ESCALA, z * ESCALA, 0.35):
        return False
    if -2.2 < x < 0.4 and bc.CZ < z < 13.6:                 # o caminho de lajes
        return False
    if (x - 0.9) ** 2 + (z - 10.8) ** 2 < 0.7 ** 2:         # a caixa de correio
        return False
    x0, x1, z0, z1 = cerca_ret()
    if not (x0 + 0.35 < x < x1 - 0.35 and z0 + 0.35 < z < z1 - 0.35):
        return False
    return min((x - px) ** 2 + (z - pz) ** 2 for px, pz in linha) > folga * folga


def jardim(rng):
    """poucas cercas-vivas, flores e tufos de grama em tamanho real: {nome: [[x, z, giro, escala], ...]}"""
    linha = [(x / ESCALA, z / ESCALA) for x, z in linha_central(1.2)]
    cx, cz, hx, hz, r = LOTE
    out = {"Arbusto_Folhas": [], "Arbusto_Folhao": [], "Arbusto_Capim": [], "Arbusto_Recorte": [], "Flor": [], "Tufo_Grama": []}
    ocupado = []

    def sorteia(folga, afasta):
        for _ in range(400):
            x, z = cx + rng.uniform(-hx, hx), cz + rng.uniform(-hz, hz)
            if livre_no_gramado(x, z, linha, folga) and all((x - a) ** 2 + (z - b) ** 2 > (afasta + c) ** 2 for a, b, c in ocupado):
                return x, z
        return None

    nomes = list(out)[:4]
    for k in range(5):                      # so algumas cercas-vivas, la perto da cerca
        p = sorteia(4.0, 4.0)
        if p:
            ocupado.append((p[0], p[1], 1.5))
            out[nomes[k % 4]].append([round(p[0], 3), round(p[1], 3), round(rng.choice((0.0, math.pi / 2)) + rng.uniform(-0.2, 0.2), 3),
                                      round(rng.uniform(0.85, 1.2), 3)])
    for _ in range(26):                     # flores em canteirinhos de 3 a 5
        p = sorteia(1.0, 0.7)
        if not p:
            continue
        ocupado.append((p[0], p[1], 0.5))
        for _ in range(rng.randrange(3, 6)):
            x, z = p[0] + rng.uniform(-0.45, 0.45), p[1] + rng.uniform(-0.45, 0.45)
            out["Flor"].append([round(x, 3), round(z, 3), round(rng.uniform(0, 6.28), 3), round(rng.uniform(0.9, 1.5), 3)])
    for _ in range(300):
        p = sorteia(0.75, 0.0)
        if p:
            out["Tufo_Grama"].append([round(p[0], 3), round(p[1], 3), round(rng.uniform(0, 6.28), 3), round(rng.uniform(0.7, 1.5), 3)])
    return out


def cerca():
    """cerca de ripas em volta do terreno, com o portao aberto na frente:
    modulos = [[x, z, giro, estica]] (cada um vai de um mourao ate o proximo), postes = [[x, z, giro]] (os do portao)"""
    x0, x1, z0, z1 = cerca_ret()
    gx, gm = PORTAO
    trechos = [((x0, z1), (gx - gm, z1)), ((gx + gm, z1), (x1, z1)), ((x1, z1), (x1, z0)), ((x1, z0), (x0, z0)), ((x0, z0), (x0, z1))]
    mod, postes = [], [[gx - gm, z1, 0.0], [gx + gm, z1, 0.0]]
    for (ax, az), (bx, bz) in trechos:
        comp = math.hypot(bx - ax, bz - az)
        dx, dz = (bx - ax) / comp, (bz - az) / comp
        n = max(1, round(comp / bc.CERCA_L))
        passo = comp / n
        giro = math.atan2(-dz, dx)
        for k in range(n):
            mod.append([round(ax + dx * passo * k, 4), round(az + dz * passo * k, 4), round(giro, 5), round(passo / bc.CERCA_L, 5)])
    return dict(modulos=mod, postes=postes)


# ----------------------------------------------------------------- gramado (a ilha, metros da casa)
def gramado(M, ilha, faixa=1.2):
    """ilha de grama com listras de cortador, beirada escura e barranco de terra"""
    cx, cz, hx, hz, r = ilha
    g = [mat("MAT_Gramado", "#5DB446", rug=0.9), mat("MAT_Gramado_Claro", "#6CC452", rug=0.9)]
    beira = [mat("MAT_Gramado_Borda", "#3F8F35", rug=0.9), mat("MAT_Terra", "#8A5A3A", rug=0.95),
             mat("MAT_Terra_Escura", "#6E452C", rug=0.95)]

    def meia(z):
        a = abs(z) - (hz - r)
        return hx if a <= 0 else hx - r + math.sqrt(max(0.0, r * r - a * a))

    n = round(2 * hz / faixa)
    esq, dire = [], []
    for i in range(n):
        vs, fs = [], []
        for k in range(7):
            z = -hz + 2 * hz * (i + k / 6) / n
            m = meia(z)
            vs += [(cx - m, 0.0, cz + z), (cx + m, 0.0, cz + z)]
            if k < 6 or i == n - 1:
                esq.append((cx - m, cz + z))
                dire.append((cx + m, cz + z))
        for k in range(6):
            a = 2 * k
            fs.append((a, a + 2, a + 3, a + 1))
        M.cru(vs, fs, g[i % 2], normal=(0.0, 1.0, 0.0))
    # beirada: desce da grama para a terra, afinando para baixo
    volta = dire + esq[::-1]
    bm = bmesh.new()
    niveis = [(0.0, 0.0), (0.1, -0.15), (0.1, -0.35), (-0.2, -0.5), (-0.8, -1.5), (-2.6, -2.3)]
    aneis = []
    for fora, y in niveis:
        anel = []
        for x, z in volta:
            v = Vector((x - cx, z - cz))
            v = v * (1 + fora / max(1e-6, v.length))
            anel.append(bm.verts.new((cx + v.x, y, cz + v.y)))
        aneis.append(anel)
    for a, (r0, r1) in enumerate(zip(aneis, aneis[1:])):
        for k in range(len(volta)):
            j = (k + 1) % len(volta)
            bm.faces.new([r0[k], r0[j], r1[j], r1[k]]).material_index = 0 if a < 2 else (1 if a < 4 else 2)
    bm.faces.new(aneis[-1]).material_index = 2
    M.junta(bm, beira)



# ----------------------------------------------------------------- dados para o jogo
def dados():
    tracado()
    K = ESCALA
    rng = random.Random(21)
    bx, by, bz = bc.BOCA_CHAMINE
    r5 = lambda v: round(v, 5)
    return dict(
        escala=K,
        medidas=dict(P=P, BH=BH, PH=PH, NIVEL=NIVEL, RC=bp.RC, ASF=bp.ASF, ZEB=bp.ZEB, MURO=bp.MURO,
                     L_RAMPA=bp.L_RAMPA, H_RAMPA=bp.H_RAMPA, L_PONTE=bp.L_PONTE, H_PONTE=bp.H_PONTE,
                     L_LOOP=bp.L_LOOP, R_LOOP=bp.R_LOOP, LOOP_ZC=bp.LOOP_ZC, LOOP_X=bp.LOOP_X,
                     Y_ALTO=Y_ALTO, R1_PAR=bp.R1_PAR, R2_PAR=bp.R2_PAR, L_PAREDE=bp.L_PAREDE, S_PAREDE=r5(bp.s_parede(Y_ALTO))),
        # pista, muros e acessorios: unidades de pista (as do carro)
        pecas=[dict(tipo=p["tipo"], modelo=p["modelo"], cor=p["cor"], esp=p["esp"], x=r5(p["x"]), z=r5(p["z"]), y=r5(p["y"]),
                    giro=round(p["giro"], 6), comp=r5(p["comp"]), ang=round(p["ang"], 6)) for p in PISTA],
        cores=[HEX[c] for c in CORES_MURO],
        muros=muros(rng),
        acessorios=acessorios(),
        extras=pilares(),
        obstaculos=obstaculos(),
        largada=[round(v, 4) for v in pose_em(MARCAS["largada"], LARGADA_S, 0.0)],
        linha=dict(peca=MARCAS["linha"], s=LINHA_S),
        # casa, gramado, jardim e cerca: metros da casa (o jogo multiplica tudo por "escala")
        casa=dict(
            jardim=jardim(rng),
            cerca=cerca(),
            ilha=dict(cx=LOTE[0], cz=LOTE[1], hx=LOTE[2], hz=LOTE[3], r=LOTE[4]),
            chamine=[round(bx, 3), round(by, 3), round(bz, 3)],
            quarto=dict(x0=bc.QX0, x1=bc.QX1, z0=bc.QZ0, z1=bc.QZ1, y0=bc.QY0, y1=bc.QY1,
                        lampada=[round(v, 3) for v in bc.LAMPADA], abajur=[round(v, 3) for v in bc.ABAJUR],
                        lanterna=[-4.59, round(bc.QY0 + 0.67, 3), round(bc.QZ0 + 0.21, 3)],
                        # vaos das janelas: [eixo da parede, onde ela fica, de, ate, altura de baixo, altura de cima]
                        janelas=[["z", bc.CZ] + [round(v, 3) for v in bc.furo_janela(*bc.JAN_FRENTE)],
                                 ["x", bc.CX0] + [round(v, 3) for v in bc.furo_janela(*bc.JAN_LADO)]]),
        ),
    )


# ----------------------------------------------------------------- montagem no Blender
def sob_medida(D):
    """faz as pecas que so este circuito usa: retas de sobra, a subida e a descida da parede e o pilar"""
    mt = bp.mats_pista()
    feitas = set()
    for p in D["pecas"]:
        nome = p["modelo"]
        if nome in feitas or bpy.data.objects.get("SM_Pista_" + nome) is not None and not nome.startswith(("Reta_L", "Sobe", "Desce")):
            continue
        feitas.add(nome)
        if nome.startswith("Reta_L"):
            bp.sob_medida(nome, lambda M, L=p["comp"]: bp.pista_plana(M, bp.reto(L), mt))
        elif nome in ("Sobe", "Desce"):
            bp.sob_medida(nome, lambda M, d=(nome == "Desce"): bp.peca_parede(M, mt, Y_ALTO, d))
        else:
            raise RuntimeError("falta o modelo da peca " + nome)
    bp.sob_medida("Pilar", lambda M: bp.peca_pilar(M, Y_ALTO - PISO))
    return sorted(feitas)


def monta(D):
    c = col("COL_Circuito")
    limpa(c)
    tirar = [m for m in bpy.data.meshes if m.name.startswith("SM_Gramado") and m.users == 0]
    for m in tirar:
        bpy.data.meshes.remove(m)
    ob = bpy.data.objects
    K = D["escala"]

    def copia(origem, nome, x, y, z, giro, esc=1.0, esp=False, material=None, estica=1.0):
        src = ob.get(origem)
        if src is None:
            raise RuntimeError("falta o modelo " + origem + " (rode os outros build_ antes)")
        o = bpy.data.objects.new(nome, src.data)
        c.objects.link(o)
        o.location = (x, -z, y)
        o.rotation_euler = (0.0, 0.0, giro)
        o.scale = ((-esc if esp else esc) * estica, esc, esc)
        if material is not None:
            o.material_slots[0].link = "OBJECT"
            o.material_slots[0].material = material
        return o

    # brinquedos: tudo dividido por ESCALA
    mini = lambda origem, nome, x, y, z, giro, **kw: copia(origem, nome, x / K, y / K, z / K, giro, esc=1.0 / K, **kw)
    for i, p in enumerate(D["pecas"]):
        mini("SM_Pista_" + p["modelo"], "Pista_%02d_%s" % (i, p["tipo"]), p["x"], p["y"], p["z"], p["giro"], esp=p["esp"])
    cores = [plastico(n) for n in CORES_MURO]
    for tipo, lista in D["muros"].items():
        for k, (x, y, z, giro, cor) in enumerate(lista):
            mini("SM_Muro_" + tipo, "Muro_%s_%04d" % (tipo, k), x, y, z, giro, material=cores[cor])
    for k, (nome, x, z, giro, esp) in enumerate(D["acessorios"]):
        mini("SM_" + nome, "Acc_%s_%02d" % (nome, k), x, 0.0, z, giro, esp=esp)
    for k, (nome, x, y, z, giro) in enumerate(D["extras"]):
        mini("SM_Pista_" + nome, "Extra_%s_%02d" % (nome, k), x, y, z, giro)
    for k, (nome, x, z, giro, y) in enumerate(D["obstaculos"]):
        mini("SM_" + nome, "Obst_%s_%02d" % (nome, k), x, y, z, giro)
    # jardim e cerca em tamanho real
    for nome, lista in D["casa"]["jardim"].items():
        for k, (x, z, giro, esc) in enumerate(lista):
            copia("SM_" + nome, "Jardim_%s_%03d" % (nome, k), x, 0.0, z, giro, esc=esc)
    for k, (x, z, giro, estica) in enumerate(D["casa"]["cerca"]["modulos"]):
        copia("SM_Cerca", "Cerca_%03d" % k, x, 0.0, z, giro, estica=estica)
    for k, (x, z, giro) in enumerate(D["casa"]["cerca"]["postes"]):
        copia("SM_Cerca_Poste", "Cerca_Poste_%d" % k, x, 0.0, z, giro)
    M = Malha()
    gramado(M, LOTE)
    M.objeto("SM_Gramado", c, vivo=50.0)
    return c


def build():
    D = dados()
    feitas = sob_medida(D)
    monta(D)
    os.makedirs(SAIDA, exist_ok=True)
    arq = os.path.join(SAIDA, "circuito.json")
    with open(arq, "w", encoding="utf-8") as f:
        json.dump(D, f, ensure_ascii=False, separators=(",", ":"))
    comp = sum(p["comp"] for p in D["pecas"])
    print("CIRCUITO", len(D["pecas"]), "pecas,", round(comp, 1), "un de pista; sob medida:", feitas, ";",
          {k: len(v) for k, v in D["muros"].items()}, "blocos;", len(D["acessorios"]), "acessorios;", len(D["extras"]), "pilares;",
          len(D["obstaculos"]), "obstaculos;", {k: len(v) for k, v in D["casa"]["jardim"].items()}, ";",
          len(D["casa"]["cerca"]["modulos"]), "modulos de cerca ->", arq, os.path.getsize(arq), "bytes")
    return D


if __name__ == "__main__":
    build()
