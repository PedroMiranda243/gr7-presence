"""A Retrospectiva, dentro da página Estatísticas: um mês ou um ano, como nos exemplos aprovados (Palco).

No palco, o tempo tocado, quatro números e uma barra por dia (ou por mês), com a maior acesa; embaixo, o som do período (o
mais tocado de cada tipo) e as conquistas dele. As setas passam de um mês para o outro. Os números vêm do `retrospective.py`.
"""
from __future__ import annotations

from datetime import date

from PIL import Image

from . import ui_kit as K
from .achievement_view import level_name, medal_colors, thousands
from .achievements import BY_KEY, Unlock
from .achievements_page import EMPTY, POINTS, ROW_SOFT, TITLE, Badge, badge_height, draw_badge
from .dashboard_page import LIGHT, LIGHT_OFF, META, NAME
from .i18n import Translator, format_time
from .retrospective import MONTH, YEAR, Period, Recap, first_period, recap, switched
from .stats import Stats

PAD_X, PAD_TOP, PAD_BOTTOM, GAP = 24, 20, 24, 14
STAGE_X = 28
BARS_H, BAR_W_MAX = 128, 44
FACT_GAP = 26                  # entre as duas colunas de números ao lado do tempo
KIND_W, TIME_W = 104, 76       # em "O som de", onde começa o nome, e o espaço do tempo
SOUND_ROW, FOOT_H = 44, 38
BADGES = 3
SOUNDS = ("presets", "amps", "songs", "genres")

WHEN = K.Style(17, 700, K.TEXT, display=True, width=112, line=1.2)
FACT = K.Style(21, 800, K.GLOW, display=True, width=118, line=1.05)
FACT_ROW = K.Style(17, 800, K.GLOW, display=True, width=112, line=1.2)      # numa janela estreita, os quatro numa linha
FACT_SUB = K.Style(13, 400, K.TEXT_SOFT, line=1.35)
KIND = K.Style(12.5, 400, K.MUTED, line=1.3)
BEST = K.Style(14, 600, K.TEXT, line=1.35)
AXIS = K.Style(11, 400, K.FAINT)
AXIS_BEST = K.Style(11, 700, K.AMBER)
VALUE = K.Style(12, 700, K.GLOW)


def one_or_many(t: Translator, key: str, n: int) -> str:
    return t(f"{key}_one") if n == 1 else t(key, n=n)


