// Os rivais: sete carrinhos iguais ao do jogador (cada um com o papelao de uma cor) que correm sozinhos pela
// linha da pista. Andam "presos" ao tracado (u = quanto ja andaram na volta, d = de lado), freiam antes das curvas
// fechadas, trocam de faixa para ultrapassar, voam nos tombos e se empurram com o jogador.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const limita = (v, a, b) => Math.min(b, Math.max(a, v));
export const NOMES = ['Kai', 'Lucas', 'Bruno', 'Ana', 'Theo', 'Bia', 'Davi'];
const CORES = [0x6ec6ff, 0xff7eb6, 0x9be15d, 0xffd166, 0xb388ff, 0xff9f43, 0x4dd8c8];
const MEIA_LARG = 0.66, MEIO_COMP = 0.9;   // a caixa de cada carro nas trombadas (meia largura, meio comprimento, na escala do jogo)

/**
 * Um molde do carro para os rivais: tudo o que nao gira junta numa malha por material (poucas chamadas de desenho)
 * e cada roda vira um grupo que gira e esterca. raiz = o ROOT do carro do jogador (com as rodas em repouso).
 */
function molde(raiz) {
  raiz.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(raiz.matrixWorld).invert();
  const spins = ['FL', 'FR', 'RL', 'RR'].map((k) => raiz.getObjectByName('WHEEL_SPIN_' + k));
  const spinInv = spins.map((s) => new THREE.Matrix4().copy(s.matrixWorld).invert());
  const dono = (o) => { for (let p = o; p; p = p.parent) { const k = spins.indexOf(p); if (k >= 0) return k; } return -1; };
  const grupos = [new Map(), new Map(), new Map(), new Map(), new Map()];      // 0..3 rodas, 4 = corpo
  const m = new THREE.Matrix4();
  raiz.traverse((o) => {
    if (!o.isMesh) return;
    for (let p = o; p; p = p.parent) if (!p.visible) return;        // (a labareda do turbo fica de fora)
    const k = dono(o);
    m.multiplyMatrices(k >= 0 ? spinInv[k] : inv, o.matrixWorld);
    let g = o.geometry.clone();
    if (g.index === null) g = g.toNonIndexed ? g : g;
    g.applyMatrix4(m);
    if (m.determinant() < 0 && g.index) {                  // roda espelhada: desvira os triangulos
      const a = g.index.array;
      for (let i = 0; i < a.length; i += 3) { const t = a[i + 1]; a[i + 1] = a[i + 2]; a[i + 2] = t; }
    }
    const chave = o.material.uuid + '|' + Object.keys(g.attributes).sort().join(',') + '|' + (g.index ? 'i' : 'n');
    const mapa = grupos[k >= 0 ? k : 4];
    if (!mapa.has(chave)) mapa.set(chave, { mat: o.material, geos: [] });
    mapa.get(chave).geos.push(g);
  });
  const junta = (mapa) => [...mapa.values()].map(({ mat, geos }) => ({ mat, geo: geos.length > 1 ? mergeGeometries(geos, false) : geos[0] }))
    .filter((p) => p.geo);
  return {
    corpo: junta(grupos[4]),
    rodas: spins.map((s, k) => ({ base: new THREE.Matrix4().multiplyMatrices(inv, s.matrixWorld), partes: junta(grupos[k]), frente: k < 2 })),
  };
}

