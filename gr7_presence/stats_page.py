"""Página Estatísticas da janela principal, desenhada pelo Pillow como no exemplo aprovado (Palco).

De cima para baixo: o gráfico com a luz na barra de hoje e os números ao lado; uma linha com 5
conquistas (as mais recentes e as mais perto do próximo nível) e o link para a página Conquistas; o
calendário dos dias tocados (16 semanas ou mais, conforme a largura) e os presets mais tocados; os
horários em que a pessoa toca e os presets que ela largou; os amplificadores e as sessões recentes, cada uma com
a sua anotação, e o botão da planilha. Com o repertório ligado, as músicas mais tocadas ficam ao lado dos
amplificadores, e as sessões recentes ocupam a largura toda. O botão Retrospectiva troca a página inteira pela
do `retrospective_page.py`.
"""
from __future__ import annotations

import logging
import math
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from . import spreadsheet
from . import ui_kit as K
from .achievements import AchievementTracker, Result, collect_facts, evaluate
from .achievements_page import Badge, badge, badge_height, draw_badge, first_session, highlights
from .i18n import Translator, format_time
from .preset_opener import PresetOpener, draw_button
from .repertoire import NOTE_MAX, Song, top_songs
from .retrospective_page import RetrospectiveView
from .stage import Stage
from .stats import (Bar, Stats, best_hours, day_totals, forgotten, hour_grid, period_bars, period_start, sessions_since, top_in,
                    week_start)

log = logging.getLogger(__name__)

PAD_X, PAD_TOP, PAD_BOTTOM, GAP = 24, 20, 24, 14
CHART_H, FACTS_W = 232, 230
GOAL_DASH = (5, 4)          # traço e espaço da linha da meta
BAR_W, BAR_W_MAX = 22, 44   # a barra do exemplo e a mais larga, em tela cheia (opção B do dono do projeto)
CHART_W_BASE = 534          # a largura do gráfico na janela padrão: até ela, a barra é a do exemplo
PERIODS = ("days", "weeks", "all")

TITLE = K.Style(30, 800, K.TEXT, display=True, width=125, line=1.0)
H3 = K.Style(15, 700, K.TEXT, display=True, width=112, line=1.2)
FACT_BIG = K.Style(24, 800, K.GLOW, display=True, width=118, line=1.05)
FACT = K.Style(14, 400, K.TEXT_SOFT, line=1.45)
ROW = K.Style(13, 400, K.TEXT, line=1.4)
ROW_SOFT = K.Style(13, 400, K.TEXT_SOFT, line=1.4)
ROW_MUTED = K.Style(13, 400, K.MUTED, line=1.4)
LIVE = K.Style(13, 600, K.GREEN, line=1.4)
NOTE = K.Style(13, 400, K.TEXT_LEAD, line=1.4)
EMPTY = K.Style(13.5, 400, K.MUTED, line=1.5)
AXIS = K.Style(11, 400, K.FAINT)
AXIS_NOW = K.Style(11, 700, K.AMBER)
GOAL = K.Style(11, 600, K.AMBER)
VALUE = K.Style(12, 700, K.GLOW)
CAL = K.Style(10.5, 400, K.FAINT, line=1.0)
LEGEND = K.Style(11.5, 400, K.FAINT)
LINK = K.Style(12.5, 600, K.AMBER, line=1.2)
LEAD = K.Style(13.5, 400, K.TEXT_SOFT, line=1.4)
GOOD = K.Style(13, 600, K.GREEN, line=1.35)
BADGE_COLS = 5
LIGHT = [(0.0, (255, 179, 71, 0.32)), (0.55, (255, 106, 61, 0.12)), (1.0, (17, 19, 26, 0.0))]
ROW_H = 6 + 13 * 1.4 + 6
REC_H = 48                               # uma sessão numa linha só, com o botão "Anotar" à direita
REC_H_NARROW = 54                        # num painel estreito, em duas linhas: o preset e, embaixo, quando e quanto tempo
REC_WIDE = 520                           # a largura a partir da qual a sessão cabe numa linha
REC_NAME, REC_TIME = 142, 24             # onde começa o preset, e o espaço entre o tempo e o botão
CAL_CELL, CAL_GAP, CAL_LEFT, CAL_TOP = 13, 4, 20, 18
CAL_WEEKS = 16           # o mínimo; janela mais larga mostra mais semanas
LIST_BAR, LIST_VALUE, LIST_NAME = 92, 56, 200   # medidas do exemplo; a barra fica com o que sobrar
HEAT_LEFT, HEAT_ROW, HEAT_CELL = 34, 18, 15      # os horários: a coluna dos dias, o passo e a altura do quadradinho
HEAT_H = 24 + 7 * HEAT_ROW + 18 + 10 + 14
HEAT_STEPS = (0.02, 0.25, 0.5, 0.75)             # do pico, onde muda o tom
OLD_ROW = 50                                     # um preset esquecido, com o botão "Tocar"


