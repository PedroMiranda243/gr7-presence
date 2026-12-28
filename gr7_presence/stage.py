"""O palco pronto: um botão no Repertório deixa o Guitar Rig 7 com o preset e a faixa de uma música. O "Tocar" das
Estatísticas e o preset do dia abrem do mesmo jeito um preset solto, sem música nenhuma (`loose`).

Com o Guitar Rig fechado, ele abre já com tudo: o programa guarda uma cópia do `LastEditBuffer.tle` em
`dados\\guitar-rig\\` e grava outro no lugar (`gr7_edit.py`). Com ele aberto, o programa troca o preset e a faixa na
janela, sem fechar nada (`gr7_window.py`); velocidade, tom e o trecho que repete ficam para a pessoa ajustar, e o
aviso diz quais. Nada disso acontece sem a pessoa clicar.

Tudo roda numa thread própria, uma música por vez. O registro nunca leva o nome da música, da faixa nem o caminho
dela: por isso os erros vão sem a mensagem do Python, que costuma trazer o caminho.
"""
from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import threading
import time
import traceback
import webbrowser
import winreg
from ctypes import wintypes
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

import psutil

from . import live
from .detector import GR7_EXE, Target
from .gr7_edit import Deck, build_state, is_saved
from .gr7_state import DEFAULT_BUFFER_PATH, parse_buffer
from .gr7_window import GuitarRigWindow, StageError
from .i18n import Translator
from .preset_library import PresetLibrary
from .repertoire import REPEAT_ALL, REPEAT_PART, Setup, Song
from .tape import Tape

log = logging.getLogger(__name__)

RUNNING, ASKING, DONE, FAILED = "running", "asking", "done", "failed"
LOOSE = "preset:"                         # o começo do id de um preset solto: nenhuma música do repertório tem um assim
COPIES = 5                                # quantos estados antigos do Guitar Rig ficam guardados
OPEN_LIMIT = 180.0                        # com o disco ocupado, o Guitar Rig já levou mais de 1 minuto para abrir
AUDIO_FILES = (".wav", ".mp3", ".aif", ".aiff")      # o que o Tape Deck abre
GR7_KEY = r"SOFTWARE\Native Instruments\Guitar Rig 7"
DEFAULT_EXE = r"C:\Program Files\Native Instruments\Guitar Rig 7\Guitar Rig 7.exe"


@dataclass(frozen=True)
class Status:
    """Em que pé está o palco de uma música: `text` é a chave do i18n, e `left`, o que falta ajustar à mão."""
    song: str
    state: str
    text: str
    left: tuple[str, ...] = ()             # "speed", "pitch" e "part"
    at: float = field(default_factory=time.time, compare=False)


@dataclass(frozen=True)
class OnStage:
    """A música que o programa deixou pronta sem faixa no Tape Deck (com vídeo, ou só o preset)."""
    song: str
    presets: tuple[str, ...]
    run: tuple[int, float]                 # qual abertura do Guitar Rig
    left_over: frozenset[str]              # as faixas que já estavam abertas, de outra música
    since: float                           # quando ficou pronta: o que o loop leu antes disso não vale


def loose(preset: str) -> Song:
    """Um preset sem música: o palco o abre, e o tempo com ele continua de quem seria."""
    return Song(LOOSE + preset, preset, stage=Setup(preset=preset))


def find_exe() -> Path | None:
    """O Guitar Rig 7 instalado: pelo registro do Windows ou no lugar de costume."""
    folders = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, GR7_KEY) as key:
            folders.append(Path(winreg.QueryValueEx(key, "InstallDir")[0]))
    except (OSError, TypeError):
        pass
    for path in [*(f / "Guitar Rig 7.exe" for f in folders), Path(DEFAULT_EXE)]:
        if path.is_file():
            return path
    try:
        return next((p for f in folders for p in f.rglob("Guitar Rig 7.exe")), None)
    except OSError:
        return None


