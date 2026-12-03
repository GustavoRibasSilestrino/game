// Monster Caixa — pista de teste fora do Blender.
// O carrinho vem de assets/monster_caixa.glb (exportado do Blender com o rig da suspensao).
// Eixos do three.js aqui: X = esquerda do carro, Y = cima, Z = frente do carro.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const $ = (id) => document.getElementById(id);
const canvas = $('jogo');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;

const CEU = 0x1d1136;
const scene = new THREE.Scene();
scene.background = new THREE.Color(CEU);
scene.fog = new THREE.Fog(CEU, 70, 230);

const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 600);
camera.position.set(0, 3.2, -8);

scene.add(new THREE.HemisphereLight(0xcdbdff, 0x2a1848, 1.25));
const sol = new THREE.DirectionalLight(0xfff0dc, 2.7);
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

// ------------------------------------------------------------------ terreno
const sm = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const lombo = (d, h, w) => (Math.abs(d) < w ? h * Math.cos((Math.PI * d) / (2 * w)) ** 2 : 0);
const faixa = (x, x0, x1, e = 1) => sm(x0 - e, x0, x) * (1 - sm(x1, x1 + e, x));

/** altura do chao em qualquer ponto (a area em volta da largada e plana) */
function altura(x, z) {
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

const LIMITE = 120;
{
  const TAM = 260, SEG = 520;
  const geo = new THREE.PlaneGeometry(TAM, TAM, SEG, SEG);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, altura(p.getX(i), p.getZ(i)));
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
}

function placa(texto, x, z, y = 6) {
  const cv = document.createElement('canvas');
  cv.width = 512; cv.height = 128;
  const g = cv.getContext('2d');
  g.fillStyle = 'rgba(64,36,120,.92)';
  g.beginPath(); g.roundRect(4, 14, 504, 100, 50); g.fill();
  g.fillStyle = '#fff'; g.font = '800 54px system-ui, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(texto, 256, 66);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, fog: true, depthWrite: false }));
  s.scale.set(5, 1.25, 1);
  s.position.set(x, altura(x, z) + y, z);
  scene.add(s);
}
placa('Lombadas', 0, 27);
placa('Alternadas', 15, 28);
placa('Costela', -15, 28);
placa('Morro', 0, 72, 8);
placa('Rampa', 0, -30, 7);
placa('Terreno irregular', 45, 60, 6.5);

// --------------------------------------------------------- materiais de papelao
const RUIDO = `
float mcHash(vec3 p){ p = fract(p * 0.3183099 + .1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float mcRuido(vec3 x){ vec3 i = floor(x); vec3 f = fract(x); f = f*f*(3.0-2.0*f);
  return mix(mix(mix(mcHash(i), mcHash(i+vec3(1,0,0)), f.x), mix(mcHash(i+vec3(0,1,0)), mcHash(i+vec3(1,1,0)), f.x), f.y),
             mix(mix(mcHash(i+vec3(0,0,1)), mcHash(i+vec3(1,0,1)), f.x), mix(mcHash(i+vec3(0,1,1)), mcHash(i+vec3(1,1,1)), f.x), f.y), f.z); }
`;
/** ondas do papelao (listras finas na altura) + manchas, calculadas na posicao do objeto */
function papelao(mat, forca = 1) {
  mat.onBeforeCompile = (sh) => {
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
  };
  mat.customProgramCacheKey = () => 'papelao' + forca;
}
/** borda cortada: furos escuros das flautas entre as duas capas (usa o UV feito no Blender) */
function corte(mat) {
  mat.onBeforeCompile = (sh) => {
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
  };
  mat.defines = Object.assign({}, mat.defines, { USE_UV: '' });
  mat.customProgramCacheKey = () => 'corte';
}

