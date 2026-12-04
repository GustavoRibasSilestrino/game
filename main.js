// Monster Caixa — a pista oficial: um circuito de cais em volta da casa de palafitas, no meio do rio.
// (index.html?teste abre a antiga pista de teste da suspensao.)
// O carrinho vem de assets/monster_caixa.glb (exportado do Blender com o rig da suspensao).
// Eixos do three.js aqui: X = esquerda do carro, Y = cima, Z = frente do carro.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { criarVisual, injeta, usaCSM, NIVEIS } from './visual.js';
import { carregarPista } from './pista.js';
import { Som } from './som.js';
import { Rivais } from './corrida.js';
import { Hud } from './hud.js';
import { Menu, CORES_CARRO } from './menu.js';
import { Vento, Nitro, materialChama } from './efeitos.js';

const $ = (id) => document.getElementById(id);
const QS = new URLSearchParams(location.search);
const TESTE = QS.has('teste');
const limita = (v, a, b) => Math.min(b, Math.max(a, v));
// Na pista oficial o carrinho entra pela metade do tamanho (cabem varios lado a lado). A suspensao continua
// calculada nas medidas do modelo: so o que encosta no mundo (posicao das rodas, altura do chao) passa por EC.
const EC = TESTE ? 1 : 0.5;

const canvas = $('jogo');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(TESTE ? 55 : 60, 1, 0.1, 600);
camera.position.set(0, 3.2, -8);

let visual = null;     // ceu, sol, sombras e pos-processamento da pista oficial
let pista = null;      // o circuito (quando carregar)
let sol = null;        // luz da pista de teste
const som = new Som();

// ------------------------------------------------------------- pista de teste
const sm = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const lombo = (d, h, w) => (Math.abs(d) < w ? h * Math.cos((Math.PI * d) / (2 * w)) ** 2 : 0);
const faixa = (x, x0, x1, e = 1) => sm(x0 - e, x0, x) * (1 - sm(x1, x1 + e, x));

/** altura do chao da pista de teste (a area em volta da largada e plana) */
function alturaTeste(x, z) {
  let h = 0;
  // lombadas inteiras (as duas rodas juntas)
  const c = faixa(x, -5, 5);
  if (c > 0) for (const z0 of [18, 24, 30, 36]) h += c * lombo(z - z0, 0.13, 1.1);
  // lombadas alternadas (uma roda de cada vez -> torce a suspensao)
  const a = faixa(x, 10, 20);
  if (a > 0) {
    const esq = sm(14.6, 15.4, x);
    for (const z0 of [18, 26, 34]) h += a * esq * lombo(z - z0, 0.14, 1.0);
    for (const z0 of [22, 30, 38]) h += a * (1 - esq) * lombo(z - z0, 0.14, 1.0);
  }
  // costela de vaca
  const w = faixa(x, -20, -10) * faixa(z, 16, 40, 2);
  if (w > 0) h += w * 0.045 * (0.5 + 0.5 * Math.sin((2 * Math.PI * z) / 1.5));
  // morro
  h += 2.4 * Math.exp(-((x * x) + (z - 72) ** 2) / (2 * 8 * 8));
  // rampa (cumeeira) atras da largada
  h += faixa(x, -12, 12, 3) * lombo(z + 30, 1.0, 5.5);
  // terreno irregular
  const r = faixa(x, 30, 60, 4) * faixa(z, 40, 80, 4);
  if (r > 0) h += r * (0.25 + 0.18 * Math.sin(x * 1.3) * Math.cos(z * 1.1) + 0.12 * Math.sin(x * 2.7 + 1.3) * Math.sin(z * 2.3));
  return h;
}
let altura = alturaTeste;      // na pista oficial vira a altura do circuito
const LIMITE = 120;

function cenarioTeste() {
  const CEU = 0x1d1136;
  scene.background = new THREE.Color(CEU);
  scene.fog = new THREE.Fog(CEU, 70, 230);
  scene.add(new THREE.HemisphereLight(0xcdbdff, 0x2a1848, 1.25));
  sol = new THREE.DirectionalLight(0xfff0dc, 2.7);
  sol.castShadow = true;
  sol.shadow.mapSize.set(2048, 2048);
  sol.shadow.camera.left = -14; sol.shadow.camera.right = 14;
  sol.shadow.camera.top = 14; sol.shadow.camera.bottom = -14;
  sol.shadow.camera.near = 1; sol.shadow.camera.far = 90;
  sol.shadow.bias = -0.0005;
  sol.shadow.normalBias = 0.03;
  scene.add(sol, sol.target);
  const contra = new THREE.DirectionalLight(0xb48cff, 0.9);
  contra.position.set(-20, 18, -25);
  scene.add(contra);

  const TAM = 260, SEG = 520;
  const geo = new THREE.PlaneGeometry(TAM, TAM, SEG, SEG);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, alturaTeste(p.getX(i), p.getZ(i)));
  geo.computeVertexNormals();
  // textura quadriculada: 1 ladrilho = 4 m (celulas de 2 m)
  const cv = document.createElement('canvas');
  cv.width = cv.height = 256;
  const g = cv.getContext('2d');
  g.fillStyle = '#2a1a52'; g.fillRect(0, 0, 256, 256);
  g.fillStyle = '#33205f'; g.fillRect(0, 0, 128, 128); g.fillRect(128, 128, 128, 128);
  g.strokeStyle = '#8f76e0'; g.lineWidth = 3;
  for (const v of [0, 128, 256]) { g.beginPath(); g.moveTo(v, 0); g.lineTo(v, 256); g.moveTo(0, v); g.lineTo(256, v); g.stroke(); }
  const tex = new THREE.CanvasTexture(cv);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(TAM / 4, TAM / 4);
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  tex.colorSpace = THREE.SRGBColorSpace;
  const chao = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: tex, roughness: 0.85 }));
  chao.receiveShadow = true;
  scene.add(chao);
  const fundo = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: 0x241646, roughness: 1 }));
  fundo.position.y = -0.03;
  scene.add(fundo);

  const placa = (texto, x, z, y = 6) => {
    const c2 = document.createElement('canvas');
    c2.width = 512; c2.height = 128;
    const g2 = c2.getContext('2d');
    g2.fillStyle = 'rgba(64,36,120,.92)';
    g2.beginPath(); g2.roundRect(4, 14, 504, 100, 50); g2.fill();
    g2.fillStyle = '#fff'; g2.font = '800 54px system-ui, sans-serif'; g2.textAlign = 'center'; g2.textBaseline = 'middle';
    g2.fillText(texto, 256, 66);
    const t = new THREE.CanvasTexture(c2);
    t.colorSpace = THREE.SRGBColorSpace;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, fog: true, depthWrite: false }));
    s.scale.set(5, 1.25, 1);
    s.position.set(x, alturaTeste(x, z) + y, z);
    scene.add(s);
  };
  placa('Lombadas', 0, 27);
  placa('Alternadas', 15, 28);
  placa('Costela', -15, 28);
  placa('Morro', 0, 72, 8);
  placa('Rampa', 0, -30, 7);
  placa('Terreno irregular', 45, 60, 6.5);
}

if (TESTE) cenarioTeste();
else visual = criarVisual(renderer, scene, camera);

// --------------------------------------------------------- materiais de papelao
const RUIDO = `
float mcHash(vec3 p){ p = fract(p * 0.3183099 + .1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float mcRuido(vec3 x){ vec3 i = floor(x); vec3 f = fract(x); f = f*f*(3.0-2.0*f);
  return mix(mix(mix(mcHash(i), mcHash(i+vec3(1,0,0)), f.x), mix(mcHash(i+vec3(0,1,0)), mcHash(i+vec3(1,1,0)), f.x), f.y),
             mix(mix(mcHash(i+vec3(0,0,1)), mcHash(i+vec3(1,0,1)), f.x), mix(mcHash(i+vec3(0,1,1)), mcHash(i+vec3(1,1,1)), f.x), f.y), f.z); }
`;
/** ondas do papelao (listras finas na altura) + manchas, calculadas na posicao do objeto */
function papelao(mat, forca = 1) {
  injeta(mat, 'papelao' + forca, (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vMcObj;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvMcObj = position;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vMcObj;\n' + RUIDO)
      .replace('#include <color_fragment>', `#include <color_fragment>
        float mcFase = vMcObj.y * 300.0;
        float mcOnda = sin(mcFase) * (1.0 - smoothstep(0.5, 2.5, fwidth(mcFase)));
        float mcMancha = mcRuido(vMcObj * 3.0) * 0.6 + mcRuido(vMcObj * 11.0) * 0.4;
        diffuseColor.rgb *= (0.90 + 0.10 * mcOnda * ${forca.toFixed(2)}) * mix(0.76, 1.10, mcMancha);`);
  });
}
/** borda cortada: furos escuros das flautas entre as duas capas (usa o UV feito no Blender) */
function corte(mat) {
  injeta(mat, 'corte', (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vMcCorte;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n#ifdef USE_UV\n vMcCorte = uv;\n#else\n vMcCorte = vec2(0.0);\n#endif');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vMcCorte;')
      .replace('#include <color_fragment>', `#include <color_fragment>
        float mcU = vMcCorte.x * 6.2831853;
        float mcDentro = step(0.2, vMcCorte.y) * step(vMcCorte.y, 0.8);
        float mcFuro = smoothstep(-0.35, -0.15, sin(mcU)) * mcDentro;
        mcFuro = mix(mcFuro, 0.55 * mcDentro, smoothstep(1.0, 3.0, fwidth(mcU)));
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.05, 0.028, 0.012), mcFuro * 0.9);`);
  });
  mat.defines = Object.assign({}, mat.defines, { USE_UV: '' });
}

// ------------------------------------------------------------------ carrinho
const carro = {
  pronto: false, x: 0, z: 0, psi: 0, v: 0, delta: 0, giro: 0,
  zc: 0, vzc: 0, th: 0, vth: 0, ph: 0, vph: 0, aLongS: 0, aLatS: 0, comp: [0, 0, 0, 0],
  pi: 0, sAnt: 0, noAr: 0, raspando: 0, pouso: 0, loop: null, par: null, aLat: 0,
  empX: 0, empZ: 0,        // empurrao de lado (a batida na beirada joga o carro de volta para a pista)
};
const MEIA_LARG = 1.32 * EC, MEIO_COMP = 1.75 * EC;       // a caixa do carro para as batidas
let ROOT, BODY, CENA_CARRO, rodas = [], eixos = [], miras = [];
let R = 0.605, ENTRE_EIXOS = 1.77;
const NEG_Z = new THREE.Vector3(0, 0, -1);
const va = new THREE.Vector3(), vb = new THREE.Vector3(), vx = new THREE.Vector3(), vy = new THREE.Vector3(), vz = new THREE.Vector3();
const mb = new THREE.Matrix4();
const loopPos = new THREE.Vector3(), loopQuat = new THREE.Quaternion();

