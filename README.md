# Monster Caixa — o cais da casa no rio

**ToyRacers**: carrinho monster truck de papelão correndo num cais de madeira em volta de uma casa de palafitas,
num laguinho no meio de um campo aberto, com uma fazenda e colinas de lavoura em volta, num final de tarde dourado.
Tudo modelado no Blender e jogável no navegador, com luz realista (sem traço de desenho) e imagem bem nítida.

**Jogar:** https://game-three-omega-54.vercel.app (Vercel) · https://gustavoribassilestrino.github.io/game/ (GitHub Pages)

## O menu

O jogo abre no menu, por cima da cena rodando: **Jogar**, **Configurações**, **Garagem** e **Sair**. Na garagem o
carrinho gira no meio da tela (arraste para girar) e dá para trocar a cor dele (papelão, vermelho, laranja, amarelo,
verde, azul, roxo, rosa, grafite ou branco); a cor fica guardada para a próxima vez. Na pausa, o botão **Menu** volta
para cá.

## A corrida

Oito carrinhos (você e sete rivais: Kai, Lucas, Bruno, Ana, Theo, Bia e Davi), três voltas. Todos largam em grid
atrás da linha; aperte qualquer tecla e vem a contagem 3-2-1-VAI!. Os rivais freiam antes das curvas fechadas,
trocam de faixa para ultrapassar, usam turbo nas retas, voam nos tombos e trombam com você. No fim aparece o
resultado com o tempo de cada um e a sua melhor volta. A trilha sonora toca durante a corrida (`assets/som/trilha.mp3`).

O painel segue a referência: posição e classificação em cima à esquerda, volta e cronômetro em cima à direita,
velocímetro com a marcha embaixo no meio e o minimapa embaixo à esquerda. A engrenagem (ou Esc) abre as
configurações e pausa: gráficos, volume da música e dos efeitos, câmera e recomeçar.

## Controles

| Tecla | Ação |
|---|---|
| W / S (ou setas) | acelera / freia e dá ré |
| A / D (ou setas) | vira |
| Shift (segurar) | turbo: liga enquanto segura, desliga ao soltar |
| Espaço | freio de mão |
| H | buzina |
| G | qualidade dos gráficos (ultra → alto → leve) |
| C | troca a câmera (perseguição → de perto → de cima) |
| R | recomeça a corrida |
| Esc | configurações (pausa) |
| Mouse | olha em volta do carro (3 s sem mexer, a câmera volta para trás dele) · clique trava o ponteiro · rolagem = zoom |

O turbo tem uma carga (a barra embaixo da velocidade): gasta enquanto o Shift está apertado e
enche de novo devagar quando solta. Se gastar tudo, só liga de novo depois de soltar e a barra
encher um pouco. Com ele o teto de velocidade sobe e sai fogo do escapamento.

O ponteiro do mouse some durante a corrida; mexer o mouse gira a câmera em volta do carro. No celular aparecem botões na tela
(o ⚡ é o turbo).

## A pista

Uma volta de 1404 unidades (uns 65 s), bem mais difícil que a primeira:

- a reta da largada pela esquerda da casa e a meia-volta em volta do píer;
- a rampa que sobe no deque, **entra pela porta da frente, atravessa a casa por dentro** (mesa, prateleiras,
  barris, lampiões acesos) e sai pela porta dos fundos, despencando do deque de trás;
- o trecho em terra: subida em curva, o morro grande com tombo, o S lá em cima, o grampo alto, a descida brava,
  a chicane, as costelas, o salto do morro da margem;
- a reta comprida por cima do rio, com a ponte que faz o carro voar;
- o **túnel de vidro no fundo do rio**: a pista mergulha 10 unidades abaixo da água, passa por baixo dos corais e
  dos peixes e sobe de volta.

Rampas de salto no topo do morro, na margem e no alto da ponte: o carro voa alto e cai longe. Dentro do túnel o
som fica abafado (motor, batidas e a música), como debaixo d'água. Meio-fio vermelho e branco corrido dos dois lados (sem vão). Pelo caminho há cones, pneus, barris, caixotes e uma
barreira: **os caixotes quebram em tábuas** e **os pneus saem voando**. Bater forte na beirada joga o carro de volta
(quica, a carroceria chacoalha, voam lascas).

**Grades de madeira:** em cinco trechos da beirada sobre o rio (do lado de fora das curvas) a corda dá lugar a uma
cerca de madeira. Encostar nela não faz nada, mas uma pancada forte de lado arrebenta a cerca: as tábuas voam, o
carro cai no rio (tchibum, gotas e uma onda abrindo na água) e, 2 s depois, volta para o meio da pista um pouco
antes de onde caiu, piscando por um instante (sem bater em ninguém) até ficar firme de novo. O buraco na cerca fica
aberto até recomeçar a corrida. **Pulo torto:** se o carro sai de um tombo indo muito para o lado e passa voando por
cima da beirada, também cai e volta do mesmo jeito; se aterrissa ainda no cais, escorrega de volta para a pista. A gravidade é pesada: no alto dos morros e na subida os pneus seguram
menos e o carro sai de frente nas curvas. O minimapa no canto mostra a pista (o túnel em azul, a casa em marrom),
a chegada e o carro.