// ------------------------------------------------------------------ carrinho
const carro = {
  pronto: false, x: 0, z: 0, psi: 0, v: 0, delta: 0, giro: 0,
  zc: 0, vzc: 0, th: 0, vth: 0, ph: 0, vph: 0, aLongS: 0, aLatS: 0, comp: [0, 0, 0, 0],
};
let ROOT, BODY, rodas = [], eixos = [], miras = [];
let R = 0.605, ENTRE_EIXOS = 1.77;
const NEG_Z = new THREE.Vector3(0, 0, -1);
const va = new THREE.Vector3(), vb = new THREE.Vector3(), vx = new THREE.Vector3(), vy = new THREE.Vector3(), vz = new THREE.Vector3();
const mb = new THREE.Matrix4();

new GLTFLoader().load('assets/monster_caixa.glb', (gltf) => {
  const g = gltf.scene;
  scene.add(g);
  const N = (n) => g.getObjectByName(n);
  ROOT = N('ROOT'); BODY = N('BODY_CTRL');
  rodas = ['FL', 'FR', 'RL', 'RR'].map((k) => {
    const ctrl = N('WHEEL_CTRL_' + k);
    return { k, ctrl, spin: N('WHEEL_SPIN_' + k), steer: N('WHEEL_STEER_' + k), x: ctrl.position.x, zl: ctrl.position.z, alt: ctrl.position.y, vel: 0 };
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
  });
  // farois de verdade
  for (const s of [1, -1]) {
    const f = new THREE.SpotLight(0xffc978, 60, 28, 0.6, 0.6, 1.4);
    f.position.set(s * 0.55, 1.4, 1.4);
    f.target.position.set(s * 0.7, 0.2, 9);
    BODY.add(f, f.target);
  }
  carro.pronto = true;
  reiniciar();
  $('carregando').classList.add('some');
  $('hud').hidden = false;
  if (matchMedia('(pointer: coarse)').matches) $('toque').hidden = false;
}, (e) => {
  if (e.total) $('carregando-txt').textContent = 'Carregando o carrinho… ' + Math.round((100 * e.loaded) / e.total) + '%';
}, (err) => {
  $('carregando-txt').textContent = 'Não consegui carregar o carrinho (assets/monster_caixa.glb).';
  console.error(err);
});

function reiniciar() {
  Object.assign(carro, { x: 0, z: 0, psi: 0, v: 0, delta: 0, giro: 0, zc: 0, vzc: 0, th: 0, vth: 0, ph: 0, vph: 0, aLongS: 0, aLatS: 0 });
  for (const r of rodas) { r.alt = R; r.vel = 0; }
  cam.giro = 0;
  aplicar();
  posicionarCamera(1);
}

