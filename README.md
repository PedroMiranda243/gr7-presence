# GR7 Presence 🎸

[![Versão](https://img.shields.io/github/v/release/PedroMiranda243/gr7-presence?label=vers%C3%A3o)](https://github.com/PedroMiranda243/gr7-presence/releases/latest)
[![CI](https://github.com/PedroMiranda243/gr7-presence/actions/workflows/ci.yml/badge.svg)](https://github.com/PedroMiranda243/gr7-presence/actions/workflows/ci.yml)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)](LICENSE)

Mostra no seu perfil do Discord que você está tocando no **Guitar Rig 7**, com o ícone oficial, o tempo de uso e detalhes do seu timbre, que se revezam a cada 20 segundos. E acompanha a sua prática: estatísticas, meta do dia e conquistas.

![O Painel do GR7 Presence: o preset que está tocando, o cartão que está no Discord agora, a conquista nova e a meta do dia](docs/imagens/painel.png)

| Cartão | Linha 1 | Linha 2 | Ícone pequeno (passe o mouse) |
|---|---|---|---|
| Rig | 🎸 Auto Rhythm | 🔊 Plex · AutoFilter → Stomp Compressor → Tube Compressor +3 | 🟧 amp: rack completo |
| Estilo | 🎸 Auto Rhythm | 🕺 Funk & Soul · Crunch · Wah-Wah · Distorted | 🟪 pedal: "Preset de fábrica por NI Design Collective" |
| Backing track | 🎶 Backing track | Artista - Nome da Música | 🟩 fita: "Faixa carregada no Tape Deck" |
| Prática | 🎸 Auto Rhythm | ⏱ Hoje 1h12 · 🔥 5 dias seguidos | 🔥 total de horas e sessões |
| Conquista | 🎸 Auto Rhythm | 🏆 Conquista: Maratona (Ouro) | 🏆 troféu: o que você fez |

O cartão de backing track só aparece quando há uma faixa tocando no Tape Deck (ou pausada há menos de 5 minutos), e o da conquista, por 24 horas depois de uma conquista nova. O cronômetro ("há 01:23:45") conta desde a hora em que o Guitar Rig foi aberto.

## ⬇️ Baixar

**[Baixar a versão mais recente (GR7-Presence.zip)](https://github.com/PedroMiranda243/gr7-presence/releases/latest/download/GR7-Presence.zip)**

Precisa de Windows 10 ou 11, do Guitar Rig 7 e do Discord desktop (o Discord no navegador não mostra Rich Presence).

1. Clique com o botão direito no zip e escolha **Extrair tudo...**. Use uma pasta fixa, como Documentos: o programa roda de lá.
2. Na pasta extraída, dê dois cliques em **`instalar.bat`**. Se o Windows mostrar "O Windows protegeu o computador", clique em **Mais informações › Executar assim mesmo**.
   - Sem Python no PC, o instalador oferece instalar o 3.11 sozinho (é só responder S).
   - No fim, ele pergunta se deve abrir junto com o Windows e já abre o programa na bandeja, perto do relógio.
3. Abra o Guitar Rig 7 e veja seu perfil.

> No Discord, **Configurações › Privacidade de atividade › "Compartilhar sua atividade detectada com outras pessoas"** precisa estar ligada.

## 🔔 Atualizações

- **O programa avisa sozinho.** Uma vez por dia ele confere se saiu versão nova. Quando sai, aparece uma notificação, o item **Atualizar para a versão X** no menu do ícone da bandeja e a versão nova no pé da barra lateral da janela do programa.
- **Para atualizar, um clique:** o item abre uma janela com o que muda. Em **Atualizar agora**, o programa baixa a versão nova, confere se o arquivo é o mesmo publicado aqui, fecha, instala e abre de novo sozinho, em 1 ou 2 minutos. Se algo der errado, a versão que você tinha volta, e o motivo fica em `dados\atualizacao.log`.
- **Suas estatísticas e configurações ficam guardadas.** A pasta `dados` não é tocada.
- **Atualizar à mão também funciona** (e é o caminho para quem está na 1.0.0, que ainda não tem o botão): botão direito na bandeja › **Sair**, extraia o zip novo **na mesma pasta**, substituindo os arquivos, e rode o `instalar.bat` de novo.
- **Quer um e-mail a cada versão?** Com uma conta no GitHub, clique em **Watch › Custom › Releases** no topo desta página.
- **O que mudou em cada versão:** [página de releases](https://github.com/PedroMiranda243/gr7-presence/releases) ou o [`CHANGELOG.md`](CHANGELOG.md).

## Recursos

- **Detecção automática.** Aparece no Discord quando o Guitar Rig 7 abre e some quando ele fecha.
- **Preset ao vivo.** A cada 5 segundos, o programa captura a janela do Guitar Rig (funciona mesmo atrás de outras janelas) e lê o nome do preset com o OCR do Windows. O nome é conferido com a biblioteca de presets (os de fábrica e os seus, em Documentos), e de lá vêm o amplificador, a cadeia de efeitos, as tags e o autor. Com o Guitar Rig minimizado, fica o último preset lido.
- **Rack vazio e timbre montado do zero.** Depois de um "Clear Rack", o perfil mostra "🎛️ Rack vazio" e, quando você acrescenta componentes, "🎛️ Timbre próprio", até carregar outro preset.
- **Backing track.** Mostra a faixa que está tocando no Tape Deck, com o nome limpo: sem "backing track", "w/ vocals" e afins. Pausada, ela fica por mais 5 minutos e depois sai, até o próximo play. As gravações temporárias do próprio Tape Deck são ignoradas.
- **Modo plugin.** Com o Guitar Rig 7 aberto como VST3 numa DAW (REAPER, FL Studio, Ableton, Studio One, Cubase, Bitwig, Cakewalk…), mostra "🎛️ Guitar Rig 7 no REAPER".
- **Estatísticas de prática.** Gráfico dos últimos 14 dias (ou por semana, ou por mês) com a meta do dia, sequência de dias seguidos 🔥 (vale a partir de 5 min por dia), recorde, as conquistas mais recentes, calendário dos dias tocados, presets e amps mais usados, os horários em que você toca, os presets que você largou (com um botão para voltar a eles) e as sessões recentes, com uma anotação em cada uma se você quiser. Tudo fica no seu PC.
- **Retrospectiva e planilha.** Um resumo de cada mês e de cada ano, e o histórico inteiro num arquivo que o Excel abre, com um clique.
- **Preset do dia.** Opcional: uma vez por dia, o Painel sugere um preset que você nunca tocou, do instrumento que você mais toca. Vem desligado, em Ajustes › Extras.
- **Repertório.** Opcional: quanto tempo você passou em cada música, contado pela faixa que toca no Tape Deck ou por um preset ligado a ela, com a situação (aprendendo ou pronta), uma anotação e as mais tocadas nas Estatísticas. Vem desligado, e os nomes ficam só no seu PC.
- **Palco pronto.** No Repertório, escolha o preset e a backing track de cada música (um arquivo ou um vídeo do YouTube) e, na hora de tocar, clique em **Deixar palco pronto**: o Guitar Rig abre já com os dois ou, se já estiver aberto, troca ali mesmo. Só acontece quando você clica, e o programa guarda antes uma cópia de como o Guitar Rig estava.
- **Conquistas.** São 35, em grupos como Prática, Constância, Timbres e Estúdio. As de níveis vão do Bronze ao Diamante; há também conquistas únicas e 5 secretas, que aparecem com "?" até você destravar. Cada uma soma pontos para o seu nível de músico, e a linha do tempo mostra o dia em que saiu. A conta começa na sua primeira sessão, então o que você já tocou também vale. Quando sai uma nova, vem um aviso do Windows e um cartão no Discord por 24 horas.
- **Metas e lembretes.** Meta do dia, meta da semana e, para quem ligar em Ajustes › Extras, um resumo semanal, um lembrete da meta na hora escolhida e um lembrete para descansar as mãos.
- **Cópia de segurança.** Uma por dia, feita sozinha, das estatísticas, conquistas, músicas e ajustes, com restauração pela data. Em Ajustes dá para escolher uma segunda pasta, no OneDrive ou em outro disco, que protege o histórico se a pasta do programa se perder.
- **Janela do programa.** Painel com o que está no seu perfil agora, Estatísticas, Repertório, Conquistas e Ajustes, no visual escuro do programa.
- **Bandeja do sistema.** Ponto verde quando está no Discord, cinza quando está esperando. Menu curto: abrir a janela, pausar por 1 hora ou até você voltar, e atualizar quando sai versão nova.
- **Ícone próprio.** Um pedal vermelho na bandeja, na barra de tarefas e nos atalhos, diferente do ícone do Guitar Rig 7 para não confundir os dois abertos ao mesmo tempo.
- **Robusto.** Se o Discord fechar, ele reconecta sozinho. Um arquivo corrompido não derruba nada, e só uma cópia do programa roda por vez: abrir de novo pelo atalho mostra a janela da que já está aberta.

## A janela do programa

**Estatísticas:** quanto você tocou, a meta do dia, os dias seguidos, as conquistas mais recentes, o calendário e os presets e amps que você mais usa.

![A página Estatísticas: o gráfico dos últimos 14 dias com a linha da meta, os dias seguidos, a linha de conquistas, o calendário e os presets mais tocados](docs/imagens/estatisticas.png)

**Repertório:** as suas músicas, quanto tempo você passou em cada uma e, num clique, o Guitar Rig pronto com o preset e a faixa dela. Vem desligado: ligue na própria página.

![A página Repertório: a música aberta agora e um cartão para cada música, com o tempo de prática, o preset, a faixa e o botão Deixar palco pronto](docs/imagens/repertorio.png)

**Conquistas:** o seu nível de músico, a conquista mais recente e uma medalha para cada conquista, na cor do nível, com quanto falta para o próximo.

![A página Conquistas: o nível de músico, a mais recente e as medalhas dos grupos Prática e Constância](docs/imagens/conquistas.png)

**Ajustes:** o que aparece no perfil e como, com a prévia ao lado do jeito que o Discord vai mostrar.

![A página Ajustes: as opções do que aparece no perfil e, ao lado, a prévia do cartão no Discord](docs/imagens/ajustes.png)

As imagens usam presets, músicas e um histórico de exemplo.

## Configuração

Clique com o botão direito no ícone da bandeja, escolha **Abrir o GR7 Presence** e vá em **Ajustes**: é a tela, com a prévia de como o perfil fica no Discord. Tudo vale na hora, sem reiniciar. As opções ficam em `dados\config.json`; quem preferir pode editar o arquivo (botão **Abrir config.json** em Ajustes › Programa), que é recarregado sozinho quando você salva.

| Opção | Padrão | O que faz |
|---|---|---|
| `client_id` | ID do app "Guitar Rig 7" | Application ID do Discord Developer Portal |
| `language` | `"pt"` | `"pt"` ou `"en"` |
| `rotate_seconds` | `20` | Tempo entre os cartões (mínimo 15) |
| `activity_type` | `"playing"` | `playing` (Jogando), `listening` (Ouvindo), `watching`, `competing` |
| `status_display` | `"name"` | O que aparece na lista de membros: `name`, `details` ou `state` |
| `show_preset` / `show_rack_chain` / `show_tags` | `true` | Nome do preset, cadeia de efeitos, gênero e estilo |
| `show_backing_track` | `true` | Faixa que está tocando no Tape Deck |
| `show_stats` / `show_streak` | `true` | Cartão de prática, sequência de dias |
| `daily_goal_minutes` | `30` | Meta diária de prática, em minutos (`0` = sem meta) |
| `weekly_goal_hours` | `0` | Meta da semana, em horas, de domingo a sábado (`0` = sem meta) |
| `repertoire` | `false` | Guarda o nome das faixas do Tape Deck e o tempo de cada uma, para a página Repertório |
| `preset_of_day` | `false` | Sugere no Painel, uma vez por dia, um preset que você nunca tocou |
| `notify_week` | `false` | Notificação no começo da semana com o resumo da anterior |
| `goal_reminder_hour` | `0` | Hora (`1` a `23`) em que lembra da meta do dia, se ainda falta tempo (`0` = desligado) |
| `rest_reminder_minutes` | `0` | Minutos seguidos com o Guitar Rig aberto até sugerir um descanso (`0` = desligado) |
| `day_turn_hour` | `4` | Hora em que o dia de prática vira, de `0` (meia-noite) a `6`: tocar das 23 h às 2 h conta como um dia só |
| `notify_goal` | `true` | Notificação do Windows quando a meta do dia é batida |
| `notify_achievements` | `true` | Notificação do Windows quando sai uma conquista |
| `show_achievement_card` | `true` | Cartão "🏆 Conquista: …" no rodízio por 24 horas depois de uma conquista nova |
| `show_level` | `false` | Mostra o seu nível de músico ao passar o mouse no ícone pequeno do tempo de prática e da conquista |
| `backup_folder` | `""` | Segunda pasta das cópias de segurança, além de `dados\copias` (vazia = só lá) |
| `notify_minimized` | `true` | Notificação quando o Guitar Rig é minimizado (o perfil para no último preset) |
| `detect_plugin_hosts` | `true` | Procura o Guitar Rig 7 como VST3 dentro de DAWs |
| `check_updates` | `true` | Confere uma vez por dia se saiu versão nova |
| `buttons` | site do GR7 + vazio | Até 2 botões `{ "label", "url" }`. Só os outros veem os botões, você não. |

Exemplo de segundo botão: `{ "label": "Meu canal", "url": "https://youtube.com/@seucanal" }`.

## Desinstalar

Dê dois cliques em `desinstalar.bat` e depois apague a pasta.

## Solução de problemas

- **Não aparece nada.** Confira o ícone da bandeja. Cinza com "Discord não encontrado" quer dizer que o Discord desktop está fechado. Veja também o log em `dados\gr7_presence.log` (Ajustes › Programa › **Registros**).
- **O preset não mudou.** Confira se o Guitar Rig não está minimizado: minimizado, ele não desenha a janela, e o perfil fica no último preset lido.
- **Imagens em branco ou ícone de dado no lugar do logo.** O Discord guarda as imagens em cache. Se uma imagem não for reconhecida, o programa passa a mandar o link direto dela sozinho. O ícone pequeno ao lado do seu nome só atualiza recarregando o Discord com **Ctrl+R**.
- **Achou um defeito?** [Abra uma issue](https://github.com/PedroMiranda243/gr7-presence/issues/new/choose) com a versão (aparece em Ajustes › Programa) e um trecho do log.

## Para quem desenvolve

- [`CONTRIBUTING.md`](CONTRIBUTING.md): montar o ambiente, rodar os testes, abrir um Pull Request.
- [`AGENTS.md`](AGENTS.md): regras, arquitetura e armadilhas conhecidas, para pessoas e assistentes de IA.
- [`docs/`](docs): [arquitetura](docs/arquitetura.md), [decisões](docs/decisoes.md), [como lançar uma versão](docs/lancar-versao.md) e [o app do Discord](docs/app-do-discord.md).

## Licença

[MIT](LICENSE). Projeto de fã, sem ligação com a Native Instruments. Guitar Rig é marca da Native Instruments.