function montaCarro(gltf) {
  const g = gltf.scene;
  scene.add(g);
  const N = (n) => g.getObjectByName(n);
  ROOT = N('ROOT'); BODY = N('BODY_CTRL'); CENA_CARRO = g;
  ROOT.scale.setScalar(EC);
  rodas = ['FL', 'FR', 'RL', 'RR'].map((k) => {
    const ctrl = N('WHEEL_CTRL_' + k);
    return { k, ctrl, spin: N('WHEEL_SPIN_' + k), steer: N('WHEEL_STEER_' + k), x: ctrl.position.x, zl: ctrl.position.z, alt: ctrl.position.y, vel: 0, ar: false };
  });
  R = rodas[0].ctrl.position.y;
  ENTRE_EIXOS = Math.abs(rodas[0].zl - rodas[2].zl);
  eixos = [{ no: N('AXLE_F'), e: rodas[0], d: rodas[1] }, { no: N('AXLE_R'), e: rodas[2], d: rodas[3] }];
  // molas, amortecedores, bracos e cardans: o glTF nao leva as "constraints" do Blender, entao refaco aqui
  g.traverse((o) => {
    if (o.name.startsWith('MNT_UP_')) {
      const t = o.name.slice(7), lo = N('MNT_LO_' + t);
      miras.push({ obj: N('Mola_' + t), alvo: lo, estica: true });
      miras.push({ obj: N('Amort_Corpo_' + t), alvo: lo, estica: false });
      miras.push({ obj: N('Amort_Haste_' + t), alvo: o, estica: false });
    } else if (o.name.startsWith('LNK_UP_')) {
      const t = o.name.slice(7);
      miras.push({ obj: N(t), alvo: N('LNK_LO_' + t), estica: true });
    }
  });
  miras = miras.filter((m) => m.obj && m.alvo);
  g.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true; o.receiveShadow = true;
    const nome = o.material.name;
    if (nome === 'Papelao' || nome === 'Papelao_Interno') papelao(o.material, 1);
    else if (nome.startsWith('Tinta') || nome.startsWith('Papel_')) papelao(o.material, 0.6);
    else if (nome === 'Papelao_Corte') corte(o.material);
    else usaCSM(o.material);
  });
  montaFogo();
  juntaCarro();
  if (TESTE) {
    // farois de verdade (so na pista de teste, que e de noite)
    for (const s of [1, -1]) {
      const f = new THREE.SpotLight(0xffc978, 60, 28, 0.6, 0.6, 1.4);
      f.position.set(s * 0.55, 1.4, 1.4);
      f.target.position.set(s * 0.7, 0.2, 9);
      BODY.add(f, f.target);
    }
  }
}

/**
 * O carro tem umas 200 pecas soltas; tudo o que anda junto com a carroceria (e nao estica nem gira) vira uma malha
 * so por material. Molas, amortecedores, bracos, rodas, eixos e a labareda do turbo continuam separados.
 */
function juntaCarro() {
  ROOT.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(BODY.matrixWorld).invert(), m = new THREE.Matrix4();
  const grupos = new Map(), tirar = [];
  BODY.traverse((o) => {
    if (!o.isMesh) return;
    for (let p = o.parent; p && p !== BODY; p = p.parent) if (/^(MNT_|LNK_)/.test(p.name) || p === fogo) return;
    if (miras.some((x) => x.obj === o)) return;
    m.multiplyMatrices(inv, o.matrixWorld);
    const g = o.geometry.clone().applyMatrix4(m);
    if (m.determinant() < 0 && g.index) {
      const a = g.index.array;
      for (let i = 0; i < a.length; i += 3) { const t = a[i + 1]; a[i + 1] = a[i + 2]; a[i + 2] = t; }
    }
    const chave = o.material.uuid + '|' + Object.keys(g.attributes).sort().join(',') + '|' + (g.index ? 'i' : 'n');
    if (!grupos.has(chave)) grupos.set(chave, { mat: o.material, geos: [] });
    grupos.get(chave).geos.push(g);
    tirar.push(o);
  });
  for (const o of tirar) o.parent.remove(o);
  for (const { mat, geos } of grupos.values()) {
    const geo = geos.length > 1 ? mergeGeometries(geos, false) : geos[0];
    if (!geo) continue;
    const me = new THREE.Mesh(geo, mat);
    me.castShadow = true; me.receiveShadow = true;
    BODY.add(me);
  }
}

const loader = new GLTFLoader();
// as pecas da pista vem comprimidas (Draco): o decodificador vem do CDN do Google
loader.setDRACOLoader(new DRACOLoader().setDecoderPath('https://www.gstatic.com/draco/versioned/decoders/1.5.7/'));
const txt = (t) => { $('carregando-txt').textContent = t; };
const pCarro = new Promise((ok, erro) => loader.load('assets/monster_caixa.glb', ok, (e) => {
  if (e.total && !pista) txt('Carregando o carrinho… ' + Math.round((100 * e.loaded) / e.total) + '%');
}, erro));
// os rivais usam o mesmo carro com as rodas em menos segmentos (de longe nao se ve diferenca; pesa bem menos)
const pRival = TESTE ? Promise.resolve(null) : new Promise((ok) => loader.load('assets/monster_caixa_rival.glb', ok, undefined, () => ok(null)));
const pPista = TESTE ? Promise.resolve(null)
  : carregarPista({ loader, scene, visual, aviso: (n, t) => txt(`Montando a pista… ${n}/${t}`) });
Promise.all([pCarro, pPista, pRival]).then(([gltf, p, gRival]) => {
  montaCarro(gltf);
  if (p) {
    pista = p; altura = p.altura; p.alcance(ALCANCE_Q[visual.nivel] || 1);
    let raizRival = ROOT;
    if (gRival) {
      gRival.scene.traverse((o) => {
        if (!o.isMesh) return;
        const nome = o.material.name;
        if (nome === 'Papelao' || nome === 'Papelao_Interno') papelao(o.material, 1);
        else if (nome.startsWith('Tinta') || nome.startsWith('Papel_')) papelao(o.material, 0.6);
        else if (nome === 'Papelao_Corte') corte(o.material);
        else usaCSM(o.material);
      });
      raizRival = gRival.scene.getObjectByName('ROOT');
    }
    rivais = new Rivais({ scene, pista, raizCarro: raizRival, escala: EC, R, pinta: (m, cor) => {
      const c = m.clone();
      c.color.lerp(new THREE.Color(cor), 0.72);
      papelao(c, 1);
      return c;
    } });
    if (visual) for (const r of rivais.lista) visual.prepara(r.raiz);
    hud.minimapa.monta(pontosMinimapa(), linhaMinimapa());
  }
  carro.pronto = true;
  if (pista) iniciaCorrida(); else reiniciar();
  $('carregando').classList.add('some');
  pintaCarro(corCarro);
  if (pista) abreMenu();
  else { hud.mostra(true); entraNoJogo(); }
}).catch((err) => {
  txt('Não consegui carregar o jogo (confira a pasta assets).');
  console.error(err);
  window.monsterErro = String(err && err.stack || err);
});

// -------------------------------------------------------------------- voltas
const volta = { n: 0, t0: null, ultima: null, melhor: Number(localStorage.getItem('monster-melhor')) || null, meio: false, rel: 0 };
let tJogo = 0;
const tempo = (t) => (t === null ? '–:––.––' : `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`);

function contaVolta() {
  const c = carro, T = pista.total;
  const rel = (pista.cum[c.pi] + c.sAnt - pista.uLinha + T) % T;        // quanto ja andou desde a linha de chegada
  const ant = volta.rel;
  volta.rel = rel;
  if (rel > T * 0.4 && rel < T * 0.6) volta.meio = true;
  if (ant > T * 0.9 && rel < T * 0.1) {                                  // cruzou a linha para a frente
    if (volta.t0 !== null && volta.meio) {
      volta.ultima = tJogo - volta.t0;
      if (volta.melhor === null || volta.ultima < volta.melhor) {
        volta.melhor = volta.ultima;
        localStorage.setItem('monster-melhor', volta.melhor.toFixed(3));
      }
    }
    if (volta.t0 === null || volta.meio) { volta.n++; volta.t0 = tJogo; }
    volta.meio = false;
  } else if (ant < T * 0.1 && rel > T * 0.9) volta.meio = false;         // voltou de re pela linha: nao vale
}

function reiniciar(lugar = null) {
  let [x, z, psi] = pista ? pista.largada : [0, 0, 0];
  if (pista && lugar) {
    const [i, s] = rivais.peca(lugar[0]);
    const pt = pista.ponto(i, s, lugar[1]);
    x = pt.x; z = pt.z; psi = pista.tang(i, s);
  }
  Object.assign(carro, { x, z, psi, v: 0, delta: 0, giro: 0, zc: 0, vzc: 0, th: 0, vth: 0, ph: 0, vph: 0, aLongS: 0, aLatS: 0,
    pi: 0, sAnt: 0, noAr: 0, raspando: 0, pouso: 0, loop: null, par: null, aLat: 0, empX: 0, empZ: 0, solto: 0 });
  Object.assign(queda, { on: false, pisca: 0, dy: 0, rx: 0, rz: 0 });
  if (CENA_CARRO) CENA_CARRO.visible = true;
  Object.assign(cam, { olhaYaw: 0, olhaPitch: 0, parado: 99, tremor: 0, pronta: false });
  Object.assign(turbo, { carga: 1, ativo: false, vazio: false, forca: 0 });
  if (pista) {
    carro.pi = pista.foco = Math.max(0, pista.acha(x, z, 0));
    carro.sAnt = pista.Q.s;
    if (!lugar) pista.reiniciaObst();
    Object.assign(volta, { n: 0, t0: null, ultima: null, meio: false });
    volta.rel = (pista.cum[carro.pi] + carro.sAnt - pista.uLinha + pista.total) % pista.total;
  }
  const h = altura(x, z) / EC;
  carro.zc = h;
  for (const r of rodas) { r.alt = h + R; r.vel = 0; r.ar = false; }
  aplicar();
  posicionarCamera(1);
}

