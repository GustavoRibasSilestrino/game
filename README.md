# Monster Caixa — a pista da casa

Carrinho monster truck de papelão numa pista de brinquedo colada nas paredes de uma casa de
tamanho real: ela sobe pela parede, entra por uma janela, atravessa o quarto e sai pela outra.
Tudo modelado no Blender e jogável no navegador, com luz realista e traço preto de desenho.

**Jogar:** https://game-three-omega-54.vercel.app (Vercel) · https://gustavoribassilestrino.github.io/game/ (GitHub Pages)

## Controles

| Tecla | Ação |
|---|---|
| W / S (ou setas) | acelera / freia e dá ré |
| A / D (ou setas) | vira |
| Espaço | freio de mão |
| H | buzina |
| M | liga / desliga a música |
| G | qualidade dos gráficos (ultra → alto → leve) |
| C | troca a câmera (perseguição → de perto → de cima) |
| R | volta para a largada |

O ponteiro do mouse some durante a corrida: é tudo no teclado. No celular aparecem botões na tela.

## A pista

88 peças de encaixe dando a volta completa na casa, encostadas na parede: retas, curvas de
90° e 45°, rampas de salto, pontes e três loops. No lado esquerdo a pista sobe em pé pela parede,
entra pela janela do quarto, cruza o cômodo no alto (em cima de pilares de blocos), sai pela janela
da frente e desce pela parede de volta à largada. Os muros são blocos de montar empilhados e o
carrinho é pequeno: cabem vários lado a lado. Pelo caminho há cones, pilhas de pneus e barreiras
que o carro derruba. Passe pelo pórtico para começar a contar a volta — o melhor tempo fica salvo
no navegador.

O quarto tem cama, estante, armário e um tapete de estradinha com brinquedos; lá dentro a luz
baixa e ficam a lâmpada do lustre (com sombra) e o sol entrando pela janela. O terreno é cercado
de madeira.

`?teste` na URL abre a antiga pista de teste da suspensão. `?q=ultra|alto|leve` força a
qualidade gráfica (sem isso o jogo baixa sozinho se o computador não der conta).

## Como é feito

- `index.html`, `style.css`, `main.js` — o jogo (three.js via CDN, sem build).
- `visual.js` — céu, sol, sombras em cascata, oclusão de ambiente, traço preto de desenho
  (contorno por profundidade e normais), luzes do quarto, brilho, nitidez e o detalhe procedural
  dos materiais.
- `pista.js` — monta o circuito a partir de `assets/pista/circuito.json`, responde altura e
  limites da pista para a física e cuida dos objetos que o carro derruba.
- `som.js` — motor V8 com marchas, freio, batidas, buzina e a trilha de desenho animado (tuba,
  xilofone, kazoo), tudo sintetizado na hora (WebAudio), sem arquivos de áudio.
- `assets/monster_caixa.glb` — o carrinho. `assets/pista/*.glb` — peças, blocos, acessórios e a casa.
- `blender/build_monster_caixa.py` — monta o carrinho no Blender por script.
- `blender/pista/` — scripts que modelam o kit de pista, os blocos, os acessórios, a casa e os
  móveis e brinquedos do quarto (`build_moveis.py`),
  montam o circuito (`build_circuito.py`, onde `ESCALA` define o quanto a pista é menor que
  a casa) e exportam tudo (`build_tudo.py`).

Rodar localmente: `python -m http.server 8123` nesta pasta e abrir http://localhost:8123.
