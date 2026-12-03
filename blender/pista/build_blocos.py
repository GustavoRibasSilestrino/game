# -*- coding: utf-8 -*-
"""Blocos de montar, pecas de conexao e a tabela de cores. Rodar por build_tudo.py."""
import math
import bpy
from kit import *

MOSTRA_Y = 150.0   # onde a "folha de modelos" fica na cena (longe da pista montada)


def mostra(o, x, y):
    o.location = (x, MOSTRA_Y + y, 0.0)
    return o


# ------------------------------------------------------------------ blocos
def bloco_rampa(M, m):
    """2x2 inclinado: alto atras (dois pinos), desce para a frente"""
    f = FOLGA
    poly = [(-0.6 + f, 0.0), (0.6 - f, 0.0), (0.6 - f, 0.22), (0.02, BH), (-0.6 + f, BH)]   # (z, y)
    M.prisma(poly, -0.6 + f, 0.6 - f, lambda u, v, w: (w, v, u), m, r=0.03)
    for sx in (-0.3, 0.3):
        M.pino(sx, BH, -0.3, m)


def bloco_curvo(M, m):
    """2x2 de topo arredondado, sem pinos"""
    f = FOLGA
    poly = [(-0.6 + f, 0.0), (0.6 - f, 0.0)]
    a, b = 0.95 - f, BH - 0.14
    for i in range(0, 13):
        t = math.radians(90 * i / 12)
        poly.append((-0.35 + a * math.cos(t), 0.14 + b * math.sin(t)))
    poly.append((-0.6 + f, BH))
    M.prisma(poly, -0.6 + f, 0.6 - f, lambda u, v, w: (w, v, u), m, r=0.03)


def bloco_arco(M, m):
    """arco 1x4 com dois blocos de altura"""
    f = FOLGA
    h = 2 * BH
    poly = [(-1.2 + f, 0.0), (-0.75, 0.0), (-0.75, 0.30)]
    for i in range(1, 16):
        t = math.pi - math.pi * i / 16
        poly.append((0.75 * math.cos(t), 0.30 + 0.75 * math.sin(t)))
    poly += [(0.75, 0.30), (0.75, 0.0), (1.2 - f, 0.0), (1.2 - f, h), (-1.2 + f, h)]
    M.prisma(poly, -0.3 + f, 0.3 - f, lambda u, v, w: (w, v, u), m, r=0.03)
    for k in range(4):
        M.pino(0.0, h, (k - 1.5) * P, m)


def bloco_redondo(M, m):
    r = 0.3 - FOLGA
    M.torno([(0.0, 0.0), (r - 0.05, 0.0), (r, 0.05), (r, BH - 0.035), (r - 0.035, BH), (0.0, BH)], m, seg=24)
    M.pino(0.0, BH, 0.0, m)


def tijolo_muro(M, m, nx, nz, pinos=True):
    """bloco leve para o muro da pista (sao milhares no circuito): chanfro simples e pinos com menos lados"""
    hx, hz = nx * P / 2 - FOLGA, nz * P / 2 - FOLGA
    M.caixa((-hx, 0.0, -hz), (hx, BH, hz), m, r=0.035, seg=1)
    if pinos:
        for i in range(nx):
            for k in range(nz):
                M.pino((i + 0.5 - nx / 2) * P, BH, (k + 0.5 - nz / 2) * P, m, seg=8)


def redondo_muro(M, m, pinos=True):
    r = 0.3 - FOLGA
    M.torno([(0.0, 0.0), (r - 0.05, 0.0), (r, 0.05), (r, BH - 0.035), (r - 0.035, BH), (0.0, BH)], m, seg=14)
    if pinos:
        M.pino(0.0, BH, 0.0, m, seg=8)


# blocos do muro: os de cima tem pinos; os "_Liso" ficam embaixo (o bloco de cima esconde os pinos deles)
MURO = {
    "1x4": lambda M, m: tijolo_muro(M, m, 1, 4), "1x2": lambda M, m: tijolo_muro(M, m, 1, 2),
    "1x1": lambda M, m: tijolo_muro(M, m, 1, 1), "Redondo": lambda M, m: redondo_muro(M, m),
    "1x4_Liso": lambda M, m: tijolo_muro(M, m, 1, 4, False), "1x2_Liso": lambda M, m: tijolo_muro(M, m, 1, 2, False),
    "1x1_Liso": lambda M, m: tijolo_muro(M, m, 1, 1, False), "Redondo_Liso": lambda M, m: redondo_muro(M, m, False),
    "Conector_Liso": lambda M, m: tijolo_muro(M, m, 2, 1, False),
}


