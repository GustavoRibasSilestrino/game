// Sons do jogo, todos feitos na hora com a Web Audio (nenhum arquivo de audio):
// motor, turbo, freio/pneu cantando, raspao na zebra, vento, batidas (bloco, plastico, borracha, madeira,
// caixote quebrando, pneu voando, pancada no muro), tchibum na agua, o rio, pouso e buzina.
// Dentro do tunel de vidro e da casa de pedra o som do carro ganha eco (reverb gerado na hora).
// Sem musica de fundo.

export class Som {
  constructor() {
    this.ctx = null;
    this.ultimas = {};          // ultima vez que cada tipo de batida tocou (evita metralhadora)
    this.buzinando = false;
    this.amb = null;
  }

  /** so pode comecar depois de um toque ou tecla (regra dos navegadores) */
  inicia() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    const ctx = this.ctx = new C();
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -16; comp.knee.value = 8; comp.ratio.value = 4; comp.attack.value = 0.005; comp.release.value = 0.22;
    comp.connect(ctx.destination);
    this.comp = comp;
    this.mestre = this.ganho(0.9, comp);
    // abafador: dentro do tunel tudo passa por um filtro que tira o agudo (som de quem esta debaixo d'agua)
    this.abafa = ctx.createBiquadFilter();
    this.abafa.type = 'lowpass'; this.abafa.frequency.value = 20000; this.abafa.Q.value = 0.8;
    this.abafa.connect(this.mestre);
    this.efeitos = this.ganho(1.0, this.abafa);
    // tudo que e do carro passa por aqui: seco direto, e (quando precisa) mandado pro eco do tunel/casa
    this.carro = ctx.createGain();
    this.seco = this.ganho(1, this.efeitos);
    this.carro.connect(this.seco);
    // ambiente (o rio) tem caminho proprio, pra poder abafar dentro do tunel
    this.ambFiltro = ctx.createBiquadFilter();
    this.ambFiltro.type = 'lowpass'; this.ambFiltro.frequency.value = 16000; this.ambFiltro.Q.value = 0.5;
    this.ambGanho = this.ganho(1, this.efeitos);
    this.ambFiltro.connect(this.ambGanho);

    // ruido branco (2 s) usado em quase tudo
    const buf = this.ruidoBuf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;

    this.criaMotor();

    // freio / pneu cantando: ruido numa faixa estreita + um assobio que treme um pouquinho
    const fr = this.laco();
    this.fFiltro = ctx.createBiquadFilter();
    this.fFiltro.type = 'bandpass'; this.fFiltro.frequency.value = 1600; this.fFiltro.Q.value = 4;
    this.fGanho = this.ganho(0, this.carro);
    fr.connect(this.fFiltro); this.fFiltro.connect(this.fGanho);
    this.fApito = ctx.createOscillator();
    this.fApito.type = 'sine'; this.fApito.frequency.value = 1900;
    const fVib = ctx.createOscillator();
    fVib.frequency.value = 6.3;
    fVib.connect(this.ganho(22, this.fApito.frequency)); fVib.start();
    this.fApitoG = this.ganho(0, this.carro);
    this.fApito.connect(this.fApitoG); this.fApito.start();

    // raspao na zebra/muro: o arrasto grave e um chiado granulado por cima
    const rs = this.laco();
    const rf = ctx.createBiquadFilter();
    rf.type = 'bandpass'; rf.frequency.value = 520; rf.Q.value = 0.9;
    this.rGanho = this.ganho(0, this.carro);
    rs.connect(rf); rf.connect(this.rGanho);
    const rs2 = this.laco();
    const rf2 = ctx.createBiquadFilter();
    rf2.type = 'bandpass'; rf2.frequency.value = 1800; rf2.Q.value = 1.4;
    const rGrao = this.ganho(0.5, null);
    const rLfo = ctx.createOscillator();
    rLfo.type = 'triangle'; rLfo.frequency.value = 17;
    rLfo.connect(this.ganho(0.5, rGrao.gain)); rLfo.start();
    this.rGanho2 = this.ganho(0, this.carro);
    rs2.connect(rf2); rf2.connect(rGrao); rGrao.connect(this.rGanho2);

