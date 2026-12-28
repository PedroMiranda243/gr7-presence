"""Histórico de prática: sessões, tempo por dia, por preset e por amplificador."""
from __future__ import annotations

import json
import logging
import math
import threading
import time
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from datetime import time as clock_time
from pathlib import Path
from typing import Callable

from . import files

log = logging.getLogger(__name__)

MIN_SESSION_SECONDS = 60     # sessões menores que isso são descartadas
STREAK_DAY_SECONDS = 5 * 60  # um dia conta para a sequência com 5 min de prática
MAX_TICK_SECONDS = 30        # protege contra saltos (PC suspenso, relógio alterado)


@dataclass
class Summary:
    today: float
    week: float
    total: float
    sessions: int
    streak: int
    best_streak: int
    top_presets: list[tuple[str, float]]
    top_amps: list[tuple[str, float]]
    recent: list[dict]


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts).date().isoformat()


# ---- o que vem do disco -------------------------------------------------------------------------------
TIMES = ("presets", "amps", "own", "genres", "sources", "tracks", "songs")     # nome -> segundos
FIRST_START, LAST_START = 2 * 86400, 4_102_444_800          # de 1970 a 2100: fora disso o Windows recusa a data


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def clean_session(raw) -> dict | None:
    """A sessão como o programa grava, sem o que veio com o tipo errado; None se não dá para aproveitar (sem
    começo ou sem duração). Um número só que virou texto fazia toda conta, de 5 em 5 segundos, dar erro."""
    if not isinstance(raw, dict) or not _is_number(raw.get("start")) or not _is_number(raw.get("seconds")):
        return None
    if not FIRST_START <= raw["start"] <= LAST_START or raw["seconds"] < 0:
        return None
    out = dict(raw)
    for key in ("days", *TIMES):
        if key in out:
            values = out[key] if isinstance(out[key], dict) else {}
            out[key] = {k: v for k, v in values.items() if _is_number(v) and (key != "days" or _is_day(k))}
    for key in ("end", "backing"):
        if key in out and not _is_number(out[key]):
            del out[key]
    if "end" in out and not FIRST_START <= out["end"] <= LAST_START:
        del out["end"]
    for key in ("mode", "host", "last_preset", "last_amp"):
        if key in out and not isinstance(out[key], str):
            out[key] = None
    if "note" in out and not isinstance(out["note"], str):
        del out["note"]
    return out


def _worth_keeping(session: dict) -> bool:
    """Abrir e fechar o Guitar Rig não é uma sessão, a não ser que a pessoa tenha anotado algo nela."""
    return session["seconds"] >= MIN_SESSION_SECONDS or bool(session.get("note"))


def _is_day(text: str) -> bool:
    try:
        return date.fromisoformat(text).year >= 1971
    except ValueError:
        return False


# ---- o dia de prática --------------------------------------------------------------------------------
# Quem toca das 23 h às 2 h tocou numa noite só. O dia de prática vira numa hora da madrugada (4 h por
# padrão), e não à meia-noite. O stats.json continua guardando o dia do relógio: a conta é feita ao ler,
# então mudar a hora nos Ajustes refaz tudo, sem mexer no que está gravado.
def practice_date(ts: float, turn_hour: int = 0) -> date:
    """O dia de prática de um instante: antes de `turn_hour`, ainda é o dia anterior."""
    when = datetime.fromtimestamp(ts)
    return when.date() - timedelta(days=1) if when.hour < turn_hour else when.date()


def practice_days(session: dict, turn_hour: int = 0) -> dict[date, float]:
    """Segundos de uma sessão por dia de prática. O que está gravado é o total de cada dia do relógio; o
    trecho antes da virada vai para o dia anterior. Só a sessão que passa pela virada precisa ser
    dividida, na proporção do relógio."""
    start = float(session.get("start") or 0)
    seconds = float(session.get("seconds") or 0)
    end = max(start, float(session.get("end") or start + seconds))
    out: dict[date, float] = {}
    for iso, secs in (session.get("days") or {_day(start): seconds}).items():
        try:
            day = date.fromisoformat(iso)
        except ValueError:              # dia escrito errado à mão no stats.json: fica de fora
            continue
        before = 0.0
        if turn_hour > 0:
            midnight = datetime.combine(day, clock_time())
            a = max(start, midnight.timestamp())
            b = min(end, (midnight + timedelta(days=1)).timestamp())
            turn = midnight.replace(hour=turn_hour).timestamp()
            if b > a:
                before = min(1.0, max(0.0, (turn - a) / (b - a)))
            else:                       # o dia gravado não bate com o começo e o fim: vale o começo
                before = 1.0 if a < turn else 0.0
        if before > 0:
            previous = day - timedelta(days=1)
            out[previous] = out.get(previous, 0.0) + secs * before
        if before < 1:
            out[day] = out.get(day, 0.0) + secs * (1 - before)
    return out


