# Decisões de arquitetura

Cada decisão com a situação, o que foi escolhido, as alternativas e o preço. Decisão nova entra no
fim, com o próximo número. Decisão que muda ganha um **adendo** com a data, em vez de ser apagada: o
motivo antigo explica o código antigo.

---

## D1. Cliente próprio para o pipe do Discord

**Situação.** O Rich Presence fala com o Discord desktop por um *named pipe* local
(`\\?\pipe\discord-ipc-N`), com quadros `<op u32><tamanho u32><JSON>`.

**Decisão.** Um cliente próprio (`discord_ipc.py`), em vez do `pypresence`.

**Por quê.** Controle dos campos novos (`type`, `status_display_type`, botões), da reconexão e dos
erros, sem depender do ritmo de outra biblioteca. O protocolo cabe em ~150 linhas.

**Preço.** Somos donos do protocolo: quando o Discord mudar, a correção é nossa. A leitura não pode
ficar pendurada numa thread (o pipe é síncrono e serializa leitura e escrita); usamos `PeekNamedPipe`.

## D2. Preset ao vivo por captura da janela e OCR do Windows

**Situação.** O Guitar Rig não tem API. O `LastEditBuffer.tle` só é gravado ao fechar, o título da
janela é sempre "Guitar Rig 7", e a interface Qt/QML não expõe o nome do preset para a acessibilidade.

**Decisão.** Capturar a janela com `PrintWindow` (funciona com ela atrás de outras), ler o topo com o
OCR nativo do Windows (`winrt`) e casar o texto com a biblioteca de presets, tolerando os erros típicos
do OCR.

**Alternativas.** Ler a memória do processo (frágil a cada atualização, e invasivo); observar o
arquivo (só muda ao fechar); pedir à pessoa que digite o preset (ninguém faria).

**Preço.** Minimizada, a janela não é desenhada, e fica o último preset lido. Sem os pacotes `winrt`, o
programa funciona só com o preset da abertura. O OCR custa pouco: uma captura a cada 5 segundos.

## D3. Dados na pasta do programa, não em `%APPDATA%`

**Situação.** O programa aberto pelo assistente (de dentro do app desktop do Claude, um pacote MSIX) e
o aberto pela pessoa liam `%APPDATA%` diferentes, porque o Windows redireciona o `AppData` de apps
empacotados. Resultado: "abro e não acontece nada".

