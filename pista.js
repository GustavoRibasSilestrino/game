// Pista oficial: o circuito de cais em volta da casa de palafitas, no meio do rio. Monta tudo a partir de
// assets/pista/circuito.json (gerado no Blender por blender/pista/build_tudo.py) e responde as perguntas da fisica:
// em que peca o ponto esta, a que altura fica o chao, ate onde o carro pode ir de lado.
// Tambem anima o rio: vitorias-regias e boias balancando, folhas descendo com a correnteza e cardumes nadando.
import * as THREE from 'three';
import { injeta } from './visual.js';
import { criaTrigal } from './campo.js';

const limita = (v, a, b) => Math.min(b, Math.max(a, v));

/** os brinquedos soltos em cima da pista entram menores, do tamanho dos carrinhos */
const ESC_OBST = 0.62;
/** quanto cada brinquedo solto ocupa e pesa (r = raio, h = altura, peso = quanto freia o carro) */
const PROP = {
  Cone: { r: 0.40 * ESC_OBST, h: 1.05 * ESC_OBST, peso: 0.05, som: 'plastico', boia: 0.55 },
  Pneus: { r: 0.58 * ESC_OBST, h: 1.38 * ESC_OBST, peso: 0.08, som: 'pneu', boia: 0.35, voa: 1.75 },
  Barreira: { r: 0.80 * ESC_OBST, h: 0.87 * ESC_OBST, peso: 0.30, som: 'bloco', boia: 0.45 },
  Barril: { r: 0.56 * ESC_OBST, h: 1.30 * ESC_OBST, peso: 0.24, som: 'madeira', boia: 0.5 },
  Caixote: { r: 0.62 * ESC_OBST, h: 1.15 * ESC_OBST, peso: 0.12, som: 'quebra', boia: 0.55, quebra: true },
};
/** meia largura do carrinho: os limites de lado sao para o MEIO dele */
const CARRO = 0.66;

/**
 * Ate onde cada coisa espalhada aparece (unidades do jogo). Tudo o que fica fora d'agua (arvores, moitas, pedras,
 * o cais) e desenhado SEMPRE, inteiro e com sombra: nada aparece ou troca de modelo enquanto o carro anda.
 * So o fundo do rio fica perto da camera: debaixo d'agua a propria agua ja apaga o que esta longe.
 */
const ALCANCE = [
  [/^SM_(Coral|Anemona|Alga)/, 110],
  [/^SM_(Ourico|Estrela|Concha|Seixos)/, 80],
];
/** (sem versao leve de longe: a natureza nova ja e barata) */
const LEVE_A_PARTIR = [];
/** ate onde a grama de fio aparece (ela vai encolhendo antes, sem corte seco) */
const GRAMA_ALC = 95;
/** o que nao faz sombra (fica debaixo d'agua ou e miudo demais para a sombra aparecer) */
const SEM_SOMBRA = /^SM_(Tufo_Capim|Cachoeira_Agua|Cachoeira_Espuma|Coral|Anemona|Alga|Ourico|Estrela|Concha|Seixos|Peixe|Nenufar|Ninfeia|Aguape|Folha|Cais_Amarra|Cais_Poste_Haste|Girassol|Milho|Repolho|Abobora|Trevo)/;

