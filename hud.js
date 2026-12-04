// hud.js — o painel da corrida: posição e classificação, volta e tempo, velocímetro com turbo,
// minimapa, contagem de largada, avisos, configurações (pausa) e o resultado no fim.
// As funções de atualização são chamadas a cada quadro: cada uma guarda o último valor
// e só mexe no DOM quando o que aparece na tela muda. O fundo do minimapa é desenhado uma vez só.

// ------------------------------------------------------------------ ícones (SVG inline, cor = currentColor)
const ICONE = {
  bandeira: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4.5 22V3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M5 4h15v10H5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M5 4h3.75v3.33H5zM12.5 4h3.75v3.33H12.5zM8.75 7.33h3.75v3.34H8.75zM16.25 7.33H20v3.34h-3.75zM5 10.67h3.75V14H5zM12.5 10.67h3.75V14H12.5z" fill="currentColor"/></svg>',
  cronometro: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="13.5" r="8"/><path d="M10 2.5h4M12 2.5v3M12 13.5l3.2-3.2M19 6.5l1.5-1.5"/></svg>',
  engrenagem: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>',
  trofeu: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 21h8M12 16.5V21M7 3.5h10V9a5 5 0 0 1-10 0z"/><path d="M17 5h3v1.5A3.5 3.5 0 0 1 16.6 10M7 5H4v1.5A3.5 3.5 0 0 0 7.4 10"/></svg>',
  raio: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M13.5 2 4.5 13.5h6.5L10 22l9-11.5h-6.5z" fill="currentColor"/></svg>',
  fechar: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  recomeca: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1L3.5 8.5"/><path d="M3.5 3.5v5h5"/></svg>',
  casa: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11 12 3.5 21 11"/><path d="M5.5 9.5V20.5h13V9.5"/><path d="M10 20.5v-6h4v6"/></svg>',
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7.5 4.5v15l12-7.5z" fill="currentColor" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>',
};

const NIVEIS = [['ultra', 'Ultra'], ['alto', 'Alto'], ['leve', 'Leve']];
const CAMERAS = [[0, 'Perseguição'], [1, 'De perto'], [2, 'De cima']];
const TECLAS = [
  ['W / S', 'acelera · freia e ré'], ['A / D', 'vira'], ['Shift', 'turbo (segure)'], ['Espaço', 'freio de mão'],
  ['H', 'buzina'], ['C', 'troca a câmera'], ['R', 'recomeça'], ['Mouse', 'olha em volta'], ['Esc', 'pausa e configurações'],
];

// mm:ss.mmm
export function formataTempo(s) {
  if (s === null || s === undefined || !Number.isFinite(s)) return '--:--.---';
  const ms = Math.max(0, Math.round(s * 1000));
  const m = Math.floor(ms / 60000), r = ms % 60000;
  return `${String(m).padStart(2, '0')}:${String(Math.floor(r / 1000)).padStart(2, '0')}.${String(r % 1000).padStart(3, '0')}`;
}

const el = (tag, cls, html) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html;
  return e;
};
const corCss = (c) => (typeof c === 'number' ? '#' + c.toString(16).padStart(6, '0') : c || '#ff5a4d');

// texto de números com cada caractere numa caixa de largura fixa: o relógio não "dança" quando os dígitos mudam
class Digitos {
  constructor(alvo) { this.alvo = alvo; this.txt = null; this.cx = []; }
  mostra(t) {
    if (t === this.txt) return;
    const sep = (ch) => ch === ':' || ch === '.';
    let refaz = !this.txt || t.length !== this.txt.length;
    if (!refaz) for (let i = 0; i < t.length; i++) if (sep(t[i]) !== sep(this.txt[i])) { refaz = true; break; }
    if (refaz) {
      this.alvo.textContent = '';
      this.cx = [...t].map((ch) => {
        const s = el('span', sep(ch) ? 'hud-s' : 'hud-d');
        s.textContent = ch;
        this.alvo.appendChild(s);
        return s;
      });
    } else {
      for (let i = 0; i < t.length; i++) if (t[i] !== this.txt[i]) this.cx[i].textContent = t[i];
    }
    this.txt = t;
  }
}

