// Sons do jogo, todos feitos na hora com a Web Audio (nenhum arquivo de audio):
// motor, freio/pneu cantando, raspao no muro, batidas, pouso, buzina e a trilha sonora.
const midi = (n) => 440 * 2 ** ((n - 69) / 12);

// trilha: 8 compassos de 16 tempos em la menor (Am Am F F C C G E)
const BPM = 132;
const BAIXO = [45, 45, 41, 41, 48, 48, 43, 40];
const ACORDE = [[57, 60, 64], [57, 60, 64], [53, 57, 60], [53, 57, 60], [55, 60, 64], [55, 60, 64], [55, 59, 62], [56, 59, 64]];
const _ = null;
const MELODIA = [
  [69, _, 72, _, 76, _, 72, _, 74, _, 72, _, 69, _, _, _],
  [69, _, 72, _, 76, _, 79, _, 76, _, _, _, 72, _, 74, _],
  [77, _, 76, _, 72, _, 69, _, 72, _, _, _, 77, _, 76, _],
  [72, _, _, _, 69, _, 72, _, 74, _, 76, _, 74, _, 72, _],
  [76, _, 79, _, 84, _, 79, _, 76, _, 79, _, 76, _, 72, _],
  [79, _, _, _, 76, _, 72, _, 76, _, _, _, 79, _, 81, _],
  [83, _, 79, _, 74, _, 79, _, 83, _, 81, _, 79, _, 74, _],
  [76, _, 80, _, 83, _, 80, _, 76, _, 80, _, 83, _, 88, _],
];
const LINHA_BAIXO = [0, 0, 12, 0, 0, 12, 0, 7];          // em colcheias, somado a nota do compasso

export class Som {
  constructor() {
    this.ctx = null;
    this.musicaLigada = localStorage.getItem('monster-musica') !== '0';
    this.ultimaBatida = 0;
    this.buzinando = false;
  }

  /** so pode comecar depois de um toque ou tecla (regra dos navegadores) */
  inicia() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    const ctx = this.ctx = new C();
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -14; comp.ratio.value = 5; comp.attack.value = 0.004; comp.release.value = 0.2;
    comp.connect(ctx.destination);
    this.mestre = this.ganho(0.9, comp);
    this.efeitos = this.ganho(1.0, this.mestre);
    this.trilha = this.ganho(this.musicaLigada ? 0.42 : 0, this.mestre);

    // ruido branco (2 s) usado em quase tudo
    const buf = this.ruidoBuf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;

    // motor: duas ondas serrilhadas e uma quadrada uma oitava abaixo, passando por um filtro que abre com o giro
    this.mFiltro = ctx.createBiquadFilter();
    this.mFiltro.type = 'lowpass'; this.mFiltro.Q.value = 1.6; this.mFiltro.frequency.value = 400;
    this.mGanho = this.ganho(0, this.efeitos);
    const curva = new Float32Array(257);
    for (let i = 0; i < 257; i++) { const x = (i - 128) / 128; curva[i] = Math.tanh(2.4 * x); }
    const dist = ctx.createWaveShaper();
    dist.curve = curva;
    dist.connect(this.mFiltro); this.mFiltro.connect(this.mGanho);
    this.mOsc = [['sawtooth', 1, 0.5], ['sawtooth', 2.01, 0.2], ['square', 0.5, 0.42]].map(([tipo, mult, g]) => {
      const o = ctx.createOscillator();
      o.type = tipo; o.frequency.value = 50 * mult;
      o.connect(this.ganho(g, dist));
      o.start();
      return { o, mult };
    });
    // tremido do motor (da o "ronco")
    const lfo = this.mLfo = ctx.createOscillator();
    lfo.type = 'sawtooth'; lfo.frequency.value = 25;
    const lg = this.ganho(0.25, this.mGanho.gain);
    lfo.connect(lg); lfo.start();
    this.mRonco = lg;
    this.giro = 0.15;

