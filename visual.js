// Visual da pista oficial: ceu azul fisico, sol com sombras em cascata, luz ambiente tirada do proprio ceu,
// oclusao ambiente, brilho, nitidez e "textura" procedural (sempre nitida, de perto ou de longe) nos materiais.
import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import { CSM } from 'three/addons/csm/CSM.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';

let csm = null;                       // sombras em cascata (so existe na pista oficial)
const comCSM = new WeakSet();
const injetados = new WeakMap();      // material -> trechos de shader ja postos nele

/** liga o material nas sombras em cascata (uma vez so). Sem isso ele receberia a luz de todas as cascatas. */
export function usaCSM(mat) {
  if (!csm || comCSM.has(mat) || !mat.isMeshStandardMaterial) return;
  csm.setupMaterial(mat);
  comCSM.add(mat);
}

/** acrescenta um trecho ao shader do material sem apagar o que ja estava la (CSM, outro efeito) */
export function injeta(mat, chave, fn) {
  usaCSM(mat);
  if (!injetados.has(mat)) injetados.set(mat, []);
  const ja = injetados.get(mat);
  if (ja.includes(chave)) return;       // o mesmo material aparece em varias malhas: so uma vez
  ja.push(chave);
  const antes = mat.onBeforeCompile;
  mat.onBeforeCompile = function (sh, r) { if (antes) antes.call(this, sh, r); fn(sh); };
  const k = ja.join('|');
  mat.customProgramCacheKey = () => k + (csm ? '|csm' : '');
}

// ------------------------------------------------------------- detalhe procedural
const GLSL_RUIDO = `
float mdH(vec3 p){ p = fract(p * 0.3183099 + .1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float mdN(vec3 x){ vec3 i = floor(x); vec3 f = fract(x); f = f*f*(3.0-2.0*f);
  return mix(mix(mix(mdH(i), mdH(i+vec3(1,0,0)), f.x), mix(mdH(i+vec3(0,1,0)), mdH(i+vec3(1,1,0)), f.x), f.y),
             mix(mix(mdH(i+vec3(0,0,1)), mdH(i+vec3(1,0,1)), f.x), mix(mdH(i+vec3(0,1,1)), mdH(i+vec3(1,1,1)), f.x), f.y), f.z); }
float mdF(vec3 p){ return mdN(p) * 0.5 + mdN(p * 2.03 + 7.1) * 0.3 + mdN(p * 4.1 + 3.7) * 0.2; }
vec3 mdRelevo(vec3 pos, vec3 n, float dhx, float dhy, float face){
  vec3 sx = dFdx(pos), sy = dFdy(pos);
  vec3 r1 = cross(sy, n), r2 = cross(n, sx);
  float det = dot(sx, r1) * face;
  vec3 g = sign(det) * (dhx * r1 + dhy * r2);
  return normalize(abs(det) * n - g);
}
`;
const f3 = (v) => `vec3(${v.map((x) => x.toFixed(3)).join(',')})`;

/**
 * ruido no espaco do mundo mexendo na cor, na rugosidade e no relevo.
 * esc = frequencia (por eixo), cor/rug = forca da variacao, relevo = altura do relevo, pinta = pontinhos claros (asfalto)
 */
function detalhe(mat, { esc, cor = 0, rug = 0, relevo = 0, pinta = 0 }) {
  const e = Array.isArray(esc) ? esc : [esc, esc, esc];
  const chave = 'det' + [...e, cor, rug, relevo, pinta].join(',');
  injeta(mat, chave, (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vMdW;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vec4 mdP = vec4(transformed, 1.0);
        #ifdef USE_INSTANCING
          mdP = instanceMatrix * mdP;
        #endif
        vMdW = (modelMatrix * mdP).xyz;`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vMdW;\n' + GLSL_RUIDO)
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec3 mdQ = vMdW * ${f3(e)};
        float mdSome = 1.0 - smoothstep(0.45, 1.6, length(fwidth(mdQ)));   // some quando fica menor que um pixel
        float mdV = mdF(mdQ);
        float mdPinta = ${pinta > 0 ? `step(${(1 - pinta).toFixed(3)}, mdH(floor(mdQ * 2.6))) * mdSome` : '0.0'};
        diffuseColor.rgb *= 1.0 + ${cor.toFixed(3)} * (mdV - 0.5) * 2.0 * mdSome + mdPinta * 0.55;`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
        roughnessFactor = clamp(roughnessFactor + ${rug.toFixed(3)} * (mdV - 0.5) * 2.0 * mdSome, 0.05, 1.0);`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        ${relevo > 0 ? `{ float mdA = mdV * ${relevo.toFixed(4)} * mdSome;
          normal = mdRelevo(-vViewPosition, normal, dFdx(mdA), dFdy(mdA), faceDirection); }` : ''}`);
  });
}

