# Arquitetura

Como as peças do GR7 Presence conversam. As regras e as armadilhas estão no [`AGENTS.md`](../AGENTS.md);
o porquê de cada escolha, em [`decisoes.md`](decisoes.md).

## Visão geral

```mermaid
flowchart LR
    GR7["Guitar Rig 7<br/>(programa ou VST3)"]
    subgraph Programa["GR7 Presence (pythonw, sem console)"]
        DET[detector]
        APP["app<br/>loop de 5 s"]
        TLE[gr7_state<br/>LastEditBuffer.tle]
        LIVE[live<br/>captura + OCR]
        LIB[preset_library<br/>presets .ngrr]
        PRES[presence<br/>cartões]
        IPC[discord_ipc]
        ST[stats]
        UPD[updates]
        TRAY[tray<br/>bandeja]
    end
    DISCORD[Discord desktop]
    GH[GitHub Releases]

    GR7 -- processo --> DET --> APP
    GR7 -- arquivo ao fechar --> TLE --> APP
    GR7 -- janela --> LIVE --> APP
    LIB --> APP
    APP --> PRES --> IPC -- pipe local --> DISCORD
    APP --> ST
    APP --> UPD -- 1x por dia --> GH
    APP -- status, versão nova --> TRAY
```

## O passo do loop

A cada 5 segundos, o `app.tick()`:

1. Recarrega o `config.json` se ele mudou, e dispara a consulta de versão nova se já passou um dia,
   ou 15 minutos quando a última falhou (em outra thread, para não segurar o loop).
2. Pergunta ao `detector` se o Guitar Rig está aberto: como programa (`Guitar Rig 7.exe`) ou como VST3
   carregado numa DAW conhecida. Mudou o processo? Fecha a sessão de estatísticas e abre outra.
3. Descobre o estado atual (`_current_state`):
   - o `LastEditBuffer.tle`, que vale para a abertura (o Guitar Rig reabre como fechou);
   - a captura da janela lida pelo OCR, que dá o nome do preset na tela e se o rack está vazio;
   - o nome lido é casado com a biblioteca de presets, e o `.ngrr` encontrado dá o amp, a cadeia e as
     tags;
   - os arquivos de áudio abertos pelo processo dão a faixa do Tape Deck, e a cor do botão dele na barra, na mesma captura,
     diz se ela está tocando. O `tape.py` decide quais faixas valem: uma esquecida não vai para o perfil nem soma tempo.
4. Soma o tempo nas estatísticas (`dados\stats.json`, salvo a cada minuto e no fim da sessão). Para as
   conquistas, a sessão guarda também o tempo com preset próprio, por gênero, por fonte (guitarra,
   baixo) e com uma faixa que vale no Tape Deck (só o tempo). Com o repertório ligado (`_playing_songs`), guarda
   também o tempo de cada faixa, pelo nome, ou, sem faixa, o da música ligada ao preset. O
   `repertoire.py` junta isso por música quando a janela pede.
   A cada minuto, e quando uma sessão termina, o `AchievementTracker` (`achievements.py`) refaz a
   conta das conquistas a partir das sessões e registra o que foi destravado. As novas viram um aviso
   na bandeja (`on_note`; várias de uma vez, um aviso só; na primeira vez depois de atualizar, um só
   com quantas o histórico já tinha) e, por 24 h, um cartão a mais no rodízio do Discord. As frases
   ficam no `achievement_view.py`. A janela (Conquistas, Estatísticas, o destaque do Painel, o ponto
   da barra lateral e a prévia dos Ajustes) lê a última conta com `current()`, sob a mesma trava, sem
   recalcular a cada desenho; a página Conquistas, aberta, marca as novas como vistas.
5. Monta os cartões (`presence.build_cards`) e envia o da vez ao Discord. Os cartões se revezam a
   cada `rotate_seconds`. Quando o preset muda, o primeiro cartão vai na hora.

## Threads

| Thread | O que roda | Por quê |
|---|---|---|
| Principal | `tkinter` oculto, janela principal | O tkinter exige a thread principal |
| pystray | Ícone e menu da bandeja (`run_detached`) | Tem o próprio laço de mensagens do Windows |
| `presence` | O loop do `app` | Captura, OCR e Discord não podem travar a interface |
| `updates` | Uma consulta ao GitHub, e termina | Rede lenta não pode atrasar o loop |
| `palco` | Abre ou muda o Guitar Rig para uma música ou um preset solto, e termina | São vários segundos esperando a tela dele |
| `preset-do-dia` | Escolhe o preset do dia, e termina | Pode precisar abrir centenas de presets até achar um |
| `copias` | Leva as cópias de segurança para a segunda pasta, e termina | Um disco de rede ou o OneDrive podem demorar |
| `download` | Baixa e confere o zip depois do "Atualizar agora" | A janela continua respondendo durante o download |

## Atualização com um clique