def running() -> tuple[int, float] | None:
    """O Guitar Rig aberto (o programa, não o plugin): o processo e quando começou."""
    for proc in psutil.process_iter(["name", "create_time"]):
        if (proc.info.get("name") or "").lower() == GR7_EXE:
            return proc.pid, proc.info.get("create_time") or 0.0
    return None


def duration(path: str) -> float | None:
    """A duração de um áudio em segundos, pelo tocador do Windows; None se ele não souber."""
    send = ctypes.WinDLL("winmm").mciSendStringW
    out = ctypes.create_unicode_buffer(64)
    short = ctypes.create_unicode_buffer(1024)       # o tocador não aceita caminho comprido
    if ctypes.windll.kernel32.GetShortPathNameW(path, short, 1024):
        path = short.value
    if send(f'open "{path}" type mpegvideo alias gr7palco', None, 0, None):
        return None
    try:
        send("set gr7palco time format milliseconds", None, 0, None)
        if send("status gr7palco length", out, 64, None):
            return None
        return int(out.value) / 1000 or None
    except ValueError:
        return None
    finally:
        send("close gr7palco", None, 0, None)


def track_problem(path: str) -> str | None:
    """A chave do aviso, se por dentro o áudio não é o que o final do nome diz: o Tape Deck pode recusá-lo, sem explicar.
    Acontece com faixa baixada ou convertida, como um .wav chamado .mp3."""
    try:
        with open(path, "rb") as file:
            head = file.read(12)
    except OSError:
        return None
    if head[:4] in (b"RIFF", b"RF64") and head[8:] == b"WAVE":
        kind = "wav"
    elif head[:4] == b"FORM" and head[8:] in (b"AIFF", b"AIFC"):
        kind = "aif"
    elif head[:3] == b"ID3" or len(head) > 1 and head[0] == 0xFF and head[1] >= 0xE0 and head[1] & 6:
        kind = "mp3"
    elif head[4:8] == b"ftyp" or head[:4] in (b"OggS", b"fLaC", b"\x1aE\xdf\xa3") or head[:1] == b"\xff" and head[1:2] >= b"\xf0":
        kind = "other"                     # M4A, Ogg, FLAC, WebM, AAC
    else:
        return None
    return None if Path(path).suffix.lower().replace(".aiff", ".aif") == f".{kind}" else f"stage_is_{kind}"


def make_deck(setup: Setup, length: Callable[[str], float | None]) -> tuple[Deck, tuple[str, ...]]:
    """O Tape Deck da música, e o que não deu para pôr nele (o trecho, se ele não cabe na faixa)."""
    if not setup.file:
        return Deck(), ()
    plain = Deck(setup.file, setup.speed, setup.pitch, setup.repeat == REPEAT_ALL)
    if setup.repeat != REPEAT_PART:
        return plain, ()
    whole = length(setup.file)             # o Guitar Rig guarda o trecho como parte da faixa, de 0 a 1
    if not whole or setup.start >= whole:
        return plain, ("part",)
    end = setup.end if setup.start < setup.end < whole else whole
    return replace(plain, loop=True, start=setup.start / whole, end=end / whole), ()


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def status_text(status: Status, setup: Setup, t: Translator) -> str:
    """O recado de um estado, com o que falta ajustar no Tape Deck."""
    if status.text.startswith("stage_is_"):
        return f"{t('stage_err_track')} {t(status.text)}"
    if not status.left:
        return t(status.text)
    return t("stage_done_left", items=left_text(status, setup, t))


def loose_text(status: Status, t: Translator) -> str:
    """O recado de um preset solto: os do palco que falam de música ou de palco têm a versão deles."""
    return t({"stage_checking": "preset_changing", "stage_preset": "preset_changing", "stage_done": "preset_open",
              "stage_err_no_preset": "preset_err_gone"}.get(status.text, status.text))