// -------------------------------------------------------------------- corrida
// 8 carrinhos (o jogador e 7 rivais), 3 voltas. Largada em grid atras da linha, contagem 3-2-1-VAI!
let rivais = null;
const VOLTAS = 3, LUGAR_JOGADOR = 4;            // o jogador larga na 3a fila (5o lugar do grid)
const corrida = { estado: 'livre', t: 0, tempo: 0, pausa: false, fim: null, chegada: [], ultimaN: 0, resultadoEm: null };
/** os 8 lugares do grid (u na volta, d de lado), em fila dupla atras da linha de chegada */
function lugaresGrid() {
  const out = [];
  for (let k = 0; k < 8; k++) out.push([pista.uLinha - 5 - Math.floor(k / 2) * 6.5, k % 2 ? -1.9 : 1.9]);
  return out;
}
function iniciaCorrida() {
  const g = lugaresGrid();
  pista.reiniciaObst();
  reiniciar(g[LUGAR_JOGADOR]);
  rivais.grid(g.filter((_, k) => k !== LUGAR_JOGADOR));
  Object.assign(corrida, { estado: 'pronto', t: 3.6, tempo: 0, fim: null, chegada: [], ultimaN: 0, resultadoEm: null });
  hud.resultado(null);
  hud.contagem(null);
  if (tela.modo !== 'jogo') return;                  // no menu o grid fica parado esperando o Jogar
  if (interagiu) largada(); else hud.aviso('Aperte qualquer tecla para largar');
}
/** comeca a contagem (so depois do primeiro clique ou tecla: e quando o navegador deixa a musica tocar) */
let interagiu = false;
function largada() {
  if (tela.modo !== 'jogo') return;
  interagiu = true;
  if (corrida.estado !== 'pronto') return;
  corrida.estado = 'contagem'; corrida.t = 3.6;
  hud.contagem(3);
  trilha.toca(true);
}
/** o bipe da contagem (o do VAI e mais agudo e mais comprido) */
function bip(vai) {
  if (!som.ctx || som.ctx.state !== 'running' || !som.tom) return;
  const t = som.ctx.currentTime;
  som.tom(t, { tipo: 'triangle', f: vai ? 1320 : 660, vol: 0.32, dur: vai ? 0.55 : 0.2, destino: som.efeitos });
}
/** progresso de cada um (o que ja chegou fica na frente, pela ordem de chegada) */
function classifica() {
  const T = pista.total;
  const eu = { nome: 'Você', voce: true, prog: (volta.n - 1) * T + volta.rel, fim: corrida.fim, x: carro.x, z: carro.z };
  const todos = [eu, ...rivais.lista.map((r) => ({ nome: r.nome, voce: false, prog: rivais.progresso(r), fim: r.fim, x: r.x, z: r.z, cor: r.cor, r }))];
  todos.sort((a, b) => (a.fim !== null && b.fim !== null ? a.fim - b.fim : a.fim !== null ? -1 : b.fim !== null ? 1 : b.prog - a.prog));
  todos.forEach((t, i) => { t.pos = i + 1; });
  return todos;
}
function passoCorrida(dt) {
  if (!pista || !rivais) return;
  const c = carro;
  if (corrida.estado === 'pronto') { c.v = 0; }
  else if (corrida.estado === 'contagem') {
    const antes = Math.ceil(corrida.t);
    corrida.t -= dt;
    const agora = Math.ceil(corrida.t);
    if (agora !== antes && agora > 0) { hud.contagem(agora); bip(false); }
    if (corrida.t <= 0) {
      corrida.estado = 'correndo';
      hud.contagem('VAI!');
      bip(true);
      setTimeout(() => { if (corrida.estado === 'correndo') hud.contagem(null); }, 900);
    }
  } else if (corrida.estado === 'correndo' || corrida.estado === 'fim') corrida.tempo += dt;
  const correndo = corrida.estado === 'correndo' || corrida.estado === 'fim';
  const jog = { x: c.x, z: c.z, v: c.v, psi: c.psi, d: pista.Q && 0, u: pista.cum[c.pi] + c.sAnt, prog: (volta.n - 1) * pista.total + volta.rel };
  { const i = pista.acha(c.x, c.z, c.pi, 2); if (i >= 0) jog.d = pista.Q.d; }
  rivais.passo(dt, correndo, jog, (r) => pista.colideObst(r, MEIA_LARG, MEIO_COMP, r.y, (f, tipo) => som.batida(f * 0.5, tipo)));
  // voltas dos rivais: quem passa da ultima chega
  for (const r of rivais.lista) if (r.fim === null && r.voltas > VOLTAS && correndo) r.fim = corrida.tempo;
  // o jogador: avisos de volta e a chegada
  if (volta.n !== corrida.ultimaN && correndo) {
    corrida.ultimaN = volta.n;
    if (volta.n > VOLTAS && corrida.fim === null) {
      corrida.fim = corrida.tempo; corrida.estado = 'fim'; corrida.resultadoEm = 1.6;
      hud.aviso('Chegada!');
    } else if (volta.n === VOLTAS) hud.aviso('Última volta!');
    else if (volta.n > 1) hud.aviso(`Volta ${volta.n}/${VOLTAS}`);
  }
  if (corrida.resultadoEm !== null) {
    corrida.resultadoEm -= dt;
    if (corrida.resultadoEm <= 0) {
      corrida.resultadoEm = null;
      const lista = classifica().map((t) => {
        let tempoFinal = t.fim;
        if (tempoFinal === null) {                         // quem ainda nao chegou: estimativa pelo que falta
          const falta = VOLTAS * pista.total - t.prog;
          tempoFinal = corrida.tempo + Math.max(0, falta) / 19;
        }
        return { pos: t.pos, nome: t.nome, voce: t.voce, tempo: tempoFinal, melhor: t.voce ? volta.melhor : null };
      });
      lista.sort((a, b) => a.tempo - b.tempo);
      lista.forEach((t, i) => { t.pos = i + 1; });
      hud.resultado({ pos: lista.find((t) => t.voce).pos, total: lista.length, lista });
    }
  }
}
/** o jogador para as trombadas com os rivais: posicao, velocidade no mundo, e como aplicar empurrao e tranco nele */
const trombaJ = {
  x: 0, z: 0, y: 0, psi: 0, v: 0,
  velMundo() { const c = carro; return [Math.sin(c.psi) * c.v + c.empX, Math.cos(c.psi) * c.v + c.empZ]; },
  aplica(ex, ez, dvx, dvz) {
    const c = carro;
    c.x += ex; c.z += ez;
    if (dvx || dvz) {
      const f = dvx * Math.sin(c.psi) + dvz * Math.cos(c.psi);
      c.v += f;
      c.empX += dvx - f * Math.sin(c.psi); c.empZ += dvz - f * Math.cos(c.psi);
    }
  },
  bateu(forca) {
    som.batida(forca * 1.4, 'bloco');
    cam.tremor = Math.max(cam.tremor, Math.min(0.6, forca / 14));
    carro.vph += (Math.random() - 0.5) * Math.min(2, forca * 0.2);
  },
};
function jogadorTromba() {
  const c = carro;
  Object.assign(trombaJ, { x: c.x, z: c.z, y: c.zc * EC, psi: c.psi, v: c.v });
  return trombaJ;
}
/** pontos da linha do meio para o minimapa */
function pontosMinimapa() {
  const pts = [];
  for (let i = 0; i < pista.pecas.length; i++) {
    const n = Math.max(2, Math.ceil(pista.pecas[i].comp / 3));
    for (let j = 0; j < n; j++) {
      const s = (pista.pecas[i].comp * j) / n, pt = pista.ponto(i, s, 0);
      pts.push([pt.x, pt.z, pista.zona(pista.cum[i] + s)]);
    }
  }
  return pts;
}
function linhaMinimapa() {
  const [i, s] = rivais.peca(pista.uLinha);
  const pt = pista.ponto(i, s, 0);
  return [pt.x, pt.z];
}

// trilha sonora da corrida (o mp3 do jogador), em laco; o navegador so deixa tocar depois de um clique ou tecla
const trilha = {
  el: Object.assign(new Audio('assets/som/trilha.mp3'), { loop: true, preload: 'auto' }),
  quer: false, vol: Number(localStorage.getItem('monster-vol-musica') ?? 0.55),
  toca(sim) { this.quer = sim; this.el.volume = this.vol; this.tenta(); },
  tenta() {
    if (this.quer && !corrida.pausa && this.vol > 0) { if (this.el.paused) this.el.play().catch(() => {}); } else if (!this.el.paused) this.el.pause();
  },
};
let volEfeitos = Number(localStorage.getItem('monster-vol-efeitos') ?? 0.9);
const aplicaEfeitos = () => { if (som.mestre) som.mestre.gain.value = volEfeitos; };

// ------------------------------------------------------------------ menu inicial
// O jogo abre no menu, com a cena rodando atras: a camera passeia devagar sobre o grid de largada.
// Jogar comeca a contagem; a Garagem gira o carrinho de perto e troca a cor do papelao.
const tela = { modo: 'carregando', t: 0, giro: 0 };
const TOQUE = matchMedia('(pointer: coarse)').matches;
let corCarro = limita(Number(localStorage.getItem('monster-cor')) || 0, 0, CORES_CARRO.length - 1);
let matsPapelao = null;
/** pinta o papelao do carro do jogador (igual aos rivais: a cor misturada no papelao, que continua com a textura) */
function pintaCarro(i) {
  if (!ROOT) return;
  if (!matsPapelao) {
    matsPapelao = new Map();
    ROOT.traverse((o) => { if (o.isMesh && o.material.name === 'Papelao' && !matsPapelao.has(o.material)) matsPapelao.set(o.material, o.material.color.clone()); });
  }
  const cor = CORES_CARRO[i][1];
  for (const [m, base] of matsPapelao) {
    m.color.copy(base);
    if (cor !== null) m.color.lerp(new THREE.Color(cor), 0.72);
  }
}
const menu = new Menu({
  corAtual: corCarro,
  aoJogar: () => {
    menu.mostra(null);
    hud.modoMenu(false);
    hud.mostra(true);
    entraNoJogo();
    if (!TOQUE && canvas.requestPointerLock) travaMouse();
    largada();
  },
  aoConfig: () => hud.abreConfig(true),
  aoGaragem: (abrir) => { tela.modo = abrir ? 'garagem' : 'menu'; tela.giro = 0; menu.mostra(tela.modo); },
  aoCor: (i) => { corCarro = i; pintaCarro(i); localStorage.setItem('monster-cor', String(i)); },
  aoGirar: (dx) => { tela.giro += dx * 0.012; },
  aoSair: () => {
    tela.modo = 'tchau'; menu.mostra('tchau');
    trilha.toca(false);
    if (som.ctx) som.ctx.suspend();
    window.close();                         // so funciona se a aba foi aberta por script; senao fica a tela de tchau
  },
  aoVoltar: () => {
    tela.modo = 'menu'; menu.mostra('menu');
    if (som.ctx) som.ctx.resume();
    trilha.toca(true);
  },
});
function abreMenu() {
  tela.modo = 'menu'; tela.t = 0;
  if (document.pointerLockElement) document.exitPointerLock();
  document.body.classList.remove('correndo');
  $('toque').hidden = true;
  teclas.clear();
  hud.contagem(null);
  hud.modoMenu(true);
  menu.mostra('menu');
  trilha.toca(true);                        // a trilha ja toca no menu (depois do primeiro clique ou tecla)
}
function entraNoJogo() {
  tela.modo = 'jogo';
  cam.pronta = true;
  if (TOQUE) $('toque').hidden = false;
  else document.body.classList.add('correndo');       // corrida no teclado: some o ponteiro do mouse
}
/** a camera do menu: de tras e do alto, balancando devagar; na garagem, girando bem perto do carro */
function cameraMenu(dt) {
  const c = carro;
  tela.t += dt;
  const corpo = c.zc * EC;
  let ang, incl, dist;
  if (tela.modo === 'garagem') {
    alvoCam.set(c.x, corpo + 0.45, c.z);
    ang = c.psi + 2.4 + tela.t * 0.3 + tela.giro; incl = 0.3; dist = 3.4;
  } else {
    const f = 4.5;
    alvoCam.set(c.x + Math.sin(c.psi) * f, corpo + 1.2, c.z + Math.cos(c.psi) * f);
    ang = c.psi + Math.PI + 0.32 * Math.sin(tela.t * 0.11); incl = 0.4 + 0.05 * Math.sin(tela.t * 0.07); dist = 12;
  }
  posCam.set(alvoCam.x + Math.sin(ang) * Math.cos(incl) * dist, alvoCam.y + Math.sin(incl) * dist, alvoCam.z + Math.cos(ang) * Math.cos(incl) * dist);
  posCam.y = Math.max(posCam.y, altura(posCam.x, posCam.z) + 0.4);
  if (tela.modo === 'garagem') alvoCam.y -= 0.5;            // olha abaixo do carro: ele fica acima do painel de cores
  const k = tela.t < 0.05 ? 1 : 1 - Math.exp(-2.2 * dt);
  camera.position.lerp(posCam, k);
  olhoCam.lerp(alvoCam, k);
  camera.up.set(0, 1, 0);
  camera.lookAt(olhoCam);
  cam.yaw = c.psi; cam.base = corpo;
  if (sol) { sol.position.set(c.x + 16, 30, c.z - 12); sol.target.position.set(c.x, 0, c.z); }
}

