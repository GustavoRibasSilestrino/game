// campo.js — o trigal. Cada canteiro de trigo do circuito (D.trigo) e plantado com "cartoes" cruzados: tres planos
// em estrela com uma textura de pes de trigo desenhada na hora (colmo, folhas, espiga de graos e as barbas), recortada
// pelo alfa. Os cartoes dobram com o vento (rajadas que correm pelo campo, as mesmas da grama), clareiam na crista
// da rajada e acendem contra o sol baixo. Um InstancedMesh por canteiro (o que fica fora da tela nao e desenhado).
import * as THREE from 'three';
import { injeta } from './visual.js';

const TAM = 1024;

function sorteio(semente) {
  let s = semente >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}

/** a textura: ~110 pes de trigo em tres camadas (os de tras mais escuros), com espiga e barbas, fundo transparente */
function texturaTrigo(anis) {
  const cv = document.createElement('canvas');
  cv.width = cv.height = TAM;
  const g = cv.getContext('2d');
  const rnd = sorteio(20240917);
  const R = (a, b) => a + (b - a) * rnd();
  g.lineCap = 'round'; g.lineJoin = 'round';

  const pe = (x0, alto, tom, grosso) => {
    // colmo: curva suave do chao ate a base da espiga
    // perto das beiradas do desenho tudo pende para dentro (nada cortado ao meio na borda do cartao)
    const dentro = x0 < TAM * 0.3 ? 1 : x0 > TAM * 0.7 ? -1 : 0;
    const pende = (dentro ? dentro * R(0, 0.05) : R(-0.05, 0.05)) * TAM, xT = x0 + pende + R(-14, 14), yT = TAM - alto;
    const xc = x0 + pende * 0.2, yc = TAM - alto * 0.55;
    const cor = (h, s, l) => `hsl(${h} ${s}% ${l * tom}%)`;
    const grad = g.createLinearGradient(0, TAM, 0, yT);
    grad.addColorStop(0, cor(62, 38, 30)); grad.addColorStop(0.45, cor(50, 52, 44)); grad.addColorStop(1, cor(44, 66, 56));
    g.strokeStyle = grad; g.lineWidth = grosso;
    g.beginPath(); g.moveTo(x0, TAM + 4); g.quadraticCurveTo(xc, yc, xT, yT); g.stroke();
    // folhas: laminas compridas que saem do colmo e caem para o lado
    const nf = rnd() < 0.5 ? 1 : 2;
    for (let k = 0; k < nf; k++) {
      const t = R(0.22, 0.6), lado = dentro || (rnd() < 0.5 ? -1 : 1);
      const bx = (1 - t) * (1 - t) * x0 + 2 * (1 - t) * t * xc + t * t * xT, by = (1 - t) * (1 - t) * TAM + 2 * (1 - t) * t * yc + t * t * yT;
      const comp = R(0.13, 0.24) * TAM, cai = R(0.02, 0.1) * TAM;
      const px = bx + lado * comp * 0.8, py = by - comp * 0.55 + cai;
      const mx = bx + lado * comp * 0.35, my = by - comp * 0.62;
      g.fillStyle = cor(R(52, 70), 44, R(40, 52));
      g.beginPath(); g.moveTo(bx, by);
      g.quadraticCurveTo(mx - lado * 2, my - 7, px, py);
      g.quadraticCurveTo(mx + lado * 2, my + 7, bx, by + 5);
      g.fill();
    }
    // espiga: graos em duas fileiras alternadas, afinando para a ponta, e as barbas compridas
    const ex = xT - xc, ey = yT - yc, en = Math.hypot(ex, ey) || 1;
    let dx = ex / en + (dentro ? dentro * R(0, 0.12) : R(-0.12, 0.12)), dy = ey / en;
    const dn = Math.hypot(dx, dy); dx /= dn; dy /= dn;
    const nx = -dy, ny = dx;
    const compE = R(0.105, 0.14) * TAM, NG = 10, larg = grosso * 2.3;
    const barbas = [];
    for (let k = 0; k < NG; k++) {
      const t = k / (NG - 1), afina = 1 - 0.55 * t * t;
      // a espiga pende um pouco com o peso
      const cx = xT + dx * compE * t + nx * compE * 0.1 * t * t * Math.sign(pende || 1), cy = yT + dy * compE * t + ny * compE * 0.1 * t * t * Math.sign(pende || 1);
      for (const lado of [-1, 1]) {
        if (k === NG - 1 && lado === 1) continue;
        const gx = cx + nx * lado * larg * 0.42 * afina + dx * (lado > 0 ? compE / NG * 0.5 : 0);
        const gy = cy + ny * lado * larg * 0.42 * afina + dy * (lado > 0 ? compE / NG * 0.5 : 0);
        const ang = Math.atan2(dy, dx) + lado * 0.42;
        const rl = compE / NG * 0.95, rc = larg * 0.36 * afina;
        const gg = g.createRadialGradient(gx - nx * 2, gy - ny * 2, 1, gx, gy, rl);
        gg.addColorStop(0, cor(47, 86, 76)); gg.addColorStop(0.6, cor(43, 78, 60)); gg.addColorStop(1, cor(36, 70, 40));
        g.fillStyle = gg;
        g.beginPath(); g.ellipse(gx, gy, rl, rc, ang, 0, Math.PI * 2); g.fill();
        g.strokeStyle = cor(34, 62, 30); g.lineWidth = 1.1; g.stroke();
        barbas.push([gx, gy, ang + lado * R(-0.1, 0.25), R(0.06, 0.115) * TAM * (0.75 + 0.25 * t)]);
      }
    }
    g.lineWidth = 1.5;
    for (const [bx, by, a, c] of barbas) {
      g.strokeStyle = `hsl(${R(44, 50)} 80% ${R(66, 80) * tom}% / 0.9)`;
      g.beginPath(); g.moveTo(bx, by);
      g.quadraticCurveTo(bx + Math.cos(a) * c * 0.5 + R(-5, 5), by + Math.sin(a) * c * 0.5, bx + Math.cos(a) * c, by + Math.sin(a) * c + R(-6, 6));
      g.stroke();
    }
  };

  // tres camadas: fundo (escuro e baixo), meio e frente (claro e alto). As beiradas ficam livres (sem pe cortado ao meio)
  // (o pe mais alto + a espiga + a barba cabem no desenho: nada encosta no topo)
  const camadas = [[34, 0.54, 0.64, 0.6, 6.0], [38, 0.6, 0.7, 0.8, 6.5], [38, 0.64, 0.72, 1.0, 7.0]];
  for (const [n, a0, a1, tom, grosso] of camadas) {
    const xs = [];
    for (let k = 0; k < n; k++) xs.push((k + R(0.15, 0.85)) / n);
    for (let k = xs.length - 1; k > 0; k--) { const j = Math.floor(rnd() * (k + 1)); [xs[k], xs[j]] = [xs[j], xs[k]]; }
    for (const x of xs) pe(TAM * (0.09 + 0.82 * x), TAM * R(a0, a1), tom, grosso * R(0.85, 1.15));
  }
  // la embaixo, a massa de colmos fecha (nao da para ver o chao atraves) e escurece: e a sombra de dentro do trigal
  for (let k = 0; k < 120; k++) {
    const x = TAM * R(0.1, 0.9), alto = TAM * R(0.2, 0.45);
    g.strokeStyle = `hsl(${R(48, 62)} ${R(36, 50)}% ${R(24, 38)}%)`; g.lineWidth = R(4, 7);
    g.beginPath(); g.moveTo(x, TAM + 4); g.quadraticCurveTo(x + R(-14, 14), TAM - alto * 0.5, x + R(-28, 28), TAM - alto); g.stroke();
  }
  g.globalCompositeOperation = 'source-atop';
  const som = g.createLinearGradient(0, TAM * 0.45, 0, TAM);
  som.addColorStop(0, 'rgba(40,24,6,0)'); som.addColorStop(1, 'rgba(40,24,6,0.5)');
  g.fillStyle = som; g.fillRect(0, 0, TAM, TAM);
  g.globalCompositeOperation = 'source-over';

  // do canvas para uma textura de dados: os pontos transparentes ganham a cor do trigo (senao as versoes menores da
  // textura puxam preto para as bordas e o trigal fica com contorno escuro de longe)
  const img = g.getImageData(0, 0, TAM, TAM), d = img.data;
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] < 10) { d[i] = 196; d[i + 1] = 158; d[i + 2] = 74; }
  const tex = new THREE.DataTexture(new Uint8Array(d.buffer), TAM, TAM, THREE.RGBAFormat, THREE.UnsignedByteType);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter; tex.magFilter = THREE.LinearFilter;
  tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.anisotropy = anis;
  tex.needsUpdate = true;
  return tex;
}

