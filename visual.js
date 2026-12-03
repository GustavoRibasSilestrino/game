// Visual da pista oficial: ceu azul fisico, sol com sombras em cascata, luz ambiente tirada do proprio ceu,
// oclusao ambiente, traco preto de desenho, brilho, nitidez e "textura" procedural (sempre nitida, de perto ou de longe) nos materiais.
import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import { CSM } from 'three/addons/csm/CSM.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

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

// receitas por nome de material (as medidas sao do mundo do jogo; a casa entra 12x maior e o carrinho pela metade)
const RECEITAS = [
  [/^MAT_Asfalto/, { esc: 12.0, cor: 0.20, rug: 0.16, relevo: 0.035, pinta: 0.05 }],
  [/^MAT_Borracha/, { esc: 22.0, cor: 0.14, rug: 0.12, relevo: 0.012 }],
  [/^MAT_Plastico/, { esc: 40.0, cor: 0.035, rug: 0.10, relevo: 0.0022 }],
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

// ------------------------------------------------------------------- contorno
/**
 * Traco preto de desenho em volta de tudo. A cena e desenhada mais uma vez so com as normais e a profundidade;
 * onde a profundidade da um salto (a beirada de um objeto) ou a normal vira de repente (uma quina), entra o traco.
 * A luz, as sombras e os materiais continuam os mesmos por baixo: o traco e so somado no fim.
 */
class Contorno extends Pass {
  constructor(scene, camera, fora) {
    super();
    this.scene = scene; this.camera = camera; this.fora = fora;
    this.alvo = new THREE.WebGLRenderTarget(4, 4, {
      minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
      depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType),
    });
    this.normais = new THREE.MeshNormalMaterial({ side: THREE.DoubleSide });
    this.mat = new THREE.ShaderMaterial({
      depthTest: false, depthWrite: false,
      uniforms: {
        tDiffuse: { value: null }, tN: { value: this.alvo.texture }, tD: { value: this.alvo.depthTexture },
        uPx: { value: new THREE.Vector2(1, 1) }, uEsp: { value: 1 }, uPerto: { value: 0.1 }, uLonge: { value: 1000 },
        uForca: { value: 0.92 }, uCor: { value: new THREE.Color(0.012, 0.010, 0.016) },
      },
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: `uniform sampler2D tDiffuse; uniform sampler2D tN; uniform sampler2D tD;
        uniform vec2 uPx; uniform float uEsp; uniform float uPerto; uniform float uLonge; uniform float uForca; uniform vec3 uCor;
        varying vec2 vUv;
        float prof(vec2 o){ return texture2D(tD, vUv + o).x; }
        vec3 norm(vec2 o){ return texture2D(tN, vUv + o).xyz * 2.0 - 1.0; }
        float dist(float d){ return uPerto * uLonge / (uLonge - d * (uLonge - uPerto)); }
        void main(){
          vec4 cor = texture2D(tDiffuse, vUv);
          vec2 o = uPx * uEsp;
          float dc = prof(vec2(0.0));
          float dl = prof(vec2(-o.x, 0.0)), dr = prof(vec2(o.x, 0.0)), db = prof(vec2(0.0, -o.y)), dt = prof(vec2(0.0, o.y));
          float da = prof(vec2(-o.x, -o.y)), dd = prof(vec2(o.x, o.y)), de = prof(vec2(-o.x, o.y)), df = prof(vec2(o.x, -o.y));
          // a profundidade gravada e reta sobre qualquer plano: a "curvatura" dela so aparece nas beiradas
          float curva = max(max(abs(dl + dr - 2.0 * dc), abs(db + dt - 2.0 * dc)), max(abs(da + dd - 2.0 * dc), abs(de + df - 2.0 * dc)));
          float z = dist(min(dc, min(min(dl, dr), min(db, dt))));
          float salto = curva * z * (uLonge - uPerto) / (uLonge * uPerto);          // degrau, em relacao a distancia
          float beira = smoothstep(0.010, 0.026, salto);
          vec3 n = norm(vec2(0.0));
          float vira = max(max(1.0 - dot(n, norm(vec2(-o.x, 0.0))), 1.0 - dot(n, norm(vec2(o.x, 0.0)))),
                           max(1.0 - dot(n, norm(vec2(0.0, -o.y))), 1.0 - dot(n, norm(vec2(0.0, o.y)))));
          float quina = smoothstep(0.32, 0.7, vira) * (1.0 - smoothstep(110.0, 340.0, z));   // de longe as quinas miudas somem (senao vira borrao)
          float traco = max(beira, quina) * (1.0 - 0.75 * smoothstep(600.0, 1500.0, z));
          gl_FragColor = vec4(mix(cor.rgb, uCor, traco * uForca), cor.a);
        }`,
    });
    this.quad = new FullScreenQuad(this.mat);
    this.cor0 = new THREE.Color();
  }

  setSize(w, h) {
    this.alvo.setSize(w, h);
    this.mat.uniforms.uPx.value.set(1 / w, 1 / h);
    this.mat.uniforms.uEsp.value = Math.max(1, h / 660);      // traco com a mesma grossura em qualquer resolucao
  }

  render(renderer, escreve, le) {
    const { scene, camera, fora } = this;
    const vis = fora.map((o) => o.visible);
    fora.forEach((o) => { o.visible = false; });
    const fundo = scene.background, mat0 = scene.overrideMaterial, sombras = renderer.shadowMap.autoUpdate;
    const alfa = renderer.getClearAlpha();
    renderer.getClearColor(this.cor0);
    scene.background = null; scene.overrideMaterial = this.normais; renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(this.alvo);
    renderer.setClearColor(0x8080ff, 1);
    renderer.clear();
    renderer.render(scene, camera);
    scene.background = fundo; scene.overrideMaterial = mat0; renderer.shadowMap.autoUpdate = sombras;
    renderer.setClearColor(this.cor0, alfa);
    fora.forEach((o, i) => { o.visible = vis[i]; });
    const u = this.mat.uniforms;
    u.tDiffuse.value = le.texture; u.uPerto.value = camera.near; u.uLonge.value = camera.far;
    renderer.setRenderTarget(this.renderToScreen ? null : escreve);
    this.quad.render(renderer);
  }
}

