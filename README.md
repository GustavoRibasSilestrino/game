# Monster Caixa — a pista da casa

Carrinho monster truck de papelão numa pista de brinquedo montada em volta de uma casa de
tamanho real. Tudo modelado no Blender e jogável no navegador.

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
| C | troca a câmera (todas seguem o carro) |
| R | volta para a largada |
| Arrastar / rolagem | gira a câmera / zoom |

No celular aparecem botões na tela.

## A pista

74 peças de encaixe dando a volta completa na casa: retas, curvas de 90° e 45°, chicanes,
rampas de salto, pontes e três loops. Os muros são blocos de montar empilhados. Pelo caminho
há cones, pilhas de pneus e barreiras que o carro derruba. Passe pelo pórtico para começar a
contar a volta — o melhor tempo fica salvo no navegador.

`?teste` na URL abre a antiga pista de teste da suspensão. `?q=ultra|alto|leve` força a
qualidade gráfica (sem isso o jogo baixa sozinho se o computador não der conta).

## Como é feito

- `index.html`, `style.css`, `main.js` — o jogo (three.js via CDN, sem build).
- `visual.js` — céu, sol, sombras em cascata, oclusão de ambiente, brilho, nitidez e o
  detalhe procedural dos materiais.
- `pista.js` — monta o circuito a partir de `assets/pista/circuito.json`, responde altura e
  limites da pista para a física e cuida dos objetos que o carro derruba.
- `som.js` — motor, freio, batidas, buzina e a trilha sonora, tudo sintetizado na hora
  (WebAudio), sem arquivos de áudio.
- `assets/monster_caixa.glb` — o carrinho. `assets/pista/*.glb` — peças, blocos, acessórios e a casa.
- `blender/build_monster_caixa.py` — monta o carrinho no Blender por script.
- `blender/pista/` — scripts que modelam o kit de pista, os blocos, os acessórios e a casa,
  montam o circuito (`build_circuito.py`, onde `ESCALA` define o quanto a pista é menor que
  a casa) e exportam tudo (`build_tudo.py`).

Rodar localmente: `python -m http.server 8123` nesta pasta e abrir http://localhost:8123.
