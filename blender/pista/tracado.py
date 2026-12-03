# -*- coding: utf-8 -*-
"""
Tracado do circuito do rio, tirado do desenho de referencia (desenho_pista.json: a linha preta, em pixels).

So matematica (sem bpy): roda no Python do Blender e em qualquer Python 3.

O desenho vira uma sequencia de pecas que a fisica do jogo entende sem aproximacao:
retas e arcos de raio qualquer, emendados sem quina (o rumo nunca salta). O caminho e:
    pixels -> suaviza -> reamostra -> curvatura -> pedacos de curvatura constante -> integra -> fecha a volta.

Coordenadas do jogo: x = esquerda de quem olha para +z, y = cima, z = frente. Visto de cima (com +z para baixo
na tela) o desenho fica igual ao original, sem espelhar.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
S = 0.30                 # unidades do jogo por pixel do desenho
RMIN = 10.5              # raio minimo de curva (meia largura do cais = 5,6)
PASSO = 0.5              # reamostragem
PEDACO = 2.0             # comprimento dos pedacos de curvatura constante
RETA_K = 1.0 / 1400.0    # abaixo disso o pedaco vira reta


def carrega():
    with open(os.path.join(HERE, "desenho_pista.json"), encoding="utf-8") as f:
        px = json.load(f)["px"]
    # a reta dos boxes do desenho e reta: o traco tremeu na bandeira quadriculada e nas entradas do pit lane
    px = [(u, 1133.5) if (300 < u < 1300 and v > 1108) else (u, v) for u, v in px]
    us = [p[0] for p in px]
    vs = [p[1] for p in px]
    uc, vc = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
    return [((u - uc) * S, (v - vc) * S) for u, v in px], (uc, vc)


def gauss_circ(vals, sigma):
    """media gaussiana circular (a lista e um laco)"""
    n = len(vals)
    r = int(3 * sigma) + 1
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    sw = sum(w)
    out = []
    for i in range(n):
        if isinstance(vals[0], tuple):
            out.append(tuple(sum(w[k + r] * vals[(i + k) % n][j] for k in range(-r, r + 1)) / sw for j in range(len(vals[0]))))
        else:
            out.append(sum(w[k + r] * vals[(i + k) % n] for k in range(-r, r + 1)) / sw)
    return out


def reamostra(pts, ds):
    """polilinha fechada -> pontos igualmente espacados"""
    n = len(pts)
    seg = [math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1]) for i in range(n)]
    tot = sum(seg)
    m = int(round(tot / ds))
    ds = tot / m
    out, i, acum = [], 0, 0.0
    for k in range(m):
        alvo = k * ds
        while acum + seg[i] < alvo:
            acum += seg[i]
            i += 1
        t = (alvo - acum) / seg[i]
        a, b = pts[i], pts[(i + 1) % n]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out, ds


def rumos(pts):
    n = len(pts)
    g = []
    for i in range(n):
        a, b = pts[i - 1], pts[(i + 1) % n]
        g.append(math.atan2(b[0] - a[0], b[1] - a[1]))
    # desenrola
    for i in range(1, n):
        while g[i] - g[i - 1] > math.pi:
            g[i] -= 2 * math.pi
        while g[i] - g[i - 1] < -math.pi:
            g[i] += 2 * math.pi
    return g


def anda(x, z, g, k, L):
    """pose depois de andar L com curvatura k (k > 0 = vira para a esquerda)"""
    if abs(k) < 1e-12:
        return x + L * math.sin(g), z + L * math.cos(g), g
    g2 = g + k * L
    return x + (math.cos(g) - math.cos(g2)) / k, z + (math.sin(g2) - math.sin(g)) / k, g2


def integra(x0, z0, g0, ks, Ls):
    poses = [(x0, z0, g0)]
    for k, L in zip(ks, Ls):
        poses.append(anda(*poses[-1], k, L))
    return poses


def fecha(x0, z0, g0, ks, Ls, voltas=3):
    """mexe de leve nas curvas (so nelas, sem mudar o giro total) ate a volta fechar no ponto de partida"""
    tot = sum(Ls)
    us, u = [], 0.0
    for L in Ls:
        us.append(u + L / 2)
        u += L
    peso = [abs(k) for k in ks]
    modos = []
    for h in (1, 2, 3):
        for f in (math.cos, math.sin):
            g = [peso[i] * f(2 * math.pi * h * us[i] / tot) for i in range(len(ks))]
            mu = sum(g[i] * Ls[i] for i in range(len(ks))) / max(1e-9, sum(peso[i] * Ls[i] for i in range(len(ks))))
            modos.append([g[i] - mu * peso[i] for i in range(len(ks))])
    ks = list(ks)
    for _ in range(voltas):
        fim = integra(x0, z0, g0, ks, Ls)[-1]
        e = (fim[0] - x0, fim[1] - z0)
        if math.hypot(*e) < 1e-6:
            break
        J = []
        for m in modos:
            eps = 1e-6
            f2 = integra(x0, z0, g0, [ks[i] + eps * m[i] for i in range(len(ks))], Ls)[-1]
            J.append(((f2[0] - fim[0]) / eps, (f2[1] - fim[1]) / eps))
        # menor ajuste: c = J^T (J J^T)^-1 (-e)
        a = sum(j[0] * j[0] for j in J); b = sum(j[0] * j[1] for j in J); d = sum(j[1] * j[1] for j in J)
        det = a * d - b * b
        y0 = (-e[0] * d + e[1] * b) / det
        y1 = (-e[1] * a + e[0] * b) / det
        cs = [j[0] * y0 + j[1] * y1 for j in J]
        ks = [ks[i] + sum(cs[m] * modos[m][i] for m in range(len(modos))) for i in range(len(ks))]
    return ks


def tracado(pts=None, sigma_k=3.0, rmin=None):
    """-> (pecas, total, info). Cada peca: dict tipo, x, z, giro, comp (+ r, ang, esp nas curvas).
    pts: laco de pontos (x, z) em unidades do jogo; sem ele, o desenho de desenho_pista.json"""
    RMIN_ = rmin or RMIN
    if pts is None:
        pts, centro = carrega()
        pts = gauss_circ(pts, 1.5)
    else:
        centro = (0.0, 0.0)
    pts, ds = reamostra(pts, PASSO)
    g = rumos(pts)
    n = len(pts)
    ks = [(g[(i + 1) % n] - g[i - 1] + (2 * math.pi * (g[-1] - g[0] > 0) if i in (0, n - 1) else 0)) for i in range(n)]
    # curvatura central (cuidando da emenda do laco)
    ks = []
    for i in range(n):
        a, b = g[i - 1], g[(i + 1) % n]
        dlt = math.atan2(math.sin(b - a), math.cos(b - a))
        ks.append(dlt / (2 * ds))
    ks = gauss_circ(ks, sigma_k / ds)      # curvatura suave (~3 unidades)
    ks = [max(-1 / RMIN_, min(1 / RMIN_, k)) for k in ks]
    # pedacos de curvatura constante
    m = int(round(n * ds / PEDACO))
    L = n * ds / m
    kp, Lp = [], []
    for j in range(m):
        i0, i1 = int(round(j * n / m)), int(round((j + 1) * n / m))
        k = sum(ks[i0:i1]) / max(1, i1 - i0)
        kp.append(0.0 if abs(k) < RETA_K else k)
        Lp.append(L)
    # giro total exato (uma volta inteira)
    giro = sum(k * l for k, l in zip(kp, Lp))
    alvo = 2 * math.pi * round(giro / (2 * math.pi))
    soma_curva = sum(abs(k) * l for k, l in zip(kp, Lp))
    kp = [k + abs(k) * (alvo - giro) / soma_curva for k in kp]
    x0, z0 = pts[0]
    g0 = g[0]
    kp = fecha(x0, z0, g0, kp, Lp)
    # junta pedacos retos vizinhos e pedacos de curvatura quase igual (menos pecas, mesmo desenho)
    pecas = []
    for k, l in zip(kp, Lp):
        if pecas and ((k == 0.0 and pecas[-1]["k"] == 0.0) or (k != 0 and pecas[-1]["k"] != 0 and
                                                              abs(k - pecas[-1]["k"]) < 0.0015 and pecas[-1]["comp"] < 8)):
            p = pecas[-1]
            p["k"] = (p["k"] * p["comp"] + k * l) / (p["comp"] + l)
            p["comp"] += l
        else:
            pecas.append({"k": k, "comp": l})
    poses = integra(x0, z0, g0, [p["k"] for p in pecas], [p["comp"] for p in pecas])
    total = 0.0
    out = []
    for p, (x, z, gg) in zip(pecas, poses):
        q = {"x": x, "z": z, "giro": gg, "comp": p["comp"], "u": total}
        if p["k"] == 0.0:
            q.update(tipo="Reta", ang=0.0, esp=False, r=0.0, k=0.0)
        else:
            q.update(tipo="Curva", r=1 / abs(p["k"]), ang=abs(p["k"]) * p["comp"], esp=p["k"] < 0, k=p["k"])
        total += p["comp"]
        out.append(q)
    erro = math.hypot(poses[-1][0] - x0, poses[-1][1] - z0)
    return out, total, {"centro": centro, "erro_fecho": erro, "giro": alvo}


def ponto(p, s, d=0.0):
    """ponto (x, z) e rumo em (s, d) da peca p (d = para a esquerda)"""
    g = p["giro"]
    cs, sn = math.cos(g), math.sin(g)
    if p["tipo"] == "Reta":
        lx, lz, th = d, s, 0.0
    else:
        R = p["r"]
        dd = -d if p["esp"] else d
        th = s / R
        r = R - dd
        lx, lz = R - r * math.cos(th), r * math.sin(th)
        if p["esp"]:
            lx, th = -lx, -th
    return p["x"] + lx * cs + lz * sn, p["z"] - lx * sn + lz * cs, g + th


def no_lap(pecas, u):
    """(indice, s) do ponto u da volta"""
    tot = pecas[-1]["u"] + pecas[-1]["comp"]
    u %= tot
    lo, hi = 0, len(pecas) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if pecas[mid]["u"] <= u:
            lo = mid
        else:
            hi = mid - 1
    return lo, u - pecas[lo]["u"]


def amostras(pecas, passo=1.0):
    """[(x, z, u)] ao longo da linha do meio"""
    out = []
    for p in pecas:
        n = max(1, int(math.ceil(p["comp"] / passo)))
        for j in range(n):
            s = p["comp"] * j / n
            x, z, _ = ponto(p, s)
            out.append((x, z, p["u"] + s))
    return out


def folga(pecas, longe=45.0):
    """menor distancia entre dois trechos da pista que nao sejam vizinhos (pela volta)"""
    a = amostras(pecas, 1.5)
    tot = pecas[-1]["u"] + pecas[-1]["comp"]
    cel = {}
    for i, (x, z, u) in enumerate(a):
        cel.setdefault((int(x // 20), int(z // 20)), []).append(i)
    pior = (1e9, None)
    for i, (x, z, u) in enumerate(a):
        cx, cz = int(x // 20), int(z // 20)
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for j in cel.get((cx + dx, cz + dz), ()):
                    if j <= i:
                        continue
                    du = abs(a[j][2] - u)
                    if min(du, tot - du) < longe:
                        continue
                    d = math.hypot(a[j][0] - x, a[j][1] - z)
                    if d < pior[0]:
                        pior = (d, (round(u), round(a[j][2])))
    return pior


def dentro(poly, x, z):
    c = False
    n = len(poly)
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            c = not c
    return c


if __name__ == "__main__":
    pecas, total, info = tracado()
    print("pecas", len(pecas), "retas", sum(p["tipo"] == "Reta" for p in pecas), "volta %.1f" % total, info)
    print("raio minimo %.2f" % min(p["r"] for p in pecas if p["tipo"] == "Curva"))
    print("folga", folga(pecas))
    a = amostras(pecas, 1.0)
    xs, zs = [p[0] for p in a], [p[1] for p in a]
    print("x %.1f..%.1f  z %.1f..%.1f" % (min(xs), max(xs), min(zs), max(zs)))
    # maior circulo livre dentro da volta (onde a casa cabe)
    poly = [(p[0], p[1]) for p in a[::3]]
    melhor = (0, None)
    for gx in range(int(min(xs)), int(max(xs)), 3):
        for gz in range(int(min(zs)), int(max(zs)), 3):
            if not dentro(poly, gx, gz):
                continue
            d = min(math.hypot(gx - x, gz - z) for x, z in poly)
            if d > melhor[0]:
                melhor = (d, (gx, gz))
    print("maior folga por dentro", melhor)
    W, H = 110, 44
    g = [[" "] * W for _ in range(H)]
    for x, z, u in a:
        i = int((x - min(xs)) / (max(xs) - min(xs)) * (W - 1))
        j = int((z - min(zs)) / (max(zs) - min(zs)) * (H - 1))
        g[j][i] = "#" if u > 30 else "S"
    print("\n".join("".join(r) for r in g))