def soquete(M, m, m_furo, X):
    """furo redondo com aro (encaixe lateral); X leva o eixo Y do torno para fora da face"""
    M.torno([(0.13, 0.0), (0.13, 0.05), (0.15, 0.07), (0.19, 0.07), (0.21, 0.05), (0.21, 0.0)], m, seg=20, M=X)
    M.torno([(0.0, 0.012), (0.13, 0.012)], m_furo, seg=20, M=X)


def conector_lateral(M, m, m_furo):
    """1x1 cinza: pino em cima, tubo de encaixe de um lado e furo na frente"""
    M.tijolo(1, 1, m)
    h = 0.3 - FOLGA
    # tubo oco saindo pela esquerda (+x)
    X = T(h, BH / 2, 0.0) @ RZ(-math.pi / 2)
    M.torno([(0.19, -0.02), (0.19, 0.20), (0.17, 0.22), (0.13, 0.22), (0.12, 0.20), (0.12, 0.02)], m, seg=20, M=X)
    M.torno([(0.0, 0.03), (0.12, 0.03)], m_furo, seg=20, M=X)
    # furo na frente (+z)
    soquete(M, m, m_furo, T(0.0, BH / 2, h) @ RX(math.pi / 2))


def conector_duplo(M, m, m_furo):
    """1x2 cinza: dois pinos em cima e dois furos na frente"""
    M.tijolo(2, 1, m)
    h = 0.3 - FOLGA
    for sx in (-0.3, 0.3):
        soquete(M, m, m_furo, T(sx, BH / 2, h) @ RX(math.pi / 2))


def build():
    c_bl = col("COL_Blocos")
    c_cx = col("COL_Conectores")
    c_var = col("COL_Variacoes")
    c_muro = col("COL_Muro")
    for c in (c_bl, c_cx, c_var, c_muro):
        limpa(c)
    feitos = {}

    def novo(nome, cor, fn, c, x, y):
        M = Malha()
        fn(M, plastico(cor))
        feitos[nome] = mostra(M.objeto(nome, c), x, y)

    # peca base e as outras pecas, cada uma na cor da folha de referencia
    novo("SM_Bloco_2x4", "Vermelho", lambda M, m: M.tijolo(2, 4, m), c_bl, 0.0, 0.0)
    novo("SM_Bloco_2x2", "Amarelo", lambda M, m: M.tijolo(2, 2, m), c_bl, 2.4, 0.0)
    novo("SM_Bloco_1x4", "Azul", lambda M, m: M.tijolo(1, 4, m), c_bl, 4.5, 0.0)
    novo("SM_Bloco_1x2", "Verde", lambda M, m: M.tijolo(1, 2, m), c_bl, 6.0, 0.0)
    novo("SM_Bloco_1x1", "Roxo", lambda M, m: M.tijolo(1, 1, m), c_bl, 7.5, 0.0)
    novo("SM_Bloco_Rampa", "Laranja", bloco_rampa, c_bl, 9.3, 0.0)
    novo("SM_Bloco_Arco", "Azul_Claro", bloco_arco, c_bl, 11.4, 0.0)
    novo("SM_Bloco_Redondo", "Branco", bloco_redondo, c_bl, 13.2, 0.0)
    novo("SM_Bloco_Curvo", "Rosa", bloco_curvo, c_bl, 15.0, 0.0)

    # pecas de conexao
    novo("SM_Conector_2", "Laranja", lambda M, m: M.tijolo(2, 1, m), c_cx, 0.0, -5.0)
    novo("SM_Conector_4", "Laranja", lambda M, m: M.tijolo(4, 1, m), c_cx, 3.0, -5.0)
    furo = mat("MAT_Furo", "#15151A", rug=0.8)
    novo("SM_Conector_Lateral", "Cinza", lambda M, m: conector_lateral(M, m, furo), c_cx, 6.0, -5.0)
    novo("SM_Conector_Duplo", "Cinza", lambda M, m: conector_duplo(M, m, furo), c_cx, 8.4, -5.0)

    # variacoes de cores: o 2x4 nas 12 cores
    for i, (cor, _) in enumerate(CORES):
        M = Malha()
        M.tijolo(2, 4, plastico(cor))
        mostra(M.objeto("SM_Cor_" + cor, c_var), 20.0 + (i % 6) * 2.0, (i // 6) * 3.4 - 1.0)

    # blocos leves do muro (brancos: no jogo cada copia recebe a sua cor)
    for i, (nome, fn) in enumerate(MURO.items()):
        novo("SM_Muro_" + nome, "Branco", fn, c_muro, (i % 5) * 1.8, -9.0 - (i // 5) * 3.2)

    print("BLOCOS", {n: tris(o) for n, o in feitos.items()})
    return feitos


if __name__ == "__main__":
    build()