// -------------------------------------------------------------------- visual
const DENTRO = /^MAT_Casa_(Quarto|Madeira_Piso|Madeira_Movel|Papelao|Brinquedo|Tapete_(Roxo|Bege|Estrada|Verde|Estrela|Branco|Quarto))|^MAT_Tecido_(Roxo|Branco|Urso)/;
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
  camera.near = 0.15; camera.far = 3000; camera.updateProjectionMatrix();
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
  gtao.updateGtaoMaterial({ radius: 1.0, distanceExponent: 1.6, thickness: 1.0, scale: 1.25, samples: 12, distanceFallOff: 1.0, screenSpaceRadius: false });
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
  const contorno = new Contorno(scene, camera, semAO);       // o traco de desenho entra antes do brilho (para nao brilhar)
  composer.addPass(contorno);
  const brilho = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.16, 0.55, 2.4);
  composer.addPass(brilho);
  composer.addPass(new OutputPass());
  const nitidez = new ShaderPass(NITIDEZ);
  composer.addPass(nitidez);

  let nivel = 'ultra', larg = 4, alt = 4, quadroN = 0;
  const ENV0 = scene.environmentIntensity, PRE0 = preenche.intensity, EXP0 = renderer.toneMappingExposure;
  let penumbra = 0, comodo = null;        // 0 = la fora, 1 = a camera esta dentro do quarto
  const CADA = [1, 1, 2, 4];             // as cascatas de longe mudam devagar: nao precisam de todo quadro
  const feitos = new WeakSet();

  const V = {
    csm, ceu, dirSol, semAO, composer, contorno,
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
      if (DENTRO.test(m.name)) m.envMapIntensity = 0.42;             // o que so existe dentro do quarto quase nao ve o ceu
    },
    /**
     * As luzes do quarto: a lampada do lustre (um foco para baixo, com sombra, e a claridade em volta),
     * o abajur e os raios de sol que entram pela janela virada para o sol. q = casa.quarto do circuito, K = escala.
     */
    quarto(q, K) {
      const [lx, ly, lz] = q.lampada.map((n) => n * K), piso = q.y0 * K;
      const foco = new THREE.SpotLight(0xffd9a6, 1500, 120, 1.08, 0.85, 2);
      foco.position.set(lx, ly, lz);
      foco.target.position.set(lx, piso, lz);
      foco.castShadow = true;
      foco.shadow.mapSize.set(1024, 1024);
      foco.shadow.camera.near = 1.5; foco.shadow.camera.far = 80;
      foco.shadow.bias = -0.0012; foco.shadow.normalBias = 0.06;
      foco.shadow.autoUpdate = false; foco.shadow.needsUpdate = true;
      const claro = new THREE.PointLight(0xffca8c, 380, 90, 2);
      claro.position.set(lx, ly - 1.2, lz);
      const abajur = new THREE.PointLight(0xffb060, 150, 42, 2);
      abajur.position.set(q.abajur[0] * K, q.abajur[1] * K, q.abajur[2] * K);
      scene.add(foco, foco.target, claro, abajur);
      // raios de sol: laminas quase transparentes que saem do vao da janela na direcao do sol ate o assoalho
      const raios = new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false,
        uniforms: { uForca: { value: 0.5 }, uT: { value: 0 } },
        vertexShader: `attribute float aT; varying float vT; varying vec3 vW;
          void main(){ vT = aT; vW = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.0); }`,
        fragmentShader: `varying float vT; varying vec3 vW; uniform float uForca; uniform float uT;
          float h(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
          float n(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
            return mix(mix(mix(h(i), h(i+vec3(1,0,0)), f.x), mix(h(i+vec3(0,1,0)), h(i+vec3(1,1,0)), f.x), f.y),
                       mix(mix(h(i+vec3(0,0,1)), h(i+vec3(1,0,1)), f.x), mix(h(i+vec3(0,1,1)), h(i+vec3(1,1,1)), f.x), f.y), f.z); }
          void main(){
            float poeira = 0.65 + 0.7 * n(vW * 0.22 + vec3(uT * 0.05, -uT * 0.03, uT * 0.04));      // poeira boiando na luz
            float a = uForca * poeira * smoothstep(0.0, 0.06, vT) * (1.0 - 0.8 * vT);
            gl_FragColor = vec4(vec3(1.0, 0.86, 0.6) * a, 1.0);
          }`,
      });
      const pos = [], at = [], idx = [];
      const lamina = (p0, p1) => {                 // do trecho p0-p1 na janela ate onde o sol bate no assoalho
        const b = pos.length / 3;
        for (const p of [p0, p1]) {
          const t = (p[1] - piso - 0.3) / dirSol.y;
          pos.push(p[0], p[1], p[2], p[0] - dirSol.x * t, p[1] - dirSol.y * t, p[2] - dirSol.z * t);
          at.push(0, 1);
        }
        idx.push(b, b + 1, b + 3, b, b + 3, b + 2);
      };
      for (const [eixo, plano, u0, u1, y0, y1] of q.janelas) {
        const sinal = Math.sign(plano), dentro = (eixo === 'z' ? (sinal > 0 ? q.z1 : q.z0) : (sinal > 0 ? q.x1 : q.x0)) * K;
        if ((eixo === 'z' ? dirSol.z : dirSol.x) * sinal < 0.15) continue;        // essa janela nao pega sol
        const pt = (u, y) => (eixo === 'z' ? [u * K, y * K, dentro] : [dentro, y * K, u * K]);
        const NU = 14, NV = 9;
        for (let i = 0; i < NU; i++) { const u = u0 + (u1 - u0) * (i + 0.5) / NU; lamina(pt(u, y0), pt(u, y1)); }
        for (let i = 0; i < NV; i++) { const y = y0 + (y1 - y0) * (i + 0.5) / NV; lamina(pt(u0, y), pt(u1, y)); }
      }
      let feixe = null;
      if (idx.length) {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute('aT', new THREE.Float32BufferAttribute(at, 1));
        g.setIndex(idx);
        feixe = new THREE.Mesh(g, raios);
        feixe.frustumCulled = false; feixe.renderOrder = 5;
        scene.add(feixe);
        semAO.push(feixe);
      }
      comodo = { foco, raios, x0: q.x0 * K, x1: q.x1 * K, z0: q.z0 * K, z1: q.z1 * K, piso, teto: q.y1 * K };
    },
    /** chamado a cada quadro: escurece o ambiente quando a camera esta dentro do quarto (so sobram a lampada e o sol da janela) */
    ambiente(dt) {
      if (!comodo) return;
      const p = camera.position, c = comodo;
      const dentro = p.x > c.x0 && p.x < c.x1 && p.z > c.z0 && p.z < c.z1 && p.y > c.piso && p.y < c.teto + 6;
      penumbra += ((dentro ? 1 : 0) - penumbra) * Math.min(1, dt * 2.2);
      scene.environmentIntensity = ENV0 * (1 - 0.74 * penumbra);
      preenche.intensity = PRE0 * (1 - 0.85 * penumbra);
      renderer.toneMappingExposure = EXP0 * (1 + 0.16 * penumbra);
      c.raios.uniforms.uForca.value = 0.018 + 0.017 * penumbra;
      // a sombra da lampada: todo quadro la dentro, de vez em quando la fora
      if (penumbra > 0.02 ? quadroN % 2 === 0 : quadroN % 45 === 0) c.foco.shadow.needsUpdate = true;
    },
    qualidade(q) {
      nivel = q;
      gtao.enabled = q === 'ultra';
      brilho.enabled = q !== 'leve';
      nitidez.uniforms.uForca.value = q === 'ultra' ? 0.65 : 0.45;
      nitidez.enabled = q !== 'leve';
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
      if (comodo) comodo.raios.uniforms.uT.value = t;
      camera.updateMatrixWorld();
      csm.update();
      quadroN++;
      csm.lights.forEach((l, i) => { if ((quadroN + i) % CADA[i] === 0) l.shadow.needsUpdate = true; });
      composer.render();
    },
  };
  return V;
}