// ------------------------------------------------------------------ controles
const teclas = new Set();
const cam = { modo: 0, incl: 0.30, dist: TESTE ? 8.5 : 5.6,          // a camera so muda na tecla C
  yaw: 0, base: 0, olhaYaw: 0, olhaPitch: 0, parado: 99, tremor: 0, zoom: 1, pronta: false };
const MODOS = ['perseguição', 'de perto (suspensão)', 'de cima'];
let qualAuto = !TESTE && !QS.get('q') && !localStorage.getItem('monster-graficos');
const hud = new Hud({
  nivelGraficos: QS.get('q') || localStorage.getItem('monster-graficos') || 'ultra',
  volMusica: Number(localStorage.getItem('monster-vol-musica') ?? 0.55),
  volEfeitos: Number(localStorage.getItem('monster-vol-efeitos') ?? 0.9),
  modoCamera: 0,
  aoMudar: (chave, valor) => {
    if (chave === 'graficos') qualidade(valor, true);
    else if (chave === 'musica') { trilha.vol = valor; trilha.el.volume = valor; localStorage.setItem('monster-vol-musica', valor); trilha.tenta(); }
    else if (chave === 'efeitos') { volEfeitos = valor; localStorage.setItem('monster-vol-efeitos', valor); aplicaEfeitos(); }
    else if (chave === 'camera') { cam.modo = valor; }
    else if (chave === 'pausa') {
      corrida.pausa = !!valor; teclas.clear(); trilha.tenta();
      if (valor && document.pointerLockElement) document.exitPointerLock();
      if (som.ctx) { if (valor) som.ctx.suspend(); else som.ctx.resume(); }
    } else if (chave === 'recomeca') { if (pista) iniciaCorrida(); }
    else if (chave === 'menu') { if (pista) { abreMenu(); iniciaCorrida(); } }
    else if (chave === 'fechaResultado') { hud.resultado(null); }
  },
});
const ALCANCE_Q = { ultra: 1, alto: 0.8, leve: 0.6 };      // ate onde aparecem corais, plantas e arvores em cada nivel
function rotulo() {
  if (hud && hud.config) hud.config({ graficos: visual ? visual.nivel : 'alto', camera: cam.modo });
}
function qualidade(q, manual) {
  if (!visual || !NIVEIS.includes(q)) return;
  visual.qualidade(q);
  if (pista) pista.alcance(ALCANCE_Q[q]);
  if (manual) { qualAuto = false; localStorage.setItem('monster-graficos', q); }
  rotulo();
}
addEventListener('keydown', (e) => {
  if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
  som.inicia();
  som.ligaMusica(trilha.el);
  trilha.tenta();
  if (tela.modo !== 'jogo') {                          // no menu as teclas nao chegam ao carro
    if (e.code === 'Escape' && hud.configAberta) hud.abreConfig(false);
    return;
  }
  if (pista && rivais && e.code !== 'Escape') largada();
  if (e.repeat) return;
  teclas.add(e.code);
  if (e.code === 'Escape' && pista) { hud.abreConfig(!hud.configAberta); return; }
  if (corrida.pausa) return;
  if (e.code === 'KeyR') { if (pista) iniciaCorrida(); else reiniciar(); }
  if (e.code === 'KeyC') { cam.modo = (cam.modo + 1) % MODOS.length; rotulo(); }
  if (e.code === 'KeyG' && visual) qualidade(NIVEIS[(NIVEIS.indexOf(visual.nivel) + 1) % NIVEIS.length], true);
});
addEventListener('keyup', (e) => teclas.delete(e.code));
addEventListener('blur', () => teclas.clear());
addEventListener('pointerdown', () => { som.inicia(); som.ligaMusica(trilha.el); trilha.tenta(); if (pista && rivais && !corrida.pausa) largada(); });
// olhar em volta com o mouse: mexeu, a camera gira em volta do carro; 3 s parado, ela volta para tras dele
canvas.addEventListener('click', () => { if (tela.modo === 'jogo' && !TOQUE && !TESTE && canvas.requestPointerLock && document.pointerLockElement !== canvas) travaMouse(); });
/** prende o mouse no jogo (alguns navegadores recusam: tudo bem, o jogo segue sem prender) */
function travaMouse() {
  try { const p = canvas.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch { /* sem trava */ }
}
addEventListener('mousemove', (e) => {
  if (TOQUE || !carro.pronto || tela.modo !== 'jogo') return;
  const mx = e.movementX || 0, my = e.movementY || 0;
  if (Math.abs(mx) + Math.abs(my) < 1) return;
  cam.olhaYaw -= mx * 0.0052;
  cam.olhaPitch = limita(cam.olhaPitch + my * 0.0035, -0.24, 0.95);
  cam.parado = 0;
});
// com o mouse preso, o Esc do navegador so solta o mouse: ja abre as configuracoes no mesmo toque
let travado = false;
document.addEventListener('pointerlockchange', () => {
  const agora = document.pointerLockElement === canvas;
  if (travado && !agora && pista && tela.modo === 'jogo' && !corrida.pausa && !hud.configAberta) hud.abreConfig(true);
  travado = agora;
});
addEventListener('wheel', (e) => { cam.zoom = limita(cam.zoom * (e.deltaY > 0 ? 1.08 : 1 / 1.08), 0.7, 2.2); }, { passive: true });
for (const b of document.querySelectorAll('#toque button')) {
  const k = b.dataset.k;
  const liga = (e) => { e.preventDefault(); som.inicia(); teclas.add(k); b.classList.add('on'); };
  const desliga = (e) => { e.preventDefault(); teclas.delete(k); b.classList.remove('on'); };
  b.addEventListener('pointerdown', liga);
  b.addEventListener('pointerup', desliga);
  b.addEventListener('pointercancel', desliga);
  b.addEventListener('pointerleave', desliga);
}
const tem = (...ks) => ks.some((k) => teclas.has(k));

// --------------------------------------------------------------------- fisica
const VMAX = TESTE ? 12 : 22, VRE = TESTE ? 5 : 7, ACEL = TESTE ? 7 : 12, FREIO = TESTE ? 14 : 24, ARRASTO = 1.0;
const ESTERCO = THREE.MathUtils.degToRad(TESTE ? 21 : 17), V_ESTERCO = TESTE ? 9 : 6;   // o volante fecha com a velocidade
// turbo (segurando Shift): mais forca e um teto mais alto enquanto a carga dura; solta e ela volta a encher devagar
const TURBO = { VMAX: TESTE ? 18 : 33, ACEL: 15, GASTA: 0.34, ENCHE: 0.12, MIN: 0.15 };
const turbo = { carga: 1, ativo: false, vazio: false, forca: 0 };
const K = 26, AMORT_C = 1.1, AMORT_R = 4.6,   // mola macia; amortecedor frouxo na batida e firme na volta
   I_TH = 0.75, I_PH = 0.30, XS = 0.60, BATENTE = 0.10, CURSO = -0.14;
const DESLOC = [-0.4, -0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3, 0.4];
const GRAV = TESTE ? 24 : 24;   // gravidade de verdade na escala do carrinho: nos morros e rampas ele voa alto e cai longe
const LADEIRA = TESTE ? 6.0 : 10.5;   // o quanto a subida segura e a descida empurra
const ADERE = 29;          // aceleracao de lado que os pneus aguentam no plano (acima disso o carro sai de frente)
const GRAV_LOOP = 4;        // o quanto a subida do loop segura o carro
const GRAV_PAR = 5;         // e o quanto a parede segura (a pista de brinquedo "gruda" o carrinho)
const MEIA_PAR = 2.84;      // ate onde o meio do carro vai de lado na pista da parede
const volta2pi = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/** acelerador, freio e arrasto (igual no chao e dentro do loop) */
function motor(dt, acel, ladeira) {
  const c = carro;
  const teto = turbo.ativo ? TURBO.VMAX : VMAX, antes = c.v;
  if (tem('Space')) {
    const dv = FREIO * 1.3 * dt;
    c.v = Math.abs(c.v) <= dv ? 0 : c.v - Math.sign(c.v) * dv;
  } else if (acel > 0 || turbo.ativo) {
    // o motor puxa menos quanto mais rapido o carro ja vai; o turbo empurra por cima disso
    if (c.v < -0.1) c.v += FREIO * dt;
    else c.v += (ACEL * Math.max(0.25, 1 - 0.55 * c.v / VMAX) * (acel > 0 ? 1 : 0) + (turbo.ativo ? TURBO.ACEL : 0)) * dt;
  } else if (acel < 0) c.v -= (c.v > 0.3 ? FREIO : ACEL * 0.7) * dt;
  else { c.v -= c.v * Math.min(1, ARRASTO * dt); if (Math.abs(c.v) < 0.03 && Math.abs(ladeira) < 0.02) c.v = 0; }
  if (!tem('Space')) c.v -= LADEIRA * ladeira * dt;
  // acabou o turbo: a velocidade a mais vai embora aos poucos (sem tranco)
  if (c.v > teto) c.v = antes > teto ? Math.min(c.v, Math.max(teto, antes - ((antes - teto) * 1.4 + 1.5) * dt)) : teto;
  c.v = Math.max(-VRE, c.v);
}

/** Shift segurado liga o turbo (se houver carga); soltar desliga. Gastou tudo: so volta depois de soltar e encher um pouco. */
function passoTurbo(dt, acel) {
  const c = carro;
  const quer = tem('ShiftLeft', 'ShiftRight') && !tem('Space') && acel >= 0 && c.v > -0.5;
  if (!tem('ShiftLeft', 'ShiftRight')) turbo.vazio = false;
  if (turbo.ativo && (!quer || turbo.carga <= 0)) { turbo.ativo = false; if (turbo.carga <= 0) turbo.vazio = true; }
  else if (!turbo.ativo && quer && !turbo.vazio && turbo.carga >= TURBO.MIN) turbo.ativo = true;
  turbo.carga = turbo.ativo ? Math.max(0, turbo.carga - TURBO.GASTA * dt) : Math.min(1, turbo.carga + TURBO.ENCHE * dt);
  turbo.forca += ((turbo.ativo ? 1 : 0) - turbo.forca) * Math.min(1, (turbo.ativo ? 8 : 3) * dt);
}

function passo(dt) {
  const c = carro;
  const acel = (tem('KeyW', 'ArrowUp') ? 1 : 0) - (tem('KeyS', 'ArrowDown') ? 1 : 0);
  const vira = (tem('KeyA', 'ArrowLeft') ? 1 : 0) - (tem('KeyD', 'ArrowRight') ? 1 : 0);
  if (c.loop) { passoLoop(dt, acel); return; }
  if (c.par) { passoParede(dt, acel, vira); return; }
  const v0 = c.v;
  const sn = Math.sin(c.psi), cs = Math.cos(c.psi);
  const noAr = pista !== null && c.noAr === 4;      // as quatro rodas no ar: sem motor, sem freio e sem volante
  // ladeira: a gravidade puxa o carro
  let ladeira;
  if (pista) ladeira = limita((rodas[0].alt + rodas[1].alt - rodas[2].alt - rodas[3].alt) / (2 * ENTRE_EIXOS), -0.7, 0.7);
  else {
    const hf = altura(c.x + sn * ENTRE_EIXOS / 2, c.z + cs * ENTRE_EIXOS / 2);
    const hr = altura(c.x - sn * ENTRE_EIXOS / 2, c.z - cs * ENTRE_EIXOS / 2);
    ladeira = (hf - hr) / ENTRE_EIXOS;
  }
  if (!noAr) motor(dt, acel, ladeira);
  const aLong = noAr ? 0 : (c.v - v0) / dt + LADEIRA * ladeira;
  const dmax = ESTERCO / (1 + Math.abs(c.v) / V_ESTERCO);
  c.delta += (vira * dmax - c.delta) * Math.min(1, 9 * dt);
  let wz = noAr ? 0 : (c.v / (ENTRE_EIXOS * EC)) * Math.tan(c.delta);
  if (pista && wz !== 0) {
    // os pneus seguram menos no alto dos morros (o carro fica leve), na subida e com roda no ar: sai de frente
    const u = pista.cum[c.pi] + c.sAnt, h = 1.6;
    const kv = (pista.alturaU(u + h) - 2 * pista.alturaU(u) + pista.alturaU(u - h)) / (h * h);
    const leve = limita((GRAV + c.v * c.v * kv) / GRAV, 0.12, 1.4);
    const adere = ADERE * leve * (1 - 0.55 * Math.max(0, ladeira)) * (1 - 0.22 * c.noAr) * (turbo.ativo ? 0.85 : 1);
    const wmax = adere / Math.max(1, Math.abs(c.v));
    if (Math.abs(wz) > wmax) { wz = Math.sign(wz) * wmax; c.saindo = 1; } else c.saindo = Math.max(0, (c.saindo || 0) - dt * 3);
  }
  c.psi += wz * dt;
  const xa = c.x, za = c.z;
  c.x += Math.sin(c.psi) * c.v * dt + c.empX * dt;
  c.z += Math.cos(c.psi) * c.v * dt + c.empZ * dt;
  const solta = Math.exp(-5.5 * dt);
  c.empX *= solta; c.empZ *= solta;
  if (pista) paredes(dt, xa, za);
  else if (Math.abs(c.x) > LIMITE || Math.abs(c.z) > LIMITE) {
    c.x = Math.min(LIMITE, Math.max(-LIMITE, c.x)); c.z = Math.min(LIMITE, Math.max(-LIMITE, c.z)); c.v *= 0.5;
  }
  c.giro += (c.v * dt) / (R * EC);
  const aLat = c.v * wz;
  c.aLat = aLat;
  // a carroceria sente a aceleracao aos poucos (sem tranco) e so um pouco: empina/inclina de leve
  const suave = Math.min(1, dt / 0.22);
  c.aLongS += (Math.max(-9, Math.min(9, aLong)) - c.aLongS) * suave;
  c.aLatS += (Math.max(-10, Math.min(10, aLat)) - c.aLatS) * suave;
  suspensao(dt, c.loop !== null || c.par !== null);
}

/** muros de blocos, guarda-corpos, funil, entrada do loop e da pista que sobe a parede */
function paredes(dt, xa, za) {
  const c = carro, M = pista.M;
  let i = pista.acha(c.x, c.z, c.pi, 4);
  if (i < 0) i = pista.acha(c.x, c.z, c.pi);
  if (i < 0) { c.x = xa; c.z = za; c.v *= -0.3; return; }
  let s = pista.Q.s, d = pista.Q.d;
  const p = pista.pecas[i];
  // a faixa da esquerda leva para dentro do loop
  if (p.tipo === 'Loop' && i === c.pi && c.v > 0 && c.sAnt < M.LOOP_ZC && s >= M.LOOP_ZC && d > 0.9) {
    c.loop = { i, th: 0, e: limita(d - M.LOOP_X, -0.6, 0.6) };
    pista.loop(i, 0, c.loop.e, loopPos, loopQuat);
    c.zc -= M.NIVEL / EC;
    c.pi = pista.foco = i; c.sAnt = s;
    return;
  }
  // a pista deita na parede: dali em diante o carro anda preso nela (entra por baixo ou, de re, por cima)
  if (p.trilho) {
    const comeco = s < M.L_PAREDE / 2;
    c.par = { i, s: comeco ? Math.max(0.01, s) : M.S_PAREDE - Math.max(0.01, M.L_PAREDE - s), e: limita(d, -MEIA_PAR, MEIA_PAR), ty: 0 };
    c.par.ty = pista.trilho(i, c.par.s, c.par.e, loopPos, loopQuat);
    c.zc -= loopPos.y / EC;
    c.pi = pista.foco = i; c.sAnt = s;
    return;
  }
  // de re nao da para subir de volta na rampa: o fim dela e um degrau
  const ant = pista.pecas[(i + pista.pecas.length - 1) % pista.pecas.length];
  if (ant.tipo === 'Rampa' && c.v < 0 && s < 1.7 && c.zc * EC < p.y + M.NIVEL + 0.6) {
    const pt = pista.ponto(i, 1.7, d);
    c.x = pt.x; c.z = pt.z; s = 1.7;
    if (c.v < -1) som.batida(-c.v, 'bloco');
    c.v = 0;
  }
  const L = pista.limites(i, s);
  const sobra = d > L.max ? d - L.max : d < L.min ? d - L.min : 0;
  c.solto = Math.max(0, (c.solto || 0) - dt);
  if (sobra !== 0 && beiradaAberta(i, s, d, sobra, dt)) {
    c.solto = 0.5;
    if (Math.abs(d) > M.MURO + 0.15) { comecaQueda(Math.sign(d)); return; }       // passou da beirada do cais: la vai ele
    c.pi = pista.foco = i; c.sAnt = s;
    return;
  }
  if (sobra !== 0 && c.solto > 0) {
    // voltou do pulo (ou da grade quebrada) por cima do cais, mas fora da faixa: escorrega de volta sem tranco
    const a = pista.tang(i, s), k = sobra * Math.min(1, 14 * dt);
    c.x -= k * Math.cos(a); c.z += k * Math.sin(a);
    c.pi = pista.foco = i; c.sAnt = s;
    return;
  }
  if (sobra !== 0) {
    if (Math.abs(sobra) > 0.8) {
      // um degrau nos limites (arco do loop, fim do funil): e uma batida de frente
      c.x = xa; c.z = za;
      if (Math.abs(c.v) > 1) som.batida(Math.abs(c.v), 'bloco');
      c.v *= -0.25;
      return;
    }
    const a = pista.tang(i, s), ca = Math.cos(a), sa = Math.sin(a);
    c.x -= sobra * ca; c.z += sobra * sa;                // empurra de volta para dentro
    const e = volta2pi(c.psi - a);
    const vl = c.v * Math.sin(e) + (c.empX * ca - c.empZ * sa);     // velocidade de lado (para a esquerda)
    if (vl * sobra > 0) {
      if (c.raspando <= 0) {                             // a pancada de chegada
        const forte = Math.abs(vl);
        if (forte > 3.2) {
          // pancada de verdade: o carro quica de volta, o nariz vira para longe da beirada, a carroceria chacoalha
          som.batida(forte * 1.7, 'muro');
          const lado = Math.sign(sobra);                     // +1 = bateu na beirada da esquerda
          const volta = Math.min(14, forte * 0.62);
          c.empX = -lado * ca * volta; c.empZ = lado * sa * volta;
          c.psi -= lado * Math.sign(c.v || 1) * Math.min(0.35, forte * 0.025);
          c.vph += lado * Math.min(3.5, forte * 0.22);
          c.vzc += Math.min(2.2, forte * 0.12);
          c.vth -= Math.min(1.5, forte * 0.06);
          cam.tremor = Math.max(cam.tremor, Math.min(1, forte / 14));
          if (pista.faisca) pista.faisca(c.x - lado * ca * MEIA_LARG, c.z + lado * sa * MEIA_LARG, c.zc * EC, forte);
          c.v *= 1 - 0.45 * Math.min(1, Math.abs(Math.sin(e)) * 1.6);
        } else {
          if (forte > 0.8) som.batida(forte * 1.6, 'bloco');
          c.v *= 1 - 0.55 * Math.min(1, Math.abs(Math.sin(e)) * 1.4);
        }
      }
      const e2 = Math.abs(e) > Math.PI / 2 ? e - Math.sign(e) * Math.PI : e;      // alinha com a pista (de frente ou de re)
      c.psi -= e2 * Math.min(1, 7 * dt);
      c.v -= c.v * Math.min(1, 0.9 * dt);
      c.raspando = 0.12;
    }
  }
  c.pi = pista.foco = i; c.sAnt = s;
}

// ------------------------------------------------- sair da pista: grade quebrada, pulo torto, queda no rio
const QUEBRA_GRADE = 5.0;      // velocidade de lado que arrebenta a grade de madeira (abaixo disso ela segura)
const SOBREVOO = 0.9;          // a que altura acima do cais o carro passa por cima da beirada (pulo torto)
const T_QUEDA = 2.0, T_PISCA = 1.6;
const queda = { on: false, t: 0, vx: 0, vy: 0, vz: 0, dy: 0, rx: 0, rz: 0, wx: 0, wz: 0, agua: false, u: 0, pisca: 0 };

/** a beirada deixa o carro passar? (grade quebrada agora ou antes, ou ele vem voando alto por cima) */
function beiradaAberta(i, s, d, sobra, dt) {
  const c = carro, u = pista.cum[i] + s, lado = Math.sign(sobra);
  if (pista.zona(u) || queda.pisca > 0) return false;             // no tunel e na casa as paredes sao de verdade
  const baixo = (Math.min(rodas[0].alt, rodas[1].alt, rodas[2].alt, rodas[3].alt) - R) * EC;
  if (c.noAr === 4 && baixo > pista.alturaU(u) + SOBREVOO) return true;
  const g = pista.grade ? pista.grade(u, lado) : null;
  if (!g) return false;
  if (g.quebrado) return true;
  const a = pista.tang(i, s), ca = Math.cos(a), sa = Math.sin(a);
  const vl = c.v * Math.sin(volta2pi(c.psi - a)) + (c.empX * ca - c.empZ * sa);
  if (vl * lado < QUEBRA_GRADE) return false;
  // a pancada arrebenta a grade: as tabuas voam para fora e o carro segue reto para o rio
  pista.quebraGrade(g, Math.sin(c.psi) * c.v + c.empX, Math.cos(c.psi) * c.v + c.empZ, Math.abs(vl));
  som.batida(Math.abs(vl) * 1.6, 'quebra');
  som.batida(Math.abs(vl), 'madeira');
  cam.tremor = Math.max(cam.tremor, 0.55);
  c.v *= 0.85;
  return true;
}

/** o carro saiu do cais: dali em diante ele so cai (com giro), faz tchibum e afunda; 2 s depois volta para a pista */
function comecaQueda(lado) {
  const c = carro;
  const vx = Math.sin(c.psi) * c.v + c.empX, vz = Math.cos(c.psi) * c.v + c.empZ;
  const a = pista.tang(c.pi, c.sAnt);
  // um empurrao minimo para fora (senao ele escorrega rente a beirada)
  const fora = vx * lado * Math.cos(a) - vz * lado * Math.sin(a);
  const extra = Math.max(0, 2.5 - fora);
  Object.assign(queda, {
    on: true, t: 0, agua: false, dy: 0, rx: c.th, rz: -c.ph,
    vx: vx + lado * Math.cos(a) * extra, vz: vz - lado * Math.sin(a) * extra, vy: Math.max(-2, c.vzc * EC + 0.6),
    wx: 1.2 + Math.random() * 1.2, wz: lado * (2.2 + Math.random() * 1.5),
    u: pista.cum[c.pi] + c.sAnt - 3,
  });
  c.v = 0; c.delta = 0; c.empX = c.empZ = 0; c.th = c.ph = c.vth = c.vph = c.vzc = 0;
  for (const r of rodas) r.desc = r.alt - c.zc;             // as rodas caem presas na carroceria
}

function passoQueda(dt) {
  const c = carro, q = queda;
  q.t += dt;
  const y = q.dy + c.zc * EC;                                   // altura da carroceria no mundo
  const terra = pista.terreno(c.x, c.z);
  if (!q.agua) {
    q.vy -= GRAV * dt;
    c.x += q.vx * dt; c.z += q.vz * dt; q.dy += q.vy * dt;
    q.rx += q.wx * dt; q.rz += q.wz * dt;
    if (terra < pista.AGUA_Y && y < pista.AGUA_Y) {
      // tchibum
      q.agua = true;
      q.vy *= 0.2; q.vx *= 0.5; q.vz *= 0.5;
      som.batida(Math.min(10, 3 + Math.abs(q.vy) * 0.8), 'agua');
      if (pista.respingo) pista.respingo(c.x, c.z, Math.abs(q.vy));
      cam.tremor = Math.max(cam.tremor, 0.3);
    } else if (terra >= pista.AGUA_Y && y < terra + 0.4) {
      // caiu na margem: quica e para
      q.dy = terra + 0.4 - c.zc * EC;
      if (q.vy < -3) som.batida(-q.vy, 'bloco');
      q.vy = Math.max(0, -q.vy * 0.25);
      q.vx *= 0.4; q.vz *= 0.4; q.wx *= 0.3; q.wz *= 0.3;
    }
  } else {
    // na agua: freia, afunda devagar e vai com a correnteza
    const k = Math.exp(-2.5 * dt);
    q.vx *= k; q.vz *= k; q.wx *= k; q.wz *= k;
    q.vy += (-0.7 - q.vy) * Math.min(1, 3 * dt);
    c.x += q.vx * dt; c.z += q.vz * dt; q.dy += q.vy * dt;
    q.rx += q.wx * dt; q.rz += q.wz * dt;
  }
  for (const r of rodas) { r.alt = c.zc + r.desc; r.vel = 0; r.ar = true; }
  c.aLongS = c.aLatS = c.aLat = 0;
  if (q.t >= T_QUEDA) voltaParaPista();
}

/** de volta ao meio da pista (um pouco antes de onde saiu), piscando por um tempinho: sem batida com ninguem */
function voltaParaPista() {
  const c = carro;
  const [i, s] = rivais.peca(queda.u);
  const pt = pista.ponto(i, s, 0);
  Object.assign(c, { x: pt.x, z: pt.z, psi: pista.tang(i, s), v: 0, delta: 0, vzc: 0, th: 0, vth: 0, ph: 0, vph: 0, aLongS: 0, aLatS: 0,
    pi: i, sAnt: s, noAr: 0, raspando: 0, pouso: 0, loop: null, par: null, aLat: 0, empX: 0, empZ: 0, solto: 0 });
  pista.foco = i;
  const h = altura(c.x, c.z) / EC;
  c.zc = h;
  for (const r of rodas) { r.alt = h + R; r.vel = 0; r.ar = false; }
  Object.assign(queda, { on: false, dy: 0, rx: 0, rz: 0, pisca: T_PISCA });
  cam.pronta = false;
}

/** a camera para no lugar e acompanha a queda com os olhos */
function cameraQueda(dt) {
  const y = queda.dy + carro.zc * EC;
  va.set(carro.x, Math.max(y, pista.AGUA_Y - 0.6) + 0.4, carro.z);
  olhoCam.lerp(va, 1 - Math.exp(-6 * dt));
  camera.lookAt(olhoCam);
}

/** dentro do loop o carro anda preso ao trilho: th vai de 0 (entrada) a 2pi (saida, na faixa da direita) */
function passoLoop(dt, acel) {
  const c = carro, L = c.loop, M = pista.M;
  motor(dt, acel, 0);
  c.v -= GRAV_LOOP * Math.sin(L.th) * dt;
  c.v = limita(c.v, -VMAX, VMAX);
  L.th += (c.v / M.R_LOOP) * dt;
  c.delta += (0 - c.delta) * Math.min(1, 9 * dt);
  c.giro += (c.v * dt) / (R * EC);
  const p = pista.pecas[L.i];
  if (L.th >= 2 * Math.PI || L.th <= 0) {
    const frente = L.th > 0;
    const pt = pista.ponto(L.i, M.LOOP_ZC + (frente ? 0.05 : -0.05), (frente ? -M.LOOP_X : M.LOOP_X) + L.e);
    c.x = pt.x; c.z = pt.z; c.psi = p.giro; c.sAnt = M.LOOP_ZC + (frente ? 0.05 : -0.05);
    c.zc += M.NIVEL / EC;
    for (const r of rodas) { r.alt = M.NIVEL / EC + R; r.vel = 0; r.ar = false; }
    c.loop = null;
    return;
  }
  pista.loop(L.i, L.th, L.e, loopPos, loopQuat);
  c.x = loopPos.x; c.z = loopPos.z; c.psi = p.giro;
  c.aLongS *= 1 - Math.min(1, dt / 0.22);
  c.aLatS *= 1 - Math.min(1, dt / 0.22);
  c.aLat = 0;
  suspensao(dt, true);
}

/** na pista da parede o carro tambem anda preso: s vai de 0 a S_PAREDE (sobe ate a janela, ou desce dela) */
function passoParede(dt, acel, vira) {
  const c = carro, L = c.par, M = pista.M, N = pista.pecas.length;
  motor(dt, acel, 0);
  if (!tem('Space')) c.v -= GRAV_PAR * L.ty * dt;
  c.v = limita(c.v, -VMAX, VMAX);
  L.s += c.v * dt;
  L.e = limita(L.e + vira * 2.4 * dt * Math.min(1, Math.abs(c.v) / 3) * Math.sign(c.v || 1), -MEIA_PAR, MEIA_PAR);
  c.delta += (vira * ESTERCO * 0.35 - c.delta) * Math.min(1, 9 * dt);
  c.giro += (c.v * dt) / (R * EC);
  if (L.s >= M.S_PAREDE || L.s <= 0) {
    // saiu: volta a rodar solto na peca vizinha (a de cima ou a de baixo)
    const frente = L.s > 0;
    const j = (L.i + (frente ? 1 : N - 1)) % N;
    const s = frente ? 0.02 : pista.pecas[j].comp - 0.02;
    const pt = pista.ponto(j, s, L.e);
    c.x = pt.x; c.z = pt.z; c.psi = pt.giro;
    c.pi = pista.foco = j; c.sAnt = s;
    const h = pista.altura(c.x, c.z) / EC;
    c.zc += h;
    for (const r of rodas) { r.alt = h + R; r.vel = 0; r.ar = false; }
    c.par = null;
    return;
  }
  L.ty = pista.trilho(L.i, L.s, L.e, loopPos, loopQuat);
  c.x = loopPos.x; c.z = loopPos.z; c.psi = pista.pecas[L.i].giro;
  c.aLongS *= 1 - Math.min(1, dt / 0.22);
  c.aLatS *= 1 - Math.min(1, dt / 0.22);
  c.aLat = 0;
  suspensao(dt, true);
}

/** cada roda segue o chao (ou cai, no ar); a carroceria e uma massa sobre 4 molas com amortecedor */
function suspensao(dt, presa) {
  const c = carro;
  const s2 = Math.sin(c.psi), c2 = Math.cos(c.psi);
  let Fz = 0, Tth = 0, Tph = 0, ar = 0;
  rodas.forEach((r, i) => {
    let alt;
    if (presa) { alt = R; r.vel = 0; r.ar = false; }
    else {
      const wx = c.x + EC * (r.x * c2 + r.zl * s2), wzp = c.z + EC * (-r.x * s2 + r.zl * c2);
      let alvo = -1e9;
      for (const o of DESLOC) alvo = Math.max(alvo, altura(wx + s2 * o * EC, wzp + c2 * o * EC) / EC + Math.sqrt(R * R - o * o));
      if (pista) {
        // a roda nao cai mais rapido que a gravidade: no fim da rampa ela voa
        const g = GRAV / EC;
        const queda = r.alt + (r.vel - g * dt) * dt;
        if (queda > alvo + 1e-4) { r.vel -= g * dt; alt = queda; r.ar = true; ar++; }
        else {
          if (r.ar && r.vel < -4 / EC) c.pouso = Math.max(c.pouso, -r.vel * EC);
          r.vel = Math.min((alvo - r.alt) / dt, 17 / EC);       // a rampa joga a roda para cima (e o carro decola)
          alt = alvo; r.ar = false;
        }
      } else { r.vel = (alvo - r.alt) / dt; alt = alvo; }
    }
    r.alt = alt;
    const yb = -r.zl, xs = Math.sign(r.x) * XS;
    const comp = (alt - R) - (c.zc + yb * c.th - xs * c.ph);
    const dcomp = r.vel - (c.vzc + yb * c.vth - xs * c.vph);
    let F = K * comp + (dcomp > 0 ? AMORT_C : AMORT_R) * dcomp;
    if (comp > BATENTE) F += 700 * (comp - BATENTE) + 4 * Math.max(dcomp, 0);
    if (comp < CURSO) F += 900 * (comp - CURSO);
    Fz += F; Tth += F * yb; Tph += F * -xs;
    c.comp[i] = comp;
  });
  c.noAr = ar;
  Tth += -c.aLongS * 0.40;
  Tph += -c.aLatS * 0.14;
  c.vzc += Fz * dt; c.zc += c.vzc * dt;
  c.vth += (Tth / I_TH) * dt; c.th += c.vth * dt;
  c.vph += (Tph / I_PH) * dt; c.ph += c.vph * dt;
  if (!Number.isFinite(c.zc + c.th + c.ph + c.x + c.z)) reiniciar();
}

function aplicar() {
  const c = carro;
  if (c.loop || c.par) { ROOT.position.copy(loopPos); ROOT.quaternion.copy(loopQuat); }
  else if (queda.on) {
    // caindo: gira em volta do meio da carroceria (nao do chao)
    ROOT.rotation.set(queda.rx, c.psi, queda.rz, 'YXZ');
    const h = (c.zc + 0.6) * EC;
    va.set(0, h, 0).applyQuaternion(ROOT.quaternion);
    ROOT.position.set(c.x, queda.dy + h, c.z).sub(va);
  } else { ROOT.position.set(c.x, 0, c.z); ROOT.rotation.set(0, c.psi, 0, 'XYZ'); }
  BODY.position.set(0, c.zc, 0);
  BODY.rotation.set(c.th, 0, -c.ph, 'ZYX');
  for (const r of rodas) {
    r.ctrl.position.y = r.alt;
    r.spin.rotation.x = c.giro;
    if (r.steer) r.steer.rotation.y = c.delta;
  }
  ROOT.updateMatrixWorld(true);
  // eixos rigidos: ficam no meio das duas rodas e inclinam junto
  vz.setFromMatrixColumn(ROOT.matrixWorld, 2).normalize();
  for (const e of eixos) {
    if (!e.no) continue;
    e.e.ctrl.getWorldPosition(va); e.d.ctrl.getWorldPosition(vb);
    e.no.position.copy(va).add(vb).multiplyScalar(0.5);
    e.no.scale.setScalar(EC);                      // o eixo fica fora do ROOT: tem de encolher junto com o carro (senao a ponta fura a calota)
    vx.copy(va).sub(vb).normalize();
    vy.crossVectors(vz, vx).normalize();
    va.crossVectors(vx, vy);
    e.no.quaternion.setFromRotationMatrix(mb.makeBasis(vx, vy, va));
    e.no.updateMatrixWorld(true);
  }
  // molas esticam, amortecedores e bracos apontam para o outro lado
  for (const m of miras) {
    m.alvo.getWorldPosition(va);
    m.obj.parent.worldToLocal(va).sub(m.obj.position);
    const comp = va.length();
    if (comp < 1e-5) continue;
    m.obj.quaternion.setFromUnitVectors(NEG_Z, va.multiplyScalar(1 / comp));
    m.obj.scale.set(1, 1, m.estica ? comp : 1);
  }
}

// --------------------------------------------------------------------- camera
// A camera nunca fica parada: anda junto com o carro. O rumo e a altura que ela segue sao suavizados (o quique das
// molas e as batidas nao chegam nela), o mouse gira ela em volta do carro e, 3 s sem mexer, ela volta para tras dele.
const alvoCam = new THREE.Vector3(), posCam = new THREE.Vector3(), olhoCam = new THREE.Vector3();
const cimaAlvo = new THREE.Vector3(0, 1, 0), tremCam = new THREE.Vector3();
const giraPara = (a, b, k) => a + volta2pi(b - a) * k;
function posicionarCamera(k, dt = 1 / 60) {
  const c = carro, e = TESTE ? 1 : 0.6;
  const preso = c.loop || c.par;
  const corpo = preso ? loopPos.y : c.zc * EC;
  if (!cam.pronta || k >= 1) { cam.yaw = c.psi; cam.base = corpo; cam.pronta = true; }
  // rumo e altura suaves (o carro balanca, a camera nao)
  cam.yaw = giraPara(cam.yaw, c.psi + (c.v < -2 ? 0 : 0), 1 - Math.exp(-3.6 * dt));
  cam.base += (corpo - cam.base) * (1 - Math.exp(-(c.noAr === 4 ? 3.5 : 6.5) * dt));
  // o mouse: depois de 3 s parado, a camera volta sozinha
  cam.parado += dt;
  if (cam.parado > 3) {
    const v = 1 - Math.exp(-2.6 * dt);
    cam.olhaYaw -= volta2pi(cam.olhaYaw) * v; cam.olhaPitch -= cam.olhaPitch * v;
    if (Math.abs(cam.olhaYaw) < 1e-3) cam.olhaYaw = 0;
  }
  alvoCam.set(c.x, cam.base + 1.35 * e, c.z);
  const rapido = Math.min(1, Math.abs(c.v) / VMAX);
  let ang = cam.yaw + Math.PI + cam.olhaYaw, incl = cam.incl + cam.olhaPitch;
  let dist = cam.dist * cam.zoom * (TESTE ? 1 : 1 + 0.1 * rapido + 0.08 * turbo.forca);
  if (cam.modo === 1) { ang = cam.yaw + Math.PI * 0.62 + cam.olhaYaw; incl = 0.12 + cam.olhaPitch; dist *= 0.7; alvoCam.y = cam.base + 0.9 * e; }
  if (cam.modo === 2) { incl = 1.32; dist *= 1.9; }
  if (c.loop && cam.modo !== 2) {                 // no loop a camera vai para o lado de fora, para o arco nao tapar o carro
    const pt = pista.ponto(c.loop.i, pista.M.LOOP_ZC, 0);
    alvoCam.set(pt.x, pista.M.NIVEL + pista.M.R_LOOP * 0.95, pt.z).lerp(loopPos, 0.35);
    ang = c.psi + Math.PI + 1.05; incl = 0.2; dist = 15;
  }
  if (c.par) {
    vz.set(0, 0, 1).applyQuaternion(loopQuat); vy.set(0, 1, 0).applyQuaternion(loopQuat); vx.set(1, 0, 0).applyQuaternion(loopQuat);
    alvoCam.copy(loopPos).addScaledVector(vy, 0.8);
    if (cam.modo === 2) posCam.copy(alvoCam).addScaledVector(vy, dist).addScaledVector(vz, -0.5);
    else if (cam.modo === 1) posCam.copy(alvoCam).addScaledVector(vx, -dist * 0.8).addScaledVector(vz, -dist * 0.5).addScaledVector(vy, dist * 0.25);
    else posCam.copy(alvoCam).addScaledVector(vz, -dist * Math.cos(incl)).addScaledVector(vy, dist * Math.sin(incl) + 0.6);
    posCam.y = Math.max(posCam.y, 0.5);
    cimaAlvo.copy(cam.modo === 2 ? vz : vy);
  } else {
    cimaAlvo.set(0, 1, 0);
    posCam.set(alvoCam.x + Math.sin(ang) * Math.cos(incl) * dist, alvoCam.y + Math.sin(incl) * dist, alvoCam.z + Math.cos(ang) * Math.cos(incl) * dist);
    const zona = pista ? pista.zona(pista.cum[c.pi] + c.sAnt) : null;
    if (zona && cam.modo !== 2) prendeCamera(zona);
    else posCam.y = Math.max(posCam.y, altura(posCam.x, posCam.z) + 0.6 * e);
    if (visual && visual.camNoTunel) visual.camNoTunel(zona === 'tunel' && posCam.y < pista.AGUA_Y);
  }
  // tremida curta so nas pancadas fortes
  cam.tremor *= Math.exp(-7 * dt);
  if (cam.tremor > 0.01) {
    const t = tJogo * 31;
    tremCam.set(Math.sin(t * 1.3), Math.sin(t * 1.7 + 1), Math.sin(t * 1.1 + 2)).multiplyScalar(0.22 * cam.tremor);
    posCam.add(tremCam);
  }
  if (k >= 1) camera.position.copy(posCam); else camera.position.lerp(posCam, 1 - Math.exp(-14 * dt));
  camera.up.lerp(cimaAlvo, Math.min(1, k * 2.5)).normalize();
  if (k >= 1) olhoCam.copy(alvoCam); else olhoCam.lerp(alvoCam, 1 - Math.exp(-18 * dt));
  camera.lookAt(olhoCam);
  if (sol) {
    sol.position.set(c.x + 16, 30, c.z - 12);
    sol.target.position.set(c.x, 0, c.z);
  }
}

/** dentro do tunel a camera fica dentro do tubo; na casa, entre as paredes (e passa pela porta) */
function prendeCamera(zona) {
  const i = pista.acha(posCam.x, posCam.z, carro.pi, 4);
  if (i < 0) return;
  const s = pista.Q.s;
  let d = pista.Q.d;
  const piso = pista.alturaU(pista.cum[i] + s);
  if (zona === 'tunel') {
    const R = pista.tunelR;
    d = limita(d, -(R - 1.6), R - 1.6);
    const teto = piso + Math.sqrt(Math.max(1, R * R - d * d)) - 1.1;
    const y = limita(posCam.y, piso + 0.9, teto);
    const pt = pista.ponto(i, s, d);
    posCam.set(pt.x, y, pt.z);
  } else {
    const C = pista.casaCaixa;
    const dentro = posCam.x > C.x0 && posCam.x < C.x1 && posCam.z > C.z0 && posCam.z < C.z1;
    const lim = dentro ? (C.x1 - C.x0) / 2 - 2.5 : 4.2;
    d = limita(d, -lim, lim);
    const pt = pista.ponto(i, s, d);
    posCam.set(pt.x, limita(posCam.y, piso + 0.9, dentro ? C.teto - 2 : C.piso + 15), pt.z);
  }
}

/** a lente abre com a velocidade e mais ainda no turbo (sensacao de velocidade) */
let fovCSM = camera.fov;
function lente(dt) {
  if (TESTE) return;
  const alvo = 60 + 5 * Math.min(1, Math.abs(carro.v) / TURBO.VMAX) + 5 * turbo.forca;
  const novo = camera.fov + (alvo - camera.fov) * Math.min(1, 3 * dt);
  if (Math.abs(novo - camera.fov) < 0.01) return;
  camera.fov = novo;
  camera.updateProjectionMatrix();
  if (visual && Math.abs(camera.fov - fovCSM) > 0.75) { visual.csm.updateFrustums(); fovCSM = camera.fov; }
}

/** labareda azul e laranja saindo do escapamento enquanto o turbo esta ligado */
let fogo = null;
function montaFogo() {
  const esc = BODY.getObjectByName('Escapamento');
  if (!esc) return;
  ROOT.updateMatrixWorld(true);
  const caixa = new THREE.Box3().setFromObject(esc).applyMatrix4(BODY.matrixWorld.clone().invert());
  const tam = caixa.getSize(new THREE.Vector3()), meio = caixa.getCenter(new THREE.Vector3());
  const empe = tam.y > tam.z * 1.3;                     // cano para cima (de caminhao) ou para tras
  const r = limita(Math.min(tam.x, empe ? tam.z : tam.y) * 1.4, 0.11, 0.22);    // a labareda abre bem mais que o cano
  fogo = new THREE.Group();
  fogo.position.set(meio.x, empe ? caixa.max.y : meio.y, empe ? meio.z : caixa.min.z);
  if (!empe) fogo.rotation.x = -Math.PI / 2;            // o cone nasce apontando para cima: deita para tras
  const camada = (raio, comp, cor, ponta) => {
    // o cone do three.js tem a ponta em +y: sobe meio comprimento e a base fica no cano, com a ponta para fora
    const geo = new THREE.ConeGeometry(raio, comp, 14, 1, true).translate(0, comp / 2, 0);
    const m = new THREE.Mesh(geo, materialChama(cor, ponta, tChama));
    m.castShadow = false;
    fogo.add(m);
    return m;
  };
  camada(r * 1.35, r * 15, [3.4, 1.5, 0.35], [2.2, 0.35, 0.04]);     // por fora: laranja que vira vermelho na ponta
  camada(r * 0.72, r * 9, [1.1, 2.3, 5.5], [2.6, 1.6, 3.4]);         // miolo: azul quente que vira lilas
  fogo.visible = false;
  BODY.add(fogo);
  // clarao na boca do cano (da camera de tras a labareda vem de frente: e o clarao que aparece)
  const cv = document.createElement('canvas');
  cv.width = cv.height = 64;
  const g = cv.getContext('2d');
  const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.22, 'rgba(150,210,255,0.95)');
  gr.addColorStop(0.5, 'rgba(255,150,50,0.5)'); gr.addColorStop(1, 'rgba(255,90,0,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  clarao = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, fog: false }));
  clarao.material.color.setRGB(2.2, 2.2, 2.2);
  clarao.position.copy(fogo.position).add(new THREE.Vector3(0, empe ? r * 2 : 0, empe ? 0 : -r * 2));
  clarao.userData.r = r;
  clarao.visible = false;
  BODY.add(clarao);
  if (visual) visual.semAO.push(fogo, clarao);
  nitro = new Nitro(scene, visual);
  vento = new Vento(scene, visual);
}
let clarao = null, nitro = null, vento = null;
const tChama = { value: 0 };
const efBoca = new THREE.Vector3(), efDir = new THREE.Vector3(), efVel = new THREE.Vector3(), efPos = new THREE.Vector3();
/** a labareda do turbo, as fagulhas e a fumaca que ficam para tras, e os riscos de vento da velocidade */
function chama(dt = 1 / 60) {
  if (!fogo) return;
  const c = carro, f = queda.on ? 0 : turbo.forca;
  tChama.value = (tChama.value + dt) % 600;
  fogo.visible = clarao.visible = f > 0.03;
  if (fogo.visible) {
    const tremor = 0.85 + Math.random() * 0.3;
    fogo.scale.set(0.85 + 0.3 * f, f * tremor, 0.85 + 0.3 * f);
    fogo.children[1].scale.y = 0.85 + Math.random() * 0.25;
    for (const m of fogo.children) m.material.uniforms.uF.value = 0.75 + 0.25 * f;
    clarao.scale.setScalar(clarao.userData.r * (7 + 3 * Math.random()) * f);
  }
  if (!nitro) return;
  // velocidade do carro no mundo (as particulas herdam um pouco dela)
  efVel.set(Math.sin(c.psi) * c.v + c.empX, c.vzc * EC, Math.cos(c.psi) * c.v + c.empZ);
  fogo.getWorldPosition(efBoca);
  efDir.setFromMatrixColumn(fogo.matrixWorld, 1).normalize();
  const alturaPx = visual ? visual.composer.renderTarget1.height : renderer.domElement.height;
  nitro.atualiza(dt, efBoca, efDir, efVel, f, camera, alturaPx);
  // o vento: aparece acima de meia velocidade, mais forte acelerando e no turbo
  const rapido = Math.abs(c.v) / VMAX, pe = tem('KeyW', 'ArrowUp') ? 1 : 0.35;
  const forcaVento = c.v > 0 && !queda.on ? Math.min(1, Math.max(0, (rapido - 0.5) / 0.45) * pe + f * 0.7) : 0;
  efPos.set(c.x, c.zc * EC, c.z);
  vento.atualiza(dt, efPos, efVel, tela.modo === 'jogo' ? forcaVento : 0, camera);
}

// ----------------------------------------------------------------------- laco
function ajustar() {
  const w = innerWidth, h = innerHeight;
  if (visual) { visual.tamanho(w, h); return; }
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
addEventListener('resize', ajustar);
if (visual) visual.qualidade(NIVEIS.includes(QS.get('q')) ? QS.get('q') : NIVEIS.includes(localStorage.getItem('monster-graficos')) ? localStorage.getItem('monster-graficos') : 'ultra');
ajustar();
rotulo();

let textoVolta = '';
/** anda dt segundos de jogo (fisica, camera, painel e som) */
function avanca(dt) {
  const c = carro;
  if (!c.pronto) return;
  if (corrida.pausa) { if (pista) pista.atualiza(0, camera); return; }
  tJogo += dt;
  aplicaEfeitos();
  passoCorrida(dt);
  if (corrida.estado === 'contagem' || corrida.estado === 'pronto') { teclas.delete('KeyW'); teclas.delete('ArrowUp'); teclas.delete('KeyS'); teclas.delete('ArrowDown'); c.v = 0; }
  passoTurbo(dt, (tem('KeyW', 'ArrowUp') ? 1 : 0) - (tem('KeyS', 'ArrowDown') ? 1 : 0));
  const n = Math.max(1, Math.ceil(dt / (1 / 240)));
  for (let i = 0; i < n; i++) {
    if (queda.on) {
      passoQueda(dt / n);
      if (queda.on) { pista.passoObst(dt / n, c, MEIA_LARG, MEIO_COMP, 1e9, (f, tipo) => som.batida(f, tipo)); continue; }
    }
    passo(dt / n);
    if (pista) {
      const preso = c.loop || c.par;
      const baixo = preso ? 1e9 : (Math.min(rodas[0].alt, rodas[1].alt, rodas[2].alt, rodas[3].alt) - R) * EC;
      pista.passoObst(dt / n, c, MEIA_LARG, MEIO_COMP, baixo, (f, tipo) => som.batida(f, tipo));
      if (!preso) contaVolta();
      c.raspando -= dt / n;
    }
  }
  if (rivais && pista) {
    if (!queda.on && queda.pisca <= 0) rivais.trombadas(jogadorTromba());
    const cp = camera.position;
    for (const r of rivais.lista) {
      const d2 = (r.x - cp.x) ** 2 + (r.z - cp.z) ** 2;
      r.raiz.visible = d2 < 200 * 200;
      const sombra = d2 < 75 * 75;
      if (sombra !== r.sombra) { r.sombra = sombra; r.raiz.traverse((o) => { if (o.isMesh) o.castShadow = sombra; }); }
    }
  }
  aplicar();
  if (queda.pisca > 0) {
    // voltou para a pista: pisca um pouco antes de ficar firme
    queda.pisca -= dt;
    CENA_CARRO.visible = queda.pisca <= 0 || Math.floor(queda.pisca * 14) % 2 === 0;
  }
  if (tela.modo !== 'jogo') cameraMenu(dt);
  else if (queda.on) cameraQueda(dt);
  else posicionarCamera(0, dt);
  lente(dt);
  chama(dt);
  if (pista) pista.atualiza(dt, camera);
  if (visual && visual.ambiente) visual.ambiente(dt);
  // painel
  passoPainel(c);
  // som
  if (c.pouso > 0) { som.pouso(c.pouso); c.pouso = 0; }
  const acel = (tem('KeyW', 'ArrowUp') ? 1 : 0) - (tem('KeyS', 'ArrowDown') ? 1 : 0);
  const noAr = pista !== null && c.noAr === 4;
  let freio = 0;
  if (!noAr && !c.loop && !c.par) {
    if (tem('Space') && Math.abs(c.v) > 1) freio = 1;
    else if (acel * c.v < 0 && Math.abs(c.v) > 1.5) freio = 0.6;
    freio = Math.max(freio, Math.min(0.8, (Math.abs(c.aLat) - 8.5) / 5));
  }
  som.atualiza({ v: c.v, vmax: VMAX, acel: turbo.ativo ? 1 : acel, freio: Math.max(0, freio), raspa: c.raspando > 0 ? Math.min(1, Math.abs(c.v) / 7) : 0, noAr, turbo: turbo.forca }, dt);
  som.buzina(tem('KeyH'));
  if (som.ambiente) som.ambiente(pista && !c.loop && !c.par ? pista.zona(pista.cum[c.pi] + c.sAnt) : null);
}

// ------------------------------------------------------------------ painel
const MARCHAS = [0, 0.19, 0.36, 0.55, 0.76];
function passoPainel(c) {
  const kmh = Math.abs(c.v) * 3.6 / EC;
  let marcha = 1;
  const x = Math.abs(c.v) / VMAX;
  for (let m = 0; m < MARCHAS.length; m++) if (x > MARCHAS[m]) marcha = m + 1;
  hud.velocidade(Math.round(kmh), c.v < -0.5 ? 'R' : marcha, Math.min(1, Math.abs(c.v) / TURBO.VMAX));
  hud.turbo(turbo.carga, turbo.ativo);
  if (!pista || !rivais) return;
  const todos = classifica();
  const eu = todos.find((t) => t.voce);
  hud.posicao(eu.pos, todos.length);
  hud.classificacao(todos.map((t) => ({ pos: t.pos, nome: t.nome, voce: t.voce })));
  hud.volta(Math.max(1, Math.min(VOLTAS, volta.n)), VOLTAS);
  hud.tempo(corrida.fim !== null ? corrida.fim : corrida.tempo);
  hud.melhorVolta(volta.melhor);
  hud.minimapa.desenha({ x: c.x, z: c.z, psi: c.psi }, rivais.lista.map((r) => ({ x: r.x, z: r.z, cor: '#' + r.cor.toString(16).padStart(6, '0') })));
}

function desenha(t) {
  if (visual) visual.render(t); else renderer.render(scene, camera);
}

// se o computador nao der conta, baixa os graficos sozinho (a tecla G escolhe na mao)
const medida = { soma: 0, n: 0 };
function mede(dt) {
  if (!qualAuto || !visual || !carro.pronto || document.hidden || dt > 0.2) return;
  medida.soma += dt; medida.n++;
  if (medida.n < 90) return;
  const media = medida.soma / medida.n;
  medida.soma = medida.n = 0;
  const i = NIVEIS.indexOf(visual.nivel);
  if (media > 1 / 34 && i < NIVEIS.length - 1) qualidade(NIVEIS[i + 1], false);
  else qualAuto = media > 1 / 50;        // esta folgado: nao mexe mais
}

let antes = performance.now();
function quadro(agora) {
  const bruto = (agora - antes) / 1000;
  antes = agora;
  mede(bruto);
  avanca(Math.min(0.05, bruto));
  desenha(agora / 1000);
  requestAnimationFrame(quadro);
}
requestAnimationFrame(quadro);

// para depurar pelo console
window.monster = { THREE, tela, menu, get rivais() { return rivais; }, corrida, hud, carro, queda, altura: (x, z) => altura(x, z), reiniciar, teclas, avanca, desenha, volta, som, get pista() { return pista; }, visual, scene, camera, renderer };
