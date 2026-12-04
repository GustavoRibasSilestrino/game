// efeitos.js — o vento da velocidade (riscos brancos passando pelo carro quando ele acelera) e o nitro
// (labareda de chama viva no escapamento, fagulhas e fumaca que fica para tras). Tudo em poucas malhas, sem textura.
import * as THREE from 'three';

const GLSL_RUIDO = `
  float efH(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float efN(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(efH(i), efH(i + vec2(1, 0)), f.x), mix(efH(i + vec2(0, 1)), efH(i + vec2(1, 1)), f.x), f.y); }`;

// ------------------------------------------------------------------ vento
/**
 * Riscos de vento: fios brancos e finos parados no ar, que o carro atravessa (por isso passam para tras). Aparecem
 * com a velocidade e mais ainda acelerando e no turbo; cada um e uma tira virada para a camera, esticada no rumo do carro.
 */
export class Vento {
  constructor(scene, visual, n = 90) {
    this.n = n;
    this.fios = Array.from({ length: n }, () => ({ p: new THREE.Vector3(), t: 9, vida: 1, comp: 1, larg: 0.03, forca: 0 }));
    const geo = new THREE.BufferGeometry();
    this.pos = new Float32Array(n * 12);
    this.alfa = new Float32Array(n * 4);
    const uv = new Float32Array(n * 8), idx = [];
    for (let k = 0; k < n; k++) {
      uv.set([0, -1, 0, 1, 1, -1, 1, 1], k * 8);
      const b = k * 4;
      idx.push(b, b + 1, b + 3, b, b + 3, b + 2);
    }
    geo.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('aAlfa', new THREE.BufferAttribute(this.alfa, 1).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    geo.setIndex(idx);
    const mat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false,
      vertexShader: `attribute float aAlfa; varying vec2 vUv; varying float vA;
        void main(){ vUv = uv; vA = aAlfa; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `varying vec2 vUv; varying float vA;
        void main(){
          // fino no meio, apagando nas duas pontas (a de tras mais comprida, como um rastro)
          float a = vA * (1.0 - vUv.y * vUv.y) * smoothstep(0.0, 0.55, vUv.x) * smoothstep(1.0, 0.82, vUv.x);
          gl_FragColor = vec4(vec3(1.6, 1.6, 1.55), a);
        }`,
    });
    this.malha = new THREE.Mesh(geo, mat);
    this.malha.frustumCulled = false;
    this.malha.renderOrder = 6;
    this.malha.name = 'vento';
    scene.add(this.malha);
    if (visual) visual.semAO.push(this.malha);
    this.sobra = 0;
    this.dir = new THREE.Vector3(0, 0, 1); this.lado = new THREE.Vector3(); this.olho = new THREE.Vector3(); this.a = new THREE.Vector3(); this.b = new THREE.Vector3();
  }

  /** pos = carro no mundo; vel = velocidade dele no mundo; forca 0..1 (quanto vento aparece) */
  atualiza(dt, pos, vel, forca, camera) {
    const v = vel.length();
    if (v > 1) this.dir.copy(vel).multiplyScalar(1 / v);
    const d = this.dir;
    this.lado.set(d.z, 0, -d.x).normalize();
    // nascem na frente do carro, em volta dele (nunca no meio: nao tapam o carrinho)
    this.sobra += 150 * forca * dt;
    while (this.sobra >= 1) {
      this.sobra -= 1;
      const f = this.fios.find((q) => q.t >= q.vida);
      if (!f) break;
      const lado = (Math.random() < 0.5 ? -1 : 1) * (1.1 + Math.random() * 4.2), cima = 0.25 + Math.random() * 3.0;
      f.p.copy(pos).addScaledVector(d, -2 + Math.random() * 18).addScaledVector(this.lado, lado);
      f.p.y += cima;
      f.t = 0; f.vida = 0.28 + Math.random() * 0.3;
      f.comp = v * (0.09 + Math.random() * 0.09);
      f.larg = 0.03 + Math.random() * 0.04;
      f.forca = (0.5 + Math.random() * 0.45) * forca;
    }
    let vivos = 0;
    for (let k = 0; k < this.n; k++) {
      const f = this.fios[k], o = k * 12;
      f.t += dt;
      if (f.t >= f.vida) { this.alfa.fill(0, k * 4, k * 4 + 4); continue; }
      vivos++;
      const x = f.t / f.vida, alfa = f.forca * Math.sin(Math.PI * x);
      this.olho.subVectors(camera.position, f.p);
      this.a.crossVectors(d, this.olho).normalize().multiplyScalar(f.larg);
      this.b.copy(f.p).addScaledVector(d, -f.comp * 0.5);
      this.pos[o] = this.b.x - this.a.x; this.pos[o + 1] = this.b.y - this.a.y; this.pos[o + 2] = this.b.z - this.a.z;
      this.pos[o + 3] = this.b.x + this.a.x; this.pos[o + 4] = this.b.y + this.a.y; this.pos[o + 5] = this.b.z + this.a.z;
      this.b.addScaledVector(d, f.comp);
      this.pos[o + 6] = this.b.x - this.a.x; this.pos[o + 7] = this.b.y - this.a.y; this.pos[o + 8] = this.b.z - this.a.z;
      this.pos[o + 9] = this.b.x + this.a.x; this.pos[o + 10] = this.b.y + this.a.y; this.pos[o + 11] = this.b.z + this.a.z;
      this.alfa.fill(alfa, k * 4, k * 4 + 4);
    }
    this.malha.visible = vivos > 0;
    if (!vivos) return;
    this.malha.geometry.attributes.position.needsUpdate = true;
    this.malha.geometry.attributes.aAlfa.needsUpdate = true;
  }
}

// ------------------------------------------------------------------ nitro
/** o material da labareda (um cone aberto): chama rasgada que corre da boca para a ponta. cor0 no pe, cor1 na ponta */
export function materialChama(cor0, cor1, tempo) {
  return new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false,
    uniforms: { uT: tempo, uF: { value: 1 }, uC0: { value: new THREE.Color().setRGB(...cor0) }, uC1: { value: new THREE.Color().setRGB(...cor1) } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec2 vUv; uniform float uT; uniform float uF; uniform vec3 uC0; uniform vec3 uC1;
      ${GLSL_RUIDO}
      void main(){
        float v = vUv.y;                                   // 0 na boca do cano, 1 na ponta
        float u = vUv.x * 6.2831853;
        vec2 q = vec2(cos(u), sin(u)) * 1.6;               // (em volta do cone, sem emenda)
        float r = efN(q * 1.7 + vec2(0.0, v * 5.0 - uT * 16.0)) * 0.6 + efN(q * 4.1 + vec2(3.0, v * 11.0 - uT * 27.0)) * 0.4;
        float corpo = smoothstep(1.0, 0.2, v + (r - 0.35) * 0.9) * smoothstep(0.0, 0.04, v);
        vec3 cor = mix(uC0, uC1, smoothstep(0.05, 0.75, v + r * 0.25));
        cor = mix(vec3(3.2, 3.0, 2.8), cor, smoothstep(0.0, 0.22, v));       // a boca quase branca
        gl_FragColor = vec4(cor * corpo * uF, 1.0);
      }`,
  });
}

