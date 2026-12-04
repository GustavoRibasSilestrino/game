// Visual da pista oficial: ceu azul fisico, sol com sombras em cascata, luz ambiente tirada do proprio ceu,
// oclusao ambiente, traco preto de desenho, brilho, nitidez e "textura" procedural (sempre nitida, de perto ou de longe) nos materiais.
// E o rio: a superficie da agua, a cor que a agua da ao que esta debaixo dela e as causticas no fundo.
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
  [/^MAT_Cais_Madeira/, { esc: [2.6, 1.3, 2.6], cor: 0.22, rug: 0.14, relevo: 0.012 }],
  [/^MAT_Rio_(Leito|Areia)/, { esc: 0.7, cor: 0.26, rug: 0.08, relevo: 0.07 }],
  [/^MAT_Rio_(Pedra|Musgo)/, { esc: 1.6, cor: 0.24, rug: 0.12, relevo: 0.06 }],
  [/^MAT_Coral/, { esc: 4.0, cor: 0.16, rug: 0.10, relevo: 0.025 }],
  [/^MAT_Alga/, { esc: 3.0, cor: 0.18, rug: 0.08 }],
  [/^MAT_Casa_(Folha|Grama)/, { esc: 0.9, cor: 0.20, rug: 0.10 }],
  [/^MAT_Casa_(Vaso|Tapete)/, { esc: 2.0, cor: 0.12, rug: 0.10, relevo: 0.03 }],
  [/^MAT_Tecido/, { esc: 22.0, cor: 0.08, rug: 0.08, relevo: 0.003 }],
];

// -------------------------------------------------------------------- rio
// Uniformes que todos os materiais dividem (mudar o valor aqui muda em todos de uma vez).
const AG = {
  uAgT: { value: 0 }, uAgY: { value: 0 }, uAgLiga: { value: 0 },
  uAgFluxo: { value: new THREE.Vector2(0, 1) }, uAgVel: { value: 2 },
  uAgAbs: { value: new THREE.Vector3(0.042, 0.011, 0.0048) },      // o quanto a agua come de vermelho, verde e azul por unidade
  uAgCor: { value: new THREE.Color().setRGB(0.012, 0.085, 0.17) },  // a cor da propria agua (a luz espalhada nela): azul fundo de fim de tarde
  uAgSol: { value: new THREE.Color().setRGB(1.0, 0.74, 0.46) },
  // o tunel de vidro: reta (x0, z0) -> (x1, z1), raio do tubo e a altura do tabuleiro em 48 pontos dela
  uTunA: { value: new THREE.Vector4(0, 0, 0, 0) }, uTunR: { value: 0 }, uTunH: { value: new Float32Array(48) },
  uCamTun: { value: 0 },
};
const GLSL_CAUSTICA = `
uniform float uAgT; uniform float uAgY; uniform float uAgLiga; uniform vec2 uAgFluxo; uniform float uAgVel;
uniform vec3 uAgAbs; uniform vec3 uAgCor; uniform vec3 uAgSol;
uniform vec4 uTunA; uniform float uTunR; uniform float uTunH[48]; uniform float uCamTun;
// > 0 dentro do tubo de vidro (ar): o ponto p esta acima do tabuleiro do tunel e dentro do arco
float agNoTunel(vec3 p){
  if (uTunR <= 0.0) return 0.0;
  vec2 a = uTunA.xy, b = uTunA.zw, ab = b - a;
  float t = dot(p.xz - a, ab) / dot(ab, ab);
  if (t < 0.0 || t > 1.0) return 0.0;
  float f = t * 47.0; int i = int(floor(f)); float fr = f - float(i);
  float y0 = 0.0, y1 = 0.0;
  for (int k = 0; k < 48; k++) { if (k == i) y0 = uTunH[k]; if (k == min(i + 1, 47)) y1 = uTunH[k]; }
  float yd = mix(y0, y1, fr);
  float h = p.y - yd;
  if (h < -1.3 || h > uTunR) return 0.0;
  float d = abs(dot(p.xz - a, normalize(vec2(-ab.y, ab.x))));
  return d < sqrt(max(uTunR * uTunR - max(h, 0.0) * max(h, 0.0), 0.0)) + 0.15 ? 1.0 : 0.0;
}
// rede de luz que as ondinhas fazem no fundo (iteracao "tileable water caustic"; repete a cada 1 unidade de p)
float agCaustica(vec2 p, float t){
  vec2 q = mod(p * 6.2831853, 6.2831853) - 250.0;
  vec2 i = q; float c = 1.0;
  for (int n = 0; n < 4; n++) {
    float tt = t * (1.0 - (3.5 / float(n + 1)));
    i = q + vec2(cos(tt - i.x) + sin(tt + i.y), sin(tt - i.y) + cos(tt + i.x));
    c += 1.0 / length(vec2(q.x / (sin(i.x + tt) / 0.005), q.y / (cos(i.y + tt) / 0.005)));
  }
  c /= 4.0;
  c = 1.17 - pow(c, 1.4);
  return pow(abs(c), 8.0);
}
`;