def calendar_grid(width: float) -> tuple[int, float]:
    """Semanas e passo (quadradinho + espaço) para o calendário ocupar a largura toda do painel.

    O quadradinho fica perto dos 13 px do exemplo e o que sobra vira mais semanas para trás: com
    tamanho fixo, uma janela mais larga que a do exemplo deixava um vazio à direita.
    """
    span = width - CAL_LEFT + CAL_GAP
    weeks = max(CAL_WEEKS, int(span // (CAL_CELL + CAL_GAP)))
    return weeks, span / weeks


def level(seconds: float) -> int:
    """Tom do calendário: as mesmas faixas do exemplo (até 20, 45, 75 minutos e mais)."""
    m = seconds / 60
    return 0 if seconds <= 0 else 1 if m <= 20 else 2 if m <= 45 else 3 if m <= 75 else 4


def heat_level(share: float) -> int:
    """Tom de um horário: a parte do horário mais tocado. Menos de 2 % é como nada, uma sobra de uma sessão."""
    return sum(share > step for step in HEAT_STEPS)


def hour_words(key: str, hour: int, t: Translator) -> str:
    """"das 21 h", "da meia-noite", "à 1 h": cada hora com a preposição dela."""
    return t(f"{key}_{hour}") if hour in (0, 1, 12) else t(key, n=hour)


def ago(day: date, today: date, t: Translator) -> str:
    """"há 47 dias", "há 3 meses", "há 1 ano"."""
    n = (today - day).days
    if n < 60:
        return t("days_ago", n=n)
    if n < 365:
        return t("months_ago", n=n // 30)
    return t("year_ago") if n < 730 else t("years_ago", n=n // 365)


def show_in_folder(path: Path) -> None:
    subprocess.Popen(f'explorer /select,"{path}"')      # em texto: o Explorer não entende as aspas em volta de tudo


def nice_ticks(peak_minutes: float) -> tuple[list[int], float]:
    """Linhas do gráfico em passos redondos (30 min, 1 h, 2 h…) e o topo com um pouco de folga."""
    for step in (15, 30, 60, 120, 180, 300, 600, 900, 1200, 1800, 3000, 6000, 12000):
        if peak_minutes / step <= 3.2:
            break
    count = max(1, math.ceil(peak_minutes / step - 1e-9))
    ticks = [step * i for i in range(count + 1)]
    return ticks, max(peak_minutes, ticks[-1]) * 1.1


class StatsPage:
    key = "stats"
    icon = "chart"
    label_key = "nav_stats"

    def __init__(self, stats: Stats, goal_minutes: Callable[[], int], today: Callable[[], date] = date.today,
                 achievements: AchievementTracker | None = None, clock_today: Callable[[], date] | None = None,
                 songs: Callable[[], list[Song] | None] = lambda: None, stage: Stage | None = None,
                 show_file: Callable[[Path], None] = show_in_folder):
        self.stats = stats
        self.goal_minutes = goal_minutes
        self.today = today                 # o dia de prática (Stats.today)
        self.clock_today = clock_today or today   # o do relógio, para o "hoje, 20:15" das sessões recentes
        self.achievements = achievements   # sem o registro (testes), a conta é feita aqui
        self.songs = songs                 # as músicas do repertório; None com ele desligado
        self.period = "days"
        self.on_change: Callable[[], None] = lambda: None
        self.host = None
        self.focused: str | None = None
        self.noting: float | None = None   # a sessão (o começo dela) com a anotação aberta
        self._typed: str | None = None     # o que a pessoa escreveu nela e ainda não foi gravado
        self.opener = PresetOpener(self, stage) if stage else None      # sem ele (testes), não há o botão "Tocar"
        self.show_file = show_file
        self.retro = RetrospectiveView(self, stats)
        self._sheet: Path | None = None    # a planilha que acabou de ser salva
        self._sheet_failed = False

    def _open_retro(self) -> None:
        self._close_note()
        self.retro.open()

    # ---- a planilha --------------------------------------------------------------------------
    def _export(self, t: Translator) -> None:
        self._close_note()                 # a anotação que a pessoa ainda escrevia também vai
        self._sheet, self._sheet_failed = None, False
        try:
            self._sheet = spreadsheet.save(self.stats.path.parent / spreadsheet.FOLDER, self.stats.snapshot(), self.songs(), t,
                                           self.clock_today())
        except OSError as exc:
            log.warning("Não consegui salvar a planilha: %s", exc)
            self._sheet_failed = True
        self.on_change()

    def set_period(self, period: str) -> None:
        if period != self.period:
            self.period = period
            self.on_change()

    # ---- a anotação de uma sessão ------------------------------------------------------------
    def _open_note(self, start: float) -> None:
        self._close_note()
        self.noting = start
        if self.host:
            self.host.edit(f"note:{start}")
        self.on_change()

    def _type_note(self, text: str) -> None:
        self._typed = text
        if self.host:                      # grava quando a pessoa para de digitar
            self.host.later(700, self._save_note, key="session_note")
        self.on_change()

    def _save_note(self) -> None:
        text, self._typed = self._typed, None
        if text is not None and self.noting is not None:
            self.stats.set_note(self.noting, text.strip())
            self.on_change()

    def _close_note(self) -> None:
        self._save_note()
        self.noting = None
        self.on_change()

    def focus_field(self, key: str | None) -> None:
        if key is None:
            self._save_note()
        self.focused = key
        self.on_change()

    def flush(self) -> None:
        """A janela vai fechar: grava o que ainda esperava a pessoa parar de digitar."""
        self._close_note()

    def on_show(self) -> None:
        self.focused = None
        self._sheet, self._sheet_failed = None, False
        self.retro.close()
        self._close_note()
        if self.opener and self.opener.busy:       # começou a abrir um preset, foi a outra página e voltou
            self.opener.watch()

    def go_home(self) -> None:
        """Clique na aba Estatísticas com ela aberta: sai da Retrospectiva."""
        self.on_show()

    # ---- dados -------------------------------------------------------------------------------
    def _collect(self) -> dict:
        today = self.today()
        sessions = self.stats.snapshot()
        turn = self.stats.turn_hour()
        days = day_totals(sessions, turn)
        summary = self.stats.summary(top=5, recent=5, today=today)
        goal = self._goal()
        since = period_start(today, self.period)
        current = self.stats.current
        songs = self.songs()
        return {
            "songs": None if songs is None else top_songs(sessions, songs, since, turn_hour=turn),
            "any_song": bool(songs and top_songs(sessions, songs, None, 1)),
            "today": today, "days": days, "summary": summary, "goal": goal,
            "empty": summary.total <= 0,
            "bars": period_bars(days, today, self.period),
            "presets": top_in(sessions, "presets", since, turn_hour=turn),
            "amps": top_in(sessions, "amps", since, turn_hour=turn),
            "hours": hour_grid(sessions, since, turn), "turn": turn,
            "forgotten": forgotten(sessions, today, turn, exists=self._exists()),
            "achievements": self._achievements(sessions, today, goal),
            "week_sessions": sessions_since(sessions, today - timedelta(days=6), turn),
            "live_start": current.get("start") if current else None,
        }

    def _exists(self) -> Callable[[str], bool]:
        """Se um preset do histórico ainda está no Guitar Rig. Sem biblioteca para consultar, vale o histórico."""
        index = self.opener.stage.library.index if self.opener else {}
        return (lambda name: name.lower() in index) if index else (lambda _name: True)

    def results(self, sessions: list[dict], today: date) -> list[Result]:
        return self._achievements(sessions, today, self._goal())

    def _goal(self) -> int:
        try:
            return max(0, int(self.goal_minutes() or 0))
        except (TypeError, ValueError):   # meta escrita errada no config.json: fica sem meta
            return 0

    def _achievements(self, sessions: list[dict], today: date, goal: int) -> list[Result]:
        if self.achievements is not None:
            return self.achievements.current(today)
        return evaluate(collect_facts(sessions, today, goal, self.stats.turn_hour()))

    def _facts(self, d: dict, t: Translator) -> list[tuple[str | None, str]]:
        s = d["summary"]
        if d["empty"]:
            return [(t("stats_empty_title"), t("stats_empty_body")), (None, t("stats_empty_hint"))]
        if s.streak >= 2:
            streak = (t("fact_streak", n=s.streak),
                      t("fact_streak_record") if s.streak >= s.best_streak else t("fact_streak_sub", best=s.best_streak))
        elif s.streak == 1:
            streak = (t("fact_one_day"), t("fact_one_day_sub"))
        else:
            streak = (t("fact_no_streak"), t("fact_no_streak_best", best=s.best_streak) if s.best_streak >= 2
                      else t("fact_no_streak_sub"))
        n = d["week_sessions"]
        week_sub = t("fact_week_sub", n=n) if n > 1 else t("fact_week_sub_one") if n == 1 else t("fact_week_sub_none")
        return [streak, (format_time(s.week, long=True), week_sub), (format_time(s.total, long=True), t("fact_total_sub"))]

    # ---- desenho -----------------------------------------------------------------------------
    def render(self, width: float, scale: float, t: Translator) -> K.Rendered:
        if self.retro.is_open:
            return self.retro.render(width, scale, t)
        d = self._collect()
        m = K.Painter(1, 1, scale)                      # só para medir texto
        inner = width - 2 * PAD_X
        col = (inner - GAP) / 2

        facts = self._facts(d, t)
        facts_h = sum((K.paragraph_height(m, big, FACT_BIG, FACTS_W) if big else 0)
                      + K.paragraph_height(m, small, FACT, FACTS_W) for big, small in facts) + 14 * (len(facts) - 1)
        chart_h = 2 + 40 + max(CHART_H, facts_h)
        badges = self._badges(d, t)
        badge_w = (inner - 42 - 10 * (BADGE_COLS - 1)) / BADGE_COLS
        badge_h = max(badge_height(m, b, badge_w) for b in badges)
        ach_h = 2 + 36 + 15 * 1.2 + 12 + badge_h
        cal_h = 2 + 36 + 18 + 12 + CAL_TOP + 7 * calendar_grid(col - 42)[1] - CAL_GAP + 10 + 14
        presets_h = 2 + 36 + 18 + 12 + self._list_height(m, d["presets"], col)
        amps_h = 2 + 36 + 18 + 12 + self._list_height(m, d["amps"], col)
        with_songs = d["songs"] is not None              # com as músicas, as sessões recentes ganham a sua linha
        recent_w = inner if with_songs else col
        heights = [self._session_height(m, s, recent_w - 42, t) for s in d["summary"].recent]
        recent_h = 2 + 36 + 18 + 12 + (sum(heights) or K.paragraph_height(m, t("recent_empty"), EMPTY, recent_w - 42))
        row1 = max(cal_h, presets_h)
        old = self._forgotten_rows(m, d, col - 42, t)
        habits_h = 2 + 36 + 18 + 12 + max(HEAT_H, sum(h for *_row, h in old) - 8 if old
                                          else K.paragraph_height(m, t("forgotten_empty"), EMPTY, col - 42))
        row2 = max(amps_h, 2 + 36 + 18 + 12 + self._list_height(m, d["songs"], col) if with_songs else recent_h)
        total = PAD_TOP + 36 + GAP + chart_h + GAP + ach_h + GAP + row1 + GAP + habits_h + GAP + row2 + PAD_BOTTOM
        if with_songs:
            total += GAP + recent_h

        p = K.Painter(width, total, scale)
        regions: list[K.Region] = []
        fields: list[K.Field] = []
        y = PAD_TOP
        p.text(PAD_X, y + 3, t("stats_heading"), TITLE)
        labels = [t("period_days"), t("period_weeks"), t("period_all")]
        seg_w, _h, segs = K.segmented(p, width - PAD_X, y, labels, PERIODS.index(self.period), list(PERIODS),
                                      [lambda k=k: self.set_period(k) for k in PERIODS])
        regions += segs
        if not d["empty"]:                               # sem nada tocado, não há o que rever
            draw_button(p, width - PAD_X - seg_w - 10, y + 1, t("retro_title"), self._open_retro, "retro", regions, anchor="r")
        y += 36 + GAP

        self._chart_panel(p, PAD_X, y, inner, chart_h, d, facts, facts_h, t)
        y += chart_h + GAP

        cx, cy, cw = self._panel(p, PAD_X, y, inner, ach_h, t("ach_title"))
        regions.append(self._see_all(p, PAD_X + inner, y, t))
        for i, b in enumerate(badges):
            draw_badge(p, cx + i * (badge_w + 10) + badge_w / 2, cy, badge_w, b)
        y += ach_h + GAP

        cx, cy, cw = self._panel(p, PAD_X, y, col, row1, t("cal_title"))
        self._calendar(p, cx, cy, cw, d, t)
        cx, cy, cw = self._panel(p, PAD_X + col + GAP, y, col, row1, t("stats_top_presets"))
        self._list(p, cx, cy, cw, d["presets"], t("list_presets_empty") if d["empty"] else t("list_period_empty"))
        y += row1 + GAP

        self._hours(p, *self._panel(p, PAD_X, y, col, habits_h, t("stats_hours")), d, t)
        self._forgotten(p, *self._panel(p, PAD_X + col + GAP, y, col, habits_h, t("stats_forgotten")), old, regions, t)
        y += habits_h + GAP

        amps_x = PAD_X
        if with_songs:
            cx, cy, cw = self._panel(p, PAD_X, y, col, row2, t("stats_top_songs"))
            self._list(p, cx, cy, cw, d["songs"], t("list_period_empty") if d["any_song"] else t("list_songs_empty"))
            amps_x = PAD_X + col + GAP
        cx, cy, cw = self._panel(p, amps_x, y, col, row2, t("stats_top_amps"))
        self._list(p, cx, cy, cw, d["amps"], t("list_amps_empty") if d["empty"] else t("list_period_empty"))
        if with_songs:
            y += row2 + GAP
            cx, cy, cw = self._panel(p, PAD_X, y, inner, recent_h, t("stats_recent"))
        else:
            cx, cy, cw = self._panel(p, PAD_X + col + GAP, y, col, row2, t("stats_recent"))
        self._recent(p, cx, cy, cw, d, heights, regions, fields, t)
        if d["summary"].recent:
            self._export_button(p, cx, cx + cw, y + 11, regions, t)
        return K.Rendered(p.img, total, regions, fields)

    def _panel(self, p: K.Painter, x: float, y: float, w: float, h: float, title: str) -> tuple[float, float, float]:
        p.rrect(x, y, w, h, 16, K.PANEL, outline=K.PANEL_LINE)
        p.text(x + 21, y + 19, title, H3)
        return x + 21, y + 19 + 15 * 1.2 + 12, w - 42

    # ---- gráfico ----
    def _chart_panel(self, p: K.Painter, x: float, y: float, w: float, h: float, d: dict,
                     facts: list, facts_h: float, t: Translator) -> None:
        chart_x = x + 1 + 22
        chart_w = w - 2 - 44 - FACTS_W - 24
        inner_h = h - 42
        chart_y = y + 21 + (inner_h - CHART_H) / 2
        bars: list[Bar] = d["bars"]
        slot = (chart_w - 30) / len(bars)
        light = None
        if not d["empty"]:
            now = next((i for i, b in enumerate(bars) if b.current), len(bars) - 1)
            lx = chart_x + 30 + now * slot + slot / 2 - x
            light = K.radial_light(p.px(w), p.px(h), p.px(lx), p.px(-30), p.px(110), p.px(250), LIGHT)
        p.rrect(x, y, w, h, 18, K.STAGE, outline=K.RAIL_LINE, light=light)
        self._bars(p, chart_x, chart_y, chart_w, CHART_H, bars, d["goal"], t)
        fx = chart_x + chart_w + 24
        fy = y + 21 + (inner_h - facts_h) / 2
        for big, small in facts:
            if big:
                fy += p.paragraph(fx, fy, big, FACT_BIG, FACTS_W)
            fy += p.paragraph(fx, fy, small, FACT, FACTS_W) + 14

    def _bars(self, p: K.Painter, x0: float, y0: float, w: float, h: float, bars: list[Bar], goal: int,
              t: Translator) -> None:
        pad_l, pad_b, pad_t = 30, 22, 18
        ch = h - pad_b - pad_t
        base = y0 + pad_t + ch
        slot = (w - pad_l) / len(bars)
        # Gráfico mais largo que o da janela padrão: a barra engorda na mesma proporção, até 44 px, para não
        # ficar fina e espaçada em tela cheia. Nunca passa de 62 % do espaço do dia, para não encostar.
        grow = max(1.0, w / CHART_W_BASE)
        bw = min(BAR_W_MAX, min(BAR_W, slot * 0.62) * grow, slot * 0.62)
        minutes = [b.seconds / 60 for b in bars]
        daily = self.period == "days"
        floor = 90 if daily else 360 if self.period == "weeks" else 1200
        ticks, top = nice_ticks(max(max(minutes), goal if daily else 0, floor))
        hours = ticks[1] >= 60
        for v in ticks:
            gy = base - v / top * ch
            p.hline(x0 + pad_l, x0 + w, gy, K.GRID)
            p.label(x0 + pad_l - 8, gy, f"{v // 60} h" if hours and v else str(v), AXIS, anchor="r")
        initials = t("weekday_initials").split(",")
        months = t("months_short").split(",")
        for i, (bar, m) in enumerate(zip(bars, minutes)):
            bx = x0 + pad_l + i * slot + (slot - bw) / 2
            bh = m / top * ch
            if m > 0:
                fill = K.gradient(p.px(bw), max(1, p.px(bh)), K.AMBER, K.ORANGE) if bar.current else K.BAR
                p.top_rounded_bar(bx, base - bh, bw, bh, 6, fill)
            else:
                p.rect(bx, base - 2, bw, 2, K.BAR)
            if daily:
                label = initials[(bar.start.weekday() + 1) % 7]
            elif self.period == "weeks":
                first = next((bar.start + timedelta(days=k) for k in range(7) if (bar.start + timedelta(days=k)).day == 1), None)
                label = months[first.month - 1] if first else ""
            else:
                label = months[bar.start.month - 1]
            if label:
                p.label(bx + bw / 2, y0 + h - 9, label, AXIS_NOW if bar.current else AXIS, anchor="m")
            if bar.current and m > 0:
                p.label(bx + bw / 2, base - bh - 11, str(int(m)) if daily else format_time(bar.seconds), VALUE, anchor="m")
        if daily and goal:
            self._goal_line(p, x0 + pad_l, x0 + w, base - goal / top * ch, [
                x0 + pad_l + i * slot + (slot - bw) / 2 for i, m in enumerate(minutes) if m >= goal], bw)
            p.label(x0 + pad_l + 4, base - goal / top * ch - 10, t("chart_goal", n=goal), GOAL)

    @staticmethod
    def _goal_line(p: K.Painter, x1: float, x2: float, y: float, crossed: list[float], bw: float) -> None:
        """A meta tracejada, desenhada depois das barras para ficar na frente delas. Onde ela cruza uma
        barra (`crossed`, o x de cada uma), cada traço ganha um contorno na cor do palco, que separa o
        âmbar da meta do âmbar da barra de hoje. Fora das barras não há contorno: a luz atrás da barra de
        hoje mostraria uma faixa escura."""
        on, off = GOAL_DASH
        for bx in crossed:
            x = x1 + math.floor((bx - x1) / (on + off)) * (on + off)   # o traço que começa antes da barra
            while x < bx + bw:
                a, b = max(x, bx), min(x + on, bx + bw)
                if p.px(b) > p.px(a):          # pedaço de traço com menos de 1 pixel de tela fica de fora
                    p.hline(a, b, y, K.STAGE, width=4.5)
                x += on + off
        p.hline(x1, x2, y, K.AMBER, width=1.5, dash=GOAL_DASH)

    # ---- conquistas ----
    def _badges(self, d: dict, t: Translator) -> list[Badge]:
        results = d["achievements"]
        first = first_session(results)
        return [badge(r, t, d["today"], first) for r in highlights(results, BADGE_COLS)]

    def _see_all(self, p: K.Painter, right: float, top: float, t: Translator) -> K.Region:
        """O "Ver todas ›" à direita do título do painel, que abre a página Conquistas."""
        x = right - 21
        p.icon("right", x - 13, top + 20.5, 13, K.AMBER, stroke=2.2)
        tw = p.text(x - 16, top + 19.5, t("ach_see_all"), LINK, anchor="r")
        host = lambda: getattr(self, "host", None)
        return K.Region(x - 16 - tw - 6, top + 13, x + 4, top + 13 + 28,
                        lambda: host() and host().show("achievements"), "see_all", radius=8)

    # ---- calendário ----
    def _calendar(self, p: K.Painter, x: float, y: float, w: float, d: dict, t: Translator) -> None:
        today: date = d["today"]
        weeks, step = calendar_grid(w)
        cell = step - CAL_GAP
        first = week_start(today) - timedelta(weeks=weeks - 1)
        months = t("months_short").split(",")
        initials = t("weekday_initials").split(",")
        last_col = -9
        for i in range(weeks * 7):
            day = first + timedelta(days=i)
            col = i // 7
            if day > today:
                break
            if day.day == 1 and col - last_col >= 2:
                p.text(x + CAL_LEFT + col * step, y + 1, months[day.month - 1], CAL)
                last_col = col
        for r in (1, 3, 5):
            p.label(x, y + CAL_TOP + r * step + cell / 2, initials[r], CAL)
        days = d["days"]
        for i in range(weeks * 7):
            day = first + timedelta(days=i)
            if day > today:
                break
            cx = x + CAL_LEFT + (i // 7) * step
            cy = y + CAL_TOP + (i % 7) * step
            color = K.CAL_RAMP[0 if d["empty"] else level(days.get(day, 0.0))]
            p.rrect(cx, cy, cell, cell, 3, color, outline=K.GLOW if day == today else None)
        self._legend(p, x, y + CAL_TOP + 7 * step - CAL_GAP + 10 + 7, t)

    # ---- horários ----
    def _hours(self, p: K.Painter, x: float, y: float, w: float, d: dict, t: Translator) -> None:
        """Uma linha por dia da semana e um quadradinho por hora, a partir da hora em que o dia de prática vira."""
        grid, turn = d["hours"], d["turn"]
        best = best_hours(grid)
        says = t("hours_empty")
        if best:
            day, hour = best[0], best[1] + turn
            says = t("hours_best", day=t("weekdays_on").split(",")[day], start=hour_words("hour_from", hour % 24, t),
                     end=hour_words("hour_to", (hour + 2) % 24, t))
        p.text(x, y - 3, says, LEAD, max_w=w)
        y += 27
        step, peak = (w - HEAT_LEFT + 3) / 24, max(grid.values(), default=1) or 1
        names = t("weekdays_short").lower().split(",")
        for day in range(7):
            top = y + day * HEAT_ROW
            p.label(x, top + HEAT_CELL / 2, names[day], CAL)
            for hour in range(24):
                p.rrect(x + HEAT_LEFT + hour * step, top, step - 3, HEAT_CELL, 3,
                        K.CAL_RAMP[heat_level(grid.get((day, hour), 0.0) / peak)])
        ty = y + 7 * HEAT_ROW + 6
        for hour in range(0, 24, 4):
            p.label(x + HEAT_LEFT + hour * step, ty, t("hour_label", n=(hour + turn) % 24), CAL)
        self._legend(p, x, ty + 21, t)

    @staticmethod
    def _legend(p: K.Painter, x: float, y: float, t: Translator) -> None:
        x += p.label(x, y, t("legend_less"), LEGEND) + 4
        for color in K.CAL_RAMP:
            p.rrect(x, y - 5.5, 11, 11, 3, color)
            x += 15
        p.label(x, y, t("legend_more"), LEGEND)

    # ---- os presets que ficaram para trás ----
    def _forgotten_rows(self, m: K.Painter, d: dict, w: float, t: Translator) -> list[tuple[str, str, dict | None, float]]:
        """(preset, a linha de baixo, o recado de quem está sendo aberto, altura) de cada um."""
        out = []
        for name, seconds, day in d["forgotten"]:
            says = self.opener.says(name, t) if self.opener else None
            height = 22 + self.opener.height(m, says, w) + 14 if says else OLD_ROW
            out.append((name, t("forgotten_sub", ago=ago(day, d["today"], t), t=format_time(seconds)), says, height))
        return out

    def _forgotten(self, p: K.Painter, x: float, y: float, w: float, rows: list, regions: list, t: Translator) -> None:
        if not rows:
            p.paragraph(x, y, t("forgotten_empty"), EMPTY, w)
        playable = self.opener and bool(self.opener.stage.library.index)
        for i, (name, sub, says, height) in enumerate(rows):
            if i:
                p.hline(x, x + w, y - 4, K.PANEL_LINE)
            if says:
                p.text(x, y + 2, name, ROW, max_w=w)
                self.opener.draw(p, x, y + 22, w, says, regions)
            else:
                bw = draw_button(p, x + w, y + 4, t("forgotten_play"), lambda name=name: self.opener.open(name), f"play:{name}",
                                 regions, anchor="r", off=self.opener.busy) if playable else 0
                p.text(x, y + 2, name, ROW, max_w=w - bw - 14)
                p.text(x, y + 20, sub, ROW_MUTED, max_w=w - bw - 14)
            y += height

    # ---- listas ----
    def _list_height(self, m: K.Painter, items: list, w: float) -> float:
        return len(items) * ROW_H if items else K.paragraph_height(m, "x", EMPTY, w)

    def _list(self, p: K.Painter, x: float, y: float, w: float, items: list[tuple[str, float]], empty: str) -> None:
        if not items:
            p.paragraph(x, y, empty, EMPTY, w)
            return
        # O nome fica com a coluna do exemplo (ou o que um nome comprido precisar); a barra, com o resto.
        longest = max(p.measure(name, ROW) for name, _ in items)
        name_w = min(w - LIST_BAR - LIST_VALUE - 20, max(LIST_NAME, longest + 12))
        bar_w = w - name_w - LIST_VALUE - 20
        top = items[0][1] or 1
        for i, (name, secs) in enumerate(items):
            ty = y + i * ROW_H + 6
            p.text(x, ty, name, ROW, max_w=name_w)
            bx, by = x + name_w + 10, ty + (13 * 1.4 - 6) / 2
            p.rrect(bx, by, bar_w, 6, 3, K.TRACK)
            fill_w = max(6, bar_w * secs / top)
            fill = K.gradient(p.px(fill_w), p.px(6), K.AMBER, K.ORANGE, horizontal=True) if i == 0 else K.DIM
            p.rrect(bx, by, fill_w, 6, 3, fill)
            p.text(x + w, ty, format_time(secs), ROW_SOFT, anchor="r")

    def _session_height(self, m: K.Painter, s: dict, w: float, t: Translator) -> float:
        wide, note = w >= REC_WIDE, s.get("note")
        if s.get("start") == self.noting:
            return (14.5 + 18 + 8 if wide else REC_H_NARROW) + 34 + 12
        if not note:
            return REC_H if wide else REC_H_NARROW
        note_w = self._note_box(m, w, t)[1]
        return max(REC_H, 14.5 + 18 + 3 + K.paragraph_height(m, note, NOTE, note_w) + 9) if wide else \
            REC_H_NARROW - 4 + K.paragraph_height(m, note, NOTE, note_w) + 9

    @staticmethod
    def _note_button_w(m: K.Painter, t: Translator) -> float:
        return max(m.measure(t(key), K.BUTTON) for key in ("note_add", "note_edit")) + 28

    def _note_box(self, m: K.Painter, w: float, t: Translator) -> tuple[float, float]:
        """Onde a anotação começa e a largura dela: embaixo do preset ou, num painel estreito, de ponta a ponta."""
        return (REC_NAME, w - REC_NAME - self._note_button_w(m, t) - REC_TIME - 60) if w >= REC_WIDE else (0, w)

    def _recent(self, p: K.Painter, x: float, y: float, w: float, d: dict, heights: list[float], regions: list, fields: list,
                t: Translator) -> None:
        recent = d["summary"].recent
        if not recent:
            p.paragraph(x, y, t("recent_empty"), EMPTY, w)
            return
        weekdays, wide = t("weekdays_short").split(","), w >= REC_WIDE
        for i, s in enumerate(recent):
            top = y + sum(heights[:i])
            if i:
                p.hline(x, x + w, top, K.PANEL_LINE)
            when = datetime.fromtimestamp(s.get("start", 0))
            if when.date() == self.clock_today():
                label = t("today_at", time=when.strftime("%H:%M"))
            else:
                label = f"{weekdays[(when.weekday() + 1) % 7]} {t('date_short', d=when.day, m=when.month)}, {when:%H:%M}"
            name = (s.get("last_preset")
                    or (t("plugin_host", host=s["host"]) if s.get("mode") == "plugin" and s.get("host") else s.get("host"))
                    or "Guitar Rig 7")
            live = d["live_start"] is not None and s.get("start") == d["live_start"]
            dur = t("stats_live") if live else format_time(s.get("seconds", 0))
            dur_style = LIVE if live else ROW
            start, note, noting = s.get("start"), s.get("note") or "", s.get("start") == self.noting
            bw = self._note_button_w(p, t)
            if not noting:                               # com o campo aberto, quem fecha é o "Guardar"
                text = t("note_edit" if note else "note_add")
                by = top + (7 if wide else 10)
                p.rrect(x + w - bw, by, bw, 34, 10, K.BTN, outline=K.BTN_LINE)
                p.text(x + w - bw / 2, by + (34 - K.BUTTON.size * K.BUTTON.line) / 2, text, K.BUTTON, anchor="m")
                regions.append(K.Region(x + w - bw, by, x + w, by + 34, lambda start=start: self._open_note(start),
                                        f"write:{start}"))
            if wide:
                ty = top + 14.5
                dur_w = p.text(x + w - bw - REC_TIME, ty, dur, dur_style, anchor="r")
                p.text(x, ty, label, ROW_MUTED, max_w=130)
                p.text(x + REC_NAME, ty, name, ROW, max_w=w - REC_NAME - 12 - dur_w - REC_TIME - bw)
                note_y = ty + 18
            else:
                p.text(x, top + 9, name, ROW, max_w=w - bw - 12)
                label_w = p.text(x, top + 27, label + "  ·  ", ROW_MUTED)
                p.text(x + label_w, top + 27, dur, dur_style if live else ROW_MUTED)
                note_y = top + REC_H_NARROW - 7
            note_x, note_w = self._note_box(p, w, t)
            if noting:
                self._note_field(p, x + note_x, note_y + (8 if wide else 7), w - note_x, start, note, regions, fields, t)
            elif note:
                p.paragraph(x + note_x, note_y + 3, note, NOTE, note_w)

    def _export_button(self, p: K.Painter, left: float, right: float, y: float, regions: list, t: Translator) -> None:
        """Na linha do título: o botão da planilha ou, depois de salva, o que mostra onde ela ficou."""
        if not self._sheet:
            text = t("sheet_retry" if self._sheet_failed else "sheet_export")
            draw_button(p, right, y, text, lambda: self._export(t), "export", regions, anchor="r")
            return
        left += p.measure(t("stats_recent"), H3) + 14
        path = self._sheet
        x = right - draw_button(p, right, y, t("sheet_show"), lambda: self.show_file(path), "show_sheet", regions, anchor="r") - 14
        if p.measure(t("sheet_saved"), GOOD) + 22 <= x - left:       # sem espaço, só o sinal de feito
            x -= p.text(x, y + 8, t("sheet_saved"), GOOD, anchor="r") + 7
        p.icon("check", x - 15, y + 9, 15, K.GREEN, stroke=2.6)

    def _note_field(self, p: K.Painter, x: float, y: float, w: float, start: float, note: str, regions: list, fields: list,
                    t: Translator) -> None:
        save_w = p.measure(t("note_save"), K.BUTTON) + 28
        key, fw = f"note:{start}", w - save_w - 8
        K.text_box(p, x, y, fw, 34, focused=self.focused == key)
        fields.append(K.Field(key, x, y, fw, 34, note if self._typed is None else self._typed, t("note_placeholder"), NOTE_MAX,
                              self._type_note, on_enter=self._close_note))
        K.button(p, x + w, y, t("note_save"), anchor="r")
        regions.append(K.Region(x + w - save_w, y, x + w, y + 34, self._close_note, "note_save"))