const MAXP = 260;
function nuvem(fragmento, aditivo) {
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(MAXP * 3), info = new Float32Array(MAXP * 3);
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage));
  geo.setAttribute('aInfo', new THREE.BufferAttribute(info, 3).setUsage(THREE.DynamicDrawUsage));
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, fog: false, blending: aditivo ? THREE.AdditiveBlending : THREE.NormalBlending,
    uniforms: { uEsc: { value: 600 } },
    vertexShader: `attribute vec3 aInfo; uniform float uEsc; varying float vT; varying float vS;
      void main(){
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_Position = projectionMatrix * mv;
        gl_PointSize = min(380.0, aInfo.x * uEsc / max(0.05, -mv.z));
        vT = aInfo.y; vS = aInfo.z;
      }`,
    fragmentShader: `varying float vT; varying float vS;\n${GLSL_RUIDO}\n${fragmento}`,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 7;
  return { pts, pos, info, geo, mat };
}

/**
 * As particulas do nitro. fogo e fagulha somam luz (aditivo); a fumaca e clara, cresce e some.
 * tipo: 0 = lingua de fogo, 1 = fumaca, 2 = fagulha
 */
export class Nitro {
  constructor(scene, visual) {
    this.fogo = nuvem(`
      void main(){
        vec2 p = gl_PointCoord * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0) discard;
        if (vS > 1.5) {                     // fagulha: um pontinho que esfria de amarelo para vermelho
          vec3 c = mix(vec3(4.0, 3.2, 1.6), vec3(2.6, 0.5, 0.05), vT);
          gl_FragColor = vec4(c * pow(1.0 - r, 2.0) * (1.0 - vT * vT), 1.0);
          return;
        }
        float n = efN(p * 2.4 + vS * 31.0 + vec2(0.0, vT * 3.0));
        float a = pow(max(0.0, 1.0 - r - (n - 0.5) * 0.5), 1.4);
        vec3 c = mix(vec3(1.2, 1.9, 3.6), vec3(3.4, 1.5, 0.3), smoothstep(0.0, 0.3, vT));    // azul na boca, laranja depois
        c = mix(c, vec3(1.5, 0.22, 0.03), smoothstep(0.45, 1.0, vT));
        gl_FragColor = vec4(c * a * (1.0 - vT), 1.0);
      }`, true);
    this.fumo = nuvem(`
      void main(){
        vec2 p = gl_PointCoord * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0) discard;
        // bola fofa: a borda rasgada por ruido que gira devagar com a idade
        float g = vS * 6.2831 + vT * 1.6;
        vec2 q = mat2(cos(g), -sin(g), sin(g), cos(g)) * p;
        float n = efN(q * 2.1 + vS * 17.0) * 0.65 + efN(q * 4.7 + vS * 5.0) * 0.35;
        float a = smoothstep(1.0, 0.15, r + (n - 0.5) * 0.75);
        float some = smoothstep(0.0, 0.1, vT) * pow(1.0 - vT, 1.35);
        // perto do fogo ela pega o laranja dele; depois vira um cinza claro, mais escuro embaixo
        vec3 c = mix(vec3(1.5, 0.85, 0.42), vec3(0.78, 0.74, 0.72), smoothstep(0.0, 0.3, vT));
        c *= 0.78 + 0.3 * n - 0.16 * p.y;
        gl_FragColor = vec4(c, a * some * 0.5);
      }`, false);
    this.fogo.pts.name = 'nitro-fogo'; this.fumo.pts.name = 'nitro-fumaca';
    scene.add(this.fumo.pts, this.fogo.pts);
    if (visual) visual.semAO.push(this.fumo.pts, this.fogo.pts);
    this.ps = Array.from({ length: MAXP * 2 }, () => ({ p: new THREE.Vector3(), v: new THREE.Vector3(), t: 9, vida: 1, s0: 0, s1: 0, tipo: 0, semente: 0 }));
    this.sobra = [0, 0, 0];
    this.tmp = new THREE.Vector3();
  }