/** tres planos em estrela, cada um com 4 andares (para dobrar no vento). aH = altura (0 no pe, 1 na ponta) */
function geometriaCartao(larg, alto) {
  const pos = [], uv = [], nor = [], ah = [], idx = [];
  const AND = 4;
  for (let p = 0; p < 3; p++) {
    const a = (p * Math.PI) / 3, cx = Math.cos(a), cz = Math.sin(a), b = pos.length / 3;
    for (let k = 0; k <= AND; k++) {
      const h = k / AND;
      for (const s of [-0.5, 0.5]) {
        pos.push(cx * s * larg, h * alto, cz * s * larg);
        uv.push(s + 0.5, 1 - h);          // a linha 0 da textura e o topo do desenho
        nor.push(0, 1, 0);                // normal para cima nos dois lados: o trigal inteiro pega a mesma luz
        ah.push(h);
      }
    }
    for (let k = 0; k < AND; k++) { const i = b + k * 2; idx.push(i, i + 1, i + 3, i, i + 3, i + 2); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('aH', new THREE.Float32BufferAttribute(ah, 1));
  g.setIndex(idx);
  return g;
}

const GLSL_VENTO = `
  vec3 trP = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz;
  float trFase = dot(trP.xz, vec2(0.8, 0.6)) * 0.05 - uVento * 1.5;
  float trV = 0.5 + 0.5 * sin(trFase) * sin(trFase * 0.37 + 1.3) + 0.1 * sin(uVento * 3.7 + trP.x * 0.31 + trP.z * 0.23);
  vTrV = trV;
  vec3 trW = vec3(0.8, 0.0, 0.6) * (0.25 + trV) * 1.5 * aH * aH;
  mat3 trR = mat3(instanceMatrix);
  transformed += transpose(trR) * trW / max(dot(trR[0], trR[0]), 1e-4);
  transformed.y -= 0.55 * trV * aH * aH * aH;`;

/**
 * planta o trigal. lotes = D.trigo: [x, z, giro, comp, larg, y00, y10, y01, y11] por canteiro.
 * tVento = { value } (o relogio do vento, o mesmo das arvores); devolve as malhas (para quem quiser esconder).
 */
export function criaTrigal(raiz, lotes, visual, renderer, tVento) {
  if (!lotes || !lotes.length) return [];
  const LARG = 10.5, ALTO = 14.5;
  const tex = texturaTrigo(Math.min(8, renderer.capabilities.getMaxAnisotropy()));
  const geo = geometriaCartao(LARG, ALTO);
  const mat = new THREE.MeshStandardMaterial({ map: tex, alphaTest: 0.36, alphaToCoverage: true, side: THREE.DoubleSide, roughness: 0.78, metalness: 0, envMapIntensity: 0.6 });
  mat.name = 'MAT_Trigal';
  visual.material(mat);
  const uSol = { value: visual.dirSol.clone().normalize() };
  injeta(mat, 'trigal', (sh) => {
    Object.assign(sh.uniforms, { uVento: tVento, uTrSol: uSol });
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float aH; uniform float uVento; varying float vTrV; varying vec3 vTrOlho;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + GLSL_VENTO
        + '\n  vTrOlho = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz - cameraPosition;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec3 uTrSol; varying float vTrV; varying vec3 vTrOlho;')
      .replace('#include <map_fragment>', `#include <map_fragment>
        {
          // de longe as versoes menores da textura perdem os fios finos: devolve a cobertura para o trigal nao rarear
          vec2 trU = vMapUv * ${TAM}.0;
          float trMip = max(0.0, 0.5 * log2(max(dot(dFdx(trU), dFdx(trU)), dot(dFdy(trU), dFdy(trU)))));
          diffuseColor.a = min(1.0, diffuseColor.a * (1.0 + 0.45 * trMip));
          diffuseColor.rgb *= mix(0.86, 1.2, vTrV);            // a crista da rajada passa clareando o campo
        }`)
      .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>
        #ifdef DOUBLE_SIDED
          normal *= faceDirection;      // os dois lados do cartao usam a mesma normal (para cima): nada de lado escuro
        #endif`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        {
          // contra o sol baixo as espigas acendem (a luz atravessa)
          float trContra = pow(max(dot(normalize(vTrOlho), uTrSol), 0.0), 3.0);
          totalEmissiveRadiance += diffuseColor.rgb * (0.16 + 0.6 * trContra);
        }`);
  });
  const rnd = sorteio(77), mx = new THREE.Matrix4(), q = new THREE.Quaternion(), pos = new THREE.Vector3(), esc = new THREE.Vector3();
  const eY = new THREE.Vector3(0, 1, 0), cor = new THREE.Color();
  const PX = 4.3, PZ = 3.7;
  const malhas = [];
  for (const [x, z, giro, comp, larg, y00, y10, y01, y11] of lotes) {
    const exx = Math.cos(giro), exz = -Math.sin(giro), ezx = Math.sin(giro), ezz = Math.cos(giro);
    const na = Math.max(2, Math.round((comp - 3) / PX)), nb = Math.max(2, Math.round((larg - 3) / PZ));
    const im = new THREE.InstancedMesh(geo, mat, na * nb);
    // manchas: o canteiro inteiro puxa um pouco mais para o dourado ou para o palha
    const tomLote = 0.92 + 0.16 * rnd(), verde = rnd() * 0.12;
    let n = 0;
    for (let i = 0; i < na; i++) for (let j = 0; j < nb; j++) {
      const a = (i + 0.5 + (rnd() - 0.5) * 0.7) / na - 0.5, b = (j + 0.5 + (rnd() - 0.5) * 0.7) / nb - 0.5;
      const la = a * (comp - 3), lb = b * (larg - 3);
      const ya = y00 + (y10 - y00) * (a + 0.5), yb = y01 + (y11 - y01) * (a + 0.5);
      pos.set(x + exx * la + ezx * lb, ya + (yb - ya) * (b + 0.5) - 1.0, z + exz * la + ezz * lb);
      const s = 0.88 + rnd() * 0.3;
      mx.compose(pos, q.setFromAxisAngle(eY, rnd() * Math.PI), esc.set(s, s * (0.9 + rnd() * 0.22), s));
      im.setMatrixAt(n, mx);
      const t = tomLote * (0.9 + rnd() * 0.2);
      im.setColorAt(n, cor.setRGB(t * (1 - verde * 0.5), t, t * (0.9 - verde)));
      n++;
    }
    im.count = n;
    im.instanceMatrix.needsUpdate = true;
    if (im.instanceColor) im.instanceColor.needsUpdate = true;
    im.computeBoundingSphere();
    im.boundingSphere.radius += 6;                 // (o vento empurra os cartoes para fora da caixa parada)
    im.name = 'trigal';
    // sem sombra propria: com o sol baixo um cartao escureceria o outro e o campo viraria uma grade escura.
    // A sombra de dentro do trigal ja vem pintada na textura (escurece para baixo)
    im.castShadow = false; im.receiveShadow = true;
    raiz.add(im);
    visual.semAO.push(im);            // fora do passe de normais (ele nao recorta pelo alfa: viraria um retangulo)
    malhas.push(im);
  }
  return malhas;
}
