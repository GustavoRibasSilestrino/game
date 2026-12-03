# -*- coding: utf-8 -*-
"""
Circuito do rio, versao longa: a pista passa POR DENTRO da casa de palafitas e por um TUNEL de vidro no fundo do rio.

Volta (no sentido de corrida), em unidades do jogo (metros x K):
  1. reta da largada pela esquerda da casa, indo para a frente (+z);
  2. meia-volta em volta do pier e reta para tras (-z) que sobe no deque, entra pela porta da frente, atravessa a
     casa e sai pela porta dos fundos, despencando do deque de tras;
  3. direita para a margem: o trecho em terra, com morros, um S, o grampo alto e a volta para a frente;
  4. direita de novo e a reta comprida por cima do rio, na frente de tudo (com a ponte que faz o carro voar);
  5. direita e a descida para o tunel de vidro no fundo do rio, a reta submersa e a subida;
  6. a meia-volta de tras que devolve o carro na reta da largada.

So matematica (sem bpy). Coordenadas: x = esquerda de quem anda para +z, z = frente da casa (onde fica o pier).
"""
import math
import tracado as tr

K = 12.0
MEIA = 5.6               # meia largura do cais (unidades do jogo)
X0 = -47.0               # a reta da largada corre em x = X0 (o lado esquerdo da casa)
Z0 = 64.2                # e acaba aqui (comeco da meia-volta do pier)
XPORTA = 0.0             # a porta da frente (e a dos fundos) da casa ficam em x = 0
X_TUNEL = -110.0         # a reta do tunel corre em x = X_TUNEL (no meio do rio, onde e fundo)

# o que a pista nao pode invadir (metros): deque com palafitas, escada + pier. O deque da casa agora e atravessado
# pela pista (em x = 0), entao so o pier conta.
CASA = [(-3.0, -2.5, 3.0, 2.9), (-3.15, 2.9, -1.05, 5.35)]
CASA_LIVRE = [(-3.15, 2.9, -1.05, 5.35)]
# por onde a pista atravessa a casa (metros): a faixa x em [-0.6, 0.6] da porta da frente a dos fundos
CORREDOR = (-0.62, 0.62)


def _seq(a, b):
    """("R", comp) reta; ("E", graus, raio) curva para a esquerda; ("D", graus, raio) para a direita.
    a = reta por dentro da casa (ate a curva da margem), b = reta comprida da frente (por cima do rio)"""
    r_u = (XPORTA - X0) / 2.0                                   # meia-volta do pier: chega em x = XPORTA
    return [
        ("E", 180, r_u),                                        # meia-volta do pier
        ("R", a),                                               # a reta da casa: deque, porta, casa, porta, deque
        ("D", 90, 17),                                          # para a margem da direita
        ("R", 30),
        ("E", 90, 15),                                          # vira para tras, ja em terra
        ("R", 34),                                              # o morro grande
        ("D", 35, 24), ("E", 70, 24), ("D", 35, 24),            # o S em cima do morro
        ("R", 18),
        ("D", 180, 18),                                         # o grampo alto (la no fundo do terreno)
        ("R", 26),
        ("E", 40, 30), ("D", 40, 30),                           # a chicane da volta
        ("R", 60),                                              # as costelas (ondulacoes) da volta
        ("D", 20, 60), ("E", 20, 60),
        ("R", 70),                                              # o salto do morro da margem
        ("E", 12, 80), ("D", 12, 80),
        ("R", 62),
        ("D", 90, 26),                                          # sai da margem para o rio
        ("R", b),                                               # a reta da frente, por cima do rio (a ponte)
        ("D", 90, 26),                                          # entra na reta do tunel
        ("R", 0.0),                                             # (a reta do tunel: fecha a volta em z)
        ("D", 180, None),                                       # a meia-volta de tras (fecha a volta em x)
    ]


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


def _monta(a, b, tunel, r_tras, z_ini):
    seq = _seq(a, b)
    seq[-2] = ("R", tunel)
    seq[-1] = ("D", 180, r_tras)
    seq = [("R", Z0 - z_ini)] + seq
    return seq