// ------------------------------------------------------------------ controles
const teclas = new Set();
const cam = { modo: 0, giro: 0, incl: 0.33, dist: 8.5, arrastando: false };
const MODOS = ['perseguição', 'de perto (suspensão)', 'de cima'];
addEventListener('keydown', (e) => {
  if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
  if (e.repeat) return;
  teclas.add(e.code);
  if (e.code === 'KeyR') reiniciar();
  if (e.code === 'KeyC') { cam.modo = (cam.modo + 1) % MODOS.length; cam.giro = 0; $('cam-nome').textContent = 'Câmera: ' + MODOS[cam.modo]; }
});
addEventListener('keyup', (e) => teclas.delete(e.code));
addEventListener('blur', () => teclas.clear());
canvas.addEventListener('pointerdown', (e) => { cam.arrastando = true; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointerup', () => { cam.arrastando = false; });
canvas.addEventListener('pointermove', (e) => {
  if (!cam.arrastando) return;
  cam.giro -= e.movementX * 0.006;
  cam.incl = Math.min(1.35, Math.max(0.06, cam.incl + e.movementY * 0.004));
});
canvas.addEventListener('dblclick', () => { cam.giro = 0; });
addEventListener('wheel', (e) => { cam.dist = Math.min(22, Math.max(4.5, cam.dist * (1 + Math.sign(e.deltaY) * 0.1))); }, { passive: true });
for (const b of document.querySelectorAll('#toque button')) {
  const k = b.dataset.k;
  const liga = (e) => { e.preventDefault(); teclas.add(k); b.classList.add('on'); };
  const desliga = (e) => { e.preventDefault(); teclas.delete(k); b.classList.remove('on'); };
  b.addEventListener('pointerdown', liga);
  b.addEventListener('pointerup', desliga);
  b.addEventListener('pointercancel', desliga);
  b.addEventListener('pointerleave', desliga);
}
const tem = (...ks) => ks.some((k) => teclas.has(k));

// --------------------------------------------------------------------- fisica
const VMAX = 12, VRE = 5, ACEL = 7, FREIO = 14, ARRASTO = 1.0, ESTERCO = THREE.MathUtils.degToRad(21);
const K = 26, AMORT_C = 1.1, AMORT_R = 4.6,   // mola macia; amortecedor frouxo na batida e firme na volta
   I_TH = 0.75, I_PH = 0.30, XS = 0.60, BATENTE = 0.10, CURSO = -0.14;
const DESLOC = [-0.4, -0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3, 0.4];

function passo(dt) {
  const c = carro;
  const acel = (tem('KeyW', 'ArrowUp') ? 1 : 0) - (tem('KeyS', 'ArrowDown') ? 1 : 0);
  const vira = (tem('KeyA', 'ArrowLeft') ? 1 : 0) - (tem('KeyD', 'ArrowRight') ? 1 : 0);
  const v0 = c.v;
  const sn = Math.sin(c.psi), cs = Math.cos(c.psi);
  // ladeira: a gravidade puxa o carro
  const hf = altura(c.x + sn * ENTRE_EIXOS / 2, c.z + cs * ENTRE_EIXOS / 2);
  const hr = altura(c.x - sn * ENTRE_EIXOS / 2, c.z - cs * ENTRE_EIXOS / 2);
  const ladeira = (hf - hr) / ENTRE_EIXOS;
  if (tem('Space')) {
    const dv = FREIO * 1.3 * dt;
    c.v = Math.abs(c.v) <= dv ? 0 : c.v - Math.sign(c.v) * dv;
  } else if (acel > 0) c.v += (c.v >= -0.1 ? ACEL : FREIO) * dt;
  else if (acel < 0) c.v -= (c.v > 0.3 ? FREIO : ACEL * 0.7) * dt;
  else { c.v -= c.v * Math.min(1, ARRASTO * dt); if (Math.abs(c.v) < 0.03 && Math.abs(ladeira) < 0.02) c.v = 0; }
  if (!tem('Space')) c.v -= 6.0 * ladeira * dt;
  c.v = Math.min(VMAX, Math.max(-VRE, c.v));
  const aLong = (c.v - v0) / dt + 6.0 * ladeira;
  const dmax = ESTERCO / (1 + Math.abs(c.v) / 9);
  c.delta += (vira * dmax - c.delta) * Math.min(1, 9 * dt);
  const wz = (c.v / ENTRE_EIXOS) * Math.tan(c.delta);
  c.psi += wz * dt;
  c.x += Math.sin(c.psi) * c.v * dt;
  c.z += Math.cos(c.psi) * c.v * dt;
  if (Math.abs(c.x) > LIMITE || Math.abs(c.z) > LIMITE) {
    c.x = Math.min(LIMITE, Math.max(-LIMITE, c.x)); c.z = Math.min(LIMITE, Math.max(-LIMITE, c.z)); c.v *= 0.5;
  }
  c.giro += (c.v * dt) / R;
  const aLat = c.v * wz;
  // a carroceria sente a aceleracao aos poucos (sem tranco) e so um pouco: empina/inclina de leve
  const suave = Math.min(1, dt / 0.22);
  c.aLongS += (Math.max(-9, Math.min(9, aLong)) - c.aLongS) * suave;
  c.aLatS += (Math.max(-10, Math.min(10, aLat)) - c.aLatS) * suave;

  // suspensao: cada roda segue o chao; a carroceria e uma massa sobre 4 molas com amortecedor
  const s2 = Math.sin(c.psi), c2 = Math.cos(c.psi);
  let Fz = 0, Tth = 0, Tph = 0;
  rodas.forEach((r, i) => {
    const wx = c.x + r.x * c2 + r.zl * s2, wzp = c.z - r.x * s2 + r.zl * c2;
    let alt = -1e9;
    for (const o of DESLOC) alt = Math.max(alt, altura(wx + s2 * o, wzp + c2 * o) + Math.sqrt(R * R - o * o));
    r.vel = (alt - r.alt) / dt;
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
  Tth += -c.aLongS * 0.40;
  Tph += -c.aLatS * 0.14;
  c.vzc += Fz * dt; c.zc += c.vzc * dt;
  c.vth += (Tth / I_TH) * dt; c.th += c.vth * dt;
  c.vph += (Tph / I_PH) * dt; c.ph += c.vph * dt;
  if (!Number.isFinite(c.zc + c.th + c.ph + c.x + c.z)) reiniciar();
}

function aplicar() {
  const c = carro;
  ROOT.position.set(c.x, 0, c.z);
  ROOT.rotation.set(0, c.psi, 0);
  BODY.position.set(0, c.zc, 0);
  BODY.rotation.set(c.th, 0, -c.ph, 'ZYX');
  for (const r of rodas) {
    r.ctrl.position.y = r.alt;
    r.spin.rotation.x = c.giro;
    if (r.steer) r.steer.rotation.y = c.delta;
  }
  ROOT.updateMatrixWorld(true);
  // eixos rigidos: ficam no meio das duas rodas e inclinam junto
  vz.set(Math.sin(c.psi), 0, Math.cos(c.psi));
  for (const e of eixos) {
    if (!e.no) continue;
    e.e.ctrl.getWorldPosition(va); e.d.ctrl.getWorldPosition(vb);
    e.no.position.copy(va).add(vb).multiplyScalar(0.5);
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
// A camera nunca fica parada: em todos os modos ela anda junto com o carro.
const alvoCam = new THREE.Vector3(), posCam = new THREE.Vector3();
function posicionarCamera(k) {
  const c = carro;
  const base = altura(c.x, c.z) * 0.3 + c.zc;
  alvoCam.set(c.x, base + 1.35, c.z);
  let ang = c.psi + Math.PI + cam.giro, incl = cam.incl, dist = cam.dist;
  if (cam.modo === 1) { ang = c.psi + Math.PI * 0.62 + cam.giro; incl = 0.12; dist = Math.min(cam.dist, 6); alvoCam.y = base + 0.9; }
  if (cam.modo === 2) { incl = 1.32; dist = cam.dist * 1.9; }
  posCam.set(alvoCam.x + Math.sin(ang) * Math.cos(incl) * dist, alvoCam.y + Math.sin(incl) * dist, alvoCam.z + Math.cos(ang) * Math.cos(incl) * dist);
  posCam.y = Math.max(posCam.y, altura(posCam.x, posCam.z) + 0.6);
  camera.position.lerp(posCam, k);
  camera.lookAt(alvoCam);
  sol.position.set(c.x + 16, 30, c.z - 12);
  sol.target.position.set(c.x, 0, c.z);
}

// ----------------------------------------------------------------------- laco
function ajustar() {
  const w = innerWidth, h = innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
addEventListener('resize', ajustar);
ajustar();

let antes = performance.now();
function quadro(agora) {
  const dt = Math.min(0.05, (agora - antes) / 1000);
  antes = agora;
  if (carro.pronto) {
    const n = Math.max(1, Math.ceil(dt / (1 / 240)));
    for (let i = 0; i < n; i++) passo(dt / n);
    aplicar();
    posicionarCamera(1 - Math.exp(-6 * dt));
    $('vel').textContent = Math.round(Math.abs(carro.v) * 3.6);
    rodas.forEach((r, i) => {
      const el = $('s-' + r.k), comp = carro.comp[i];
      const px = Math.min(30, Math.abs(comp) * 230);
      el.style.height = px + 'px';
      el.style.bottom = comp >= 0 ? '50%' : `calc(50% - ${px}px)`;
      el.style.background = comp >= 0 ? '#ff5a4d' : '#6fd0ff';
    });
  }
  renderer.render(scene, camera);
  requestAnimationFrame(quadro);
}
requestAnimationFrame(quadro);

// para depurar pelo console
window.monster = { carro, altura, reiniciar, teclas };