def _streaks(days: dict[date, float], today: date) -> tuple[int, int]:
    good = {d for d, secs in days.items() if secs >= STREAK_DAY_SECONDS}
    # Sequência atual: termina hoje ou, se hoje ainda não conta, ontem.
    cursor = today if today in good else today - timedelta(days=1)
    current = 0
    while cursor in good:
        current += 1
        cursor -= timedelta(days=1)
    best = run = 0
    prev = None
    for d in sorted(good):
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    return current, best


class Stats:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.sessions: list[dict] = []
        self.current: dict | None = None
        self._lock = threading.Lock()
        # Uma gravação por vez, do que se lê ao que se grava: a janela restaura uma cópia enquanto o loop
        # salva a cada minuto, e um dos dois gravaria o histórico velho por cima do novo.
        self.file_lock = threading.RLock()
        self._last_save = 0.0
        self._unsaved = False       # a última gravação falhou
        self._unread = False        # o arquivo existe, mas ainda não deu para ler
        self._tick_at = time.time()
        # A hora em que o dia de prática vira. O `app` liga na opção `day_turn_hour`; sozinha, meia-noite.
        self.turn_hour: Callable[[], int] = lambda: 0
        self._load()

    # ---- persistência --------------------------------------------------------------------
    def _load(self) -> None:
        try:
            self.sessions = self._read()
        except OSError as exc:
            log.error("Não consegui ler o stats.json (%s); leio de novo antes de gravar", exc)
            self._unread = True

    def _read(self) -> list[dict]:
        """As sessões do disco. Arquivo estragado sai do caminho, com outro nome, e o histórico recomeça.
        OSError se ele existe e não deu para ler: aí ninguém pode gravar por cima."""
        try:
            data = json.loads(files.read_text(self.path))
            if not isinstance(data, dict) or not isinstance(data.get("sessions", []), list):
                raise ValueError("sem a lista de sessões")
        except FileNotFoundError:
            return []
        except ValueError as exc:
            log.error("stats.json ilegível (%s); guardado como %s", exc, files.move_aside(self.path))
            return []
        raw = data.get("sessions", [])
        sessions = [s for s in map(clean_session, raw) if s is not None]
        if sessions != raw:
            log.warning("stats.json com dados estranhos: %d de %d sessões aproveitadas; o original ficou em %s",
                        len(sessions), len(raw), files.copy_aside(self.path))
        return sessions

    def save(self) -> None:
        with self.file_lock:
            if self._unread:                 # OSError se continuar preso
                found = self._read()
                with self._lock:
                    self.sessions = found + self.sessions
                self._unread = False
            with self._lock:
                sessions = list(self.sessions)
                if self.current and _worth_keeping(self.current):
                    sessions.append(dict(self.current))
                payload = {"version": 1, "sessions": sessions}
            files.write_text(self.path, json.dumps(payload, ensure_ascii=False, indent=1))
            self._last_save = time.time()
            self._unsaved = False

    def _autosave(self) -> None:
        """A gravação do loop: disco cheio ou arquivo preso não pode parar o Discord junto."""
        try:
            self.save()
        except OSError as exc:
            log.warning("Não consegui gravar as estatísticas (%s); tento de novo em 1 minuto", exc)
            self._last_save = time.time()
            self._unsaved = True

    def replace(self, sessions: list[dict]) -> None:
        """Troca o histórico pelo de uma cópia de segurança e grava. A sessão que está acontecendo continua;
        se a cópia foi feita no meio dela, o pedaço que veio na cópia sai, para não contar duas vezes.
        OSError se não der para gravar, e o histórico de antes volta."""
        with self.file_lock:
            with self._lock:
                before = self.sessions
                start = self.current.get("start") if self.current else None
                self.sessions = [s for s in map(clean_session, sessions) if s and (start is None or s["start"] != start)]
            try:
                self.save()
            except OSError:
                with self._lock:
                    self.sessions = before
                raise

    def save_if_due(self, every: float = 60.0) -> None:
        if (self.current or self._unsaved or self._unread) and time.time() - self._last_save >= every:
            self._autosave()

    # ---- sessão --------------------------------------------------------------------------
    def start(self, started_at: float, mode: str, host: str | None = None) -> None:
        """Começa a contar. Se este programa fechou com o Guitar Rig aberto (uma atualização, por exemplo), o
        pedaço já gravado da mesma abertura continua: senão, uma sessão só viraria duas."""
        with self._lock:
            last = self.sessions[-1] if self.sessions else None
            same = last is not None and last.get("mode") == mode and abs(last.get("start", 0) - started_at) < 2
            self.current = {
                "end": started_at, "seconds": 0.0, "mode": mode, "host": host, "last_preset": None, "last_amp": None,
                **(self.sessions.pop() if same else {}), "start": started_at,
            }
            for key in ("days", "presets", "amps"):
                self.current[key] = dict(self.current.get(key) or {})
        self._tick_at = time.time()
        log.info("Sessão iniciada (%s%s)", mode, f" em {host}" if host else "")

    def tick(self, preset: str | None, amp: str | None, now: float | None = None, *, own: bool = False,
             genres: tuple[str, ...] | list[str] = (), source: str | None = None, backing: bool = False,
             tracks: tuple[str, ...] = (), song: str | None = None) -> None:
        """Soma o tempo desde o último passo. Para as conquistas (a partir da 1.5.0), também guarda o tempo
        com preset próprio (`own`), por gênero, por fonte (guitarra, baixo) e com faixa aberta no Tape
        Deck (`backing`). Da faixa só o tempo; o nome (`tracks`) só chega aqui com o repertório ligado, e
        `song` é a música (o id) que conta pelo preset quando não há faixa."""
        if not self.current:
            return
        now = now or time.time()
        dt = min(max(0.0, now - self._tick_at), MAX_TICK_SECONDS)
        self._tick_at = now
        with self._lock:
            cur = self.current
            cur["seconds"] += dt
            cur["end"] = now
            day = _day(now)
            cur["days"][day] = cur["days"].get(day, 0.0) + dt
            if preset:
                cur["presets"][preset] = cur["presets"].get(preset, 0.0) + dt
                cur["last_preset"] = preset
                if own:
                    mine = cur.setdefault("own", {})
                    mine[preset] = mine.get(preset, 0.0) + dt
            if amp:
                cur["amps"][amp] = cur["amps"].get(amp, 0.0) + dt
                cur["last_amp"] = amp
            for genre in genres or ():
                by_genre = cur.setdefault("genres", {})
                by_genre[genre] = by_genre.get(genre, 0.0) + dt
            if source:
                sources = cur.setdefault("sources", {})
                sources[source] = sources.get(source, 0.0) + dt
            if backing:
                cur["backing"] = cur.get("backing", 0.0) + dt
            for track in tracks:     # duas abertas dividem o tempo: a soma nunca passa do que foi tocado
                by_track = cur.setdefault("tracks", {})
                by_track[track] = by_track.get(track, 0.0) + dt / len(tracks)
            if song:
                by_song = cur.setdefault("songs", {})
                by_song[song] = by_song.get(song, 0.0) + dt

    def set_note(self, start: float, text: str) -> None:
        """Guarda a anotação da sessão que começou em `start`, a de agora ou uma antiga; vazia, tira."""
        def noted(session: dict) -> dict:
            return {**{k: v for k, v in session.items() if k != "note"}, **({"note": text} if text else {})}
        with self.file_lock:
            with self._lock:
                if self.current and self.current["start"] == start:
                    self.current = noted(self.current)
                else:
                    self.sessions = [noted(s) if s["start"] == start else s for s in self.sessions]
            self._autosave()

    def forget_songs(self) -> None:
        """Apaga de todas as sessões o que o repertório guardou (os nomes das faixas). O tempo tocado fica."""
        with self.file_lock:
            with self._lock:
                self.sessions = [{k: v for k, v in s.items() if k not in ("tracks", "songs")} for s in self.sessions]
                for key in ("tracks", "songs"):
                    (self.current or {}).pop(key, None)
            self._autosave()

    def end(self) -> None:
        with self._lock:
            cur, self.current = self.current, None
            if cur and _worth_keeping(cur):
                self.sessions.append(cur)
                log.info("Sessão encerrada: %.0f s", cur["seconds"])
            elif cur:
                log.info("Sessão curta (%.0f s) descartada", cur["seconds"])
        self._autosave()

    # ---- números -------------------------------------------------------------------------
    def snapshot(self) -> list[dict]:
        """Cópia de todas as sessões, com a que está acontecendo agora no fim."""
        with self._lock:
            return list(self.sessions) + ([self._copy(self.current)] if self.current else [])

    @staticmethod
    def _copy(session: dict) -> dict:
        """A sessão de agora sem dividir nada com o loop, que segue somando enquanto a janela lê."""
        return {k: dict(v) if isinstance(v, dict) else v for k, v in session.items()}

    def today(self) -> date:
        """O dia de prática de agora: às 2 h da manhã, com a virada às 4 h, ainda é ontem."""
        return practice_date(time.time(), self.turn_hour())

    def day_totals(self, sessions: list[dict] | None = None) -> dict[date, float]:
        """Segundos tocados por dia de prática, com a sessão de agora."""
        return day_totals(self.snapshot() if sessions is None else sessions, self.turn_hour())

    def seconds_on(self, day: date) -> float:
        """Segundos tocados num dia de prática, com a sessão de agora."""
        return self.day_totals().get(day, 0.0)

    def week_seconds(self, day: date) -> float:
        """Segundos tocados na semana de `day`, de domingo a sábado."""
        first, days = week_start(day), self.day_totals()
        return sum(days.get(first + timedelta(days=i), 0.0) for i in range(7))

    def summary(self, top: int = 5, recent: int = 8, today: date | None = None) -> Summary:
        today = today or self.today()
        sessions = self.snapshot()
        days = self.day_totals(sessions)
        presets: Counter = Counter()
        amps: Counter = Counter()
        for s in sessions:
            presets.update(s.get("presets") or {})
            amps.update(s.get("amps") or {})
        week_start = today - timedelta(days=6)
        week = sum(v for d, v in days.items() if week_start <= d <= today)
        streak, best = _streaks(days, today)
        return Summary(
            today=days.get(today, 0.0),
            week=week,
            total=sum(days.values()),
            sessions=len(sessions),
            streak=streak,
            best_streak=best,
            top_presets=presets.most_common(top),
            top_amps=amps.most_common(top),
            recent=sorted(sessions, key=lambda s: s.get("start", 0), reverse=True)[:recent],
        )


