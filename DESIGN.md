---
name: GR7 Presence
description: Janela de bandeja para Windows que mostra e controla o que o perfil do Discord exibe do Guitar Rig 7, na direção "Palco".
colors:
  bg: "#0B0C10"
  rail: "#0F1117"
  rail-line: "#1B1E29"
  rail-on: "#1B1E2A"
  stage: "#11131A"
  panel: "#13151C"
  panel-line: "#1E2130"
  field: "#151821"
  field-line: "#262A37"
  selected: "#272B38"
  track: "#232734"
  bar: "#2B3040"
  grid: "#1A1D27"
  scroll-thumb: "#2A2F3D"
  switch-off: "#2A2F3D"
  btn: "#26282E"
  btn-line: "#2F3137"
  text: "#F3F1EC"
  text-soft: "#C9C4BB"
  text-lead: "#D2CCC2"
  muted: "#9EA3B0"
  faint: "#7A8094"
  icon-off: "#8C92A4"
  dim: "#5A6177"
  glow: "#FFF5EA"
  on-accent: "#1A0E08"
  on-accent-off: "#3A2E26"
  pill: "#1F2128"
  pill-line: "#26282F"
  pill-text: "#E7E3DB"
  btn-stage: "#24262C"
  btn-stage-line: "#2C2E34"
  empty-line: "#2E3342"
  sheet-line: "#343A4B"
  badge-off: "#1C1F29"
  badge-icon: "#2A1206"
  ok-bg: "#122923"
  warn-bg: "#2A2416"
  selection: "#4A3A22"
  title-text: "#B9BDC8"
  amber: "#FFB347"
  orange: "#FF5A36"
  red: "#E0141C"
  green: "#3DDC97"
  bad: "#FF8A6A"
  focus-ring: "#3E3124"
  cal-1: "#4A2620"
  cal-2: "#8F3A22"
  cal-3: "#E0602B"
  card: "#1E2027"
  card-line: "#2B2D34"
  card-muted: "#B5BAC1"
  card-button: "#3A3D46"
  medal-bronze: "#B8693F"
  medal-silver: "#A2ABBA"
  medal-gold: "#F29B26"
  medal-platinum: "#4EA8D1"
  medal-diamond: "#8B6EFF"
  medal-secret: "#FF9466"
typography:
  display-xl:
    fontFamily: "Archivo, Segoe UI Variable, Segoe UI"
    fontSize: "46px"
    fontWeight: 800
    lineHeight: 0.98
    fontVariation: "'wght' 800, 'wdth' 125"
  display-lg:
    fontFamily: "Archivo, Segoe UI Variable, Segoe UI"
    fontSize: "38px"
    fontWeight: 800
    lineHeight: 0.98
    fontVariation: "'wght' 800, 'wdth' 125"
  headline:
    fontFamily: "Archivo, Segoe UI Variable, Segoe UI"
    fontSize: "30px"
    fontWeight: 800
    lineHeight: 1
    fontVariation: "'wght' 800, 'wdth' 125"
  stat:
    fontFamily: "Archivo, Segoe UI Variable, Segoe UI"
    fontSize: "34px"
    fontWeight: 800
    lineHeight: 1
    fontVariation: "'wght' 800, 'wdth' 118"
  stat-sm:
    fontFamily: "Archivo, Segoe UI Variable, Segoe UI"
    fontSize: "24px"
    fontWeight: 800
    lineHeight: 1.05
    fontVariation: "'wght' 800, 'wdth' 118"
  title:
    fontFamily: "Archivo, Segoe UI Variable, Segoe UI"
    fontSize: "15px"
    fontWeight: 700
    lineHeight: 1.2
    fontVariation: "'wght' 700, 'wdth' 112"
  body-lead:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "13.5px"
    fontWeight: 400
    lineHeight: 1.3
  body-sm:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "13.5px"
    fontWeight: 600
    lineHeight: 1.3
  button:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "13px"
    fontWeight: 600
    lineHeight: 1.3
  button-primary:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "13.5px"
    fontWeight: 700
    lineHeight: 1.3
  caption:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.3
  micro:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "11px"
    fontWeight: 400
    lineHeight: 1.3
  rail-label:
    fontFamily: "Segoe UI Variable Text, Segoe UI"
    fontSize: "10.5px"
    fontWeight: 600
    lineHeight: 1
rounded:
  stage: "18px"
  panel: "16px"
  badge: "15px"
  rail-item: "12px"
  primary: "11px"
  control: "10px"
  card: "8px"
  menu-item: "6px"
  bar: "5px"
  cell: "3px"
  pill: "9999px"
spacing:
  pill-gap: "6px"
  gap: "14px"
  panel-top: "19px"
  page-top: "20px"
  panel-x: "21px"
  page-x: "24px"
  stage: "28px"
  control-h: "34px"
  primary-h: "38px"
  rail: "78px"