  nasce(tipo, boca, dir, vel) {
    const p = this.ps.find((q) => q.t >= q.vida);
    if (!p) return;
    const R = () => Math.random() - 0.5;
    p.tipo = tipo; p.t = 0; p.semente = Math.random();
    if (tipo === 0) {
      p.p.copy(boca).addScaledVector(dir, Math.random() * 0.25);
      p.v.copy(vel).multiplyScalar(0.8).addScaledVector(dir, 4 + Math.random() * 5);
      p.v.x += R() * 1.6; p.v.y += R() * 1.6; p.v.z += R() * 1.6;
      p.vida = 0.12 + Math.random() * 0.16; p.s0 = 0.34 + Math.random() * 0.2; p.s1 = 0.06;
    } else if (tipo === 1) {
      p.p.copy(boca).addScaledVector(dir, 0.5 + Math.random() * 0.5);
      p.v.copy(vel).multiplyScalar(0.3).addScaledVector(dir, 1.5 + Math.random() * 2);
      p.v.x += R() * 1.2; p.v.y += 0.6 + Math.random() * 1.1; p.v.z += R() * 1.2;
      p.vida = 0.7 + Math.random() * 0.7; p.s0 = 0.3 + Math.random() * 0.15; p.s1 = 1.5 + Math.random() * 1.1;
    } else {
      p.p.copy(boca);
      p.v.copy(vel).multiplyScalar(0.6).addScaledVector(dir, 5 + Math.random() * 8);
      p.v.x += R() * 5; p.v.y += 1 + Math.random() * 4; p.v.z += R() * 5;
      p.vida = 0.3 + Math.random() * 0.35; p.s0 = 0.07 + Math.random() * 0.05; p.s1 = 0.03;
    }
  }

