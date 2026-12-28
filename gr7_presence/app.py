"""Loop principal: detecta o Guitar Rig 7, atualiza as estatísticas e o Discord."""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Callable

from . import achievement_view, files, reminders
from .achievements import AchievementTracker, Unlock
from .backup import ACHIEVEMENTS, CONFIG, REPERTOIRE, STATS, Backups
from .config import ACHIEVEMENTS_PATH, DATA_DIR, REPERTOIRE_PATH, Config, turn_hour, whole
from .assets import AssetResolver
from .detector import Detector, Target, file_version
from .discord_ipc import DiscordError, DiscordIPC
from .gr7_state import PresetInfo, PresetReader
from .i18n import Translator, format_time
from .live import LivePresetReader, loaded_tracks
from .preset_library import PresetLibrary
from .preset_of_day import PresetOfDay
from .presence import build_activity, build_cards
from .repertoire import Repertoire
from .stage import FAILED, LOOSE, Stage, Status, loose_text, status_text
from .stats import Stats
from .updates import Release, UpdateChecker

log = logging.getLogger(__name__)

TICK_SECONDS = 5.0
RETRY_SECONDS = 15.0
MIN_ROTATE_SECONDS = 15.0
DEFAULT_EXE = r"C:\Program Files\Native Instruments\Guitar Rig 7\Guitar Rig 7.exe"


