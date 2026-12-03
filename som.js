// Sons do jogo, todos feitos na hora com a Web Audio (nenhum arquivo de audio):
// motor, turbo, freio/pneu cantando, raspao na zebra, batidas, tchibum na agua, o rio, pouso, buzina e a trilha sonora.
const midi = (n) => 440 * 2 ** ((n - 69) / 12);

// trilha de desenho animado: 16 compassos em do maior, colcheias "puladas" (a 1a dura o dobro da 2a),
// tuba fazendo "um-pa", xilofone na melodia, kazoo dobrando no refrao, bloquinhos de madeira,
// apito de embolo e mola nas viradas. Cada compasso tem 8 passos (128 passos a volta inteira).
const BPM = 158;
const _ = null;
// acorde de cada meio compasso: [baixo, quinta do baixo, notas do "pa"]
const DO = [36, 43, [64, 67, 72]], FA = [41, 36, [65, 69, 72]], FAS = [42, 36, [66, 69, 72]], DOG = [43, 36, [64, 67, 72]];
const LA7 = [45, 40, [61, 67, 69]], RE7 = [38, 45, [66, 69, 72]], SOL7 = [43, 38, [65, 67, 71]];
const HARMONIA = [
  [DO, DO], [DO, DO], [FA, FA], [FAS, FAS], [DOG, DOG], [LA7, LA7], [RE7, SOL7], [DO, DO],
  [FA, FA], [FA, FA], [DO, DO], [DO, DO], [RE7, RE7], [RE7, RE7], [SOL7, SOL7], [SOL7, SOL7],
];
const MELODIA = [
  [76, 79, _, 76, 72, _, 76, _],
  [79, _, 81, 79, 76, _, _, _],
  [77, 81, _, 77, 72, _, 77, _],
  [81, _, 78, 81, 84, _, _, _],
  [79, _, 76, 79, 84, _, 83, 81],
  [79, _, 76, 73, _, 76, 79, _],
  [78, 81, 86, _, 83, 79, 77, 74],
  [72, _, 76, 79, 84, _, _, _],
  [81, _, 81, 79, 77, _, 81, _],
  [84, _, 81, _, 77, _, _, _],
  [79, _, 79, 77, 76, _, 79, _],
  [84, _, 79, _, 76, _, _, _],
  [78, _, 81, 78, 74, _, 78, _],
  [81, 84, _, 81, 78, _, 74, _],
  [79, 83, 86, 89, 86, 83, 79, 77],
  [74, _, _, _, _, _, _, _],
];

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
    this.trilha = this.ganho(this.musicaLigada ? 0.64 : 0, this.mestre);

    // ruido branco (2 s) usado em quase tudo
    const buf = this.ruidoBuf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;

    // motor: um V8 de mentira. A onda tem os harmonicos de um ciclo inteiro do motor (2 voltas do virabrequim):
    // os multiplos de 8 sao as explosoes, os de 4 o descompasso entre as bancadas (o "ronco" irregular).
    // Depois passa por ressonancias FIXAS (escapamento e lataria): o tom sobe com o giro, o "corpo" do som nao.
    const NH = 64, re = new Float32Array(NH + 1), im = new Float32Array(NH + 1);
    for (let k = 1; k <= NH; k++) {
      let a = 0.05 / k ** 0.6;
      if (k % 4 === 0) a += 0.5 / (k / 4) ** 1.2;
      if (k % 8 === 0) a += 0.45 / (k / 8);
      const fase = k * k * 0.61;
      re[k] = a * Math.cos(fase); im[k] = a * Math.sin(fase);
    }
    const onda = ctx.createPeriodicWave(re, im);
    this.mGanho = this.ganho(0, this.efeitos);
    this.mCorte = this.ganho(1, this.mGanho);                 // corta um instante na troca de marcha
    this.mFiltro = ctx.createBiquadFilter();
    this.mFiltro.type = 'lowpass'; this.mFiltro.Q.value = 0.7; this.mFiltro.frequency.value = 500;
    this.mFiltro.connect(this.mCorte);
    let saida = this.mFiltro;
    for (const [f, q, db] of [[1150, 1.2, 4], [340, 1.4, 6], [96, 1.0, 8]]) {
      const p = ctx.createBiquadFilter();
      p.type = 'peaking'; p.frequency.value = f; p.Q.value = q; p.gain.value = db;
      p.connect(saida); saida = p;
    }
    const curva = new Float32Array(513);
    for (let i = 0; i < 513; i++) { const x = (i - 256) / 256; curva[i] = Math.tanh(2.6 * x + 0.35) - Math.tanh(0.35); }   // torta: da harmonicos pares
    const dist = ctx.createWaveShaper();
    dist.curve = curva; dist.oversample = '2x';
    dist.connect(saida);
    this.mPre = this.ganho(0.5, dist);                        // quanto mais pe no acelerador, mais rasgado
    this.mOsc = [[1, 0.62], [1.007, 0.38]].map(([mult, g]) => {
      const o = ctx.createOscillator();
      o.setPeriodicWave(onda); o.frequency.value = 7 * mult;
      o.connect(this.ganho(g, this.mPre));
      o.start();
      return { o, mult };
    });
    // o grave do escapamento, direto (sem distorcer)
    this.mSub = ctx.createOscillator();
    this.mSub.type = 'sine'; this.mSub.frequency.value = 28;
    this.mSubG = this.ganho(0.2, this.mCorte);
    this.mSub.connect(this.mSubG); this.mSub.start();
    // o sopro do escapamento: ruido que pulsa junto com as explosoes
    const er = this.laco();
    this.eFiltro = ctx.createBiquadFilter();
    this.eFiltro.type = 'bandpass'; this.eFiltro.frequency.value = 300; this.eFiltro.Q.value = 0.7;
    this.eGanho = this.ganho(0.2, this.mCorte);
    er.connect(this.eFiltro); this.eFiltro.connect(this.eGanho);
    this.eMod = ctx.createOscillator();
    this.eMod.type = 'sawtooth'; this.eMod.frequency.value = 28;
    this.eProf = this.ganho(0.15, this.eGanho.gain);
    this.eMod.connect(this.eProf); this.eMod.start();
    // admissao: chiado de ar quando acelera
    const ar = this.laco();
    const arF = ctx.createBiquadFilter();
    arF.type = 'bandpass'; arF.frequency.value = 2600; arF.Q.value = 0.5;
    this.aGanho = this.ganho(0, this.efeitos);
    ar.connect(arF); arF.connect(this.aGanho);
    this.giro = 0; this.marcha = 0; this.relogio = 0;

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

    // turbo: o sopro do ar entrando (ruido que abre) e o assobio fino da turbina subindo
    const tb = this.laco();
    this.tFiltro = ctx.createBiquadFilter();
    this.tFiltro.type = 'bandpass'; this.tFiltro.frequency.value = 900; this.tFiltro.Q.value = 0.8;
    this.tGanho = this.ganho(0, this.efeitos);
    tb.connect(this.tFiltro); this.tFiltro.connect(this.tGanho);
    this.tAssobio = ctx.createOscillator();
    this.tAssobio.type = 'sine'; this.tAssobio.frequency.value = 1800;
    this.tAssobioG = this.ganho(0, this.efeitos);
    this.tAssobio.connect(this.tAssobioG); this.tAssobio.start();
    this.turboAnt = 0;

    // o rio: agua correndo baixinho, que vai e volta
    const rio = this.laco();
    const rioF = ctx.createBiquadFilter();
    rioF.type = 'lowpass'; rioF.frequency.value = 620; rioF.Q.value = 0.4;
    const rioG = this.ganho(0.05, this.efeitos);
    rio.connect(rioF); rioF.connect(rioG);
    const ondaRio = ctx.createOscillator();
    ondaRio.frequency.value = 0.13;
    ondaRio.connect(this.ganho(0.018, rioG.gain)); ondaRio.start();
    const rio2 = this.laco();
    const rio2F = ctx.createBiquadFilter();
    rio2F.type = 'bandpass'; rio2F.frequency.value = 2400; rio2F.Q.value = 1.6;
    rio2.connect(rio2F); rio2F.connect(this.ganho(0.012, this.efeitos));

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

    // eco curtinho da melodia
    this.eco = ctx.createDelay(1);
    this.eco.delayTime.value = (60 / BPM) * 0.5;
    const volta = this.ganho(0.22, this.eco);
    this.eco.connect(volta);
    this.eco.connect(this.ganho(0.35, this.trilha));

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
  atualiza({ v, vmax, acel, freio, raspa, noAr, turbo = 0 }, dt) {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime, va = Math.abs(v);
    // cinco marchas: o giro sobe, despenca na troca e sobe de novo
    const T = [0, 0.19, 0.36, 0.55, 0.76, 1.1];
    const x = Math.min(1.05, va / vmax);
    let m = this.marcha;
    while (m < 4 && x > T[m + 1]) m++;
    while (m > 0 && x < T[m] - 0.035) m--;
    if (m > this.marcha && va > 1 && !noAr) {            // subiu a marcha: o motor alivia um instante
      this.mCorte.gain.cancelScheduledValues(t);
      this.mCorte.gain.setValueAtTime(0.4, t);
      this.mCorte.gain.linearRampToValueAtTime(1, t + 0.17);
      this.estalo(t + 0.02, 0.1, 500);
    }
    const trocou = m !== this.marcha;
    this.marcha = m;
    const pe = m === 0 ? 0 : 0.42;
    let alvo = pe + (0.97 - pe) * (x - T[m]) / (T[m + 1] - T[m]);
    if (acel > 0) alvo += 0.05;                             // puxando, o giro adianta um pouco
    if (va < 0.5) alvo = acel !== 0 ? 0.3 : 0;
    if (noAr && acel > 0) alvo = 1.04;                      // no ar a roda gira solta
    alvo = Math.max(0, Math.min(1.06, alvo));
    this.giro += (alvo - this.giro) * Math.min(1, dt * (trocou ? 30 : alvo > this.giro ? 6 : 4));
    const giro = this.giro, carga = acel > 0 ? 1 : acel < 0 ? 0.25 : 0.12;
    this.carga = (this.carga || 0) + (carga - (this.carga || 0)) * Math.min(1, dt * 9);
    const cg = this.carga;
    // rotacao: 800 a 6200 rpm. O ciclo (duas voltas) e rpm/120; em marcha lenta ele oscila um pouco
    this.relogio += dt;
    const treme = 1 + (1 - 0.8 * Math.min(1, giro * 2)) * (0.02 * Math.sin(this.relogio * 27) + 0.012 * Math.sin(this.relogio * 11.3)) + 0.004 * (Math.random() - 0.5);
    const f0 = (800 + 5400 * giro) / 120 * treme;
    for (const { o, mult } of this.mOsc) o.frequency.setTargetAtTime(f0 * mult, t, 0.025);
    this.mSub.frequency.setTargetAtTime(f0 * 4, t, 0.025);
    this.eMod.frequency.setTargetAtTime(f0 * 4, t, 0.025);
    this.mPre.gain.setTargetAtTime(0.32 + 0.75 * cg + 0.2 * giro, t, 0.04);
    this.mFiltro.frequency.setTargetAtTime(420 + 900 * giro + 3600 * cg * (0.35 + 0.65 * giro), t, 0.05);
    this.mGanho.gain.setTargetAtTime(0.075 + 0.075 * cg * (0.45 + 0.55 * giro) + 0.015 * giro, t, 0.05);
    this.mSubG.gain.setTargetAtTime(0.3 - 0.16 * giro, t, 0.06);
    this.eFiltro.frequency.setTargetAtTime(220 + 1100 * giro, t, 0.06);
    this.eGanho.gain.setTargetAtTime(0.1 + 0.3 * cg, t, 0.05);
    this.eProf.gain.setTargetAtTime(0.08 + 0.22 * cg, t, 0.05);
    this.aGanho.gain.setTargetAtTime(0.045 * cg * cg * (0.3 + 0.7 * giro), t, 0.07);
    // tirou o pe com o giro alto: estalos no escapamento
    if (acel <= 0 && giro > 0.5 && va > 2 && Math.random() < dt * 7 * giro) this.estalo(t + Math.random() * 0.03, 0.1 + 0.16 * Math.random(), 700 + 900 * Math.random());
    // freio e raspao
    this.fGanho.gain.setTargetAtTime(freio * 0.2, t, 0.04);
    this.fFiltro.frequency.setTargetAtTime(1300 + 900 * x, t, 0.08);
    this.fApitoG.gain.setTargetAtTime(freio > 0.75 && va > 3 ? 0.018 : 0, t, 0.05);
    this.fApito.frequency.setTargetAtTime(1750 + 500 * x, t, 0.1);
    this.rGanho.gain.setTargetAtTime(raspa * 0.32, t, 0.03);
    // vento
    this.vGanho.gain.setTargetAtTime(0.03 + 0.12 * x * x, t, 0.1);
    this.vFiltro.frequency.setTargetAtTime(250 + 1500 * x, t, 0.1);
    // turbo: ligou = "fuuu" abrindo; desligou = o alivio da valvula ("pssst")
    this.tGanho.gain.setTargetAtTime(turbo * 0.16, t, 0.06);
    this.tFiltro.frequency.setTargetAtTime(700 + 1900 * turbo + 900 * x, t, 0.12);
    this.tAssobioG.gain.setTargetAtTime(turbo * 0.022, t, 0.08);
    this.tAssobio.frequency.setTargetAtTime(1600 + 2600 * turbo * Math.min(1, va / vmax), t, 0.2);
    if (this.turboAnt > 0.6 && turbo < this.turboAnt - 0.02 && !this.aliviou) { this.aliviou = true; this.alivio(t); }
    if (turbo > this.turboAnt + 0.02) this.aliviou = false;
    this.turboAnt = turbo;
  }

  /** valvula de alivio do turbo: um chiado curto que fecha */
  alivio(t) {
    const ctx = this.ctx;
    const s = ctx.createBufferSource();
    s.buffer = this.ruidoBuf;
    const f = ctx.createBiquadFilter();
    f.type = 'bandpass'; f.Q.value = 2.2;
    f.frequency.setValueAtTime(4200, t); f.frequency.exponentialRampToValueAtTime(1300, t + 0.35);
    const g = this.ganho(0, this.efeitos);
    g.gain.setValueAtTime(0.16, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.4);
    s.connect(f); f.connect(g);
    s.start(t, Math.random(), 0.45);
  }

  /** algo caindo na agua: o "tchibum" (ruido que fecha) e o "bloop" da bolha */
  splash(vol) {
    const ctx = this.ctx, t = ctx.currentTime;
    const s = ctx.createBufferSource();
    s.buffer = this.ruidoBuf;
    const f = ctx.createBiquadFilter();
    f.type = 'lowpass'; f.Q.value = 0.8;
    f.frequency.setValueAtTime(5200, t); f.frequency.exponentialRampToValueAtTime(500, t + 0.5);
    const g = this.ganho(0, this.efeitos);
    g.gain.setValueAtTime(vol * 0.5, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.6);
    s.connect(f); f.connect(g);
    s.start(t, Math.random(), 0.7);
    for (let i = 0; i < 3; i++) {
      const t0 = t + 0.05 + i * 0.07 + Math.random() * 0.05, f0 = 380 + Math.random() * 500;
      const o = ctx.createOscillator();
      o.type = 'sine';
      o.frequency.setValueAtTime(f0, t0); o.frequency.exponentialRampToValueAtTime(f0 * 2.1, t0 + 0.08);
      const og = this.ganho(0, this.efeitos);
      og.gain.setValueAtTime(vol * 0.16, t0); og.gain.exponentialRampToValueAtTime(0.001, t0 + 0.1);
      o.connect(og); o.start(t0); o.stop(t0 + 0.12);
    }
  }

  /** uma pancada. tipo: 'bloco' (zebra do cais), 'plastico' (cone), 'borracha' (pneus), 'madeira' (barril, caixote), 'agua' */
  batida(forca, tipo = 'bloco') {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime;
    if (tipo === 'agua') { this.splash(Math.min(1, 0.3 + forca / 10)); return; }
    if (t - this.ultimaBatida < 0.05) return;
    this.ultimaBatida = t;
    const vol = Math.min(1, 0.15 + forca / 11);
    const cfg = { bloco: ['bandpass', 900, 1.2, 0.2], plastico: ['bandpass', 1900, 2.5, 0.11], borracha: ['lowpass', 420, 0.8, 0.26],
      madeira: ['bandpass', 620, 1.8, 0.16] }[tipo] || ['lowpass', 800, 1, 0.2];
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

  /** estalo seco do escapamento */
  estalo(t, vol, freq) {
    const ctx = this.ctx;
    const src = ctx.createBufferSource();
    src.buffer = this.ruidoBuf;
    const f = ctx.createBiquadFilter();
    f.type = 'bandpass'; f.frequency.value = freq; f.Q.value = 1.1;
    const g = this.ganho(0, this.efeitos);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.045);
    src.connect(f); f.connect(g);
    src.start(t, Math.random() * 1.5, 0.08);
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
    if (this.ctx) this.trilha.gain.setTargetAtTime(liga ? 0.64 : 0, this.ctx.currentTime, 0.15);
    return liga;
  }

  // ------------------------------------------------------------------ trilha
  agenda() {
    const ctx = this.ctx;
    if (ctx.state !== 'running') { this.proximo = ctx.currentTime + 0.1; return; }
    const tempo = 60 / BPM;
    if (this.proximo < ctx.currentTime - 0.3) this.proximo = ctx.currentTime + 0.05;   // a aba ficou parada: nao despeja tudo de uma vez
    while (this.proximo < ctx.currentTime + 0.14) {
      const dur = tempo * (this.passoMus % 2 === 0 ? 2 / 3 : 1 / 3);                   // colcheia pulada
      if (this.musicaLigada) this.toca(this.passoMus, this.proximo, dur, tempo);
      this.passoMus = (this.passoMus + 1) % 128;
      this.proximo += dur;
    }
  }

  toca(passo, t, dur, tempo = 60 / BPM) {
    const comp = passo >> 3, i = passo & 7;
    const [baixo, quinta, pa] = HARMONIA[comp][i >> 2];
    const virada = comp === 15, parada = virada && i >= 2;        // ultimo compasso: a banda para e o apito sobe
    // tuba no "um" (1 e 3) e acorde curtinho no "pa" (2 e 4)
    if (!parada) {
      if (i === 0 || i === 4) { this.tuba(t, midi(i === 0 ? baixo : quinta), tempo * 0.8); this.bumbo(t); }
      if (i === 2 || i === 6) {
        for (const n of pa) this.nota(t, midi(n), tempo * 0.32, 'square', 0.036, this.trilha, 1500, 0.004);
        this.caixa(t);
      }
      if (i === 7 && comp % 2 === 1) this.tuba(t, midi(baixo + 11), tempo * 0.3);   // notinha de passagem
      // bloquinhos de madeira e prato de leve
      if (i === 3) this.bloco(t, 1250, 0.2);
      if (i === 7) this.bloco(t, 880, 0.2);
      if (i % 2 === 0) this.chimbal(t, i % 4 === 2 ? 0.05 : 0.028, 0.03);
    }
    // melodia no xilofone; no refrao (2a metade) um kazoo dobra uma oitava abaixo
    const m = MELODIA[comp][i];
    if (m !== null) {
      this.xilofone(t, midi(m), 0.2);
      if (comp >= 8 && !virada) this.kazoo(t, midi(m - 12), dur * 0.9);
    }
    // viradas
    if (comp === 7 && i === 6) this.mola(t);
    if (virada && i === 2) this.apito(t, tempo * 2.6);
    if (virada && i === 2) for (let k = 0; k < 6; k++) this.bloco(t + k * tempo * 0.42, 700 + 140 * k, 0.16);
    if (virada && i === 7) { this.bumbo(t); this.barulho(t, 'highpass', 5000, 0.22, 0.5); }
  }

  /** barra de madeira: a nota, o harmonico fino que some logo e o toc da baqueta */
  xilofone(t, freq, vol) {
    const ctx = this.ctx;
    for (const [mult, v, dec] of [[1, 1, 0.34], [3.93, 0.3, 0.07], [9.2, 0.1, 0.03]]) {
      const o = ctx.createOscillator();
      o.type = 'sine'; o.frequency.value = freq * mult;
      const g = this.ganho(0, this.trilha);
      g.gain.setValueAtTime(vol * v, t);
      g.gain.exponentialRampToValueAtTime(0.0008, t + dec);
      o.connect(g); o.start(t); o.stop(t + dec + 0.02);
      if (mult === 1) g.connect(this.eco);
    }
  }

  /** tuba: entra por baixo da nota e "bufa" */
  tuba(t, freq, dur) {
    const ctx = this.ctx;
    const o = ctx.createOscillator();
    o.type = 'sawtooth';
    o.frequency.setValueAtTime(freq * 0.9, t);
    o.frequency.exponentialRampToValueAtTime(freq, t + 0.05);
    const f = ctx.createBiquadFilter();
    f.type = 'lowpass'; f.Q.value = 1.5;
    f.frequency.setValueAtTime(freq * 6, t);
    f.frequency.exponentialRampToValueAtTime(freq * 2.2, t + dur);
    const g = this.ganho(0, this.trilha);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.36, t + 0.025);
    g.gain.setValueAtTime(0.3, t + dur * 0.55);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    o.connect(f); f.connect(g);
    o.start(t); o.stop(t + dur + 0.02);
  }

  /** kazoo: onda rasgada, anasalada e tremida */
  kazoo(t, freq, dur) {
    const ctx = this.ctx;
    const o = ctx.createOscillator();
    o.type = 'sawtooth'; o.frequency.value = freq;
    const vib = ctx.createOscillator();
    vib.frequency.value = 6.5;
    const vg = this.ganho(freq * 0.012, o.frequency);
    vib.connect(vg);
    const f = ctx.createBiquadFilter();
    f.type = 'bandpass'; f.frequency.value = 1300; f.Q.value = 2.2;
    const g = this.ganho(0, this.trilha);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.085, t + 0.02);
    g.gain.setValueAtTime(0.085, t + dur * 0.7);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    o.connect(f); f.connect(g);
    o.start(t); vib.start(t); o.stop(t + dur + 0.02); vib.stop(t + dur + 0.02);
  }

  /** bloquinho de madeira */
  bloco(t, freq, vol) {
    const ctx = this.ctx;
    const o = ctx.createOscillator();
    o.type = 'sine';
    o.frequency.setValueAtTime(freq * 1.25, t);
    o.frequency.exponentialRampToValueAtTime(freq, t + 0.012);
    const g = this.ganho(0, this.trilha);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.07);
    o.connect(g); o.start(t); o.stop(t + 0.09);
  }

  /** apito de embolo subindo */
  apito(t, dur) {
    const ctx = this.ctx;
    const o = ctx.createOscillator();
    o.type = 'sine';
    o.frequency.setValueAtTime(520, t);
    o.frequency.exponentialRampToValueAtTime(2100, t + dur);
    const vib = ctx.createOscillator();
    vib.frequency.value = 7;
    const vg = this.ganho(14, o.frequency);
    vib.connect(vg);
    const g = this.ganho(0, this.trilha);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.13, t + 0.05);
    g.gain.setValueAtTime(0.13, t + dur * 0.85);
    g.gain.linearRampToValueAtTime(0, t + dur);
    o.connect(g);
    o.start(t); vib.start(t); o.stop(t + dur + 0.02); vib.stop(t + dur + 0.02);
  }

  /** mola: "boing" */
  mola(t) {
    const ctx = this.ctx;
    const o = ctx.createOscillator();
    o.type = 'triangle';
    o.frequency.setValueAtTime(190, t);
    o.frequency.exponentialRampToValueAtTime(95, t + 0.5);
    const vib = ctx.createOscillator();
    vib.frequency.setValueAtTime(34, t);
    vib.frequency.exponentialRampToValueAtTime(12, t + 0.5);
    const vg = this.ganho(55, o.frequency);
    vib.connect(vg);
    const g = this.ganho(0, this.trilha);
    g.gain.setValueAtTime(0.2, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.55);
    o.connect(g);
    o.start(t); vib.start(t); o.stop(t + 0.6); vib.stop(t + 0.6);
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
    g.gain.setValueAtTime(0.5, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.2);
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
    this.barulho(t, 'highpass', 2200, 0.12, 0.07);        // vassourinha
  }

  chimbal(t, vol, dur) { this.barulho(t, 'highpass', 7500, vol, dur); }
}