  /**
   * boca = a ponta do escapamento no mundo; dir = para onde o fogo sai; vel = velocidade do carro no mundo;
   * forca 0..1 = o turbo; alturaPx = altura (em pixels) da imagem que esta sendo desenhada
   */
  atualiza(dt, boca, dir, vel, forca, camera, alturaPx) {
    const taxa = [150, 46, 34];
    if (forca > 0.05) for (let tipo = 0; tipo < 3; tipo++) {
      this.sobra[tipo] += taxa[tipo] * forca * dt;
      while (this.sobra[tipo] >= 1) { this.sobra[tipo] -= 1; this.nasce(tipo, boca, dir, vel); }
    }
    let nf = 0, ns = 0;
    const F = this.fogo, S = this.fumo;
    for (const p of this.ps) {
      if (p.t >= p.vida) continue;
      p.t += dt;
      if (p.t >= p.vida) continue;
      const x = p.t / p.vida;
      if (p.tipo === 1) { p.v.multiplyScalar(Math.exp(-1.6 * dt)); p.v.y += 0.9 * dt; }       // a fumaca freia e sobe
      else if (p.tipo === 2) p.v.y -= 14 * dt;                                                 // a fagulha cai
      else p.v.multiplyScalar(Math.exp(-3 * dt));
      p.p.addScaledVector(p.v, dt);
      const tam = p.s0 + (p.s1 - p.s0) * (p.tipo === 1 ? Math.sqrt(x) : x);
      const alvo = p.tipo === 1 ? S : F, k = p.tipo === 1 ? ns++ : nf++;
      if (k >= MAXP) continue;
      alvo.pos[k * 3] = p.p.x; alvo.pos[k * 3 + 1] = p.p.y; alvo.pos[k * 3 + 2] = p.p.z;
      alvo.info[k * 3] = tam; alvo.info[k * 3 + 1] = x; alvo.info[k * 3 + 2] = p.tipo === 2 ? 2 + p.semente : p.semente;
    }
    const esc = alturaPx * 0.5 / Math.tan(THREE.MathUtils.degToRad(camera.fov) * 0.5);
    for (const [g, n] of [[F, Math.min(nf, MAXP)], [S, Math.min(ns, MAXP)]]) {
      g.pts.visible = n > 0;
      g.geo.setDrawRange(0, n);
      g.mat.uniforms.uEsc.value = esc;
      if (!n) continue;
      g.geo.attributes.position.needsUpdate = true;
      g.geo.attributes.aInfo.needsUpdate = true;
    }
  }
}