components:
  stage:
    backgroundColor: "{colors.stage}"
    rounded: "{rounded.stage}"
    padding: "28px"
  panel:
    backgroundColor: "{colors.panel}"
    rounded: "{rounded.panel}"
    padding: "19px 21px"
  button-primary:
    backgroundColor: "{colors.amber}"
    textColor: "{colors.on-accent}"
    typography: "{typography.button-primary}"
    rounded: "{rounded.primary}"
    height: "38px"
  button-secondary:
    backgroundColor: "{colors.btn}"
    textColor: "{colors.text}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "0 14px"
    height: "34px"
  input:
    backgroundColor: "{colors.field}"
    textColor: "{colors.text}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "0 12px"
    height: "34px"
  segmented-item-selected:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.text}"
    rounded: "{rounded.card}"
  segmented-item:
    backgroundColor: "{colors.field}"
    textColor: "{colors.muted}"
    rounded: "{rounded.card}"
  rail-item-active:
    backgroundColor: "{colors.rail-on}"
    textColor: "{colors.text}"
    typography: "{typography.rail-label}"
    rounded: "{rounded.rail-item}"
    width: "64px"
  rail-item-hover:
    backgroundColor: "{colors.field}"
    textColor: "{colors.icon-off}"
    rounded: "{rounded.rail-item}"
  chain-pill:
    textColor: "{colors.text-soft}"
    rounded: "{rounded.pill}"
    padding: "6px 12px"
  chain-pill-amp:
    backgroundColor: "{colors.red}"
    textColor: "#FFFFFF"
    rounded: "{rounded.pill}"
    padding: "6px 12px"
  switch-off:
    backgroundColor: "{colors.switch-off}"
    rounded: "{rounded.primary}"
    width: "38px"
    height: "22px"
  discord-card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.card-muted}"
    rounded: "{rounded.card}"
    padding: "12px"
---

# Design System: GR7 Presence

## Overview

**Creative North Star: "Palco"**

O que está ao vivo recebe a luz; o resto fica na penumbra. A janela é um palco azul-quase-preto em
camadas, com uma luz quente que desce de cima (âmbar para laranja) só sobre o que importa agora: o
preset que está no perfil, a barra de hoje no gráfico, a ação principal. Fica ao lado do Guitar Rig e
do Discord, os dois escuros, e precisa conviver com eles sem se confundir com nenhum.

A densidade é de ferramenta, não de site: uma janela de 960 × 730 (mínimo 860 × 560) com trilho de
78 px à esquerda e páginas que rolam. Os títulos e os números grandes são da Archivo larga e pesada; o
resto é Segoe UI, discreto, no tamanho de leitura do Windows. Não há painéis iguais lado a lado
competindo: um palco iluminado no topo e painéis apagados embaixo.

Tudo é desenhado pelo Pillow em pixels lógicos e multiplicado pela escala do Windows (`Painter`); o
Tkinter só mostra a imagem num Canvas. Os tokens moram num lugar só: `gr7_presence/ui_kit.py`.

**Key Characteristics:**
- Palco escuro em camadas (fundo, trilho, palco, painel, campo), sem bordas fortes.
- Luz radial quente só no palco de cada página; degradê âmbar → laranja só no que está "aceso".
- Archivo 800 larga nos títulos e números; Segoe UI nos textos e controles.
- Vermelho da marca só no amplificador da cadeia e no ícone do pedal.
- Quase sem movimento: a imagem é trocada inteira; o Painel se redesenha a cada 1 s. Só a anotação de uma música desliza.

## Colors

Escuros frios em camadas, uma luz quente e um vermelho de marca guardado para um único papel.

### Primary
- **Âmbar de Palco** (amber): começo de todo degradê aceso (chave ligada, deslizante, barra da meta,
  barra de hoje, botão principal, conquista ganha); ícone da página atual no trilho; item marcado nas
  listas; o contorno do foco do teclado e do campo com foco.
- **Laranja de Ribalta** (orange): fim do degradê aceso; o ponto de "versão nova" no trilho; o ponto de
  "Discord desconectado"; a borda do campo com valor inválido.

### Secondary
- **Vermelho do Pedal** (red): só a pílula do amplificador na cadeia do rack (texto branco, 4,9:1). É a
  cor do ícone do programa (`tools/icone_pedal.py`); não vira cor de botão, de erro nem de destaque.
- **Verde Conectado** (green): pontos de estado "ligado" (Discord, Guitar Rig, leitura da tela), o
  status de membro na prévia e a sessão ao vivo nas Estatísticas.

### Tertiary
- **Brasa** (bad): texto de erro em palavras simples (link inválido, falha ao baixar). Não é vermelho
  de alarme; é um laranja claro que se lê sobre o painel (7,9:1).
- **Rampa do calendário** (grid, cal-1, cal-2, cal-3, amber): os cinco tons do calendário dos dias
  tocados, de nada tocado até mais de 75 minutos (`CAL_RAMP`).