    // freio / pneu cantando: ruido numa faixa estreita + um apito fino
    const fr = this.laco();
    this.fFiltro = ctx.createBiquadFilter();
    this.fFiltro.type = 'bandpass'; this.fFiltro.frequency.value = 1700; this.fFiltro.Q.value = 5;
    this.fGanho = this.ganho(0, this.efeitos);
    fr.connect(this.fFiltro); this.fFiltro.connect(this.fGanho);
    this.fApito = ctx.createOscillator();
    this.fApito.type = 'triangle'; this.fApito.frequency.value = 2100;
    this.fApitoG = this.ganho(0, this.efeitos);
    this.fApito.connect(this.fApitoG); this.fApito.start();

    // raspao no muro de blocos
    const rs = this.laco();
    const rf = ctx.createBiquadFilter();
    rf.type = 'bandpass'; rf.frequency.value = 520; rf.Q.value = 0.9;
    this.rGanho = this.ganho(0, this.efeitos);
    rs.connect(rf); rf.connect(this.rGanho);

    // vento / rolagem dos pneus
    const vt = this.laco();
    this.vFiltro = ctx.createBiquadFilter();
    this.vFiltro.type = 'lowpass'; this.vFiltro.frequency.value = 300;
    this.vGanho = this.ganho(0, this.efeitos);
    vt.connect(this.vFiltro); this.vFiltro.connect(this.vGanho);

    // buzina: duas notas juntas
    this.bGanho = this.ganho(0, this.efeitos);
    const bf = ctx.createBiquadFilter();
    bf.type = 'lowpass'; bf.frequency.value = 2600;
    bf.connect(this.bGanho);
    for (const f of [415, 523]) {
      const o = ctx.createOscillator();
      o.type = 'square'; o.frequency.value = f;
      o.connect(this.ganho(0.5, bf)); o.start();
    }

    // eco da melodia
    this.eco = ctx.createDelay(1);
    this.eco.delayTime.value = (60 / BPM) * 0.75;
    const volta = this.ganho(0.32, this.eco);
    this.eco.connect(volta);
    this.eco.connect(this.ganho(0.5, this.trilha));

