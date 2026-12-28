# AGENTS.md: contexto do projeto para pessoas e assistentes de IA

> **Leia este arquivo inteiro antes de mudar qualquer coisa.**
>
> O GR7 Presence é mantido com a ajuda de assistentes de IA, sessão após sessão. Nenhum assistente
> lembra da sessão anterior: o que não está escrito aqui (ou em `docs/`) vai ser reinventado, quase
> sempre de um jeito diferente. Vale para Claude Code, Copilot, Cursor, Codex ou qualquer outro. Se
> você é uma pessoa, as regras são as mesmas.

## 1. O que é o projeto

Um programa de bandeja para Windows que mostra no perfil do Discord o que a pessoa está tocando no
**Guitar Rig 7** (Native Instruments): o preset, o amplificador, a cadeia de efeitos, a faixa do Tape
Deck, o tempo de uso e estatísticas de prática. Quem usa não é programador: baixa um zip da página de
releases, roda o `instalar.bat` e espera que funcione sem mexer em nada.

O difícil não é o Discord, é **descobrir o estado do Guitar Rig de fora dele**. O Guitar Rig não tem
API: o `LastEditBuffer.tle` só é gravado quando ele fecha, e a interface (Qt/QML) não expõe o nome do
preset para acessibilidade. Por isso o preset ao vivo vem de uma captura da janela lida pelo OCR do
Windows, conferida contra a biblioteca de presets (`docs/arquitetura.md`, `docs/decisoes.md`).

O repositório é **público** e as releases são a forma de distribuir: cada versão gera um zip pela CI,
e o programa avisa quem usa quando sai uma nova.

## 2. Regras inegociáveis

1. **Nada pessoal nem de terceiros no repositório.** Arquivos do Guitar Rig de alguém (`.tle`,
   `.ngrr`), presets e arte da Native Instruments (o logo sai do `.exe` na instalação), caminhos como
   `C:\Users\<nome>`, contas de Discord, e-mails, nomes de faixas que alguém tocou. Testes usam
   `tests/sinteticos.py`. **Por quê:** o histórico público não se apaga de verdade, e o logo é marca
   registrada. A CI confere com `tools/empacotar.py --verificar` (a lista de palavras privadas fica no
   secret `GR7_PALAVRAS_PRIVADAS`, nunca no código).
2. **Commits e PRs só no nome do dono do repositório.** Sem `Co-Authored-By` de assistente de IA, sem
   "Generated with", sem menção à ferramenta no título ou na descrição. Commits com o e-mail
   `noreply` do GitHub, nunca o e-mail pessoal.
3. **Toda mudança entra por Pull Request com a CI verde.** A `main` é protegida e é dela que sai a
   release. Mesmo sozinho: o PR guarda o motivo e roda os testes no Windows.
4. **Mudou algo que quem usa percebe? O `CHANGELOG.md` muda no mesmo PR**, na seção *Não lançado*. É
   esse texto que vira a nota da release que as pessoas leem antes de atualizar.
5. **O loop nunca cai.** Arquivo corrompido, Discord fechado, Guitar Rig minimizado, sem internet: o
   programa registra no log e segue. Quem usa não vê terminal; um erro não tratado é um programa que
   "parou de funcionar" sem explicação.
6. **Os dados de quem usa ficam em `dados\`, dentro da pasta do programa, nunca em `%APPDATA%`.** Ver
   a armadilha do MSIX na seção 7. A atualização (extrair o zip por cima) não pode tocar nessa pasta.
7. **Respeite os limites do Discord** que o `presence.py` impõe: troca de cartão a cada 15 s ou mais,
   textos de 2 a 128 caracteres (contados em UTF-16), rótulo de botão até 32. Passar disso faz o
   Discord descartar a atividade em silêncio.
8. **Dependência nova só com motivo, licença permissiva e wheel para Windows.** O instalador roda na
   máquina de quem não tem compilador; um pacote que precisa compilar quebra a instalação.
9. **Compatível com Python 3.10 a 3.13**, que é o que o instalador aceita. A CI testa os extremos.

## 3. Arquitetura

```
detector ──► app (loop de 5 s) ──► presence (cartões) ──► discord_ipc ──► Discord
               │
               ├── gr7_state      LastEditBuffer.tle e presets .ngrr
               ├── live           captura da janela + OCR do Windows → nome do preset na tela
               ├── preset_library nome lido → arquivo .ngrr → amp, cadeia, tags
               ├── stats          tempo de prática em dados\stats.json
               ├── stage          palco pronto: abre ou muda o Guitar Rig, só com o clique da pessoa
               └── updates        releases do GitHub, uma vez por dia