/** tudo o que fica debaixo d'agua: a cor some com a distancia percorrida na agua e o fundo ganha as causticas */
function submerso(mat) {
  if (!mat.isMeshStandardMaterial) return;
  injeta(mat, 'submerso', (sh) => {
    Object.assign(sh.uniforms, AG);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vAgW;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vec4 agP = vec4(transformed, 1.0);
        #ifdef USE_INSTANCING
          agP = instanceMatrix * agP;
        #endif
        vAgW = (modelMatrix * agP).xyz;`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vAgW;\n' + GLSL_CAUSTICA)
      .replace('#include <opaque_fragment>', `
        if (uAgLiga > 0.5 && vAgW.y < uAgY) {
          float agProf = uAgY - vAgW.y;
          float agTub = agNoTunel(vAgW);
          vec3 agN = normalize((vec4(normal, 0.0) * viewMatrix).xyz);
          // causticas: mais fortes no raso e no que esta virado para cima; andam com a correnteza
          vec2 agP1 = vAgW.xz * 0.085 - uAgFluxo * uAgT * uAgVel * 0.012;
          vec2 agP2 = vAgW.xz * 0.13 + vec2(0.37, 0.71) - uAgFluxo * uAgT * uAgVel * 0.02;
          float agSome = 1.0 - smoothstep(0.12, 0.45, length(fwidth(agP2)));
          float agC = min(agCaustica(agP1, uAgT * 0.42), agCaustica(agP2, uAgT * 0.5 + 3.0)) * 1.6
                    + agCaustica(agP2, uAgT * 0.5 + 3.0) * 0.35;
          agC *= agSome * clamp(agN.y * 0.8 + 0.2, 0.0, 1.0) * exp(-agProf * 0.04) * smoothstep(0.0, 0.5, agProf);
          outgoingLight += diffuseColor.rgb * uAgSol * agC * (agTub > 0.5 ? 2.0 : 5.0);
          // a agua entre o olho e o ponto (e a que a luz do sol atravessou para chegar ate ele)
          float agL = length(vAgW - cameraPosition);
          float agCam = cameraPosition.y > uAgY ? agL * agProf / max(cameraPosition.y - vAgW.y, 1e-3) : agL;
          if (uCamTun > 0.5) agCam = agTub > 0.5 ? 0.0 : max(0.0, agL - uTunR * 0.9);     // olhando de dentro do tubo
          else if (agTub > 0.5) agCam *= 0.35;                                             // o tubo, visto de fora
          vec3 agT = exp(-uAgAbs * (agCam + agProf * (agTub > 0.5 ? 0.12 : 0.7)));
          outgoingLight = outgoingLight * agT + uAgCor * (1.0 - agT);
        }
        #include <opaque_fragment>`);
  });
}

/**
 * a superficie do rio: quase transparente olhando de cima (aparece o fundo), espelho do ceu olhando de lado,
 * ondinhas descendo com a correnteza, brilho do sol e espuma onde a agua fica rasa (beiradas e pedras)
 */