- **Medalhas** (`MEDAL_*` no `ui_kit`, aprovadas nos exemplos das conquistas): cada nível é um degradê
  de cima para baixo com o ícone escuro. Bronze #F3B48C → #B8693F, Prata #F4F6FA → #A2ABBA, Ouro
  #FFD978 → #F29B26, Platina #CFF5FF → #4EA8D1 e Diamante #EADFFF → #8B6EFF. A única usa o degradê aceso
  (âmbar → laranja) e a secreta vai do brasa #FF9466 ao vermelho. A cor do pé também pinta o pontinho
  do nível e a barra fina de quem está indo para aquele nível.

### Neutral
- **Fundo do Palco** (bg): a janela, a barra de título (Windows 11) e o espaço entre painéis.
- **Trilho** (rail) com a linha **rail-line** à direita; **rail-on** é o item escolhido.
- **Palco** (stage): o painel iluminado do topo de cada página.
- **Painel** (panel) com contorno **panel-line**: os blocos de conteúdo; panel-line também separa as
  linhas dentro deles.
- **Campo** (field) com contorno **field-line**: campos de texto, de escolha, segmentado, lista de
  opções; field também é o hover dos itens do trilho.
- **selected**: segmento escolhido e item com o mouse na lista de opções.
- **track** / **bar** / **grid** / **scroll-thumb** / **switch-off**: trilhos de progresso, barras do
  gráfico fora de hoje, grade do gráfico, barra de rolagem e indicadores de cartão apagados, chave
  desligada.
- **btn** / **btn-line**: o botão secundário (branco a 8 % sobre o painel).
- **Texto** (text, 16:1 no painel), **text-lead** (o parágrafo sob o título do palco), **text-soft**
  (fatos e itens de lista), **muted** (dicas e explicações, 7,2:1), **faint** (eixos, contadores,
  texto de exemplo nos campos; 4,6:1 no painel, o mínimo do sistema para texto), **icon-off** (ícones e
  rótulos do trilho fora da página atual).
- **dim**: só ícones de conquista ainda não ganha e pontos de "fechado/esperando". Nunca texto.
- **Brilho** (glow): os nomes enormes do palco e os números de destaque; um branco quente, não puro.
- **on-accent**: texto sobre o degradê do botão principal (10,6:1 no âmbar, 6,1:1 no laranja);
  **on-accent-off**, o mesmo texto com o botão desabilitado.
- **pill** / **pill-line** / **pill-text**: as pílulas da cadeia sobre o palco. **btn-stage** /
  **btn-stage-line**: o botão secundário sobre o palco ou a página (Pausar, Mais tarde).
- **sheet-line**: o contorno do painel da anotação e do botão dela aberto.
- **empty-line**: o tracejado do cartão vazio. **badge-off** / **badge-icon**: a conquista ainda não
  ganha e o ícone escuro sobre a ganha. **ok-bg** / **warn-bg**: o fundo dos sinais da primeira
  abertura. **selection**: texto selecionado nos campos. **title-text**: o título na barra de título.
- **card**, **card-line**, **card-muted**, **card-button**: só a reprodução do cartão do Discord. São
  as cores do Discord, não do Palco; não use fora da prévia.

### Named Rules
**The One Light Rule.** Uma luz por página, sempre sobre o palco, sempre de cima. Painéis comuns não
recebem luz nem degradê no fundo.