Em volta: um campo aberto e limpo, só grama, com plantações em canteiros separados por corredores de grama. O
**trigal** é plantado pé a pé pelo jogo: cartões cruzados com colmo, folhas, espiga de grãos e barbas desenhados em
alta resolução, que dobram com as rajadas de vento (a crista da rajada passa clareando o campo) e acendem contra o
sol baixo. Há também milho, girassóis, repolhos, abóboras de gomos com rama e folhas, e terra arada. No meio do campo
fica a **fazenda**: celeiro vermelho de telhado de ardósia, portas em X, cúpula com galo, alpendre com barris e
fardos de feno, silo de pedra creme, cerca de madeira e lampiões. No horizonte, em volta de tudo, **colinas baixas de
lavoura** (uma colcha de retalhos de trigo, pasto e terra arada, com árvores nas divisas) no lugar da serra.

É **final de tarde**: sol baixo e alaranjado, sombras compridas, céu laranja do lado do sol e rosado do outro, nuvens
acesas por baixo, bruma dourada ao longe e a água mais escura refletindo o céu. O cenário é limpo: sem florzinhas
pela grama, poucos juncos na beira e só algumas vitórias-régias na água.

**Vento e nitro:** acima de meia velocidade (e mais ainda acelerando ou no turbo) passam riscos brancos de vento em
volta do carro. O turbo solta uma labareda de chama viva (azul no miolo, laranja por fora), fagulhas e uma trilha de
fumaça que cresce e some para trás.

**Nitidez:** nos gráficos ultra a cena é desenhada com 1,5× mais pontos do que a tela (1,25× no alto) e encolhida no
fim, com suavização 4× e um realce adaptativo: fios de trigo, cordas e beiradas ficam lisos e definidos.

O cenário fica sempre desenhado (com as sombras) enquanto você está na pista: nada aparece só quando o carro chega
perto. Só os corais e as coisinhas do fundo do rio aparecem mais perto, e as plantações não fazem sombra (ficam
longe da pista e pesariam muito).

Os carrinhos batem de verdade: cada um é uma caixa com o tamanho do carro e, na trombada, eles se empurram
e quicam sem entrar um no outro.

A água corre de verdade: a superfície tem ondinhas descendo com a correnteza, reflete o céu e
brilha no sol, e é quase transparente olhando de cima. Lá embaixo a cor vai ficando turquesa
com a profundidade, e a luz que as ondas juntam (cáusticas) dança no fundo. No leito há corais
(galho, cérebro, leque, tubo e mesa), anêmonas, ouriços, estrelas-do-mar, conchas, algas, pedras
com musgo e seixos, e cardumes nadando em roda. Na superfície boiam vitórias-régias, ninfeias,
boias e barris, e folhas descem com a correnteza.

`?teste` na URL abre a antiga pista de teste da suspensão. `?q=ultra|alto|leve` força a
qualidade gráfica (sem isso o jogo baixa sozinho se o computador não der conta; nos níveis mais
leves os corais e as plantas do fundo do rio aparecem só mais perto).

## Como é feito

- `index.html`, `style.css`, `main.js` — o jogo (three.js via CDN, sem build): física, turbo,
  câmera, a corrida, a queda no rio e a volta piscando. `menu.js` — o menu inicial e a garagem. `hud.js` — o
  painel. `corrida.js` — os rivais.
- `campo.js` — o trigal (textura dos pés de trigo desenhada na hora, cartões instanciados, vento).
  `efeitos.js` — os riscos de vento e as partículas do nitro.
- `visual.js` — céu de fim de tarde, sol, sombras em cascata, oclusão de ambiente, superamostragem,
  a água do rio (ondinhas, reflexo, espuma no raso),
  a cor e as cáusticas debaixo d'água, brilho, nitidez e o detalhe procedural dos materiais.
- `pista.js` — monta o circuito a partir de `assets/pista/circuito.json`, responde altura e
  limites da pista para a física, mostra os corais e as plantas só perto da câmera, anima o que
  boia, as folhas e os peixes, cuida dos objetos que o carro derruba, das grades de madeira que quebram e do
  respingo na água.
- `som.js` — som de carrinho de brinquedo (rodinha de plástico rolando no chão e o zunido do motorzinho de fricção), turbo, freio, batidas (caixote quebrando, pneu, pancada na beirada), o
  "tchibum" na água, o rio, buzina e o eco dentro da casa e do túnel, tudo sintetizado na hora (WebAudio), sem
  arquivos de áudio. Sem música de fundo.
- `assets/monster_caixa.glb` — o carrinho. `assets/monster_caixa_rival.glb` — o mesmo carrinho com rodas mais leves, para os adversários. `assets/pista/*.glb` — o cais, o leito do rio e tudo
  o que fica nele, os acessórios e a casa.
- `blender/build_monster_caixa.py` — monta o carrinho no Blender por script (`-- dirigir leve` faz a versão leve dos adversários).
- `blender/pista/` — scripts do Blender: `contorno_casa.py` desenha o traçado (retas e arcos: pela
  casa, pela margem, pela frente e pelo túnel; `mapa_pista.py` desenha o mapa visto de cima para conferir), `build_casa_rio.py` modela a casa de palafitas, `build_rio.py` faz o cais, o
  leito, as margens, os corais, os peixes, os trechos de grade e o `circuito.json`, `build_fazenda.py` faz o
  celeiro, o silo, as plantações, a cerca e as colinas em volta, `build_natureza.py` as copas redondas (metaballs) e as
  moitas, e `build_tudo.py` refaz e exporta tudo.

Rodar localmente: `python -m http.server 8123` nesta pasta e abrir http://localhost:8123.