export async function carregarPista({ loader, scene, visual, aviso }) {
  const D = await (await fetch('assets/pista/circuito.json')).json();
  const arqs = ['pecas.glb', 'acessorios.glb', 'casa.glb'];
  let feitos = 0;
  const glbs = await Promise.all(arqs.map((a) => new Promise((ok, erro) => {
    loader.load('assets/pista/' + a, (g) => { aviso(++feitos, arqs.length); ok(g); }, undefined, erro);
  })));
  const [gPecas, gAcess, gCasa] = glbs;
  for (const g of glbs) visual.prepara(g.scene);
  // as copas das arvores e moitas balancam de leve com o vento (mais no alto, cada arvore no seu tempo)
  const tVento = { value: 0 };
  for (const g of glbs) g.scene.traverse((m) => {
    if (!m.isMesh || !/^MAT_Arvore3_Copa/.test(m.material.name)) return;
    injeta(m.material, 'vento', (sh) => {
      sh.uniforms.uVento = tVento;
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uVento;')
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          {
            float vAlt = max(position.y - 3.0, 0.0);
            vec3 vBase = vec3(0.0);
            #ifdef USE_INSTANCING
              vBase = instanceMatrix[3].xyz;
            #endif
            float vFase = dot(vBase.xz, vec2(0.071, 0.053));
            float vOnda = sin(uVento * 1.15 + vFase) * 0.6 + sin(uVento * 2.3 + vFase * 1.7 + position.x * 0.25) * 0.4;
            transformed.xz += vec2(0.8, 0.45) * vOnda * vAlt * 0.0065;
            transformed.y += sin(uVento * 3.1 + vFase + position.z * 0.4) * vAlt * 0.0025;
          }`);
      // folha deixa passar luz: o lado de sombra da copa nao fica preto (claridade verde, como nos desenhos)
      sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>',
        '#include <emissivemap_fragment>\n  totalEmissiveRadiance += diffuseColor.rgb * 0.2;');
    });
  });

  /** procura o modelo em todos os arquivos */
  const modelo = (nome) => {
    for (const g of glbs) {
      const o = g.scene.getObjectByName(nome);
      if (o) return o;
    }
    throw new Error('falta o modelo ' + nome);
  };
  /** as malhas de um modelo, com a posicao de cada uma dentro dele */
  const cachePartes = new Map();
  const partes = (o) => {
    if (cachePartes.has(o)) return cachePartes.get(o);
    const out = [];
    o.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(o.matrixWorld).invert();
    o.traverse((m) => { if (m.isMesh) out.push({ geo: m.geometry, mat: m.material, mx: new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld) }); });
    cachePartes.set(o, out);
    return out;
  };

  const M = D.medidas, K = D.escala;
  const { ZEB, MURO, RC = 9.6 } = M;
  const AGUA_Y = D.agua ? D.agua.y : (M.AGUA_Y || 0);

  // ------------------------------------------------------------ perguntas da fisica
  const pecas = D.pecas.map((p) => ({ ...p, cs: Math.cos(p.giro), sn: Math.sin(p.giro), curva: p.ang > 0, R: p.r || RC, trilho: false }));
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
    const R = p.R;
    if (p.esp) lx = -lx;
    let a = Math.atan2(lz, R - lx);
    if (a < -Math.PI / 2 && p.ang > Math.PI) a += 2 * Math.PI;      // curva de mais de 180 graus (o grampo de 205)
    Q.s = R * a;
    Q.d = R - Math.hypot(lz, R - lx);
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

  // altura do cais ao longo da volta (as subidas e descidas), de meio em meio
  const PERFIL = D.perfil.y, PASSO_P = D.perfil.passo;
  function alturaU(u) {
    u = ((u % total) + total) % total;
    const f = u / PASSO_P, j = Math.floor(f), t = f - j;
    const a = PERFIL[Math.min(j, PERFIL.length - 1)], b = PERFIL[Math.min(j + 1, PERFIL.length - 1)];
    return a + (b - a) * t;
  }
  /** altura do tabuleiro da peca i no ponto que acha() deixou em Q */
  const chao = (i) => alturaU(cum[i] + Q.s);

  // fora do cais: o chao das margens e o fundo do rio, tirados da propria malha do leito (uma grade de alturas)
  const leito = modelo('SM_Rio_Leito');
  const MAPA = (() => {
    const X0 = -330, X1 = 340, Z0 = -430, Z1 = 390, C = 2;
    const nx = Math.round((X1 - X0) / C) + 1, nz = Math.round((Z1 - Z0) / C) + 1;
    const h = new Float32Array(nx * nz).fill(NaN);
    leito.updateMatrixWorld(true);
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    leito.traverse((m) => {
      if (!m.isMesh) return;
      const pos = m.geometry.attributes.position, idx = m.geometry.index;
      const n = idx ? idx.count : pos.count;
      for (let f = 0; f < n; f += 3) {
        const i0 = idx ? idx.getX(f) : f, i1 = idx ? idx.getX(f + 1) : f + 1, i2 = idx ? idx.getX(f + 2) : f + 2;
        a.fromBufferAttribute(pos, i0).applyMatrix4(m.matrixWorld);
        b.fromBufferAttribute(pos, i1).applyMatrix4(m.matrixWorld);
        c.fromBufferAttribute(pos, i2).applyMatrix4(m.matrixWorld);
        const gx0 = Math.max(0, Math.ceil((Math.min(a.x, b.x, c.x) - X0) / C)), gx1 = Math.min(nx - 1, Math.floor((Math.max(a.x, b.x, c.x) - X0) / C));
        const gz0 = Math.max(0, Math.ceil((Math.min(a.z, b.z, c.z) - Z0) / C)), gz1 = Math.min(nz - 1, Math.floor((Math.max(a.z, b.z, c.z) - Z0) / C));
        if (gx0 > gx1 || gz0 > gz1) continue;
        const det = (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z);
        if (Math.abs(det) < 1e-9) continue;
        for (let gz = gz0; gz <= gz1; gz++) {
          const z = Z0 + gz * C;
          for (let gx = gx0; gx <= gx1; gx++) {
            const x = X0 + gx * C;
            const l1 = ((b.z - c.z) * (x - c.x) + (c.x - b.x) * (z - c.z)) / det;
            const l2 = ((c.z - a.z) * (x - c.x) + (a.x - c.x) * (z - c.z)) / det;
            const l3 = 1 - l1 - l2;
            if (l1 < -1e-4 || l2 < -1e-4 || l3 < -1e-4) continue;
            const y = l1 * a.y + l2 * b.y + l3 * c.y, k = gz * nx + gx;
            if (!(h[k] >= y)) h[k] = y;                 // o mais alto (a terra por cima do fundo, se encostar)
          }
        }
      }
    });
    for (let k = 0; k < h.length; k++) if (Number.isNaN(h[k])) h[k] = -8;
    return { X0, Z0, C, nx, nz, h, X1, Z1 };
  })();
  /** altura do chao (margem ou fundo do rio) em qualquer ponto */
  function terreno(x, z) {
    const { X0, Z0, C, nx, nz, h } = MAPA;
    const fx = limita((x - X0) / C, 0, nx - 1.001), fz = limita((z - Z0) / C, 0, nz - 1.001);
    const ix = Math.floor(fx), iz = Math.floor(fz), tx = fx - ix, tz = fz - iz, k = iz * nx + ix;
    return (h[k] * (1 - tx) + h[k + 1] * tx) * (1 - tz) + (h[k + nx] * (1 - tx) + h[k + nx + 1] * tx) * tz;
  }
  /** o que houver fora do cais: a terra da margem, ou a superficie da agua */
  const fora = (x, z) => Math.max(AGUA_Y, terreno(x, z));
  /** altura do chao: o tabuleiro do cais (com as subidas e descidas) ou o que houver fora dele */
  function altura(x, z) {
    const i = acha(x, z, P.foco, 2);
    if (i < 0 || Math.abs(Q.d) > MURO) return fora(x, z);
    return chao(i);
  }
  /** rumo da pista no ponto s da peca i */
  const tang = (i, s) => { const p = pecas[i]; return p.giro + (p.curva ? (p.esp ? -1 : 1) * s / p.R : 0); };
  /** ponto do mundo em (s, d) da peca i */
  function ponto(i, s, d) {
    const p = pecas[i];
    let lx = d, lz = s, th = 0;
    if (p.curva) {
      const R = p.R, dd = p.esp ? -d : d;
      th = s / R;
      const r = R - dd;
      lx = R - r * Math.cos(th); lz = r * Math.sin(th);
      if (p.esp) { lx = -lx; th = -th; }
    }
    PT.x = p.x + lx * p.cs + lz * p.sn;
    PT.z = p.z - lx * p.sn + lz * p.cs;
    PT.giro = p.giro + th;
    return PT;
  }
  // ate onde o meio do carro pode ir de lado: as zebras das duas beiradas do cais
  const LIVRE = ZEB - CARRO - 0.09;
  function limites() {
    LIM.min = -LIVRE; LIM.max = LIVRE;
    return LIM;
  }
  /** quanto ja andou na volta (0 = inicio da primeira peca) */
  const noLap = (i, s) => cum[i] + s;

  // -------------------------------------------------------------------- montagem
  const raiz = new THREE.Group();
  raiz.name = 'pista';
  scene.add(raiz);
  const P = {
    D, K, M, pecas, cum, total, Q, LIM, PT, foco: 0, raiz, AGUA_Y,
    acha, altura, tang, ponto, limites, noLap, terreno, alturaU,
    loop: () => {}, trilho: () => 0,
    largada: D.largada, uLinha: cum[D.linha.peca] + D.linha.s,
  };

  // os trechos do cais e o leito do rio ja vem no lugar
  for (const nome of D.trechos) {
    const o = modelo(nome);
    raiz.add(o);
    if (/^SM_(Rio_Leito|Mata_Fundo|Serra|Colina|Campo)/.test(nome)) o.traverse((m) => { if (m.isMesh) m.castShadow = false; });
  }

  // ---------------------------------------------- o tunel de vidro no fundo do rio e o corredor dentro da casa
  const T = D.tunel || null, CC = D.corredor_casa || null;
  /** 'tunel', 'casa' ou null: em que trecho especial fica o ponto u da volta */
  P.zona = (u) => {
    u = ((u % total) + total) % total;
    if (T && u >= T.u0 && u <= T.u1) return 'tunel';
    if (CC && u >= CC.u0 && u <= CC.u1) return 'casa';
    return null;
  };
  P.tunelR = T ? T.R : 0;
  P.casaCaixa = CC;
  if (T) {
    // o vidro: quase transparente, brilha de lado (fresnel do ambiente), fica fora da oclusao e do traco preto
    const vidro = new THREE.MeshStandardMaterial({
      color: 0xc8f6f8, roughness: 0.04, metalness: 0.0, transparent: true, opacity: 0.13, depthWrite: false,
      side: THREE.DoubleSide, envMapIntensity: 1.6,
    });
    vidro.name = 'MAT_Tunel_Vidro_Jogo';
    raiz.traverse((m) => {
      if (!m.isMesh || !m.material || m.material.name !== 'MAT_Tunel_Vidro') return;
      m.material = vidro; m.castShadow = false; m.receiveShadow = false; m.renderOrder = 2;
      if (visual.semAO) visual.semAO.push(m);
    });
    // a reta do tunel (centro e altura do tabuleiro de ponta a ponta), para a agua nao entrar no tubo
    const uMeio = (T.u0 + T.u1) / 2;
    let it = 0;
    while (it < N - 1 && cum[it + 1] <= uMeio) it++;
    const a0 = { ...ponto(it, T.u0 - 4 - cum[it], 0) }, a1 = { ...ponto(it, T.u1 + 4 - cum[it], 0) };
    const alts = [];
    for (let k = 0; k < 48; k++) alts.push(alturaU(T.u0 - 4 + (T.u1 - T.u0 + 8) * k / 47));
    if (visual.tunel) visual.tunel({ x0: a0.x, z0: a0.z, x1: a1.x, z1: a1.z, R: T.R, alts });
  }

  // tudo o que se repete: postes, zebras, arvores, juncos, pedras, corais... em lotes por modelo
  const mx = new THREE.Matrix4(), mb = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), esc = new THREE.Vector3(1, 1, 1);
  const eul = new THREE.Euler(0, 0, 0, 'YXZ'), eixoY = new THREE.Vector3(0, 1, 0);
  const perto = [];                         // lotes que so aparecem perto da camera
  /**
   * um lote de copias de um modelo. poe(i, m) escreve em m a matriz da copia i no mundo; xz(i) diz onde ela esta.
   * alc = ate onde aparece (Infinity = sempre); sombra = se faz sombra
   */
  function lote(nome, n, poe, xz, alc, sombra) {
    const pts = partes(modelo(nome));
    // matriz de cada copia (ja multiplicada pela posicao de cada malha dentro do modelo)
    const mats = pts.map(() => new Float32Array(n * 16));
    const xs = new Float32Array(n), zs = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      poe(i, mx);
      pts.forEach((pt, k) => { mb.multiplyMatrices(mx, pt.mx).toArray(mats[k], i * 16); });
      [xs[i], zs[i]] = xz(i);
    }
    const ims = pts.map((pt, k) => {
      const im = new THREE.InstancedMesh(pt.geo, pt.mat, n);
      im.instanceMatrix.array.set(mats[k]);
      im.instanceMatrix.needsUpdate = true;
      im.castShadow = sombra; im.receiveShadow = true;
      im.name = nome;
      raiz.add(im);
      return im;
    });
    if (alc === Infinity) { for (const im of ims) im.computeBoundingSphere(); return; }
    for (const im of ims) { im.frustumCulled = false; im.count = 0; im.visible = false; }
    // a versao leve (de longe): mesmas copias, outro modelo, sem sombra
    let leve = null;
    const dl = LEVE_A_PARTIR.find(([re]) => re.test(nome));
    const mLeve = dl && (() => { for (const g of glbs) { const o = g.scene.getObjectByName(nome + '_LOD'); if (o) return o; } return null; })();
    if (mLeve) {
      const pl = partes(mLeve);
      const matsL = pl.map(() => new Float32Array(n * 16));
      for (let i = 0; i < n; i++) {
        mx.fromArray(mats[0], i * 16).multiply(mb.copy(pts[0].mx).invert());       // a matriz da copia (sem a parte)
        pl.forEach((pt, k) => { mb.multiplyMatrices(mx, pt.mx).toArray(matsL[k], i * 16); });
      }
      const imsL = pl.map((pt) => {
        const im = new THREE.InstancedMesh(pt.geo, pt.mat, n);
        im.castShadow = false; im.receiveShadow = true; im.name = nome + '_LOD';
        im.frustumCulled = false; im.count = 0; im.visible = false;
        raiz.add(im);
        return im;
      });
      leve = { d: dl[1], mats: matsL, ims: imsL };
    }
    perto.push({ nome, alc, xs, zs, mats, ims, leve });
  }
  for (const [nome, lista] of Object.entries(D.instancias)) {
    if (!lista.length) continue;
    lote(nome, lista.length, (i, m) => {
      const [x, y, z, giro, sx = 1, sy = sx, sz = sx, incl = 0] = lista[i];        // escala e inclinacao sao opcionais
      m.compose(v.set(x, y, z), q.setFromEuler(eul.set(-incl, giro, 0, 'YXZ')), esc.set(sx, sy, sz));
    }, (i) => [lista[i][0], lista[i][2]], (ALCANCE.find(([re]) => re.test(nome)) || [null, Infinity])[1], !SEM_SOMBRA.test(nome));
  }
  // as plantas soltas da margem (em metros, como a casa: entram K vezes maiores)
  const ESC_K = new THREE.Matrix4().makeScale(K, K, K);
  for (const [nome, lista] of Object.entries(D.casa.jardim)) {
    if (!lista.length) continue;
    const miudo = /Tufo|Trevo|Flor/.test(nome);
    lote('SM_' + nome, lista.length, (i, m) => {
      const [x, z, giro, e, y = 0] = lista[i];
      m.compose(v.set(x, y, z), q.setFromAxisAngle(eixoY, giro), esc.setScalar(e)).premultiply(ESC_K);
    }, (i) => [lista[i][0] * K, lista[i][1] * K], Infinity, !miudo);
  }
  // a cachoeira: a agua desce em faixas claras que correm (grandes, para dar para ver de longe) e fios finos por cima;
  // o riacho no alto da montanha corre do mesmo jeito; na base sobe nevoa, a espuma pulsa e o rio abre ondas em roda
  const tCach = { value: 0 };
  function aguaCorrendo(nome, queda) {
    const mat = new THREE.MeshStandardMaterial({ color: 0x6fd6ff, roughness: 0.06, metalness: 0, emissive: 0x2fa8e0,
      emissiveIntensity: 0.6, side: THREE.DoubleSide, envMapIntensity: 1.3 });
    mat.name = nome;
    injeta(mat, 'cachoeira-' + (queda ? 'q' : 'r'), (sh) => {
      sh.uniforms.uT = tCach;
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vCa;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvCa = uv;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
        varying vec2 vCa; uniform float uT;
        float caH(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float caN(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
          return mix(mix(caH(i), caH(i+vec2(1,0)), f.x), mix(caH(i+vec2(0,1)), caH(i+vec2(1,1)), f.x), f.y); }`)
        .replace('#include <color_fragment>', `#include <color_fragment>
          float caV = vCa.y * ${queda ? '5.0' : '1.0'} - uT * ${queda ? '1.9' : '0.9'};
          // faixas largas (visiveis de longe) + fios finos (de perto)
          float largo = caN(vec2(vCa.x * 5.0, caV * 1.3));
          float fios = caN(vec2(vCa.x * 30.0, caV * 3.0 + 3.0)) * 0.6 + caN(vec2(vCa.x * 70.0, caV * 6.5 + 7.0)) * 0.4;
          float branco = smoothstep(0.45, 0.8, largo) * 0.75 + smoothstep(0.6, 0.9, fios) * 0.55;
          ${queda ? 'branco += smoothstep(0.82, 1.0, vCa.y) * 0.9 + smoothstep(0.06, 0.0, vCa.y) * 0.6;' : ''}
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.94, 0.99, 1.0), clamp(branco, 0.0, 1.0));`)
        .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
          totalEmissiveRadiance *= 0.55 + 0.9 * smoothstep(0.4, 0.85, caN(vec2(vCa.x * 5.0, (vCa.y * ${queda ? '5.0' : '1.0'} - uT * ${queda ? '1.9' : '0.9'}) * 1.3)));`);
    });
    return mat;
  }
  let espuma = null;
  raiz.traverse((m) => {
    if (!m.isMesh || !m.material) return;
    if (m.material.name === 'MAT_Cachoeira_Agua') {
      const riacho = m.name === 'SM_Cachoeira_Riacho';
      m.material = aguaCorrendo(riacho ? 'MAT_Riacho_Jogo' : 'MAT_Cachoeira_Agua_Jogo', !riacho);
      m.castShadow = false;
    } else if (m.material.name === 'MAT_Cachoeira_Espuma') {
      m.material.emissive = new THREE.Color(0xd8f2ff); m.material.emissiveIntensity = 0.45;
      if (m.isInstancedMesh) espuma = m;
    }
  });
  // a base da queda no mundo (a frente do pe da agua), para a nevoa e as ondas
  const pe = new THREE.Vector3();
  const baseCach = (() => {
    const im = raiz.children.find((o) => o.isInstancedMesh && o.name === 'SM_Cachoeira_Agua');
    if (!im) return null;
    im.geometry.computeBoundingBox();
    const b = im.geometry.boundingBox, M4 = new THREE.Matrix4();
    im.getMatrixAt(0, M4);
    pe.set((b.min.x + b.max.x) / 2, AGUA_Y, b.max.z - 1.5).applyMatrix4(M4);
    pe.y = AGUA_Y;
    return { M4, larg: b.max.x - b.min.x };
  })();
  let nevoa = null, ondas = null, espumaM = null;
  if (baseCach) {
    // nevoa: gotinhas que sobem e se espalham, sempre com um tamanho minimo na tela (aparece de longe)
    const N = 220, pos = new Float32Array(N * 3), idade = new Float32Array(N), vel = [];
    for (let i = 0; i < N; i++) { idade[i] = Math.random() * 1.8; vel.push(new THREE.Vector3()); }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aIdade', new THREE.BufferAttribute(idade, 1).setUsage(THREE.DynamicDrawUsage));
    const mat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, fog: true,
      uniforms: { ...THREE.UniformsLib.fog },
      vertexShader: `attribute float aIdade; varying float vA;
        #include <fog_pars_vertex>
        void main(){ vec4 mvPosition = modelViewMatrix * vec4(position, 1.0); vA = aIdade;
          gl_PointSize = max(3.0, (5.0 + 16.0 * aIdade) * 300.0 / -mvPosition.z);
          gl_Position = projectionMatrix * mvPosition;
          #include <fog_vertex>
        }`,
      fragmentShader: `varying float vA;
        #include <fog_pars_fragment>
        void main(){ vec2 d = gl_PointCoord - 0.5; float r = length(d);
          float a = smoothstep(0.5, 0.1, r) * (1.0 - smoothstep(0.55, 1.0, vA / 1.8)) * smoothstep(0.0, 0.12, vA) * 0.55;
          gl_FragColor = vec4(vec3(0.93, 0.98, 1.0), a);
          #include <fog_fragment>
        }`,
    });
    nevoa = new THREE.Points(g, mat);
    nevoa.frustumCulled = false; nevoa.renderOrder = 6;
    raiz.add(nevoa);
    if (visual.semAO) visual.semAO.push(nevoa);
    nevoa.userData = { pos, idade, vel, N };
    // ondas abrindo em roda no rio, em volta do pe da queda
    const om = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, fog: true,
      uniforms: { uT: tCach, ...THREE.UniformsLib.fog },
      vertexShader: `varying vec2 vP;
        #include <fog_pars_vertex>
        void main(){ vP = position.xy; vec4 mvPosition = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mvPosition;
          #include <fog_vertex>
        }`,
      fragmentShader: `varying vec2 vP; uniform float uT;
        #include <fog_pars_fragment>
        float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
          return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
        void main(){
          float r = length(vP);
          float anel = smoothstep(0.78, 0.98, fract(r * 0.09 - uT * 0.55)) * (1.0 - smoothstep(6.0, 34.0, r));
          float esp = smoothstep(0.45, 0.8, n(vP * 0.35 + vec2(uT * 0.9, -uT * 0.6))) * (1.0 - smoothstep(4.0, 15.0, r));
          float a = clamp(anel * 0.55 + esp * 0.85, 0.0, 0.9);
          gl_FragColor = vec4(vec3(0.95, 0.99, 1.0), a);
          #include <fog_fragment>
        }`,
    });
    ondas = new THREE.Mesh(new THREE.CircleGeometry(36, 64), om);
    ondas.rotation.x = -Math.PI / 2;
    ondas.position.set(pe.x, AGUA_Y + 0.06, pe.z);
    ondas.renderOrder = 3;
    raiz.add(ondas);
    if (visual.semAO) visual.semAO.push(ondas);
    if (espuma) { espumaM = new THREE.Matrix4(); espuma.getMatrixAt(0, espumaM); espuma.instanceMatrix.setUsage(THREE.DynamicDrawUsage); }
  }
  const mEsp = new THREE.Matrix4(), sEsp = new THREE.Matrix4();
  function animaCachoeira(dt, cam) {
    if (!nevoa) return;
    const longe = (cam.x - pe.x) ** 2 + (cam.z - pe.z) ** 2 > 900 * 900;
    nevoa.visible = ondas.visible = !longe;
    if (longe) return;
    const { pos, idade, vel, N } = nevoa.userData;
    const L = baseCach.larg;
    for (let i = 0; i < N; i++) {
      idade[i] += dt;
      if (idade[i] > 1.8) {
        idade[i] = 0;
        const u = (Math.random() - 0.5) * L * 0.9, a = Math.random() * Math.PI * 2;
        // espalha ao longo da largura da queda (o eixo x local da cachoeira vira z no mundo), sobe e abre para os lados
        pos[i * 3] = pe.x + Math.cos(a) * 1.5; pos[i * 3 + 1] = AGUA_Y + 0.3; pos[i * 3 + 2] = pe.z + u;
        vel[i].set(Math.cos(a) * (2 + Math.random() * 4), 3 + Math.random() * 5, Math.sin(a) * 2.5);
      }
      vel[i].y -= 2.2 * dt; vel[i].multiplyScalar(1 - 0.6 * dt);
      pos[i * 3] += vel[i].x * dt; pos[i * 3 + 1] += vel[i].y * dt; pos[i * 3 + 2] += vel[i].z * dt;
    }
    nevoa.geometry.attributes.position.needsUpdate = true;
    nevoa.geometry.attributes.aIdade.needsUpdate = true;
    if (espuma && espumaM) {
      const k = 1 + 0.07 * Math.sin(tRio * 7.0) + 0.04 * Math.sin(tRio * 11.3);
      espuma.setMatrixAt(0, mEsp.copy(espumaM).multiply(sEsp.makeScale(k, 1 + 0.25 * Math.sin(tRio * 9.0), k)));
      espuma.instanceMatrix.needsUpdate = true;
    }
  }

  const grama = plantaGrama();
  const camAnt = new THREE.Vector3(1e9, 0, 0);
  let fatorAlc = 1;                         // graficos mais leves: tudo aparece mais perto
  P.alcance = (f) => { fatorAlc = f; if (grama) grama.fim.value = GRAMA_ALC * f; filtraPerto(camAnt.clone(), true); };

  /**
   * Grama de verdade nas margens perto da pista: tufos de fios finos e curvos (pe escuro, ponta clara),
   * espalhados numa grade com sorteio, so onde ha terra fora d'agua e fora de baixo do cais.
   */
  function plantaGrama() {
    if (!visual.grama) return null;
    // um tufo: N fios em volta do centro, cada um com 3 gomos que afinam ate a ponta
    const N_FIOS = 26, pos = [], nor = [], cor = [], alt = [], idx = [];
    let sem = 7;
    const rnd = () => { sem = (sem * 16807) % 2147483647; return (sem - 1) / 2147483646; };
    const PE = new THREE.Color(0x24481a), MEIO = new THREE.Color(0x4f8f2c), PONTA = new THREE.Color(0x9cc456), SECA = new THREE.Color(0xc8c878);
    const c = new THREE.Color();
    for (let b = 0; b < N_FIOS; b++) {
      const r = 0.95 * Math.sqrt(rnd()), a = rnd() * Math.PI * 2;
      const bx = r * Math.cos(a), bz = r * Math.sin(a);
      const h = (1.0 + rnd() * 1.1) * (1.15 - 0.4 * r), larg = 0.07 + rnd() * 0.06;
      const ai = a + (rnd() - 0.5) * 1.6, curva = (0.25 + rnd() * 0.45) * h;      // tomba para fora, cada um de um jeito
      const tx = Math.cos(ai), tz = Math.sin(ai);
      const giro = rnd() * Math.PI, sx = Math.cos(giro), sz = Math.sin(giro);   // a largura do fio, de lado
      const ponta = rnd() < 0.06 ? SECA : PONTA;
      const v0 = pos.length / 3;
      const GOMOS = 3;
      for (let k = 0; k <= GOMOS; k++) {
        const t = k / GOMOS, w = k === GOMOS ? 0 : larg * (1 - 0.75 * t) * 0.5;
        const cx = bx + tx * curva * t * t, cy = h * t * (1 - 0.18 * t * t), cz = bz + tz * curva * t * t;
        c.copy(PE).lerp(MEIO, Math.min(1, t * 1.8)).lerp(ponta, Math.max(0, t * 1.4 - 0.4));
        for (const s of k === GOMOS ? [0] : [-1, 1]) {
          pos.push(cx + sx * w * s, cy, cz + sz * w * s);
          // normal: quase para cima, um pouco para o lado que o fio tomba (a grama clareia junto com o chao)
          nor.push(tx * 0.35, 1, tz * 0.35);
          cor.push(c.r, c.g, c.b);
          alt.push(t);
        }
      }
      for (let k = 0; k < GOMOS; k++) {
        const i = v0 + k * 2;
        if (k < GOMOS - 1) idx.push(i, i + 1, i + 3, i, i + 3, i + 2);
        else idx.push(i, i + 1, i + 2);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(cor, 3));
    geo.setAttribute('aH', new THREE.Float32BufferAttribute(alt, 1));
    geo.normalizeNormals();
    geo.setIndex(idx);

    // onde plantar: grade de 1.35 com sorteio, ate 85 de distancia da beira do cais (o campo verde em volta da pista)
    const PASSO = 1.35, LONGE = 85, BEIRA = MURO + 0.8;
    let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
    for (const p of pecas) { x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); z0 = Math.min(z0, p.z); z1 = Math.max(z1, p.z); }
    x0 -= LONGE + 40; x1 += LONGE + 40; z0 -= LONGE + 40; z1 += LONGE + 40;
    const lista = [];
    for (let z = z0; z < z1; z += PASSO) {
      for (let x = x0; x < x1; x += PASSO) {
        const px = x + (rnd() - 0.5) * PASSO * 0.9, pz = z + (rnd() - 0.5) * PASSO * 0.9;
        const y = terreno(px, pz);
        if (y < AGUA_Y + 0.15) continue;
        let d = 1e9;                                  // distancia ate a pista (pelo lado das pecas)
        for (const p of pecas) {
          local(p, px, pz);
          if (Q.s > -3 && Q.s < p.comp + 3) d = Math.min(d, Math.abs(Q.d));
        }
        if (d < BEIRA || d > LONGE || rnd() > 1 - Math.max(0, (d - LONGE * 0.7) / (LONGE * 0.3))) continue;
        lista.push(px, y - 0.05, pz, rnd() * Math.PI * 2, 0.75 + rnd() * 0.55);
      }
    }
    const n = lista.length / 5;
    if (!n) return null;
    const { mat, fim } = visual.grama();
    const mats = new Float32Array(n * 16), xs = new Float32Array(n), zs = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const [x, y, z, g, e] = lista.slice(i * 5, i * 5 + 5);
      mx.compose(v.set(x, y, z), q.setFromAxisAngle(eixoY, g), esc.set(e, e * (0.8 + ((i * 7919) % 13) / 30), e)).toArray(mats, i * 16);
      xs[i] = x; zs[i] = z;
    }
    const im = new THREE.InstancedMesh(geo, mat, n);
    im.name = 'grama';
    im.castShadow = false; im.receiveShadow = true;
    im.frustumCulled = false; im.count = 0; im.visible = false;
    raiz.add(im);
    if (visual.semAO) visual.semAO.push(im);       // fora da oclusao e do traco preto (fio fino vira borrao)
    perto.push({ nome: 'grama', alc: GRAMA_ALC, xs, zs, mats: [mats], ims: [im] });
    fim.value = GRAMA_ALC;
    return { im, fim, n };
  }
  /** mostra so as copias que estao perto da camera (troca de vez em quando, quando a camera andou) */
  function filtraPerto(cam, forca) {
    if (!forca && cam.distanceToSquared(camAnt) < 16) return;
    camAnt.copy(cam);
    for (const L of perto) {
      const a2 = (L.alc * fatorAlc) ** 2, v = L.leve, l2 = v ? (v.d * fatorAlc) ** 2 : Infinity;
      let n = 0, nl = 0;
      for (let i = 0; i < L.xs.length; i++) {
        const dx = L.xs[i] - cam.x, dz = L.zs[i] - cam.z, d2 = dx * dx + dz * dz;
        if (d2 > a2) continue;
        if (d2 > l2) {
          for (let k = 0; k < v.ims.length; k++) v.ims[k].instanceMatrix.array.set(v.mats[k].subarray(i * 16, i * 16 + 16), nl * 16);
          nl++;
          continue;
        }
        for (let k = 0; k < L.ims.length; k++) L.ims[k].instanceMatrix.array.set(L.mats[k].subarray(i * 16, i * 16 + 16), n * 16);
        n++;
      }
      for (const im of L.ims) { im.count = n; im.visible = n > 0; im.instanceMatrix.needsUpdate = true; }
      if (v) for (const im of v.ims) { im.count = nl; im.visible = nl > 0; im.instanceMatrix.needsUpdate = true; }
    }
  }

  // ------------------------------------------------------------ o que mexe no rio
  /** um lote de copias que muda todo quadro (cada copia chama pose(i) para dizer onde esta) */
  function loteVivo(nome, n, sombra = false) {
    const pts = partes(modelo(nome));
    const ims = pts.map((pt) => {
      const im = new THREE.InstancedMesh(pt.geo, pt.mat, n);
      im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      im.frustumCulled = false; im.castShadow = sombra; im.receiveShadow = true; im.count = 0;
      raiz.add(im);
      return im;
    });
    let n0 = 0;
    return {
      comeca() { n0 = 0; },
      poe(m) { for (let k = 0; k < ims.length; k++) mb.multiplyMatrices(m, pts[k].mx).toArray(ims[k].instanceMatrix.array, n0 * 16); n0++; },
      fecha() { for (const im of ims) { im.count = n0; im.visible = n0 > 0; im.instanceMatrix.needsUpdate = true; } },
    };
  }
  const A = D.agua || { y: AGUA_Y, fluxo: [0, 1], vel: 2 };
  const FX = A.fluxo[0], FZ = A.fluxo[1];
  // vitorias-regias, ninfeias, boias e barris: balancam na agua, presos onde estao
  const boiando = Object.entries(D.flutuantes || {}).map(([nome, lista]) => ({ nome, lista, lote: loteVivo(nome, lista.length, /Boia|Barril/.test(nome)) }));
  // folhas descendo o rio com a correnteza
  const F = D.folhas;
  const folhas = [];
  if (F) {
    let sem = 1234567;
    const rnd = () => { sem = (sem * 16807) % 2147483647; return sem / 2147483647; };
    for (let i = 0; i < F.quantas; i++) {
      folhas.push({ x: F.x0 + rnd() * (F.x1 - F.x0), z: F.z0 + rnd() * (F.z1 - F.z0), giro: rnd() * 6.28, w: (rnd() - 0.5) * 0.5,
        vel: 0.6 + rnd() * 0.7, esc: 0.8 + rnd() * 0.8, fase: rnd() * 6.28, tipo: rnd() < 0.6 ? 0 : 1 });
    }
  }
  const loteFolhas = [loteVivo('SM_Folha_Boiando', folhas.length), loteVivo('SM_Folha_Boiando_B', folhas.length)];
  // cardumes nadando em roda
  const peixes = (D.peixes || []).map(([tipo, cx, cz, raio, y, vel, n], j) => ({ tipo, cx, cz, raio, y, vel, n, j }));
  const lotePeixes = [1, 2, 3].map((t) => loteVivo('SM_Peixe_' + t, peixes.filter((c) => c.tipo === t).reduce((s, c) => s + c.n, 0)));

  const pos = new THREE.Vector3(), escV = new THREE.Vector3();
  let tRio = 0;
  function animaRio(dt, cam) {
    tRio += dt;
    tCach.value = tRio;
    tVento.value = tRio;
    animaCachoeira(dt, cam);
    const t = tRio, cx = cam.x, cz = cam.z;
    for (const b of boiando) {
      b.lote.comeca();
      const grande = /Boia|Barril/.test(b.nome);
      for (const [x, z, giro, e, fase] of b.lista) {
        if ((x - cx) ** 2 + (z - cz) ** 2 > 230 * 230) continue;
        const sobe = Math.sin(t * (grande ? 1.3 : 0.9) + fase) * (grande ? 0.09 : 0.025);
        eul.set(Math.sin(t * 0.8 + fase * 1.7) * (grande ? 0.09 : 0.02), giro + Math.sin(t * 0.21 + fase) * 0.12, Math.cos(t * 0.95 + fase) * (grande ? 0.09 : 0.02), 'YXZ');
        mx.compose(pos.set(x, AGUA_Y + (grande ? sobe : 0.02 + sobe * 0.4), z), q.setFromEuler(eul), escV.setScalar(e));
        b.lote.poe(mx);
      }
      b.lote.fecha();
    }
    if (F) {
      for (const l of loteFolhas) l.comeca();
      const altura = F.z1 - F.z0;
      for (const f of folhas) {
        const andou = A.vel * f.vel * dt;
        f.x += FX * andou + Math.sin(t * 0.3 + f.fase) * 0.06 * dt;
        f.z += FZ * andou;
        f.giro += f.w * dt;
        if (f.z > F.z1) f.z -= altura;
        if (f.z < F.z0) f.z += altura;
        if ((f.x - cx) ** 2 + (f.z - cz) ** 2 > 180 * 180) continue;
        if (terreno(f.x, f.z) > AGUA_Y - 0.05) continue;                  // encalhou na margem: some ate dar a volta
        eul.set(Math.sin(t + f.fase) * 0.06, f.giro, Math.cos(t * 1.2 + f.fase) * 0.06, 'YXZ');
        mx.compose(pos.set(f.x, AGUA_Y + 0.015 + Math.sin(t * 1.4 + f.fase) * 0.01, f.z), q.setFromEuler(eul), escV.setScalar(f.esc));
        loteFolhas[f.tipo].poe(mx);
      }
      for (const l of loteFolhas) l.fecha();
    }
    for (const l of lotePeixes) l.comeca();
    for (const c of peixes) {
      if ((c.cx - cx) ** 2 + (c.cz - cz) ** 2 > (150 + c.raio) ** 2) continue;
      const lote = lotePeixes[c.tipo - 1], sentido = Math.sign(c.vel) || 1;
      for (let i = 0; i < c.n; i++) {
        const h1 = Math.sin(c.j * 12.9898 + i * 78.233) * 43758.5453, h = h1 - Math.floor(h1);
        const r = c.raio * (0.75 + 0.5 * h);
        const a = (i / c.n) * 6.283 * 0.35 + h * 0.6 + t * c.vel / r;
        const x = c.cx + r * Math.cos(a), z = c.cz + r * Math.sin(a);
        const fundo = terreno(x, z);
        const y = Math.max(fundo + 0.8, Math.min(AGUA_Y - 0.7, c.y + (h - 0.5) * 1.6 + Math.sin(t * 0.7 + i) * 0.35));
        // rumo: a tangente do circulo, com o rabo abanando
        const giro = Math.atan2(-Math.sin(a) * sentido, Math.cos(a) * sentido) + Math.sin(t * 9 + i * 1.3) * 0.08;
        mx.compose(pos.set(x, y, z), q.setFromAxisAngle(eixoY, giro), escV.setScalar(0.75 + h * 0.5));
        lote.poe(mx);
      }
    }
    for (const l of lotePeixes) l.fecha();
  }

  // ------------------------------------------------ brinquedos soltos em cima da pista: o carro derruba
  const obst = D.obstaculos.map(([nome, x, z, giro, y]) => {
    const obj = modelo('SM_' + nome).clone();
    obj.position.set(0, 0, 0);
    obj.scale.setScalar(ESC_OBST);
    raiz.add(obj);
    return { nome, obj, cfg: PROP[nome] || PROP.Cone, casa: [x, y, z, giro], x, y, z, vx: 0, vy: 0, vz: 0, w: new THREE.Vector3(), solto: false, agua: false, quebrado: false };
  });

  // tabuas e lascas do caixote que quebrou: voam, quicam no cais (ou boiam no rio) e somem depois de um tempo
  const lascas = [];
  const geoTabua = new THREE.BoxGeometry(1, 1, 1);
  let matCaixote = null;
  for (const o of obst) if (o.nome === 'Caixote' && !matCaixote) o.obj.traverse((m) => { if (m.isMesh && !matCaixote) matCaixote = m.material; });
  function quebra(o, vx, vz, f) {
    o.quebrado = true; o.solto = false; o.obj.visible = false;
    const L = o.cfg.h * 1.1;
    for (let k = 0; k < 11; k++) {
      let ls = lascas.find((q) => !q.vivo);
      if (!ls) {
        const m = new THREE.Mesh(geoTabua, matCaixote || new THREE.MeshStandardMaterial({ color: 0xb07a40 }));
        m.castShadow = true; m.receiveShadow = true;
        raiz.add(m);
        ls = { m, w: new THREE.Vector3(), v: new THREE.Vector3(), p: new THREE.Vector3() };
        lascas.push(ls);
      }
      if (matCaixote) ls.m.material = matCaixote;
      const tabua = k < 7;
      ls.m.scale.set(tabua ? L : L * (0.2 + Math.random() * 0.25), L * (tabua ? 0.07 : 0.06), L * (tabua ? 0.24 : 0.12 + Math.random() * 0.1));
      ls.p.set(o.x + (Math.random() - 0.5) * L, o.y + L * (0.2 + Math.random() * 0.7), o.z + (Math.random() - 0.5) * L);
      const r = 0.45 + Math.random() * 0.8;
      ls.v.set(vx * r + (Math.random() - 0.5) * 5, 2.5 + Math.random() * 3 + f * 0.25, vz * r + (Math.random() - 0.5) * 5);
      ls.w.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).multiplyScalar(14 + f);
      ls.m.position.copy(ls.p);
      ls.m.rotation.set(Math.random() * 6, Math.random() * 6, Math.random() * 6);
      ls.m.visible = true; ls.vivo = true; ls.t = 0; ls.agua = false; ls.r = ls.m.scale.y * 0.5;
    }
  }
  // lascas da beirada quando o carro bate forte: pedacinhos de plastico vermelho e branco que voam
  const matLasca = [new THREE.MeshStandardMaterial({ color: 0xd8262a, roughness: 0.35 }), new THREE.MeshStandardMaterial({ color: 0xf2f2f2, roughness: 0.35 })];
  for (const m of matLasca) visual.material(m);
  P.faisca = (x, z, y, f) => {
    const n = Math.min(9, 3 + Math.round(f / 3));
    for (let k = 0; k < n; k++) {
      let ls = lascas.find((q) => !q.vivo);
      if (!ls) {
        const m = new THREE.Mesh(geoTabua, matLasca[0]);
        m.castShadow = true;
        raiz.add(m);
        ls = { m, w: new THREE.Vector3(), v: new THREE.Vector3(), p: new THREE.Vector3() };
        lascas.push(ls);
      }
      ls.m.material = matLasca[k % 2];
      const t = 0.12 + Math.random() * 0.14;
      ls.m.scale.set(t, t * 0.6, t * 1.3);
      ls.p.set(x, y + 0.4, z);
      ls.v.set((Math.random() - 0.5) * (4 + f * 0.5), 2 + Math.random() * (2 + f * 0.3), (Math.random() - 0.5) * (4 + f * 0.5));
      ls.w.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).multiplyScalar(25);
      ls.m.position.copy(ls.p);
      ls.m.visible = true; ls.vivo = true; ls.t = 3.5; ls.agua = false; ls.r = t * 0.3;
    }
  };
  // tchibum: gotas que sobem e caem de volta e uma onda redonda que abre na agua
  const gotas = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 0),
    new THREE.MeshStandardMaterial({ color: 0xeef8ff, roughness: 0.12, transparent: true, opacity: 0.85 }), 40);
  gotas.frustumCulled = false; gotas.count = 0; gotas.name = 'gotas';
  raiz.add(gotas);
  const gota = Array.from({ length: 40 }, () => ({ p: new THREE.Vector3(), v: new THREE.Vector3(), r: 0, vivo: false }));
  const onda = new THREE.Mesh(new THREE.RingGeometry(0.75, 1, 40).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0, depthWrite: false }));
  onda.visible = false;
  raiz.add(onda);
  let tOnda = 9;
  const mxG = new THREE.Matrix4(), qG = new THREE.Quaternion(), eG = new THREE.Vector3();
  P.respingo = (x, z, f) => {
    const k = 0.6 + Math.min(1, f / 10);
    for (const g of gota) {
      const a = Math.random() * Math.PI * 2, h = (1.2 + Math.random() * 2.6) * k;
      g.vivo = true;
      g.p.set(x + Math.cos(a) * 0.6, AGUA_Y, z + Math.sin(a) * 0.6);
      g.v.set(Math.cos(a) * h, (4 + Math.random() * 5) * k, Math.sin(a) * h);
      g.r = 0.07 + Math.random() * 0.12;
    }
    onda.position.set(x, AGUA_Y + 0.04, z);
    tOnda = 0; onda.visible = true;
  };
  function passoRespingo(dt) {
    let n = 0;
    for (const g of gota) {
      if (!g.vivo) continue;
      g.v.y -= 22 * dt;
      g.p.addScaledVector(g.v, dt);
      if (g.p.y < AGUA_Y - 0.2 && g.v.y < 0) { g.vivo = false; continue; }
      gotas.setMatrixAt(n++, mxG.compose(g.p, qG, eG.setScalar(g.r)));
    }
    gotas.count = n;
    if (n) gotas.instanceMatrix.needsUpdate = true;
    if (onda.visible) {
      tOnda += dt;
      const k = tOnda / 1.5;
      onda.scale.setScalar(1 + k * 6);
      onda.material.opacity = 0.75 * (1 - k);
      if (k >= 1) onda.visible = false;
    }
  }
  function passoLascas(dt) {
    passoRespingo(dt);
    for (const ls of lascas) {
      if (!ls.vivo) continue;
      ls.t += dt;
      if (ls.agua) {
        ls.p.x += FX * A.vel * 0.5 * dt; ls.p.z += FZ * A.vel * 0.5 * dt;
        ls.p.y = AGUA_Y + Math.sin(tRio * 1.7 + ls.t) * 0.03;
      } else {
        ls.v.y -= 26 * dt;
        ls.p.addScaledVector(ls.v, dt);
        const i = acha(ls.p.x, ls.p.z, P.foco, 4);
        const noCais = i >= 0 && Math.abs(Q.d) <= MURO && ls.p.y > chao(i) - 0.6;
        const piso = noCais ? chao(i) : fora(ls.p.x, ls.p.z);
        if (!noCais && piso === AGUA_Y && ls.p.y <= AGUA_Y) { ls.agua = true; ls.v.set(0, 0, 0); continue; }
        if (ls.p.y < piso + ls.r) {
          ls.p.y = piso + ls.r;
          if (ls.v.y < -2) ls.v.y *= -0.32; else ls.v.y = 0;
          ls.v.x *= 0.6; ls.v.z *= 0.6;
          ls.w.multiplyScalar(0.55);
          // deita no chao
          ls.m.rotation.x += (Math.round(ls.m.rotation.x / Math.PI) * Math.PI - ls.m.rotation.x) * Math.min(1, 8 * dt);
          ls.m.rotation.z += (Math.round(ls.m.rotation.z / Math.PI) * Math.PI - ls.m.rotation.z) * Math.min(1, 8 * dt);
        }
        ls.m.rotation.x += ls.w.x * dt; ls.m.rotation.y += ls.w.y * dt; ls.m.rotation.z += ls.w.z * dt;
      }
      // depois de uns segundos afunda no cais / some
      const fim = Math.max(0, ls.t - 6) / 1.2;
      ls.m.position.set(ls.p.x, ls.p.y - fim * 0.6, ls.p.z);
      if (fim >= 1) { ls.vivo = false; ls.m.visible = false; }
    }
  }
  function reiniciaObst() {
    for (const o of obst) {
      [o.x, o.y, o.z] = o.casa;
      o.vx = o.vy = o.vz = 0; o.w.set(0, 0, 0); o.solto = false; o.agua = false; o.quebrado = false;
      o.obj.visible = true;
      o.obj.position.set(o.x, o.y, o.z);
      o.obj.rotation.set(0, o.casa[3], 0);
    }
  }
  reiniciaObst();
  const reiniciaTudo = () => { reiniciaObst(); for (const ls of lascas) { ls.vivo = false; ls.m.visible = false; } };
  const up = new THREE.Vector3(), alvoUp = new THREE.Vector3(), qd = new THREE.Quaternion(), qt = new THREE.Quaternion();
  /**
   * brinquedos soltos: batem no carro (caixa de meia largura HW e meio comprimento HL), voam, quicam e tombam.
   * Os que caem do cais vao parar na agua: boiam e descem o rio devagar.
   * c = carro; yCarro = altura da parte de baixo dele; bater(forca, tipo de som) avisa cada pancada
   */
  /** o carro c (x, z, psi, v) contra um brinquedo: empurra, chuta para longe, quebra o caixote */
  function colide(o, c, HW, HL, yCarro, bater) {
    const r = o.cfg.r, sn = Math.sin(c.psi), cs = Math.cos(c.psi);
      if (!o.agua && yCarro < o.y + o.cfg.h && yCarro + 3 > o.y) {
      const dx = o.x - c.x, dz = o.z - c.z;
      if (Math.abs(dx) < 6 && Math.abs(dz) < 6) {
        const lx = dx * cs - dz * sn, lz = dx * sn + dz * cs;
        let nx = lx - limita(lx, -HW, HW), nz = lz - limita(lz, -HL, HL);
        const dist = Math.hypot(nx, nz);
        if (dist < r) {
          let sai = r - dist;
          if (dist < 1e-4) { nx = 0; nz = lz >= 0 ? 1 : -1; sai = r + HL - Math.abs(lz); }   // ja esta dentro do carro: sai pela frente ou por tras
          else { nx /= dist; nz /= dist; }
          const wx = nx * cs + nz * sn, wz = -nx * sn + nz * cs;       // normal no mundo, do carro para o brinquedo
          o.x += wx * sai; o.z += wz * sai;
          const vn = c.v * (sn * wx + cs * wz);                        // quanto o carro vem para cima dele
          if (vn > 0.25) {
            const f = Math.min(vn, 20);
            // sai para a frente e para o lado em que estava (senao o carro vai chutando ele pela reta inteira)
            const lado = (lx >= 0 ? 1 : -1) * (0.35 + Math.random() * 0.5) * f;
            const voa = o.cfg.voa || 1;
            o.vx = (wx * f * 1.05 + sn * c.v * 0.25 + cs * lado) * voa;
            o.vz = (wz * f * 1.05 + cs * c.v * 0.25 - sn * lado) * voa;
            o.vy = (1.6 + f * 0.38 * (0.7 + Math.random() * 0.6)) * voa * (voa > 1 ? 1.25 : 1);
            o.w.set(wz, (Math.random() - 0.5) * 1.5, -wx).multiplyScalar(f * 1.1 * voa);
            o.solto = true;
            c.v *= 1 - o.cfg.peso * Math.min(1, f / 6);
            bater(f * (0.6 + o.cfg.peso * 3) + (voa > 1 ? 4 : 0), o.cfg.som);
            if (o.cfg.quebra && f > 1.2) { quebra(o, o.vx, o.vz, f); return; }
          }
        }
      }
    }
  }
  /** um rival (ou outro carro qualquer) contra os brinquedos, sem andar a fisica deles */
  P.colideObst = (c, HW, HL, yCarro, bater) => { for (const o of obst) if (!o.quebrado && o.solto === false) colide(o, c, HW, HL, yCarro, bater); };
  function passoObst(dt, c, HW, HL, yCarro, bater) {
    const sn = Math.sin(c.psi), cs = Math.cos(c.psi);
    passoLascas(dt);
    for (const o of obst) {
      if (o.quebrado) continue;
      colide(o, c, HW, HL, yCarro, bater);
      if (o.quebrado) continue;
      const r = o.cfg.r;
      if (!o.solto) continue;
      if (o.agua) {
        // boiando: sobe e desce, gira devagar e vai com a correnteza
        o.x += FX * A.vel * 0.55 * dt; o.z += FZ * A.vel * 0.55 * dt;
        o.vx *= 1 - Math.min(1, 1.2 * dt); o.vz *= 1 - Math.min(1, 1.2 * dt);
        o.x += o.vx * dt; o.z += o.vz * dt;
        const t = tRio + o.casa[0];
        o.y = AGUA_Y - o.cfg.h * (1 - o.cfg.boia) + Math.sin(t * 1.6) * 0.05;
        up.set(0, 1, 0).applyQuaternion(o.obj.quaternion);
        qt.copy(o.obj.quaternion).premultiply(qd.setFromUnitVectors(up, alvoUp.set(Math.sin(t) * 0.12, 1, Math.cos(t * 1.3) * 0.12).normalize()));
        o.obj.quaternion.slerp(qt, Math.min(1, 1.5 * dt));
        o.obj.position.set(o.x, o.y, o.z);
        if (terreno(o.x, o.z) > AGUA_Y - 0.2) { o.vx = o.vz = 0; o.x -= FX * A.vel * 0.55 * dt; o.z -= FZ * A.vel * 0.55 * dt; }   // encalhou
        continue;
      }
      o.vy -= 26 * dt;
      o.x += o.vx * dt; o.y += o.vy * dt; o.z += o.vz * dt;
      // zebra do cais: bate e volta (se ainda estiver na altura do tabuleiro)
      const i = acha(o.x, o.z, P.foco, 4);
      let piso = fora(o.x, o.z), noCais = false;
      if (i >= 0 && Math.abs(Q.d) <= MURO && o.y > chao(i) - 0.5) {
        piso = chao(i); noCais = true;
        const sobra = Math.abs(Q.d) - (ZEB - r);
        if (sobra > 0 && o.y < piso + 0.6) {
          const lado = Math.sign(Q.d), a = tang(i, Q.s), ca = Math.cos(a), sa = Math.sin(a);
          o.x -= lado * sobra * ca; o.z += lado * sobra * sa;
          const vl = o.vx * ca - o.vz * sa;
          if (vl * lado > 0) {
            o.vx -= 1.45 * vl * ca; o.vz += 1.45 * vl * sa;
            if (Math.abs(vl) > 2.5) bater(Math.abs(vl) * 0.5, o.cfg.som);
          }
        }
      }
      // caiu na agua: tchibum
      if (!noCais && piso === AGUA_Y && o.y <= AGUA_Y) {
        o.agua = true;
        bater(Math.min(8, Math.abs(o.vy) * 0.6 + 2), 'agua');
        o.vy = 0;
        continue;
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
  P.obst = obst; P.passoObst = passoObst;

  // ------------------------------------------------ grades de madeira na beirada (no lugar da corda): batida forte quebra
  // Cada trecho vira paineis de ~2 de comprimento (estaca + duas travessas + uma diagonal), todos num InstancedMesh so.
  // O main.js pergunta grade(u, lado) quando o carro encosta na beirada e chama quebraGrade() na pancada.
  const pecaU = (u) => {
    u = ((u % total) + total) % total;
    let lo = 0, hi = N - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (cum[mid] <= u) lo = mid; else hi = mid - 1; }
    return [lo, u - cum[lo]];
  };
  const D_GRADE = ZEB + 0.95, ALT_G = 0.95, PAINEL = 2.0;
  const paineis = [];
  const pecasG = [];                   // { mx, sx, sy, sz, cor }
  {
    const eZ = new THREE.Vector3(0, 0, 1), dir = new THREE.Vector3(), mid = new THREE.Vector3(), qq = new THREE.Quaternion(), es = new THREE.Vector3();
    const pt = (u, lado, y) => { const [i, s] = pecaU(u); const p = ponto(i, s, lado * D_GRADE); return new THREE.Vector3(p.x, alturaU(u) + y, p.z); };
    const tabua = (painel, a, b, larg, alt, cor) => {
      dir.subVectors(b, a); const comp = dir.length();
      qq.setFromUnitVectors(eZ, dir.normalize());
      mid.addVectors(a, b).multiplyScalar(0.5);
      painel.pecas.push(pecasG.length);
      pecasG.push({ mx: new THREE.Matrix4().compose(mid, qq, es.set(larg, alt, comp + 0.06)), sx: larg, sy: alt, sz: comp, cor });
    };
    const estaca = (painel, u, lado) => {
      const b = pt(u, lado, 0), [i, s] = pecaU(u);
      qq.setFromAxisAngle(eixoY, tang(i, s));
      b.y += (ALT_G + 0.1) / 2;
      painel.pecas.push(pecasG.length);
      pecasG.push({ mx: new THREE.Matrix4().compose(b, qq, es.set(0.2, ALT_G + 0.1, 0.2)), sx: 0.2, sy: ALT_G + 0.1, sz: 0.2, cor: 0x8a5428 });
    };
    for (const G of D.grades || []) {
      const n = Math.max(1, Math.round((G.u1 - G.u0) / PAINEL)), du = (G.u1 - G.u0) / n;
      for (let k = 0; k < n; k++) {
        const u0 = G.u0 + k * du, u1 = u0 + du;
        const painel = { lado: G.lado, u0, u1, quebrado: false, pecas: [] };
        estaca(painel, u0, G.lado);
        if (k === n - 1) estaca(painel, u1, G.lado);
        for (const y of [0.4, 0.8]) tabua(painel, pt(u0, G.lado, y), pt(u1, G.lado, y), 0.09, 0.17, 0xc98b4b);
        tabua(painel, pt(u0 + 0.12, G.lado, k % 2 ? 0.8 : 0.4), pt(u1 - 0.12, G.lado, k % 2 ? 0.4 : 0.8), 0.07, 0.13, 0xb37538);
        paineis.push(painel);
      }
    }
  }
  const matGrade = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.85, name: 'MAT_Grade' });
  const matGradeLasca = new THREE.MeshStandardMaterial({ color: 0xc08245, roughness: 0.85 });
  visual.material(matGrade); visual.material(matGradeLasca);
  const instG = pecasG.length ? new THREE.InstancedMesh(geoTabua, matGrade, pecasG.length) : null;
  const zeroMx = new THREE.Matrix4().makeScale(0, 0, 0), corG = new THREE.Color();
  const montaGrades = () => {
    if (!instG) return;
    pecasG.forEach((g, k) => { instG.setMatrixAt(k, g.mx); instG.setColorAt(k, corG.setHex(g.cor)); });
    for (const p of paineis) p.quebrado = false;
    instG.instanceMatrix.needsUpdate = true;
    if (instG.instanceColor) instG.instanceColor.needsUpdate = true;
  };
  if (instG) {
    instG.name = 'grades';
    instG.castShadow = true; instG.receiveShadow = true;
    montaGrades();
    instG.computeBoundingSphere();
    raiz.add(instG);
  }
  /** o painel de grade em u (na volta) do lado (+1 esquerda, -1 direita), ou null */
  P.grade = (u, lado) => {
    if (!paineis.length) return null;
    u = ((u % total) + total) % total;
    for (const p of paineis) if (p.lado === lado && u >= p.u0 - 0.05 && u <= p.u1 + 0.05) return p;
    return null;
  };
  /** quebra o painel (e os vizinhos): as tabuas voam para fora com a velocidade (vx, vz) do carro */
  const posL = new THREE.Vector3(), quatL = new THREE.Quaternion(), escL = new THREE.Vector3();
  P.quebraGrade = (painel, vx, vz, f) => {
    const um = (painel.u0 + painel.u1) / 2;
    for (const p of paineis) {
      if (p.quebrado || p.lado !== painel.lado || Math.abs((p.u0 + p.u1) / 2 - um) > PAINEL * 1.6) continue;
      p.quebrado = true;
      for (const k of p.pecas) {
        const g = pecasG[k];
        instG.setMatrixAt(k, zeroMx);
        g.mx.decompose(posL, quatL, escL);
        let ls = lascas.find((q) => !q.vivo);
        if (!ls) {
          const m = new THREE.Mesh(geoTabua, matGradeLasca);
          m.castShadow = true; m.receiveShadow = true;
          raiz.add(m);
          ls = { m, w: new THREE.Vector3(), v: new THREE.Vector3(), p: new THREE.Vector3() };
          lascas.push(ls);
        }
        ls.m.material = matGradeLasca;
        ls.m.scale.copy(escL);
        ls.m.quaternion.copy(quatL);
        ls.p.copy(posL);
        const r = 0.5 + Math.random() * 0.7, [i, s] = pecaU(um), a = tang(i, s);
        const fora = 3 + f * 0.25;                      // para fora da pista (o lado da grade)
        ls.v.set(vx * r + painel.lado * Math.cos(a) * fora + (Math.random() - 0.5) * 3, 2 + Math.random() * 3 + f * 0.2,
          vz * r - painel.lado * Math.sin(a) * fora + (Math.random() - 0.5) * 3);
        ls.w.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).multiplyScalar(8 + f);
        ls.m.position.copy(ls.p);
        ls.m.visible = true; ls.vivo = true; ls.t = 0; ls.agua = false; ls.r = Math.min(escL.x, escL.y) * 0.5;
      }
    }
    instG.instanceMatrix.needsUpdate = true;
  };
  P.reiniciaObst = () => { reiniciaTudo(); montaGrades(); };

  // ------------------------------------------------ casa de palafitas (tamanho real x K)
  const casa = new THREE.Group();
  casa.name = 'casa';
  casa.position.fromArray(D.casa.pos || [0, 0, 0]);
  casa.scale.setScalar(K);
  scene.add(casa);
  const casaM = modelo('SM_Casa');
  casaM.position.set(0, 0, 0);
  casa.add(casaM);
  P.casa = casa;
  if (CC && visual.casaSol) visual.casaSol(CC);
  if (CC) {
    // la dentro: a luz dos lampioes (quente, sem sombra) para o comodo nao ficar no breu
    for (const z of [-0.95, 0.5]) {
      const l = new THREE.PointLight(0xffc27a, 260, 34, 1.6);
      l.position.set(0, CC.teto - 0.25 * K, z * K);
      casa.parent.add(l);
      l.position.add(casa.position);
    }
  }

  // a agua do rio (superficie, cor por baixo d'agua e as causticas no fundo)
  // o trigal: os pes de trigo de cada canteiro, plantados aqui (cartoes com espiga, balancando no vento)
  P.trigal = criaTrigal(raiz, D.trigo, visual, visual.composer.renderer, tVento);

  if (visual.agua) P.agua = visual.agua(A, MAPA);

  const camPos = new THREE.Vector3();
  P.atualiza = (dt, camera) => {
    if (camera) camPos.copy(camera.position);
    filtraPerto(camPos, false);
    animaRio(dt, camPos);
  };
  filtraPerto(camPos.set(P.largada[0], 4, P.largada[1]), true);
  return P;
}
