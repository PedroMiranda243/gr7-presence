"""A retrospectiva de um mês ou de um ano: os números, a partir das sessões. Quem desenha é o `retrospective_page.py`.

Tudo em dias de prática (`stats.practice_date`): a noite do dia 31 que passa da meia-noite é do mês em que começou.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from .achievements import DISTINCT_SECONDS, Result, Unlock, unlocks
from .repertoire import Song, top_songs
from .stats import MIN_SESSION_SECONDS, STREAK_DAY_SECONDS, Bar, day_totals, practice_date, top_in

MONTH, YEAR = "month", "year"


@dataclass(frozen=True)
class Period:
    """Um mês (`month` de 1 a 12) ou um ano (`month` 0)."""
    year: int
    month: int = 0

    @property
    def kind(self) -> str:
        return MONTH if self.month else YEAR

    def moved(self, steps: int) -> "Period":
        if not self.month:
            return Period(self.year + steps)
        index = self.year * 12 + self.month - 1 + steps
        return Period(index // 12, index % 12 + 1)

    @property
    def start(self) -> date:
        return date(self.year, self.month or 1, 1)

    @property
    def end(self) -> date:
        """O primeiro dia depois dele."""
        return self.moved(1).start

    def has(self, day: date) -> bool:
        return self.start <= day < self.end


@dataclass
class Recap:
    period: Period
    bars: list[Bar]                          # um por dia ou por mês; `current` é o maior
    total: float
    before: float                            # o tempo do mês ou do ano anterior
    open: bool                               # ainda não acabou
    days: int
    streak: int                              # a maior sequência de dias dentro dele
    sessions: int
    longest: tuple[float, date] | None       # a maior sessão e o dia dela
    presets: int                             # com 1 minuto ou mais, como nas conquistas
    new_presets: int                         # desses, os que não tinham chegado a isso antes
    top: dict[str, tuple[str, float]]        # o mais tocado de cada tipo: "presets", "amps", "songs" e "genres"
    unlocked: list[Unlock]                   # uma por conquista, a que vale mais primeiro
    marks: int                               # todas as marcas do período, com os níveis da mesma conquista
    points: int
    older: bool                              # há o que ver para trás
    newer: bool


def first_period(sessions: list[dict], today: date, turn_hour: int = 0) -> Period:
    """O mês com que a página abre: o último que já acabou, ou o de agora se nada foi tocado nele."""
    now = Period(today.year, today.month)
    last = now.moved(-1)
    return last if any(last.has(practice_date(s.get("start", 0), turn_hour)) for s in sessions) else now


def switched(period: Period, kind: str, today: date, month: int = 0) -> Period:
    """O ano do mês à mostra, ou de volta ao mês em que a pessoa estava (`month`). Um mês que ainda não chegou não vale."""
    if kind == YEAR:
        return Period(period.year)
    found = Period(period.year, month or 12)
    return found if found.start <= today else Period(today.year, today.month)


def _bars(days: dict[date, float], period: Period) -> list[Bar]:
    if period.kind == YEAR:
        found = [(date(period.year, m, 1), sum(v for d, v in days.items() if d.month == m)) for m in range(1, 13)]
    else:
        every = (period.start + timedelta(days=i) for i in range((period.end - period.start).days))
        found = [(d, days.get(d, 0.0)) for d in every]
    peak = max(found, key=lambda item: item[1])[0]
    return [Bar(d, v, d == peak and v > 0) for d, v in found]


def _streak(days: dict[date, float]) -> int:
    best = run = 0
    before = None
    for d in sorted(d for d, v in days.items() if v >= STREAK_DAY_SECONDS):
        run = run + 1 if before and d - before == timedelta(days=1) else 1
        best, before = max(best, run), d
    return best


def _presets(sessions: Iterable[dict]) -> set[str]:
    """Os presets com 1 minuto ou mais na soma das sessões. Quem procura um som passa por dezenas, de poucos segundos."""
    totals: Counter = Counter()
    for s in sessions:
        totals.update(s.get("presets") or {})
    return {name for name, seconds in totals.items() if seconds >= DISTINCT_SECONDS}


def recap(sessions: list[dict], period: Period, today: date, turn_hour: int = 0, songs: list[Song] | None = None,
          results: list[Result] | tuple = ()) -> Recap:
    """`songs`: as músicas do repertório, ou None com ele desligado. `results`: a conta das conquistas, que já traz o dia
    em que cada marca saiu."""
    totals = day_totals(sessions, turn_hour)
    days = {d: v for d, v in totals.items() if period.has(d)}
    previous = period.moved(-1)
    dated = [(practice_date(s.get("start", 0), turn_hour), s) for s in sessions]
    inside = [s for d, s in dated if period.has(d)]
    known = _presets(s for d, s in dated if d < period.start)
    names = _presets(inside)
    longest = max(((float(s.get("seconds") or 0), d) for d, s in dated if period.has(d)),
                  key=lambda item: item[0], default=None)
    top = {field: top_in(inside, field, None, 1) for field in ("presets", "amps", "genres")}
    top["songs"] = top_songs(inside, songs, None, 1) if songs else []
    marks = [u for u in unlocks(list(results)) if period.has(u.got)]
    best: dict[str, Unlock] = {}
    for u in sorted(marks, key=lambda u: -u.points):      # a ordem do `unlocks` desempata: a mais nova primeiro
        best.setdefault(u.key, u)
    return Recap(period, _bars(days, period), sum(days.values()), sum(v for d, v in totals.items() if previous.has(d)),
                 period.has(today), sum(1 for v in days.values() if v >= MIN_SESSION_SECONDS), _streak(days), len(inside), longest,
                 len(names), len(names - known), {field: items[0] for field, items in top.items() if items},
                 list(best.values()), len(marks), sum(u.points for u in marks),
                 any(d < period.start for d in totals), period.end <= today)
