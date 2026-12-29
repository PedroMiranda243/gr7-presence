"""O repertório: as músicas da pessoa, com as faixas do Tape Deck e os presets de cada uma.

Vem desligado (`repertoire`, no config.json). Ligado, a sessão guarda o tempo de cada faixa aberta, pelo nome
(`stats.py`), e aqui ficam as músicas, em `dados\\repertorio.json`: o nome que a pessoa deu, a situação, as
faixas e os presets ligados a ela e uma anotação. O tempo de uma música é refeito a cada leitura, a partir das
sessões, então juntar ou soltar uma faixa leva o tempo dela junto. Cada música pode ter também um palco: o preset,
o arquivo ou o vídeo e os ajustes que o `stage.py` põe no Guitar Rig.

Os nomes das músicas e das faixas são da pessoa: ficam em `dados\\` e nunca vão para o log.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Callable, Iterable

from . import files
from .stats import practice_date, practice_days

log = logging.getLogger(__name__)

LEARNING, READY = "learning", "ready"
STATUSES = (LEARNING, READY)
SUGGEST_SECONDS = 5 * 60      # com isso, uma faixa aberta vira sugestão
RETRY_SECONDS = 60.0
NAME_MAX, NOTE_MAX, LINK_MAX = 80, 280, 500
REPEAT_ALL, REPEAT_PART = "all", "part"
SPEEDS, PITCHES = (50, 150), (-12, 12)      # os limites do Tape Deck


@dataclass(frozen=True)
class Setup:
    """O palco de uma música: o que carregar no Guitar Rig para tocá-la. A faixa é um arquivo ou um vídeo."""
    preset: str = ""
    file: str = ""                    # o caminho inteiro do áudio
    video: str = ""
    speed: int = 100                  # em %
    pitch: int = 0                    # em semitons
    repeat: str = ""                  # "", REPEAT_ALL ou REPEAT_PART
    start: float = 0.0                # o trecho que repete, em segundos
    end: float = 0.0

    def __bool__(self) -> bool:
        return bool(self.preset or self.file or self.video)


@dataclass(frozen=True)
class Song:
    id: str
    name: str = ""
    status: str = LEARNING
    tracks: tuple[str, ...] = ()      # os nomes limpos do Tape Deck (`live.loaded_tracks`)
    presets: tuple[str, ...] = ()
    note: str = ""
    added: float = 0.0
    stage: Setup = Setup()


def new_song(name: str = "", tracks: Iterable[str] = (), now: float | None = None) -> Song:
    return Song(uuid.uuid4().hex[:12], name[:NAME_MAX], tracks=tuple(tracks), added=time.time() if now is None else now)


def _names(value) -> tuple[str, ...]:
    return tuple(dict.fromkeys(v for v in value if isinstance(v, str) and v)) if isinstance(value, (list, tuple)) else ()


def clean_setup(raw) -> Setup:
    """O palco como o programa grava; o que veio com o tipo errado ou fora dos limites volta ao normal."""
    if not isinstance(raw, dict):
        return Setup()
    text = lambda key: raw[key] if isinstance(raw.get(key), str) else ""

    def number(key: str, low: float, high: float, usual: float) -> float:
        value = raw.get(key)
        good = isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high
        return value if good else usual
    video = text("video") if text("video").startswith(("https://", "http://")) and not text("file") else ""
    return Setup(text("preset"), text("file"), video, int(number("speed", *SPEEDS, 100)), int(number("pitch", *PITCHES, 0)),
                 raw.get("repeat") if raw.get("repeat") in (REPEAT_ALL, REPEAT_PART) else "",
                 float(number("start", 0, 86400, 0)), float(number("end", 0, 86400, 0)))


def clean_song(raw) -> Song | None:
    """A música como o programa grava, sem o que veio com o tipo errado; None se não dá para aproveitar."""
    if not isinstance(raw, dict) or not isinstance(raw.get("id"), str) or not raw["id"]:
        return None
    text = lambda key: raw[key] if isinstance(raw.get(key), str) else ""
    added = raw.get("added")
    return Song(raw["id"], text("name"), raw.get("status") if raw.get("status") in STATUSES else LEARNING,
                _names(raw.get("tracks")), _names(raw.get("presets")), text("note"),
                float(added) if isinstance(added, (int, float)) and not isinstance(added, bool) else 0.0,
                clean_setup(raw.get("stage")))


class Repertoire:
    """As músicas e as faixas que a pessoa mandou ignorar. A janela muda e o loop consulta, cada um na sua thread."""

    def __init__(self, path: Path, now: Callable[[], float] = time.time):
        self.path = Path(path)
        self.now = now
        self.file_lock = threading.RLock()     # uma gravação por vez, e nenhuma no meio de uma cópia
        self._lock = threading.Lock()
        self._songs: list[Song] = []
        self._ignored: list[str] = []
        self._unread = False                   # o arquivo existe, mas ainda não deu para ler
        self._unsaved = False                  # a última gravação falhou
        self._last_try = 0.0
        try:
            self._songs, self._ignored = self._read()
        except OSError as exc:
            log.error("Não consegui ler o repertorio.json (%s); leio de novo antes de gravar", exc)
            self._unread = True

    # ---- persistência ----
    @staticmethod
    def _parse(data) -> tuple[list[Song], list[str]]:
        if not isinstance(data, dict) or not isinstance(data.get("songs"), list):
            raise ValueError("sem a lista de músicas")
        songs: dict[str, Song] = {}
        taken: set[str] = set()
        for song in filter(None, map(clean_song, data["songs"])):
            songs[song.id] = replace(song, tracks=tuple(t for t in song.tracks if t not in taken))
            taken.update(song.tracks)
        return list(songs.values()), list(_names(data.get("ignored")))

    def _read(self) -> tuple[list[Song], list[str]]:
        """O que está no disco. OSError se o arquivo existe e não deu para ler: aí ninguém grava por cima."""
        try:
            return self._parse(json.loads(files.read_text(self.path)))
        except FileNotFoundError:
            return [], []
        except ValueError:                     # sem o conteúdo no registro: ele tem os nomes das músicas
            log.error("repertorio.json ilegível; guardado como %s", files.move_aside(self.path).name)
            return [], []

    def _save(self) -> None:
        """Disco cheio ou arquivo preso não perde a mudança: ela fica na memória, e o loop tenta de novo."""
        with self.file_lock:
            self._last_try = self.now()
            try:
                if self._unread:
                    songs, ignored = self._read()
                    with self._lock:
                        mine = {s.id for s in self._songs}
                        self._songs = [s for s in songs if s.id not in mine] + self._songs
                        self._ignored = list(dict.fromkeys([*ignored, *self._ignored]))
                    self._unread = False
                with self._lock:
                    payload = {"version": 1, "songs": [asdict(s) for s in self._songs], "ignored": list(self._ignored)}
                files.write_text(self.path, json.dumps(payload, ensure_ascii=False, indent=1))
                self._unsaved = False
            except OSError as exc:
                log.warning("Não consegui gravar o repertório (%s); tento de novo em 1 minuto", exc)
                self._unsaved = True

    def save_if_due(self) -> None:
        if (self._unsaved or self._unread) and self.now() - self._last_try >= RETRY_SECONDS:
            self._save()

    # ---- as músicas ----
    def songs(self) -> list[Song]:
        with self._lock:
            return list(self._songs)

    def ignored(self) -> set[str]:
        with self._lock:
            return set(self._ignored)

    def put(self, song: Song) -> None:
        """Guarda uma música nova ou mudada. Uma faixa é de uma música só: ela sai de onde estava."""
        with self._lock:
            songs = [s if s.id == song.id or not set(s.tracks) & set(song.tracks)
                     else replace(s, tracks=tuple(t for t in s.tracks if t not in song.tracks)) for s in self._songs]
            known = any(s.id == song.id for s in songs)
            self._songs = [song if s.id == song.id else s for s in songs] if known else [*songs, song]
            self._ignored = [t for t in self._ignored if t not in song.tracks]
        self._save()

    def remove(self, song_id: str) -> None:
        """Tira a música. As faixas dela ficam ignoradas: senão, voltariam na hora como sugestão."""
        with self._lock:
            gone = next((s for s in self._songs if s.id == song_id), None)
            if gone is None:
                return
            self._songs = [s for s in self._songs if s.id != song_id]
            self._ignored = list(dict.fromkeys([*self._ignored, *gone.tracks]))
        self._save()

    def ignore(self, track: str) -> None:
        with self._lock:
            if track in self._ignored:
                return
            self._ignored.append(track)
        self._save()

    def clear(self) -> None:
        """Apaga tudo, a pedido da pessoa (Ajustes). O que não deu para ler também vai embora."""
        with self.file_lock:
            with self._lock:
                self._songs, self._ignored = [], []
            self._unread = False
            self._save()

    def replace(self, data: dict) -> None:
        """Troca tudo pelo que está numa cópia de segurança. ValueError se ela não serve."""
        songs, ignored = self._parse(data)
        with self.file_lock:
            with self._lock:
                self._songs, self._ignored = songs, ignored
            self._unread = False
            self._save()

    def song_for_preset(self, preset: str | None) -> str | None:
        """A música que conta tempo com este preset, sem faixa aberta: só se ele está ligado a uma só. Um
        preset usado em várias não diz qual delas a pessoa está tocando."""
        if not preset:
            return None
        found = [s.id for s in self.songs() if preset in s.presets]
        return found[0] if len(found) == 1 else None


# ---- os números --------------------------------------------------------------------------------------
@dataclass
class Played:
    """O tempo de uma música ou de uma faixa."""
    seconds: float = 0.0
    today: float = 0.0
    days: set[date] = field(default_factory=set)     # os dias de prática em que ela apareceu
    last: float = 0.0                                # o começo da sessão mais recente

    @property
    def last_day(self) -> date | None:
        return max(self.days) if self.days else None

    def add(self, session: dict, seconds: float, day: date, today_share: float) -> None:
        self.seconds += seconds
        self.today += seconds * today_share
        self.days.add(day)
        self.last = max(self.last, session.get("start", 0))


def _song_parts(session: dict, owner: dict[str, str], known: set[str]) -> Counter:
    """Os segundos de cada música numa sessão: pelas faixas dela e pelo preset, sem faixa aberta."""
    parts: Counter = Counter()
    for track, seconds in (session.get("tracks") or {}).items():
        if track in owner:
            parts[owner[track]] += seconds
    for song_id, seconds in (session.get("songs") or {}).items():
        if song_id in known:
            parts[song_id] += seconds
    return parts


def _owners(songs: Iterable[Song]) -> dict[str, str]:
    return {track: s.id for s in songs for track in s.tracks}


def song_names(session: dict, songs: list[Song]) -> list[str]:
    """As músicas de uma sessão, pelo nome que a pessoa deu, da mais tocada para a menos."""
    names = {s.id: s.name for s in songs}
    return [names[song_id] for song_id, _seconds in _song_parts(session, _owners(songs), set(names)).most_common()
            if names[song_id]]


def played(sessions: list[dict], songs: list[Song], today: date, turn_hour: int = 0) -> tuple[dict[str, Played],
                                                                                              dict[str, Played]]:
    """O tempo de cada música (pelo id) e o de cada faixa que não é de nenhuma (pelo nome)."""
    owner, known = _owners(songs), {s.id for s in songs}
    by_song: dict[str, Played] = {s.id: Played() for s in songs}
    by_track: dict[str, Played] = {}
    for s in sessions:
        if not (s.get("tracks") or s.get("songs")):
            continue
        day = practice_date(s.get("start", 0), turn_hour)
        days = practice_days(s, turn_hour)     # a sessão que passa da virada: o pedaço de hoje, em proporção
        whole = sum(days.values())
        share = days.get(today, 0.0) / whole if whole else 0.0
        for song_id, seconds in _song_parts(s, owner, known).items():
            by_song[song_id].add(s, seconds, day, share)
        for track, seconds in (s.get("tracks") or {}).items():
            if track not in owner:
                by_track.setdefault(track, Played()).add(s, seconds, day, share)
    return by_song, by_track


def suggestions(by_track: dict[str, Played], ignored: set[str]) -> list[tuple[str, Played]]:
    """As faixas novas, da mais recente para a mais antiga: abertas por 5 minutos ou mais, somando os dias."""
    found = [(name, p) for name, p in by_track.items() if name not in ignored and p.seconds >= SUGGEST_SECONDS]
    return sorted(found, key=lambda item: (item[1].last, item[1].seconds), reverse=True)


def top_songs(sessions: list[dict], songs: list[Song], since: date | None, n: int = 5,
              turn_hour: int = 0) -> list[tuple[str, float]]:
    """As `n` músicas mais tocadas desde `since`, pelo nome que a pessoa deu."""
    owner, known = _owners(songs), {s.id for s in songs}
    total: Counter = Counter()
    for s in sessions:
        if since is None or practice_date(s.get("start", 0), turn_hour) >= since:
            total.update(_song_parts(s, owner, known))
    names = {s.id: s.name for s in songs}
    return [(names[song_id], seconds) for song_id, seconds in total.most_common(n)]