class RetrospectiveView:
    def __init__(self, page, stats: Stats):
        self.page = page                         # StatsPage: a janela, o dia de hoje, as conquistas e as músicas
        self.stats = stats
        self.period: Period | None = None        # None: fechada
        self._month = 0                          # o mês à mostra antes de passar para o ano

    # ---- ações ----
    @property
    def is_open(self) -> bool:
        return self.period is not None

    def open(self) -> None:
        self.period = first_period(self.stats.snapshot(), self.page.today(), self.stats.turn_hour())
        self._go(self.period)

    def close(self) -> None:
        self.period = None

    def _go(self, period: Period | None) -> None:
        self.period = period
        if period and period.month:
            self._month = period.month
        if self.page.host:
            self.page.host.view.yview_moveto(0)
        self.page.on_change()

    def _switch(self, kind: str) -> None:
        if self.period and kind != self.period.kind:
            self._go(switched(self.period, kind, self.page.today(), self._month))

    # ---- os textos ----
    @staticmethod
    def _name(period: Period, t: Translator) -> str:
        """"novembro" ou "2026", para o meio de uma frase."""
        return t("months_long").split(",")[period.month - 1] if period.month else str(period.year)

    def _full(self, period: Period, t: Translator) -> str:
        """"novembro de 2026" ou "2026"."""
        return t("retro_when", month=self._name(period, t), year=period.year) if period.month else str(period.year)

    def _lead(self, r: Recap, t: Translator) -> str:
        if not r.days:
            return t("retro_nothing_yet" if r.open else "retro_nothing", period=self._full(r.period, t))
        if r.open:                               # metade de um mês não se compara com um mês inteiro
            return one_or_many(t, "retro_so_far", r.days)
        says = one_or_many(t, "retro_days", r.days)
        if r.before < 60:
            return says
        diff, previous = r.total - r.before, self._name(r.period.moved(-1), t)
        if abs(diff) < 60:
            return f"{says} {t('retro_same', period=previous)}"
        return f"{says} {t('retro_more' if diff > 0 else 'retro_less', t=format_time(abs(diff), long=True), period=previous)}"

    def _facts(self, r: Recap, t: Translator) -> list[tuple[str, str]]:
        """Os quatro números: a sequência, a maior sessão, os presets e as conquistas (ou as sessões, sem nenhuma)."""
        if not r.days or not r.longest:
            return []
        seconds, day = r.longest
        month = t("months_long").split(",")[day.month - 1]
        out = [(one_or_many(t, "retro_streak", r.streak), one_or_many(t, "retro_streak_sub", r.streak)),
               (format_time(seconds, long=True), t("retro_longest", d=day.day, m=day.month) if r.period.kind == MONTH
                else t("retro_longest_year", d=day.day, month=month))]
        if r.presets:
            fresh = r.period.kind == MONTH and r.new_presets
            out.append((one_or_many(t, "retro_presets", r.presets),
                        t("retro_presets_new", n=r.new_presets) if fresh else one_or_many(t, "retro_presets_sub", r.presets)))
        if r.marks:
            out.append((one_or_many(t, "retro_marks", r.marks), one_or_many(t, "retro_marks_sub", r.marks)))
        if not r.marks or not r.presets:
            out.append((one_or_many(t, "retro_sessions", r.sessions), t("retro_sessions_sub")))
        return out[:4]

    def _badge(self, u: Unlock, year: bool, t: Translator) -> Badge:
        """A medalha do nível que saiu neste período, que pode não ser mais o de hoje."""
        d = BY_KEY[u.key]
        when = t("retro_on_year" if year else "retro_on", d=u.got.day, m=u.got.month)
        return Badge(u.key, d.icon, medal_colors(u.key, u.level), t(f"ach_{u.key}"),
                     f"{level_name(u.key, u.level, t)} · {when}" if d.levels else when, len(d.levels or ()), u.level, None)

    # ---- desenho ----
    def recap(self) -> Recap:
        sessions, today = self.stats.snapshot(), self.page.today()
        return recap(sessions, self.period, today, self.stats.turn_hour(), self.page.songs(), self.page.results(sessions, today))

    def render(self, width: float, scale: float, t: Translator) -> K.Rendered:
        r, year = self.recap(), self.period.kind == YEAR
        m = K.Painter(1, 1, scale)
        inner = width - 2 * PAD_X
        col = (inner - GAP) / 2
        facts, lead, total = self._facts(r, t), self._lead(r, t), format_time(r.total, long=True)
        cols = [max((max(m.measure(big, FACT), m.measure(small, FACT_SUB)) for big, small in facts[i::2]), default=0) for i in (0, 1)]
        # Os números cabem ao lado do tempo? Numa janela estreita, eles descem para uma linha só.
        beside = inner - 2 * STAGE_X - max(m.measure(total, NAME), m.measure(lead, META)) >= sum(cols) + FACT_GAP + 30
        below = bool(facts) and not beside
        stage_h = 24 + 34 + 22 + 45 + 10 + 20 + (22 + 24 + 18 if below else 0) + 26 + BARS_H + 22 + 20

        sounds = [(t(f"retro_{field}_kind"), *r.top[field]) for field in SOUNDS if field in r.top]
        badges = [self._badge(u, year, t) for u in r.unlocked[:BADGES]]
        badge_w = (col - 42 - 10 * (BADGES - 1)) / BADGES
        none = t("retro_ach_none", period=self._name(r.period, t))
        row_h = 68 + max(len(sounds) * SOUND_ROW - 6 if sounds else K.paragraph_height(m, t("list_period_empty"), EMPTY, col - 42),
                         max(badge_height(m, b, badge_w) for b in badges) + 22 + FOOT_H if badges
                         else K.paragraph_height(m, none, EMPTY, col - 42))

        height = PAD_TOP + 36 + GAP + stage_h + GAP + row_h + PAD_BOTTOM
        p = K.Painter(width, height, scale)
        regions: list[K.Region] = []
        y = PAD_TOP
        self._header(p, y, width, year, regions, t)
        y += 36 + GAP

        light = K.radial_light(p.px(inner), p.px(stage_h), p.px(inner * 0.24), p.px(-stage_h * 0.2), p.px(inner * 0.58),
                               p.px(stage_h * 1.1), LIGHT if facts else LIGHT_OFF)
        p.rrect(PAD_X, y, inner, stage_h, 18, K.STAGE, light=light)
        x, top, heading = PAD_X + STAGE_X, y + 24, self._full(r.period, t)
        self._arrow(p, x, top, -1, r.older, regions)
        name_w = p.text(x + 46, top + 6.5, heading[0].upper() + heading[1:], WHEN)
        self._arrow(p, x + 46 + name_w + 12, top, 1, r.newer, regions)
        top += 34 + 22
        p.text(x - 2, top, total, NAME)
        top += 45 + 10
        p.text(x, top, lead, META, max_w=inner - 2 * STAGE_X)
        right = PAD_X + inner - STAGE_X
        lefts = [] if beside else self._fact_row(p, facts, x, right)
        for i, (big, small) in enumerate(facts):
            if beside:
                fx, fy, style = right - sum(cols) - FACT_GAP + (i % 2) * (cols[0] + FACT_GAP), y + 28 + i // 2 * 60, FACT
            else:
                fx, fy, style = lefts[i], top + 20 + 22, FACT_ROW
            p.text(fx, fy, big, style, max_w=right - fx + 1)
            p.text(fx, fy + 24, small, FACT_SUB, max_w=right - fx + 1)
        self._bars(p, x, y + stage_h - 20 - 22 - BARS_H, inner - 2 * STAGE_X, r, t)
        y += stage_h + GAP

        name = self._name(r.period, t)
        cx, cy, cw = self.page._panel(p, PAD_X, y, col, row_h, t("retro_sound", period=name))
        if not sounds:
            p.paragraph(cx, cy, t("list_period_empty"), EMPTY, cw)
        for i, (kind, best, seconds) in enumerate(sounds):
            line = cy + i * SOUND_ROW
            if i:
                p.hline(cx, cx + cw, line - 5, K.PANEL_LINE)
            p.text(cx, line + 9, kind, KIND)
            p.text(cx + KIND_W, line + 8, best, BEST, max_w=cw - KIND_W - TIME_W)
            p.text(cx + cw, line + 9, format_time(seconds), ROW_SOFT, anchor="r")

        cx, cy, cw = self.page._panel(p, PAD_X + col + GAP, y, col, row_h, t("retro_ach", period=name))
        regions.append(self.page._see_all(p, PAD_X + inner, y, t))
        if not badges:
            p.paragraph(cx, cy, none, EMPTY, cw)
        else:
            for i, b in enumerate(badges):
                draw_badge(p, cx + i * (badge_w + 10) + badge_w / 2, cy, badge_w, b)
            foot = y + row_h - 26 - FOOT_H
            p.hline(cx, cx + cw, foot - 5, K.PANEL_LINE)
            p.text(cx, foot + 9, t("retro_points", n=thousands(r.points, t)), POINTS)
            if r.marks > len(badges):
                p.text(cx + cw, foot + 9, t("retro_more_marks", n=r.marks - len(badges)), ROW_SOFT, anchor="r")
        return K.Rendered(p.img, height, regions)

    @staticmethod
    def _fact_row(p: K.Painter, facts: list[tuple[str, str]], x: float, right: float) -> list[float]:
        """Onde começa cada número na linha de baixo: em quatro partes iguais ou, se um texto não cabe na dele, com a mesma
        folga entre um e outro."""
        quarter = (right - x) / 4
        widths = [max(p.measure(big, FACT_ROW), p.measure(small, FACT_SUB)) for big, small in facts]
        if not widths or max(widths) <= quarter - 8:
            return [x + i * quarter for i in range(len(facts))]
        gap = (right - x - sum(widths)) / max(1, len(widths) - 1)
        return [x + sum(widths[:i]) + i * gap for i in range(len(widths))]

    def _header(self, p: K.Painter, y: float, width: float, year: bool, regions: list, t: Translator) -> None:
        text = t("retro_back")
        bw = p.measure(text, K.BUTTON) + 28 + 18
        p.rrect(PAD_X, y + 1, bw, 34, 10, K.BTN_STAGE, outline=K.BTN_STAGE_LINE)
        self._chevron(p, PAD_X + 11, y + 11, -1, K.TEXT)
        p.text(PAD_X + 31, y + 1 + (34 - K.BUTTON.size * K.BUTTON.line) / 2, text, K.BUTTON)
        regions.append(K.Region(PAD_X, y + 1, PAD_X + bw, y + 35, lambda: self._go(None), "back"))
        p.text(PAD_X + bw + 16, y + 3, t("retro_title"), TITLE)
        _w, _h, segments = K.segmented(p, width - PAD_X, y, [t("retro_month"), t("retro_year")], int(year), [MONTH, YEAR],
                                       [lambda kind=kind: self._switch(kind) for kind in (MONTH, YEAR)])
        regions += segments

    @staticmethod
    def _chevron(p: K.Painter, x: float, y: float, way: int, color: str) -> None:
        img = K.icon_image("right", p.px(14), color, 2.2)
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if way < 0 else img
        p.img.paste(img, (p.px(x), p.px(y)), img)

    def _arrow(self, p: K.Painter, x: float, y: float, way: int, on: bool, regions: list) -> None:
        """A seta para o mês (ou o ano) de trás ou da frente; apagada se não há nada para lá."""
        p.rrect(x, y, 34, 34, 10, K.BTN_STAGE, outline=K.BTN_STAGE_LINE)
        self._chevron(p, x + (9.5 if way < 0 else 10.5), y + 10, way, K.TEXT if on else K.DIM)
        if on:
            regions.append(K.Region(x, y, x + 34, y + 34, lambda: self._go(self.period.moved(way)), "older" if way < 0 else "newer"))

    def _bars(self, p: K.Painter, x: float, y: float, w: float, r: Recap, t: Translator) -> None:
        slot, base = w / len(r.bars), y + BARS_H
        bw = min(BAR_W_MAX, slot * 0.62)
        peak = max(b.seconds for b in r.bars) or 1
        months = t("months_short").split(",")
        p.hline(x, x + w, base, K.GRID)
        for i, bar in enumerate(r.bars):
            bx, bh = x + i * slot + (slot - bw) / 2, bar.seconds / peak * (BARS_H - 24)
            if bar.seconds > 0:
                p.top_rounded_bar(bx, base - bh, bw, bh, 5,
                                  K.gradient(p.px(bw), max(1, p.px(bh)), K.AMBER, K.ORANGE) if bar.current else K.BAR)
            else:
                p.rect(bx, base - 2, bw, 2, K.BAR)
            if bar.current:
                self._best_label(p, bx + bw / 2, base - bh - 11, x, x + w, format_time(bar.seconds))
            day: date = bar.start
            if r.period.kind == YEAR or day.day == 1 or day.day % 5 == 0:
                p.label(bx + bw / 2, base + 14, months[day.month - 1] if r.period.kind == YEAR else str(day.day),
                        AXIS_BEST if bar.current else AXIS, anchor="m")

    @staticmethod
    def _best_label(p: K.Painter, cx: float, cy: float, left: float, right: float, text: str) -> None:
        half = p.measure(text, VALUE) / 2        # no dia 1 ou no 31, o tempo não passa da borda do gráfico
        p.label(min(max(cx, left + half), right - half), cy, text, VALUE, anchor="m")