**The Red Pedal Rule.** O vermelho (#E0141C) é o pedal e o amplificador. Erro usa Brasa; ação usa o
degradê âmbar → laranja. A única outra peça com vermelho é o pé do degradê da medalha secreta,
aprovada assim nos exemplos.

**The Lit Means Live Rule.** O degradê âmbar → laranja marca o que está aceso agora (ligado, hoje,
progresso, ação principal). Se não está ao vivo nem é a ação principal, é cinza.

## Typography

**Display Font:** Archivo, fonte variável com eixos [peso, largura], em `assets/fonts/Archivo.ttf`
(com Segoe UI se não carregar)
**Body Font:** Segoe UI Variable Text no Windows 11 (eixos [peso, tamanho óptico]); Segoe UI comum no
Windows 10 (`segoeui`, `seguisb` a partir de 600, `segoeuib` a partir de 700)

**Character:** A Archivo larga e pesada dá voz de cartaz de show aos nomes e números; a Segoe UI deixa o
resto com cara de programa do Windows, legível e calmo.

### Hierarchy
- **Display XL** (Archivo 800, largura 125, 46 px, linha 0,98, cor glow): o nome do preset no palco do
  Painel e a versão na página de Atualização. Quebra equilibrada em até duas linhas (`balanced`).
- **Display LG** (Archivo 800, largura 125, 38 px): o palco sem Guitar Rig aberto e o título da
  primeira abertura.
- **Headline** (Archivo 800, largura 125, 30 px, cor text): título das páginas Estatísticas e Ajustes.
- **Stat** (Archivo 800, largura 118, 34 px) e **Stat SM** (24 px, cor glow): minutos de hoje na meta;
  números ao lado do gráfico, com os tempos em horas e minutos ("7 h 34 min", "87 h 46 min").
- **Title** (Archivo 700, largura 112, 15 px, linha 1,2): título de cada painel ("Meta de hoje",
  "Conexões", "Prática").
- **Body Lead** (14 px, linha 1,5, text-lead): o parágrafo sob o título do palco.
- **Body** (13,5 px, linha 1,3): valores de campos e linhas de conexão. **Label** (13,5 px, 600): nome
  de cada opção dos Ajustes.
- **Body SM** (13 px, linha 1,4 a 1,45, muted): dicas, notas e explicações.
- **Button** (13 px, 600) e **Button Primary** (13,5 px, 700, on-accent).
- **Caption** (12 a 12,5 px) e **Micro** (10,5 a 11,5 px, faint ou icon-off): eixos do gráfico,
  contadores, rótulos do trilho. Nada abaixo de 10,5 px.

### Named Rules
**The Integer Pixel Rule.** O tamanho da fonte é arredondado para um inteiro depois de multiplicado pela
escala (`font()`): em tamanho pequeno o hinting arredonda cada letra, e um tamanho quebrado só muda as
quebras de linha. Atenção: o Python arredonda o ,5 para o par, então em 100 % 10,5 vira 10, 12,5 vira
12 e 13,5 vira 14. Confira a quebra em 1×, 1,25×, 1,5× e 2×.

**The Two Voices Rule.** Archivo só em títulos e números grandes; nenhum texto corrido, botão ou rótulo
em Archivo. Sem caixa-alta, sem espaçamento entre letras, sem rótulo pequeno acima do título. Exceções
aprovadas nos exemplos: "META 30 MIN" no gráfico e os rótulos "NÍVEL DE MÚSICO" e "MAIS RECENTE" no
palco das Conquistas (Segoe UI 11,5/600, muted).

## Layout

Janela de 960 × 730 px lógicos (mínimo 860 × 560); a primeira abertura tem área interna de 720 × 568,
sem trilho. O trilho tem 78 px, com o ícone do pedal (34 px) no topo, uma entrada por página (64 px de
largura, ícone de 20 px sobre rótulo, 6 px entre elas) e a versão nova presa embaixo.

A altura é a de uma página cheia do Repertório (2 x 2, com os botões de página em cima e um recado curto no palco): o que couber
nela não rola. Os exemplos aprovados antes da 1.7.0 têm 640 de altura; a largura é a mesma. Numa tela menor que isso, a janela
abre com o espaço que há acima da barra de tarefas (`open_geometry`).

As páginas têm margem de 24 px dos lados, 20 px em cima e 20 a 24 px embaixo, e 14 px entre blocos. O
palco tem 28 px de respiro interno; os painéis, 21 px dos lados e 19 px em cima, com o título seguido
de 30 px até o conteúdo. Linhas de opção são separadas por uma linha panel-line, não por caixas.

Os Ajustes têm um painel fixo de 320 px à direita (a prévia do perfil, 276 px de largura). O Painel
divide o palco entre o nome (esquerda) e o cartão de 290 px (direita), e embaixo dois painéis de mesma
largura. Controles têm 34 px de altura; o botão principal, 38. A página rola com a roda (60 px por
passo) e mostra uma barra de rolagem de 4 px só quando não cabe.

Toda medida é lógica: desenhe com o `Painter`, nunca em pixels de tela.

Os exemplos têm 960 px, mas a pessoa pode alargar a janela: o que tem tamanho fixo deixa um vazio.
Painéis, campos e barras crescem com a largura. O calendário mantém o quadradinho perto de 13 px e
mostra mais semanas (16 no mínimo) até encostar na borda (`calendar_grid`). Nas listas de presets e
amplificadores, o nome fica com a coluna do exemplo (200 px, ou o que um nome comprido precisar) e a
barra fica com o resto. No gráfico, a barra tem 22 px até a largura do gráfico da janela padrão (534
px); num gráfico mais largo, engorda na mesma proporção, até 44 px em tela cheia, sem passar de 62 % do
espaço de cada dia.

Nas Estatísticas, com o repertório ligado, "Músicas mais tocadas" e "Amplificadores" dividem uma linha, e "Sessões
recentes" ocupa a de baixo inteira. Desligado, "Amplificadores" e "Sessões recentes" dividem a última linha.

Entre "Dias tocados" e essas listas, "Horários em que você toca" e "Faz tempo que você não toca" dividem uma linha. A Retrospectiva toma a
página inteira, com "Voltar" no alto: o palco e, embaixo, "O som de" e "Conquistas de" lado a lado.

No Repertório, os cartões das músicas ficam lado a lado: quantos couberem com 350 px ou mais, e nunca menos de 2 (dois de 860 a
1120 px de janela, quatro em 1920). O quadro de uma música aberta usa a largura toda e entra no começo da linha em que estava o cartão
dela, para não deixar um buraco no meio.
Eles vêm em páginas de duas fileiras (4 cartões na janela normal, 8 em 1920). A última página guarda a altura das outras. Com uma página
só, não há botões. A página de uma música aberta ou que acabou de entrar é a que aparece; o filtro e a volta à aba começam da primeira.

Na página Conquistas, os grupos ficam em linhas de 5 medalhas, sem quebrar um grupo; grupos pequenos
dividem a linha (Meta com Horários). Em cada linha, a medalha tem a mesma largura em todos os painéis.
Numa janela larga (tela cheia), cabem 10 por linha, dois grupos lado a lado, e a linha do tempo ocupa a
sobra da última linha (300 px ou mais); senão, ela fica embaixo, com as 8 mais recentes.

O Painel é a exceção (opção B, escolhida pelo dono do projeto): ele tem pouco conteúdo e, esticado,
abria um buraco entre o nome e o cartão. Numa janela maior que a padrão, ele é o desenho da janela
padrão (882 px de página) ampliado por igual até ocupar a largura ou a altura visível, o que vier
primeiro, e fica no meio da largura; a lista do Pausar cresce junto. Em tela cheia de 1920 × 1080, a
ampliação fica perto de 1,8×. Na janela padrão, numa menor ou numa mais baixa que o conteúdo, é o
desenho de sempre. As outras páginas não ampliam.

Os painéis embaixo do palco são uma lista (`DashboardPage._panels`), dois por linha na janela padrão;
painel novo entra nessa lista. Se o Painel ganhar painéis, na janela padrão a página rola, como as
outras. Em tela cheia, eles vão para colunas a mais (cada painel com 400 px ou mais) para tudo caber
numa tela só, e o `_fit` fica com o arranjo que deixa tudo maior. As letras nunca ficam menores que na
janela padrão: se nem assim cabe, a página rola.

## Elevation & Depth

A profundidade vem de camadas de tom (bg → rail → stage → panel → field → selected), não de sombra. Os
painéis são planos com contorno de 1 px um tom acima. A luz é uma elipse radial (`radial_light`) presa
ao palco, com centro acima da borda superior: âmbar a ~0,30–0,36 de opacidade passando a laranja a
~0,12–0,15 e sumindo em ~72 %. Com o Guitar Rig fechado, a luz do Painel vira um cinza-azulado a 0,12.

### Shadow Vocabulary
- **Cartão flutuante** (preto a 75 %, deslocamento 22, desfoque 44, recuo −14): só o cartão do Discord,
  que é a única peça "de fora" sobre o palco.
- **Brilho da conquista** (a cor do pé da medalha a 75 %, deslocamento 10, desfoque 22, recuo −10, numa
  medalha de 52; proporcional nas outras): só a conquista ganha, que acende.
- **Painel da anotação** (preto a 59 %, deslocamento 8, desfoque 24): o que desliza por cima do cartão de uma música.
- **Botão do deslizante** (preto a 50 %, deslocamento 1, desfoque 4): o círculo branco do deslizante.

### Named Rules
**The Flat Panel Rule.** Painel não tem sombra. Sombra só onde algo flutua (o cartão do Discord, a anotação aberta) ou
acende (a conquista ganha).

## Shapes

Cantos sempre arredondados e suavizados (desenho 4× maior e reduzido). Quanto maior a peça, maior o
raio: palco 18, painel 16, conquista 15, item do trilho 12, botão principal 11, campos e botões 10,
cartão do Discord e segmentos 8, item da lista de opções 6. Pílulas e chaves são cápsulas inteiras;
trilhos de progresso usam metade da altura. Barras do gráfico só têm canto em cima
(`top_rounded_bar`). A linha da meta passa na frente das barras: tracejado âmbar de 1,5 px (5 ligado,
4 desligado), com um contorno na cor do palco só onde cruza uma barra, para não sumir na barra de
hoje. O espaço vazio do cartão é um contorno tracejado (6 ligado, 4 desligado) de raio 8.

## Components

### Buttons
- **Shape:** cantos de 10 (secundário, 34 de altura) e 11 (principal, 38 de altura).
- **Primary:** degradê horizontal âmbar → laranja, texto on-accent em 13,5/700. Um por tela (Atualizar
  agora; o botão final da primeira abertura; no Repertório, "Guardar" com uma música aberta e, sem nenhuma, "Adicionar" da
  faixa nova ou "Deixar palco pronto" da última música, os dois no palco).
- **Secondary:** btn com contorno btn-line, texto 13/600, 14 px de respiro. O botão do palco (Pausar)
  usa a mesma forma num tom um pouco mais escuro (btn-stage) e pode ter ícone de 13 px e a seta da lista.
- **Ação de uma linha:** o que dá para fazer com um item da lista (Editar, Apagar, Anotar, Adicionar) é um botão secundário com
  o nome da ação, na ponta da linha. Nunca só um ícone, nem a linha inteira clicável: a setinha ao lado do tempo foi
  confundida com uma lista de opções. A seta `down` fica só em quem abre algo embaixo ("Juntar outra faixa" e a anotação).
- **Anotação (exceção, pedida e aprovada pelo dono do projeto):** o único botão só de ícone. 46 × 24, raio 8, `memo` de 15 e `down` de 12, embaixo da
  situação da música. Só existe em quem tem anotação, e só mostra: escrever continua no "Editar". Aberto: selected, contorno sheet-line e `fold`.
- **Apagar:** a pergunta toma o lugar do cartão (ou do pé do quadro), com "Cancelar" onde estava o "Apagar", para um clique duplo
  não apagar. Além disso, a janela ignora o segundo clique de um duplo clique quando a página mudou e ele cairia em outro botão.
- **Hover / Focus:** não há hover desenhado nos botões da página; o cursor vira mão. O foco do teclado é
  o contorno âmbar (ver Navegação).
- **Disabled:** o degradê do principal é apagado a 45 % sobre o fundo (`update_page.py`).

### Chips
- **Pílulas da cadeia:** cápsula de fundo branco a 6 % com contorno a 9 %, texto 12,5/500; 6 px entre
  elas, quebram em linhas. O amplificador é a única pílula vermelha, com texto branco 12,5/600.
- **Segmentado:** fundo field com contorno panel-line (raio 11); o segmento escolhido é selected com
  texto text, os outros muted, 12,5/600. Nas Estatísticas, o período; nas Conquistas, o filtro (Todas,
  Destravadas, Faltam); no Repertório, o filtro e a situação da música.
- **Páginas (Repertório):** "Anterior" e "Próxima" (botões secundários, apagados nas pontas) com os números num segmentado entre eles, 8 de folga.
  Se a página cabe na janela sem rolar, ficam em cima dos cartões, à direita de "Suas músicas"; se é preciso rolar, no centro, embaixo deles, onde
  se chega rolando. No máximo 7 números; com mais páginas, a primeira, a última e as vizinhas, com "…" no lugar das outras.
- **Pílula com ×:** a mesma pílula da cadeia, com o ícone `close` de 16 em muted à direita, para tirar uma faixa ou um
  preset da música. O × é a área clicável, com 30 px de largura.
- **Link do painel:** "Ver todas" em 12,5/600 âmbar com a seta `right` de 13, à direita do título do
  painel (Conquistas nas Estatísticas).

### Cards / Containers
- **Palco:** stage, raio 18, luz radial, 28 de respiro. Um por página, no topo.
- **Painel:** panel, raio 16, contorno panel-line, título Title. Sem sombra.
- **Conquista (medalha):** quadrado de 52 (56 na mais recente, 22 na linha do tempo) com raio de 29 % do
  lado (`ui_kit.medal`). Acesa = o degradê do nível (ver Medalhas), ícone escuro e brilho na cor do pé;
  apagada = badge-off com contorno field-line e ícone dim. A secreta ainda não destravada mostra o ícone
  `question` e "Secreta · Continue tocando". Embaixo: os pontinhos de nível (`ui_kit.pips`, 2,4 de raio,
  9 entre eles, a linha existe vazia nas únicas para os títulos alinharem), o nome (12,5/600), a linha
  de baixo (12, text-soft: "Prata · 88 de 100 h", "em 07/11" ou o que fazer) e a barra fina de 4 px
  até o próximo nível, na cor dele.
- **Meta da semana:** só com meta definida, no pé do painel "Meta de hoje": "Nesta semana" (13/600) e, à
  direita, "3 h 40 de 5 h" (13, muted) sobre uma barra de 6 px, mais fina que a do dia (10 px).
- **Conquista nova (painel do Painel):** o primeiro painel de baixo, enquanto houver conquista não
  vista. Medalha de 52 à esquerda; à direita, o nome com o nível (Archivo 700, 15), o que ela diz
  (Body SM, muted) e "+40 pontos · nível 7" (13/600, âmbar), com "e mais N" quando saíram outras;
  embaixo, o botão secundário "Ver conquistas" (btn-stage). Some quando a página Conquistas abre.
- **Palco das Conquistas:** à esquerda, o nível de músico (Archivo 44), os pontos, a barra de 10 px até o
  próximo nível (degradê aceso) e as marcas; à direita, a mais recente num painel de 250 px.
- **Palco do Repertório:** 172 de altura; cresce se o recado for comprido. À esquerda, o que está contando agora ("Aberta agora",
  com o ponto verde), o nome em Archivo 46 (menor, ou em duas linhas de 24, se não couber) e o tempo. À direita, numa coluna de 268 px, o que o botão abre e
  "Deixar palco pronto" ou, com uma faixa nova aberta, "Adicionar" e "Ignorar". Sem nada aberto, a última música, com a luz
  apagada e o botão aceso. Com a página em "Nova música", o quadro toma o lugar do palco.
- **Música (cartão):** panel, raio 16, 18 de respiro, 184 de altura (todos da linha têm a do mais alto). O nome (Archivo 700, 18;
  15 ou reticências se não couber), a situação à direita (ponto âmbar = aprendendo, `check` verde = pronta), "3 h 20 de prática ·
  ontem" (12, muted), o que o palco abre e, no pé, "Deixar palco pronto" à esquerda e "Editar" e "Apagar" à direita. A música aberta
  agora tem a luz do palco e "aberta agora" em verde. Sem palco escolhido, "Montar o palco" abre o quadro.
- **Painel da anotação:** desliza de baixo do botão dela, por cima do cartão, sem mudar nada de lugar: field, contorno sheet-line, raio 12, 10 de recuo
  de cada lado, texto 13 em text-lead com 14 × 11 de respiro. Da altura do texto, e nunca menos de 45 (cobre as duas linhas do cartão). Fecha no
  próprio botão, com Esc ou com um clique fora, e esse clique vale: os botões do cartão continuam à vista. Um por vez.
- **O que o palco abre:** duas linhas de ícone (18, âmbar, todos do mesmo tamanho) e texto (13): `stack` (a caixa angulada com o cabeçote, de traço 1.4) e o preset; `note` e o arquivo, com os ajustes ao
  lado em muted ("80 % · tom −2"), ou `play` e "Vídeo do YouTube". O que falta fica em faint ("Sem faixa"). Se os ajustes não
  cabem ao lado do nome, descem para uma linha deles.
- **Recados do palco pronto (13/600):** trabalhando, em âmbar, no lugar dos botões (e os outros "Deixar palco pronto" ficam
  apagados); a pergunta em text, com "Trocar" e "Cancelar"; o erro em brasa, no lugar das duas linhas, com "Editar" ou "Tentar de
  novo" e "Fechar"; "Palco pronto." em verde, por 20 s; o que falta ajustar em âmbar, no palco do alto, por até 10 min.
- **Quadro da música:** o que "Editar" e "Nova música" abrem, com 24 de respiro. Duas metades com um fio no meio: "A música" (nome,
  situação, anotação) e "O palco" (preset, backing track, velocidade, tom, repetir). Rótulo em cima do campo (12,5/600, muted).
  Embaixo, "Outras versões desta música" (as outras faixas e presets dela), com uma linha que diz para que serve (12,5, muted), e o
  pé, com "Apagar música" à esquerda e "Guardar" à direita. Ele abre sempre à vista: a página rola até ele.
- **Sessão recente (linha):** 48 de altura, com o dia (muted), o preset a partir de 142 px, o tempo e o botão "Anotar"
  ("Editar", se já há anotação). A anotação fica embaixo do preset (13, text-lead). Num painel com menos de 520 px por
  dentro, a sessão tem duas linhas (o preset e, embaixo, o dia e o tempo; 54 de altura) e a anotação usa a largura toda. O
  botão abre um campo na própria linha, com "Guardar" ao lado.
- **Horários:** a frase (13,5, text-soft) e, embaixo, 7 linhas (domingo em cima) por 24 quadradinhos de 15 de altura e raio 3, com 3 de folga, na
  mesma escala de cor do calendário. O tom é a parte do horário mais tocado (25, 50 e 75 %; menos de 2 % é vazio). A primeira coluna é a hora em
  que o dia de prática vira; os rótulos vão de 4 em 4 horas. O quadradinho alarga com a janela.
- **Preset esquecido (linha):** 50 de altura, com o nome, "há 47 dias · 2 h 10 no total" (muted) e o botão "Tocar". Abrindo, a segunda linha
  vira o recado do palco pronto; com uma pergunta ou um erro, a linha cresce para os botões caberem.
- **Planilha:** o botão secundário "Exportar planilha" na linha do título de "Sessões recentes". Salva, ele vira "Planilha salva" em verde
  com o `check` (só o `check`, se o painel for estreito) e o botão "Mostrar na pasta". Se falhar, "Não salvou. Tentar de novo".
- **Palco da Retrospectiva:** as setas (34 × 34, apagadas no fim) com o mês ou o ano no meio (Archivo 700, 17), o tempo em Archivo 46 e
  a frase. À direita, quatro números em duas colunas (Archivo 800, 21, sobre 13 em text-soft); se não couberem ao lado do tempo, uma linha só embaixo da
  frase (17). No pé, uma barra por dia ou por mês, com a maior acesa e o tempo dela em cima: aqui a luz marca o recorde, e não o hoje.
- **O som de um período:** até quatro linhas de 44 (Preset, Amplificador, Música, Estilo): o tipo em muted, o mais tocado em 14/600 e o tempo.
- **Preset do dia (painel do Painel):** entre a meta e as conexões, só para quem ligou. O nome em Archivo 700, 17, a origem, o amplificador e até dois
  estilos (13, text-soft), e os botões "Abrir no Guitar Rig" e "Sugerir outro". Aberto ou tocado, uma frase com o `check` verde no lugar deles.
- **Prévia do Discord:** reproduz o cartão real nas cores do Discord (card, raio 8, imagem de 64 com o
  amplificador desenhado, quatro linhas, botões de 30 px). Montada pelas mesmas funções que mandam a
  atividade. Embaixo, tracinhos de 16 × 4 indicam o cartão do rodízio (âmbar o atual), com "cartão 1 de 4 · troca a cada
  20 s" ao lado, ou "1 de 5 · a cada 20 s" se a frase inteira não couber.

### Inputs / Fields
- **Style:** field, contorno field-line, raio 10, 34 de altura, texto Body com 12 px de respiro. O texto
  digitável é um `tk.Entry` posto por cima do desenho; o texto de exemplo fica em faint.
- **Focus:** contorno âmbar e um halo focus-ring de 3 px (raio 13) em volta.
- **Error:** contorno laranja no campo e a mensagem em Brasa logo abaixo, dizendo o que fazer. Numa linha
  dos Ajustes sem campo (cópia de segurança), a própria dica vira a mensagem, em Brasa.
- **Confirmação:** ação que troca dados (restaurar) pergunta na própria linha, com "Cancelar" e a ação, os
  dois em botão secundário. Não abre janela.
- **Escolha:** igual ao campo, com a seta `down` de 14 px; abre uma lista de opções (field, raio 10,
  itens de 32 px, item com o mouse em selected, o atual com um `check` âmbar). Um clique fora da lista
  (até no próprio campo) ou arrastar a janela fecha a lista sem escolher, e esse clique não aciona o
  que estava embaixo.
- **Chave:** 38 × 22; ligada = degradê âmbar → laranja com círculo branco à direita; desligada =
  switch-off com círculo cinza-claro à esquerda.
- **Deslizante:** trilho de 6 px em track, preenchido no degradê, círculo branco de 16 com sombra; as
  setas do teclado mexem nele.

### Navigation
- **Trilho:** Painel, Estatísticas, Repertório, Conquistas e Ajustes; ícone de traço de 20 px sobre rótulo 10,5/600. Página atual: fundo rail-on, ícone âmbar,
  rótulo text. Mouse por cima: fundo field. Fora: icon-off. A versão nova fica embaixo, em âmbar, com
  um ponto laranja. O mesmo ponto (3,5 de raio, no canto de cima do item) marca a Conquistas com
  conquista não vista, a não ser que ela seja a página aberta. Quem clica na aba do Repertório vê sempre os cartões, venha de
  outra aba ou já esteja nela: o quadro de uma música em edição fecha, com o que foi escrito guardado, e a página volta ao começo.
- **Teclado:** Tab e Shift+Tab percorrem trilho, página (de cima para baixo) e painel da direita; Enter
  ou espaço acionam; setas mexem no deslizante; na lista de opções, setas escolhem, Enter confirma, Esc
  fecha. O controle com foco ganha um contorno âmbar de 2 px (no mínimo 2 px de tela), 3 px para fora,
  com os cantos do controle + 3. Clicar com o mouse apaga o contorno.

### Ícones
Traço só, caixa de 24 × 24, traço de 1,8 (2,2 a 2,6 nos ícones pequenos de controle), pontas redondas,
definidos como caminhos no `ICONS` do `ui_kit.py`. Cor única por ícone. Emoji colorido só aparece
dentro do texto do cartão do Discord, porque é o que o Discord mostra.

### Movimento
Quase nenhum. Cada mudança redesenha a imagem e troca de uma vez (pedidos seguidos se juntam em um
desenho). O Painel se redesenha a cada 1 s para contar o tempo do cartão e o "troca em"; as outras
páginas, a cada 10 s; minimizada, nada é desenhado. A única animação é a do painel da anotação, pedida pelo dono do projeto: desce em
180 ms, rápido no começo e suave no fim, e sobe do mesmo jeito. Com os "Efeitos de animação" do Windows desligados, abre de uma vez.

## Do's and Don'ts

### Do:
- **Do** pegar cor, estilo de texto e peça do `gr7_presence/ui_kit.py`; cor nova entra lá, com nome.
- **Do** começar uma tela nova com um palco (stage, raio 18, `radial_light`) e pôr o resto em painéis
  (panel, raio 16, título Title), com 24 px de margem e 14 px entre blocos.
- **Do** desenhar em px lógicos pelo `Painter` e conferir em 1×, 1,25×, 1,5× e 2×, e em janelas de
  860, 960, 1120 e 1920 px de largura.
- **Do** dar a todo controle clicável uma `Region` com o `radius` do desenho, para o Tab chegar nele e o
  contorno âmbar acompanhar o canto.
- **Do** escrever o erro em Brasa, em palavras simples, dizendo o que fazer.
- **Do** manter texto em faint ou mais claro (4,5:1 no mínimo); dim só para ícone e ponto.
- **Do** mostrar a tela nova ao dono do projeto (exemplo ou captura) antes de virar código.

### Don't:
- **Don't** usar o vermelho #E0141C fora do amplificador e do pedal.
- **Don't** pôr luz ou degradê em mais de um palco por página, nem em painel comum.
- **Don't** usar Archivo em texto corrido, botão ou rótulo; nem caixa-alta ou rótulo pequeno acima de
  título.
- **Don't** fazer uma fileira de painéis iguais do mesmo peso como primeira vista.
- **Don't** usar arte, logo ou marca da Native Instruments; o ícone é o pedal de `tools/icone_pedal.py`.
- **Don't** usar as cores do cartão do Discord (card, card-muted, card-button) fora da prévia.
- **Don't** desenhar com tamanho fixo em pixels de tela nem criar outra animação além da do painel da anotação.