export class Rivais {
  /**
   * raizCarro = ROOT do carro do jogador; escala = EC; pinta(mat, cor) devolve o material com a cor do rival
   * (main.js refaz nele o shader do papelao)
   */
  constructor({ scene, pista, raizCarro, escala, pinta, quantos = 7, R }) {
    this.pista = pista; this.EC = escala; this.R = R;
    const M = molde(raizCarro);
    this.lista = [];
    for (let i = 0; i < quantos; i++) {
      const raiz = new THREE.Group();
      raiz.name = 'rival_' + NOMES[i];
      raiz.scale.setScalar(escala);
      const corpo = new THREE.Group();
      raiz.add(corpo);
      const trocas = new Map();
      const mat = (m) => {
        if (!/^Papelao$/.test(m.name)) return m;
        if (!trocas.has(m)) trocas.set(m, pinta(m, CORES[i % CORES.length]));
        return trocas.get(m);
      };
      for (const p of M.corpo) {
        const me = new THREE.Mesh(p.geo, mat(p.mat));
        me.castShadow = true; me.receiveShadow = true;
        corpo.add(me);
      }
      const rodas = M.rodas.map((r) => {
        const piv = new THREE.Group();
        piv.matrixAutoUpdate = false;
        for (const p of r.partes) {
          const me = new THREE.Mesh(p.geo, p.mat);
          me.castShadow = true; me.receiveShadow = true;
          piv.add(me);
        }
        raiz.add(piv);
        return { piv, base: r.base, frente: r.frente };
      });
      scene.add(raiz);
      this.lista.push({
        nome: NOMES[i], cor: CORES[i % CORES.length], raiz, corpo, rodas,
        u: 0, d: 0, v: 0, y: 0, vy: 0, giro: 0, delta: 0, faixa: 0, troca: 0, topo: 21, voltas: 0, rel: 0, meio: false,
        fim: null, ar: false, th: 0, ph: 0, x: 0, z: 0, psi: 0, empurra: 0,
      });
    }
    this.m = new THREE.Matrix4(); this.q = new THREE.Quaternion(); this.e = new THREE.Euler();
  }

  /** poe os rivais no grid de largada: posicoes de grid (u na volta, d de lado), uma para cada */
  grid(lugares) {
    const P = this.pista;
    this.lista.forEach((r, i) => {
      const [u, d] = lugares[i];
      Object.assign(r, { u, d, faixa: d, v: 0, vy: 0, giro: 0, delta: 0, voltas: 0, meio: false, fim: null, ar: false, empurra: 0,
        troca: 2 + Math.random() * 3, topo: 21.2 + i * 0.36 + Math.random() * 0.7, turbo: 0, proxTurbo: 6 + Math.random() * 10 });
      r.y = P.alturaU(u);
      r.rel = ((u - P.uLinha) % P.total + P.total) % P.total;
      this.pose(r, 0);
    });
  }