    // rolagem dos pneus (ronco grave) e vento (sopro que abre com a velocidade)
    const rl = this.laco();
    this.rolFiltro = ctx.createBiquadFilter();
    this.rolFiltro.type = 'lowpass'; this.rolFiltro.frequency.value = 140; this.rolFiltro.Q.value = 0.7;
    this.rolGanho = this.ganho(0, this.carro);
    rl.connect(this.rolFiltro); this.rolFiltro.connect(this.rolGanho);
    const vt = this.laco();
    this.vFiltro = ctx.createBiquadFilter();
    this.vFiltro.type = 'bandpass'; this.vFiltro.frequency.value = 500; this.vFiltro.Q.value = 0.5;
    this.vGanho = this.ganho(0, this.carro);
    vt.connect(this.vFiltro); this.vFiltro.connect(this.vGanho);

    // turbo: o sopro do ar entrando (ruido que abre) e o assobio fino da turbina subindo
    const tb = this.laco();
    this.tFiltro = ctx.createBiquadFilter();
    this.tFiltro.type = 'bandpass'; this.tFiltro.frequency.value = 900; this.tFiltro.Q.value = 0.8;
    this.tGanho = this.ganho(0, this.carro);
    tb.connect(this.tFiltro); this.tFiltro.connect(this.tGanho);
    this.tAssobio = ctx.createOscillator();
    this.tAssobio.type = 'sine'; this.tAssobio.frequency.value = 1800;
    this.tAssobioG = this.ganho(0, this.carro);
    this.tAssobio.connect(this.tAssobioG); this.tAssobio.start();
    this.turboAnt = 0;

    // o rio: agua correndo baixinho, que vai e volta
    const rio = this.laco();
    const rioF = ctx.createBiquadFilter();
    rioF.type = 'lowpass'; rioF.frequency.value = 620; rioF.Q.value = 0.4;
    const rioG = this.ganho(0.05, this.ambFiltro);
    rio.connect(rioF); rioF.connect(rioG);
    const ondaRio = ctx.createOscillator();
    ondaRio.frequency.value = 0.13;
    ondaRio.connect(this.ganho(0.018, rioG.gain)); ondaRio.start();
    const rio2 = this.laco();
    const rio2F = ctx.createBiquadFilter();
    rio2F.type = 'bandpass'; rio2F.frequency.value = 2400; rio2F.Q.value = 1.6;
    rio2.connect(rio2F); rio2F.connect(this.ganho(0.01, this.ambFiltro));