tray (thread principal, tkinter + pystray) ◄── status e aviso de versão nova
```

| Módulo | Responsabilidade | O que não faz |
|---|---|---|
| `__main__.py` | Linha de comando, log, instância única, liga o loop à bandeja | Regra de apresentação |
| `app.py` | O loop: decide o estado atual e quando atualizar o Discord | Ler arquivo do Guitar Rig diretamente |
| `detector.py` | Acha o Guitar Rig aberto (programa ou VST3 numa DAW) | Saber qual preset está carregado |
| `gr7_state.py` | Lê `.tle` e `.ngrr` e devolve um `PresetInfo` | Acessar a janela, falar com o Discord |
| `live.py` | Captura a janela, OCR, rack vazio, faixas do Tape Deck e se elas tocam | Decidir o que mostrar |
| `tape.py` | Quais faixas abertas valem agora: a que toca ou a que parou há menos de 5 minutos | Olhar a janela |
| `preset_library.py` | Índice dos presets de fábrica e do usuário, casamento de nomes do OCR | OCR |
| `presence.py` | Monta os cartões e o payload, com os limites do Discord | Rede, estado |
| `discord_ipc.py` | Pipe local do Discord (handshake, `SET_ACTIVITY`) | Montar texto |
| `assets.py` | Plano B quando o Discord não reconhece as imagens | — |
| `files.py` | Ler e gravar os arquivos de `dados\`: tenta de novo se estiver preso, troca de uma vez, guarda ao lado o que está estragado | Decidir o que fazer quando não dá para ler |
| `single_instance.py` | Uma cópia por vez; a segunda pede para a primeira mostrar a janela | — |
| `stats.py` | Sessões de prática e os números das estatísticas (barras, sequência, horários, presets esquecidos) | Desenhar |
| `backup.py` | As cópias de segurança: uma por dia em `dados\copias\`, a segunda pasta, a limpeza das antigas e a leitura conferida de uma cópia | Trocar os dados do programa (`PresenceApp.restore`) |
| `repertoire.py` | As músicas da pessoa (faixas, presets, situação, anotação) em `dados\repertorio.json`, e o tempo de cada uma, calculado das sessões | Desenhar; saber qual faixa está aberta |
| `stage.py` | O palco pronto: abrir o Guitar Rig já com o preset e a faixa de uma música, ou trocar com ele aberto, passo a passo, numa thread; a cópia do estado e de quem é o tempo sem faixa | Montar o arquivo (`gr7_edit.py`), clicar (`gr7_window.py`), desenhar |
| `preset_opener.py` | O botão que abre um preset solto (o "Tocar" das Estatísticas e o preset do dia): o clique, os recados e a pergunta | Mexer no Guitar Rig (`stage.py`) |
| `preset_of_day.py` | O preset do dia: a escolha, numa thread, entre os nunca tocados, e a de hoje em `dados\preset-do-dia.json` | Desenhar ou abrir o preset |
| `retrospective.py` | Os números de um mês ou de um ano, a partir das sessões | Desenhar |
| `spreadsheet.py` | A planilha do histórico (.csv), em `dados\planilhas\` | Desenhar o botão (`stats_page.py`) |
| `gr7_edit.py` | Monta um `LastEditBuffer.tle` com outro preset e uma faixa, sem ler nem gravar arquivo | Decidir quando usar |
| `gr7_window.py` | Os cliques na janela do Guitar Rig aberto, cada passo conferido na tela | Decidir o que carregar |
| `stage_view.py` | O palco pronto na página Repertório: o que cada música abre, os recados e a metade "O palco" do quadro | Mexer no Guitar Rig |
| `reminders.py` | Os avisos dos Extras: quando avisar (resumo da semana, lembrete da meta e de descanso), os textos e o que já foi avisado, em `dados\avisos.json` | Mandar o aviso (`app.on_note`) |
| `achievements.py` | O catálogo das conquistas, a conta a partir das sessões, os pontos e o registro em `dados\conquistas.json` | Desenhar, avisar ou falar com o Discord |
| `achievement_view.py` | O que se mostra de uma conquista: nome com nível, números, cor da medalha, as frases do aviso, do cartão do Discord e do destaque do Painel | Desenhar, mandar o aviso ou falar com o Discord |
| `main_window.py` | A janela principal: barra lateral, rolagem, cliques, o painel que desliza por cima da página, a escala do monitor em que ela está, barra de título escura | Desenhar o conteúdo das páginas |
| `dashboard_page.py` | A página Painel: o preset no palco, o cartão no perfil agora, meta, preset do dia e conexões | Decidir o cartão (lê `app.showing`) |
| `stats_page.py` | A página Estatísticas, desenhada numa imagem, com a linha de 5 conquistas, os horários, os presets esquecidos, as músicas mais tocadas, a anotação de cada sessão e o botão da planilha | Calcular os números (`stats.py`) |
| `retrospective_page.py` | A Retrospectiva, que toma o lugar da página Estatísticas até a pessoa voltar | Calcular os números (`retrospective.py`) |
| `repertoire_page.py` | A página Repertório: ligar, a música aberta agora no palco, as faixas novas, um cartão por música (com a anotação dela), em páginas, e o quadro de editar | Somar o tempo (`repertoire.py`) |
| `achievements_page.py` | A página Conquistas: o nível de músico, uma medalha por conquista, a linha do tempo; e as medalhas da linha das Estatísticas | Calcular as conquistas (`achievements.py`) |
| `settings_page.py` | A página Ajustes: as opções do `config.json` e a prévia do cartão | Montar o cartão (usa `presence.py`) |
| `ui_kit.py` | Cores, fontes e peças da direção "Palco", desenhadas com o Pillow | Usar o Tkinter |
| `tray.py` | Ícone, menu curto, notificações; abre a janela principal e a primeira abertura | Lógica de presença |
| `app_icon.py` | O ícone do programa (o pedal de `tools/icone_pedal.py`) e o AppUserModelID da barra de tarefas | Usar arte da Native Instruments |
| `updates.py` | Consulta a última release, baixa o zip conferindo o sha256, entrega ao atualizador | Trocar arquivos ou atualizar sem a pessoa confirmar |
| `update_page.py` | A página Atualização: notas da release, botão e andamento do download | Baixar ou instalar |
| `welcome_page.py` | A primeira abertura (uma vez): confere Discord, Guitar Rig e OCR, meta e início com o Windows | — |
| `tools/atualizar.py` | Roda depois que o programa fecha: troca os arquivos, roda o instalador, volta se falhar | Importar o programa ou qualquer pacote fora da biblioteca padrão |
| `config.py` / `migrate.py` | `dados\config.json` com recarga ao vivo; migração de versões antigas | — |
| `tools/` | Instalador, empacotador, notas da release, ícones | Rodar junto com o programa |

Stack: Python puro com `psutil`, `pystray`, `Pillow` e, opcional, os pacotes `winrt` do OCR. A interface
é desenhada pelo Pillow (sem biblioteca de interface), com a fonte Archivo (licença OFL, em
`assets/fonts`). Não troque nem acrescente peças por conta própria: "o assistente sugeriu" não é
justificativa. Abra uma issue.

## 4. Como rodar e testar

```bash
.venv\Scripts\python -m unittest discover -s tests -t .   # testes (os de instalação real pulam sem o Guitar Rig)
.venv\Scripts\python -m gr7_presence --console --debug    # sem bandeja, log no terminal
.venv\Scripts\python -m gr7_presence --preview            # cartões que iriam para o Discord
.venv\Scripts\python tools\inspect_gr7.py                 # o que está sendo lido do Guitar Rig agora
.venv\Scripts\python tools\empacotar.py --verificar       # a mesma conferência de dados pessoais da CI
```

Teste que passa não basta quando a mudança é visível: confira no Discord ou na bandeja, e diga no PR
o que foi visto e o que não deu para ver.

## 5. Convenções

| O quê | Idioma e forma | Exemplo |
|---|---|---|
| Nomes no código | Inglês, `snake_case` | `rack_is_empty`, `PresetLibrary` |
| Comentários, docstrings, log, docs | Português, explicando o **porquê** | `# minimizada não renderiza` |
| Textos da interface | Pelas chaves do `i18n.py`, em pt e en | `t("menu_update", version=...)` |
| Commits | `tipo: efeito`, em português | `fix: preset com nome cortado aparece completo` |
| Ramos | `tipo/descricao-curta` | `feat/aviso-de-versao` |