function aguaMaterial(mapaTex, ret) {
  const mat = new THREE.MeshStandardMaterial({ color: 0x2f7fb0, roughness: 0.035, metalness: 0, transparent: true, premultipliedAlpha: true, envMapIntensity: 1.25 });
  mat.name = 'MAT_Agua_Rio';
  injeta(mat, 'agua-rio', (sh) => {
    Object.assign(sh.uniforms, AG, { uMapa: { value: mapaTex }, uRet: { value: ret } });
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vAgW;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvAgW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
        varying vec3 vAgW; uniform sampler2D uMapa; uniform vec4 uRet;
        ${GLSL_CAUSTICA}
        float agH(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float agN2(vec2 p){ vec2 i = floor(p), f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);
          return mix(mix(agH(i), agH(i + vec2(1, 0)), u.x), mix(agH(i + vec2(0, 1)), agH(i + vec2(1, 1)), u.x), u.y); }
        // altura das ondinhas: tres camadas, as grandes descendo com a correnteza e as miudas com o vento
        float agOnda(vec2 p){
          vec2 f = uAgFluxo * uAgT * uAgVel;
          return agN2(p * 0.16 - f * 0.16) * 0.55
               + agN2(mat2(0.8, -0.6, 0.6, 0.8) * p * 0.43 - f * 0.55 + vec2(uAgT * 0.12, 0.0)) * 0.30
               + agN2(mat2(0.6, 0.8, -0.8, 0.6) * p * 1.25 + vec2(-uAgT * 0.55, uAgT * 0.35)) * 0.15;
        }`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        if (agNoTunel(vAgW) > 0.5) discard;
        {
          float agD = length(vAgW - cameraPosition);
          float e = 0.06 + agD * 0.004;
          float h0 = agOnda(vAgW.xz), hx = agOnda(vAgW.xz + vec2(e, 0.0)), hz = agOnda(vAgW.xz + vec2(0.0, e));
          float forca = 1.05 / (1.0 + agD * 0.012);
          vec3 nW = normalize(vec3(-(hx - h0) / e * forca, 1.0, -(hz - h0) / e * forca));
          normal = normalize((viewMatrix * vec4(nW, 0.0)).xyz);
        }`)
      .replace('#include <opaque_fragment>', `
        float agFres = pow(1.0 - clamp(dot(normal, normalize(vViewPosition)), 0.0, 1.0), 5.0);
        float agFundo = texture2D(uMapa, (vAgW.xz - uRet.xy) / uRet.zw).r * 24.0 - 16.0;
        float agProf = uAgY - agFundo;
        // espuma: beirada da margem e tudo o que encosta na superficie, com manchas que andam com a agua
        vec2 agE = vAgW.xz * 0.9 - uAgFluxo * uAgT * uAgVel * 0.9;
        float agEsp = (1.0 - smoothstep(0.05, 0.85, agProf)) * smoothstep(0.35, 0.75, agN2(agE) * 0.6 + agN2(agE * 2.7) * 0.4 + 0.25 * (1.0 - smoothstep(0.0, 0.4, agProf)));
        vec3 agCorpo = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse;
        vec3 agBrilho = reflectedLight.directSpecular + reflectedLight.indirectSpecular;
        float agA = mix(0.07, 0.86, agFres) * mix(0.3, 1.0, smoothstep(0.3, 6.0, agProf));
        // a luz que as ondinhas juntam aparece de leve na propria superficie, no raso
        float agCa = agCaustica(vAgW.xz * 0.11 - uAgFluxo * uAgT * uAgVel * 0.015, uAgT * 0.5) * (1.0 - smoothstep(0.5, 5.0, agProf));
        agBrilho += uAgSol * agCa * 0.05;
        vec3 agBranco = vec3(0.85, 0.92, 0.95) * (agCorpo / max(diffuseColor.rgb, vec3(0.05)));
        agCorpo = mix(agCorpo, agBranco, agEsp * 0.85);
        agA = max(agA, agEsp * 0.85);
        gl_FragColor = vec4(agCorpo * agA + agBrilho * (1.0 - agEsp * 0.7), agA);`)
      .replace('#include <premultiplied_alpha_fragment>', '')
      .replace('#include <fog_fragment>', `#include <fog_fragment>
        #ifdef USE_FOG
          gl_FragColor.a = mix(gl_FragColor.a, 1.0, fogFactor);
        #endif`);
  });
  return mat;
}

// --------------------------------------------------------------------- ceu
/** ceu de final de tarde: horizonte laranja do lado do sol e rosado do outro, azul fundo no alto, o sol baixo com
 * um clarao grande e nuvens soltas acesas de laranja por baixo, andando com o vento */