// ------------------------------------------------------------------ velocímetro (arco em SVG)
const ARCO = { cx: 130, cy: 128, r: 100, a0: 200, a1: -20 };    // graus no sentido matemático (y para cima)
function pontoArco(a, r) {
  const t = (a * Math.PI) / 180;
  return [ARCO.cx + r * Math.cos(t), ARCO.cy - r * Math.sin(t)];
}
function svgVelocimetro() {
  const [x0, y0] = pontoArco(ARCO.a0, ARCO.r), [x1, y1] = pontoArco(ARCO.a1, ARCO.r);
  const d = `M${x0.toFixed(2)} ${y0.toFixed(2)}A${ARCO.r} ${ARCO.r} 0 1 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
  let marcas = '';
  const N = 24;
  for (let i = 0; i <= N; i++) {
    const a = ARCO.a0 - ((ARCO.a0 - ARCO.a1) * i) / N, grande = i % 4 === 0;
    const [ax, ay] = pontoArco(a, ARCO.r - 14), [bx, by] = pontoArco(a, ARCO.r - (grande ? 25 : 19));
    marcas += `<line class="${grande ? 'g' : ''}" x1="${ax.toFixed(1)}" y1="${ay.toFixed(1)}" x2="${bx.toFixed(1)}" y2="${by.toFixed(1)}"/>`;
  }
  return `<svg class="hud-arco" viewBox="0 0 260 160" aria-hidden="true">
    <defs><linearGradient id="hud-grad-arco" gradientUnits="userSpaceOnUse" x1="${x0.toFixed(0)}" y1="0" x2="${x1.toFixed(0)}" y2="0">
      <stop offset="0" stop-color="#6D28D9"/><stop offset=".55" stop-color="#8B5CF6"/><stop offset="1" stop-color="#C084FC"/></linearGradient></defs>
    <path class="hud-arco-trilho" d="${d}"/>
    <g class="hud-arco-marcas">${marcas}</g>
    <path class="hud-arco-cheio" d="${d}" pathLength="100"/>
    <path class="hud-arco-ponta" d="${d}" pathLength="100"/>
  </svg>`;
}

// ==================================================================== Hud
export class Hud {
  constructor({ nivelGraficos = 'alto', volMusica = 0.7, volEfeitos = 0.8, modoCamera = 0, aoMudar = () => {} } = {}) {
    this.aoMudar = aoMudar;
    this.ultimo = {};                      // últimos valores mostrados (para não tocar no DOM à toa)
    this.ajustes = { graficos: nivelGraficos, musica: volMusica, efeitos: volEfeitos, camera: modoCamera };

    let raiz = document.getElementById('hud');
    if (!raiz) { raiz = el('div'); raiz.id = 'hud'; raiz.hidden = true; document.body.appendChild(raiz); }
    raiz.textContent = '';
    raiz.classList.add('hud');
    this.raiz = raiz;

    this._montaTopo();
    this._montaVelocimetro();
    this._montaMinimapa();
    this._montaCentro();
    this._montaConfig();
    this._montaResultado();
  }

  // ---------------------------------------------------------------- montagem
  _montaTopo() {
    const esq = el('div', 'hud-esq');
    const lugar = el('div', 'hud-painel hud-lugar');
    lugar.innerHTML = '<span class="hud-lugar-n"><b>1</b><sup>º</sup></span><span class="hud-lugar-t">/ 8</span>';
    this.$lugarN = lugar.querySelector('b');
    this.$lugarT = lugar.querySelector('.hud-lugar-t');
    const tabela = el('ol', 'hud-tabela');
    this.$linhas = [];
    for (let i = 0; i < 4; i++) {
      const li = el('li', '', '<b></b><span></span>');
      li.hidden = true;
      tabela.appendChild(li);
      this.$linhas.push({ li, pos: li.firstChild, nome: li.lastChild, chave: '' });
    }
    esq.append(lugar, tabela);

    const dir = el('div', 'hud-dir');
    const caps = el('div', 'hud-capsulas');
    const cVolta = el('div', 'hud-painel hud-cap', `${ICONE.bandeira}<span>Volta <b class="hud-volta-n">1</b><i>/3</i></span>`);
    const cTempo = el('div', 'hud-painel hud-cap hud-cap-tempo', `${ICONE.cronometro}<span class="hud-tempo"></span>`);
    const cRec = el('div', 'hud-recorde', `${ICONE.trofeu}<span>Melhor volta</span><span class="hud-recorde-t"></span>`);
    cRec.hidden = true;
    caps.append(cVolta, cTempo, cRec);
    this.$voltaN = cVolta.querySelector('b');
    this.$voltaT = cVolta.querySelector('i');
    this.relogio = new Digitos(cTempo.querySelector('.hud-tempo'));
    this.relogio.mostra('00:00.000');
    this.$recorde = cRec;
    this.recorde = new Digitos(cRec.querySelector('.hud-recorde-t'));

    const engr = el('button', 'hud-btn hud-engrenagem', ICONE.engrenagem);
    engr.type = 'button';
    engr.setAttribute('aria-label', 'Configurações e pausa');
    engr.title = 'Configurações (Esc)';
    engr.addEventListener('click', () => this.abreConfig(true));
    dir.append(caps, engr);
    this.raiz.append(esq, dir);
  }

  _montaVelocimetro() {
    const v = el('div', 'hud-velo');
    v.innerHTML = `${svgVelocimetro()}
      <div class="hud-velo-num"><b>0</b><small>km/h</small></div>
      <div class="hud-turbo">${ICONE.raio}<span class="hud-turbo-trilho"><i></i></span></div>
      <div class="hud-marcha" title="Marcha">1</div>`;
    this.raiz.appendChild(v);
    this.$velo = v;
    this.$vel = v.querySelector('.hud-velo-num b');
    this.$marcha = v.querySelector('.hud-marcha');
    this.$cheio = v.querySelector('.hud-arco-cheio');
    this.$ponta = v.querySelector('.hud-arco-ponta');
    this.$turbo = v.querySelector('.hud-turbo');
    this.$turboI = v.querySelector('.hud-turbo-trilho i');
    this._arco(0);
  }

  _montaCentro() {
    this.$aviso = el('div', 'hud-aviso');
    this.$aviso.setAttribute('role', 'status');
    this.$aviso.setAttribute('aria-live', 'polite');
    this.$contagem = el('div', 'hud-contagem');
    this.$contagem.setAttribute('aria-live', 'assertive');
    this.raiz.append(this.$aviso, this.$contagem);
  }

  _grupo(rotulo, opcoes, chave) {
    const campo = el('div', 'hud-campo');
    const id = 'hud-rot-' + chave;
    campo.innerHTML = `<span class="hud-rotulo" id="${id}">${rotulo}</span>`;
    const g = el('div', 'hud-opcoes');
    g.setAttribute('role', 'group');
    g.setAttribute('aria-labelledby', id);
    const botoes = opcoes.map(([valor, nome]) => {
      const b = el('button', 'hud-opcao');
      b.type = 'button';
      b.textContent = nome;
      b.addEventListener('click', () => { this._marca(chave, valor); this.aoMudar(chave, valor); });
      g.appendChild(b);
      return [valor, b];
    });
    campo.appendChild(g);
    this._opcoes[chave] = botoes;
    return campo;
  }

  _volume(rotulo, chave) {
    const campo = el('label', 'hud-campo hud-campo-vol');
    campo.innerHTML = `<span class="hud-rotulo">${rotulo}</span><span class="hud-vol"><input type="range" min="0" max="100" step="5"><output></output></span>`;
    const inp = campo.querySelector('input'), out = campo.querySelector('output');
    const pinta = () => {
      out.textContent = inp.value + '%';
      inp.style.setProperty('--p', inp.value + '%');
    };
    inp.addEventListener('input', () => { pinta(); this.ajustes[chave] = inp.value / 100; this.aoMudar(chave, inp.value / 100); });
    this._vols[chave] = (v) => { inp.value = Math.round(v * 100); pinta(); };
    return campo;
  }

  _montaConfig() {
    this._opcoes = {};
    this._vols = {};
    const fundo = el('div', 'hud-fundo');
    fundo.hidden = true;
    const m = el('section', 'hud-modal hud-config');
    m.setAttribute('role', 'dialog');
    m.setAttribute('aria-modal', 'true');
    m.setAttribute('aria-labelledby', 'hud-config-titulo');
    const topo = el('header', 'hud-modal-topo', '<h2 id="hud-config-titulo">Pausado</h2>');
    this.$configTitulo = topo.querySelector('h2');
    const x = el('button', 'hud-btn hud-fechar', ICONE.fechar);
    x.type = 'button';
    x.setAttribute('aria-label', 'Fechar e continuar');
    x.addEventListener('click', () => this.abreConfig(false));
    topo.appendChild(x);

    const teclas = el('div', 'hud-teclas');
    teclas.innerHTML = '<h3>Controles</h3><dl>' + TECLAS.map(([k, t]) => `<div><dt><kbd>${k}</kbd></dt><dd>${t}</dd></div>`).join('') + '</dl>';

    const rodape = el('footer', 'hud-modal-rodape');
    const menu = el('button', 'hud-botao hud-botao-sec hud-so-corrida', `${ICONE.casa}<span>Menu</span>`);
    menu.type = 'button';
    menu.addEventListener('click', () => { this.abreConfig(false); this.aoMudar('menu'); });
    const rec = el('button', 'hud-botao hud-botao-sec hud-so-corrida', `${ICONE.recomeca}<span>Recomeçar</span>`);
    rec.type = 'button';
    rec.addEventListener('click', () => { this.abreConfig(false); this.aoMudar('recomeca'); });
    const cont = el('button', 'hud-botao', `${ICONE.play}<span>Continuar</span>`);
    cont.type = 'button';
    cont.addEventListener('click', () => this.abreConfig(false));
    this.$contTxt = cont.querySelector('span');
    rodape.append(menu, rec, cont);

    m.append(topo,
      this._grupo('Gráficos', NIVEIS, 'graficos'),
      this._volume('Música', 'musica'),
      this._volume('Efeitos', 'efeitos'),
      this._grupo('Câmera', CAMERAS, 'camera'),
      teclas, rodape);
    fundo.appendChild(m);
    // clique fora do painel fecha
    fundo.addEventListener('pointerdown', (e) => { if (e.target === fundo) this.abreConfig(false); });
    this._prendeFoco(m, () => this.abreConfig(false));
    this.raiz.appendChild(fundo);
    this.$config = fundo;
    this.$configModal = m;
    this._marca('graficos', this.ajustes.graficos);
    this._marca('camera', this.ajustes.camera);
    this._vols.musica(this.ajustes.musica);
    this._vols.efeitos(this.ajustes.efeitos);
  }

  _montaResultado() {
    const fundo = el('div', 'hud-fundo');
    fundo.hidden = true;
    const m = el('section', 'hud-modal hud-resultado');
    m.setAttribute('role', 'dialog');
    m.setAttribute('aria-modal', 'true');
    m.setAttribute('aria-labelledby', 'hud-res-titulo');
    m.innerHTML = `<header class="hud-res-topo">
        <div class="hud-res-lugar"><b></b><sup>º</sup></div>
        <div><h2 id="hud-res-titulo">Fim da corrida</h2><p class="hud-res-sub"></p></div>
      </header>
      <div class="hud-res-melhor">${ICONE.trofeu}<span>Sua melhor volta</span><b></b></div>
      <div class="hud-res-tabela" role="table" aria-label="Classificação final">
        <div class="hud-res-cab" role="row"><span role="columnheader">Pos.</span><span role="columnheader">Piloto</span><span role="columnheader">Tempo</span><span role="columnheader">Melhor<span class="hud-so-largo"> volta</span></span></div>
        <div class="hud-res-linhas"></div>
      </div>`;
    const rodape = el('footer', 'hud-modal-rodape');
    const paraMenu = el('button', 'hud-botao hud-botao-sec', `${ICONE.casa}<span>Menu</span>`);
    paraMenu.type = 'button';
    paraMenu.addEventListener('click', () => { this.resultado(null); this.aoMudar('menu'); });
    const fecha = el('button', 'hud-botao hud-botao-sec', '<span>Fechar</span>');
    fecha.type = 'button';
    fecha.addEventListener('click', () => { this.resultado(null); this.aoMudar('fechaResultado'); });
    const denovo = el('button', 'hud-botao', `${ICONE.recomeca}<span>Correr de novo</span>`);
    denovo.type = 'button';
    denovo.addEventListener('click', () => { this.resultado(null); this.aoMudar('recomeca'); });
    rodape.append(paraMenu, fecha, denovo);
    m.appendChild(rodape);
    fundo.appendChild(m);
    this._prendeFoco(m, null);
    this.raiz.appendChild(fundo);
    this.$res = fundo;
    this.$resModal = m;
  }

  // teclas dentro dos painéis não chegam ao jogo; Tab fica preso no painel; Esc fecha
  _prendeFoco(modal, aoEsc) {
    modal.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key === 'Escape') { e.preventDefault(); if (aoEsc) aoEsc(); return; }
      if (e.key !== 'Tab') return;
      const f = [...modal.querySelectorAll('button, input')].filter((b) => !b.disabled && b.offsetParent !== null);
      if (!f.length) return;
      const i = f.indexOf(document.activeElement);
      if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
    });
    modal.addEventListener('keyup', (e) => e.stopPropagation());
  }

  _marca(chave, valor) {
    this.ajustes[chave] = valor;
    for (const [v, b] of this._opcoes[chave]) b.setAttribute('aria-pressed', String(v === valor));
  }

  // ---------------------------------------------------------------- API
  mostra(visivel) {
    if (this.ultimo.mostra === visivel) return;
    this.ultimo.mostra = visivel;
    this.raiz.hidden = !visivel;
  }

  // no menu inicial o HUD fica escondido e só o painel de configurações pode aparecer (sem "pausado")
  modoMenu(ligado) {
    this.raiz.classList.toggle('hud-menu', ligado);
    this.$configTitulo.textContent = ligado ? 'Configurações' : 'Pausado';
    this.$contTxt.textContent = ligado ? 'Voltar' : 'Continuar';
    if (ligado) { this.raiz.hidden = false; this.ultimo.mostra = undefined; }
  }

  get configAberta() { return !this.$config.hidden; }

  // abre (true) ou fecha (false) o painel de configurações e avisa a pausa (o main.js chama no Esc;
  // com o painel aberto e o foco nele, o próprio painel fecha no Esc e a tecla não chega ao jogo)
  abreConfig(abrir = true) {
    abrir = !!abrir;
    if (abrir === this.configAberta) return;
    if (abrir && !this.$res.hidden) return;          // o resultado está na tela: não pausa por cima dele
    this.$config.hidden = !abrir;
    if (abrir) {
      if (document.pointerLockElement && document.exitPointerLock) document.exitPointerLock();
      const sel = this.$configModal.querySelector('.hud-opcao[aria-pressed="true"]') || this.$configModal.querySelector('button');
      requestAnimationFrame(() => sel && sel.focus({ preventScroll: true }));
    } else if (document.activeElement && this.raiz.contains(document.activeElement)) {
      document.activeElement.blur();                 // sem foco preso num botão: o Espaço volta a ser freio de mão
    }
    this.aoMudar('pausa', abrir);
  }

  // valores trocados pelo teclado (G, C) ou pelo próprio jogo: só atualiza o que aparece no painel
  config({ graficos, camera, musica, efeitos } = {}) {
    if (graficos !== undefined) this._marca('graficos', graficos);
    if (camera !== undefined) this._marca('camera', camera);
    if (musica !== undefined) { this.ajustes.musica = musica; this._vols.musica(musica); }
    if (efeitos !== undefined) { this.ajustes.efeitos = efeitos; this._vols.efeitos(efeitos); }
  }

  posicao(pos, total) {
    if (pos !== this.ultimo.pos) { this.ultimo.pos = pos; this.$lugarN.textContent = pos; }
    if (total !== this.ultimo.total) { this.ultimo.total = total; this.$lugarT.textContent = '/ ' + total; }
  }

  // lista completa já ordenada; mostra 4 linhas em volta do jogador
  classificacao(lista) {
    if (!lista || !lista.length) return;
    let iv = lista.findIndex((r) => r.voce);
    if (iv < 0) iv = 0;
    const ini = Math.max(0, Math.min(iv - 2, lista.length - 4));
    for (let k = 0; k < 4; k++) {
      const L = this.$linhas[k], r = lista[ini + k];
      const chave = r ? r.pos + '|' + r.nome + '|' + (r.voce ? 1 : 0) : '';
      if (chave === L.chave) continue;
      L.chave = chave;
      L.li.hidden = !r;
      if (!r) continue;
      L.pos.textContent = r.pos;
      L.nome.textContent = r.voce ? 'Você' : r.nome;
      L.li.classList.toggle('hud-voce', !!r.voce);
    }
  }

  volta(n, total) {
    const v = Math.max(1, Math.min(n || 0, total));
    if (v !== this.ultimo.volta) { this.ultimo.volta = v; this.$voltaN.textContent = v; }
    if (total !== this.ultimo.voltas) { this.ultimo.voltas = total; this.$voltaT.textContent = '/' + total; }
  }

  tempo(segundos) {
    this.relogio.mostra(formataTempo(segundos === null || segundos === undefined ? 0 : segundos));
  }

  velocidade(kmh, marcha, frac) {
    const v = Math.round(Math.abs(kmh || 0));
    if (v !== this.ultimo.vel) { this.ultimo.vel = v; this.$vel.textContent = v; }
    const m = marcha === -1 || marcha === 'R' ? 'R' : marcha === 0 ? 'N' : String(marcha ?? '');
    if (m !== this.ultimo.marcha) { this.ultimo.marcha = m; this.$marcha.textContent = m; }
    const f = Math.max(0, Math.min(1, frac || 0));
    if (this.ultimo.frac === undefined || Math.abs(f - this.ultimo.frac) > 0.002) this._arco(f);
  }

  _arco(f) {
    this.ultimo.frac = f;
    const p = f * 100, ponta = Math.min(p, 2.4);
    const vazio = p < 0.3;
    this.$cheio.style.visibility = this.$ponta.style.visibility = vazio ? 'hidden' : '';
    this.$cheio.setAttribute('stroke-dasharray', `${p.toFixed(2)} 200`);
    this.$ponta.setAttribute('stroke-dasharray', `${ponta.toFixed(2)} 200`);
    this.$ponta.setAttribute('stroke-dashoffset', (-(p - ponta)).toFixed(2));
  }

  turbo(carga, ativo) {
    const c = Math.max(0, Math.min(1, carga || 0));
    if (this.ultimo.carga === undefined || Math.abs(c - this.ultimo.carga) > 0.004) {
      this.ultimo.carga = c;
      this.$turboI.style.transform = `scaleX(${c.toFixed(3)})`;
    }
    const estado = ativo ? 'ativo' : c < 0.15 ? 'fraco' : '';
    if (estado !== this.ultimo.turbo) {
      this.$turbo.classList.toggle('ativo', estado === 'ativo');
      this.$turbo.classList.toggle('fraco', estado === 'fraco');
      this.$velo.classList.toggle('turbo-ligado', estado === 'ativo');
      this.ultimo.turbo = estado;
    }
  }

  aviso(texto) {
    clearTimeout(this._tAviso);
    const a = this.$aviso;
    if (!texto) { a.classList.remove('anima'); return; }
    a.textContent = texto;
    a.classList.remove('anima');
    void a.offsetWidth;                 // reinicia a animação
    a.classList.add('anima');
    this._tAviso = setTimeout(() => a.classList.remove('anima'), 2600);
  }

  contagem(valor) {
    if (valor === this.ultimo.contagem) return;
    this.ultimo.contagem = valor;
    const c = this.$contagem;
    c.classList.remove('anima', 'vai');
    if (valor === null || valor === undefined) { c.textContent = ''; return; }
    c.textContent = valor;
    c.classList.toggle('vai', typeof valor === 'string');
    void c.offsetWidth;
    c.classList.add('anima');
  }

  melhorVolta(s) {
    const tem = s !== null && s !== undefined && Number.isFinite(s);
    if (this.$recorde.hidden === tem) this.$recorde.hidden = !tem;
    if (tem) this.recorde.mostra(formataTempo(s));
  }

  resultado(dados) {
    if (!dados) {
      if (this.$res.hidden) return;
      this.$res.hidden = true;
      if (document.activeElement && this.raiz.contains(document.activeElement)) document.activeElement.blur();
      return;
    }
    if (this.configAberta) { this.$config.hidden = true; this.aoMudar('pausa', false); }
    if (document.pointerLockElement && document.exitPointerLock) document.exitPointerLock();
    const m = this.$resModal;
    const lista = dados.lista || [];
    const eu = lista.find((r) => r.voce);
    const lugar = m.querySelector('.hud-res-lugar');
    lugar.querySelector('b').textContent = dados.pos;
    lugar.className = 'hud-res-lugar' + (dados.pos <= 3 ? ' p' + dados.pos : '');
    m.querySelector('#hud-res-titulo').textContent = dados.pos === 1 ? 'Você venceu!' : dados.pos <= 3 ? 'No pódio!' : 'Fim da corrida';
    m.querySelector('.hud-res-sub').textContent = `Você chegou em ${dados.pos}º de ${dados.total}`;
    const melhor = m.querySelector('.hud-res-melhor');
    melhor.hidden = !(eu && Number.isFinite(eu.melhor));
    if (eu) melhor.querySelector('b').textContent = formataTempo(eu.melhor);
    // a volta mais rápida da corrida ganha um destaque
    let rapida = Infinity;
    for (const r of lista) if (Number.isFinite(r.melhor)) rapida = Math.min(rapida, r.melhor);
    const corpo = m.querySelector('.hud-res-linhas');
    corpo.textContent = '';
    for (const r of lista) {
      const lin = el('div', 'hud-res-linha' + (r.voce ? ' hud-voce' : '') + (r.pos <= 3 ? ' p' + r.pos : ''));
      lin.setAttribute('role', 'row');
      const c = (cls, txt) => { const s = el('span', cls); s.setAttribute('role', 'cell'); s.textContent = txt; lin.appendChild(s); return s; };
      c('hud-res-pos', r.pos);
      c('hud-res-nome', r.voce ? 'Você' : r.nome);
      c('hud-res-t', Number.isFinite(r.tempo) ? formataTempo(r.tempo) : 'não terminou');
      const b = c('hud-res-t hud-res-m', formataTempo(r.melhor));
      if (r.melhor === rapida) { b.classList.add('rapida'); b.title = 'Volta mais rápida da corrida'; }
      corpo.appendChild(lin);
    }
    this.$res.hidden = false;
    requestAnimationFrame(() => {
      const b = m.querySelector('.hud-modal-rodape .hud-botao:last-child');
      if (b) b.focus({ preventScroll: true });
    });
  }

  // ---------------------------------------------------------------- minimapa
  _montaMinimapa() {
    const cv = el('canvas', 'hud-mapa');
    cv.setAttribute('aria-hidden', 'true');
    this.raiz.appendChild(cv);
    const mapa = { cv, g: cv.getContext('2d'), pontos: null, linha: null, fundo: null, W: 0, H: 0, dpr: 1, tela: null };
    this._mapa = mapa;
    // o canvas acompanha o tamanho na tela (o CSS muda no celular): refaz o fundo quando muda
    const ajusta = () => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const w = Math.round(cv.clientWidth * dpr), h = Math.round(cv.clientHeight * dpr);
      if (!w || !h || (w === mapa.W && h === mapa.H)) return;
      cv.width = mapa.W = w; cv.height = mapa.H = h; mapa.dpr = dpr;
      if (mapa.pontos) this._fundoMapa();
      if (mapa.ultimo) this._desenhaMapa(...mapa.ultimo);
    };
    if (window.ResizeObserver) new ResizeObserver(ajusta).observe(cv);
    addEventListener('resize', ajusta);
    this._ajustaMapa = ajusta;
    this.minimapa = {
      monta: (pontos, linha) => { mapa.pontos = pontos; mapa.linha = linha; ajusta(); if (mapa.W) this._fundoMapa(); },
      desenha: (jogador, rivais) => this._desenhaMapa(jogador, rivais),
    };
  }

  _fundoMapa() {
    const M = this._mapa, P = M.pontos, W = M.W, H = M.H, k = M.dpr;
    if (!P || P.length < 2 || !W) return;
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (const [x, z] of P) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
    const m = 14 * k, esc = Math.min((W - 2 * m) / Math.max(1e-6, x1 - x0), (H - 2 * m) / Math.max(1e-6, z1 - z0));
    const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
    // visto de cima com a câmera atrás da largada: +z para cima, +x para a ESQUERDA da tela
    const tela = (x, z) => [W / 2 - (x - cx) * esc, H / 2 - (z - cz) * esc];
    M.tela = tela;
    const off = document.createElement('canvas');
    off.width = W; off.height = H;
    const g = off.getContext('2d');
    g.lineJoin = g.lineCap = 'round';
    const traco = (cor, larg, zona) => {
      g.strokeStyle = cor; g.lineWidth = larg * k;
      g.beginPath();
      let dentro = false;
      for (let i = 0; i <= P.length; i++) {
        const p = P[i % P.length], ok = zona === undefined || (p[2] || null) === zona;
        const [sx, sy] = tela(p[0], p[1]);
        if (ok && !dentro) { g.moveTo(sx, sy); dentro = true; } else if (ok) g.lineTo(sx, sy); else dentro = false;
      }
      g.stroke();
    };
    // contorno escuro com brilho suave, depois a pista branca e os trechos especiais
    g.save();
    g.shadowColor = 'rgba(8, 8, 28, 0.55)'; g.shadowBlur = 10 * k;
    traco('rgba(14, 16, 36, 0.82)', 16);
    g.restore();
    traco('#ffffff', 9);
    traco('#5fe3ff', 9, 'tunel');
    traco('#d9945a', 9, 'casa');
    // largada/chegada: faixa quadriculada atravessando a pista
    if (M.linha) {
      const [lx, lz] = M.linha;
      let ib = 0, db = Infinity;
      for (let i = 0; i < P.length; i++) { const d = (P[i][0] - lx) ** 2 + (P[i][1] - lz) ** 2; if (d < db) { db = d; ib = i; } }
      const a = P[(ib - 1 + P.length) % P.length], b = P[(ib + 1) % P.length];
      const [ax, ay] = tela(a[0], a[1]), [bx, by] = tela(b[0], b[1]);
      const [sx, sy] = tela(lx, lz);
      g.save();
      g.translate(sx, sy);
      g.rotate(Math.atan2(by - ay, bx - ax));         // eixo x local = sentido da pista
      const q = 3.2 * k, cols = 2, lins = 5;
      g.fillStyle = 'rgba(14, 16, 36, 0.9)';
      g.fillRect(-q - k, -(lins * q) / 2 - k, cols * q + 2 * k, lins * q + 2 * k);
      for (let i = 0; i < cols; i++) for (let j = 0; j < lins; j++) {
        g.fillStyle = (i + j) % 2 ? '#14162a' : '#ffffff';
        g.fillRect(-q + i * q, -(lins * q) / 2 + j * q, q, q);
      }
      g.restore();
    }
    M.fundo = off;
  }

  _desenhaMapa(jogador, rivais) {
    const M = this._mapa;
    M.ultimo = [jogador, rivais];
    if (!M.fundo || !M.tela) return;
    const g = M.g, k = M.dpr;
    g.clearRect(0, 0, M.W, M.H);
    g.drawImage(M.fundo, 0, 0);
    if (rivais) {
      g.lineWidth = 1.5 * k; g.strokeStyle = '#ffffff';
      for (const r of rivais) {
        const [sx, sy] = M.tela(r.x, r.z);
        g.fillStyle = corCss(r.cor);
        g.beginPath(); g.arc(sx, sy, 4 * k, 0, Math.PI * 2); g.fill(); g.stroke();
      }
    }
    if (jogador) {
      const [sx, sy] = M.tela(jogador.x, jogador.z);
      g.save();
      g.translate(sx, sy);
      g.rotate(-(jogador.psi || 0));        // rumo (sin psi, cos psi) em x,z vira seta na tela (+z cima, +x esquerda)
      g.scale(k, k);
      g.shadowColor = 'rgba(168, 85, 247, 0.9)'; g.shadowBlur = 8 * k;
      g.fillStyle = '#8B5CF6'; g.strokeStyle = '#ffffff'; g.lineWidth = 1.8; g.lineJoin = 'round';
      g.beginPath(); g.moveTo(0, -9); g.lineTo(7, 7); g.lineTo(0, 3.5); g.lineTo(-7, 7); g.closePath();
      g.fill(); g.shadowBlur = 0; g.stroke();
      g.restore();
    }
  }
}