Tipos de commit: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`. O corpo explica o porquê.
`Closes #N` no PR fecha a issue (a palavra-chave precisa ser em inglês).

Lançar uma versão: `docs/lancar-versao.md`. Nunca crie a tag à mão sem seguir o roteiro.

## 6. Trabalhando com o assistente

- Mudanças cirúrgicas; nada de "melhorar de passagem" arquivos fora do escopo. O que estiver errado
  fora do escopo vira issue.
- Teste junto com a mudança. "Faça os testes passarem" não é pedido válido: corrija o defeito.
- Antes de afirmar como o Guitar Rig se comporta, meça (capture, leia o arquivo, rode o
  `inspect_gr7.py`). Várias suposições razoáveis deste projeto estavam erradas (seção 7).
- Leia o diff inteiro antes do commit: quem assina é o dono do repositório.
- **O que aparece sozinho vem desligado.** Aviso novo, janela por cima do Guitar Rig ou coisa parecida entra
  na seção Extras dos Ajustes, desligado: foi pedido do dono do projeto, para não atrapalhar quem só quer o
  perfil no Discord.
- **O visual tem dono.** A direção "Palco" foi escolhida pelo dono do projeto a partir de exemplos, com o
  pedido de ficar exatamente como neles. Antes de mexer numa tela, leia `PRODUCT.md`, o `DESIGN.md` e
  o contrato em `.impeccable/surfaces/`. Cor nova entra no `ui_kit.py`, com nome. Tela nova ou mudança
  de visual se mostra antes (exemplo ou captura) e só depois vira código.

