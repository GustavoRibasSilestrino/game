# -*- coding: utf-8 -*-
"""
Pista em volta da casa, no contorno amarelo que o usuario desenhou por cima da casa.

O desenho (em perspectiva) foi passado para o chao e refeito com retas e arcos de raio exato, o mais perto da
casa que a largura do cais deixa: reta comprida pela esquerda (largada), meia-volta em torno do pier, frente,
curva da direita, lado direito em terra firme com um S, o "dedo" para tras na direita (dois grampos), a
lombada de tras (outro grampo) e a volta pela esquerda.

So matematica (sem bpy). Unidades do jogo = metros x K. Coordenadas: x = direita de quem olha a frente da casa,
z = frente da casa (onde fica o pier).
"""
import math
import tracado as tr

K = 12.0
MEIA = 5.6               # meia largura do cais (unidades do jogo)
X0, Z0 = -47.0, 64.2     # comeco da meia-volta do pier (fim da reta da esquerda)

# o que a pista nao pode invadir (metros): deque com palafitas, escada + pier
CASA = [(-3.0, -2.5, 3.0, 2.9), (-3.15, 2.9, -1.05, 5.35)]


def _seq(tras):
    # ("R", comp) reta; ("E", graus, raio) curva para a esquerda; ("D", graus, raio) para a direita
    return [("E", 180, 21.8), ("D", 90, 14), ("R", 18.9), ("E", 90, 16),
            ("R", 10), ("D", 10, 40), ("E", 20, 40), ("D", 10, 40), ("R", 12),
            ("D", 25, 30), ("R", 20), ("E", 205, 10), ("D", 180, 10),
            ("R", 10), ("E", 180, 10.5), ("R", 12.6), ("D", 90, 9),
            ("R", tras), ("D", 14, 30), ("E", 14, 30), ("R", 4), ("E", 90, 14)]


def _kl(seq):
    ks, Ls = [], []
    for s in seq:
        if s[0] == "R":
            ks.append(0.0)
            Ls.append(s[1])
        else:
            ks.append((1 if s[0] == "E" else -1) / s[2])
            Ls.append(math.radians(s[1]) * s[2])
    return ks, Ls


def tracado():
    """-> (pecas, total, info) no formato de tracado.py. A volta comeca na reta da esquerda."""
    def fim(tras):
        ks, Ls = _kl(_seq(tras))
        return tr.integra(X0, Z0, 0.0, ks, Ls)[-1]
    lo, hi = 0.0, 60.0                         # a reta de tras fecha a volta em x
    for _ in range(80):
        m = (lo + hi) / 2
        if fim(m)[0] > X0:
            lo = m
        else:
            hi = m
    tras = (lo + hi) / 2
    _, z, _ = fim(tras)
    seq = [("R", Z0 - z)] + _seq(tras)         # e a reta da esquerda fecha em z
    ks, Ls = _kl(seq)
    poses = tr.integra(X0, z, 0.0, ks, Ls)
    pecas, u = [], 0.0
    for k, L, (x, zz, g) in zip(ks, Ls, poses):
        q = {"x": x, "z": zz, "giro": g, "comp": L, "u": u}
        if k == 0.0:
            q.update(tipo="Reta", r=0.0, ang=0.0, esp=False, k=0.0)
        else:
            q.update(tipo="Curva", r=1 / abs(k), ang=abs(k) * L, esp=k < 0, k=k)
        u += L
        pecas.append(q)
    erro = math.hypot(poses[-1][0] - X0, poses[-1][1] - z)
    return pecas, u, {"erro_fecho": erro, "trechos": [(s, round(p["u"], 1)) for s, p in zip(seq, pecas)]}


def distancia_casa(x, z):
    d = 1e9
    for x0, z0, x1, z1 in CASA:
        x0, z0, x1, z1 = x0 * K, z0 * K, x1 * K, z1 * K
        dx = max(x0 - x, 0.0, x - x1)
        dz = max(z0 - z, 0.0, z - z1)
        d = min(d, math.hypot(dx, dz))
    return d


if __name__ == "__main__":
    pecas, total, info = tracado()
    print("pecas", len(pecas), "volta %.1f" % total, "erro %.4f" % info["erro_fecho"])
    for s, u in info["trechos"]:
        print("  u %6.1f  %s" % (u, s))
    print("raio minimo %.2f" % min(p["r"] for p in pecas if p["tipo"] == "Curva"))
    print("separacao", tr.folga(pecas, longe=30.0))
    a = tr.amostras(pecas, 1.0)
    print("folga da casa", min((round(distancia_casa(x, z), 2), round(u)) for x, z, u in a))