    this.passoMus = 0;
    this.proximo = ctx.currentTime + 0.15;
    setInterval(() => this.agenda(), 25);
  }

  ganho(v, destino) {
    const g = this.ctx.createGain();
    g.gain.value = v;
    if (destino) g.connect(destino);
    return g;
  }

  laco() {
    const s = this.ctx.createBufferSource();
    s.buffer = this.ruidoBuf; s.loop = true; s.start();
    return s;
  }

  /** chamado a cada quadro: v = velocidade, acel = -1..1, freio/raspa = 0..1, noAr = rodas fora do chao */
  atualiza({ v, vmax, acel, freio, raspa, noAr }, dt) {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime, va = Math.abs(v);
    // marchas de mentira: o giro sobe, cai na troca e sobe de novo
    const trocas = [0, 0.36, 0.7, 1.02];
    const x = Math.min(1, va / vmax);
    let m = 0;
    while (m < 2 && x > trocas[m + 1]) m++;
    let alvo = 0.14 + 0.86 * ((x - trocas[m] * 0.55) / (trocas[m + 1] - trocas[m] * 0.55));
    if (va < 0.4) alvo = 0.12 + (acel > 0 ? 0.25 : 0);
    if (noAr && acel > 0) alvo = 1.05;                               // no ar a roda gira solta
    this.giro += (Math.min(1.1, alvo) - this.giro) * Math.min(1, dt * (alvo > this.giro ? 5 : 9));
    const f = 44 + 118 * this.giro;
    const carga = acel > 0 ? 1 : 0.35;
    for (const { o, mult } of this.mOsc) o.frequency.setTargetAtTime(f * mult, t, 0.03);
    this.mLfo.frequency.setTargetAtTime(f * 0.5, t, 0.03);
    this.mFiltro.frequency.setTargetAtTime(260 + 2300 * this.giro * (0.35 + 0.65 * carga), t, 0.05);
    this.mGanho.gain.setTargetAtTime(0.085 + 0.11 * carga * (0.5 + 0.5 * this.giro), t, 0.06);
    this.mRonco.gain.setTargetAtTime(0.03 + 0.05 * carga, t, 0.06);
    // freio e raspao
    this.fGanho.gain.setTargetAtTime(freio * 0.2, t, 0.04);
    this.fFiltro.frequency.setTargetAtTime(1300 + 900 * x, t, 0.08);
    this.fApitoG.gain.setTargetAtTime(freio > 0.75 && va > 3 ? 0.018 : 0, t, 0.05);
    this.fApito.frequency.setTargetAtTime(1750 + 500 * x, t, 0.1);
    this.rGanho.gain.setTargetAtTime(raspa * 0.32, t, 0.03);
    // vento
    this.vGanho.gain.setTargetAtTime(0.03 + 0.12 * x * x, t, 0.1);
    this.vFiltro.frequency.setTargetAtTime(250 + 1500 * x, t, 0.1);
  }

  /** uma pancada. tipo: 'bloco' (muro), 'plastico' (cone), 'borracha' (pneus) */
  batida(forca, tipo = 'bloco') {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime;
    if (t - this.ultimaBatida < 0.05) return;
    this.ultimaBatida = t;
    const vol = Math.min(1, 0.15 + forca / 11);
    const cfg = { bloco: ['bandpass', 900, 1.2, 0.2], plastico: ['bandpass', 1900, 2.5, 0.11], borracha: ['lowpass', 420, 0.8, 0.26] }[tipo] || ['lowpass', 800, 1, 0.2];
    const s = ctx.createBufferSource();
    s.buffer = this.ruidoBuf;
    const f = ctx.createBiquadFilter();
    f.type = cfg[0]; f.frequency.value = cfg[1] * (0.85 + Math.random() * 0.3); f.Q.value = cfg[2];
    const g = this.ganho(0, this.efeitos);
    g.gain.setValueAtTime(vol * 0.9, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + cfg[3] + vol * 0.12);
    s.connect(f); f.connect(g);
    s.start(t, Math.random() * 1.5, 0.5);
    // o baque grave
    const o = ctx.createOscillator();
    o.type = 'sine';
    const f0 = tipo === 'plastico' ? 320 : 150;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.exponentialRampToValueAtTime(f0 * 0.32, t + 0.16);
    const og = this.ganho(0, this.efeitos);
    og.gain.setValueAtTime(vol * (tipo === 'plastico' ? 0.3 : 0.75), t);
    og.gain.exponentialRampToValueAtTime(0.001, t + 0.2);
    o.connect(og); o.start(t); o.stop(t + 0.25);
    if (tipo === 'bloco' && vol > 0.45) {                 // bloquinhos estalando
      for (let i = 1; i <= 3; i++) this.clique(t + 0.03 * i + Math.random() * 0.02, 1400 + Math.random() * 1600, vol * 0.25);
    }
  }

  clique(t, freq, vol) {
    const o = this.ctx.createOscillator();
    o.type = 'square'; o.frequency.value = freq;
    const g = this.ganho(0, this.efeitos);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.035);
    o.connect(g); o.start(t); o.stop(t + 0.05);
  }

  pouso(forca) { this.batida(forca * 0.9, 'borracha'); }

  buzina(liga) {
    if (!this.ctx || liga === this.buzinando) return;
    this.buzinando = liga;
    this.bGanho.gain.setTargetAtTime(liga ? 0.16 : 0, this.ctx.currentTime, liga ? 0.012 : 0.03);
  }

  musica(liga = !this.musicaLigada) {
    this.musicaLigada = liga;
    localStorage.setItem('monster-musica', liga ? '1' : '0');
    if (this.ctx) this.trilha.gain.setTargetAtTime(liga ? 0.42 : 0, this.ctx.currentTime, 0.15);
    return liga;
  }

  // ------------------------------------------------------------------ trilha
  agenda() {
    const ctx = this.ctx;
    if (ctx.state !== 'running') { this.proximo = ctx.currentTime + 0.1; return; }
    const dur = 60 / BPM / 4;
    if (this.proximo < ctx.currentTime - 0.3) this.proximo = ctx.currentTime + 0.05;   // a aba ficou parada: nao despeja tudo de uma vez
    while (this.proximo < ctx.currentTime + 0.14) {
      if (this.musicaLigada) this.toca(this.passoMus, this.proximo, dur);
      this.passoMus = (this.passoMus + 1) % 128;
      this.proximo += dur;
    }
  }

  toca(passo, t, dur) {
    const comp = passo >> 4, i = passo & 15;
    // bateria
    if (i % 4 === 0 || (i === 14 && comp % 4 === 3)) this.bumbo(t);
    if (i === 4 || i === 12) this.caixa(t);
    if (i % 2 === 0) this.chimbal(t, i % 4 === 2 ? 0.11 : 0.06, i === 14 && comp % 2 === 1 ? 0.16 : 0.035);
    // baixo em colcheias
    if (i % 2 === 0) this.nota(t, midi(BAIXO[comp] - 12 + LINHA_BAIXO[i >> 1]), dur * 1.7, 'sawtooth', 0.30, this.trilha, 520);
    // base: acorde longo e arpejo
    if (i === 0) for (const n of ACORDE[comp]) this.nota(t, midi(n), dur * 15.5, 'sawtooth', 0.045, this.trilha, 1100, 0.25);
    this.nota(t, midi(ACORDE[comp][[0, 1, 2, 1][i % 4]] + 12), dur * 0.8, 'triangle', 0.075, this.trilha, 3000);
    // melodia (com eco)
    const m = MELODIA[comp][i];
    if (m !== null) {
      this.nota(t, midi(m), dur * 1.8, 'square', 0.085, this.trilha, 2400);
      this.nota(t, midi(m) * 1.004, dur * 1.8, 'sawtooth', 0.05, this.eco, 2000);
    }
  }

  nota(t, freq, dur, tipo, vol, destino, corte, ataque = 0.006) {
    const ctx = this.ctx;
    const o = ctx.createOscillator();
    o.type = tipo; o.frequency.value = freq;
    const f = ctx.createBiquadFilter();
    f.type = 'lowpass';
    f.frequency.setValueAtTime(corte * 1.8, t);
    f.frequency.exponentialRampToValueAtTime(corte * 0.6, t + dur);
    const g = this.ganho(0, destino);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(vol, t + ataque);
    g.gain.setValueAtTime(vol, t + dur * 0.6);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    o.connect(f); f.connect(g);
    o.start(t); o.stop(t + dur + 0.02);
  }

  bumbo(t) {
    const o = this.ctx.createOscillator();
    o.frequency.setValueAtTime(155, t);
    o.frequency.exponentialRampToValueAtTime(44, t + 0.11);
    const g = this.ganho(0, this.trilha);
    g.gain.setValueAtTime(0.85, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.24);
    o.connect(g); o.start(t); o.stop(t + 0.26);
  }

  barulho(t, tipo, freq, vol, dur) {
    const s = this.ctx.createBufferSource();
    s.buffer = this.ruidoBuf;
    const f = this.ctx.createBiquadFilter();
    f.type = tipo; f.frequency.value = freq;
    const g = this.ganho(0, this.trilha);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    s.connect(f); f.connect(g);
    s.start(t, Math.random() * 1.5, dur + 0.05);
  }

  caixa(t) {
    this.barulho(t, 'highpass', 1400, 0.3, 0.15);
    this.nota(t, 190, 0.09, 'triangle', 0.22, this.trilha, 900);
  }

  chimbal(t, vol, dur) { this.barulho(t, 'highpass', 7500, vol, dur); }
}