## 7. Armadilhas conhecidas

**"Abri pelo Menu Iniciar e não aparece nada no Discord", mas pelo terminal funciona.** Programas
abertos de dentro de um app empacotado (MSIX, como o app desktop do Claude ou o Python da Microsoft
Store) têm o `%APPDATA%` redirecionado para `%LOCALAPPDATA%\Packages\<app>\LocalCache\Roaming`. O
programa aberto pelo assistente e o aberto pela pessoa liam configurações diferentes. Por isso os
dados ficam em `dados\` e o instalador recusa o Python da Store (`\WindowsApps\`). Para testar como a
pessoa vê: `Start-Process explorer.exe -ArgumentList '"<atalho .lnk>"'`.

**O preset não muda no perfil.** O `LastEditBuffer.tle` só é gravado quando o Guitar Rig fecha; o
estado ao vivo vem do OCR. Com a janela minimizada o `PrintWindow` não desenha nada e fica o último
preset lido (guardado em `dados\live_state.json` para sobreviver a um reinício).

**"IVP Bass" lido como "Bass".** Nomes curtos somem no OCR em tamanho real: a captura é ampliada 2×
(`OCR_SCALE`). Trocas típicas do OCR (`l`→`I`, `rn`→`m`, espaço sumido) são tratadas no
`skeleton()` do `preset_library.py`.

**Nome longo aparece como "ABCD - Post Punk Lead 6 (R...".** O Guitar Rig corta o nome na tela; o
casamento por prefixo recusa empate entre vários presets em vez de chutar.

**"Clear Rack" mantém o nome do preset no topo.** Por isso o `rack_is_empty` olha a área do rack, e o
estado "Timbre próprio" vale até outro preset ser carregado.

**"Split", "Split B", "Split Mix", "CrossOver…" não são efeitos.** São os marcadores dos caminhos
paralelos no XML do rack; ficam em `_CHAIN_IGNORE`.

**A atualização não pode rodar com o programa aberto.** No Windows, um `.pyd` carregado fica preso:
com o GR7 Presence aberto, o `pip` não consegue trocar os do `psutil` e do `Pillow`. Por isso o
`tools/atualizar.py` espera o processo fechar e só importa a biblioteca padrão: ele mesmo roda com o
Python do `.venv` enquanto o `pip` atualiza esse ambiente.

**Ícone pequeno em branco no Discord.** O Discord guarda em cache a lista de imagens do app; se a
chave não é reconhecida, o `assets.py` passa a mandar o link do CDN. O ícone ao lado do nome só
atualiza com Ctrl+R no Discord. Ícone novo (o `trophy` da 1.5.0) não existe no app até alguém enviá-lo
no Developer Portal: sem isso, nem o link do CDN resolve, e o cartão sai sem o ícone pequeno. Envie
antes de publicar a versão (`docs/app-do-discord.md`).

**Ler o pipe do Discord numa thread trava a escrita.** O pipe é síncrono no Windows e serializa as
operações: o `discord_ipc.py` consulta com `PeekNamedPipe` em vez de deixar uma leitura pendurada.

**A barra de tarefas mostra o ícone do Python.** O programa roda no `pythonw.exe`, e sem um
AppUserModelID próprio o Windows agrupa as janelas sob o Python, mesmo com `iconbitmap` na janela.
O `__main__.py` chama `app_icon.set_app_id()` antes da primeira janela, e a bandeja põe o ícone com
`iconbitmap(default=...)` no `tk.Tk()` oculto, que vale para todas as janelas. Conferido capturando a
barra de tarefas: sem o ID, o ícone do Python; com ele, o pedal.

**A notificação "Saiu a versão X" não aparece.** A 1.1.0 achou a 1.2.0 um segundo depois de abrir e
o aviso não apareceu. O log mostrava "Versão nova disponível", e o item do menu existia. Duas corridas
na abertura podiam causar isso:
1. **O loop começava antes de a bandeja ligar o `app.on_update`.** O `__main__.py` iniciava a thread
   do loop, que já consulta o GitHub, antes de criar a `TrayUI`. Se a consulta terminava primeiro, o
   aviso ia para ninguém. Agora a bandeja é criada antes do loop e ainda anuncia, ao nascer, uma versão
   que já tenha sido achada.
2. **O ícone ainda não estava na bandeja.** O pystray põe o ícone numa thread própria, e
   `icon.notify()` antes disso some sem erro. A bandeja guarda as notificações até `icon.visible` ser
   verdadeiro.

Para conferir por captura de tela, capture o **monitor principal**: é nele que o Windows mostra as
notificações, e com dois monitores ele não precisa ser o da esquerda. Uma conferência foi dada como
"Windows bloqueando notificações" porque a captura era do outro monitor. O item do menu da bandeja não
depende de notificação.

**`Start-Process -Wait` não volta.** Ele espera também os filhos (o `pythonw` da bandeja). Não use para
abrir o programa em script.

**Teste que depende da data de modificação falha só às vezes.** A biblioteca de presets percebe preset
novo pela data da pasta, e o `PresetReader` pela data do arquivo. Numa máquina rápida, como a da CI,
duas gravações seguidas caem no mesmo instante e a data não muda: o teste passou quatro vezes e falhou
na release 1.0.0. Nos testes, avance a data com `os.utime` em vez de contar com o relógio.

**Teste da bandeja falha só às vezes com "Class already exists".** O `pystray` registra a janela de
cada ícone com um nome feito do endereço do objeto e nunca desfaz o registro. Um ícone novo que nasce
no endereço de um que foi jogado fora é recusado pelo Windows (WinError 1410); derrubou a CI da `main`
antes da 1.4.0. Nos testes, crie a bandeja com o `tray_ui` de `tests/bandeja.py`, que guarda os ícones
até o fim da rodada. No programa há um ícone só.

**Janela mais larga que o exemplo e sobra espaço vazio.** Os exemplos têm 960 px, mas a pessoa pode
alargar a janela. Na 1.4.1, o calendário (16 semanas de quadradinhos de 13 px) e as barras de 92 px
das listas tinham tamanho fixo e deixavam um vazio grande à direita numa janela de 1120 px; na 1.4.3, as
barras do gráfico (sempre 22 px) ficavam finas e espaçadas em tela cheia. Faça a peça crescer com a
largura e confira em 860, 960, 1120 e 1920 px (`tests/test_stats_page.py`). Para o tamanho padrão não
mudar, a peça só cresce a partir da largura que tem nele (`CHART_W_BASE` no gráfico). O Painel
é a exceção: em tela cheia ele é ampliado por igual e, se tiver mais painéis, põe mais lado a lado
(`DashboardPage._fit`, `DESIGN.md`). Painel novo entra no `_panels`, não desenhado à parte. Os textos
medem um tico diferente em cada escala, então ele mede a altura de novo na escala ampliada.

**A janela fica borrada ou com o texto pequeno em 125 % ou 150 %.** Tudo é desenhado em pixels de tela:
as medidas do `ui_kit` são lógicas (as dos exemplos, numa janela de 960 × 640) e o `Painter` multiplica
pela escala do Windows. Não desenhe com tamanhos fixos em pixels de tela, e confira em mais de uma
escala (`tests/test_stats_page.py` desenha em 1×, 1,25×, 1,5× e 2×).

**A janela fica pequena no segundo monitor.** Cada monitor pode ter uma escala. O programa é DPI aware por monitor, então o Windows não
amplia o desenho, e o `winfo_fpixels` do Tk continua o do monitor principal (medido). Quem acerta é o
`_check_scale` do `main_window.py`, com a pessoa já tendo soltado a janela. Não guarde a escala fora do `MainWindow.scale`: ela muda com
a janela aberta. E, ao pedir um tamanho ou lugar novo, chame `update_idletasks()` em seguida: se o `-topmost` mudar antes de o Tk
aplicar o pedido, ele se perde (medido também).

**A janela cresce duas vezes ao trocar de monitor.** Movida por código, ela chega com o tamanho de antes; arrastada com o mouse, o
Windows a aumenta no caminho (medido), e o programa aumentava de novo: 960 virava 1500, e não 1200. O dono do projeto achou no primeiro arrasto; o teste, que movia
por código, não. O tamanho novo sai do que foi guardado antes da troca (`_wanted`), nunca do que a janela tem na hora.

**A prévia dos Ajustes mostra uma coisa e o Discord outra.** A prévia monta os cartões com as mesmas
funções que mandam a atividade (`build_cards` e `build_activity`); não escreva uma segunda versão das
regras só para a tela. Um botão com link inválido, por exemplo, some da prévia porque o
`build_activity` o descarta.

**Opção mudada na janela e o loop não percebe.** O loop só reaplica idioma, DAWs e o reenvio do cartão
quando o `config.json` muda no disco ou quando a janela avisa. A janela grava com `Config.update`, que avisa; o
`Config.set` não avisa.

**A lista de opções não fecha com o clique fora.** A lista (Jogando/Ouvindo, Pausar) é uma janela à
parte com `grab_set`, e o Tk manda para ela todo clique na janela do programa. O clique fora chega à
janela da lista, não ao desenho dentro dela, e com o x e o y do evento zerados. Até a 1.4.2 o clique era
tratado só no desenho, e o clique fora se perdia. Trate o clique na janela da lista, pelas coordenadas
de tela (`x_root`, `y_root`). O `MenuTest` de `tests/test_main_window.py` gera esse clique.

**A página desce e deixa um vazio em cima.** Com a área de rolagem (`scrollregion`) menor que o `Canvas`, o Tk deixa rolar a sobra, para
os dois lados. Só aparece numa página curta ou numa janela grande: passou pelas telas de exemplo, que são imagens, e foi achado pelo dono do
projeto. A área nunca é menor que a janela, e o `ScrollTest` gira a rodinha numa página curta. Confira a página vazia também.

**O duplo clique aperta o botão seguinte.** Muita gente dá dois cliques em tudo. Se o primeiro muda a página, o segundo cai no que
apareceu no mesmo lugar: "Guardar" fecha o quadro da música, e ali embaixo pode ficar o "Apagar" ou o "Deixar palco pronto" de outra. O
`_view_press` do `main_window.py` ignora o segundo clique no mesmo ponto se ele cairia num botão diferente. O botão que pede confirmação
ainda põe "Cancelar" onde estava, para quem clica mais devagar.

**Um desenho por cima da página: os campos de texto furam, e a imagem apagada dá erro.** O `tk.Entry` é uma janela e fica na frente de
qualquer desenho do `Canvas`: por isso abrir a anotação de uma música fecha o quadro aberto. E, se o `PhotoImage` de um item escondido
for jogado fora, o próximo `itemconfigure` desse item dá "image doesn't exist": tire a imagem do item junto (`_hide_sheet`).

**"Hoje" não é `date.today()`.** O dia de prática vira de madrugada (`day_turn_hour`, 4 h por padrão): à 1 h
da manhã, "hoje" ainda é ontem. Para meta, sequência, gráfico e conquistas de dias, use `Stats.today()`,
`Stats.seconds_on()` e `day_totals(sessões, hora)`; com `date.today()`, a meta zera à meia-noite no meio da
sessão. O campo `days` gravado na sessão é do relógio, então não o some direto. Só o que fala de data e
hora de verdade usa o relógio: Coruja, Natal, sexta-feira 13 e o "hoje, 20:15" das sessões recentes.

**"Acesso negado" ao gravar um arquivo de `dados\`.** No Windows, o `os.replace` falha se outra thread estiver
com o arquivo aberto, mesmo só lendo. A janela copia e restaura enquanto o loop salva a cada minuto: quem lê
ou troca o `stats.json`, o `conquistas.json` ou o `repertorio.json` fora do loop segura o `file_lock` do `Stats`, do
`AchievementTracker` e do `Repertoire`. A mesma trava impede o loop de gravar o histórico antigo por cima do restaurado.

**O histórico recomeçou do zero, sem arquivo estragado nenhum.** Até a 1.6.0, qualquer erro ao abrir o
`stats.json` era tratado como arquivo corrompido, inclusive um "Acesso negado" de um instante (antivírus,
OneDrive, Bloco de Notas). "Não consegui ler" não é "não existe": leia e grave pelo `files.py`, que tenta de novo,
e, se mesmo assim falhar, não grave por cima (`_unread` no `Stats` e no `AchievementTracker`). O mesmo vale para o
conteúdo: um campo com o tipo errado dá erro em toda volta do loop, então `clean_session` e o `_fit` do
`config.py` conferem os tipos na entrada.

**Nome de faixa ou de música no log.** O log é o que a pessoa manda quando pede ajuda, e o nome do que ela toca é
dela. O nome só sai do `live.py` para as `sessions` com o repertório ligado (`PresenceApp._playing_songs`), e nem ele nem
o conteúdo do `repertorio.json` entram numa mensagem de erro. O `stage.py` registra só o tipo do erro: a mensagem do Python
costuma trazer o caminho da faixa. O `test_names_never_reach_the_log` confere.

**Faixa aberta não é faixa tocando.** O Guitar Rig segura o arquivo da faixa até a pessoa trocar por outra, e reabre a última sozinho.
Quem diz que ela toca é o botão "Pre" da barra (âmbar), e quem decide o que vale é o `tape.py`: não use `loaded_tracks` direto para o
perfil nem para o tempo. O lugar do botão muda com o zoom do Guitar Rig, a escala do Windows e a lista de presets à mostra.

**A música perdeu o tempo que veio do preset.** O tempo por faixa é gravado pelo nome da faixa e só vira tempo de música ao
ler: juntar ou soltar uma faixa leva o tempo junto. O tempo por preset é o contrário, gravado já com o id da música: um
preset pode ser ligado depois a uma segunda música, e aí não dá mais para saber de quem era o tempo.

**O clique mandado para o Guitar Rig não faz nada.** A janela de fora ignora as mensagens de mouse; quem as recebe é a
janela filha (`GetWindow(hwnd, GW_CHILD)`). Se o `PostMessage` devolve 0 com o erro 5, o Guitar Rig está aberto como
administrador, e o Windows não deixa. Arrastar também não funciona: a velocidade, o tom e as marcas do trecho não mudam com
arraste, duplo clique nem rodinha mandados assim (medido). Por isso eles só entram pelo arquivo, com o Guitar Rig fechado.
E a rodinha em cima de um botão pode mudar o som da pessoa: role só na barra de rolagem.
O duplo clique precisa ir de uma vez, sem pausa: com 30 ms entre os cliques, em algumas rodadas ele carregava o preset e em outras
só selecionava a linha (medido; na que falhou, o mouse da pessoa estava em cima da janela).

**O Guitar Rig diz que o som não está salvo sem ninguém ter mexido.** Ao abrir, ele marca com * qualquer preset da pessoa, e só
o carregado depois disso fica sem. O palco pronto pergunta antes de trocar um som marcado, menos quando dá para ver que não há o que
perder: as setas de desfazer e refazer apagadas (`untouched`) e o som do arquivo igual ao do preset salvo (`is_saved`).

**Trocar o preset no `LastEditBuffer.tle` não é trocar o rack inteiro.** Afinador, Tape Deck e controles MIDI são da pessoa, não
do preset, e a Loop Machine fica no fim do rack quando o preset muda. O `gr7_edit.py` troca só o que o Guitar Rig troca (conferido
comparando com o que ele grava). O arquivo pode ter sobras de uma gravação maior depois do último bloco: não é defeito.

**A faixa existe e o Tape Deck não abre.** Um arquivo que por dentro é .wav e se chama .mp3 falhou no primeiro teste do dono do projeto,
pelo arquivo de estado e pela janela; o .wav de verdade abriu em seguida. O `track_problem` compara o começo do arquivo com o final do
nome, e avisa sem impedir: não medimos se o Guitar Rig recusa todos.

**O preset tem um nome no arquivo e outro por dentro.** Medido na biblioteca do dono do projeto: 18 de 1.607. O histórico guarda o de dentro, e
o índice da biblioteca é pelo nome do arquivo: um preset desses nunca pareceria tocado. O preset do dia pula os que não batem, e os
esquecidos só mostram os que a biblioteca acha.

**A planilha abre no Excel com tudo numa coluna só, ou com #NOME?.** O Excel separa as colunas pelo separador de lista do Windows (`;` em
português, `,` em inglês), e lê como conta o texto que começa com `=`, `+`, `-` ou `@`, como a anotação "- solo a 80 %". O `spreadsheet.py`
trata os dois; coluna nova com texto da pessoa passa pelo `_text`.

**"Organizar" apareceu como preset.** A janela do Windows de abrir e salvar arquivos é do processo do Guitar Rig, e pode ser maior que a
dele. O `main_window` do `live.py` pula as de diálogo (classe `#32770`); não pegue a maior janela do processo por outro caminho.

