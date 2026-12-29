---
version: 1
slug: "gr7-presence-main-window-py"
primary_target: "gr7_presence/main_window.py"
related_targets: []
---

# Janela principal do GR7 Presence

Modo: Operate. Quem abre: músico, entre uma música e outra, com o Guitar Rig 7 e o Discord abertos.
Tarefa: ver num relance o que o perfil mostra, se Discord e Guitar Rig estão conectados, quanto falta
para a meta do dia; mudar uma opção e ver o cartão mudar. Plataforma: Windows, Tkinter com imagens do
Pillow, sem dependência nova; tudo escala com o DPI. Uma janela só, com Painel, Estatísticas, Repertório,
Conquistas e Ajustes.

## Direction contract

THESIS: Palco. O que está ao vivo recebe a luz: o preset que está no perfil, a barra de hoje, a ação
principal. O resto fica na penumbra. Recusa o painel escuro de blocos iguais.

OWN-WORLD: palco azul-quase-preto (#0B0C10, #11131A, #13151C), luz quente de cima em degradê âmbar
#FFB347 para vermelho #FF5A36, vermelho da marca #E0141C só no amplificador. Nomes, títulos de página
e números grandes em Archivo 800 larga; títulos de painel em Archivo 700; texto em Segoe UI.
Painéis com cantos de 16 a 18 px, cadeia do rack em pílulas.

STORY: a pessoa entende o que o perfil mostra agora e o que falta para a meta, e muda o que aparece
sem editar arquivo.

FIRST VIEWPORT: trilho à esquerda (Painel, Estatísticas, Repertório, Conquistas, Ajustes; atualização embaixo). Palco no topo:
nome do preset enorme à esquerda, pílulas da cadeia, status ao vivo e pausar; prévia do cartão do
Discord à direita com o rodízio. Abaixo, Meta de hoje e Conexões.

FORM: candidata 1 da lista própria (palco), fixada pelo dono do projeto. seed:2fff3fc64ee1dba6

CONQUISTAS: página aprovada pelo dono do projeto a partir de exemplos (2026-11-08). Palco com o nível de
músico e a mais recente; um painel por grupo (Prática, Constância, Meta, Horários, Timbres, Estúdio,
Coleção, Instrumento, Marcos, Secretas), medalhas na cor do nível (Bronze, Prata, Ouro, Platina,
Diamante; única em âmbar; secreta do brasa ao vermelho); linha do tempo. Nas Estatísticas, uma linha
com 5 medalhas e "Ver todas".

REPERTÓRIO: página aprovada pelo dono do projeto a partir de exemplos (2026-12-26). Vem desligada: um palco explica o que
ela guarda, com o botão "Ligar o repertório". Ligada: no palco, a música que toca no Tape Deck (ou parou há menos de 5 minutos); "Faixas novas" com
"Adicionar" e "Ignorar"; "Suas músicas" da mais recente para a mais antiga, com o filtro Todas, Aprendendo e Prontas. As
opções da música abrem na própria página, sem outra janela. Nas Estatísticas, com ela ligada, "Músicas mais tocadas" ao lado
dos amplificadores; a anotação das sessões recentes aparece sempre. Depois de testar, o dono pediu tudo mais visível: as
ações são botões com nome ("Editar", "Apagar", "Anotar"), nunca só uma seta ou um lápis, e as colunas da lista têm título.
O "palco pronto" entrou primeiro com botões simples; com ele funcionando, o visual da página inteira foi refeito a partir de
exemplos, e o dono escolheu os CARTÕES (2026-12-26), não a lista: um cartão por música, lado a lado, com o preset e a faixa à mostra e
"Deixar palco pronto", "Editar" e "Apagar" com nome. No palco do alto, a mesma coisa para a música aberta ou a última. "Editar" e
"Nova música" abrem um quadro largo com "A música" de um lado e "O palco" do outro. A anotação da música: o dono pediu um menu pequeno
deslizante com um ícone, que só aparece no cartão de quem tem anotação, e aprovou o exemplo (2026-12-26). Páginas: o dono pediu 4 músicas
por página, na grade de 2 x 2, com os botões em cima se a tela não precisa rolar e embaixo se precisa (2026-12-27). O ícone do preset é uma caixa angulada
com o cabeçote, vista de lado, escolhida por ele nos exemplos; o amplificador com alça parecia uma maleta. Os ícones do cartão têm 18, e não 16:
ele deixou crescer um pouquinho para o desenho ficar nítido (2026-12-27).
Tamanho da janela: o dono pediu a janela padrão um pouco maior, para caber tudo sem rolar; passou de 960 x 640 para 960 x 730 (2026-12-27).

ESTATÍSTICAS 1.8.0: aprovada pelo dono do projeto a partir de exemplos (2026-12-28, "Aprovo tudo"). Uma linha nova com "Horários em que você toca" e
"Faz tempo que você não toca" (com "Tocar"); "Exportar planilha" nas sessões recentes, que salva num clique; a Retrospectiva de mês e de ano, aberta por
um botão ao lado do período, dentro da mesma aba; e, no Painel, o "Preset do dia", desligado até a pessoa ligar nos Extras, só com presets do
instrumento que ela mais toca.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
