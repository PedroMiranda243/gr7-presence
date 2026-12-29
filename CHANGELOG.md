# Histórico de versões

As mudanças que quem usa percebe, da mais nova para a mais antiga. O formato segue o
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e as versões seguem o
[SemVer](https://semver.org/lang/pt-BR/): `MAIOR.MENOR.CORREÇÃO`.

O texto de cada versão vira a descrição da release no GitHub (`tools/notas_da_versao.py`). Cada Pull
Request que muda algo visível escreve aqui, em **Não lançado**.

## [Não lançado]

## [1.8.0] - 2026-12-29

O que os números contam: a que horas você toca, o que ficou esquecido, um resumo de cada mês e de cada ano, e o histórico inteiro
numa planilha.

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.8.0** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- Suas estatísticas e opções continuam guardadas na pasta `dados`, que a atualização não toca.

### Novidades
- **Retrospectiva.** O botão novo no alto das **Estatísticas** abre um mês ou um ano: quanto você tocou, a comparação com o anterior, a
  maior sequência de dias, a maior sessão, os presets novos, o som mais tocado e as conquistas que saíram. As setas passam de um mês
  para o outro.
- **Horários em que você toca.** Um mapa da semana, hora por hora, com uma frase que diz o seu horário preferido. Ele segue o período
  escolhido no alto da página, e a noite que passa da meia-noite fica no dia em que começou.
- **Faz tempo que você não toca.** Até 4 presets que você já tocou bastante (10 minutos ou mais) e não abre há 30 dias ou mais. O botão
  **Tocar** abre o preset no Guitar Rig.
- **Preset do dia.** Um preset que você nunca tocou, sugerido no Painel uma vez por dia, do instrumento que você mais toca. Dá para abrir ali
  mesmo ou pedir outro. Vem desligado: ligue em **Ajustes › Extras**.
- **Exportar planilha.** Nas sessões recentes, um clique salva o seu histórico inteiro num arquivo que o Excel abre: uma linha por sessão,
  com o dia, as horas, os presets, o amplificador e a sua anotação. Com o repertório ligado, a música também. As planilhas ficam em
  `dados\planilhas`, e uma nova nunca substitui a anterior.

Na planilha e na Retrospectiva, um preset conta a partir de 1 minuto, como nas conquistas: os que você só abriu enquanto procurava um
som ficam de fora.

Ao abrir um preset por um desses botões, o programa pergunta antes se o som aberto não estiver salvo, e a faixa do Tape Deck continua
onde estava. Funciona no programa Guitar Rig 7, não no plugin dentro de uma DAW.

### Correções
- **"Organizar" no lugar do preset.** Com a janela do Windows de abrir ou salvar arquivos maior que a do Guitar Rig, o programa lia os
  botões dela como o nome do preset.

## [1.7.0] - 2026-12-27

As suas músicas no programa: quanto tempo você passou em cada uma e, num clique, o Guitar Rig pronto para tocar. O repertório
vem desligado; sem ele, a principal mudança é na faixa do Tape Deck, que agora só aparece no perfil quando está tocando.

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.7.0** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- Suas estatísticas e opções continuam guardadas na pasta `dados`, que a atualização não toca.

### Novidades
- **Repertório: as suas músicas e quanto tempo você passou em cada uma.** É uma página nova, que vem desligada; ligue nela
  mesma ou em **Ajustes › Extras**. O programa pega o nome da faixa que toca no Tape Deck e soma o tempo dela. Com 5
  minutos tocando, a faixa aparece para você adicionar ou ignorar.
  - Cada música é um cartão, com o tempo de prática, a situação (aprendendo ou pronta), o preset e a backing track dela. Os
    botões **Editar** e **Apagar** ficam no próprio cartão. Dá para guardar também uma anotação: o cartão ganha um
    ícone, e um clique nele abre o texto ali mesmo. Com uma música em edição, clicar na aba **Repertório** ou sair
    para outra fecha e guarda.
  - Os cartões vêm em páginas de 4 (8 em tela cheia), com **Anterior**, os números e **Próxima**.
  - Duas versões da mesma faixa (a normal e a mais lenta, por exemplo) podem ser uma música só.
  - Toca sem faixa? Crie a música em **Nova música** e ligue um preset: sem faixa aberta, o tempo com ele conta para ela.
  - Só conta a partir do dia em que você ligar.
  - **Deixar palco pronto.** Em **Montar o palco** ou em **Editar**, escolha o preset e a backing track da música: um arquivo
    do seu PC ou o link de um vídeo. Depois, um clique em **Deixar palco pronto** abre o Guitar Rig já com os dois. Com ele aberto, o programa
    troca o preset e a faixa ali mesmo, sem fechar nada.
    - Com um arquivo, dá para guardar também a velocidade, o tom e o trecho que repete. Eles entram sozinhos quando o Guitar
      Rig está fechado. Com ele aberto, o programa avisa o que falta ajustar.
    - Com um vídeo, ele abre no navegador, e o tempo conta para essa música enquanto você está num preset dela. Noutro preset, ele
      para; de volta ao dela, continua.
    - O programa pergunta antes de trocar um som que você não salvou, e só mexe no Guitar Rig quando você clica. Antes
      de abrir, ele guarda uma cópia de como o Guitar Rig estava, em `dados\guitar-rig`.
    - Funciona no programa Guitar Rig 7, não no plugin dentro de uma DAW.
  - Os nomes ficam só no seu PC, na pasta do programa e nas suas cópias de segurança. Ao desligar, você escolhe se guarda
    ou apaga.
- **Músicas mais tocadas nas Estatísticas.** Com o repertório ligado, elas aparecem ao lado dos amplificadores, no período
  que você escolher (14 dias, 16 semanas ou tudo).
- **Anotações da sessão.** Nas sessões recentes das Estatísticas, o botão **Anotar** abre um campo para escrever o que você
  praticou ou onde parou. Funciona mesmo com o repertório desligado.
- **As cópias de segurança levam as músicas também.** Uma cópia feita antes desta versão não tem músicas; restaurar uma
  delas deixa as suas como estão.
- **A faixa do Tape Deck só vale quando está tocando.** Antes, bastava estar aberta: uma faixa esquecida ficava no seu perfil e
  somava tempo enquanto você tocava outra coisa. Agora o programa vê se ela está tocando.
  - Numa pausa, ela continua no perfil e contando por 5 minutos, para você repetir um trecho. Depois sai, e volta sozinha no play.
  - Pausada, ela sai na hora se você trocar para um preset que não é da música, com o repertório ligado e um preset nessa música.
  - A faixa que o Guitar Rig reabre sozinho, da última vez que você tocou, só aparece quando você der play.
  - Com o Guitar Rig minimizado, vale o que o programa viu por último.
- **A janela abre um pouco mais alta,** para uma página de músicas caber inteira sem rolar. Numa tela pequena, ela se ajusta ao espaço que há.

### Correções
- **A janela se ajusta ao monitor em que está.** Com dois monitores em escalas diferentes (100 % e 125 %, por exemplo), ela ficava
  com os textos e os botões menores do que deviam num deles. Agora ela muda de tamanho sozinha quando você a leva para o
  outro, e também se você mudar a escala do Windows com ela aberta.
- A rodinha do mouse não empurra mais a página para baixo quando ela já cabe inteira na janela, o que deixava um vazio em cima.
- O preset não aparece mais entre colchetes, como "[Nome]", logo depois de abrir o Guitar Rig. Acontecia quando ele tinha sido
  fechado com o som marcado com * (não salvo).
- Em **Ajustes**, o texto embaixo da prévia do cartão não sai mais cortado num monitor de 125 % com 5 cartões no rodízio.

## [1.6.1] - 2026-12-25

Uma revisão do programa inteiro, da instalação à atualização. Nenhuma tela mudou de lugar.

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.6.1** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- Suas estatísticas e opções continuam guardadas na pasta `dados`, que a atualização não toca.

### Correções
- **Pausar tira mesmo o cartão do seu perfil.** Antes, o último cartão continuava lá durante a pausa.
- **As suas estatísticas ficam mais protegidas.** Se outro programa (o antivírus, o OneDrive) segurasse o
  arquivo bem na hora em que o GR7 Presence abria, o histórico podia recomeçar do zero. Agora ele espera, tenta
  de novo e nunca grava por cima do que não conseguiu ler.
- **Uma sessão não vira mais duas** quando o GR7 Presence reinicia, ou se atualiza, com o Guitar Rig aberto.
- **O perfil não para se o disco encher** ou se um arquivo ficar preso: o programa segue e tenta gravar de novo.
- **Abrir pelo atalho com o programa já aberto mostra a janela.** Antes não acontecia nada.
- **O ícone aparece mesmo com o Windows ainda carregando.** Aberto junto com o Windows, o programa às vezes
  ficava rodando sem ícone perto do relógio.
- **Se o programa não conseguir abrir, ele diz por quê,** numa mensagem na tela.
- **O aviso de versão nova chega no mesmo dia.** Se o computador ligava sem internet, a próxima consulta era só
  no dia seguinte; agora é em 15 minutos.
- **A atualização não esquece o download** se você fechar a janela no meio, não fica presa em "Baixando" e
  explica os erros com palavras simples.
- **Os Ajustes guardam o que você acabou de digitar** nos botões do perfil, mesmo fechando a janela em seguida.
  Uma opção mudada também não se desfaz mais sozinha, o que podia acontecer de vez em quando.
- **Um erro ao editar o `config.json` à mão não estraga mais nada.** Uma opção escrita errado volta ao padrão, e
  o que você escreveu fica guardado ao lado, em `config.corrompido-<número>.json`.
- **O Painel diz a verdade sobre o Discord** quando o Guitar Rig está fechado: ele podia aparecer como fechado
  estando aberto.
- **Sair dos Ajustes não mostra mais a outra página espremida** por um instante.
- **Em inglês, o botão do perfil também fica em inglês,** se você não tiver mudado o texto dele.
- **Instalação:**
  - Rodar o `instalar.bat` de dentro do zip, sem extrair, agora explica o que fazer.
  - Se o programa estiver aberto, o instalador pergunta se pode fechar.
  - Se o Python do computador foi trocado ou desinstalado, o instalador refaz o ambiente do programa.
  - Pastas com `[colchetes]` no nome funcionam.

## [1.6.0] - 2026-12-25

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.6.0** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- **Os seus dias seguidos e a meta podem mudar de número,** porque o dia agora vira às 4 h e o histórico
  é recontado. Pode sair um aviso de conquistas novas por causa disso. Suas estatísticas e opções continuam
  guardadas na pasta `dados`, que a atualização não toca.
- **Depois de atualizar, vale a pena** abrir **Ajustes › Cópia de segurança** e escolher uma segunda pasta.

### Mudanças
- **Quem toca de madrugada não perde mais a sequência.** O dia agora vira às 4 h, e não à meia-noite: tocar
  das 23 h às 2 h conta como uma noite só, na meta, nos dias seguidos, nos gráficos e nas conquistas de
  dias. As conquistas de data e hora, como Coruja e Sexta-feira 13, continuam seguindo o relógio.
  - **Os seus números podem mudar,** porque o histórico inteiro é recontado. Nada do que está gravado é
    alterado, e nenhuma conquista que você já ganhou se perde.
  - **Prefere como era?** Em **Ajustes › Prática › O dia vira às**, escolha **Meia-noite** ou outra hora.
- **Cópia de segurança das suas estatísticas.** O programa guarda sozinho uma cópia por dia em que algo
  mudou, com as estatísticas, as conquistas e os ajustes. Ficam as 14 últimas e uma por mês. Em **Ajustes ›
  Cópia de segurança** você também pode:
  - **Copiar agora.**
  - **Escolher uma segunda pasta,** no OneDrive ou em outro disco. Recomendado: é ela que salva o seu
    histórico se a pasta do programa se perder.
  - **Restaurar** uma cópia pela data. O que está valendo vira uma cópia antes, então dá para desfazer.
- **Meta da semana.** Além da meta diária, dá para ter uma meta de horas por semana, em **Ajustes ›
  Prática**. Ela aparece como uma segunda barra no Painel. Vem sem meta.
- **Extras, uma seção nova nos Ajustes.** São avisos para quem quiser, todos **desligados**:
  - **Resumo da semana:** no começo da semana, quanto você tocou na anterior, a comparação e as conquistas.
  - **Lembrete da meta:** na hora que você escolher, quanto falta para a meta do dia.
  - **Lembrete de descanso:** depois de um tempo seguido com o Guitar Rig aberto.

## [1.5.0] - 2026-11-08

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.5.0** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- **As conquistas contam o que você já tocou.** Na primeira abertura depois de atualizar, elas são
  calculadas a partir das suas estatísticas, cada uma com o dia em que você chegou lá, e sai um aviso
  só dizendo quantas você já tem. Suas estatísticas e opções continuam: elas ficam na pasta `dados`,
  que a atualização não toca.
- **Vindo da 1.3.1 ou de antes,** esta versão traz também a interface nova da 1.4.0: uma janela só,
  com Painel, Estatísticas, Ajustes e Atualização, meta diária de prática, pausa de 1 hora, aviso de
  Guitar Rig minimizado e a primeira abertura.

### Mudanças
- **Conquistas: uma página nova, com 35 conquistas.** Ela fica na barra lateral e mostra o seu nível de
  músico, os pontos e a conquista mais recente. Cada conquista é uma medalha, em grupos como Prática,
  Constância, Timbres e Estúdio. As de níveis vão do Bronze ao Diamante, e a barra embaixo mostra
  quanto falta para o próximo. Há conquistas únicas e 5 secretas, que aparecem com "?" até você
  destravar. A linha do tempo mostra cada uma com o dia em que saiu, inclusive as que você já tinha
  antes desta versão.
- **Estatísticas: a linha de conquistas mudou.** Ela mostra as 5 mais recentes ou mais perto do
  próximo nível, e o **Ver todas** abre a página nova.
- **Aviso de conquista nova.** Quando sai uma conquista, aparece uma notificação do Windows com o que
  você fez e os pontos. Se saírem várias de uma vez, vem um aviso só. Na primeira vez depois de
  atualizar, um aviso diz quantas você já tinha, sem uma enxurrada.
- **A conquista no Discord por 24 horas.** Um cartão a mais entra no rodízio, com "🏆 Conquista: …".
- **Destaque no Painel e na barra lateral.** O Painel mostra a conquista nova, com o botão **Ver
  conquistas**, e a Conquistas ganha um ponto laranja na barra lateral até você abrir a página.
- **Ajustes, seção Prática:** três opções novas. **Avisar conquista nova** e **Mostrar conquista nova
  no perfil por 24 h** vêm ligadas. **Mostrar meu nível no perfil** vem desligada: ligada, o seu nível
  aparece quando alguém passa o mouse no ícone pequeno do tempo de prática e da conquista.
- **Algumas conquistas contam só daqui para a frente:** as que usam o gênero, o preset próprio, a
  guitarra ou o baixo e o Tape Deck. A página avisa quais são.

## [1.4.4] - 2026-11-07

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.4.4** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- **Vindo da 1.3.1 ou de antes,** esta versão traz também a interface nova da 1.4.0: uma janela só,
  com Painel, Estatísticas, Ajustes e Atualização, meta diária de prática, pausa de 1 hora, aviso de
  Guitar Rig minimizado e a primeira abertura. Suas estatísticas e opções continuam: elas ficam na
  pasta `dados`, que a atualização não toca.

### Mudanças
- **O Painel ocupa a tela em tela cheia.** Antes, numa janela maximizada, o nome do preset ficava num
  canto, o cartão no outro e a metade de baixo vazia. Agora o Painel é o mesmo desenho do tamanho
  padrão, ampliado por igual até ocupar a tela, com a lista do **Pausar** ampliada junto. No tamanho
  padrão nada muda.
- **Estatísticas: barras mais largas em tela cheia.** Numa janela maximizada, as barras do gráfico
  ficavam finas e muito separadas. Agora elas engordam com a largura, até o dobro. No tamanho padrão
  nada muda.

## [1.4.3] - 2026-11-07

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.4.3** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- **Vindo da 1.3.1 ou de antes,** esta versão traz também a interface nova da 1.4.0: uma janela só,
  com Painel, Estatísticas, Ajustes e Atualização, meta diária de prática, pausa de 1 hora, aviso de
  Guitar Rig minimizado e a primeira abertura. Suas estatísticas e opções continuam: elas ficam na
  pasta `dados`, que a atualização não toca.

### Mudanças
- **Estatísticas: a linha da meta passa na frente das barras,** em vez de sumir atrás delas.
- **Estatísticas: o tempo total mostra horas e minutos** ("13 h 12 min"), como o dos últimos 7 dias. Antes
  aparecia só "13 h".

### Correções
- **As listas de opções fecham com um clique fora delas.** A lista do tipo de atividade (Jogando,
  Ouvindo…) nos Ajustes e a do **Pausar** no Painel só fechavam escolhendo uma opção. Agora um clique
  em qualquer outro ponto da janela fecha a lista sem mudar nada.

## [1.4.2] - 2026-11-07

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.4.2** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- **Vindo da 1.3.1 ou de antes,** esta versão traz também a interface nova da 1.4.0: uma janela só,
  com Painel, Estatísticas, Ajustes e Atualização, meta diária de prática, pausa de 1 hora, aviso de
  Guitar Rig minimizado e a primeira abertura. Suas estatísticas e opções continuam: elas ficam na
  pasta `dados`, que a atualização não toca.

### Correções
- **Estatísticas sem espaço vazio em janela mais larga.** O calendário dos dias tocados mostra mais
  semanas até preencher o painel, e as barras de presets e amplificadores crescem até o tempo, em vez
  de sobrar espaço vazio.

## [1.4.1] - 2026-11-07

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.4.1** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- **Vindo da 1.3.1 ou de antes,** esta versão traz também a interface nova da 1.4.0: uma janela só,
  com Painel, Estatísticas, Ajustes e Atualização, meta diária de prática, pausa de 1 hora, aviso de
  Guitar Rig minimizado e a primeira abertura. Suas estatísticas e opções continuam: elas ficam na
  pasta `dados`, que a atualização não toca.

### Correções
- **Os títulos e os números grandes voltam à fonte Archivo**, a dos exemplos aprovados. O zip da 1.4.0
  saiu sem a fonte, e a janela usava a Segoe UI no lugar.

## [1.4.0] - 2026-11-07

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.4.0** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.
- Suas estatísticas e opções continuam: elas ficam na pasta `dados`, que a atualização não toca.

### Mudanças
- **Interface nova, numa janela só.** O GR7 Presence ganhou uma janela escura, com uma barra lateral e
  quatro páginas: Painel, Estatísticas, Ajustes e Atualização. **Abrir o GR7 Presence**, no menu da
  bandeja (ou um clique no ícone), abre a janela.
- **Painel:** o preset que está tocando, em destaque, com a cadeia do rack; o cartão que o Discord está
  mostrando agora, com o tempo e quando troca para o próximo; a meta do dia; e se o Discord, o Guitar
  Rig e a leitura da tela estão funcionando. Com o Guitar Rig fechado, ele mostra a última sessão.
- **Estatísticas com visual novo:** gráfico dos últimos 14 dias, com a luz na barra de hoje e a linha da
  meta, e também por semana (16 semanas) ou por mês; calendário dos dias tocados nas últimas 16
  semanas; presets, amplificadores e sessões recentes, com a sessão de agora marcada.
- **Conquistas:** 7 e 30 dias seguidos, 10 e 100 horas, e meta batida 5 dias na mesma semana.
- **Ajustes, no lugar do `config.json` no Bloco de Notas.** Tudo o que antes só dava para mudar no
  arquivo, com chaves, listas e campos. Do lado direito, a prévia mostra na hora como o seu perfil fica
  no Discord e como você aparece na lista de membros. As mudanças valem na hora, sem reiniciar. O
  `config.json` continua lá para quem preferir (Ajustes › Programa › Abrir config.json).
- **Meta diária de prática**, de 30 minutos no começo, e um **aviso do Windows quando você bate a
  meta** do dia.
- **Aviso quando o Guitar Rig é minimizado.** Minimizado, ele não mostra a tela, e o perfil fica parado
  no último preset lido; o aviso explica isso, uma vez por vez que você abre o Guitar Rig. Os dois
  avisos podem ser desligados nos Ajustes.
- **Pausar por 1 hora**, além de pausar até você voltar, no menu da bandeja e no Painel.
- **Menu da bandeja mais curto:** abrir a janela, pausar, atualizar quando sai versão nova e sair. A
  versão instalada, os registros e "Iniciar com o Windows" agora ficam em Ajustes › Programa.
- **Atualização dentro da janela**, com o que muda, o andamento do download e como funciona.
- **Primeira abertura:** na primeira vez, uma janela confere se o Discord, o Guitar Rig e a leitura da
  tela estão prontos, mostra como o perfil vai ficar e pergunta a meta diária e se o programa inicia
  com o Windows. Quem atualiza também vê essa janela, uma vez.
- **A janela funciona pelo teclado:** Tab e Shift+Tab andam pelos botões e chaves, Enter ou espaço
  acionam e as setas mexem no tempo de troca do cartão. Um contorno âmbar mostra onde você está.

## [1.3.1] - 2026-11-03

### Como atualizar
- **Da 1.1.0 em diante:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.3.1** ›
  **Atualizar agora**.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.

### Mudanças
- **O ícone volta a ser o pedal vermelho visto de cima**, o mesmo da 1.2.0, no lugar do selo da 1.3.0.
  A correção do aviso de versão nova continua.

## [1.3.0] - 2026-11-03

### Como atualizar
- **Da 1.1.0 ou da 1.2.0:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.3.0** ›
  **Atualizar agora**. O programa fecha, instala e abre de novo sozinho.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.

### Mudanças
- **Ícone novo: um selo vermelho com um pedal de expressão branco.** Ele fica mais fácil de reconhecer
  na barra de tarefas do que o pedal visto de cima da 1.2.0. Nos tamanhos pequenos, o pedal aparece
  ampliado dentro do selo.

### Correções
- O aviso "Saiu a versão X" não aparecia quando a versão nova era encontrada logo ao abrir o programa:
  ele era disparado antes de a bandeja estar pronta. Agora ele espera a bandeja e aparece.

## [1.2.0] - 2026-11-03

### Como atualizar
- **Da 1.1.0:** botão direito no ícone da bandeja › **⬆️ Atualizar para a versão 1.2.0** › **Atualizar
  agora**. O programa fecha, instala e abre de novo sozinho.
- **Da 1.0.0 ou de antes:** à mão. Botão direito na bandeja › **Sair**, extraia o zip **na mesma
  pasta**, substituindo os arquivos, e rode o `instalar.bat`.

### Mudanças
- **Ícone próprio: um pedal de expressão vermelho.** Ele aparece na bandeja, na barra de tarefas, nas
  janelas e nos atalhos do Menu Iniciar e da Inicialização, no lugar do logo do Guitar Rig, para não
  confundir os dois programas abertos ao mesmo tempo. O perfil do Discord continua com o logo do
  Guitar Rig 7.
- A barra de tarefas não mostra mais o ícone do Python quando uma janela do programa está aberta.
- Quem atualiza pelo botão ganha os atalhos com o ícone novo automaticamente.

## [1.1.0] - 2026-11-03

### Como atualizar vindo da 1.0.0
A 1.0.0 ainda não tem o botão, então esta atualização é à mão: botão direito no ícone da bandeja ›
**Sair**, extraia o zip **na mesma pasta**, substituindo os arquivos, e rode o `instalar.bat`. Da
próxima versão em diante, é um clique.

### Novidades
- **Atualização com um clique.** O item "⬆️ Atualizar para a versão X" da bandeja abre uma janela com o
  que muda na versão nova. Em "Atualizar agora", o programa baixa a versão, confere se o arquivo é o
  mesmo publicado no GitHub, fecha, instala e abre de novo sozinho. Se algo der errado, a versão
  anterior volta, e o motivo fica em `dados\atualizacao.log`.
- Depois de uma atualização, uma notificação avisa que deu certo (ou que a versão anterior foi mantida).

## [1.0.0] - 2026-11-03

Primeira versão publicada no GitHub.

### Novidades
- **Aviso de versão nova.** Ao abrir e depois uma vez por dia, o programa confere as releases do
  GitHub. Quando sai uma versão nova, aparece uma notificação e o item "⬆️ Baixar a versão X" no menu
  da bandeja. Dá para desligar com `"check_updates": false` no `config.json`.
- O menu da bandeja mostra a versão instalada.

### Correções em relação ao zip compartilhado em 26/10
- Presets do usuário: o programa procurava na pasta errada e agora usa
  `Documentos\Native Instruments\User Content\Guitar Rig 7`.
- Nomes longos que o Guitar Rig corta com "..." aparecem completos no perfil.
- "Split B" não aparece mais como efeito na cadeia.

### Mudanças
- O ícone oficial do Guitar Rig deixou de vir no zip, porque é arte da Native Instruments. O
  instalador copia o ícone do Guitar Rig instalado no seu PC.

[Não lançado]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.8.0...HEAD
[1.8.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.7.0...v1.8.0
[1.7.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.6.1...v1.7.0
[1.6.1]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.6.0...v1.6.1
[1.6.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.4.4...v1.5.0
[1.4.4]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.4.3...v1.4.4
[1.4.3]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.4.2...v1.4.3
[1.4.2]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.4.1...v1.4.2
[1.4.1]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.3.1...v1.4.0
[1.3.1]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/PedroMiranda243/gr7-presence/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/PedroMiranda243/gr7-presence/releases/tag/v1.0.0