**Um mês com 78 presets.** Quem procura um som passa por dezenas, de poucos segundos cada, e o histórico guarda todos. Conta de presets usa
o `DISTINCT_SECONDS` (1 minuto), como nas conquistas, na Retrospectiva e na planilha.

**O preset tem o rack num formato um pouco diferente.** Os do Guitar Rig fecham as seções sempre com o mesmo recuo; os montados por outro
programa, não. Não conte com espaços ao procurar uma seção do XML.

**O Guitar Rig demora mais de 1 minuto para abrir.** Com o disco ocupado (um arquivo grande sendo extraído), a janela aparece e fica
parada. O `PrintWindow` espera junto, sem limite: pergunte antes com `SendMessageTimeout` (`GuitarRigWindow.responding`).

**Teste que falha só de madrugada.** Antes da virada (4 h), o tempo de agora é do dia anterior, e um teste que usa
`time.time()` com `date.today()` falha só nesse horário (na CI, que usa UTC, isso é das 21 h à 1 h no Brasil). Nos testes,
ponha a sessão ao meio-dia.

**Pausei e o cartão continuou no perfil.** O `_last_activity` do `app.py` não diz se há um cartão no perfil: ele
também é zerado para mandar o cartão de novo (pausa, opção mudada). Quem sabe é o `_on_profile`.