def left_text(status: Status, setup: Setup, t: Translator) -> str:
    """"velocidade em 80 %, tom em −2": o que ficou para ajustar à mão."""
    says = {"speed": lambda: t("stage_left_speed", n=setup.speed), "pitch": lambda: t("stage_left_pitch", n=signed(setup.pitch)),
            "part": lambda: t("stage_left_part", start=clock(setup.start), end=clock(setup.end)) if setup.end > setup.start
            else t("stage_left_from", start=clock(setup.start))}
    return ", ".join(says[part]() for part in status.left)


def signed(n: int) -> str:
    return f"+{n}" if n > 0 else f"−{-n}" if n else "0"


class Stage:
    def __init__(self, library: PresetLibrary, copies: Path, state_path: Path = DEFAULT_BUFFER_PATH):
        self.library = library
        self.tape = Tape()                 # quais faixas abertas valem agora
        self.copies = Path(copies)
        self.state_path = Path(state_path)
        self.status: Status | None = None
        self.on_end: Callable[[Status], None] | None = None      # terminou, ou falhou (chamado da thread do palco)
        self._on_stage: OnStage | None = None
        self._lock = threading.Lock()

    # ---- pedir ---------------------------------------------------------------------------------
    @property
    def busy(self) -> bool:
        return self.status is not None and self.status.state == RUNNING

    def status_of(self, song_id: str) -> Status | None:
        status = self.status
        return status if status and status.song == song_id else None

    def dismiss(self) -> None:
        """A pessoa desistiu da pergunta, ou já leu o recado."""
        with self._lock:
            if not self.busy:
                self.status = None

    def prepare(self, song: Song, replace_unsaved: bool = False) -> None:
        with self._lock:
            if self.busy:
                return
            self.status = Status(song.id, RUNNING, "stage_checking")
        threading.Thread(target=self._run, args=(song, replace_unsaved), name="palco", daemon=True).start()

    def _run(self, song: Song, replace_unsaved: bool) -> None:
        try:
            left = self._prepare(song, replace_unsaved)
            end = Status(song.id, DONE, "stage_done", left)
        except StageError as exc:
            key = exc.key == "stage_err_track" and track_problem(song.stage.file) or exc.key
            log.info("Palco pronto não terminou: %s", key)
            end = Status(song.id, ASKING if key.startswith("stage_ask") else FAILED, key)
        except Exception as exc:           # sem a mensagem: ela pode ter o caminho da faixa
            where = traceback.extract_tb(exc.__traceback__)[-1]
            log.error("Falha no palco pronto: %s em %s:%s", type(exc).__name__, Path(where.filename).name, where.lineno)
            end = Status(song.id, FAILED, "stage_err_other")
        self.status = end
        if self.on_end and end.state != ASKING:
            try:
                self.on_end(end)
            except Exception:
                log.exception("Falha ao avisar do palco pronto")

    def _say(self, song: Song, text: str) -> None:
        self.status = Status(song.id, RUNNING, text)

    # ---- fazer ---------------------------------------------------------------------------------
    def _prepare(self, song: Song, replace_unsaved: bool) -> tuple[str, ...]:
        setup = song.stage
        entry = self.library.index.get(setup.preset.lower()) if setup.preset else None
        if setup.preset and not entry:
            raise StageError("stage_err_no_preset")
        if setup.file and not Path(setup.file).is_file():
            raise StageError("stage_err_no_file")
        run = running()
        if run:
            left = self._change_live(song, run, entry[0] if entry else None, replace_unsaved)
        else:
            run, left = self._open_ready(song, entry, replace_unsaved)
        if setup.video:                    # por último: o navegador fica na frente, para a pessoa dar o play
            webbrowser.open(setup.video)
        log.info("Palco pronto")
        return left

    def _open_ready(self, song: Song, entry: tuple[str, Path, bool] | None, replace_unsaved: bool) -> tuple[tuple[int, float], tuple[str, ...]]:
        """Guitar Rig fechado: ele abre já com o preset e a faixa. Se o arquivo de estado não tem a forma conhecida, ele
        abre como abriria, e a troca é feita na janela."""
        exe = find_exe()
        if not exe:
            raise StageError("stage_err_no_gr7")
        self._say(song, "stage_opening")
        # Um preset solto não mexe na faixa que a pessoa deixou no Tape Deck; a música sem faixa abre com ele vazio.
        deck, left = (None, ()) if song.id.startswith(LOOSE) else make_deck(song.stage, duration)
        copy = None
        try:
            old = self.state_path.read_bytes()
            if entry and not replace_unsaved and self._unsaved(old):
                raise StageError("stage_ask_closed")
            new = build_state(old, deck, entry[1].read_bytes() if entry else None, *((entry[0], entry[2]) if entry else ()))
            copy = self._keep(old)
            self._write(new)
        except StageError:
            raise
        except Exception as exc:           # sem permissão, estragado ou de um jeito que não conheço: fica como está
            log.warning("Não deu para abrir o Guitar Rig já pronto (%s); troco na janela", type(exc).__name__)
        proc = subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
        run = (proc.pid, _started(proc.pid))
        window = GuitarRigWindow(proc.pid, self.library)
        window.wait(lambda: proc.poll() is not None or window.wait_window(0), OPEN_LIMIT)
        if proc.poll() is not None or not window.responding():
            if proc.poll() is not None and copy:      # fechou sozinho: da próxima vez, ele abre com o que tinha antes
                self._write(copy.read_bytes())
            raise StageError("stage_err_open")
        self._remember(song, run, ())
        if copy and (not deck or not deck.path or window.wait(lambda: window.has_open(deck.path), 10)):
            return run, left
        return run, self._change_live(song, run, entry[0] if entry else None, copy is not None or replace_unsaved)

    def _change_live(self, song: Song, run: tuple[int, float], preset: str | None, replace_unsaved: bool) -> tuple[str, ...]:
        """Guitar Rig aberto: troca o preset e a faixa na janela dele. Devolve o que ficou para ajustar à mão."""
        setup = song.stage
        window = GuitarRigWindow(run[0], self.library)
        if not window.reader.ocr.available or window.reader.ocr._get_engine() is None:
            raise StageError("stage_err_no_ocr")
        window.bring()
        on_screen = window.preset()
        if preset and on_screen != preset:
            if not replace_unsaved and window.unsaved() and not (window.untouched() and self._opened_saved(on_screen)):
                raise StageError("stage_ask")
            self._say(song, "stage_preset")
            window.load_preset(preset)
        before = live.loaded_tracks(run[0])
        left: tuple[str, ...] = ()
        if setup.file:
            self._say(song, "stage_track")
            window.load_track(setup.file)
            speed, pitch = window.set_deck(setup.repeat == REPEAT_ALL)
            # O número que não deu para ler só entra no aviso se a música pede um diferente do normal.
            wrong = {"speed": speed != setup.speed if speed is not None else setup.speed != 100,
                     "pitch": pitch != setup.pitch if pitch is not None else setup.pitch != 0,
                     "part": setup.repeat == REPEAT_PART}
            left = tuple(part for part, off in wrong.items() if off)
        self._remember(song, run, before)
        return left

    def _unsaved(self, state: bytes) -> bool:
        """O Guitar Rig fechou com um som que não está em preset nenhum: ele só existe neste arquivo."""
        info = parse_buffer(state)
        if not info or not info.chain:     # rack vazio: nada a perder
            return False
        entry = self.library.index.get((info.name or "").lower())
        return not entry or not is_saved(state, entry[1].read_bytes())

    def _opened_saved(self, on_screen: str | None) -> bool:
        """O Guitar Rig aberto, sem ninguém ter mexido, tem o som do arquivo com que abriu. Na dúvida, False: pergunta."""
        try:
            state = self.state_path.read_bytes()
            info = parse_buffer(state)
            return bool(info and on_screen and info.name == on_screen) and not self._unsaved(state)
        except Exception as exc:
            log.info("Não deu para comparar o som com o preset (%s)", type(exc).__name__)
            return False

    # ---- o arquivo de estado -------------------------------------------------------------------
    def _keep(self, data: bytes) -> Path:
        """Guarda o estado de antes em dados\\guitar-rig\\, com as últimas cópias."""
        self.copies.mkdir(parents=True, exist_ok=True)
        path = self.copies / f"LastEditBuffer-{time.strftime('%Y-%m-%d-%H%M%S')}.tle"
        path.write_bytes(data)
        if path.read_bytes() != data:      # sem cópia boa, não se mexe no original
            raise OSError("cópia diferente do original")
        for old in sorted(self.copies.glob("LastEditBuffer-*.tle"))[:-COPIES]:
            old.unlink(missing_ok=True)
        return path

    def _write(self, data: bytes) -> None:
        tmp = self.state_path.with_name("LastEditBuffer.gr7presence.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, self.state_path)   # de uma vez: o Guitar Rig nunca vê a metade

    def forget(self) -> None:
        """A pessoa apagou o repertório: as cópias do estado também têm o caminho da faixa que estava aberta."""
        self._on_stage = self.status = None
        self.tape.asleep = frozenset()
        for old in self.copies.glob("LastEditBuffer-*.tle"):
            try:
                old.unlink()
            except OSError as exc:
                log.warning("Não consegui apagar uma cópia do estado do Guitar Rig (%s)", type(exc).__name__)

    # ---- de quem é o tempo ---------------------------------------------------------------------
    def _remember(self, song: Song, run: tuple[int, float], tracks) -> None:
        """Sem faixa no Tape Deck, o programa não tem como saber que música é: vale a que ele deixou pronta."""
        if song.stage.file:
            self.tape.on_stage(time.time())
        if song.id.startswith(LOOSE):      # a pessoa foi tocar outra coisa: a música de antes sai do palco
            self._on_stage = None
            return
        presets = tuple(dict.fromkeys(p for p in (*song.presets, song.stage.preset) if p))
        self._on_stage = None if song.stage.file else OnStage(song.id, presets, run, frozenset(tracks), time.time())

    def playing(self, target: Target, preset: str | None, tracks: list[str], owner: str | None,
                seen: float | None = None) -> tuple[list[str], str | None]:
        """As faixas e a música que contam agora; `tracks` são as que valem (`tape.py`), e `owner`, a dona do preset. Uma
        faixa esquecida no Tape Deck não deixa a música dela contar pelo preset.

        A música que o programa deixou pronta sem faixa vale com um preset dela: noutro, ela espera, e volta com o preset.
        Sai do palco quando a pessoa abre uma faixa, dá play na que sobrou da música anterior ou fecha o Guitar Rig. Se a
        música não tem preset nenhum, só o de outra música a tira. Com `seen` (o loop: a hora em que leu a tela), a que
        deixou de valer sai do palco; sem ele (a janela), só consulta."""
        if owner in self.tape.asleep:
            owner = None
        now = self._on_stage
        if not now or (seen is not None and seen < now.since):
            return tracks, owner
        closed = target.pid != now.run[0] or abs(target.started_at - now.run[1]) > 2
        a_track = any(track not in now.left_over for track in tracks) or bool(tracks) and self.tape.started > now.since
        another = not now.presets and owner not in (None, now.song)
        if closed or a_track or another:
            if seen is not None:
                self._on_stage = None
            return tracks, owner
        if now.presets and preset and preset not in now.presets:
            return [], owner
        return [], now.song


def _started(pid: int) -> float:
    try:
        return psutil.Process(pid).create_time()
    except psutil.Error:
        return time.time()
