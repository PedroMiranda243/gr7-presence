"""Página Repertório da janela principal, desenhada pelo Pillow como nos exemplos aprovados (Palco).

Desligado (o padrão), a página explica o que ele guarda e tem o botão de ligar. Ligado, de cima para baixo: no
palco, a música aberta agora (ou a última); as faixas novas, com "Adicionar" e "Ignorar"; e as músicas, da mais
recente para a mais antiga, cada uma com os botões "Editar", que abre as opções dela ali mesmo, e "Apagar", que
pergunta antes. Quem tem um palco ganha embaixo o botão "Deixar palco pronto" (`stage_view.py`). Numa janela larga
(tela cheia), a lista vira duas colunas.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from typing import Callable

from . import ui_kit as K
from .achievements_page import LABEL
from .dashboard_page import LIGHT, LIGHT_OFF, META, NAME, NAME_MD
from .i18n import Translator, format_time
from .repertoire import LEARNING, NAME_MAX, NOTE_MAX, READY, Played, Repertoire, Song, new_song, played, suggestions
from .stage import Stage
from .stage_view import StageView
from .stats import Stats

PAD_X, PAD_TOP, PAD_BOTTOM, GAP = 24, 20, 24, 14
STAGE_H = 158
SIDE_W = 210               # a coluna da direita do palco (os presets da música)
ROW_H, NEW_ROW_H = 58, 48
MORE_H = 44                # o botão "Ver mais" embaixo das faixas novas
HEAD_H = 24                # os títulos das colunas da lista
TIME_W, LAST_W, STATUS_W, COL_GAP = 84, 92, 100, 14
NEW_SHOWN = 5              # faixas novas à mostra; o resto atrás de "Ver mais"
TWO_COLS_W = 1400          # largura a partir da qual a lista vira duas colunas
FORM_LABEL_W = 104
MENU_ROWS = 10
FILTERS = ("all", LEARNING, READY)

TITLE = K.Style(30, 800, K.TEXT, display=True, width=125, line=1.0)
H3 = K.Style(15, 700, K.TEXT, display=True, width=112, line=1.2)
SONG = K.Style(14, 600, K.TEXT, line=1.35)
SUB = K.Style(12.5, 400, K.MUTED, line=1.35)
CELL = K.Style(13, 400, K.TEXT_SOFT, line=1.35)
CELL_MUTED = K.Style(13, 400, K.MUTED, line=1.35)
NOW = K.Style(13, 600, K.GREEN, line=1.35)
NOTE = K.Style(13, 400, K.MUTED, line=1.45)
EMPTY = K.Style(13.5, 400, K.MUTED, line=1.5)
FORM = K.Style(13.5, 600, K.TEXT, line=1.3)
CHIP = K.Style(12.5, 500, K.PILL_TEXT, line=1.2)
MAIN = K.Style(13.5, 700, K.ON_ACCENT, line=1.3)
LIVE = K.Style(13, 400, K.TEXT_LEAD, line=1.3)
SEGMENT = K.Style(12.5, 600, K.MUTED, line=1.25)


def ago(day: date, today: date, t: Translator) -> str:
    """"hoje", "ontem", "há 3 dias", "há 2 semanas", "há 1 mês"."""
    n = (today - day).days
    if n <= 0:
        return t("today_word")
    if n == 1:
        return t("yesterday_word")
    if n < 7:
        return t("days_ago", n=n)
    for size, one, many in ((365, "year_ago", "years_ago"), (30, "month_ago", "months_ago"), (7, "week_ago", "weeks_ago")):
        if n >= size:
            return t(one) if n // size == 1 else t(many, n=n // size)
    raise AssertionError("inalcançável")


@dataclass
class View:
    """O que a página mostra agora, já calculado."""
    songs: list[Song]
    times: dict[str, Played]
    loose: dict[str, Played]                    # as faixas que não são de nenhuma música
    ignored: set[str]
    today: date
    kind: str = "idle"                          # o palco: "song", "new", "preset", "last" ou "idle"
    name: str = ""                              # a faixa nova, ou o preset que está contando
    song: Song | None = None
    live: set[str] = field(default_factory=set)      # as músicas abertas agora
    preset: str | None = None                   # o preset carregado no Guitar Rig


class RepertoirePage:
    key = "repertoire"
    icon = "note"
    label_key = "nav_repertoire"

    def __init__(self, config, stats: Stats, repertoire: Repertoire, stage: Stage, today: Callable[[], date] = date.today,
                 app_state: Callable[[], tuple | None] = lambda: None):
        self.config = config
        self.stats = stats
        self.repertoire = repertoire
        self.today = today
        self.app_state = app_state          # PresenceApp.last_state: preset, alvo, faixas e estado do rack
        self.stage = stage
        self.stage_view = StageView(self, stage)
        self.on_change: Callable[[], None] = lambda: None
        self.host = None
        self.filter = "all"
        self.focused: str | None = None
        self.open_id: str | None = None
        self.all_new = False                # "Ver mais" nas faixas novas
        self._draft: Song | None = None     # a música nova, até ter um nome
        self.typed: dict[str, str] = {}    # o que a pessoa está escrevendo na música aberta
        self._removing: str | None = None   # a música que espera a confirmação de "Apagar"
        self._unnamed = "Sem nome"

    # ---- ações -----------------------------------------------------------------------------------
    def _turn_on(self) -> None:
        self.config.update("repertoire", True)
        self.on_change()

    def set_filter(self, key: str) -> None:
        self.filter = key
        self.on_change()

    def find(self, song_id: str | None) -> Song | None:
        if self._draft and self._draft.id == song_id:
            return self._draft
        return next((s for s in self.repertoire.songs() if s.id == song_id), None)

    def _commit(self, song: Song) -> None:
        """Guarda a música; a nova só entra no repertório ao fechar, para "Cancelar" não deixar nada para trás."""
        if self._draft and self._draft.id == song.id:
            self._draft = song
        else:
            self.repertoire.put(song)

    def change(self, **values) -> None:
        self.save_typed()
        song = self.find(self.open_id)
        if song:
            self._commit(replace(song, **values))
        self.on_change()

    def type_in(self, part: str, text: str) -> None:
        self.typed[part] = text
        if self.host:                       # grava quando a pessoa para de digitar
            self.host.later(700, self.save_typed, key="repertoire")
        self.on_change()

    def save_typed(self) -> None:
        typed, self.typed = self.typed, {}
        song = self.find(self.open_id)
        if not typed or not song:
            return
        name = typed.get("name", song.name).strip() or song.name     # nome apagado: fica o de antes
        self._commit(replace(song, name=name, note=typed.get("note", song.note).strip(),
                             stage=self.stage_view.with_typed(song.stage, typed)))
        self.on_change()

    def focus_field(self, key: str | None) -> None:
        if key is None:
            self.save_typed()
        self.focused = key
        self.on_change()

    def flush(self) -> None:
        """A janela vai fechar: grava o que ainda esperava a pessoa parar de digitar."""
        self._close_song()

    def on_show(self) -> None:
        self.focused = None

    def _open_song(self, song_id: str) -> None:
        self._close_song()
        self.open_id = song_id
        self.on_change()

    def _close_song(self) -> None:
        self.save_typed()
        draft, self._draft = self._draft, None
        if draft and (draft.name or draft.tracks or draft.presets or draft.note or draft.stage):     # não se perde
            self.repertoire.put(draft if draft.name else replace(draft, name=self._unnamed))
        self.open_id, self._removing = None, None
        self.stage_view.reset()
        self.on_change()

    def _save_song(self) -> None:
        """O botão "Guardar". Uma música nova ainda sem nome continua aberta, com o cursor no nome."""
        self.save_typed()
        if self._draft and not self._draft.name and self.host:
            self.host.edit(f"name:{self.open_id}")
        else:
            self._close_song()

    def _cancel_new(self) -> None:
        self._draft, self.typed, self.open_id = None, {}, None
        self.on_change()

    def _new_song(self) -> None:
        self._close_song()
        self._draft = new_song()
        self.open_id = self._draft.id
        if self.host:
            self.host.edit(f"name:{self.open_id}")
        self.on_change()

    def _add(self, track: str) -> None:
        self.repertoire.put(new_song(track, [track]))
        self.on_change()

    def _ignore(self, track: str) -> None:
        self.repertoire.ignore(track)
        self.on_change()

    def _join(self, track: str) -> None:
        self.save_typed()
        song = self.find(self.open_id)
        if song:
            self.change(tracks=(*song.tracks, track), name=song.name or track[:NAME_MAX])

    def _ask_remove(self, song_id: str | None) -> None:
        self._close_song()                  # a pergunta toma o lugar da música: as opções dela se fecham
        self._removing = song_id
        self.on_change()

    def _remove(self) -> None:
        song_id, self._removing = self._removing, None
        self.repertoire.remove(song_id)
        self.on_change()

    def _show_all_new(self, on: bool) -> None:
        self.all_new = on
        self.on_change()

    # ---- dados -----------------------------------------------------------------------------------
    def _collect(self) -> View:
        songs, today = self.repertoire.songs(), self.today()
        times, loose = played(self.stats.snapshot(), songs, today, self.stats.turn_hour())
        v = View(songs, times, loose, self.repertoire.ignored(), today)
        preset, target, tracks, rack_state = self.app_state() or (None, None, [], None)
        v.preset = preset.name if preset and not rack_state else None
        by_id = {s.id: s for s in songs}
        counts = self.repertoire.song_for_preset(v.preset)
        if target:                          # a música que o palco pronto deixou, sem faixa aberta, vale mais que o preset
            tracks, counts = self.stage.playing(target, v.preset, tracks, counts)
        owner = {track: s for s in songs for track in s.tracks}
        open_songs = [owner[track] for track in tracks if track in owner]
        fresh = [track for track in tracks if track not in owner and track not in v.ignored]
        counting = by_id.get(counts) if not tracks else None
        v.live = {s.id for s in open_songs} or ({counting.id} if counting else set())
        if open_songs:
            v.kind, v.song = "song", open_songs[0]
        elif fresh:
            v.kind, v.name = "new", fresh[0]
        elif counting:
            v.kind, v.song, v.name = "preset", counting, v.preset or counting.stage.preset
        else:
            v.song = max((s for s in songs if times[s.id].days), key=lambda s: times[s.id].last, default=None)
            v.kind = "last" if v.song else "idle"
        v.songs = sorted(songs, key=lambda s: (s.id in v.live, times[s.id].last or s.added), reverse=True)
        return v

    def _shown(self, v: View) -> list[Song]:
        """As músicas da lista: o filtro, a nova no alto e a aberta sempre, para não sumir da mão da pessoa."""
        found = [s for s in v.songs if self.filter in ("all", s.status) or s.id == self.open_id]
        if self._draft:
            found.insert(0, self._draft)
        typed = {k: self.typed[k] for k in ("name", "note") if self.typed.get(k, "" if k == "name" else None) not in ("", None)}
        return [replace(s, **typed) if s.id == self.open_id else s for s in found]

    # ---- desenho ---------------------------------------------------------------------------------
    def render(self, width: float, scale: float, t: Translator) -> K.Rendered:
        self._unnamed = t("rep_unnamed")
        if not self.config["repertoire"]:
            return self._off_page(width, scale, t)
        v = self._collect()
        if self.open_id and not self.find(self.open_id):    # apagada ou restaurada por outra tela
            self.open_id, self.typed = None, {}
        m = K.Painter(1, 1, scale)
        inner = width - 2 * PAD_X
        songs = self._shown(v)
        cols = 2 if inner >= TWO_COLS_W and len(songs) > 1 else 1
        colw = (inner - 42 - (cols - 1) * 42) / cols
        half = -(-len(songs) // cols)
        columns = [songs[i * half:(i + 1) * half] for i in range(cols)]
        form = self._form(m, colw, v, t) if self.open_id else None
        col_h = max(sum(self._row_height(m, s, colw, t) + (form["total"] if s.id == self.open_id else 0) for s in c)
                    for c in columns)

        found = [(n, p) for n, p in suggestions(v.loose, v.ignored) if not (v.kind == "new" and n == v.name)]
        fresh = found if self.all_new else found[:NEW_SHOWN]
        more = len(found) > NEW_SHOWN
        new_h = 2 + 36 + 18 + 12 + len(fresh) * NEW_ROW_H - 12 + (MORE_H if more else 0)
        empty = t("rep_songs_empty") if not v.songs else t("rep_songs_empty_filter")
        songs_h = 2 + 36 + 18 + (6 + HEAD_H + col_h - 6 if songs else 12 + K.paragraph_height(m, empty, EMPTY, inner - 42))
        stage_h = self._idle_height(m, inner, t) if v.kind == "idle" else STAGE_H
        total = PAD_TOP + 36 + GAP + stage_h + GAP + (new_h + GAP if found else 0) + songs_h + PAD_BOTTOM

        p = K.Painter(width, total, scale)
        regions: list[K.Region] = []
        fields: list[K.Field] = []
        y = PAD_TOP
        p.text(PAD_X, y + 3, t("rep_title"), TITLE)
        labels = [t("rep_all"), t("rep_filter_learning"), t("rep_filter_ready")]
        sw, _h, segs = K.segmented(p, width - PAD_X, y, labels, FILTERS.index(self.filter), list(FILTERS),
                                   [lambda k=k: self.set_filter(k) for k in FILTERS])
        self._button(p, width - PAD_X - sw - 10, y + 1, t("rep_new_song"), self._new_song, "new", regions, anchor="r")
        regions += segs
        y += 36 + GAP

        self._stage(p, PAD_X, y, inner, stage_h, v, regions, t)
        y += stage_h + GAP

        if found:
            self._panel(p, PAD_X, y, inner, new_h, t("rep_new"), t("rep_new_sub"))
            ry = y + 19 + 18 + 12 - 6
            for i, (name, time) in enumerate(fresh):
                self._new_row(p, PAD_X + 21, ry, inner - 42, name, time, i, v, regions, t)
                ry += NEW_ROW_H
            if more:
                text = t("rep_new_less") if self.all_new else t("rep_new_more", n=len(found) - NEW_SHOWN)
                self._button(p, PAD_X + 21, ry + 6, text, lambda: self._show_all_new(not self.all_new), "all_new", regions)
            y += new_h + GAP

        self._panel(p, PAD_X, y, inner, songs_h, t("rep_songs"), t("rep_songs_sub"))
        if not songs:
            p.paragraph(PAD_X + 21, y + 19 + 18 + 12, empty, EMPTY, inner - 42)
        for i, column in enumerate(columns):
            x, ry = PAD_X + 21 + i * (colw + 42), y + 19 + 18 + 6 + HEAD_H
            self._heads(p, x, ry - HEAD_H, colw, t)
            for s in column:
                p.hline(x, x + colw, ry, K.PANEL_LINE)
                self._row(p, x, ry, colw, s, v, regions, t)
                if self._has_strip(s):
                    self.stage_view.draw_strip(p, x, ry + ROW_H, colw, s, regions, t)
                ry += self._row_height(p, s, colw, t)
                if s.id == self.open_id:
                    self._draw_form(p, x, ry, colw, s, form, regions, fields, t)
                    ry += form["total"]
        return K.Rendered(p.img, total, regions, fields)

    # ---- peças ----
    @staticmethod
    def _panel(p: K.Painter, x: float, y: float, w: float, h: float, title: str, sub: str) -> None:
        p.rrect(x, y, w, h, 16, K.PANEL, outline=K.PANEL_LINE)
        p.text(x + 21, y + 19, title, H3)
        p.text(x + w - 21, y + 20.5, sub, SUB, anchor="r")

    @staticmethod
    def _button(p: K.Painter, x: float, y: float, text: str, action, key: str, regions: list, anchor: str = "l",
                stage: bool = False, width: float | None = None, arrow: bool = False) -> float:
        """Botão secundário; com `width`, dessa largura (o texto comprido encurta); com `arrow`, o que abre uma lista."""
        tw, extra = p.measure(text, K.BUTTON), 28 + (18 if arrow else 0)
        w = width or tw + extra
        x0 = x - w if anchor == "r" else x
        fill, line = (K.BTN_STAGE, K.BTN_STAGE_LINE) if stage else (K.BTN, K.BTN_LINE)
        p.rrect(x0, y, w, 34, 10, fill, outline=line)
        p.text(x0 + max(14, (w - extra + 28 - tw) / 2 if not arrow else 14), y + (34 - K.BUTTON.size * K.BUTTON.line) / 2, text,
               K.BUTTON, max_w=w - extra + 1)
        if arrow:
            p.icon("down", x0 + w - 14 - 13, y + 10.5, 13, K.MUTED, stroke=2.2)
        regions.append(K.Region(x0, y, x0 + w, y + 34, action, key))
        return w

    @staticmethod
    def _main_button(p: K.Painter, x: float, y: float, text: str, action, key: str, regions: list, anchor: str = "l") -> float:
        """O botão principal, aceso; um por vez na página."""
        w = p.measure(text, MAIN) + 40
        x0 = x - w if anchor == "r" else x
        p.shadow(x0, y, w, 38, 11, (255, 90, 54, 90), dy=8, blur=20, spread=-6)
        p.rrect(x0, y, w, 38, 11, K.gradient(p.px(w), p.px(38), K.AMBER, K.ORANGE, horizontal=True))
        p.text(x0 + 20, y + (38 - MAIN.size * MAIN.line) / 2, text, MAIN)
        regions.append(K.Region(x0, y, x0 + w, y + 38, action, key, radius=11))
        return w

    @staticmethod
    def _pill(p: K.Painter, x: float, y: float, w: float, text: str, close: bool = False) -> None:
        p.rrect(x, y, w, 26, 13, K.PILL, outline=K.PILL_LINE)
        p.text(x + 11, y + (26 - CHIP.size * CHIP.line) / 2, text, CHIP, max_w=w - 22 - (18 if close else 0) + 1)
        if close:
            p.icon("close", x + w - 15 - 8, y + 5, 16, K.MUTED, stroke=2.2)

    # ---- desligado ----
    def _off_page(self, width: float, scale: float, t: Translator) -> K.Rendered:
        inner = width - 2 * PAD_X
        m = K.Painter(1, 1, scale)
        lead = t("rep_off_lead")
        facts = [(icon, t(f"rep_fact_{i}"), t(f"rep_fact_{i}_body")) for i, icon in enumerate(("clock", "check", "pen"), 1)]
        fw = (inner - 56 - 2 * 28) / 3
        lead_h = K.paragraph_height(m, lead, META, 560)
        facts_h = max(30 + K.paragraph_height(m, title, SONG, fw) + 4 + K.paragraph_height(m, body, NOTE, fw)
                      for _icon, title, body in facts)
        stage_h = 34 + 46 + 14 + lead_h + 24 + 38 + 34 + facts_h + 38
        total = PAD_TOP + 36 + GAP + stage_h + PAD_BOTTOM
        p = K.Painter(width, total, scale)
        regions: list[K.Region] = []
        p.text(PAD_X, PAD_TOP + 3, t("rep_title"), TITLE)
        x, y = PAD_X, PAD_TOP + 36 + GAP
        light = K.radial_light(p.px(inner), p.px(stage_h), p.px(inner * 0.24), p.px(-stage_h * 0.2), p.px(inner * 0.58),
                               p.px(stage_h * 1.1), LIGHT)
        p.rrect(x, y, inner, stage_h, 18, K.STAGE, light=light)
        sx, sy = x + 28, y + 34
        p.text(sx, sy, t("rep_off_title"), NAME_MD, max_w=inner - 56)
        sy += 46 + 14
        p.paragraph(sx, sy, lead, META, 560)
        sy += lead_h + 24
        self._main_button(p, sx, sy, t("rep_turn_on"), self._turn_on, "turn_on", regions)
        sy += 38 + 20
        p.hline(sx, x + inner - 28, sy, K.PANEL_LINE)
        sy += 20
        for i, (icon, title, body) in enumerate(facts):
            fx = sx + i * (fw + 28)
            p.icon(icon, fx, sy, 20, K.AMBER)
            title_h = p.paragraph(fx, sy + 30, title, SONG, fw)
            p.paragraph(fx, sy + 30 + title_h + 4, body, NOTE, fw)
        return K.Rendered(p.img, total, regions)

    # ---- o palco ----
    def _idle_height(self, m: K.Painter, w: float, t: Translator) -> float:
        return 30 + 46 + 10 + K.paragraph_height(m, t("rep_idle_body"), META, min(600, w - 56)) + 28

    def _stage(self, p: K.Painter, x: float, y: float, w: float, h: float, v: View, regions: list, t: Translator) -> None:
        on = v.kind in ("song", "new", "preset")
        light = K.radial_light(p.px(w), p.px(h), p.px(w * 0.2), p.px(-h * 0.25), p.px(w * 0.55), p.px(h * 1.3),
                               LIGHT if on else LIGHT_OFF)
        p.rrect(x, y, w, h, 18, K.STAGE, light=light)
        sx, sy = x + 28, y + 28
        if v.kind == "idle":
            p.text(sx, y + 30, t("rep_idle_title"), NAME_MD, max_w=w - 56)
            p.paragraph(sx, y + 30 + 46 + 10, t("rep_idle_body"), META, min(600, w - 56))
            return
        time = v.loose.get(v.name, Played()) if v.kind == "new" else v.times[v.song.id]
        name = v.name if v.kind == "new" else v.song.name
        says = {"song": lambda: t("rep_live"), "new": lambda: t("rep_live_new"),
                "preset": lambda: t("rep_live_preset", name=v.name),
                "last": lambda: t("rep_last_song", when=ago(time.last_day, v.today, t))}[v.kind]()
        presets = v.song.presets if v.song else ()
        text_w = w - 56 - (SIDE_W + 20 if presets or v.kind == "new" else 0)
        p.circle(sx + 4, sy + 9, 4, K.GREEN if on else K.DIM)
        p.text(sx + 16, sy, says, LIVE, max_w=text_w - 16)
        big = NAME if p.measure(name, NAME) <= text_w else NAME_MD      # nome comprido: um tamanho menor antes de cortar
        p.text(sx, sy + 30 + (NAME.size - big.size) / 2, name, big, max_w=text_w)
        total = format_time(time.seconds)
        meta = t("rep_meta", today=format_time(time.today), total=total) if time.today >= 60 else \
            t("rep_meta_total", total=total) if time.seconds >= 60 or not on else t("rep_meta_start")
        p.text(sx, sy + 30 + 52, meta, META, max_w=text_w)
        rx = x + w - 28 - SIDE_W
        if v.kind == "new":
            p.text(rx, sy + 1, t("rep_live_new_hint"), LABEL, max_w=SIDE_W)
            add = (t("rep_add"), lambda: self._add(v.name), "stage_add", regions)
            # um botão aceso por vez: com uma música aberta, ele é o "Guardar" dela
            bw = self._button(p, rx, sy + 28, *add, stage=True) if self.open_id else self._main_button(p, rx, sy + 26, *add)
            self._button(p, rx + bw + 8, sy + 28, t("rep_ignore"), lambda: self._ignore(v.name), "stage_ignore", regions,
                         stage=True)
        elif presets:
            p.text(rx, sy + 1, t("rep_presets_of"), LABEL)
            shown = presets if len(presets) <= 3 else presets[:2]
            for i, preset in enumerate(shown):
                self._pill(p, rx, sy + 26 + i * 33, min(SIDE_W, p.measure(preset, CHIP) + 22), preset)
            if len(shown) < len(presets):
                p.text(rx + 2, sy + 26 + 2 * 33 + 5, t("rep_presets_more", n=len(presets) - 2), SUB)

    # ---- faixas novas ----
    def _new_row(self, p: K.Painter, x: float, y: float, w: float, name: str, time: Played, i: int, v: View,
                 regions: list, t: Translator) -> None:
        if i:
            p.hline(x, x + w, y, K.PANEL_LINE)
        cy = y + NEW_ROW_H / 2
        b1 = self._button(p, x + w, cy - 17, t("rep_ignore"), lambda: self._ignore(name), f"ignore:{name}", regions, "r")
        b2 = self._button(p, x + w - b1 - 8, cy - 17, t("rep_add"), lambda: self._add(name), f"add:{name}", regions, "r")
        n = len(time.days)
        info = t("rep_new_days", t=format_time(time.seconds), n=n) if n > 1 else \
            f"{format_time(time.seconds)}{' ' if (v.today - time.last_day).days < 2 else ', '}{ago(time.last_day, v.today, t)}"
        ix = x + w - b1 - b2 - 8 - 20
        iw = p.text(ix, cy - CELL.size * CELL.line / 2, info, CELL_MUTED, anchor="r")
        p.text(x, cy - SONG.size * SONG.line / 2, name, SONG, max_w=ix - iw - 16 - x)

    # ---- a lista ----
    @staticmethod
    def _action_widths(p: K.Painter, t: Translator) -> tuple[float, float]:
        """A largura dos botões "Editar" e "Apagar" (ou "Cancelar"), a mesma em todas as linhas."""
        width = lambda *keys: max(p.measure(t(key), K.BUTTON) for key in keys) + 28
        return width("rep_edit"), width("rep_delete", "rep_cancel")

    def _columns(self, p: K.Painter, x: float, w: float, t: Translator) -> tuple[float, float, float]:
        """Onde começa a situação e onde terminam "Última vez" e "Tempo tocado"."""
        time_x = x + w - sum(self._action_widths(p, t)) - 8 - 24
        last_x = time_x - TIME_W - COL_GAP
        return last_x - LAST_W - COL_GAP - STATUS_W, last_x, time_x

    def _has_strip(self, s: Song) -> bool:
        """O botão do palco, embaixo da linha. A música nova e a que espera a confirmação de "Apagar" não o têm."""
        return bool(s.stage) and s.id != self._removing and not (self._draft and s.id == self._draft.id)

    def _row_height(self, m: K.Painter, s: Song, w: float, t: Translator) -> float:
        return ROW_H + (self.stage_view.strip_height(m, s, w, t) if self._has_strip(s) else 0)

    def _heads(self, p: K.Painter, x: float, y: float, w: float, t: Translator) -> None:
        status_x, last_x, time_x = self._columns(p, x, w, t)
        p.text(status_x, y + 3, t("rep_status"), LABEL)
        p.text(last_x, y + 3, t("rep_last"), LABEL, anchor="r")
        p.text(time_x, y + 3, t("rep_time"), LABEL, anchor="r")

    def _row(self, p: K.Painter, x: float, y: float, w: float, s: Song, v: View, regions: list, t: Translator) -> None:
        cy, half, right = y + ROW_H / 2, CELL.size * CELL.line / 2, x + w
        edit_w, delete_w = self._action_widths(p, t)
        draft = self._draft is not None and s.id == self._draft.id
        if s.id == self._removing:                       # a pergunta toma o lugar da linha
            # "Cancelar" fica onde estava o "Apagar": um clique duplo não apaga a música
            b1 = self._button(p, right, cy - 17, t("rep_cancel"), lambda: self._ask_remove(None), "delete_cancel", regions, "r",
                              width=delete_w)
            b2 = self._button(p, right - b1 - 8, cy - 17, t("rep_delete"), self._remove, "delete_do", regions, "r",
                              width=delete_w)
            p.text(x, cy - 19, t("rep_delete_ask", name=s.name), SONG, max_w=w - b1 - b2 - 24)
            p.text(x, cy + 1.5, t("rep_delete_hint"), SUB, max_w=w - b1 - b2 - 24)
            return
        if draft:
            b1 = self._button(p, right, cy - 17, t("rep_cancel"), self._cancel_new, "cancel_new", regions, "r", width=delete_w)
            p.text(x, cy - SONG.size * SONG.line / 2, s.name or t("rep_new_song"), SONG, max_w=w - b1 - 16)
            return
        if s.id != self.open_id:                         # aberta, quem fecha é o "Guardar" das opções
            self._button(p, right - delete_w - 8, cy - 17, t("rep_edit"), lambda: self._open_song(s.id), f"edit:{s.id}", regions,
                         "r", width=edit_w)
        self._button(p, right, cy - 17, t("rep_delete"), lambda: self._ask_remove(s.id), f"delete:{s.id}", regions, "r",
                     width=delete_w)
        time = v.times.get(s.id, Played())
        status_x, last_x, time_x = self._columns(p, x, w, t)
        p.text(time_x, cy - half, format_time(time.seconds), CELL, anchor="r")
        live = s.id in v.live
        last = t("rep_now") if live else ago(time.last_day, v.today, t) if time.last_day else t("rep_never")
        p.text(last_x, cy - half, last, NOW if live else CELL_MUTED, anchor="r")
        if s.status == READY:
            p.icon("check", status_x, cy - 7, 14, K.GREEN, stroke=2.6)
        else:
            p.circle(status_x + 7, cy, 3.5, K.AMBER)
        p.text(status_x + 20, cy - half, t("rep_ready" if s.status == READY else "rep_learning"), CELL)
        name_w = status_x - x - 16
        if s.presets:
            p.text(x, cy - 19, s.name, SONG, max_w=name_w)
            p.text(x, cy + 1.5, ", ".join(s.presets), SUB, max_w=name_w)
        else:
            p.text(x, cy - SONG.size * SONG.line / 2, s.name, SONG, max_w=name_w)

    # ---- a música aberta ----
    @staticmethod
    def _flow(m: K.Painter, names: tuple[str, ...], button: str | None, w: float,
              arrow: bool = False) -> tuple[list[tuple], float]:
        """As pílulas e o botão do fim, quebrando de linha: [(x, y, largura, nome ou None)] e a altura."""
        out, x, y = [], 0.0, 0.0
        for name in (*names, *((None,) if button else ())):
            iw = min(w, m.measure(button, K.BUTTON) + (46 if arrow else 28) if name is None else m.measure(name, CHIP) + 22 + 18)
            if x and x + iw > w:
                x, y = 0.0, y + 38
            out.append((x, y, iw, name))
            x += iw + 8
        return out, y + 34

    def _form(self, m: K.Painter, w: float, v: View, t: Translator) -> dict:
        """As medidas e o conteúdo das opções da música aberta, antes de desenhar."""
        s = self.find(self.open_id)
        fw = w - 18 - FORM_LABEL_W
        loose = sorted((n for n in v.loose if n not in s.tracks), key=lambda n: v.loose[n].last, reverse=True)
        tracks, tracks_h = self._flow(m, s.tracks, t("rep_join") if loose else None, fw, arrow=True)
        linkable = v.preset if v.preset and v.preset not in s.presets else None
        presets, presets_h = self._flow(m, s.presets, t("rep_link_preset", name=linkable) if linkable else None, fw)
        shared = [name for name in s.presets if any(name in o.presets for o in v.songs if o.id != s.id)]
        warning = t("rep_preset_shared", names=", ".join(shared)) if shared else None
        if warning:
            presets_h += 2 + K.paragraph_height(m, warning, NOTE, fw)
        rows = [34, 34 + 2, tracks_h, presets_h, 34]
        stage = self.stage_view.form(m, s, fw, v.preset, t)
        body = 12 + sum(h + 12 for h in rows) - 2 + stage["h"] + 38 + 12
        return {"loose": loose, "tracks": tracks, "presets": presets, "linkable": linkable, "warning": warning,
                "stage": stage, "rows": rows, "box": body, "total": body + 14}

    def _draw_form(self, p: K.Painter, x: float, y: float, w: float, s: Song, form: dict, regions: list, fields: list,
                   t: Translator) -> None:
        p.rrect(x - 9, y, w + 18, form["box"], 12, K.STAGE)
        lx, fx, fw = x + 9, x + 9 + FORM_LABEL_W, w - 18 - FORM_LABEL_W
        saved = self.find(self.open_id)

        def label(key: str, top: float) -> None:
            p.text(lx, top + (34 - FORM.size * FORM.line) / 2, t(key), FORM)

        def text_field(part: str, top: float, max_len: int) -> None:
            key = f"{part}:{s.id}"
            K.text_box(p, fx, top, fw, 34, focused=self.focused == key)
            fields.append(K.Field(key, fx, top, fw, 34, self.typed.get(part, getattr(saved, part)),
                                  t(f"rep_{part}_placeholder"), max_len, lambda text: self.type_in(part, text)))

        def pills(items: list[tuple], top: float, part: str, button: str, action, arrow: bool = False) -> None:
            for dx, dy, iw, name in items:
                if name is None:
                    self._button(p, fx + dx, top + dy, button, action(fx + dx, top + dy), f"add_{part}", regions, width=iw,
                                 arrow=arrow)
                    continue
                self._pill(p, fx + dx, top + dy + 4, iw, name, close=True)
                keep = tuple(n for n in getattr(saved, part) if n != name)
                regions.append(K.Region(fx + dx + iw - 30, top + dy + 4, fx + dx + iw, top + dy + 30,
                                        lambda keep=keep: self.change(**{part: keep}), f"drop_{part}:{name}", radius=13))

        def hint(text: str, top: float) -> None:
            p.text(fx, top + (34 - NOTE.size * NOTE.line) / 2, text, NOTE, max_w=fw)

        cy = y + 12
        label("rep_name", cy)
        text_field("name", cy, NAME_MAX)
        cy += 46
        label("rep_status", cy)
        labels = [t("rep_learning"), t("rep_ready")]
        seg_w = sum(p.measure(text, SEGMENT) + 24 for text in labels) + 2 + 8
        _w, _h, segs = K.segmented(p, fx + seg_w, cy, labels, 1 if s.status == READY else 0, ["status:0", "status:1"],
                                   [lambda k=k: self.change(status=k) for k in (LEARNING, READY)])
        regions += segs
        cy += 46
        label("rep_tracks", cy)
        pills(form["tracks"], cy, "tracks", t("rep_join"), lambda bx, by: lambda: self._pick_track(bx, by, form["loose"], p.s, t),
              arrow=True)
        if not form["tracks"]:
            hint(t("rep_tracks_none"), cy)
        cy += form["rows"][2] + 12
        label("rep_presets", cy)
        link = lambda: self.change(presets=(*saved.presets, form["linkable"]))
        pills(form["presets"], cy, "presets", t("rep_link_preset", name=form["linkable"]), lambda _x, _y: link)
        if not form["presets"]:
            hint(t("rep_presets_none"), cy)
        if form["warning"]:
            p.paragraph(fx, cy + form["rows"][3] - K.paragraph_height(p, form["warning"], NOTE, fw), form["warning"], NOTE, fw)
        cy += form["rows"][3] + 12
        label("rep_note", cy)
        text_field("note", cy, NOTE_MAX)
        cy += 46
        self.stage_view.draw_form(p, lx, fx, cy, fw, saved, form["stage"], regions, fields, t)
        cy += form["stage"]["h"]
        self._main_button(p, x + w - 9, cy, t("rep_save"), self._save_song, "save", regions, "r")

    def _pick_track(self, x: float, y: float, loose: list[str], scale: float, t: Translator, page: int = 0) -> None:
        """A lista das faixas que não são de nenhuma música, de 10 em 10, da mais recente para a mais antiga."""
        if not self.host:
            return
        start = page * MENU_ROWS
        options: list[tuple[object, str]] = [(name, name) for name in loose[start:start + MENU_ROWS]]
        if start + MENU_ROWS < len(loose):
            options.append((page + 1, t("rep_older")))

        def pick(value: object) -> None:
            if isinstance(value, int):
                self._pick_track(x, y, loose, scale, t, value)
            else:
                self._join(value)
        width = min(420.0, max(180.0, K.select_width(K.Painter(1, 1, scale), [text for _v, text in options])))
        self.host.open_menu(x, y + 34 + 4, width, options, None, pick, above=y - 4)
