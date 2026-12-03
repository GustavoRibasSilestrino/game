// Pista oficial: monta o circuito de brinquedo em volta da casa a partir de assets/pista/circuito.json
// (gerado no Blender por blender/pista/build_circuito.py) e responde as perguntas da fisica:
// em que peca o ponto esta, a que altura fica o chao, ate onde o carro pode ir de lado.
import * as THREE from 'three';

const lerp = (a, b, t) => a + (b - a) * Math.min(1, Math.max(0, t));
const limita = (v, a, b) => Math.min(b, Math.max(a, v));

/** os brinquedos soltos em cima da pista entram menores, do tamanho dos carrinhos */
const ESC_OBST = 0.62;
/** quanto cada brinquedo solto ocupa e pesa (r = raio, h = altura, peso = quanto freia o carro) */
const PROP = {
  Cone: { r: 0.40 * ESC_OBST, h: 1.05 * ESC_OBST, peso: 0.05, som: 'plastico' },
  Pneus: { r: 0.58 * ESC_OBST, h: 1.38 * ESC_OBST, peso: 0.20, som: 'borracha' },
  Barreira: { r: 0.80 * ESC_OBST, h: 0.87 * ESC_OBST, peso: 0.30, som: 'bloco' },
};
/** meia largura do carrinho: os limites de lado sao para o MEIO dele */
const CARRO = 0.66;