class PresenceApp:
    def __init__(self, config: Config, stats: Stats, reader: PresetReader | None = None,
                 library: PresetLibrary | None = None, live_state_path: Path = DATA_DIR / "live_state.json",
                 updates: UpdateChecker | None = None, achievements_path: Path | None = None):
        self.config = config
        self.updates = updates or UpdateChecker()
        self.on_update: Callable[[Release], None] | None = None
        self.live_state_path = Path(live_state_path)
        self.stats = stats
        stats.turn_hour = lambda: turn_hour(self.config)   # lida a cada conta: mudar nos Ajustes vale na hora
        # Ao lado do stats.json (em dados\ no programa; na pasta temporária nos testes).
        self.achievements = AchievementTracker(achievements_path or stats.path.with_name(ACHIEVEMENTS_PATH.name),
                                               stats, self._goal_minutes)
        self.repertoire = Repertoire(stats.path.with_name(REPERTOIRE_PATH.name))
        self.backups = Backups(stats.path.parent, lambda: str(config["backup_folder"] or ""),
                               locks=(stats.file_lock, self.achievements.file_lock, self.repertoire.file_lock))
        self.reminders = reminders.Reminders(stats.path.with_name("avisos.json"))
        self.reader = reader or PresetReader()
        self.library = library or PresetLibrary()
        self.live = LivePresetReader(self.library)
        self.stage = Stage(self.library, stats.path.with_name("guitar-rig"))     # as cópias do estado do Guitar Rig
        self.stage.on_end = self._stage_ended
        self.preset_of_day = PresetOfDay(self.library, stats, stats.path.with_name("preset-do-dia.json"))
        self._deck_playing: bool | None = None         # o Tape Deck está tocando, na última leitura da tela
        self.assets = AssetResolver(config["client_id"])
        self.t = Translator(config["language"])
        self.detector = Detector(config["detect_plugin_hosts"])
        self.ipc: DiscordIPC | None = None
        self.paused = False
        self.status_text = self.t("tray_waiting")
        self.active = False
        self.on_status: Callable[[str, bool], None] | None = None
        self.on_note: Callable[[str, str], None] | None = None    # notificação do Windows (título, texto)
        # O que o loop viu na última volta (preset, alvo, faixas, estado do rack), para a prévia dos
        # Ajustes mostrar o cartão de verdade. None com o Guitar Rig fechado.
        self.last_state: tuple | None = None
        self._first_achievements_noted = False
        self._goal_day: date | None = None
        self._goal_before = 0.0
        # Para o Painel: o cartão que está no perfil agora (atividade, posição, total, quando foi) e o
        # estado da leitura da tela: "reading", "minimized", "no_ocr" ou None (sem Guitar Rig ou plugin).
        self.showing: dict | None = None
        self.screen: str | None = None
        self.pause_until: float | None = None
        self._minimized_noted: tuple | None = None

        self._stop = threading.Event()
        self._target: Target | None = None
        self._card_index = 0
        self._last_sent = 0.0
        self._last_activity: dict | None = None     # None: mandar o cartão de novo na próxima volta
        self._on_profile = False                    # há um cartão nosso no perfil, para tirar
        self._last_connect_try = 0.0
        self._no_discord_logged = False
        self._last_signature: tuple | None = None
        self._versions: dict[str, str | None] = {}
        self._live_name: str | None = None
        self._cleared = False             # rack limpo desde que este preset apareceu na tela
        self._rack_empty = False          # última medição da área do rack

    # ---- ciclo de vida -------------------------------------------------------------------
    def run(self) -> None:
        log.info("GR7 Presence iniciado")
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("Erro no loop principal")
            self._stop.wait(TICK_SECONDS)
        self._shutdown()

    def stop(self) -> None:
        self._stop.set()

    def _shutdown(self) -> None:
        if self._target:
            self.stats.end()
            self._check_achievements(force=True)
            self._target = None
        if self.ipc:
            self.ipc.clear_activity()
            self.ipc.close()
        log.info("GR7 Presence encerrado")

    def set_paused(self, paused: bool, seconds: float | None = None) -> None:
        """Pausa (até a pessoa voltar, ou por `seconds`) ou retoma a presença."""
        self.paused = paused
        self.pause_until = time.time() + seconds if paused and seconds else None
        log.info("Presença %s%s", "pausada" if paused else "retomada", f" por {seconds:.0f} s" if paused and seconds else "")

    @property
    def discord_connected(self) -> bool:
        return bool(self.ipc and self.ipc.connected)

    # ---- um passo do loop ----------------------------------------------------------------
    def tick(self) -> None:
        if self.paused and self.pause_until and time.time() >= self.pause_until:
            self.set_paused(False)   # acabou a pausa de 1 hora
        if self.config.reload_if_changed():
            self.t = Translator(self.config["language"])
            self.detector.detect_plugins = bool(self.config["detect_plugin_hosts"])
            self._last_activity = None
            if self.ipc and self.ipc.client_id != str(self.config["client_id"]).strip():
                self.ipc.close()          # fechar a conexão já tira o cartão do perfil
                self.ipc = None
                self._on_profile = False
                self._last_connect_try = 0.0
                self.assets = AssetResolver(self.config["client_id"])
        self._check_updates()
        self._check_backup()
        self.repertoire.save_if_due()     # se a última gravação das músicas falhou

        target = self.detector.find()
        if not _same_target(target, self._target):
            if self._target:
                self.stats.end()
                self._check_achievements(force=True)   # a sessão que acabou pode ter destravado algo
                self._clear()
            if target:
                self.stats.start(target.started_at, target.kind, target.host)
            self._target = target
            self._card_index = 0
            self._last_sent = 0.0
            self._last_signature = None
            self._live_name, self._cleared = self._recall_live(target) if target else (None, False)
            self._rack_empty = self._cleared
            self.stage.tape.reset()
        self._check_reminders(playing=target is not None)

        if not target:
            self.last_state = None
            self.screen = None
            self._set_status(self.t("tray_waiting"), False)
            self.stats.save_if_due()      # se a gravação do fim da sessão falhou
            self._connect()
            return

        seen = time.time()
        preset, tracks, rack_state = self._current_state(target)
        tracks, names, song = self._playing_songs(target, preset, tracks, rack_state, seen)
        if rack_state or not preset:   # rack vazio/montado na hora: não conta tempo para o preset antigo
            self.stats.tick(None, None, backing=bool(tracks), tracks=names, song=song)
        else:
            self.stats.tick(preset.name, preset.amp, own=preset.is_factory is False, genres=tuple(preset.genres),
                            source=preset.input_source, backing=bool(tracks), tracks=names, song=song)
        self.stats.save_if_due()
        self.last_state = (preset, target, tracks, rack_state)
        self._check_goal()
        self._check_achievements()
        self._check_minimized(target, preset)

        if self.paused:
            self._clear()
            self._set_status(self.t("tray_paused"), False)
            self._connect()
            return
        if not str(self.config["client_id"]).strip():
            self._set_status(self.t("tray_no_client"), False)
            return
        if not self._ensure_connected():
            self.showing = None   # o Discord está fechado: nada no perfil
            return

        self._update_discord(target, preset, tracks, rack_state)

    # ---- partes do passo -----------------------------------------------------------------
    def _check_updates(self) -> None:
        if self.config["check_updates"] and self.updates.due():
            self.updates.check_in_background(self._update_found)

    def _playing_songs(self, target: Target, preset: PresetInfo | None, tracks: list[str], rack_state: str | None,
                       seen: float) -> tuple[list[str], tuple[str, ...], str | None]:
        """As faixas que valem agora: tocando, ou paradas há pouco (`tape.py`). Uma esquecida no Tape Deck não vai para o
        perfil nem soma tempo. Com o repertório ligado, também os nomes para as sessões e a música que conta quando não há
        faixa nenhuma: a que o palco pronto deixou, ou a do preset. Desligado, nenhum nome é gravado."""
        name = preset.name if preset and not rack_state else None
        on = bool(self.config["repertoire"])
        owners = {track: song for song in self.repertoire.songs() for track in song.tracks} if on else {}
        tracks = self.stage.tape.counting(tracks, self._deck_playing, name, owners, seen)
        if not on:
            return tracks, (), None
        tracks, song = self.stage.playing(target, name, tracks, self.repertoire.song_for_preset(name), seen)
        return tracks, tuple(tracks), None if tracks else song

    def _stage_ended(self, status: Status) -> None:
        """O palco terminou com o Guitar Rig na frente: se falhou ou falta ajustar algo, só um aviso chega à pessoa."""
        if status.song.startswith(LOOSE):
            if self.on_note and status.state == FAILED:
                self.on_note(self.t("preset_failed_title"), loose_text(status, self.t))
            return
        song = next((s for s in self.repertoire.songs() if s.id == status.song), None)
        if self.on_note and song and (status.state == FAILED or status.left):
            title = self.t("stage_failed_title" if status.state == FAILED else "stage_done")
            self.on_note(title, status_text(status, song.stage, self.t))

    def has_songs(self) -> bool:
        """Se o repertório guardou algo: ao desligar, a janela pergunta o que fazer com isso."""
        return bool(self.repertoire.songs()) or any(s.get("tracks") for s in self.stats.snapshot())

    def forget_songs(self) -> None:
        """Apaga as músicas e os nomes das faixas (a pessoa desligou o repertório e escolheu apagar)."""
        self.stats.forget_songs()
        self.repertoire.clear()
        self.stage.forget()
        log.info("Repertório apagado")

    def _check_backup(self) -> None:
        try:
            self.backups.run_if_due()
        except Exception:   # disco cheio ou pasta sem permissão: sem cópia hoje, e o programa segue
            log.exception("Falha na cópia de segurança")

    def restore(self, name: str) -> None:
        """Volta as estatísticas, as conquistas, as músicas e os ajustes para os de uma cópia (a janela chama). O
        que está valendo vira uma cópia antes, então dá para desfazer. BackupError ou OSError se não der, e
        então as estatísticas ficam como estavam."""
        data = self.backups.read(name)           # confere tudo antes de mexer em qualquer coisa
        self.stats.save()                        # com o que foi tocado até agora
        self.backups.make(force=True)
        if CONFIG in data:                       # a segunda pasta é de agora: a da cópia pode nem existir mais
            self.config.replace(data[CONFIG], keep=("backup_folder", "welcome_done"))
        self.stats.replace(data[STATS]["sessions"])
        if ACHIEVEMENTS in data:                 # depois do histórico: a conta das conquistas parte dele
            self.achievements.replace(data[ACHIEVEMENTS])
        if REPERTOIRE in data:                   # cópia de antes da 1.7.0 não tem músicas: ficam as de agora
            self.repertoire.replace(data[REPERTOIRE])
        log.info("Dados restaurados da cópia %s", name)
        self.backups.sync_in_background()

    def _goal_minutes(self) -> int:
        try:
            return max(0, int(self.config["daily_goal_minutes"] or 0))
        except (TypeError, ValueError):   # meta escrita errada no config.json: fica sem meta
            return 0

    def _check_reminders(self, playing: bool) -> None:
        """Os avisos dos Extras: resumo da semana, lembrete da meta e de descanso (`reminders.py`)."""
        try:
            quiet = self.paused or self.on_note is None
            turn = self.stats.turn_hour()
            week = self.reminders.week_due(bool(self.config["notify_week"]), turn, quiet)
            notes = [reminders.week_note(self.stats, self.achievements.current(), week, self.t,
                                         whole(self.config, "weekly_goal_hours", 168))] if week else []
            hour = whole(self.config, "goal_reminder_hour", 23)
            if hour:
                today = self.stats.today()
                missing = self._goal_minutes() * 60 - self.stats.seconds_on(today)
                if self.reminders.goal_due(hour, missing, playing, turn, quiet):
                    notes.append(reminders.goal_note(self.stats, today, missing, self.t))
            elapsed = self.reminders.rest_due(whole(self.config, "rest_reminder_minutes", 24 * 60), playing, quiet)
            if elapsed:
                notes.append(reminders.rest_note(elapsed, self.t))
            for title, body in filter(None, notes):
                self.on_note(title, body)
        except Exception:   # um aviso a menos não pode parar o loop
            log.exception("Falha nos lembretes")

    def _check_achievements(self, force: bool = False) -> None:
        """Refaz a conta das conquistas a cada minuto e quando uma sessão termina, e avisa as novas. O
        cartão do Discord e as telas leem o `self.achievements`."""
        try:
            new = self.achievements.check() if force else self.achievements.maybe_check()
        except Exception:   # o loop nunca cai por causa de uma conta
            log.exception("Falha ao conferir as conquistas")
            return
        self._announce_achievements(new)

    def _announce_achievements(self, new: list[Unlock]) -> None:
        """Um aviso na bandeja: um por conquista, um só para várias de uma vez e, na primeira vez depois de
        atualizar, um só dizendo quantas o histórico já tinha (sem a enxurrada de uma por marca)."""
        first = bool(self.achievements.first_run_count) and not self._first_achievements_noted
        if not new and not first:
            return
        if first:
            self._first_achievements_noted = True
        if not (self.config["notify_achievements"] and self.on_note):
            return
        try:
            results = self.achievements.current()
            if first:
                title, body = achievement_view.first_note(self.achievements.first_run_count, results, self.t)
            else:
                title, body = achievement_view.note(new, results, self.t)
            self.on_note(title, body)
        except Exception:
            log.exception("Falha ao avisar das conquistas")

    def _check_goal(self, today: date | None = None) -> None:
        """Avisa uma vez quando o tempo de hoje passa da meta. Só conta a virada que acontece com o
        programa aberto: abrir o programa já acima da meta não avisa de novo."""
        try:
            goal = int(self.config["daily_goal_minutes"] or 0) * 60
        except (TypeError, ValueError):
            goal = 0
        today = today or self.stats.today()
        seconds = self.stats.seconds_on(today)
        crossed = self._goal_day == today and self._goal_before < goal <= seconds
        self._goal_day, self._goal_before = today, seconds
        if not (crossed and goal and self.config["notify_goal"] and self.on_note):
            return
        body = self.t("goal_note_body", t=format_time(goal))
        streak = self.stats.summary(today=today).streak
        if streak >= 1:
            body += " " + self.t("goal_note_streak", n=streak + 1)
        try:
            self.on_note(self.t("goal_note_title"), body)
        except Exception:
            log.exception("Falha ao avisar da meta")

    def _check_minimized(self, target: Target, preset: PresetInfo | None) -> None:
        """Estado da leitura da tela para o Painel e, uma vez por abertura do Guitar Rig, o aviso de
        que ele foi minimizado: minimizado, ele não desenha a janela e o perfil para no último preset."""
        if target.kind != "standalone":
            self.screen = None
            return
        if self.live.minimized:
            self.screen = "minimized"
        else:
            self.screen = "reading" if self.live.ocr.available else "no_ocr"
        run = (target.pid, target.started_at)
        if self.screen != "minimized" or self._minimized_noted == run:
            return
        self._minimized_noted = run
        if not (self.config["notify_minimized"] and self.on_note):
            return
        name = preset.name if preset and preset.name else None
        body = self.t("min_note_body", name=name) if name else self.t("min_note_body_noname")
        try:
            self.on_note(self.t("min_note_title"), body)
        except Exception:
            log.exception("Falha ao avisar que o Guitar Rig foi minimizado")

    def _update_found(self, release: Release) -> None:
        if self.on_update:
            try:
                self.on_update(release)
            except Exception:
                log.exception("Falha ao avisar da versão nova")

    def _current_state(self, target: Target) -> tuple[PresetInfo | None, list[str], str | None]:
        """Preset atual, faixas abertas no Tape Deck e estado do rack ("empty", "scratch" ou None)."""
        if target.kind != "standalone":
            return None, [], None
        saved = self.reader.read()                # como o GR7 estava ao fechar (ele reabre assim)
        reading = self.live.read(target.pid)      # o que aparece na janela agora
        self._deck_playing = reading.playing if reading else None
        live = reading.name if reading else None
        before = (self._live_name, self._cleared)
        if live and live != self._live_name:
            log.info("Preset na tela: %s", live)
            self._cleared = False                 # outro preset carregado: o rack voltou a ser dele
        self._live_name = live or self._live_name  # janela minimizada: mantém o último lido
        if reading and reading.rack_empty is not None:
            self._rack_empty = reading.rack_empty
            if reading.rack_empty and not self._cleared:
                # "Clear Rack" mantém o nome do preset no topo; daqui em diante, até outro preset
                # ser carregado, o que estiver no rack é um timbre montado na hora.
                log.info("Rack vazio (o topo ainda mostra %s)", self._live_name)
                self._cleared = True
        if self._live_name and (self._live_name, self._cleared) != before:
            self._remember_live(target, self._live_name, self._cleared)
        rack_state = ("empty" if self._rack_empty else "scratch") if self._cleared else None
        preset = saved
        name = self._live_name
        if name and (saved is None or name.lower() != (saved.name or "").lower()):
            # O LastEditBuffer é do preset antigo; os detalhes vêm do arquivo .ngrr do preset novo.
            preset = self.library.load(name) or PresetInfo(name=name)
            if saved and saved.edition and not preset.edition:
                preset = replace(preset, edition=saved.edition)
        return preset, loaded_tracks(target.pid), rack_state

    def _remember_live(self, target: Target, name: str, cleared: bool = False) -> None:
        """Guarda o último preset lido da tela, para não voltar ao LastEditBuffer (velho) se este
        programa reiniciar com o Guitar Rig minimizado."""
        data = {"pid": target.pid, "started_at": target.started_at, "preset": name, "cleared": cleared}
        try:
            files.write_text(self.live_state_path, json.dumps(data, ensure_ascii=False))
        except OSError as exc:
            log.debug("Não consegui salvar %s: %s", self.live_state_path, exc)

    def _recall_live(self, target: Target) -> tuple[str | None, bool]:
        """Preset lido antes (e se o rack tinha sido limpo), desde que seja da mesma execução do
        Guitar Rig."""
        try:
            data = json.loads(files.read_text(self.live_state_path))
            same_run = data.get("pid") == target.pid and abs(data.get("started_at", 0) - target.started_at) < 2
        except (OSError, ValueError, AttributeError, TypeError):
            return None, False
        if same_run and data.get("preset"):
            log.info("Preset lembrado desta sessão do Guitar Rig: %s", data["preset"])
            return data["preset"], bool(data.get("cleared"))
        return None, False

    def _ensure_connected(self) -> bool:
        if self._connect():
            return True
        self._set_status(self.t("tray_no_discord"), False)
        return False

    def _connect(self) -> bool:
        """Liga no Discord, ou confere a ligação e responde os PINGs. Vale também sem o Guitar Rig e na pausa:
        a conexão fica pronta, e o Painel diz a verdade sobre o Discord estar aberto."""
        if self.ipc and self.ipc.connected:
            try:
                self.ipc.poll()
                return True
            except DiscordError as exc:
                log.warning("Discord desconectou: %s", exc)
        now = time.time()
        if now - self._last_connect_try < RETRY_SECONDS:
            return False
        self._last_connect_try = now
        self.ipc = DiscordIPC(self.config["client_id"])
        try:
            self.ipc.connect()
        except DiscordError as exc:
            # Uma vez só: com o Discord fechado o dia todo, seria uma linha a cada 15 s no registro.
            log.log(logging.DEBUG if self._no_discord_logged else logging.INFO, "Sem Discord: %s", exc)
            self._no_discord_logged = True
            return False
        self._no_discord_logged = False
        self._last_activity = None
        self._on_profile = False
        self.assets.reset()
        return True

    def _update_discord(self, target: Target, preset: PresetInfo | None, tracks: list[str],
                        rack_state: str | None = None) -> None:
        now = time.time()
        summary = self.stats.summary() if self.config["show_stats"] else None
        achievement, level = self._achievement_bits()
        cards = build_cards(preset, target, summary, self.config, self.t, tracks, rack_state, achievement, level)

        signature = ((preset.name, preset.amp, tuple(preset.chain)) if preset else (target.kind, target.host),
                     tuple(tracks), rack_state)
        preset_changed = self._last_signature is not None and signature != self._last_signature
        self._last_signature = signature

        rotate = max(MIN_ROTATE_SECONDS, float(self.config["rotate_seconds"] or 20))
        if preset_changed:
            self._card_index = 0
        elif self._last_activity is not None and now - self._last_sent >= rotate:
            self._card_index += 1
        elif self._last_activity is not None:
            return   # ainda é a vez do cartão atual
        card = cards[self._card_index % len(cards)]

        edition = (preset.edition if preset and preset.edition else None) or "Guitar Rig 7"
        if target.kind == "plugin":
            edition = "Guitar Rig 7 (VST3)"
        version = self._version(target.exe or DEFAULT_EXE)
        activity = build_activity(card, target, self.config, self.t, edition, version, self.assets.resolve)

        showing = {"activity": activity, "index": self._card_index % len(cards), "count": len(cards), "sent_at": now,
                   "rotate": rotate}
        if activity == self._last_activity:
            self._last_sent = now
            self.showing = showing
            return
        try:
            response = self.ipc.set_activity(activity)
            self._on_profile = True
            echo = (response.get("data") or {}).get("assets") or {}
            if self.assets.needs_fallback(activity["assets"], echo):
                activity = build_activity(card, target, self.config, self.t, edition, version, self.assets.resolve)
                self.ipc.set_activity(activity)
        except DiscordError as exc:
            log.warning("Falha ao atualizar o Discord: %s", exc)
            self._set_status(self.t("tray_no_discord"), False)
            self.showing = None
            return
        log.debug("Cartão %s: %s | %s", card.key, activity.get("details"), activity.get("state"))
        self._last_activity = activity
        self._last_sent = now
        self.showing = showing | {"activity": activity}
        if rack_state:
            shown = self.t("rack_empty" if rack_state == "empty" else "scratch")
        else:
            shown = (preset.name if preset and preset.name else None) or target.host or "Guitar Rig 7"
        self._set_status(self.t("tray_playing", name=shown), True)

    def _achievement_bits(self) -> tuple[tuple[str, str] | None, str | None]:
        """O cartão da conquista das últimas 24 h e a linha do nível, para o `build_cards`."""
        try:
            return achievement_view.card_bits(self.achievements.card(), self.achievements.current(), self.t)
        except Exception:   # sem o cartão da conquista, os outros continuam
            log.exception("Falha ao montar o cartão da conquista")
            return None, None

    def _clear(self) -> None:
        # Não olhe o `_last_activity`: ele também é zerado para mandar o cartão de novo, e o cartão ficaria
        # no perfil (até a 1.6.0, pausar não tirava nada de lá).
        if self._on_profile and self.ipc:
            self.ipc.clear_activity()
        self._on_profile = False
        self._last_activity = None
        self.showing = None

    def _version(self, exe: str) -> str | None:
        if exe not in self._versions:
            self._versions[exe] = file_version(exe) if Path(exe).exists() else None
        return self._versions[exe]

    def _set_status(self, text: str, active: bool) -> None:
        if text != self.status_text or active != self.active:
            self.status_text, self.active = text, active
            if self.on_status:
                try:
                    self.on_status(text, active)
                except Exception:
                    log.exception("Falha ao atualizar a bandeja")


def _same_target(a: Target | None, b: Target | None) -> bool:
    if a is None or b is None:
        return a is b
    return (a.kind, a.pid) == (b.kind, b.pid)
