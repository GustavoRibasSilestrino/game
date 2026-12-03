# -*- coding: utf-8 -*-
"""Desenha o mapa da pista visto de cima (PNG) para conferir o tracado: margens, casa, linha do meio com a altura
em cores e marcas de u. So Python + PIL (fora do Blender).  python mapa_pista.py [saida.png]"""
import math, sys, os
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracado as tr
import contorno_casa as cc

def _liso(tab, z):
    if z <= tab[0][0]:
        return tab[0][1]
    for (a, va), (b, vb) in zip(tab, tab[1:]):
        if z < b:
            t = (z - a) / (b - a); t = t * t * (3 - 2 * t)
            return va + (vb - va) * t
    return tab[-1][1]
try:
    import perfil_rio as pr
    MARGEM_D, MARGEM_E, perfil = pr.MARGEM_D, pr.MARGEM_E, pr.perfil_y
except Exception:
    MARGEM_D = [(-1700.0, 170.0), (-420.0, 130.0), (-170.0, 74.0), (-92.0, 30.0), (-50.0, 30.0), (-33.0, 39.0),
                (30.0, 39.0), (48.0, 58.0), (90.0, 86.0), (200.0, 112.0), (420.0, 96.0), (1700.0, 150.0)]
    MARGEM_E = [(-1700.0, -250.0), (-420.0, -232.0), (-140.0, -196.0), (0.0, -178.0), (130.0, -204.0),
                (420.0, -246.0), (1700.0, -230.0)]
    perfil = None
md = lambda z: _liso(MARGEM_D, z) + 2.5 * math.sin(z / 23.0 + 1.3) * min(1.0, abs(z) / 120.0)
me = lambda z: _liso(MARGEM_E, z) + 9.0 * math.sin(z / 61.0 + 0.4) + 4.0 * math.sin(z / 17.0)

def desenha(pecas, total, saida, perfil_y=None, tunel=(), casa_u=()):
    a = tr.amostras(pecas, 1.0)
    xs, zs = [p[0] for p in a], [p[1] for p in a]
    X0, X1 = min(xs + [-60]) - 40, max(xs + [60]) + 40
    Z0, Z1 = min(zs + [-60]) - 40, max(zs + [80]) + 40
    S = 1100 / max(X1 - X0, Z1 - Z0)
    W, H = int((X1 - X0) * S), int((Z1 - Z0) * S)
    img = Image.new("RGB", (W, H), (40, 90, 140))
    d = ImageDraw.Draw(img)
    P = lambda x, z: ((x - X0) * S, (z - Z0) * S)
    for j in range(H):
        z = Z0 + j / S
        xd, xe = md(z), me(z)
        d.line([P(xd, z), P(X1, z)], fill=(70, 120, 55))
        d.line([P(X0, z), P(xe, z)], fill=(70, 120, 55))
    for x0, z0, x1, z1 in cc.CASA:
        d.rectangle([P(x0 * cc.K, z0 * cc.K), P(x1 * cc.K, z1 * cc.K)], outline=(240, 200, 120), width=2)
    d.rectangle([P(-1.85 * cc.K, -1.75 * cc.K), P(1.85 * cc.K, 1.15 * cc.K)], fill=(150, 120, 90))
    for x in range(int(X0 // 50) * 50, int(X1), 50):
        d.line([P(x, Z0), P(x, Z1)], fill=(60, 110, 160)); d.text(P(x + 1, Z0 + 2), str(x), fill=(200, 220, 255))
    for z in range(int(Z0 // 50) * 50, int(Z1), 50):
        d.line([P(X0, z), P(X1, z)], fill=(60, 110, 160)); d.text(P(X0 + 2, z + 1), str(z), fill=(200, 220, 255))
    ys = [perfil_y(u) for _, _, u in a] if perfil_y else [0] * len(a)
    ymin, ymax = min(ys + [-10]), max(ys + [12])
    for i in range(len(a)):
        x, z, u = a[i]
        x2, z2, _ = a[(i + 1) % len(a)]
        y = ys[i]
        t = (y - ymin) / max(1e-6, ymax - ymin)
        cor = (int(255 * t), int(80 + 100 * (1 - abs(t - 0.5) * 2)), int(255 * (1 - t)))
        if any(u0 <= u <= u1 for u0, u1 in tunel):
            cor = (0, 255, 255)
        if any(u0 <= u <= u1 for u0, u1 in casa_u):
            cor = (255, 255, 255)
        d.line([P(x, z), P(x2, z2)], fill=cor, width=max(2, int(11.2 * S)))
    for p in a[::25]:
        x, z, u = p
        d.text(P(x + 3, z + 3), "%d" % u, fill=(255, 255, 0))
    x, z, _ = a[0]
    d.ellipse([P(x - 3, z - 3), P(x + 3, z + 3)], fill=(255, 0, 0))
    d.text((5, H - 14), "volta %.0f  y %.1f..%.1f" % (total, min(ys), max(ys)), fill=(255, 255, 255))
    img.save(saida)
    return saida

if __name__ == "__main__":
    pecas, total, info = cc.tracado()
    print(info["erro_fecho"], total)
    print(desenha(pecas, total, sys.argv[1] if len(sys.argv) > 1 else "mapa.png", perfil))
