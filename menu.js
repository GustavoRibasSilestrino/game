// menu.js — a tela inicial do ToyRacers (por cima da cena 3D, que fica rodando atrás):
// logo, Jogar / Configurações / Garagem / Sair, a garagem (cor do carrinho) e a tela de saída.
// O main.js decide o que cada botão faz; aqui só se monta e mostra o DOM.

const ICONE = {
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 3.8v16.4L20 12z" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  engrenagem: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path fill-rule="evenodd" d="M10.3 1.8h3.4l.55 2.6a8.2 8.2 0 0 1 2 1.15l2.5-.85 1.7 2.95-1.98 1.75a8.3 8.3 0 0 1 0 2.3l1.98 1.75-1.7 2.95-2.5-.85a8.2 8.2 0 0 1-2 1.15l-.55 2.6h-3.4l-.55-2.6a8.2 8.2 0 0 1-2-1.15l-2.5.85-1.7-2.95 1.98-1.75a8.3 8.3 0 0 1 0-2.3L3.05 7.65l1.7-2.95 2.5.85a8.2 8.2 0 0 1 2-1.15zM12 8.4a3.6 3.6 0 1 0 0 7.2 3.6 3.6 0 0 0 0-7.2z"/></svg>',
  garagem: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M2 10.5 12 3l10 7.5"/><path d="M4.5 9v12h15V9"/><path d="M7.5 21v-8.5h9V21"/><path d="M7.5 15.5h9M7.5 18.3h9"/></svg>',
  sair: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round"><path d="M12 2.8v8.4"/><path d="M6.4 6.2a8 8 0 1 0 11.2 0"/></svg>',
  voltar: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>',
  gira: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12a8 4 0 0 0 14.5 2.3"/><path d="M20 12a8 4 0 0 0-14.5-2.3"/><path d="M17 16.8l1.6-2.5-2.9-.6M7 7.2 5.4 9.7l2.9.6"/></svg>',
};

/** as cores da garagem: null = o papelão do jeito que veio */
export const CORES_CARRO = [
  ['Papelão', null, '#c98a3c'], ['Vermelho', 0xff4d4d], ['Laranja', 0xff8a2b], ['Amarelo', 0xffd23f],
  ['Verde', 0x3ccf6e], ['Azul', 0x3d8bff], ['Roxo', 0x9b6bff], ['Rosa', 0xff7eb6], ['Grafite', 0x3a3b48], ['Branco', 0xf4f1ea],
];

const el = (tag, cls, html) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html;
  return e;
};
const botao = (cls, html, aoClicar) => {
  const b = el('button', cls, html);
  b.type = 'button';
  b.addEventListener('click', aoClicar);
  return b;
};

/** o "ToyRacers" com o risco embaixo terminando na bandeira quadriculada */
function logo() {
  const h = el('h1', 'menu-logo');
  let xadrez = '';
  for (let c = 0; c < 7; c++) for (let l = 0; l < 2; l++) {
    if ((c + l) % 2) continue;
    const x = 418 + c * 21 - l * 5, y = 30 + l * 17 - c * 4.2;
    xadrez += `<path d="M${x} ${y}h19l-5 17h-19z" opacity="${(1 - c * 0.09).toFixed(2)}"/>`;
  }
  h.innerHTML = `<span class="menu-logo-txt">ToyRacers</span>
    <svg class="menu-logo-risco" viewBox="0 0 600 110" aria-hidden="true">
      <path d="M22 86C140 112 300 104 430 54C300 92 150 100 22 86z"/>
      <g>${xadrez}</g>
    </svg>`;
  h.setAttribute('aria-label', 'ToyRacers');
  return h;
}