**Decisão.** `dados\` dentro da pasta do programa. O `migrate.py` traz o que estava nos lugares antigos
na primeira abertura.

**Preço.** A pasta do programa precisa ser gravável (por isso o guia manda extrair em Documentos, e não
em Arquivos de Programas), e a atualização não pode apagar `dados\`.

## D4. Um app do Discord para todo mundo

**Decisão.** O Application ID do app "Guitar Rig 7" vem embutido no `config.py`. Quem instala não cria
nada no Developer Portal.

**Preço.** Se o app for apagado da conta de quem o criou, o programa para de funcionar para todos. As
imagens do perfil vivem nesse app. Como refazê-lo: [`app-do-discord.md`](app-do-discord.md).

## D5. A arte da Native Instruments fica fora do repositório

**Situação.** O logo do Guitar Rig é marca registrada da Native Instruments, e o repositório é público.

**Decisão.** O `tools/make_assets.py --locais` extrai o ícone do `Guitar Rig 7.exe` de quem instala,
durante a instalação. O `.gitignore` bloqueia esses arquivos, e o zip só leva arquivos versionados. Os
ícones pequenos (amp, pedal, fita…) são desenhados pelo próprio projeto e ficam versionados.

**Preço.** Sem o Guitar Rig no caminho padrão, a bandeja usa um círculo laranja.

**Adendo (2026-11-03): ícone próprio.** Com o logo do Guitar Rig na bandeja e nos atalhos, o GR7
Presence se confundia com o próprio Guitar Rig aberto ao lado, e a barra de tarefas mostrava o ícone do
Python. O programa ganhou um ícone próprio, um pedal de expressão vermelho desenhado em
`tools/icone_pedal.py` e versionado (`assets/gr7_presence.ico` e `.png`). Ele vale para a barra de
tarefas, as janelas, a bandeja e os atalhos. Com isso, o programa em uso não depende mais da arte da
Native Instruments, e o instalador não a extrai mais: o `make_assets.py --locais` fica só para refazer as
imagens do app do Discord, onde o perfil continua mostrando o logo do Guitar Rig 7.

**Adendo (2026-11-03): selo no lugar do pedal visto de cima.** Na barra de tarefas, o pedal desenhado em
código virava um retângulo vermelho com um bloco preto, difícil de reconhecer. O dono do projeto fez a
arte nova num gerador de imagens: um selo vermelho com o pedal de expressão branco, visto de lado. Ela
fica em `assets/gr7_presence_fonte.png`, e o `tools/icone.py` recorta o círculo e gera os tamanhos. Até
32 px, o pedal é ampliado dentro do selo, para não virar um risco fino.

**Adendo (2026-11-03): de volta ao pedal visto de cima.** Depois de usar a 1.3.0, o dono do projeto
comparou os dois ícones na própria máquina e ficou com o pedal visto de cima da 1.2.0. Voltam o
`tools/icone_pedal.py` e os arquivos do ícone daquela versão; o selo e a ferramenta que importava arte
de fora (`tools/icone.py`) saem. A correção do aviso de versão nova, que veio junto com o selo na
1.3.0, fica.

## D6. Distribuição como zip com instalador, não como executável

**Decisão.** Um zip com o código, um `instalar.bat` que cria o ambiente Python e instala as
dependências.

**Por quê.** Atualizações pequenas (~300 KB), código que quem usa pode ler, e nenhum executável
empacotado, do tipo que antivírus costumam marcar como suspeito.

**Preço.** Precisa de Python. O instalador oferece instalar o 3.11 pelo `winget`, com confirmação.

## D7. Aviso de versão nova, sem atualização automática

**Situação.** Quem usa precisa saber que saiu versão nova sem ficar olhando o GitHub.

**Decisão.** Uma consulta por dia à API pública de releases (`updates.py`). Achou versão maior: uma
notificação e um item no menu que abre a página da release. Quem usa baixa e instala.

**Alternativas.** Atualização automática (baixar e substituir os arquivos sozinho). Fica para depois:
código que se substitui sozinho precisa de verificação de integridade e de um caminho de volta, e um
erro ali quebra a instalação de todo mundo de uma vez.

**Preço.** A atualização tem três passos manuais (sair, extrair por cima, rodar o instalador).

**Adendo (2026-11-03): atualização com um clique.** O item do menu abre uma janela com o que muda e o
botão "Atualizar agora". As duas condições acima foram atendidas assim:

- **Integridade.** O zip só é baixado de uma release deste repositório e precisa bater com o sha256
  que a API do GitHub informa para o anexo. Não bateu, é apagado; nada é extraído.
- **Caminho de volta.** O `tools/atualizar.py` guarda os arquivos que vai trocar em
  `dados\atualizacao\anterior` antes de extrair. Se o instalador falhar (ou qualquer outro passo), devolve
  esses arquivos, apaga os que a versão nova criou e reabre a versão anterior.
- **Quem troca os arquivos é o atualizador da versão instalada**, copiado para a pasta temporária, e não o
  que vem no zip: um zip defeituoso não decide como ele mesmo é instalado.
- **O atualizador espera o programa fechar e usa só a biblioteca padrão.** Enquanto o programa roda, os
  `.pyd` do `psutil` e do `Pillow` ficam presos e o `pip` não consegue atualizá-los.
- **Nunca toca em `dados\` nem em `.venv\`**; um zip com caminho fora do lugar é recusado inteiro.

Testado de ponta a ponta numa cópia instalada, com um servidor local no papel do GitHub: 1.0.0 → 1.1.0
instalou e reabriu; 1.1.0 → 1.2.0 com o instalador quebrado de propósito voltou sozinho para a 1.1.0.

**Preço que fica.** O `pip` pode ter atualizado dependências antes da falha, e elas não voltam (o código
antigo continua funcionando com versões mais novas das mesmas bibliotecas). Arquivos que uma versão
nova deixou de usar não são apagados, como acontecia ao extrair o zip por cima.

## D8. Testes com arquivos sintéticos

**Situação.** Os primeiros testes usavam um `LastEditBuffer.tle` real e um preset de fábrica da Native
Instruments, que não podem ir para um repositório público.

**Decisão.** `tests/sinteticos.py` gera `.tle` e `.ngrr` com dados inventados. O
`test_instalacao_real.py` confere o leitor contra os presets de fábrica de verdade e é pulado onde o
Guitar Rig não está instalado (como na CI).

**Preço.** A CI não vê arquivos reais. Antes de uma release, rode os testes numa máquina com o Guitar
Rig.

## D9. Interface desenhada com o Pillow, sem biblioteca de interface

**Situação.** As janelas eram Tkinter puro (blocos planos, sem cantos arredondados nem gráficos), e as
configurações eram um `config.json` aberto no Bloco de Notas, difícil para quem não é programador.

**Decisão.** Em 2026-11-07 o dono do projeto viu exemplos de quatro direções visuais e escolheu a
"Palco", com o pedido de ficar exatamente como nos exemplos. A janela principal (`main_window.py`) tem
uma barra lateral e uma página por assunto; cada página se desenha inteira numa imagem do Pillow
(`ui_kit.py`), e o Tkinter só mostra a imagem, rola e repassa os cliques. Os títulos usam a fonte
Archivo (licença OFL), que vai junto em `assets/fonts`. O contrato visual está em `PRODUCT.md` e em
`.impeccable/surfaces/`.

**Alternativas.** HTML numa janela (pywebview): liberdade total, mas acrescenta pywebview e pythonnet,
depende do WebView2 do Windows e muda a base da bandeja. CustomTkinter: uma dependência pequena, com
visual mais padrão. Tkinter com widgets comuns: sem cantos suaves, degradês nem a fonte dos exemplos.

**Preço.** Texto desenhado em imagem não pode ser selecionado nem lido por leitores de tela. Os campos
de texto (Ajustes) vão precisar de widgets do Tkinter por cima da imagem. A página se redesenha inteira a
cada 10 segundos e a cada clique, em algumas dezenas de milissegundos. O zip cresce uns 650 KB por causa
da fonte.

## D10. Conquistas em níveis, calculadas do histórico e registradas para sempre

**Situação.** Havia 5 conquistas fixas, calculadas na hora a partir do `stats.json` e mostradas só nas
Estatísticas. O dono do projeto pediu, em 2026-11-08, um sistema completo: muito mais conquistas, aviso
quando uma sai, cartão no Discord, conquistas secretas, pontos e nível.

**Decisão.**
- **Níveis.** As conquistas em escada (horas, dias seguidos, presets diferentes…) são uma família com
  níveis (Bronze, Prata, Ouro, Platina, Diamante), escolha do dono do projeto entre "níveis" e "cada
  marca separada". São 35 conquistas e 102 marcas, num catálogo de dados (`achievements.CATALOG`).
- **Calculadas do histórico.** O motor (`achievements.py`) lê as sessões e acha o dia em que cada marca
  foi alcançada. Assim a data é a de verdade, mesmo para o que foi conquistado antes da versão que
  trouxe o sistema.
- **Registradas para sempre.** O `AchievementTracker` guarda as marcas em `dados\conquistas.json`. Uma
  conquista não volta atrás quando a meta diária muda (as de meta usam a meta de hoje, como no painel)
  nem quando o `stats.json` se perde. O registro também garante um aviso só por marca, mesmo reiniciando.
- **Primeira vez em silêncio.** Na primeira conta (sem arquivo), o que o histórico já tinha entra como
  visto, sem uma enxurrada de avisos; fica só o número (`first_run_count`) para um aviso único.
- **Dados novos.** Quatro conquistas usam o que as sessões só gravam a partir da 1.5.0 (preset próprio,
  gênero, fonte e faixa do Tape Deck); elas contam dali em diante.

**Alternativas.** Guardar só o registro, sem refazer a conta: perderia as datas do que veio antes e
dependeria de o programa estar aberto na hora. Refazer a conta sem registro: a conquista poderia sumir
com uma meta mais alta, e não daria para saber o que já foi avisado.

**Preço.** A conta passa por todas as sessões a cada minuto: cerca de 25 ms com cinco anos de prática
diária (`tests/test_achievements.py` confere com folga). Mudar uma marca do catálogo muda o que conta
dali em diante, mas não tira o que já foi registrado.

## D11. O dia de prática vira de madrugada

**Situação.** O programa contava o dia do relógio. Uma sessão das 23 h às 2 h virava dois dias: cada um
podia ficar sem a meta, e a sequência quebrava quando uma noite começava antes da meia-noite e a seguinte,
depois. Acontece com todo mundo que toca à noite.

**Decisão.** Em 2026-12-24, o dia de prática passou a virar às 4 h para todo mundo, com a hora nos Ajustes
(meia-noite ou de 3 h a 6 h). O dono do projeto comparou os horários com um histórico real: às 5 h, quem
toca perto dessa hora tem a sessão contada na noite anterior e perde o dia seguinte.
- **A conta é feita ao ler.** O `stats.json` continua com o total de cada dia do relógio, e o
  `stats.practice_days` separa o trecho antes da virada. Mudar a hora refaz todo o histórico, e uma versão
  antiga do programa lê o arquivo sem problema.
- **Conquistas.** As de dias usam o dia de prática; as de data e hora usam o relógio. As marcas já
  registradas são permanentes (D10), então juntar noites não tira nenhuma.

**Alternativas.** Gravar o dia de prática na sessão: prenderia o histórico à hora escolhida no dia. Deixar
desligado por padrão: quem mais precisa não saberia que existe.

**Preço.** Os números de quem já usa mudam ao atualizar, e o `CHANGELOG.md` avisa. A sessão que passa pela
hora da virada é dividida na proporção do relógio, porque o arquivo não guarda minuto a minuto.

## D12. Cópias de segurança em zip, com uma segunda pasta que a pessoa escolhe

**Situação.** Meses de prática e de conquistas ficavam só em `dados\`, dentro da pasta do programa (D3).
Apagar a pasta, trocar de PC ou estragar o arquivo levava tudo.

**Decisão.** O programa faz uma cópia por dia em que algo mudou, num zip com os três arquivos de quem usa.
- **Em `dados\copias\`, sempre.** Protege de arquivo estragado e de restaurar a data errada.
- **Na segunda pasta, se a pessoa escolher uma.** É a que protege de perder a pasta do programa. O programa
  recusa uma pasta dentro da dele, não cria a pasta se o disco estiver desligado e leva depois o que faltou.
- **Restaurar é em três passos:** conferir a cópia inteira, copiar o estado de agora e só então trocar.
- **Cópia igual à última não é feita,** e arquivo estragado não entra: as duas coisas empurrariam cópias boas
  para fora da lista.

**Alternativas.** Gravar também em `%APPDATA%` ou em Documentos sem perguntar: volta ao problema do D3 e
espalha arquivos pelo PC da pessoa. Enviar para a nuvem: exigiria conta e tiraria os dados do PC.

**Preço.** Quem não escolhe a segunda pasta continua sem proteção contra perder a pasta do programa; a tela
diz isso. A cópia do dia é feita na primeira volta do loop, então a prática de hoje entra na de amanhã.

## D13. O repertório parte da faixa do Tape Deck e guarda o nome só de quem ligar

**Situação.** O programa somava o tempo por preset, e não por música. Muita gente não cria um preset com o nome da
música; quem toca junto com uma gravação abre a faixa no Tape Deck. Até a 1.6.0, o nome da faixa ia para o cartão do
Discord e não era guardado em lugar nenhum, de propósito.

**Decisão.** Uma página de músicas, que vem desligada, contada pela faixa do Tape Deck.
- **O nome da faixa só é gravado com o repertório ligado**, em `dados\`, e nunca vai para o log. Ao desligar, a pessoa
  escolhe entre guardar e apagar.
- **A pessoa é quem cria a música.** Faixa com 5 minutos ou mais vira sugestão, com "Adicionar" e "Ignorar". Entrar
  sozinha encheria a lista de faixas abertas por curiosidade.
- **Uma faixa é de uma música só; uma música pode ter várias faixas** (a normal e a mais lenta). O tempo por faixa é
  guardado cru e somado ao ler, então juntar e soltar refaz a conta.
- **O preset conta só sem faixa aberta, e só se estiver ligado a uma música.** Ligado a duas, o programa não chuta.

**Alternativas.** Contar pelo nome do preset: não serve para quem não cria presets por música. Reconhecer a música pelo
som: exigiria captar o áudio e consultar um serviço.

**Preço.** Reconhecer que a faixa está tocando depende da tela (D15). Antes de ligar não há histórico por música, e o tempo que um preset somou para uma música apagada não volta.

## D14. O palco pronto troca na janela com o Guitar Rig aberto e no arquivo com ele fechado

**Situação.** Para tocar uma música, a pessoa procura o preset, abre a backing track no Tape Deck e acerta velocidade e tom,
toda vez. O dono do projeto pediu um botão por música que fizesse isso, sem ficar reabrindo o Guitar Rig. Muita gente toca com
um vídeo do YouTube em vez do Tape Deck.

**Decisão.** Dois caminhos, porque nenhum serve sozinho.
- **Aberto, na janela.** Cliques mandados à janela trocam o preset e a faixa em cerca de 5 segundos, com a música seguinte já
  soando. Velocidade, tom e trecho não respondem a cliques mandados assim: o programa lê o que está na tela e diz o que falta.
- **Fechado, no arquivo.** O Guitar Rig abre como diz o `LastEditBuffer.tle`, e aí tudo entra, inclusive os ajustes.
- **Só com o clique da pessoa,** e perguntando antes de trocar um som marcado como não salvo: o Guitar Rig não pergunta.
- **Cada passo é conferido, e na dúvida ele para.** Um clique no lugar errado mudaria o som de alguém.
- **Uma cópia do arquivo antes de cada troca,** e nada é gravado se ele não tem a forma conhecida.

**Alternativas.** Reabrir sempre: mais simples, mas corta o som por vários segundos a cada música. Trocar de preset por MIDI: a
pessoa teria de configurar uma porta virtual e um mapa de presets no Guitar Rig. Tocar a faixa no próprio programa: ela não
passaria pelos controles do Tape Deck, e o programa viraria um tocador.

**Preço.** Os cliques dependem do desenho da janela do Guitar Rig 7; uma versão que mude o lugar dos botões faz o palco parar com
um aviso, até o programa ser atualizado. Só funciona no programa Guitar Rig 7, não no plugin. Com o vídeo, o programa não sabe se
ele está tocando: conta o tempo enquanto a música continua sendo a do palco.

## D15. Uma faixa aberta só vale tocando, e uma pausa vale por 5 minutos

**Situação.** O Guitar Rig segura a faixa aberta até a pessoa trocar por outra, e reabre a última. O programa só via a faixa aberta:
uma esquecida ficava no perfil e somava tempo com a pessoa estudando outra música. Aconteceu com quem usa o programa.

**Decisão.** A cor do botão do Tape Deck na barra do Guitar Rig diz se a faixa toca: âmbar, está tocando (`live.deck_playing`).
O `tape.py` decide a partir disso.
- **Tocando, vale com qualquer preset.** É o sinal mais forte que há.
- **Parada, vale por 5 minutos,** porque parar para repetir um trecho também é praticar aquela música.
- **Parada e com um preset que não é da música, sai na hora.** Só com o repertório ligado e um preset na música: sem isso, trocar do
  limpo para o solo tiraria a música certa.
- **A que o Guitar Rig reabriu espera o play.** Ninguém escolheu tocá-la hoje.
- **A música com a faixa esquecida não conta pelo preset dela,** senão a regra não valeria para quem usa o palco pronto.
- **Sem conseguir ver, vale o que foi visto por último** (minimizado) ou, se nunca deu para ver (sem o OCR), a faixa aberta.

**Alternativas.** Ouvir o som do Guitar Rig: com ASIO, que é como quase todo mundo toca, ele não passa pelo Windows. Ler o tempo que
anda no Tape Deck: some quando o rack rola ou o Tape Deck está escondido, e a barra não. Esconder o Tape Deck também para o som
(conferido pelo dono do projeto): o botão apagado quer mesmo dizer parada.

**Preço.** Depende do desenho da janela, como o palco pronto (D14). Se o botão mudar de lugar, o programa volta a contar a faixa
aberta. E ele vê a faixa, não a guitarra: tocando sozinha, ela conta.

## D16. O programa sugere um preset e o abre, mas só do instrumento da pessoa e só com o clique dela

**Situação.** O Guitar Rig traz mais de mil presets, e a maioria nunca é aberta. A primeira ideia do preset do dia era só mostrar um nome;
com o palco pronto (D14), o programa passou a saber abrir o preset. Mas mais de um terço da biblioteca é de bateria, teclado, voz e
sequências: sorteada às cegas, a sugestão não serviria para quem está com a guitarra na mão.

**Decisão.**
- **Só presets do instrumento mais tocado.** O preset diz para qual som de entrada foi feito, e o histórico guarda com qual a pessoa toca.
- **Só os nunca tocados,** um por dia de prática, o mesmo até o dia virar. "Sugerir outro" troca, e o recusado não volta no mesmo dia.
- **Abrir é um clique, com as regras do palco pronto:** pergunta antes de trocar um som não salvo e confere na tela.
- **Vem desligado,** como tudo o que aparece sozinho.

**Alternativas.** Sugerir pelo gosto da pessoa (o estilo mais tocado): prenderia quem toca no que ela já conhece. Um aviso do Windows com
o nome: mais uma interrupção para quem abriu o programa pelo perfil no Discord.

**Preço.** Presets com o nome de dentro diferente do nome do arquivo ficam de fora: não daria para saber que foram tocados.