    // buzina de brinquedo: duas notas "de metal", meio desafinadas, passando num filtro
    this.bGanho = this.ganho(0, this.carro);
    const bf = ctx.createBiquadFilter();
    bf.type = 'lowpass'; bf.frequency.value = 1700; bf.Q.value = 2;
    bf.connect(this.bGanho);
    for (const f of [415, 523, 418]) {
      const o = ctx.createOscillator();
      o.type = 'sawtooth'; o.frequency.value = f;
      o.connect(this.ganho(f === 418 ? 0.2 : 0.4, bf)); o.start();
    }
  }

  /**
   * Motor: um motorzinho redondo e "musical", nada de distorcao rasgada.
   * Dois osciladores levemente desafinados (onda com poucos harmonicos que caem suave), um triangulo uma oitava
   * acima, um seno grave uma oitava abaixo, tudo num passa-baixa ressonante que abre com o giro e o pe no acelerador.
   * Uma pulsacao lenta ("lub-lub") na marcha lenta, sopro do escapamento e chiado da admissao por baixo.
   */
  criaMotor() {
    const ctx = this.ctx;
    const NH = 10, re = new Float32Array(NH + 1), im = new Float32Array(NH + 1);
    const harm = [0, 1, 0.62, 0.3, 0.26, 0.12, 0.09, 0.05, 0.035, 0.02, 0.012];   // o 2o e o 4o um pouco mais fortes: "corpo"
    for (let k = 1; k <= NH; k++) im[k] = harm[k];
    const onda = ctx.createPeriodicWave(re, im);

    // saida: corte da troca de marcha -> carro
    this.mCorte = this.ganho(1, this.carro);
    this.mGanho = this.ganho(0, this.mCorte);                 // volume do motor
    this.mLub = this.ganho(1, this.mGanho);                   // a pulsacao da marcha lenta
    this.mDoce = ctx.createBiquadFilter();                    // passa-baixa fixo: corta qualquer chiado la em cima
    this.mDoce.type = 'lowpass'; this.mDoce.frequency.value = 2600; this.mDoce.Q.value = 0.5;
    this.mDoce.connect(this.mLub);
    this.mFiltro = ctx.createBiquadFilter();                  // passa-baixa ressonante que segue o giro
    this.mFiltro.type = 'lowpass'; this.mFiltro.frequency.value = 400; this.mFiltro.Q.value = 3;
    this.mFiltro.connect(this.mDoce);
    // saturacao bem leve e simetrica, so pra arredondar
    const curva = new Float32Array(1025);
    for (let i = 0; i < 1025; i++) { const x = (i - 512) / 512; curva[i] = Math.tanh(1.3 * x) / Math.tanh(1.3); }
    const sat = ctx.createWaveShaper();
    sat.curve = curva; sat.oversample = '4x';
    sat.connect(this.mFiltro);
    this.mPre = this.ganho(0.8, sat);
    this.mOsc = [[2, 0.5, null], [2.009, 0.34, null], [4 * 0.998, 0.1, 'triangle']].map(([mult, g, tipo]) => {
      const o = ctx.createOscillator();
      if (tipo) o.type = tipo; else o.setPeriodicWave(onda);
      o.frequency.value = 50 * mult;
      o.connect(this.ganho(g, this.mPre));
      o.start();
      return { o, mult };
    });
    // o grave: seno puro uma oitava abaixo, direto (sem filtro nem saturacao)
    this.mSub = ctx.createOscillator();
    this.mSub.type = 'sine'; this.mSub.frequency.value = 50;
    this.mSubG = this.ganho(0.5, this.mLub);
    this.mSub.connect(this.mSubG); this.mSub.start();
    // o "lub-lub": uma onda torta (pulso arredondado) modulando o volume, devagar na marcha lenta
    const lubOnda = ctx.createPeriodicWave(new Float32Array([0, 0, 0, 0]), new Float32Array([0, 1, 0.45, 0.15]));
    this.lfo = ctx.createOscillator();
    this.lfo.setPeriodicWave(lubOnda); this.lfo.frequency.value = 9;
    this.lubProf = this.ganho(0.2, this.mLub.gain);
    this.lfo.connect(this.lubProf); this.lfo.start();

    // escapamento: ruido grave e abafado que borbulha no ritmo das explosoes
    const er = this.laco();
    this.eFiltro = ctx.createBiquadFilter();
    this.eFiltro.type = 'lowpass'; this.eFiltro.frequency.value = 400; this.eFiltro.Q.value = 1.2;
    this.eGanho = this.ganho(0.03, this.mCorte);
    er.connect(this.eFiltro); this.eFiltro.connect(this.eGanho);
    this.eMod = ctx.createOscillator();
    this.eMod.setPeriodicWave(lubOnda); this.eMod.frequency.value = 25;
    this.eProf = this.ganho(0.02, this.eGanho.gain);
    this.eMod.connect(this.eProf); this.eMod.start();

    // admissao: um "fuuu" macio quando pisa fundo
    const ar = this.laco();
    this.aFiltro = ctx.createBiquadFilter();
    this.aFiltro.type = 'bandpass'; this.aFiltro.frequency.value = 900; this.aFiltro.Q.value = 0.8;
    const aDoce = ctx.createBiquadFilter();
    aDoce.type = 'lowpass'; aDoce.frequency.value = 2400;
    this.aGanho = this.ganho(0, this.mCorte);
    ar.connect(this.aFiltro); this.aFiltro.connect(aDoce); aDoce.connect(this.aGanho);

    this.giro = 0; this.marcha = 0; this.relogio = 0; this.carga = 0;
  }

  ganho(v, destino) {
    const g = this.ctx.createGain();
    g.gain.value = v;
    if (destino) g.connect(destino);
    return g;
  }

  /** ruido em laco, cada um comecando num ponto diferente (senao todos somam o mesmo ruido) */
  laco() {
    const s = this.ctx.createBufferSource();
    s.buffer = this.ruidoBuf; s.loop = true; s.start(0, Math.random() * 1.9);
    return s;
  }

  /** rajada de ruido filtrado que some (usada nas batidas) */
  ruido(t, { tipo = 'bandpass', f = 1000, f1 = 0, q = 1, vol = 0.1, dur = 0.1, ataque = 0.002, destino = this.carro }) {
    const ctx = this.ctx;
    const s = ctx.createBufferSource();
    s.buffer = this.ruidoBuf;
    const fl = ctx.createBiquadFilter();
    fl.type = tipo; fl.Q.value = q;
    fl.frequency.setValueAtTime(f, t);
    if (f1) fl.frequency.exponentialRampToValueAtTime(f1, t + dur);
    const g = this.ganho(0, destino);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(Math.max(0.0008, vol), t + ataque);
    g.gain.exponentialRampToValueAtTime(0.0005, t + dur);
    s.connect(fl); fl.connect(g);
    s.start(t, Math.random() * 1.4, dur + 0.05);
  }

  /** um tom curto com o tom caindo (baques, tocs) */
  tom(t, { tipo = 'sine', f = 200, f1 = 0, queda = 0, vol = 0.2, dur = 0.15, ataque = 0.002, destino = this.carro }) {
    const o = this.ctx.createOscillator();
    o.type = tipo;
    o.frequency.setValueAtTime(f, t);
    if (f1) o.frequency.exponentialRampToValueAtTime(f1, t + (queda || dur));
    const g = this.ganho(0, destino);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(Math.max(0.0008, vol), t + ataque);
    g.gain.exponentialRampToValueAtTime(0.0005, t + dur);
    o.connect(g); o.start(t); o.stop(t + dur + 0.03);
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
    if (m > this.marcha && va > 1 && !noAr) {            // subiu a marcha: o motor respira um instante
      const c = this.mCorte.gain;
      c.cancelScheduledValues(t);
      c.setValueAtTime(c.value, t);
      c.linearRampToValueAtTime(0.5, t + 0.04);
      c.linearRampToValueAtTime(1, t + 0.24);
      this.troca(t + 0.02);
    }
    const trocou = m !== this.marcha;
    this.marcha = m;
    const pe = m === 0 ? 0 : 0.42;
    let alvo = pe + (0.97 - pe) * (x - T[m]) / (T[m + 1] - T[m]);
    if (acel > 0) alvo += 0.05;                             // puxando, o giro adianta um pouco
    if (va < 0.5) alvo = acel !== 0 ? 0.3 : 0;
    if (noAr && acel > 0) alvo = 1.04;                      // no ar a roda gira solta
    alvo = Math.max(0, Math.min(1.06, alvo));
    this.giro += (alvo - this.giro) * Math.min(1, dt * (trocou ? 22 : alvo > this.giro ? 5 : 3.5));
    const giro = this.giro, carga = acel > 0 ? 1 : acel < 0 ? 0.25 : 0.1;
    this.carga += (carga - this.carga) * Math.min(1, dt * 7);
    const cg = this.carga;
    // a nota do motor: ~50 Hz na marcha lenta (o grave), ate ~210 Hz no giro maximo. Em marcha lenta ela balanca de leve
    this.relogio += dt;
    const lento = 1 - Math.min(1, giro * 2);
    const treme = 1 + lento * (0.012 * Math.sin(this.relogio * 5.3) + 0.007 * Math.sin(this.relogio * 1.7));
    const fb = (50 + 160 * giro) * treme;
    for (const { o, mult } of this.mOsc) o.frequency.setTargetAtTime(fb * mult, t, 0.03);
    this.mSub.frequency.setTargetAtTime(fb, t, 0.03);
    // passa-baixa ressonante: abre com o giro e mais ainda com o pe embaixo (o "uaaa" fica mais claro)
    const nota = fb * 2;
    this.mFiltro.frequency.setTargetAtTime(Math.min(2400, 160 + nota * (2 + 3.2 * cg)), t, 0.06);
    this.mFiltro.Q.setTargetAtTime(2 + 4 * cg, t, 0.1);
    this.mPre.gain.setTargetAtTime(0.7 + 0.3 * cg, t, 0.05);
    this.mGanho.gain.setTargetAtTime(0.05 + 0.045 * cg * (0.4 + 0.6 * giro) + 0.02 * giro, t, 0.06);
    this.mSubG.gain.setTargetAtTime(0.55 - 0.3 * giro, t, 0.08);
    // "lub-lub": forte e devagar em marcha lenta, quase some no giro alto
    const prof = 0.04 + 0.3 * lento * lento;
    this.lfo.frequency.setTargetAtTime(fb * 0.18, t, 0.05);
    this.lubProf.gain.setTargetAtTime(prof, t, 0.1);
    this.mLub.gain.setTargetAtTime(1 - prof, t, 0.1);
    // escapamento: borbulha mais quando tira o pe com o giro alto
    const solto = acel <= 0 && giro > 0.4 && va > 2 ? 1 : 0;
    this.borbulha = (this.borbulha || 0) + (solto - (this.borbulha || 0)) * Math.min(1, dt * 5);
    const eBase = 0.025 + 0.04 * cg + 0.05 * this.borbulha * giro;
    this.eFiltro.frequency.setTargetAtTime(260 + 520 * giro, t, 0.08);
    this.eMod.frequency.setTargetAtTime(fb * 0.5, t, 0.05);
    this.eGanho.gain.setTargetAtTime(eBase, t, 0.06);
    this.eProf.gain.setTargetAtTime(eBase * 0.8, t, 0.06);
    // admissao
    this.aFiltro.frequency.setTargetAtTime(700 + 1300 * giro, t, 0.1);
    this.aGanho.gain.setTargetAtTime(0.035 * cg * cg * (0.25 + 0.75 * giro), t, 0.08);
    // tirou o pe: uns "poc" macios no escapamento
    if (solto && Math.random() < dt * 3.5 * giro) this.poc(t + Math.random() * 0.03, 0.03 + 0.04 * Math.random() * giro);
    // freio e raspao
    const rola = Math.min(1, va / 4);
    this.fGanho.gain.setTargetAtTime(freio * 0.11 * rola, t, 0.04);
    this.fFiltro.frequency.setTargetAtTime(1300 + 700 * x, t, 0.08);
    this.fApitoG.gain.setTargetAtTime(freio > 0.75 && va > 3 ? 0.012 : 0, t, 0.06);
    this.fApito.frequency.setTargetAtTime(1750 + 450 * x, t, 0.1);
    this.rGanho.gain.setTargetAtTime(raspa * 0.26, t, 0.03);
    this.rGanho2.gain.setTargetAtTime(raspa * 0.07, t, 0.03);
    // rolagem e vento
    this.rolGanho.gain.setTargetAtTime(noAr ? 0 : 0.03 + 0.07 * Math.min(1, x * 1.5), t, 0.1);
    this.rolFiltro.frequency.setTargetAtTime(110 + 260 * x, t, 0.1);
    this.vGanho.gain.setTargetAtTime(0.01 + 0.1 * x * x, t, 0.12);
    this.vFiltro.frequency.setTargetAtTime(400 + 1300 * x, t, 0.12);
    // turbo: ligou = "fuuu" abrindo; desligou = o alivio da valvula ("pssst")
    this.tGanho.gain.setTargetAtTime(turbo * 0.13, t, 0.06);
    this.tFiltro.frequency.setTargetAtTime(700 + 1700 * turbo + 800 * x, t, 0.12);
    this.tAssobioG.gain.setTargetAtTime(turbo * 0.016, t, 0.08);
    this.tAssobio.frequency.setTargetAtTime(1600 + 2200 * turbo * Math.min(1, va / vmax), t, 0.2);
    if (this.turboAnt > 0.6 && turbo < this.turboAnt - 0.02 && !this.aliviou) { this.aliviou = true; this.alivio(t); }
    if (turbo > this.turboAnt + 0.02) this.aliviou = false;
    this.turboAnt = turbo;
  }

  /** troca de marcha: um "toc" grave e abafado */
  troca(t) {
    this.tom(t, { f: 150, f1: 70, vol: 0.05, dur: 0.07 });
    this.ruido(t, { tipo: 'lowpass', f: 900, q: 0.7, vol: 0.025, dur: 0.04 });
  }

  /** "poc" macio do escapamento */
  poc(t, vol) {
    this.ruido(t, { tipo: 'lowpass', f: 300 + Math.random() * 350, q: 1.4, vol, dur: 0.06 });
  }

  /** valvula de alivio do turbo: um chiado que fecha, tremulando ("tu-tu-tu-psss") */
  alivio(t) {
    const ctx = this.ctx;
    const s = ctx.createBufferSource();
    s.buffer = this.ruidoBuf;
    const f = ctx.createBiquadFilter();
    f.type = 'bandpass'; f.Q.value = 1.8;
    f.frequency.setValueAtTime(3600, t); f.frequency.exponentialRampToValueAtTime(1100, t + 0.4);
    const g = this.ganho(0, this.carro);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.12, t + 0.01);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.45);
    const trem = this.ganho(0.7, g);
    const lfo = ctx.createOscillator();
    lfo.frequency.setValueAtTime(26, t); lfo.frequency.linearRampToValueAtTime(14, t + 0.4);
    const lg = this.ganho(0.3, trem.gain);
    lfo.connect(lg);
    s.connect(f); f.connect(trem);
    s.start(t, Math.random(), 0.5);
    lfo.start(t); lfo.stop(t + 0.5);
  }

  /** algo caindo na agua: o "tchibum" (ruido que fecha) e o "bloop" da bolha */
  splash(vol) {
    const ctx = this.ctx, t = ctx.currentTime;
    this.ruido(t, { tipo: 'lowpass', f: 5000, f1: 450, q: 0.8, vol: vol * 0.45, dur: 0.6, ataque: 0.006 });
    for (let i = 0; i < 3; i++) {
      const t0 = t + 0.05 + i * 0.07 + Math.random() * 0.05, f0 = 380 + Math.random() * 500;
      this.tom(t0, { f: f0, f1: f0 * 2.1, queda: 0.08, vol: vol * 0.13, dur: 0.1, ataque: 0.004 });
    }
  }

  /**
   * uma pancada. tipo: 'bloco' (zebra do cais), 'plastico' (cone), 'borracha' (pneus), 'madeira' (barril, caixote),
   * 'agua', 'quebra' (caixote se despedacando), 'pneu' (pneu chutado voando), 'muro' (pancada forte no muro da pista)
   */
  batida(forca, tipo = 'bloco') {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime;
    if (tipo === 'agua') { this.splash(Math.min(1, 0.3 + forca / 10)); return; }
    const espera = tipo === 'quebra' || tipo === 'pneu' || tipo === 'muro' ? 0.09 : 0.05;
    if (t - (this.ultimas[tipo] || 0) < espera) return;
    this.ultimas[tipo] = t;
    if (tipo === 'quebra') return this.quebra(t, Math.min(1, 0.25 + forca / 16));
    if (tipo === 'pneu') return this.pneu(t, Math.min(1, 0.25 + forca / 16));
    if (tipo === 'muro') return this.muro(t, Math.min(1, 0.3 + forca / 14));
    const vol = Math.min(1, 0.15 + forca / 11);
    const cfg = { bloco: ['bandpass', 900, 1.2, 0.2], plastico: ['bandpass', 1900, 2.5, 0.11], borracha: ['lowpass', 420, 0.8, 0.26],
      madeira: ['bandpass', 620, 1.8, 0.16] }[tipo] || ['lowpass', 800, 1, 0.2];
    this.ruido(t, { tipo: cfg[0], f: cfg[1] * (0.85 + Math.random() * 0.3), q: cfg[2], vol: vol * 0.8, dur: cfg[3] + vol * 0.12 });
    // o baque grave
    const f0 = tipo === 'plastico' ? 320 : 150;
    this.tom(t, { f: f0, f1: f0 * 0.32, queda: 0.16, vol: vol * (tipo === 'plastico' ? 0.28 : 0.7), dur: 0.2 });
    if (tipo === 'bloco' && vol > 0.45) {                 // bloquinhos estalando
      for (let i = 1; i <= 3; i++) this.toc(t + 0.03 * i + Math.random() * 0.02, 900 + Math.random() * 900, vol * 0.18);
    }
    if (tipo === 'madeira' && vol > 0.4) this.toc(t + 0.04 + Math.random() * 0.03, 500 + Math.random() * 300, vol * 0.2);
  }

  /** toc de madeira: a nota (que cai um pouquinho), um harmonico curto e o estalinho */
  toc(t, f, vol) {
    this.tom(t, { f: f * 1.25, f1: f, queda: 0.012, vol, dur: 0.07 });
    this.tom(t, { tipo: 'triangle', f: f * 2.7, vol: vol * 0.3, dur: 0.025 });
    this.ruido(t, { f: f * 2.2, q: 2, vol: vol * 0.4, dur: 0.015 });
  }

  /** caixote de madeira se despedacando: CRAC seco, lascas crepitando e pedacos batendo no chao */
  quebra(t, v) {
    this.ruido(t, { tipo: 'highpass', f: 1800, q: 0.7, vol: 0.5 * v, dur: 0.035 });
    this.ruido(t, { f: 950, q: 1.2, vol: 0.5 * v, dur: 0.1 });
    this.tom(t, { f: 220, f1: 90, vol: 0.45 * v, dur: 0.13 });              // o corpo oco da caixa
    const n = 10 + Math.round(10 * v);
    for (let i = 0; i < n; i++) {                                            // lascas: mais no comeco, rareando
      const d = 0.38 * Math.random() ** 1.8;
      this.ruido(t + 0.008 + d, { f: 1800 + Math.random() * 3200, q: 2.5 + Math.random() * 3,
        vol: (0.08 + 0.16 * Math.random()) * v * (1 - d * 1.5), dur: 0.008 + Math.random() * 0.02 });
    }
    const k = 3 + Math.round(2 * v);
    for (let i = 0; i < k; i++) {                                            // tabuas caindo
      this.toc(t + 0.07 + i * 0.075 + Math.random() * 0.05, 320 + Math.random() * 520, 0.2 * v * (1 - i * 0.15));
    }
  }

  /** pneu de borracha chutado: "bum" de borracha e um "boing" que cai e balanca */
  pneu(t, v) {
    const ctx = this.ctx;
    this.ruido(t, { tipo: 'lowpass', f: 420, q: 0.9, vol: 0.55 * v, dur: 0.14 });
    const fl = ctx.createBiquadFilter();
    fl.type = 'lowpass'; fl.frequency.value = 900; fl.Q.value = 0.7;
    const g = this.ganho(0, this.carro);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.65 * v, t + 0.006);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.48);
    fl.connect(g);
    const vib = ctx.createOscillator();
    vib.frequency.setValueAtTime(13, t); vib.frequency.exponentialRampToValueAtTime(7, t + 0.45);
    const vg = ctx.createGain();
    vg.gain.setValueAtTime(16, t); vg.gain.exponentialRampToValueAtTime(1, t + 0.45);
    vib.connect(vg);
    for (const [tipo, mult, vol] of [['sine', 1, 1], ['triangle', 2.01, 0.25]]) {
      const o = ctx.createOscillator();
      o.type = tipo;
      o.frequency.setValueAtTime(155 * mult, t);
      o.frequency.exponentialRampToValueAtTime(95 * mult, t + 0.05);
      o.frequency.exponentialRampToValueAtTime(60 * mult, t + 0.42);
      vg.connect(o.frequency);
      o.connect(this.ganho(vol, fl));
      o.start(t); o.stop(t + 0.5);
    }
    vib.start(t); vib.stop(t + 0.5);
  }

  /** pancada forte no muro da pista: baque pesado, esmagado no meio e pecinhas de plastico/papelao chacoalhando */
  muro(t, v) {
    this.tom(t, { f: 95, f1: 36, queda: 0.22, vol: 0.95 * v, dur: 0.34 });
    this.tom(t, { tipo: 'triangle', f: 180, f1: 70, queda: 0.12, vol: 0.28 * v, dur: 0.16 });
    this.ruido(t, { tipo: 'lowpass', f: 1700, f1: 280, q: 0.8, vol: 0.7 * v, dur: 0.3 });
    this.ruido(t + 0.012, { f: 720, q: 0.9, vol: 0.45 * v, dur: 0.22 });
    for (let i = 0; i < 8; i++) {                                            // o "crunch"
      this.ruido(t + Math.random() * 0.12, { f: 500 + Math.random() * 1100, q: 2, vol: 0.16 * v, dur: 0.02 + Math.random() * 0.035 });
    }
    for (let i = 0; i < 6; i++) {                                            // chacoalhada
      const tk = t + 0.06 + i * 0.06 + Math.random() * 0.04, cai = 1 - i * 0.13;
      if (i % 2 === 0) {
        const f = 1100 + Math.random() * 1200;
        this.tom(tk, { tipo: 'triangle', f, f1: f * 0.8, vol: 0.09 * v * cai, dur: 0.035 });
      } else {
        this.ruido(tk, { f: 350 + Math.random() * 400, q: 1.5, vol: 0.15 * v * cai, dur: 0.05 });
      }
    }
  }

  pouso(forca) { this.batida(forca * 0.9, 'borracha'); }

  buzina(liga) {
    if (!this.ctx || liga === this.buzinando) return;
    this.buzinando = liga;
    this.bGanho.gain.setTargetAtTime(liga ? 0.12 : 0, this.ctx.currentTime, liga ? 0.012 : 0.03);
  }

  /** a musica de fundo foi tirada; fica so pra quem ainda chama */
  musica() { return false; }

  /** liga o elemento <audio> da trilha no mesmo motor de som (para ela tambem ficar abafada no tunel) */
  ligaMusica(el) {
    if (!this.ctx || this.musFonte) return;
    try {
      this.musFonte = this.ctx.createMediaElementSource(el);
      this.musFiltro = this.ctx.createBiquadFilter();
      this.musFiltro.type = 'lowpass'; this.musFiltro.frequency.value = 20000; this.musFiltro.Q.value = 1.2;
      this.musGanho = this.ganho(1, this.ctx.destination);
      this.musFonte.connect(this.musFiltro); this.musFiltro.connect(this.musGanho);
    } catch (e) { this.musFonte = null; }
  }

  /**
   * eco do lugar onde o carro esta: null (ao ar livre), 'tunel' (tunel de vidro embaixo d'agua) ou 'casa' (casa de pedra).
   * Pode chamar todo quadro: so faz algo quando muda.
   */
  ambiente(tipo = null) {
    tipo = tipo || null;
    if (!this.ctx || tipo === this.amb) return;
    this.amb = tipo;
    if (tipo && !this.envioTunel) this.criaEcos();
    if (!this.envioTunel) return;
    const t = this.ctx.currentTime, tc = 0.2;
    this.envioTunel.gain.setTargetAtTime(tipo === 'tunel' ? 0.6 : 0, t, tc);
    this.envioCasa.gain.setTargetAtTime(tipo === 'casa' ? 0.4 : 0, t, tc);
    this.seco.gain.setTargetAtTime(tipo === 'tunel' ? 0.78 : tipo === 'casa' ? 0.92 : 1, t, tc);
    this.ambFiltro.frequency.setTargetAtTime(tipo === 'tunel' ? 700 : tipo === 'casa' ? 1400 : 16000, t, tc);
    // abafado de verdade no tunel (motor, batidas e a musica); na casa so um pouquinho
    this.abafa.frequency.setTargetAtTime(tipo === 'tunel' ? 620 : tipo === 'casa' ? 5200 : 20000, t, 0.25);
    this.abafa.Q.setTargetAtTime(tipo === 'tunel' ? 2.2 : 0.8, t, 0.25);
    if (this.musFiltro) {
      this.musFiltro.frequency.setTargetAtTime(tipo === 'tunel' ? 480 : tipo === 'casa' ? 4500 : 20000, t, 0.25);
      this.musGanho.gain.setTargetAtTime(tipo === 'tunel' ? 0.85 : 1, t, 0.25);
    }
    this.ambGanho.gain.setTargetAtTime(tipo === 'tunel' ? 0.6 : tipo === 'casa' ? 0.55 : 1, t, tc);
  }

  /** cria os dois reverbs (so na primeira vez que entra num lugar fechado) */
  criaEcos() {
    const ctx = this.ctx;
    // tunel: cauda longa e escura, ondulando (agua) e com as reflexoes repetidas do tubo (o "metalico")
    const tunel = ctx.createConvolver();
    tunel.buffer = this.impulso({ dur: 1.8, rt: 1.5, brilho0: 0.5, brilho1: 0.07, pre: 0.012, tubo: 0.0095, onda: 3.3 });
    // casa: sala pequena de pedra, curtinha, com algumas reflexoes cedo
    const casa = ctx.createConvolver();
    casa.buffer = this.impulso({ dur: 0.55, rt: 0.42, brilho0: 0.75, brilho1: 0.22, pre: 0.005, cedo: [0.006, 0.011, 0.017, 0.024, 0.031] });
    this.envioTunel = this.ganho(0, null);
    this.envioCasa = this.ganho(0, null);
    this.carro.connect(this.envioTunel); this.envioTunel.connect(tunel); tunel.connect(this.efeitos);
    this.carro.connect(this.envioCasa); this.envioCasa.connect(casa); casa.connect(this.efeitos);
  }

  /** resposta de impulso feita de ruido que decai (e escurece com o tempo) */
  impulso({ dur, rt, brilho0, brilho1, pre = 0, tubo = 0, onda = 0, cedo = [] }) {
    const ctx = this.ctx, sr = ctx.sampleRate, n = Math.floor(sr * dur), p0 = Math.floor(pre * sr);
    const buf = ctx.createBuffer(2, n, sr);
    const decai = 6.9 / rt;                                                  // -60 dB em rt segundos
    for (let ch = 0; ch < 2; ch++) {
      const d = buf.getChannelData(ch);
      const per = tubo ? Math.floor(sr * tubo * (ch ? 1.07 : 1)) : 0;
      let lp = 0;
      for (let i = p0; i < n; i++) {
        const tt = (i - p0) / sr, env = Math.exp(-decai * tt);
        const a = brilho1 + (brilho0 - brilho1) * Math.exp(-tt * 5);
        lp += a * ((Math.random() * 2 - 1) - lp);
        let v = lp * env;
        if (per && (i - p0) % per === 0) v += (Math.random() < 0.5 ? -0.6 : 0.6) * env;
        if (onda) v *= 1 + 0.3 * Math.sin(6.283 * onda * tt + ch * 1.7);
        if (i > n - sr * 0.05) v *= (n - i) / (sr * 0.05);                   // some no fim sem estalar
        d[i] = v;
      }
      for (const c of cedo) {
        const i = p0 + Math.floor(sr * c * (ch ? 1.09 : 1));
        if (i < n) d[i] += (Math.random() < 0.5 ? -0.7 : 0.7) * Math.exp(-decai * c);
      }
    }
    return buf;
  }
}