export class Menu {
  /**
   * aoJogar(), aoConfig(), aoGaragem(abrir), aoCor(cor), aoGirar(dx), aoSair(), aoVoltar()
   * corAtual = índice em CORES_CARRO
   */
  constructor({ aoJogar, aoConfig, aoGaragem, aoCor, aoGirar, aoSair, aoVoltar, corAtual = 0 }) {
    const raiz = el('div', 'menu');
    raiz.id = 'menu';
    raiz.hidden = true;
    this.raiz = raiz;
    this.tela = null;

    // ---- início
    const inicio = el('section', 'menu-inicio');
    const nav = el('nav', 'menu-botoes');
    nav.setAttribute('aria-label', 'Menu principal');
    this.$jogar = botao('menu-btn menu-jogar', `${ICONE.play}<span>Jogar</span>`, aoJogar);
    nav.append(
      this.$jogar,
      botao('menu-btn', `${ICONE.engrenagem}<span>Configurações</span>`, aoConfig),
      botao('menu-btn', `${ICONE.garagem}<span>Garagem</span>`, () => aoGaragem(true)),
      botao('menu-btn', `${ICONE.sair}<span>Sair</span>`, aoSair),
    );
    inicio.append(logo(), nav);

    // ---- garagem: o carro gira no meio da tela, as cores ficam embaixo
    const gar = el('section', 'menu-garagem');
    gar.setAttribute('aria-labelledby', 'menu-gar-titulo');
    const topo = el('header', 'menu-gar-topo');
    topo.append(
      botao('menu-btn-redondo', ICONE.voltar, () => aoGaragem(false)),
      el('h2', '', 'Garagem'),
    );
    topo.querySelector('button').setAttribute('aria-label', 'Voltar ao menu');
    topo.querySelector('h2').id = 'menu-gar-titulo';
    const painel = el('div', 'menu-gar-painel');
    const nome = el('p', 'menu-gar-nome');
    const cores = el('div', 'menu-cores');
    cores.setAttribute('role', 'radiogroup');
    cores.setAttribute('aria-label', 'Cor do carrinho');
    this.$cores = CORES_CARRO.map(([n, cor, mostra], i) => {
      const b = botao('menu-cor', '', () => { this.marcaCor(i); aoCor(i); });
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-label', n);
      b.title = n;
      b.style.setProperty('--cor', mostra || '#' + cor.toString(16).padStart(6, '0'));
      cores.appendChild(b);
      return b;
    });
    this.$nomeCor = nome;
    painel.append(el('p', 'menu-gar-dica', `${ICONE.gira}<span>Arraste para girar o carrinho</span>`), nome, cores,
      botao('menu-btn menu-jogar menu-gar-ok', `${ICONE.play}<span>Correr com este</span>`, () => { aoGaragem(false); aoJogar(); }));
    gar.append(topo, painel);

    // ---- saída
    const tchau = el('section', 'menu-tchau');
    tchau.append(el('h2', '', 'Até a próxima!'), el('p', '', 'Pode fechar esta aba quando quiser.'),
      botao('menu-btn menu-jogar', `${ICONE.voltar}<span>Voltar ao menu</span>`, aoVoltar));

    raiz.append(el('div', 'menu-vinheta'), inicio, gar, tchau);
    this.$telas = { menu: inicio, garagem: gar, tchau };
    document.body.appendChild(raiz);

    // girar o carro na garagem arrastando (mouse ou dedo)
    let puxa = null;
    raiz.addEventListener('pointerdown', (e) => {
      if (this.tela !== 'garagem' || e.target.closest('button')) return;
      puxa = e.clientX;
      raiz.setPointerCapture(e.pointerId);
    });
    raiz.addEventListener('pointermove', (e) => {
      if (puxa === null) return;
      aoGirar(e.clientX - puxa);
      puxa = e.clientX;
    });
    const solta = () => { puxa = null; };
    raiz.addEventListener('pointerup', solta);
    raiz.addEventListener('pointercancel', solta);
    raiz.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || this.tela === 'menu') return;
      e.stopPropagation();
      if (this.tela === 'garagem') aoGaragem(false); else aoVoltar();
    });

    this.marcaCor(corAtual);
  }

  marcaCor(i) {
    this.$cores.forEach((b, k) => b.setAttribute('aria-checked', String(k === i)));
    this.$nomeCor.textContent = CORES_CARRO[i][0];
  }

  /** 'menu' | 'garagem' | 'tchau' | null (some) */
  mostra(tela) {
    this.tela = tela;
    this.raiz.hidden = !tela;
    this.raiz.dataset.tela = tela || '';
    for (const [k, s] of Object.entries(this.$telas)) s.hidden = k !== tela;
    if (!tela) return;
    const foco = tela === 'menu' ? this.$jogar : this.$telas[tela].querySelector('[aria-checked="true"], .menu-jogar, button');
    requestAnimationFrame(() => foco && foco.focus({ preventScroll: true }));
  }
}