export async function carregarPista({ loader, scene, visual, aviso }) {
  const D = await (await fetch('assets/pista/circuito.json')).json();
  const arqs = ['pecas.glb', 'blocos.glb', 'acessorios.glb', 'casa.glb'];
  let feitos = 0;
  const glbs = await Promise.all(arqs.map((a) => new Promise((ok, erro) => {
    loader.load('assets/pista/' + a, (g) => { aviso(++feitos, arqs.length); ok(g); }, undefined, erro);
  })));
  const [gPecas, gBlocos, gAcess, gCasa] = glbs;
  for (const g of glbs) visual.prepara(g.scene);

  const modelo = (g, nome) => {
    const o = g.scene.getObjectByName(nome);
    if (!o) throw new Error('falta o modelo ' + nome);
    return o;
  };
  /** as malhas de um modelo, com a posicao de cada uma dentro dele */
  const partes = (o) => {
    const out = [];
    o.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(o.matrixWorld).invert();
    o.traverse((m) => { if (m.isMesh) out.push({ geo: m.geometry, mat: m.material, mx: new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld) }); });
    return out;
  };

  const M = D.medidas, K = D.escala;
  const { NIVEL, RC, ZEB, MURO, L_RAMPA, H_RAMPA, L_PONTE, H_PONTE, R_LOOP, LOOP_ZC, LOOP_X, Y_ALTO, R1_PAR, R2_PAR, L_PAREDE, S_PAREDE } = M;
  const hRampa = (s) => NIVEL + H_RAMPA * limita(s / L_RAMPA, 0, 1) ** 1.7;
  const hPonte = (s) => NIVEL + H_PONTE * (1 - Math.cos(2 * Math.PI * limita(s / L_PONTE, 0, 1))) / 2;

  // ------------------------------------------------------------ perguntas da fisica
  // trilho = pista em pe na parede (Sobe e Desce): ali o carro anda preso, como no loop
  const pecas = D.pecas.map((p) => ({ ...p, cs: Math.cos(p.giro), sn: Math.sin(p.giro), curva: p.ang > 0, trilho: p.tipo === 'Sobe' || p.tipo === 'Desce' }));
  const N = pecas.length;
  const cum = [];
  let total = 0;
  for (const p of pecas) { cum.push(total); total += p.comp; }
  const Q = { s: 0, d: 0 };                // resposta de acha(): s ao longo da peca, d para a esquerda
  const LIM = { min: 0, max: 0 };          // resposta de limites()
  const PT = { x: 0, z: 0, giro: 0 };      // resposta de ponto()

  function local(p, x, z) {
    const dx = x - p.x, dz = z - p.z;
    let lx = dx * p.cs - dz * p.sn;
    const lz = dx * p.sn + dz * p.cs;
    if (!p.curva) { Q.s = lz; Q.d = lx; return; }
    if (p.esp) lx = -lx;
    Q.s = RC * Math.atan2(lz, RC - lx);
    Q.d = RC - Math.hypot(lz, RC - lx);
    if (p.esp) Q.d = -Q.d;
  }
  function dentro(i, x, z) {
    const p = pecas[i];
    local(p, x, z);
    return Q.s >= -1e-4 && Q.s <= p.comp + 1e-4 && Math.abs(Q.d) < 8;
  }
  /** indice da peca onde o ponto esta (procurando a partir de "dica"), ou -1. Deixa s e d em Q. */
  function acha(x, z, dica = 0, alcance = N) {
    const lim = Math.min(alcance, N >> 1);
    for (let k = 0; k <= lim; k++) {
      let i = (dica + k) % N;
      if (dentro(i, x, z)) return i;
      if (k > 0) { i = (dica - k + N) % N; if (dentro(i, x, z)) return i; }
    }
    return -1;
  }
  // fora da pista: a grama, ou o assoalho do quarto (por onde a pista passa la no alto)
  const quarto = D.casa.quarto;
  const fora = (x, z) => (x > quarto.x0 * K && x < quarto.x1 * K && z > quarto.z0 * K && z < quarto.z1 * K ? quarto.y0 * K : 0);
  /** altura do asfalto da peca i no ponto que acha() deixou em Q */
  function chao(i) {
    const p = pecas[i], t = p.tipo;
    if (t === 'Rampa') return p.y + (Math.abs(Q.d) <= ZEB ? hRampa(Q.s) : NIVEL);
    if (t === 'Ponte') return p.y + (Math.abs(Q.d) <= ZEB ? hPonte(Q.s) : NIVEL);
    if (p.trilho) {                                   // so as duas pontas deitadas (o meio e em pe)
      const zl = limita(t === 'Desce' ? L_PAREDE - Q.s : Q.s, 0, L_PAREDE);
      if (zl < R1_PAR * 0.75) return NIVEL + R1_PAR - Math.sqrt(R1_PAR * R1_PAR - zl * zl);
      const k = R1_PAR + R2_PAR - zl;
      return NIVEL + Y_ALTO - R2_PAR + Math.sqrt(Math.max(0, R2_PAR * R2_PAR - k * k));
    }
    return p.y + NIVEL;
  }
  /** altura do chao: asfalto da peca (rampa e ponte sobem) ou o que houver fora da pista */
  function altura(x, z) {
    const i = acha(x, z, P.foco, 2);
    if (i < 0 || Math.abs(Q.d) > MURO) return fora(x, z);
    return chao(i);
  }
  /** rumo da pista no ponto s da peca i */
  const tang = (i, s) => { const p = pecas[i]; return p.giro + (p.curva ? (p.esp ? -1 : 1) * s / RC : 0); };
  /** ponto do mundo em (s, d) da peca i */
  function ponto(i, s, d) {
    const p = pecas[i];
    let lx = d, lz = s, th = 0;
    if (p.curva) {
      const dd = p.esp ? -d : d;
      th = s / RC;
      const r = RC - dd;
      lx = RC - r * Math.cos(th); lz = r * Math.sin(th);
      if (p.esp) { lx = -lx; th = -th; }
    }
    PT.x = p.x + lx * p.cs + lz * p.sn;
    PT.z = p.z - lx * p.sn + lz * p.cs;
    PT.giro = p.giro + th;
    return PT;
  }
  // ate onde o meio do carro pode ir de lado: muro de blocos, guarda-corpo da rampa e da ponte, funil do loop
  const LIVRE = ZEB - CARRO - 0.09, FAIXA = 0.6;
  const meia = (t) => (t === 'Rampa' || t === 'Ponte' || t === 'Sobe' || t === 'Desce' ? 3.55 - CARRO - 0.05 : LIVRE);
  function limites(i, s) {
    const p = pecas[i];
    let m = meia(p.tipo);
    const prox = meia(pecas[(i + 1) % N].tipo);
    if (prox < m) m = lerp(m, prox, (s - (p.comp - 3)) / 3);        // vai apertando antes da rampa e da ponte
    LIM.min = -m; LIM.max = m;
    if (p.tipo === 'Loop') {
      if (s < 0.5 || s >= LOOP_ZC + 5.2) return LIM;
      if (s < 4.5) { const t = (s - 0.5) / 4; LIM.min = lerp(-LIVRE, LOOP_X - FAIXA, t); LIM.max = lerp(LIVRE, LOOP_X + FAIXA, t); }
      else if (s < LOOP_ZC) { LIM.min = LOOP_X - FAIXA; LIM.max = LOOP_X + FAIXA; }       // a faixa que entra no loop
      else { LIM.min = -LIVRE; LIM.max = LOOP_X - 1.9 - CARRO - 0.05; }                    // saiu: o arco do loop esta a esquerda
    }
    return LIM;
  }
  /** ponto e eixos do carro dentro do loop (th de 0 a 2pi), ja no mundo */
  const lN = new THREE.Vector3(), lU = new THREE.Vector3(), lT = new THREE.Vector3(), lC = new THREE.Vector3();
  const lM = new THREE.Matrix4(), eixoY = new THREE.Vector3(0, 1, 0);
  function loop(i, th, e, pos, quat) {
    const p = pecas[i];
    const x = LOOP_X - LOOP_X * (th - Math.sin(th)) / Math.PI + e;
    lC.set(x, NIVEL + 0.015 + R_LOOP - R_LOOP * Math.cos(th), LOOP_ZC + R_LOOP * Math.sin(th));
    lT.set(-(LOOP_X / Math.PI) * (1 - Math.cos(th)), R_LOOP * Math.sin(th), R_LOOP * Math.cos(th)).normalize();
    lU.set(0, Math.cos(th), -Math.sin(th));
    lU.addScaledVector(lT, -lU.dot(lT)).normalize();
    lN.crossVectors(lU, lT).normalize();
    for (const v of [lC, lT, lU, lN]) v.applyAxisAngle(eixoY, p.giro);
    pos.set(p.x + lC.x, lC.y, p.z + lC.z);
    quat.setFromRotationMatrix(lM.makeBasis(lN, lU, lT));
  }
  /**
   * ponto e eixos do carro na pista da parede (s de 0 a S_PAREDE, e = lado), ja no mundo.
   * Devolve o quanto o caminho sobe ali (1 = em pe subindo, -1 = em pe descendo): e o que a gravidade puxa.
   */
  const A1 = R1_PAR * Math.PI / 2, LV = Y_ALTO - R1_PAR - R2_PAR;
  function trilho(i, s, e, pos, quat) {
    const p = pecas[i], desce = p.tipo === 'Desce';
    const u = limita(desce ? S_PAREDE - s : s, 0, S_PAREDE);
    let z, y, tz, ty;
    if (u < A1) { const t = u / R1_PAR; z = R1_PAR * Math.sin(t); y = NIVEL + R1_PAR * (1 - Math.cos(t)); tz = Math.cos(t); ty = Math.sin(t); }
    else if (u < A1 + LV) { z = R1_PAR; y = NIVEL + R1_PAR + (u - A1); tz = 0; ty = 1; }
    else { const t = (u - A1 - LV) / R2_PAR; z = R1_PAR + R2_PAR - R2_PAR * Math.cos(t); y = NIVEL + Y_ALTO - R2_PAR + R2_PAR * Math.sin(t); tz = Math.sin(t); ty = Math.cos(t); }
    if (desce) { z = L_PAREDE - z; ty = -ty; }
    lC.set(e, y, z); lT.set(0, ty, tz); lN.set(1, 0, 0); lU.set(0, tz, -ty);
    for (const v of [lC, lT, lU, lN]) v.applyAxisAngle(eixoY, p.giro);
    pos.set(p.x + lC.x, lC.y, p.z + lC.z);
    quat.setFromRotationMatrix(lM.makeBasis(lN, lU, lT));
    return ty;
  }

  // -------------------------------------------------------------------- montagem
  const raiz = new THREE.Group();
  raiz.name = 'pista';
  scene.add(raiz);
  const P = {
    D, K, M, pecas, cum, total, Q, LIM, PT, foco: 0, raiz,
    acha, altura, tang, ponto, limites, loop, trilho,
    largada: D.largada, uLinha: cum[D.linha.peca] + D.linha.s,
  };

  for (const p of pecas) {
    const o = modelo(gPecas, 'SM_Pista_' + p.modelo).clone();
    o.position.set(p.x, p.trilho ? 0 : p.y, p.z);
    o.rotation.y = p.giro;
    if (p.esp) o.scale.x = -1;
    raiz.add(o);
  }

  // muros: milhares de blocos, desenhados em lotes por regiao (cada bloco com a sua cor)
  const mx = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), esc = new THREE.Vector3(1, 1, 1);
  {
    const matBloco = partes(modelo(gBlocos, 'SM_Muro_1x4'))[0].mat.clone();
    matBloco.name = 'MAT_Plastico_Muro';
    matBloco.color.set(0xffffff);
    visual.material(matBloco);
    const cores = D.cores.map((h) => new THREE.Color(h));
    const SETOR = 56, lotes = new Map();
    for (const [tipo, lista] of Object.entries(D.muros)) {
      for (const b of lista) {
        const k = tipo + '|' + Math.floor(b[0] / SETOR) + '|' + Math.floor(b[2] / SETOR);
        if (!lotes.has(k)) lotes.set(k, { tipo, itens: [] });
        lotes.get(k).itens.push(b);
      }
    }
    for (const { tipo, itens } of lotes.values()) {
      const im = new THREE.InstancedMesh(partes(modelo(gBlocos, 'SM_Muro_' + tipo))[0].geo, matBloco, itens.length);
      itens.forEach(([x, y, z, giro, cor], i) => {
        im.setMatrixAt(i, mx.compose(v.set(x, y, z), q.setFromAxisAngle(eixoY, giro), esc.set(1, 1, 1)));
        im.setColorAt(i, cores[cor]);
      });
      im.instanceMatrix.needsUpdate = true;
      im.instanceColor.needsUpdate = true;
      im.computeBoundingSphere();
      im.castShadow = im.receiveShadow = true;
      raiz.add(im);
    }
  }

  for (const [nome, x, z, giro, esp] of D.acessorios) {
    const o = modelo(gAcess, 'SM_' + nome).clone();
    const i = acha(x, z, 0);
    o.position.set(x, i >= 0 && Math.abs(Q.d) <= ZEB ? pecas[i].y + NIVEL : 0, z);
    o.rotation.y = giro;
    if (esp) o.scale.x = -1;
    raiz.add(o);
  }
  // pilares de blocos que seguram a pista elevada dentro do quarto
  for (const [nome, x, y, z, giro] of D.extras || []) {
    const o = modelo(gPecas, 'SM_Pista_' + nome).clone();
    o.position.set(x, y, z);
    o.rotation.y = giro;
    raiz.add(o);
  }

  // brinquedos soltos em cima da pista: o carro derruba
  const obst = D.obstaculos.map(([nome, x, z, giro, y]) => {
    const obj = modelo(gAcess, 'SM_' + nome).clone();
    obj.scale.setScalar(ESC_OBST);
    raiz.add(obj);
    return { nome, obj, cfg: PROP[nome] || PROP.Cone, casa: [x, y, z, giro], x, y, z, vx: 0, vy: 0, vz: 0, w: new THREE.Vector3(), solto: false };
  });
  function reiniciaObst() {
    for (const o of obst) {
      [o.x, o.y, o.z] = o.casa;
      o.vx = o.vy = o.vz = 0; o.w.set(0, 0, 0); o.solto = false;
      o.obj.position.set(o.x, o.y, o.z);
      o.obj.rotation.set(0, o.casa[3], 0);
    }
  }
  reiniciaObst();
  const up = new THREE.Vector3(), alvoUp = new THREE.Vector3(), qd = new THREE.Quaternion(), qt = new THREE.Quaternion();
  /**
   * brinquedos soltos: batem no carro (caixa de meia largura HW e meio comprimento HL), voam, quicam e tombam.
   * c = carro; yCarro = altura da parte de baixo dele; bater(forca, tipo de som) avisa cada pancada
   */
  function passoObst(dt, c, HW, HL, yCarro, bater) {
    const sn = Math.sin(c.psi), cs = Math.cos(c.psi);
    for (const o of obst) {
      const r = o.cfg.r;
      if (yCarro < o.y + o.cfg.h && yCarro + 3 > o.y) {
        const dx = o.x - c.x, dz = o.z - c.z;
        if (Math.abs(dx) < 6 && Math.abs(dz) < 6) {
          const lx = dx * cs - dz * sn, lz = dx * sn + dz * cs;
          let nx = lx - limita(lx, -HW, HW), nz = lz - limita(lz, -HL, HL);
          let dist = Math.hypot(nx, nz);
          if (dist < r) {
            let fora = r - dist;
            if (dist < 1e-4) { nx = 0; nz = lz >= 0 ? 1 : -1; fora = r + HL - Math.abs(lz); }   // ja esta dentro do carro: sai pela frente ou por tras
            else { nx /= dist; nz /= dist; }
            const wx = nx * cs + nz * sn, wz = -nx * sn + nz * cs;       // normal no mundo, do carro para o brinquedo
            o.x += wx * fora; o.z += wz * fora;
            const vn = c.v * (sn * wx + cs * wz);                        // quanto o carro vem para cima dele
            if (vn > 0.25) {
              const f = Math.min(vn, 14);
              // sai para a frente e para o lado em que estava (senao o carro vai chutando ele pela reta inteira)
              const lado = (lx >= 0 ? 1 : -1) * (0.35 + Math.random() * 0.5) * f;
              o.vx = wx * f * 1.05 + sn * c.v * 0.25 + cs * lado;
              o.vz = wz * f * 1.05 + cs * c.v * 0.25 - sn * lado;
              o.vy = 1.6 + f * 0.38 * (0.7 + Math.random() * 0.6);
              o.w.set(wz, (Math.random() - 0.5) * 1.5, -wx).multiplyScalar(f * 1.1);
              o.solto = true;
              c.v *= 1 - o.cfg.peso * Math.min(1, f / 6);
              bater(f * (0.6 + o.cfg.peso * 3), o.cfg.som);
            }
          }
        }
      }
      if (!o.solto) continue;
      o.vy -= 26 * dt;
      o.x += o.vx * dt; o.y += o.vy * dt; o.z += o.vz * dt;
      // muro de blocos: bate e volta
      const i = acha(o.x, o.z, P.foco, 4);
      let piso = fora(o.x, o.z);
      // so vale a pista que esta na altura dele (um cone que caiu no assoalho fica la, debaixo da pista elevada)
      if (i >= 0 && Math.abs(Q.d) <= MURO && !pecas[i].trilho && o.y > chao(i) - 0.5) {
        piso = chao(i);
        const sobra = Math.abs(Q.d) - (ZEB - r);
        if (sobra > 0 && o.y < piso + 1.4) {
          const lado = Math.sign(Q.d), a = tang(i, Q.s), ca = Math.cos(a), sa = Math.sin(a);
          o.x -= lado * sobra * ca; o.z += lado * sobra * sa;
          const vl = o.vx * ca - o.vz * sa;
          if (vl * lado > 0) {
            o.vx -= 1.45 * vl * ca; o.vz += 1.45 * vl * sa;
            if (Math.abs(vl) > 2.5) bater(Math.abs(vl) * 0.5, o.cfg.som);
          }
        }
      }
      // no chao: quica, perde velocidade e se ajeita em pe ou deitado
      up.set(0, 1, 0).applyQuaternion(o.obj.quaternion);
      const deitado = up.y < 0.62;
      const apoio = piso + (deitado ? r * 0.85 : 0);
      if (o.y <= apoio) {
        o.y = apoio;
        if (o.vy < -3) { if (o.vy < -7) bater(-o.vy * 0.35, o.cfg.som); o.vy = -o.vy * 0.3; } else o.vy = 0;
        const at = Math.min(1, 3.2 * dt);
        o.vx -= o.vx * at; o.vz -= o.vz * at;
        o.w.multiplyScalar(1 - Math.min(1, 4 * dt));
        if (deitado) alvoUp.set(up.x, 0, up.z).normalize(); else alvoUp.set(0, 1, 0);
        qt.copy(o.obj.quaternion).premultiply(qd.setFromUnitVectors(up, alvoUp));
        o.obj.quaternion.slerp(qt, Math.min(1, 9 * dt));
        if (o.vx * o.vx + o.vz * o.vz < 0.02 && o.w.lengthSq() < 0.05 && o.vy === 0) { o.solto = false; o.vx = o.vz = 0; o.w.set(0, 0, 0); }
      }
      const wl = o.w.length();
      if (wl > 1e-3) o.obj.quaternion.premultiply(qd.setFromAxisAngle(up.copy(o.w).multiplyScalar(1 / wl), wl * dt));
      o.obj.position.set(o.x, o.y, o.z);
    }
  }
  P.obst = obst; P.passoObst = passoObst; P.reiniciaObst = reiniciaObst;

  // ------------------------------------------------- casa, gramado e jardim (tamanho real x K)
  const casa = new THREE.Group();
  casa.name = 'casa';
  casa.scale.setScalar(K);
  scene.add(casa);
  for (const [nome, lista] of Object.entries(D.casa.jardim)) {
    if (!lista.length) continue;
    for (const pt of partes(modelo(gCasa, 'SM_' + nome))) {
      const im = new THREE.InstancedMesh(pt.geo, pt.mat, lista.length);
      lista.forEach(([x, z, giro, e], i) => {
        im.setMatrixAt(i, mx.compose(v.set(x, 0, z), q.setFromAxisAngle(eixoY, giro), esc.setScalar(e)).multiply(pt.mx));
      });
      im.instanceMatrix.needsUpdate = true;
      im.computeBoundingSphere();
      im.castShadow = im.receiveShadow = true;
      casa.add(im);
    }
  }
  // cerca de madeira em volta do terreno: um modulo repetido (esticado um tiquinho para fechar certo) e os moures do portao
  for (const [nome, lista] of [['SM_Cerca', D.casa.cerca.modulos], ['SM_Cerca_Poste', D.casa.cerca.postes]]) {
    for (const pt of partes(modelo(gCasa, nome))) {
      const im = new THREE.InstancedMesh(pt.geo, pt.mat, lista.length);
      lista.forEach(([x, z, giro, estica = 1], i) => {
        im.setMatrixAt(i, mx.compose(v.set(x, 0, z), q.setFromAxisAngle(eixoY, giro), esc.set(estica, 1, 1)).multiply(pt.mx));
      });
      im.instanceMatrix.needsUpdate = true;
      im.computeBoundingSphere();
      im.castShadow = im.receiveShadow = true;
      casa.add(im);
    }
  }
  casa.add(modelo(gCasa, 'SM_Casa'), modelo(gCasa, 'SM_Gramado'));
  P.casa = casa;
  if (visual.quarto) visual.quarto(quarto, K);          // lampada, abajur e o sol entrando pela janela

  // fumaca da chamine: bolas macias que sobem, crescem, entortam com o vento e somem
  {
    const cv = document.createElement('canvas');
    cv.width = cv.height = 128;
    const g = cv.getContext('2d');
    const grad = g.createRadialGradient(64, 64, 4, 64, 64, 62);
    grad.addColorStop(0, 'rgba(255,255,255,0.95)'); grad.addColorStop(0.45, 'rgba(255,255,255,0.5)'); grad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = grad; g.fillRect(0, 0, 128, 128);
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    const [bx, by, bz] = D.casa.chamine.map((n) => n * K);
    const puffs = [];
    const QTD = 30, F = K / 6;
    for (let i = 0; i < QTD; i++) {
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0, color: 0xf2f3f7 }));
      sp.userData = { t: i / QTD, fase: Math.random() * 6.28, lado: (Math.random() - 0.5) * 2 };
      scene.add(sp);
      visual.semAO.push(sp);
      puffs.push(sp);
    }
    P.atualiza = (dt) => {
      for (const sp of puffs) {
        const d = sp.userData;
        d.t += dt / 11;
        if (d.t >= 1) { d.t -= 1; d.fase = Math.random() * 6.28; d.lado = (Math.random() - 0.5) * 2; }
        const t = d.t, sobe = t * 62 * F;
        const vento = 34 * F * t ** 1.6;
        sp.position.set(bx + vento * 0.9 + F * (Math.sin(d.fase + t * 7) * (1 + 5 * t) + d.lado * 6 * t),
          by + sobe, bz - vento * 0.35 + F * Math.cos(d.fase * 1.7 + t * 5) * (1 + 4 * t));
        sp.scale.setScalar(F * (5 + 30 * t ** 0.8));
        sp.material.opacity = Math.min(1, t / 0.06) * (1 - t) ** 1.5 * 0.62;
        sp.material.rotation = d.fase + t * 1.2 * d.lado;
      }
    };
  }
  return P;
}