**Os testes mexiam no Discord de quem os rodava.** O `PresenceApp` dos testes se ligava no Discord aberto no
computador. O `tests/__init__.py` troca o `DiscordIPC` por um que nunca acha o Discord; o teste que precisa de um
põe o seu falso em `app.ipc`.

**O programa abre com o Windows e não aparece ícone.** Logo depois do login, a barra de tarefas pode ainda não
aceitar ícones, e o `pystray` desiste na primeira recusa. O `_put_icon` da bandeja insiste por 2 minutos.

**Conquista nova que sai sem aviso.** A janela pode abrir antes de o loop fazer a primeira conta das
conquistas. Se a página chamasse `check()`, as marcas novas ficariam registradas pela janela, e o loop
não as veria como novas: nada de aviso nem de cartão. As telas leem o `AchievementTracker.current()`,
que antes da primeira conta calcula sem registrar nada. Só o loop chama `check()` e `maybe_check()`.

**Fonte diferente no Windows 10.** A Segoe UI Variable só existe no Windows 11; no 10, o `ui_kit` usa a
Segoe UI comum. A Archivo é variável, e o Pillow recebe os eixos na ordem [peso, largura].

**Arquivo novo em `assets/` que não chega a quem atualiza.** O zip só leva o que está na `INCLUDE` do
`tools/empacotar.py`. A 1.4.0 saiu sem a fonte Archivo: no repositório e nos testes ela existia, e a
janela de quem atualizou usava a Segoe UI. O `tests/test_empacotar.py` confere que todo arquivo
versionado em `assets/` vai para o zip; arquivo novo fora de `assets/` que o programa lê também precisa
entrar na lista.