1. A página Atualização da janela principal mostra as notas da release. Ela abre pelo item da versão
   nova, no pé da barra lateral, ou pelo menu da bandeja. Em "Atualizar agora", a thread `download`
   baixa o anexo `GR7-Presence.zip` (só de uma release deste repositório) e confere o sha256 informado
   pela API.
2. `updates.start_updater` copia o `tools/atualizar.py` da versão instalada para a pasta temporária e o
   inicia, separado, com o PID do programa. O programa fecha como no "Sair" (salva as estatísticas e limpa
   o Discord).
3. O atualizador espera o PID sumir, confere o zip, guarda os arquivos que vai trocar em
   `dados\atualizacao\anterior`, extrai por cima e roda `tools\instalar.ps1 -Atualizacao`, que instala as
   dependências, gera o ícone e abre o programa.
4. Falhou qualquer passo: devolve os arquivos guardados, apaga os que a versão nova criou e reabre a
   versão anterior. O resultado vai para `dados\atualizacao.json`, e a bandeja avisa na próxima abertura.

As threads conversam pela fila do `TrayUI`, lida com `root.after` a cada 250 ms. Nenhuma outra
thread mexe em widget do tkinter.

## A janela principal

Uma janela só (`main_window.py`), com uma barra lateral e uma página para cada assunto: Painel,
Estatísticas, Repertório, Conquistas e Ajustes (e Atualização, quando há versão nova). A Retrospectiva fica dentro das Estatísticas. Cada página tem
`render(largura, escala, t)` e devolve uma imagem do Pillow com as áreas clicáveis. O Tkinter só mostra
essa imagem num `Canvas`, rola com a roda do mouse, repassa os cliques e redesenha a cada 10 segundos.

```mermaid
flowchart LR
    ST[stats<br/>números] --> PAGE[stats_page<br/>desenha a página]
    KIT[ui_kit<br/>cores, fontes, peças] --> PAGE
    PAGE -- imagem + áreas clicáveis --> WIN[main_window<br/>Canvas, rolagem, cliques]
    TRAY[tray] -- abre --> WIN
```

As medidas são as dos exemplos aprovados, em pixels lógicos. O `Painter` multiplica pela escala de DPI
do Windows, e por isso o desenho fica nítido em qualquer escala. A escala é a do monitor em que a janela
está: quando ela vai para outro, a janela muda de tamanho e se desenha de novo (`MainWindow._check_scale`).

O que não dá para desenhar fica com o Tkinter: os campos de texto são `tk.Entry` postos por cima do
desenho do campo (a página devolve onde ficam), a lista de opções é uma janelinha sem borda, e o
controle deslizante usa o arrastar do mouse. O painel da anotação de uma música vem pronto da página
(`Rendered.sheet`); a janela só o desliza por cima, redesenhando a cada quadro o pedaço da página que fica
atrás dele (`ui_kit.sheet_frame`), sem refazer a página. A página de Ajustes tem ainda um painel fixo à direita (a
prévia), que não rola junto com o formulário.

As opções mudadas na janela são gravadas com `Config.update`, que avisa o loop para reaplicar tudo na
volta seguinte (idioma, detecção de DAWs, reenvio do cartão), sem reiniciar.

O Painel só lê o que o loop guardou na última volta, sem perguntar nada ao Guitar Rig nem ao Discord:
`app.last_state` (preset, alvo, faixas, estado do rack), `app.showing` (a atividade que está no perfil,
a posição no rodízio e quando foi enviada), `app.screen` (lendo, minimizada ou sem OCR) e
`app.discord_connected`. Ele se redesenha a cada segundo, para o tempo do cartão andar.

## O palco pronto

O botão "Deixar palco pronto" do Repertório chama o `Stage.prepare(música)`, que roda numa thread própria, uma música por vez.
O caminho depende do Guitar Rig:

- **Fechado:** o `gr7_edit.build_state` monta um `LastEditBuffer.tle` com o preset, a faixa e os ajustes a partir do que está
  no disco. O `stage.py` guarda o original em `dados\guitar-rig\`, troca o arquivo de uma vez e abre o Guitar Rig. Se o arquivo
  não tem a forma conhecida, ele fica como está, e a troca é feita na janela depois de abrir. Se o Guitar Rig fechar logo em
  seguida, o original volta.
- **Aberto:** o `GuitarRigWindow` faz na janela o que a pessoa faria: procura o preset na lista e dá dois cliques, abre a faixa
  pela janela de escolher arquivo do Tape Deck. Cada passo é conferido (o nome na tela, os arquivos que o processo abriu)
  antes do seguinte. Velocidade, tom e trecho ficam para a pessoa.
- **Vídeo:** abre no navegador, por último.

A página lê o `Stage.status` enquanto ele roda, e o recado aparece no cartão da música e no palco do alto. No fim, se falhou ou falta ajustar algo, o `app` manda um aviso do Windows,
porque o Guitar Rig está na frente da janela.

Sem faixa no Tape Deck, nada na tela diz que música é. O `Stage.playing` guarda a que o programa deixou pronta, e o tempo é dela
enquanto o preset carregado for dela: noutro preset ela espera, e volta com o preset. Sai de vez quando a pessoa abre uma faixa, dá
play na que sobrou da música anterior ou fecha o Guitar Rig.

O "Tocar" dos presets esquecidos (Estatísticas) e o preset do dia (Painel) usam o mesmo caminho, com um preset solto (`stage.loose`): uma
música de mentira, só com o preset. Ele não mexe na faixa do Tape Deck, e o tempo não vai para música nenhuma. O botão, os recados e a
pergunta são do `preset_opener.py`.

## Arquivos de dados

Tudo em `dados\`, dentro da pasta do programa (ver a decisão D3). Quem lê e grava é o `files.py`: ele tenta de novo
quando o arquivo está preso por outro programa, e grava ao lado para trocar de uma vez. Arquivo que existe e não deu
para ler nunca é regravado:

| Arquivo | Conteúdo |
|---|---|
| `config.json` | Opções (README › Configuração); recarregado ao salvar. Opção com o tipo errado vale o padrão, e um arquivo ilegível ganha uma cópia em `config.corrompido-<horário>.json` antes de ser regravado |
| `stats.json` | Sessões de prática, com o tempo por dia do relógio (o dia de prática é calculado ao ler, em `practice_days`) e a anotação da pessoa (`note`), se houver; um arquivo ilegível é guardado como `stats.corrompido-<horário>.json` |
| `live_state.json` | Último preset lido na tela, para sobreviver a um reinício com o Guitar Rig minimizado |
| `copias\` | As cópias de segurança (`gr7-copia-<data>-<hora>.zip`, com `stats.json`, `conquistas.json`, `repertorio.json` e `config.json`): as 14 últimas e uma por mês, por 12 meses |
| `guitar-rig\` | As 5 últimas cópias do `LastEditBuffer.tle`, feitas antes de o palco pronto trocá-lo |
| `repertorio.json` | As músicas (nome, situação, faixas, presets ligados, anotação, palco) e as faixas ignoradas. O tempo não fica aqui: ele vem das sessões do `stats.json`. Só existe para quem usou o repertório |
| `preset-do-dia.json` | O preset do dia e os recusados no "Sugerir outro". Só existe para quem ligou o preset do dia |
| `planilhas\` | As planilhas do histórico que a pessoa salvou. O programa só cria, nunca lê, troca nem apaga |
| `avisos.json` | A última semana resumida e o último dia do lembrete da meta, para reiniciar não repetir um aviso |
| `conquistas.json` | As marcas de conquista já destravadas (com o dia em que saíram), as ainda não vistas e o cartão de 24 h do Discord; um arquivo ilegível vira `conquistas.corrompido-<horário>.json` e o registro recomeça em silêncio |
| `gr7_presence.log` | Log rotativo (512 KB, 3 arquivos) |
| `atualizacao.log` | Passo a passo de cada atualização, com a saída do instalador |
| `atualizacao.json` | Resultado da última atualização; a bandeja avisa e apaga |
| `atualizacao\anterior\` | Os arquivos trocados na última atualização, para o caminho de volta |
| `palavras-privadas.txt` | Só para quem publica versões: a lista que o `empacotar.py` procura |

## Formatos do Guitar Rig

- **`LastEditBuffer.tle`** (`%LOCALAPPDATA%\Native Instruments\Guitar Rig 7`): blocos
  `atad <versão> <tipo invertido> bilz <tamanho comprimido> <tamanho original> <zlib>`, com três XMLs:
  `<soundinfo>` (nome, autor, tags), `<gr-instrument-chunk>` (o rack) e `<user_state>` (caminho do
  último preset).
- **`.ngrr`** (presets de fábrica em `Common Files\Native Instruments\Guitar Rig 7\Rack Presets` e do
  usuário em `Documentos\Native Instruments\User Content\Guitar Rig 7\Rack Presets`): árvore binária de
  blocos `hsin`/`DSIN` com os mesmos XMLs sem compressão. O programa só precisa dos XMLs.

`tests/sinteticos.py` gera os dois formatos com dados inventados, e é a melhor referência executável.

## Distribuição

```mermaid
flowchart LR
    PR[Pull Request] -- CI: testes + dados pessoais --> MAIN[main]
    MAIN -- tag vX.Y.Z --> REL[workflow Release]
    REL -- testes, notas, empacotar --> ZIP[GR7-Presence.zip na release]
    ZIP -- aviso na bandeja em até 1 dia --> USO[quem usa: Atualizar agora]
```

O zip leva só arquivos versionados, sem os testes e sem as ferramentas de publicação. O instalador
gera o ícone a partir do Guitar Rig da própria máquina.
