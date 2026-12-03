# -*- coding: utf-8 -*-
"""
Circuito oficial: uma pista de BRINQUEDO que da a volta completa na casa, em cima do gramado.

A casa e o jardim estao em tamanho real (metros). A pista, os blocos, os acessorios e o carrinho sao
brinquedos: ESCALA vezes menores. Para o jogo nao mudar a fisica do carro, o arquivo do circuito fica
nas "unidades de pista" (as mesmas do carro) e a casa entra no jogo multiplicada por ESCALA.
No Blender e o contrario: a casa fica em metros e cada peca da pista entra dividida por ESCALA.

Daqui saem duas coisas a partir do MESMO tracado:
  - a montagem no Blender (colecao COL_Circuito), com copias ligadas das pecas do kit;
  - assets/pista/circuito.json, que o jogo le para montar a pista e fazer a fisica.

Coords do jogo: x = esquerda de quem anda para +z, y = cima. giro = rotation.y do three.js.
O carro anda com a casa sempre a esquerda; as chicanes usam a curva de 45 espelhada (vira a direita).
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

ESCALA = 6.0                         # quantas vezes a pista de brinquedo e menor que a casa
CENTRO = (0.5, 3.0)                  # meio do circuito, em metros da casa (a casa fica na origem)
ALTURA_MURO = 2                      # fiadas de blocos
MARGEM_ILHA = 4.0                    # gramado alem da pista (metros da casa)
RAIO_ILHA = 6.0
LINHA = (1, 1.35)                    # a linha de chegada (e o portico): peca e s, bem em frente a porta da casa
LARGADA_S = 3.0                      # onde o carro nasce, na peca 0


def _seq():
    """(peca, cor, espelhada) na ordem da volta; comeca na reta de largada, em frente a porta da casa"""
    R = lambda cor=None, n=1: [("Reta", cor, False)] * n
    E45, D45 = ("Curva45", None, False), ("Curva45", None, True)
    C90 = ("Curva90", None, False)
    rampa, ponte, loop = ("Rampa", None, False), ("Ponte", None, False), ("Loop", None, False)
    s = []
    # frente (segunda metade): largada, chicane de volta, rampa e retao
    s += R("Azul") + R("Laranja") + R("Azul") + [E45, D45]
    s += R("Laranja") + [rampa] + R("Verde", 2) + R("Laranja", 3)
    s += [E45] + R("Roxo") + [E45]                                   # canto chanfrado
    # lado direito da casa: ponte, rampa e loop
    s += R(None, 2) + [ponte] + R("Amarelo", 2) + [rampa] + R("Azul", 2) + R() + [loop] + R("Roxo", 2) + R(None, 2)
    s += [C90]
    # fundos: ponte, chicane para fora e de volta, rampa
    s += R("Verde", 2) + [ponte] + R(None, 2) + [D45, E45] + R("Amarelo", 3) + [E45, D45]
    s += R(None, 2) + [rampa] + R("Roxo", 2) + R(None, 2)
    s += [E45] + R("Verde") + [E45]                                  # canto chanfrado
    # lado esquerdo da casa: rampa, ponte e loop
    s += R(None, 2) + [rampa] + R("Azul", 2) + R(None, 2) + [ponte] + R("Verde", 2) + [loop] + R("Amarelo", 2) + R()
    s += [C90]
    # frente (primeira metade): loop e a chicane que leva para a largada
    s += R("Laranja", 2) + [loop] + R("Amarelo", 2) + [D45, E45]
    return s


SEQ = _seq()
COMP = {"Reta": bp.L_RETA, "Rampa": bp.L_RAMPA, "Ponte": bp.L_PONTE, "Loop": bp.L_LOOP}
ANG = {"Curva90": math.pi / 2, "Curva45": math.pi / 4}
CORES_MURO = ["Vermelho", "Laranja", "Amarelo", "Verde", "Azul", "Azul_Claro", "Roxo", "Rosa", "Branco"]


# ----------------------------------------------------------------- tracado (unidades de pista)
def mundo(pose, lx, lz):
    """ponto local da peca (lx = esquerda, lz = frente) -> (x, z) do mundo"""
    x, z, a = pose
    return x + lx * math.cos(a) + lz * math.sin(a), z - lx * math.sin(a) + lz * math.cos(a)


def local_sd(tipo, s, d, esp=False):
    """(s ao longo do meio da pista, d para a esquerda de quem anda) -> ponto local e giro local"""
    if tipo in ANG:
        if esp:
            d = -d
        th = s / bp.RC
        r = bp.RC - d
        lx, lz = bp.RC - r * math.cos(th), r * math.sin(th)
        return (-lx, lz, -th) if esp else (lx, lz, th)
    return d, s, 0.0


def comp_peca(tipo):
    return bp.RC * ANG[tipo] if tipo in ANG else COMP[tipo]


def tracado():
    """poses de entrada de cada peca, ja com o circuito centrado em CENTRO (x ESCALA)"""
    pose, poses = (0.0, 0.0, math.pi / 2), []
    for tipo, _, esp in SEQ:
        poses.append(pose)
        ex, ez, da = bp.SAIDA[tipo]
        if esp:
            ex, da = -ex, -da
        x, z = mundo(pose, ex, ez)
        pose = (x, z, pose[2] + da)
    erro = math.hypot(pose[0], pose[1])
    assert erro < 1e-6 and abs(pose[2] - math.pi / 2 - 2 * math.pi) < 1e-6, "o circuito nao fecha: %r" % (pose,)
    pts = []
    for (tipo, _, esp), p in zip(SEQ, poses):
        L = comp_peca(tipo)
        for k in range(25):
            lx, lz, _ = local_sd(tipo, L * k / 24, 0.0, esp)
            pts.append(mundo(p, lx, lz))
    xs, zs = [q[0] for q in pts], [q[1] for q in pts]
    dx = CENTRO[0] * ESCALA - (min(xs) + max(xs)) / 2
    dz = CENTRO[1] * ESCALA - (min(zs) + max(zs)) / 2
    poses = [(x + dx, z + dz, a) for x, z, a in poses]
    meia = ((max(xs) - min(xs)) / 2, (max(zs) - min(zs)) / 2)
    return poses, meia


def pose_em(poses, i, s, d, giro=0.0):
    """pose do mundo no ponto (s, d) da peca i"""
    tipo, _, esp = SEQ[i]
    lx, lz, th = local_sd(tipo, s, d, esp)
    x, z = mundo(poses[i], lx, lz)
    return x, z, poses[i][2] + th + giro


def linha_central(poses, passo=0.5):
    pts = []
    for i, (tipo, _, _) in enumerate(SEQ):
        L = comp_peca(tipo)
        n = max(2, int(L / passo))
        for k in range(n):
            x, z, _ = pose_em(poses, i, L * k / n, 0.0)
            pts.append((x, z))
    return pts


# ----------------------------------------------------------------- muros de blocos
def pinos(poses):
    """os pinos da faixa do muro, na ordem do circuito, dos dois lados (+1 = esquerda/casa, -1 = direita/fora)"""
    lados = {1: [], -1: []}
    for i, (tipo, _, esp) in enumerate(SEQ):
        for lado in (1, -1):
            d = lado * (bp.MURO - P / 2)
            if tipo in ANG:
                d_un = -d if esp else d                       # d na peca sem espelhar
                n = max(1, round((bp.RC - d_un) * ANG[tipo] / P))
                ss = [bp.RC * ANG[tipo] * (k + 0.5) / n for k in range(n)]
                cat = "int" if d_un > 0 else "ext"
            else:
                n = round(COMP[tipo] / P)
                ss = [COMP[tipo] * (k + 0.5) / n for k in range(n)]
                cat = "reta"
            for k, s in enumerate(ss):
                livre = True
                if tipo == "Loop" and bp.LOOP_ZC - 3.0 < s < bp.LOOP_ZC + 3.0:
                    livre = False            # ali ficam as sapatas do loop
                if tipo == "Ponte" and 3.0 < s < COMP[tipo] - 3.0:
                    livre = False            # a ponte nao tem faixa de pinos no vao
                x, z, a = pose_em(poses, i, s, d)
                lados[lado].append(dict(x=x, z=z, giro=a, cat=cat, livre=livre, fim=(k == n - 1)))
    return lados


def muros(poses, rng):
    """blocos empilhados em cima dos pinos: {tipo: [[x, y, z, giro, indice da cor], ...]}
    a fiada de cima usa os blocos com pinos; as de baixo, os "_Liso" (os pinos ficariam escondidos)"""
    out = {}

    def poe(tipo, fila, a, b, y, cor, vira=0.0):
        pa, pb = fila[a], fila[b]
        giro = math.atan2(pb["x"] - pa["x"], pb["z"] - pa["z"]) if a != b else pa["giro"]
        out.setdefault(tipo, []).append([round((pa["x"] + pb["x"]) / 2, 4), round(y, 4), round((pa["z"] + pb["z"]) / 2, 4),
                                         round(giro + vira, 5), cor])

    for lado, fila in pinos(poses).items():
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
def acessorios(poses):
    """[nome, x, z, giro, espelhado] -- tudo fora do caminho do carro"""
    A = []
    poe = lambda nome, i, s, d, giro=0.0, esp=False: A.append([nome, *[round(v, 4) for v in pose_em(poses, i, s, d, giro)], esp])
    solto = lambda nome, x, z, giro=0.0: A.append([nome, round(x * ESCALA, 3), round(z * ESCALA, 3), giro, False])
    # largada: portico em frente a porta da casa e bandeiras
    li, ls = LINHA
    poe("Portico", li, ls, 0.0)
    for s in (ls - 2.2, ls + 2.2):
        for d in (5.5, -5.5):
            poe("Bandeira", li, s, d, math.pi / 2 if d > 0 else -math.pi / 2)
    fi = math.atan2(4.0, 4.45)
    for i, (tipo, _, esp) in enumerate(SEQ):
        fora = 1.0 if esp else -1.0          # lado de fora da curva (d)
        if tipo == "Loop":                   # funil de cavaletes: o loop entra pela esquerda da pista
            for t in (0.2, 0.72):
                poe("Cavalete", i, 0.2 + 4.0 * t, -4.55 + 4.45 * t, -fi)
            poe("Cone", i, 4.95, -0.5)
            poe("Cone", i, 5.75, -0.55)
        if tipo in ANG and SEQ[i - 1][0] not in ANG:
            # placa de seta antes da curva, do lado de fora (espelhada quando a curva e para a esquerda)
            poe("Placa_Direcional", i, 2.2, fora * 6.2, math.pi, not esp)
        if tipo == "Curva90":
            for th in (0.5, 0.78, 1.06):
                poe("Pneus", i, bp.RC * th, -6.3, 0.4 * th)
        if tipo == "Curva45":
            poe("Pneus", i, bp.RC * math.pi / 8, fora * 6.3, 0.3)
        if tipo == "Rampa":
            for d in (5.9, -5.9):
                poe("Barreira", i, 0.9, d)
                poe("Cone", i, 2.6, d)
        if tipo == "Ponte":
            for d in (5.8, -5.8):
                poe("Cone", i, 1.2, d)
                poe("Cone", i, bp.L_PONTE - 1.2, d)
    # brinquedos largados no fim do caminho da casa: cavalete fechando a passagem, cones e a placa de PARE
    solto("Cavalete", -0.9, 13.55)
    solto("Cone", -1.75, 13.25)
    solto("Cone", -0.05, 13.25)
    solto("Placa_Pare", 0.55, 13.1, math.pi)
    solto("Barreira", 1.55, 13.6, 0.5)
    return A


def obstaculos(poses):
    """[nome, x, z, giro] -- brinquedos soltos EM CIMA da pista, que o carro derruba ao bater.
    Ficam nas duplas de retas lisas (nunca no pouso de uma rampa nem na entrada de um loop)."""
    O = []
    poe = lambda nome, i, s, d, giro=0.0: O.append([nome, *[round(v, 4) for v in pose_em(poses, i, s, d, giro)]])
    n = len(SEQ)
    lisa = lambda i: SEQ[i % n][0] == "Reta" and SEQ[i % n][1] is None
    k = 0
    for i in range(n):
        if not (lisa(i) and lisa(i + 1)) or lisa(i - 1):
            continue
        if SEQ[i - 1][0] == "Rampa" or SEQ[(i + 2) % n][0] == "Loop":
            continue
        j = (i + 1) % n
        if k % 3 == 0:                       # ziguezague de cones
            for p, s, d in ((i, 1.8, 1.7), (i, 5.4, -1.7), (j, 1.8, 1.7), (j, 5.4, -1.7)):
                poe("Cone", p, s, d)
        elif k % 3 == 1:                     # duas pilhas de pneus apertando a passagem
            poe("Pneus", i, 3.6, 2.7)
            poe("Pneus", j, 3.6, -2.7)
            poe("Cone", i, 6.6, 1.2)
        else:                                # barreira de blocos fechando meia pista, com cones avisando
            poe("Barreira", j, 2.4, -2.3, math.pi / 2)
            poe("Cone", i, 4.6, -3.2)
            poe("Cone", i, 6.8, -1.5)
        k += 1
    return O


# ----------------------------------------------------------------- jardim (metros da casa)
def livre_no_gramado(x, z, linha, ilha, folga):
    """o ponto esta no gramado? (longe da pista, fora da casa e do caminho, dentro da ilha)"""
    if -10.7 < x < 11.7 and -6.9 < z < 7.3:
        return False
    if -2.7 < x < 2.4 and 7.0 < z < 14.4:
        return False
    cx, cz, hx, hz, r = ilha
    ax, az = abs(x - cx), abs(z - cz)
    if ax > hx - 0.5 or az > hz - 0.5:
        return False
    if ax > hx - r and az > hz - r and math.hypot(ax - (hx - r), az - (hz - r)) > r - 0.5:
        return False
    return min((x - px) ** 2 + (z - pz) ** 2 for px, pz in linha) > folga * folga


def jardim(poses, ilha, rng):
    """cercas-vivas, flores e tufos de grama em tamanho real espalhados no gramado: {nome: [[x, z, giro, escala], ...]}"""
    linha = [(x / ESCALA, z / ESCALA) for x, z in linha_central(poses, 1.2)]
    cx, cz, hx, hz, r = ilha
    out = {"Arbusto_Folhas": [], "Arbusto_Folhao": [], "Arbusto_Capim": [], "Arbusto_Recorte": [], "Flor": [], "Tufo_Grama": []}
    ocupado = []

    def sorteia(folga, afasta):
        for _ in range(400):
            x, z = cx + rng.uniform(-hx, hx), cz + rng.uniform(-hz, hz)
            if livre_no_gramado(x, z, linha, ilha, folga) and all((x - a) ** 2 + (z - b) ** 2 > (afasta + c) ** 2 for a, b, c in ocupado):
                return x, z
        return None

    nomes = list(out)[:4]
    for k in range(20):                     # cercas-vivas: gigantes perto dos carrinhos
        p = sorteia(2.5, 1.5)
        if p:
            ocupado.append((p[0], p[1], 1.5))
            out[nomes[k % 4]].append([round(p[0], 3), round(p[1], 3), round(rng.choice((0.0, math.pi / 2)) + rng.uniform(-0.2, 0.2), 3),
                                      round(rng.uniform(0.85, 1.2), 3)])
    for _ in range(34):                     # flores em canteirinhos de 3 a 5
        p = sorteia(1.6, 0.7)
        if not p:
            continue
        ocupado.append((p[0], p[1], 0.5))
        for _ in range(rng.randrange(3, 6)):
            x, z = p[0] + rng.uniform(-0.45, 0.45), p[1] + rng.uniform(-0.45, 0.45)
            out["Flor"].append([round(x, 3), round(z, 3), round(rng.uniform(0, 6.28), 3), round(rng.uniform(0.9, 1.5), 3)])
    for _ in range(460):
        p = sorteia(1.3, 0.0)
        if p:
            out["Tufo_Grama"].append([round(p[0], 3), round(p[1], 3), round(rng.uniform(0, 6.28), 3), round(rng.uniform(0.7, 1.5), 3)])
    return out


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
    poses, meia = tracado()
    K = ESCALA
    ilha = (CENTRO[0], CENTRO[1], (meia[0] + bp.MURO) / K + MARGEM_ILHA, (meia[1] + bp.MURO) / K + MARGEM_ILHA, RAIO_ILHA)
    rng = random.Random(21)
    bx, by, bz = bc.BOCA_CHAMINE
    return dict(
        escala=K,
        medidas=dict(P=P, BH=BH, PH=PH, NIVEL=NIVEL, RC=bp.RC, ASF=bp.ASF, ZEB=bp.ZEB, MURO=bp.MURO,
                     L_RAMPA=bp.L_RAMPA, H_RAMPA=bp.H_RAMPA, L_PONTE=bp.L_PONTE, H_PONTE=bp.H_PONTE,
                     L_LOOP=bp.L_LOOP, R_LOOP=bp.R_LOOP, LOOP_ZC=bp.LOOP_ZC, LOOP_X=bp.LOOP_X),
        # pista, muros e acessorios: unidades de pista (as do carro)
        pecas=[dict(tipo=t, cor=c, esp=e, x=round(p[0], 5), z=round(p[1], 5), giro=round(p[2], 6), comp=round(comp_peca(t), 5),
                    ang=round(ANG.get(t, 0.0), 6)) for (t, c, e), p in zip(SEQ, poses)],
        cores=[HEX[c] for c in CORES_MURO],
        muros=muros(poses, rng),
        acessorios=acessorios(poses),
        obstaculos=obstaculos(poses),
        largada=[round(v, 4) for v in pose_em(poses, 0, LARGADA_S, 0.0)],
        linha=dict(peca=LINHA[0], s=LINHA[1]),
        # casa, gramado e jardim: metros da casa (o jogo multiplica tudo por "escala")
        casa=dict(
            jardim=jardim(poses, ilha, rng),
            ilha=dict(cx=ilha[0], cz=ilha[1], hx=round(ilha[2], 3), hz=round(ilha[3], 3), r=ilha[4]),
            chamine=[round(bx, 3), round(by, 3), round(bz, 3)],
        ),
    ), ilha


# ----------------------------------------------------------------- montagem no Blender
def monta(D, ilha):
    c = col("COL_Circuito")
    limpa(c)
    tirar = [m for m in bpy.data.meshes if m.name.startswith("SM_Gramado") and m.users == 0]
    for m in tirar:
        bpy.data.meshes.remove(m)
    ob = bpy.data.objects
    K = D["escala"]

    def copia(origem, nome, x, y, z, giro, esc=1.0, esp=False, material=None):
        src = ob.get(origem)
        if src is None:
            raise RuntimeError("falta o modelo " + origem + " (rode os outros build_ antes)")
        o = bpy.data.objects.new(nome, src.data)
        c.objects.link(o)
        o.location = (x, -z, y)
        o.rotation_euler = (0.0, 0.0, giro)
        o.scale = (-esc if esp else esc, esc, esc)
        if material is not None:
            o.material_slots[0].link = "OBJECT"
            o.material_slots[0].material = material
        return o

    # brinquedos: tudo dividido por ESCALA
    mini = lambda origem, nome, x, y, z, giro, **kw: copia(origem, nome, x / K, y / K, z / K, giro, esc=1.0 / K, **kw)
    for i, p in enumerate(D["pecas"]):
        origem = "SM_Pista_" + p["tipo"] + ("_" + p["cor"] if p["cor"] else "")
        mini(origem, "Pista_%02d_%s" % (i, p["tipo"]), p["x"], 0.0, p["z"], p["giro"], esp=p["esp"])
    cores = [plastico(n) for n in CORES_MURO]
    for tipo, lista in D["muros"].items():
        for k, (x, y, z, giro, cor) in enumerate(lista):
            mini("SM_Muro_" + tipo, "Muro_%s_%04d" % (tipo, k), x, y, z, giro, material=cores[cor])
    for k, (nome, x, z, giro, esp) in enumerate(D["acessorios"]):
        mini("SM_" + nome, "Acc_%s_%02d" % (nome, k), x, 0.0, z, giro, esp=esp)
    for k, (nome, x, z, giro) in enumerate(D["obstaculos"]):
        mini("SM_" + nome, "Obst_%s_%02d" % (nome, k), x, NIVEL, z, giro)
    # jardim em tamanho real
    for nome, lista in D["casa"]["jardim"].items():
        for k, (x, z, giro, esc) in enumerate(lista):
            copia("SM_" + nome, "Jardim_%s_%03d" % (nome, k), x, 0.0, z, giro, esc=esc)
    M = Malha()
    gramado(M, ilha)
    M.objeto("SM_Gramado", c, vivo=50.0)
    return c


def build():
    D, ilha = dados()
    monta(D, ilha)
    os.makedirs(SAIDA, exist_ok=True)
    arq = os.path.join(SAIDA, "circuito.json")
    with open(arq, "w", encoding="utf-8") as f:
        json.dump(D, f, ensure_ascii=False, separators=(",", ":"))
    comp = sum(p["comp"] for p in D["pecas"])
    print("CIRCUITO", len(D["pecas"]), "pecas,", round(comp, 1), "un de pista;", {k: len(v) for k, v in D["muros"].items()}, "blocos;",
          len(D["acessorios"]), "acessorios;", len(D["obstaculos"]), "obstaculos;", {k: len(v) for k, v in D["casa"]["jardim"].items()}, "->", arq, os.path.getsize(arq), "bytes")
    return D


if __name__ == "__main__":
    build()