# ---- números para a página de estatísticas ---------------------------------------------------------
@dataclass
class Bar:
    start: date        # o dia, o domingo da semana ou o dia 1 do mês
    seconds: float
    current: bool      # hoje, esta semana ou este mês


def day_totals(sessions: list[dict], turn_hour: int = 0) -> dict[date, float]:
    """Segundos tocados por dia de prática (o do relógio, com `turn_hour` 0)."""
    days: dict[date, float] = {}
    for s in sessions:
        for day, secs in practice_days(s, turn_hour).items():
            days[day] = days.get(day, 0.0) + secs
    return days


def week_start(d: date) -> date:
    """O domingo da semana, como nas colunas do calendário."""
    return d - timedelta(days=(d.weekday() + 1) % 7)


def _month_start(d: date, back: int = 0) -> date:
    index = d.year * 12 + d.month - 1 - back
    return date(index // 12, index % 12 + 1, 1)


def period_start(today: date, period: str) -> date | None:
    """Primeiro dia que conta no período: "days" (14 dias), "weeks" (16 semanas) ou "all"."""
    if period == "days":
        return today - timedelta(days=13)
    if period == "weeks":
        return week_start(today) - timedelta(weeks=15)
    return None


def period_bars(days: dict[date, float], today: date, period: str) -> list[Bar]:
    """Barras do gráfico: 14 dias, 16 semanas ou os últimos 12 meses (em "all")."""
    if period == "days":
        return [Bar(d, days.get(d, 0.0), d == today) for d in (today - timedelta(days=13 - i) for i in range(14))]
    if period == "weeks":
        first = week_start(today) - timedelta(weeks=15)
        bars = []
        for i in range(16):
            start = first + timedelta(weeks=i)
            secs = sum(v for d, v in days.items() if start <= d < start + timedelta(weeks=1))
            bars.append(Bar(start, secs, i == 15))
        return bars
    bars = []
    for back in range(11, -1, -1):
        start = _month_start(today, back)
        secs = sum(v for d, v in days.items() if (d.year, d.month) == (start.year, start.month))
        bars.append(Bar(start, secs, back == 0))
    return bars


def top_in(sessions: list[dict], field: str, since: date | None, n: int = 5,
           turn_hour: int = 0) -> list[tuple[str, float]]:
    """Os `n` presets (field="presets") ou amplificadores ("amps") mais tocados desde `since`."""
    total: Counter = Counter()
    for s in sessions:
        if since is None or practice_date(s.get("start", 0), turn_hour) >= since:
            total.update(s.get(field) or {})
    return total.most_common(n)


def sessions_since(sessions: list[dict], since: date, turn_hour: int = 0) -> int:
    return sum(1 for s in sessions if practice_date(s.get("start", 0), turn_hour) >= since)


# ---- a que horas, e o que ficou para trás ------------------------------------------------------------
LONGEST_SPAN = 7 * 86400     # um fim gravado com o relógio do PC errado não pode virar anos de horas para somar
FORGOTTEN_SECONDS, FORGOTTEN_DAYS = 10 * 60, 30


def hour_grid(sessions: list[dict], since: date | None = None, turn_hour: int = 0) -> dict[tuple[int, int], float]:
    """Segundos tocados por (dia da semana, hora) do dia de prática: domingo é 0, e a hora 0 é a da virada. Quem toca na
    sexta até as 2 h vê tudo na linha da sexta. A sessão guarda quanto durou, não o que foi tocado em cada hora: o tempo
    dela é repartido por igual do começo ao fim."""
    grid: dict[tuple[int, int], float] = {}
    for s in sessions:
        start, seconds = float(s.get("start") or 0), float(s.get("seconds") or 0)
        end = float(s.get("end") or 0)
        if not start < end <= start + LONGEST_SPAN:
            end = start + min(seconds, LONGEST_SPAN)
        if seconds <= 0 or end <= start:
            continue
        rate, at = seconds / (end - start), start
        while at < end:
            clock = datetime.fromtimestamp(at)
            stop = min(end, at + 3600 - clock.minute * 60 - clock.second - clock.microsecond / 1e6)
            when = clock - timedelta(hours=turn_hour)
            if since is None or when.date() >= since:
                cell = ((when.weekday() + 1) % 7, when.hour)
                grid[cell] = grid.get(cell, 0.0) + (stop - at) * rate
            at = stop
    return grid


def best_hours(grid: dict[tuple[int, int], float]) -> tuple[int, int] | None:
    """O dia da semana e a primeira das duas horas seguidas com mais tempo; None sem tempo nenhum."""
    if not grid:
        return None
    # no empate, a que começa quando a pessoa começa: só às 20 h é "das 20 h às 22 h", e não "das 19 h às 21 h"
    return max(((d, h) for d in range(7) for h in range(23)),
               key=lambda cell: (grid.get(cell, 0.0) + grid.get((cell[0], cell[1] + 1), 0.0), grid.get(cell, 0.0)))


def last_played(sessions: list[dict], turn_hour: int = 0) -> dict[str, tuple[float, date]]:
    """De cada preset, o tempo somado e o último dia de prática em que ele apareceu."""
    out: dict[str, tuple[float, date]] = {}
    for s in sessions:
        day = practice_date(s.get("start", 0), turn_hour)
        for name, secs in (s.get("presets") or {}).items():
            before, last = out.get(name, (0.0, day))
            out[name] = before + secs, max(last, day)
    return out


def forgotten(sessions: list[dict], today: date, turn_hour: int = 0, n: int = 4,
              exists: Callable[[str], bool] = lambda _name: True) -> list[tuple[str, float, date]]:
    """Os presets que a pessoa tocou bastante e largou, do mais tocado para o menos: (nome, segundos, último dia). Os que
    não estão mais no Guitar Rig (`exists`) ficam de fora: não dá para voltar a eles."""
    old = [(name, secs, day) for name, (secs, day) in last_played(sessions, turn_hour).items()
           if secs >= FORGOTTEN_SECONDS and (today - day).days >= FORGOTTEN_DAYS]
    return [item for item in sorted(old, key=lambda item: -item[1]) if exists(item[0])][:n]