  /** onde fica o ponto u da volta: indice da peca e s dentro dela */
  peca(u) {
    const P = this.pista;
    u = ((u % P.total) + P.total) % P.total;
    let lo = 0, hi = P.pecas.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (P.cum[mid] <= u) lo = mid; else hi = mid - 1; }
    return [lo, u - P.cum[lo]];
  }

  /** a velocidade que da para fazer no trecho u..u+olhar (curvas fechadas e o alto dos morros) */
  limite(u, olhar) {
    const P = this.pista;
    let lim = 99;
    for (let du = 0; du <= olhar; du += 3) {
      const [i] = this.peca(u + du);
      const p = P.pecas[i];
      if (p.curva) lim = Math.min(lim, Math.sqrt(29 * p.R) + du * 0.45);
    }
    return lim;
  }

  /**
   * anda dt. correndo = a largada ja foi dada; jogador = { x, z, v, u } (u = onde ele esta na volta);
   * colideObst(c) bate o rival nos brinquedos da pista; bate(forca) avisa trombada com o jogador (devolve o empurrao)
   */
  passo(dt, correndo, jogador, colideObst, bater) {
    const P = this.pista, L = P.limites(0, 0), lado = L.max - 0.1;
    for (const r of this.lista) {
      if (!correndo || r.fim !== null && r.v < 0.5) { r.v = Math.max(0, r.v - 18 * dt); }
      else {
        // ritmo: mais ligeiro quando fica muito para tras do jogador, um pouco mais manso quando dispara na frente
        const dist = (r.voltas * P.total + r.rel) - jogador.prog;
        const elastico = limita(1 - dist / 700, 0.93, 1.16);
        // turbo de vez em quando, nas retas (como o jogador)
        r.proxTurbo -= dt;
        if (r.proxTurbo <= 0 && this.limite(r.u, 45) > 30) { r.turbo = 2.2 + Math.random() * 1.5; r.proxTurbo = 9 + Math.random() * 9; }
        r.turbo = Math.max(0, r.turbo - dt);
        let alvo = Math.min(r.topo * elastico + (r.turbo > 0 ? 6.5 : 0), this.limite(r.u, 26));
        if (r.fim !== null) alvo = 6;
        // carro na frente na mesma faixa: troca de faixa para passar ou, sem lugar, acompanha
        let frente = null;
        for (const o of this.carros(jogador)) {
          if (o === r) continue;
          let du = o.u - r.u; du -= Math.round(du / P.total) * P.total;
          if (du > 0 && du < 7 && Math.abs(o.d - r.d) < 1.7 && (!frente || du < frente.du)) frente = { du, o };
        }
        if (frente) {
          if (r.troca <= 0) { r.faixa = limita(frente.o.d + (frente.o.d > 0 ? -2.3 : 2.3), -lado, lado); r.troca = 1.2; }
          if (frente.du < 2.6) alvo = Math.min(alvo, Math.max(frente.o.v, 4));
        }
        alvo = Math.max(alvo, 0);
        r.troca -= dt;
        if (r.troca < -4) { r.faixa = (Math.random() * 2 - 1) * lado * 0.7; r.troca = 0; }
        r.v += limita(alvo - r.v, -26 * dt, 11 * dt * (r.v < 8 ? 1.4 : 1));
      }
      const du = r.v * dt;
      r.u = (r.u + du) % P.total;
      // de lado: escorrega para a faixa escolhida (e o empurrao das trombadas)
      r.d = limita(r.d + limita(r.faixa - r.d, -2.4 * dt, 2.4 * dt) + r.empurra * dt, -lado, lado);
      r.empurra *= Math.exp(-6 * dt);
      // altura: segue o perfil, mas so cai com a gravidade (no tombo ele voa)
      const chao = P.alturaU(r.u), chaoAnt = P.alturaU(r.u - du);
      if (!r.ar && chao < chaoAnt - du * 0.02 && r.v * r.v * (chaoAnt - chao) / Math.max(du, 1e-3) > 0) {
        const quer = r.v * (chao - chaoAnt) / Math.max(du, 1e-3);          // a velocidade de descer o perfil
        if (quer < r.vy - 24 * dt * 1.5) r.ar = true;
      }
      if (r.ar) {
        r.vy -= 24 * dt; r.y += r.vy * dt;
        if (r.y <= chao) { r.y = chao; r.ar = false; }
      } else { r.vy = r.v * (chao - chaoAnt) / Math.max(du, 1e-3); r.y = chao; }
      // voltas (a linha de chegada)
      const rel = ((r.u - P.uLinha) % P.total + P.total) % P.total;
      if (rel > P.total * 0.4 && rel < P.total * 0.6) r.meio = true;
      if (r.rel > P.total * 0.9 && rel < P.total * 0.1) {
        if (r.meio || r.voltas === 0) r.voltas++;
        r.meio = false;
      }
      r.rel = rel;
      this.pose(r, dt);
      if (colideObst) colideObst(r);
    }
  }

  carros(jogador) { return jogador ? [...this.lista, jogador] : this.lista; }

  /**
   * trombadas entre os carros: cada carro e uma caixa do tamanho dele (girada no rumo dele). Onde duas caixas se
   * sobrepoem, separa as duas de uma vez (metade para cada lado, pelo eixo de menor sobreposicao) e troca a velocidade
   * que vinha de encontro (um tranco seco, com um pouco de quique). j = o jogador { x, z, y, psi, v, aplica(...) }
   */
  trombadas(j) {
    const L = this.lista;
    for (let a = 0; a < L.length; a++) {
      for (let b = a + 1; b < L.length; b++) this.separa(L[a], L[b]);
      if (j) this.separa(L[a], j);
    }
  }

  separa(a, b) {
    const dx = b.x - a.x, dz = b.z - a.z;
    if (dx * dx + dz * dz > 9 || Math.abs((a.y ?? 0) - (b.y ?? 0)) > 1.1) return;
    const HL = MEIO_COMP, HW = MEIA_LARG;
    const fa = [Math.sin(a.psi), Math.cos(a.psi)], sa = [Math.cos(a.psi), -Math.sin(a.psi)];
    const fb = [Math.sin(b.psi), Math.cos(b.psi)], sb = [Math.cos(b.psi), -Math.sin(b.psi)];
    let melhor = Infinity, nx = 0, nz = 0;
    for (const n of [fa, sa, fb, sb]) {
      const ra = HL * Math.abs(fa[0] * n[0] + fa[1] * n[1]) + HW * Math.abs(sa[0] * n[0] + sa[1] * n[1]);
      const rb = HL * Math.abs(fb[0] * n[0] + fb[1] * n[1]) + HW * Math.abs(sb[0] * n[0] + sb[1] * n[1]);
      const d = dx * n[0] + dz * n[1];
      const sobra = ra + rb - Math.abs(d);
      if (sobra <= 0) return;                          // achou um eixo que separa: nao estao encostando
      if (sobra < melhor) { melhor = sobra; const sg = d >= 0 ? 1 : -1; nx = n[0] * sg; nz = n[1] * sg; }
    }
    // separa de uma vez (n aponta de a para b)
    const meio = (melhor + 0.004) / 2;
    this.empurraCarro(a, -nx * meio, -nz * meio);
    this.empurraCarro(b, nx * meio, nz * meio);
    // velocidades no mundo (para a frente + o empurrao de lado)
    const va = this.velMundo(a), vb = this.velMundo(b);
    const fecha = (vb[0] - va[0]) * nx + (vb[1] - va[1]) * nz;
    if (fecha >= 0) return;                            // ja estao se afastando
    const imp = -(1 + 0.25) * fecha / 2;               // massas iguais, um quique pequeno
    this.mudaVel(a, -nx * imp, -nz * imp);
    this.mudaVel(b, nx * imp, nz * imp);
    if (b.aplica && -fecha > 1.5) b.bateu(-fecha);
    if (a.aplica && -fecha > 1.5) a.bateu(-fecha);
  }

  velMundo(c) {
    if (c.aplica) return c.velMundo();
    const L = [Math.cos(c.psi), -Math.sin(c.psi)];
    return [Math.sin(c.psi) * c.v + L[0] * c.empurra, Math.cos(c.psi) * c.v + L[1] * c.empurra];
  }

  /** move o carro c de (ex, ez) no mundo: o rival anda na volta (u) e de lado (d); o jogador anda direto */
  empurraCarro(c, ex, ez) {
    if (c.aplica) { c.aplica(ex, ez, 0, 0); c.x += ex; c.z += ez; return; }
    c.u = (c.u + ex * Math.sin(c.psi) + ez * Math.cos(c.psi) + this.pista.total) % this.pista.total;
    c.d += ex * Math.cos(c.psi) - ez * Math.sin(c.psi);
    c.x += ex; c.z += ez;
    c.raiz.position.x = c.x; c.raiz.position.z = c.z;
  }

  mudaVel(c, dvx, dvz) {
    if (c.aplica) { c.aplica(0, 0, dvx, dvz); return; }
    c.v = Math.max(0, c.v + dvx * Math.sin(c.psi) + dvz * Math.cos(c.psi));
    c.empurra += dvx * Math.cos(c.psi) - dvz * Math.sin(c.psi);
  }

  /** poe o rival no mundo: posicao, rumo, inclinacao da subida, rolagem na curva, rodas girando e estercando */
  pose(r, dt) {
    const P = this.pista;
    const [i, s] = this.peca(r.u);
    const pt = P.ponto(i, s, r.d);
    r.x = pt.x; r.z = pt.z;
    const p = P.pecas[i];
    r.psi = P.tang(i, s) + (r.faixa - r.d) * 0.06;
    const inc = Math.atan((P.alturaU(r.u + 1) - P.alturaU(r.u - 1)) / 2);
    r.th += ((r.ar ? r.th : -inc) - r.th) * Math.min(1, 8 * dt || 1);
    const k = p.curva ? (p.esp ? -1 : 1) / p.R : 0;
    r.ph += (limita(-r.v * r.v * k * 0.004, -0.12, 0.12) - r.ph) * Math.min(1, 5 * dt || 1);
    r.delta += (limita(Math.atan(k * 1.77 * this.EC) * 2.5, -0.3, 0.3) - r.delta) * Math.min(1, 8 * dt || 1);
    r.giro += (r.v * dt) / (this.R * this.EC);
    r.raiz.position.set(r.x, r.y, r.z);
    r.raiz.rotation.set(0, r.psi, 0);
    r.corpo.rotation.set(r.th, 0, -r.ph, 'ZYX');
    for (const w of r.rodas) {
      this.e.set(r.giro, w.frente ? r.delta : 0, 0, 'YXZ');
      this.q.setFromEuler(this.e);
      w.piv.matrix.copy(w.base).multiply(this.m.makeRotationFromQuaternion(this.q));
      w.piv.matrixWorldNeedsUpdate = true;
    }
  }

  /** quanto cada um ja andou na corrida (para a classificacao) */
  progresso(r) { return (r.voltas - 1) * this.pista.total + r.rel; }
}