// receitas por nome de material (as medidas sao do mundo do jogo; a casa entra 6x maior)
const RECEITAS = [
  [/^MAT_Asfalto/, { esc: 7.0, cor: 0.20, rug: 0.16, relevo: 0.035, pinta: 0.05 }],
  [/^MAT_Borracha/, { esc: 14.0, cor: 0.14, rug: 0.12, relevo: 0.012 }],
  [/^MAT_Plastico/, { esc: 26.0, cor: 0.035, rug: 0.10, relevo: 0.0022 }],
  [/^MAT_Gramado/, { esc: [1.5, 0.5, 1.5], cor: 0.26, rug: 0.08, relevo: 0.10 }],
  [/^MAT_(Casa_)?Terra/, { esc: 0.9, cor: 0.26, rug: 0.10, relevo: 0.16 }],
  [/^MAT_Casa_Parede/, { esc: 1.7, cor: 0.07, rug: 0.10, relevo: 0.035 }],
  [/^MAT_Casa_Telha/, { esc: [1.2, 1.2, 0.35], cor: 0.16, rug: 0.16, relevo: 0.05 }],
  [/^MAT_Casa_Tijolo/, { esc: 2.2, cor: 0.16, rug: 0.14, relevo: 0.05 }],
  [/^MAT_Casa_Pedra/, { esc: 1.3, cor: 0.20, rug: 0.16, relevo: 0.08 }],
  [/^MAT_Casa_(Madeira|Forro|Garagem)/, { esc: [2.4, 0.22, 2.4], cor: 0.20, rug: 0.16, relevo: 0.03 }],
  [/^MAT_Madeira/, { esc: [9.0, 1.1, 9.0], cor: 0.20, rug: 0.16, relevo: 0.008 }],
  [/^MAT_Casa_(Folha|Grama)/, { esc: 0.9, cor: 0.20, rug: 0.10 }],
  [/^MAT_Casa_(Vaso|Tapete)/, { esc: 2.0, cor: 0.12, rug: 0.10, relevo: 0.03 }],
  [/^MAT_Tecido/, { esc: 22.0, cor: 0.08, rug: 0.08, relevo: 0.003 }],
];

