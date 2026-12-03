# Monster Caixa — o cais da casa no rio

Carrinho monster truck de papelão correndo num cais de madeira em volta de uma casa de palafitas,
no meio de um rio de água cristalina. Tudo modelado no Blender e jogável no navegador, com luz
realista e traço preto de desenho.

**Jogar:** https://game-three-omega-54.vercel.app (Vercel) · https://gustavoribassilestrino.github.io/game/ (GitHub Pages)

## Controles

| Tecla | Ação |
|---|---|
| W / S (ou setas) | acelera / freia e dá ré |
| A / D (ou setas) | vira |
| Shift (segurar) | turbo: liga enquanto segura, desliga ao soltar |
| Espaço | freio de mão |
| H | buzina |
| M | liga / desliga a música |
| G | qualidade dos gráficos (ultra → alto → leve) |
| C | troca a câmera (perseguição → de perto → de cima) |
| R | volta para a largada |

O turbo tem uma carga (a barra embaixo da velocidade): gasta enquanto o Shift está apertado e
enche de novo devagar quando solta. Se gastar tudo, só liga de novo depois de soltar e a barra
encher um pouco. Com ele o teto de velocidade sobe e sai fogo do escapamento.

O ponteiro do mouse some durante a corrida: é tudo no teclado. No celular aparecem botões na tela
(o ⚡ é o turbo).

## A pista

Um cais de 488 unidades de volta, colado na casa: reta comprida pela esquerda (largada), meia-volta
em torno do píer, um S, a curva da direita, o lado de trás em terra firme com dois grampos
fechados, a lombada de trás e a volta. Tem quatro subidas e descidas (lá em cima, em alta, o
carrinho voa um pouco) e trechos sobre o rio, sobre o raso e sobre a margem. Zebras vermelhas e
brancas nas beiradas, postes com corda, lampiões, setas e o pórtico de largada. Pelo caminho há
cones, pneus, barris, caixotes e uma barreira: o carro derruba, e o que cai do cais boia e desce o
rio. Passe pelo pórtico para começar a contar a volta; o melhor tempo fica salvo no navegador.

O rio corre de verdade: a superfície tem ondinhas descendo com a correnteza, reflete o céu e
brilha no sol, e é quase transparente olhando de cima. Lá embaixo a cor vai ficando turquesa
com a profundidade, e a luz que as ondas juntam (cáusticas) dança no fundo. No leito há corais
(galho, cérebro, leque, tubo e mesa), anêmonas, ouriços, estrelas-do-mar, conchas, algas, pedras
com musgo e seixos, e cardumes nadando em roda. Na superfície boiam vitórias-régias, ninfeias,
boias e barris, e folhas descem com a correnteza.

`?teste` na URL abre a antiga pista de teste da suspensão. `?q=ultra|alto|leve` força a
qualidade gráfica (sem isso o jogo baixa sozinho se o computador não der conta; nos níveis mais
leves os corais, as plantas e as árvores aparecem só mais perto).

## Como é feito

- `index.html`, `style.css`, `main.js` — o jogo (three.js via CDN, sem build): física, turbo,
  câmera, painel.
- `visual.js` — céu, sol, sombras em cascata, oclusão de ambiente, traço preto de desenho
  (contorno por profundidade e normais), a água do rio (ondinhas, reflexo, espuma no raso),
  a cor e as cáusticas debaixo d'água, brilho, nitidez e o detalhe procedural dos materiais.
- `pista.js` — monta o circuito a partir de `assets/pista/circuito.json`, responde altura e
  limites da pista para a física, mostra os corais e as plantas só perto da câmera, anima o que
  boia, as folhas e os peixes, e cuida dos objetos que o carro derruba.
- `som.js` — motor V8 com marchas, turbo, freio, batidas, o "tchibum" na água, o barulho do rio,
  buzina e a trilha de desenho animado, tudo sintetizado na hora (WebAudio), sem arquivos de áudio.
- `assets/monster_caixa.glb` — o carrinho. `assets/pista/*.glb` — o cais, o leito do rio e tudo
  o que fica nele, os acessórios e a casa.
- `blender/build_monster_caixa.py` — monta o carrinho no Blender por script.
- `blender/pista/` — scripts do Blender: `contorno_casa.py` desenha o traçado (retas e arcos em
  volta da casa), `build_casa_rio.py` modela a casa de palafitas, `build_rio.py` faz o cais, o
  leito, as margens, os corais, os peixes e o `circuito.json`, e `build_tudo.py` refaz e exporta tudo.

Rodar localmente: `python -m http.server 8123` nesta pasta e abrir http://localhost:8123.