def tracado():
    """-> (pecas, total, info) no formato de tracado.py. A volta comeca na reta da largada.
    Livres: a (reta da casa), b (reta da frente), o comprimento da reta do tunel e o raio da meia-volta de tras,
    acertados para a volta fechar no comeco da reta da largada (em x = X0, rumo +z)."""
    Z_INI = -40.0                                               # comeco da reta da largada
    A = 124.0                                                   # a reta da casa: do pier ate depois do deque de tras

    # o raio da meia-volta de tras e fixo (leva do tunel ate a reta da largada); b poe a reta do tunel em x = X_TUNEL
    # e o comprimento do tunel fecha a volta em z
    r_tras = (X0 - X_TUNEL) / 2.0
    b, tunel = 200.0, 150.0
    for _ in range(60):
        e1 = _fim(A, b, tunel, Z_INI, r_tras)
        if math.hypot(e1[0] - X0, e1[1] - Z_INI) < 1e-8:
            break
        h = 1e-4
        ea = _fim(A, b + h, tunel, Z_INI, r_tras)
        eb = _fim(A, b, tunel + h, Z_INI, r_tras)
        J = [[(ea[0] - e1[0]) / h, (eb[0] - e1[0]) / h], [(ea[1] - e1[1]) / h, (eb[1] - e1[1]) / h]]
        r = [X0 - e1[0], Z_INI - e1[1]]
        det = J[0][0] * J[1][1] - J[0][1] * J[1][0]
        b += (r[0] * J[1][1] - J[0][1] * r[1]) / det
        tunel += (J[0][0] * r[1] - r[0] * J[1][0]) / det
    seq = _monta(A, b, tunel, r_tras, Z_INI)
    ks, Ls = _kl(seq)
    poses = tr.integra(X0, Z_INI, 0.0, ks, Ls)
    pecas, u = [], 0.0
    for k, L, (x, zz, g) in zip(ks, Ls, poses):
        q = {"x": x, "z": zz, "giro": g, "comp": L, "u": u}
        if k == 0.0:
            q.update(tipo="Reta", r=0.0, ang=0.0, esp=False, k=0.0)
        else:
            q.update(tipo="Curva", r=1 / abs(k), ang=abs(k) * L, esp=k < 0, k=k)
        u += L
        pecas.append(q)
    erro = math.hypot(poses[-1][0] - X0, poses[-1][1] - Z_INI)
    return pecas, u, {"erro_fecho": erro, "trechos": [(s, round(p["u"], 1)) for s, p in zip(seq, pecas)],
                      "b": b, "tunel": tunel, "r_tras": r_tras}


def _fim(a, b, tunel, z_ini, r_tras):
    seq = _monta(a, b, tunel, r_tras, z_ini)
    ks, Ls = _kl(seq)
    return tr.integra(X0, z_ini, 0.0, ks, Ls)[-1]


def distancia_casa(x, z):
    d = 1e9
    for x0, z0, x1, z1 in CASA_LIVRE:
        x0, z0, x1, z1 = x0 * K, z0 * K, x1 * K, z1 * K
        dx = max(x0 - x, 0.0, x - x1)
        dz = max(z0 - z, 0.0, z - z1)
        d = min(d, math.hypot(dx, dz))
    return d


if __name__ == "__main__":
    pecas, total, info = tracado()
    print("pecas", len(pecas), "volta %.1f" % total, "erro %.6f" % info["erro_fecho"],
          "b %.1f tunel %.1f r_tras %.1f" % (info["b"], info["tunel"], info["r_tras"]))
    for s, u in info["trechos"]:
        print("  u %6.1f  %s" % (u, s))
    print("raio minimo %.2f" % min(p["r"] for p in pecas if p["tipo"] == "Curva"))
    print("separacao", tr.folga(pecas, longe=30.0))
    a = tr.amostras(pecas, 1.0)
    print("folga do pier", min((round(distancia_casa(x, z), 2), round(u)) for x, z, u in a))