function ceuAzul() {
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, depthTest: true, fog: false,
    uniforms: {
      uT: { value: 0 }, uSol: { value: new THREE.Vector3(0, 1, 0) },
      uAlto: { value: new THREE.Color().setRGB(0.05, 0.13, 0.42) }, uBaixo: { value: new THREE.Color().setRGB(1.15, 0.58, 0.26) },
      uForca: { value: 1.2 },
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
        vec3 sol = normalize(uSol);
        float s = max(dot(d, sol), 0.0);
        // do lado do sol o horizonte e laranja; do outro lado, rosa-lilas
        float lado = dot(normalize(d.xz + 1e-5), normalize(sol.xz)) * 0.5 + 0.5;
        vec3 hor = mix(vec3(0.95, 0.52, 0.52), uBaixo, lado * lado);
        vec3 meio = mix(vec3(0.46, 0.42, 0.66), vec3(0.78, 0.55, 0.52), lado * lado);
        vec3 cor = mix(hor, meio, smoothstep(0.0, 0.2, alt));
        cor = mix(cor, uAlto, smoothstep(0.12, 0.75, alt)) * uForca;
        if (d.y < 0.0) cor = mix(cor, vec3(0.78, 0.52, 0.40) * uForca, min(1.0, -d.y * 6.0));
        // o sol baixo: clarao largo, halo e o disco
        cor += vec3(1.0, 0.48, 0.16) * (pow(s, 5.0) * 0.55 + pow(s, 32.0) * 0.9) + vec3(1.0, 0.75, 0.45) * pow(s, 400.0) * 2.5;
        cor += vec3(1.0, 0.86, 0.62) * smoothstep(0.9989, 0.9994, s) * 22.0;
        if (d.y > 0.01) {
          vec2 uv = d.xz / (d.y + 0.14) * 0.85 + vec2(uT * 0.005, uT * 0.002);
          float c = fbm(uv) * 0.72 + fbm(uv * 2.9 + 4.0) * 0.28;
          float dens = smoothstep(0.56, 0.72, c);
          float miolo = smoothstep(0.56, 0.95, c);
          // nuvem: a base acesa de laranja e rosa pelo sol baixo, o miolo lilas na sombra, a borda brilhando
          float luz = 0.25 + 0.75 * pow(s, 3.0);
          vec3 nuv = mix(vec3(1.55, 0.86, 0.62) * (0.7 + 0.6 * lado), vec3(0.62, 0.50, 0.70), miolo * (1.0 - 0.6 * luz));
          nuv += vec3(1.2, 0.6, 0.25) * pow(s, 6.0) * (1.0 - miolo) * 1.6;
          cor = mix(cor, nuv, dens * smoothstep(0.01, 0.16, d.y) * 0.92);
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

// ----------------------------------------------------------------------- cor
/** o "grade" final: saturacao bem viva (puxando mais o que esta apagado), contraste e um toque quente no claro */
const COR = {
  uniforms: { tDiffuse: { value: null }, uSat: { value: 1.1 }, uVib: { value: 0.22 }, uCont: { value: 1.1 }, uQuente: { value: 1.0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float uSat; uniform float uVib; uniform float uCont; uniform float uQuente; varying vec2 vUv;
    void main(){
      vec3 c = texture2D(tDiffuse, vUv).rgb;
      float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
      float sat = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
      c = mix(vec3(l), c, uSat + uVib * (1.0 - smoothstep(0.0, 0.6, sat)));
      c = (c - 0.5) * uCont + 0.5 + 0.02;
      c *= mix(vec3(1.0), vec3(1.035, 1.0, 0.95), uQuente * smoothstep(0.35, 1.0, l));
      gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
    }`,
};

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
      vec3 w = -amp * mix(0.125, 0.23, uForca);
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
        uForca: { value: 0.48 }, uCor: { value: new THREE.Color(0.012, 0.010, 0.016) },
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

  /** desenha a cena so com normais e profundidade (o traco e a oclusao usam o mesmo desenho) */
  desenhaNormais(renderer) {
    const { scene, camera, fora } = this;
    const vis = fora.map((o) => o.visible);
    fora.forEach((o) => { if (!o.userData.traco) o.visible = false; });   // (a agua entra: debaixo dela nao ha traco)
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
    this.feito = true;
  }

  render(renderer, escreve, le) {
    const { camera } = this;
    if (!this.feito) this.desenhaNormais(renderer);
    this.feito = false;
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
  renderer.toneMappingExposure = 0.8;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  // final de tarde: o sol baixo, pela frente e pela direita da casa (sombras bem compridas, luz dourada de lado)
  const elev = THREE.MathUtils.degToRad(13), azim = THREE.MathUtils.degToRad(38);
  const dirSol = new THREE.Vector3(Math.sin(azim) * Math.cos(elev), Math.sin(elev), Math.cos(azim) * Math.cos(elev));

  // ceu azul com nuvens
  const ceu = ceuAzul();
  ceu.material.uniforms.uSol.value.copy(dirSol);
  scene.add(ceu);
  scene.background = new THREE.Color(0xe2a47c);
  scene.fog = new THREE.FogExp2(0xdcae8e, 0.00085);          // a bruma dourada do fim da tarde

  // a luz ambiente vem do proprio ceu (com um chao verde por baixo, que devolve o verde da grama)
  {
    const pm = new THREE.PMREMGenerator(renderer);
    const cena = new THREE.Scene();
    const s2 = new Sky();                     // espalhamento fisico da atmosfera: e dele que sai a cor da luz
    s2.scale.setScalar(1000);
    const u = s2.material.uniforms;
    u.turbidity.value = 3.5; u.rayleigh.value = 2.2; u.mieCoefficient.value = 0.006; u.mieDirectionalG.value = 0.86;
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
    lightDirection: dirSol.clone().negate(), lightIntensity: 7.2, lightNear: 1, lightFar: 1400, lightMargin: 320,
  });
  csm.fade = true;
  csm.lights.forEach((l, i) => {
    l.color.set(0xffb36e);
    l.shadow.bias = -0.00012 * (i + 1);
    l.shadow.normalBias = [0.012, 0.03, 0.08, 0.22][i];
    l.shadow.autoUpdate = false;        // quem decide quando redesenhar cada cascata e o render() la embaixo
  });
  const preenche = new THREE.DirectionalLight(0x9fa8ff, 0.3);      // contraluz bem fraca, so para abrir as sombras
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
  const contorno = new Contorno(scene, camera, semAO);       // o traco de desenho entra antes do brilho (para nao brilhar)
  // a oclusao usa as normais e a profundidade que o traco ja desenha (uma cena a menos por quadro)
  const preNormais = new Pass();
  preNormais.needsSwap = false;
  preNormais.render = (r) => { if (gtao.enabled) contorno.desenhaNormais(r); };
  gtao.setGBuffer(contorno.alvo.depthTexture, contorno.alvo.texture);
  for (const mt of [gtao.gtaoMaterial, gtao.pdMaterial]) {
    if (!mt) continue;
    if (mt.uniforms.tNormal) mt.uniforms.tNormal.value = contorno.alvo.texture;
    if (mt.uniforms.tDepth) mt.uniforms.tDepth.value = contorno.alvo.depthTexture;
  }
  composer.addPass(preNormais);
  composer.addPass(gtao);
  composer.addPass(contorno);
  contorno.enabled = false;            // sem o traco preto de desenho: imagem realista (as normais dele seguem servindo a oclusao)
  const brilho = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.12, 0.3, 2.6);     // brilho curto: nada de imagem esfumacada
  composer.addPass(brilho);
  composer.addPass(new OutputPass());
  const cor = new ShaderPass(COR);
  composer.addPass(cor);
  const nitidez = new ShaderPass(NITIDEZ);
  composer.addPass(nitidez);

  let nivel = 'ultra', larg = 4, alt = 4, quadroN = 0;
  const anisMax = renderer.capabilities.getMaxAnisotropy();
  const ENV0 = scene.environmentIntensity, PRE0 = preenche.intensity, EXP0 = renderer.toneMappingExposure;
  let penumbra = 0, comodo = null;        // 0 = la fora, 1 = a camera esta dentro do quarto
  const CADA = [1, 1, 2, 3];             // so a cascata mais longe pula quadro (senao a sombra 'nada' com o carro andando)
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
      for (const k of ['map', 'normalMap', 'roughnessMap', 'emissiveMap']) if (m[k]) m[k].anisotropy = anisMax;      // textura nitida mesmo vista de lado
      const r = RECEITAS.find(([re]) => re.test(m.name));
      if (r) detalhe(m, r[1]);
      submerso(m);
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
    /**
     * Os fachos de sol que entram pelas frestas e pela porta da casa (cc = corredor_casa do circuito, ja em unidades
     * do jogo): laminas de luz com poeira boiando, da abertura ate o assoalho na direcao do sol; com a camera la
     * dentro o comodo escurece um pouco e os fachos ficam fortes (o brilho estoura neles).
     */
    casaSol(cc) {
      const piso = cc.piso;
      const raios = new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false,
        uniforms: { uForca: { value: 0.12 }, uT: { value: 0 } },
        vertexShader: `attribute float aT; varying float vT; varying vec3 vW;
          void main(){ vT = aT; vW = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.0); }`,
        fragmentShader: `varying float vT; varying vec3 vW; uniform float uForca; uniform float uT;
          float h(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
          float n(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
            return mix(mix(mix(h(i), h(i+vec3(1,0,0)), f.x), mix(h(i+vec3(0,1,0)), h(i+vec3(1,1,0)), f.x), f.y),
                       mix(mix(h(i+vec3(0,0,1)), h(i+vec3(1,0,1)), f.x), mix(h(i+vec3(0,1,1)), h(i+vec3(1,1,1)), f.x), f.y), f.z); }
          void main(){
            float poeira = 0.55 + 0.9 * n(vW * 0.35 + vec3(uT * 0.08, -uT * 0.05, uT * 0.06));
            float grao = smoothstep(0.82, 0.98, n(vW * 2.6 + vec3(0.0, -uT * 0.4, uT * 0.2)));    // ciscos brilhando
            float some = 1.0 - vT;                // o facho morre a poucos passos da fresta: nao cruza a sala nem sai pela porta
            float a = uForca * (poeira + grao * 2.5) * smoothstep(0.0, 0.06, vT) * some * some;
            gl_FragColor = vec4(vec3(1.0, 0.86, 0.58) * a, 1.0);
          }`,
      });
      const pos = [], at = [], idx = [];
      const ALC_FACHO = 15;                        // comprimento do facho de sol, a partir da fresta
      const lamina = (p0, p1) => {
        const b = pos.length / 3;
        for (const p of [p0, p1]) {
          // ate o assoalho, mas nunca alem de ALC_FACHO nem das paredes do comodo (com o sol baixo o facho cruzaria
          // a sala toda e sairia pela porta, virando um clarao na cara de quem sai da casa)
          let t = Math.min((p[1] - piso - 0.2) / dirSol.y, ALC_FACHO);
          if (dirSol.x > 1e-3) t = Math.min(t, (p[0] - cc.x0 - 1.0) / dirSol.x); else if (dirSol.x < -1e-3) t = Math.min(t, (p[0] - cc.x1 + 1.0) / dirSol.x);
          if (dirSol.z > 1e-3) t = Math.min(t, (p[2] - cc.z0 - 1.0) / dirSol.z); else if (dirSol.z < -1e-3) t = Math.min(t, (p[2] - cc.z1 + 1.0) / dirSol.z);
          t = Math.max(t, 0);
          pos.push(p[0], p[1], p[2], p[0] - dirSol.x * t, p[1] - dirSol.y * t, p[2] - dirSol.z * t);
          at.push(0, t / ALC_FACHO);
        }
        idx.push(b, b + 1, b + 3, b, b + 3, b + 2);
      };
      const abre = (eixo, plano, u0, u1, y0, y1, nu, nv) => {
        const pt = (u, y) => (eixo === 'z' ? [u, y, plano] : [plano, y, u]);
        for (let i = 0; i < nu; i++) { const u = u0 + (u1 - u0) * (i + 0.5) / nu; lamina(pt(u, y0), pt(u, y1)); }
        for (let i = 0; i < nv; i++) { const y = y0 + (y1 - y0) * (i + 0.5) / nv; lamina(pt(u0, y), pt(u1, y)); }
      };
      for (const [eixo, plano, u0, u1, y0, y1] of cc.frestas || []) abre(eixo, plano, u0, u1, y0, y1, 3, 10);
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute('aT', new THREE.Float32BufferAttribute(at, 1));
      g.setIndex(idx);
      const feixe = new THREE.Mesh(g, raios);
      feixe.frustumCulled = false; feixe.renderOrder = 5;
      scene.add(feixe);
      semAO.push(feixe);
      // (as manchas de sol no assoalho saem da sombra do proprio sol, que passa pelas frestas de verdade)
      comodo = { foco: null, raios, x0: cc.x0, x1: cc.x1, z0: cc.z0, z1: cc.z1, piso, teto: cc.teto, casa: true };
    },
    /** chamado a cada quadro: escurece o ambiente quando a camera esta dentro do quarto (so sobram a lampada e o sol da janela) */
    ambiente(dt) {
      if (!comodo) return;
      const p = camera.position, c = comodo;
      const dentro = p.x > c.x0 && p.x < c.x1 && p.z > c.z0 && p.z < c.z1 && p.y > c.piso && p.y < c.teto + 6;
      penumbra += ((dentro ? 1 : 0) - penumbra) * Math.min(1, dt * 2.2);
      scene.environmentIntensity = ENV0 * (1 - (c.casa ? 0.5 : 0.74) * penumbra);
      preenche.intensity = PRE0 * (1 - 0.85 * penumbra);
      renderer.toneMappingExposure = EXP0 * (1 + (c.casa ? 0.04 : 0.16) * penumbra);
      c.raios.uniforms.uForca.value = c.casa ? 0.03 + 0.05 * penumbra : 0.018 + 0.017 * penumbra;
      // a sombra da lampada: todo quadro la dentro, de vez em quando la fora
      if (c.foco && (penumbra > 0.02 ? quadroN % 2 === 0 : quadroN % 45 === 0)) c.foco.shadow.needsUpdate = true;
    },
    qualidade(q) {
      nivel = q;
      gtao.enabled = q === 'ultra';
      brilho.enabled = q !== 'leve';
      nitidez.uniforms.uForca.value = 1.0;
      nitidez.enabled = true;
      V.tamanho(larg, alt);
    },
    tamanho(w, h) {
      larg = w; alt = h;
      const pr = Math.min(devicePixelRatio, nivel === 'ultra' ? 2 : nivel === 'alto' ? 1.5 : 1);
      // superamostragem: a cena e desenhada com mais pontos do que a tela tem e encolhida no fim (cada ponto da tela
      // vira a media de varios). E o que deixa fio de trigo, corda e beirada lisos e nitidos, sem serrilhado nem borrao
      const sup = nivel === 'ultra' ? 1.5 : nivel === 'alto' ? 1.25 : 1;
      const interno = Math.min(pr * sup, 3, 4096 / Math.max(w, h));
      renderer.setPixelRatio(pr);
      renderer.setSize(w, h, false);
      composer.setPixelRatio(interno);
      composer.setSize(w, h);
      nitidez.uniforms.uPx.value.set(1 / (w * pr), 1 / (h * pr));      // o realce final trabalha no ponto da TELA
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      csm.updateFrustums();
    },
    /**
     * O rio: a superficie da agua (A = agua do circuito: altura, retangulo, direcao e velocidade da correnteza)
     * e o mapa de alturas do fundo (para a espuma das beiradas e o raso). Liga a cor e as causticas debaixo d'agua.
     */
    agua(A, mapa) {
      AG.uAgY.value = A.y; AG.uAgLiga.value = 1;
      AG.uAgFluxo.value.set(A.fluxo[0], A.fluxo[1]).normalize();
      AG.uAgVel.value = A.vel;
      const { nx, nz, h, C, X0, Z0 } = mapa;
      const dados = new Uint8Array(nx * nz);
      for (let k = 0; k < dados.length; k++) dados[k] = Math.max(0, Math.min(255, Math.round((h[k] + 16) / 24 * 255)));
      const tex = new THREE.DataTexture(dados, nx, nz, THREE.RedFormat, THREE.UnsignedByteType);
      tex.magFilter = tex.minFilter = THREE.LinearFilter;
      tex.unpackAlignment = 1;          // linhas de um byte por ponto, sem enchimento
      tex.needsUpdate = true;
      const ret = new THREE.Vector4(X0 - C / 2, Z0 - C / 2, nx * C, nz * C);
      const geo = new THREE.PlaneGeometry(A.x1 - A.x0, A.z1 - A.z0).rotateX(-Math.PI / 2);
      const agua = new THREE.Mesh(geo, aguaMaterial(tex, ret));
      agua.position.set((A.x0 + A.x1) / 2, A.y, (A.z0 + A.z1) / 2);
      agua.receiveShadow = true;
      agua.name = 'agua';
      agua.userData.traco = true;     // no traco ela entra (o fundo fica macio, sem linhas, e a beira da margem ganha linha)
      scene.add(agua);
      semAO.push(agua);               // na oclusao nao: o fundo e os corais continuam com a sombra de contato deles
      // a mesma agua vista por baixo (de dentro do tunel): um teto claro, verde-agua, que brilha onde o sol bate
      const baixo = new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB(0.22, 0.62, 0.62), transparent: true, opacity: 0.72,
        side: THREE.BackSide, depthWrite: false, fog: false });
      injeta(baixo, 'agua-baixo', (sh) => {
        Object.assign(sh.uniforms, AG);
        sh.vertexShader = sh.vertexShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vAgW;')
          .replace('#include <begin_vertex>', '#include <begin_vertex>\nvAgW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
        sh.fragmentShader = sh.fragmentShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vAgW;\n' + GLSL_CAUSTICA)
          .replace('#include <color_fragment>', `#include <color_fragment>
            if (agNoTunel(vAgW) > 0.5) discard;
            float agC = agCaustica(vAgW.xz * 0.07 - uAgFluxo * uAgT * uAgVel * 0.012, uAgT * 0.45);
            diffuseColor.rgb += vec3(0.55, 0.85, 0.8) * agC * 0.9;`);
      });
      const teto = new THREE.Mesh(geo, baixo);
      teto.position.copy(agua.position);
      teto.name = 'agua-por-baixo';
      teto.renderOrder = 1;
      scene.add(teto);
      semAO.push(teto);
      return agua;
    },
    /** avisa se a camera esta dentro do tubo (dai o que esta la fora fica verde-agua e o de dentro nao) */
    camNoTunel(dentro) { AG.uCamTun.value = dentro ? 1 : 0; },
    /** o tunel de vidro: a agua some de dentro dele e o que esta dentro nao ganha a cor da agua */
    tunel({ x0, z0, x1, z1, R, alts }) {
      AG.uTunA.value.set(x0, z0, x1, z1);
      AG.uTunR.value = R;
      AG.uTunH.value.set(alts);
    },
    /**
     * Grama de fio: o material dos tufos (cada copia e um tufo de fios finos). Os fios balancam com o vento
     * (rajadas que correm pelo campo), mudam de tom em manchas e encolhem ate sumir perto de uFim (sem corte seco).
     * Atributo aH = altura no fio (0 no pe, 1 na ponta).
     */
    grama() {
      const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.82, metalness: 0, side: THREE.DoubleSide, envMapIntensity: 0.7 });
      mat.name = 'MAT_Grama_Fio';
      const fim = { value: 90 };
      injeta(mat, 'grama-fio', (sh) => {
        Object.assign(sh.uniforms, { uAgT: AG.uAgT, uGrFim: fim });
        sh.vertexShader = sh.vertexShader
          .replace('#include <common>', '#include <common>\nattribute float aH; uniform float uAgT; uniform float uGrFim;')
          .replace('#include <begin_vertex>', `#include <begin_vertex>
            vec3 grB = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
            // rajadas: ondas largas que correm pelo campo na direcao do vento, mais um tremido miudo
            float grFase = dot(grB.xz, vec2(0.8, 0.6)) * 0.09 - uAgT * 1.6;
            float grV = 0.55 + 0.45 * sin(grFase) * sin(grFase * 0.37 + 1.3) + 0.12 * sin(uAgT * 4.1 + grB.x * 0.7 + grB.z * 0.5);
            vec3 grW = vec3(0.8, 0.0, 0.6) * grV * 0.42 * aH * aH;
            mat3 grR = mat3(instanceMatrix);
            transformed += transpose(grR) * grW / max(dot(grR[0], grR[0]), 1e-4);
            transformed.y -= 0.18 * grV * aH * aH * aH;
            float grD = length(grB.xz - cameraPosition.xz);
            transformed *= 1.0 - smoothstep(uGrFim * 0.62, uGrFim, grD);`)
          .replace('#include <color_vertex>', `#include <color_vertex>
            {
              vec3 grQ = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
              float grM = sin(grQ.x * 0.061 + sin(grQ.z * 0.043) * 2.0) * sin(grQ.z * 0.057 + 0.7) * 0.5 + 0.5;
              float grP = fract(sin(dot(grQ.xz, vec2(12.9898, 78.233))) * 43758.5453);
              vColor.rgb *= mix(vec3(0.86, 0.95, 0.82), vec3(1.04, 1.06, 0.82), grM) * (0.9 + 0.2 * grP);
            }`);
        sh.fragmentShader = sh.fragmentShader
          .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>
            #ifdef DOUBLE_SIDED
              normal *= faceDirection;      // os dois lados do fio usam a mesma normal (quase para cima): nada de lado escuro
            #endif`);
      });
      return { mat, fim };
    },
    render(t) {
      ceu.material.uniforms.uT.value = t;
      AG.uAgT.value = t % 1800;          // (numero pequeno: o ruido do shader perde precisao com tempo grande)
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
