"""Os avisos que a pessoa liga nos Extras: o resumo da semana, o lembrete da meta e o de descanso.

Aqui se decide quando avisar e se escreve o texto; quem manda é o `PresenceApp`, com o `on_note`. O que já
foi avisado fica em `dados\\avisos.json`, para reiniciar o programa não repetir. Os três vêm desligados: são
para quem quer, e aviso demais faz a pessoa desligar todos.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from .achievement_view import best_per_key, joined_names
from .achievements import Result, unlocks
from .i18n import Translator, format_time
from .stats import STREAK_DAY_SECONDS, Stats, practice_date, week_start

log = logging.getLogger(__name__)

BREAK_SECONDS = 5 * 60            # uma pausa deste tamanho já descansou: a conta volta a zero
WEEK_NAMES = 2                    # o Windows corta o aviso em 255 letras: duas conquistas e "mais N" cabem

Note = tuple[str, str]            # (título, texto)


class Reminders:
    """Quando avisar. `quiet` (programa pausado, ou ninguém para avisar) nunca avisa: o resumo e o lembrete
    esperam; o de descanso segue contando, para não disparar atrasado quando a pausa acabar."""

    def __init__(self, path: Path, now: Callable[[], float] = time.time):
        self.path = Path(path)
        self.now = now
        self._week: str | None = None        # o domingo da semana em que o resumo já foi tratado
        self._goal_day: str | None = None    # o dia de prática em que o lembrete da meta já foi tratado
        self._since: float | None = None     # desde quando o Guitar Rig está aberto sem pausa
        self._seen = 0.0                     # a última vez que ele foi visto aberto
        self._told = 0.0                     # quanto tempo seguido já foi avisado
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            week, day = data.get("week"), data.get("goal_day")
            self._week = week if isinstance(week, str) else None
            self._goal_day = day if isinstance(day, str) else None
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as exc:   # o pior que acontece é repetir um aviso
            log.warning("avisos.json ilegível (%s); recomeçando", exc)

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"version": 1, "week": self._week, "goal_day": self._goal_day}), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as exc:
            log.warning("Não consegui gravar os avisos: %s", exc)

    # ---- resumo da semana ----
    def week_due(self, on: bool, turn_hour: int, quiet: bool = False) -> date | None:
        """O domingo da semana que acabou, na primeira vez que o programa roda na semana nova. Desligado,
        acompanha as semanas em silêncio: ligar na quarta não pode trazer um resumo atrasado."""
        current = week_start(practice_date(self.now(), turn_hour)).isoformat()
        if self._week == current or quiet:
            return None
        turned = self._week is not None and self._week < current   # None: a primeira vez de todas
        self._week = current
        self._save()
        return date.fromisoformat(current) - timedelta(days=7) if turned and on else None

    # ---- lembrete da meta ----
    def goal_due(self, hour: int, missing: float, playing: bool, turn_hour: int, quiet: bool = False) -> bool:
        """Uma vez por dia, a partir de `hour` (0 = desligado), se faltam `missing` segundos para a meta. Quem
        está tocando nessa hora já lembrou. Sem tempo de cumprir antes de o dia virar, avisar só frustra."""
        if not hour or missing <= 0 or quiet:
            return False
        now = datetime.fromtimestamp(self.now())
        today = practice_date(self.now(), turn_hour).isoformat()
        since_turn = lambda h, m=0: ((h - turn_hour) % 24) * 60 + m      # minutos desde que o dia virou
        minutes = since_turn(now.hour, now.minute)
        if self._goal_day == today or minutes < since_turn(hour):
            return False
        self._goal_day = today
        self._save()
        return not playing and (24 * 60 - minutes) * 60 >= missing

    # ---- lembrete de descanso ----
    def rest_due(self, minutes: int, playing: bool, quiet: bool = False) -> float | None:
        """Os segundos seguidos com o Guitar Rig aberto, a cada `minutes` (0 = desligado). Uma pausa de 5
        minutos zera, e o PC suspenso conta como pausa."""
        now = self.now()
        if self._since is not None and not 0 <= now - self._seen < BREAK_SECONDS:
            self._since = None
        if not playing:
            return None
        if self._since is None:
            self._since, self._told = now, 0.0
        self._seen = now
        elapsed = now - self._since
        if not minutes or elapsed - self._told < minutes * 60:
            return None
        self._told = elapsed
        return None if quiet else elapsed


# ---- os textos ----------------------------------------------------------------------------------------
def week_note(stats: Stats, results: list[Result], start: date, t: Translator, goal_hours: int = 0) -> Note | None:
    """O resumo da semana que começou em `start`; None se a pessoa não tocou."""
    days = stats.day_totals()
    week = [start + timedelta(days=i) for i in range(7)]
    played = sum(days.get(d, 0.0) for d in week)
    if played < 60:
        return None
    before = sum(days.get(d - timedelta(days=7), 0.0) for d in week)
    parts = []
    if goal_hours and played >= goal_hours * 3600:
        parts.append(t("week_note_goal"))
    if before >= 60:
        diff = played - before
        parts.append(t("week_note_same") if abs(diff) < 60 else
                     t("week_note_more" if diff > 0 else "week_note_less", t=format_time(abs(diff), long=True)))
    count = sum(days.get(d, 0.0) >= STREAK_DAY_SECONDS for d in week)
    if count:
        streak = stats.summary(today=start + timedelta(days=6)).streak
        text = t("week_note_day") if count == 1 else t("week_note_days", n=count)
        parts.append(text + (t("week_note_streak", n=streak) if streak >= 2 else "") + ".")
    news = best_per_key([u for u in unlocks(results) if week[0] <= u.got <= week[-1]])
    if news:
        parts.append(t("week_note_achievements", names=joined_names(news, t, WEEK_NAMES)))
    return t("week_note_title", t=format_time(played, long=True)), " ".join(parts)


def goal_note(stats: Stats, today: date, missing: float, t: Translator) -> Note:
    played = stats.seconds_on(today)
    title = t("goal_reminder_title", t=format_time(math.ceil(missing / 60) * 60, long=True))
    body = t("goal_reminder_some", t=format_time(played, long=True)) if played >= 60 else t("goal_reminder_none")
    streak = stats.summary(today=today).streak
    if streak >= 1 and played < STREAK_DAY_SECONDS:      # com 5 min, hoje já entrou na sequência
        body += " " + t("goal_reminder_streak", n=streak + 1)
    return title, body


def rest_note(elapsed: float, t: Translator) -> Note:
    return t("rest_note_title"), t("rest_note_body", t=format_time(elapsed, long=True))
