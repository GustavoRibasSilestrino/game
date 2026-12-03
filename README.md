# Monster Caixa — pista de teste

Carrinho monster truck de papelão, modelado no Blender e jogável no navegador.

**Jogar:** https://game-three-omega-54.vercel.app (Vercel) · https://gustavoribassilestrino.github.io/game/ (GitHub Pages)

## Controles

| Tecla | Ação |
|---|---|
| W / S (ou setas) | acelera / freia e dá ré |
| A / D (ou setas) | vira |
| Espaço | freio de mão |
| C | troca a câmera (todas seguem o carro) |
| R | volta para a largada |
| Arrastar / rolagem | gira a câmera / zoom |

No celular aparecem botões na tela.

## A pista

Largada plana, lombadas inteiras, lombadas alternadas (torcem a suspensão), costela de vaca,
rampa, morro e um trecho de terreno irregular. O painel "Suspensão" mostra a compressão de cada mola.

## Como é feito

- `index.html`, `style.css`, `main.js` — o jogo (three.js via CDN, sem build).
- `assets/monster_caixa.glb` — o carrinho exportado do Blender.
- `blender/build_monster_caixa.py` — monta o carrinho inteiro no Blender por script
  (`blender -b --python build_monster_caixa.py`, ou `-- dirigir` para a versão de pista plana).
- `blender/tools/export_glb.py` — exporta o `.glb` usado pelo jogo.

Rodar localmente: `python -m http.server 8123` nesta pasta e abrir http://localhost:8123.