// --------------------------------------------------------------------- ceu
/** ceu azul de dia claro: degrade do horizonte ao alto, clarao e disco do sol, nuvens soltas andando com o vento */
function ceuAzul() {
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, depthTest: true, fog: false,
    uniforms: {
      uT: { value: 0 }, uSol: { value: new THREE.Vector3(0, 1, 0) },
      uAlto: { value: new THREE.Color().setRGB(0.045, 0.21, 0.80) }, uBaixo: { value: new THREE.Color().setRGB(0.42, 0.68, 1.0) },
      uForca: { value: 1.25 },
    },
    vertexShader: `varying vec3 vD;
      void main(){ vD = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.0); gl_Position = p.xyww; }`,
    fragmentShader: `varying vec3 vD; uniform float uT; uniform float uForca; uniform vec3 uSol; uniform vec3 uAlto; uniform vec3 uBaixo;
      float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
        return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
      float fbm(vec2 p){ float a = 0.5, s = 0.0; for (int i = 0; i < 5; i++){ s += a * n(p); p = p * 2.03 + 11.3; a *= 0.5; } return s; }
      void main(){
        vec3 d = normalize(vD);
        float alt = max(d.y, 0.0);
        vec3 cor = mix(uBaixo, uAlto, pow(alt, 0.42)) * uForca;
        cor = mix(cor, uBaixo * uForca * 1.12, exp(-alt * 9.0) * 0.55);              // nevoa clara no horizonte
        if (d.y < 0.0) cor = mix(cor, vec3(0.50, 0.66, 0.80) * uForca, min(1.0, -d.y * 6.0));
        float s = max(dot(d, normalize(uSol)), 0.0);
        cor += vec3(1.0, 0.86, 0.62) * (pow(s, 9.0) * 0.22 + pow(s, 90.0) * 0.8) + vec3(1.0, 0.96, 0.88) * smoothstep(0.9993, 0.9997, s) * 30.0;
        if (d.y > 0.01) {
          vec2 uv = d.xz / (d.y + 0.14) * 0.85 + vec2(uT * 0.005, uT * 0.002);
          float c = fbm(uv) * 0.72 + fbm(uv * 2.9 + 4.0) * 0.28;
          float dens = smoothstep(0.56, 0.72, c);
          float miolo = smoothstep(0.56, 0.95, c);
          vec3 nuv = mix(vec3(1.75, 1.74, 1.72), vec3(0.95, 1.05, 1.25), miolo * 0.8);  // topo branco, base azulada
          nuv += vec3(1.0, 0.85, 0.6) * pow(s, 5.0) * 0.5;
          cor = mix(cor, nuv, dens * smoothstep(0.01, 0.16, d.y) * 0.95);
        }
        gl_FragColor = vec4(cor, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const m = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), mat);
  m.frustumCulled = false;
  m.renderOrder = -1;
  return m;
}

// ------------------------------------------------------------------- nitidez
const NITIDEZ = {
  uniforms: { tDiffuse: { value: null }, uPx: { value: new THREE.Vector2(1 / 1280, 1 / 720) }, uForca: { value: 0.5 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  // realce adaptativo (na linha do CAS): reforca mais onde ha pouco contraste e segura onde ja ha muito
  fragmentShader: `uniform sampler2D tDiffuse; uniform vec2 uPx; uniform float uForca; varying vec2 vUv;
    void main(){
      vec3 c = texture2D(tDiffuse, vUv).rgb;
      vec3 a = texture2D(tDiffuse, vUv + vec2(0.0, -uPx.y)).rgb, b = texture2D(tDiffuse, vUv + vec2(-uPx.x, 0.0)).rgb;
      vec3 d = texture2D(tDiffuse, vUv + vec2(uPx.x, 0.0)).rgb, e = texture2D(tDiffuse, vUv + vec2(0.0, uPx.y)).rgb;
      vec3 mn = min(c, min(min(a, b), min(d, e))), mx = max(c, max(max(a, b), max(d, e)));
      vec3 amp = sqrt(clamp(min(mn, 1.0 - mx) / max(mx, vec3(1e-4)), 0.0, 1.0));
      vec3 w = -amp * mix(0.125, 0.2, uForca);
      gl_FragColor = vec4(clamp((c + (a + b + d + e) * w) / (1.0 + 4.0 * w), 0.0, 1.0), 1.0);
    }`,
};

// -------------------------------------------------------------------- visual
export const NIVEIS = ['ultra', 'alto', 'leve'];

export function criarVisual(renderer, scene, camera) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.62;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  // sol da tarde, pela frente e pela direita da casa
  const elev = THREE.MathUtils.degToRad(47), azim = THREE.MathUtils.degToRad(38);
  const dirSol = new THREE.Vector3(Math.sin(azim) * Math.cos(elev), Math.sin(elev), Math.cos(azim) * Math.cos(elev));

  // ceu azul com nuvens
  const ceu = ceuAzul();
  ceu.material.uniforms.uSol.value.copy(dirSol);
  scene.add(ceu);
  scene.background = new THREE.Color(0x9fc6ee);
  scene.fog = new THREE.FogExp2(0xbfdcf5, 0.00085);

  // a luz ambiente vem do proprio ceu (com um chao verde por baixo, que devolve o verde da grama)
  {
    const pm = new THREE.PMREMGenerator(renderer);
    const cena = new THREE.Scene();
    const s2 = new Sky();                     // espalhamento fisico da atmosfera: e dele que sai a cor da luz
    s2.scale.setScalar(1000);
    const u = s2.material.uniforms;
    u.turbidity.value = 1.2; u.rayleigh.value = 1.3; u.mieCoefficient.value = 0.0035; u.mieDirectionalG.value = 0.86;
    u.sunPosition.value.copy(dirSol);
    const chao = new THREE.Mesh(new THREE.CircleGeometry(900, 24).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x4d8a3a }));
    chao.position.y = -6;
    cena.add(s2, chao);
    scene.environment = pm.fromScene(cena, 0, 1, 2000).texture;
    scene.environmentIntensity = 0.62;
    pm.dispose();
  }

  // sombras em cascata: bem finas perto do carro, e ainda assim a casa inteira faz sombra
  camera.near = 0.3; camera.far = 3000; camera.updateProjectionMatrix();
  csm = new CSM({
    camera, parent: scene, cascades: 4, maxFar: 520, mode: 'custom', shadowMapSize: 2048,
    customSplitsCallback: (n, near, far, breaks) => { breaks.push(0.04, 0.125, 0.36, 1.0); },
    lightDirection: dirSol.clone().negate(), lightIntensity: 4.4, lightNear: 1, lightFar: 1400, lightMargin: 320,
  });
  csm.fade = true;
  csm.lights.forEach((l, i) => {
    l.color.set(0xfff1d6);
    l.shadow.bias = -0.00012 * (i + 1);
    l.shadow.normalBias = [0.012, 0.03, 0.08, 0.22][i];
    l.shadow.autoUpdate = false;        // quem decide quando redesenhar cada cascata e o render() la embaixo
  });
  const preenche = new THREE.DirectionalLight(0xbcd8ff, 0.35);      // contraluz bem fraca, so para abrir as sombras
  preenche.position.copy(dirSol).multiplyScalar(-1).setY(0.5);
  scene.add(preenche);

  // pos-processamento
  const alvo = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, alvo);
  composer.addPass(new RenderPass(scene, camera));
  const gtao = new GTAOPass(scene, camera, 4, 4);
  gtao.updateGtaoMaterial({ radius: 1.5, distanceExponent: 1.6, thickness: 1.2, scale: 1.25, samples: 12, distanceFallOff: 1.0, screenSpaceRadius: false });
  gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 4, radiusExponent: 1, rings: 2, samples: 16 });
  gtao.blendIntensity = 0.9;
  const tamAO = gtao.setSize.bind(gtao);
  gtao.setSize = (w, h) => tamAO(Math.ceil(w * 0.6), Math.ceil(h * 0.6));   // oclusao em resolucao menor: quase igual e bem mais leve
  const semAO = [ceu];                 // o que nao entra na conta da oclusao (ceu, fumaca...)
  const rAO = gtao.render.bind(gtao);
  gtao.render = (...a) => {
    const vis = semAO.map((o) => o.visible);
    semAO.forEach((o) => { o.visible = false; });
    rAO(...a);
    semAO.forEach((o, i) => { o.visible = vis[i]; });
  };
  composer.addPass(gtao);
  const brilho = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.16, 0.55, 2.4);
  composer.addPass(brilho);
  composer.addPass(new OutputPass());
  const nitidez = new ShaderPass(NITIDEZ);
  composer.addPass(nitidez);

  let nivel = 'ultra', larg = 4, alt = 4, quadroN = 0;
  const CADA = [1, 1, 2, 4];             // as cascatas de longe mudam devagar: nao precisam de todo quadro
  const feitos = new WeakSet();

  const V = {
    csm, ceu, dirSol, semAO, composer,
    get nivel() { return nivel; },
    /** prepara um modelo: sombras, cascatas e o detalhe procedural de cada material */
    prepara(raiz, { sombra = true } = {}) {
      raiz.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = sombra; o.receiveShadow = true;
        for (const m of Array.isArray(o.material) ? o.material : [o.material]) V.material(m);
      });
    },
    material(m) {
      if (feitos.has(m)) return;
      feitos.add(m);
      usaCSM(m);
      const r = RECEITAS.find(([re]) => re.test(m.name));
      if (r) detalhe(m, r[1]);
      if (m.emissive && m.emissiveIntensity > 0 && /Janela|Lanterna|Lampada/.test(m.name)) m.emissiveIntensity = Math.max(m.emissiveIntensity, 2.2);
    },
    qualidade(q) {
      nivel = q;
      gtao.enabled = q === 'ultra';
      brilho.enabled = q !== 'leve';
      nitidez.uniforms.uForca.value = q === 'ultra' ? 0.65 : 0.45;
      V.tamanho(larg, alt);
    },
    tamanho(w, h) {
      larg = w; alt = h;
      const pr = Math.min(devicePixelRatio, nivel === 'ultra' ? 2 : nivel === 'alto' ? 1.5 : 1);
      renderer.setPixelRatio(pr);
      renderer.setSize(w, h, false);
      composer.setPixelRatio(pr);
      composer.setSize(w, h);
      nitidez.uniforms.uPx.value.set(1 / (w * pr), 1 / (h * pr));
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      csm.updateFrustums();
    },
    render(t) {
      ceu.material.uniforms.uT.value = t;
      camera.updateMatrixWorld();
      csm.update();
      quadroN++;
      csm.lights.forEach((l, i) => { if ((quadroN + i) % CADA[i] === 0) l.shadow.needsUpdate = true; });
      if (nivel === 'leve') renderer.render(scene, camera); else composer.render();
    },
  };
  return V;
}