**Pasta com `[colchetes]` no nome e o instalador falha.** O PowerShell lê `[ ]` como filtro. Use `-LiteralPath`; no
`-WorkingDirectory` do `Start-Process`, que não tem essa opção, passe `[WildcardPattern]::Escape($Root)`.

**`.ps1` sem BOM estraga os acentos.** O PowerShell 5.1 lê UTF-8 sem BOM como ANSI. O `.editorconfig`
fixa `utf-8-bom` para `.ps1`.

## 8. Onde encontrar o resto

| Preciso de… | Está em |
|---|---|
| Como as peças conversam, threads, arquivos de dados | `docs/arquitetura.md` |
| Por que foi feito assim (OCR, IPC próprio, `dados\`, sem auto-update…) | `docs/decisoes.md` |
| Publicar uma versão | `docs/lancar-versao.md` |
| Refazer o app no Discord Developer Portal | `docs/app-do-discord.md` |
| Montar o ambiente, abrir PR | `CONTRIBUTING.md` |
| O visual: para quem é, cores, fontes, peças, telas aprovadas | `PRODUCT.md`, `DESIGN.md` e `.impeccable/surfaces/` |

> **Este arquivo é vivo.** Convenção nova ou armadilha nova entra aqui no mesmo Pull Request que a
> introduz. Se o código diverge deste documento, um dos dois está errado: descubra qual antes de seguir.
