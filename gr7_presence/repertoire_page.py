"""Página Repertório da janela principal, desenhada pelo Pillow como nos exemplos aprovados (Palco).

Desligado (o padrão), a página explica o que ele guarda e tem o botão de ligar. Ligado, de cima para baixo: no
palco, a música aberta agora (ou a última, com o "Deixar palco pronto" aceso); as faixas novas, com "Adicionar" e
"Ignorar"; e as músicas, da mais recente para a mais antiga, um cartão para cada uma, em páginas de duas fileiras.
"Editar" abre o quadro da música no lugar do cartão; "Nova música" abre o mesmo quadro no lugar do palco. O cartão de
quem tem anotação ganha um ícone, que desliza um painel com ela. A parte do palco (o que o botão abre, os recados e a
metade direita do quadro) está no `stage_view.py`.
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
from .stage_view import LABEL_H, ROW_GAP, StageView, track_of
from .stats import Stats

PAD_X, PAD_TOP, PAD_BOTTOM, GAP = 24, 20, 24, 14
STAGE_H = 172              # o palco; cresce quando o recado é comprido
SIDE_W = 268               # a coluna da direita do palco (o que o botão abre)
NEW_ROW_H = 48
MORE_H = 44                # o botão "Ver mais" embaixo das faixas novas
NEW_SHOWN = 5              # faixas novas à mostra; o resto atrás de "Ver mais"
CARD_MIN_W = 350           # daqui para cima, cabe mais um cartão por linha
CARD_ROWS = 2              # fileiras de cartões por página: 2 x 2 na janela normal, 2 x 4 em tela cheia
PAGE_SLOTS = 7             # números à mostra entre "Anterior" e "Próxima"; com mais páginas, entram os "…"
PAGER_H = 34
CARD_PAD = 18
OPENS_H = 42               # as duas linhas do que o botão abre (preset e faixa)
MEMO_W, MEMO_H = 46, 24     # o botão da anotação, com o ícone e a setinha
SHEET_PAD_X, SHEET_PAD_Y = 14, 11           # o respiro dentro do painel dela
SHEET_MIN_H = 45           # cobre as duas linhas do cartão, sem deixar a perna de um "p" aparecer embaixo
FORM_PAD, FORM_GAP, FOOT_H = 24, 48, 74       # o quadro da música: respiro, espaço entre as metades e o pé
MENU_ROWS = 10
FILTERS = ("all", LEARNING, READY)

TITLE = K.Style(30, 800, K.TEXT, display=True, width=125, line=1.0)
H3 = K.Style(15, 700, K.TEXT, display=True, width=112, line=1.2)
SONG = K.Style(14, 600, K.TEXT, line=1.35)
SUB = K.Style(12.5, 400, K.MUTED, line=1.35)
CELL_MUTED = K.Style(13, 400, K.MUTED, line=1.35)
NOW = K.Style(12.5, 600, K.GREEN, line=1.35)
CARD_NAME = K.Style(18, 700, K.TEXT, display=True, width=112, line=1.2)
NAME_SM = replace(NAME_MD, size=30)
NAME_TWO = replace(NAME_MD, size=24, line=1.1)       # em duas linhas
STATUS = K.Style(12.5, 500, K.TEXT_SOFT, line=1.3)
DRAFT_TITLE = K.Style(20, 700, K.TEXT, display=True, width=112, line=1.2)
NOTE = K.Style(13, 400, K.MUTED, line=1.45)
MEMO = K.Style(13, 400, K.TEXT_LEAD, line=1.5)
EMPTY = K.Style(13.5, 400, K.MUTED, line=1.5)
FORM = K.Style(12.5, 600, K.MUTED, line=1.3)
CHIP = K.Style(12.5, 500, K.PILL_TEXT, line=1.2)
MAIN = K.Style(13.5, 700, K.ON_ACCENT, line=1.3)
LIVE = K.Style(13, 400, K.TEXT_LEAD, line=1.3)
SEGMENT = K.Style(12.5, 600, K.MUTED, line=1.25)


def page_slots(page: int, pages: int) -> list[int | None]:
    """Os números das páginas (a partir de 0) à mostra: todos se couberem; senão a primeira, a última e as vizinhas da página de
    agora, com None no lugar do "…". Sempre a mesma quantidade, para os botões não andarem."""
    if pages <= PAGE_SLOTS:
        return list(range(pages))
    if page < PAGE_SLOTS - 3:
        return [*range(PAGE_SLOTS - 2), None, pages - 1]
    if page > pages - PAGE_SLOTS + 2:
        return [0, None, *range(pages - PAGE_SLOTS + 2, pages)]
    return [0, None, page - 1, page, page + 1, None, pages - 1]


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
        self.view_height = 0.0              # a altura da janela, que ela diz antes de cada desenho
        self.first = 0                      # a primeira música da página de cartões à mostra
        self._follow: str | None = None     # a música que acabou de entrar: a página vai até ela
        self.focused: str | None = None
        self.open_id: str | None = None
        self.all_new = False                # "Ver mais" nas faixas novas
        self._draft: Song | None = None     # a música nova, até ter um nome
        self.typed: dict[str, str] = {}    # o que a pessoa está escrevendo na música aberta
        self._removing: str | None = None   # a música que espera a confirmação de "Apagar"
        self.note_open: str | None = None   # a música com a anotação aberta por cima do cartão
        self._unnamed = "Sem nome"
        self._form_at = (0.0, 0.0)          # onde o quadro da música aberta ficou na página

    # ---- ações -----------------------------------------------------------------------------------
    def _turn_on(self) -> None:
        self.config.update("repertoire", True)
        self.on_change()

    def set_filter(self, key: str) -> None:
        self.filter, self.first = key, 0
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
        self.focused = self.note_open = None

    def on_leave(self) -> None:
        """Foi para outra aba: o quadro fecha, com o que foi escrito guardado, e quem volta vê os cartões. É na saída, e não na
        volta, porque lá fora a pessoa pode desligar o repertório, e daí em diante nada mais é gravado."""
        self._close_song()
        self.first, self._follow = 0, None

    def go_home(self) -> None:
        """Clique na aba do Repertório com ele já aberto: volta para os cartões também."""
        self.on_leave()

    def _turn_page(self, first: int) -> None:
        """Os botões de página. O quadro aberto fecha, guardado: ele é de um cartão da página que sai."""
        self._close_song()
        self.first, self._follow = first, None
        self.on_change()

    def _show_note(self, song_id: str | None) -> None:
        """O ícone de anotação do cartão: abre o painel com ela, ou fecha (None)."""
        if song_id and self.open_id:        # os campos do quadro ficam por cima de qualquer desenho, até do painel
            self._close_song()
        self.note_open = song_id
        self.on_change()

    def _open_song(self, song_id: str) -> None:
        self._close_song()
        self.open_id = song_id
        self.on_change()
        if self.host:                       # o quadro é mais alto que o cartão: aberto lá embaixo, ficaria fora da vista
            self.host.later(60, lambda: self.host.reveal(*self._form_at), key="reveal")

    def _close_song(self) -> None:
        self.save_typed()
        draft, self._draft = self._draft, None
        if draft and (draft.name or draft.tracks or draft.presets or draft.note or draft.stage):     # não se perde
            self.repertoire.put(draft if draft.name else replace(draft, name=self._unnamed))
            self._follow = draft.id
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
        song = new_song(track, [track])
        self.repertoire.put(song)
        self._follow = song.id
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
        if song_id and song_id == self.open_id:
            self.save_typed()               # a pergunta fica no pé do quadro
        elif song_id:
            self._close_song()
        self._removing = song_id
        self.on_change()

    def _remove(self) -> None:
        song_id = self._removing
        self._close_song()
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
        """As músicas dos cartões: as do filtro, e a aberta sempre, para não sumir da mão da pessoa."""
        return [s for s in v.songs if self.filter in ("all", s.status) or s.id == self.open_id]

    def _turn_to(self, songs: list[Song], per: int) -> tuple[int, int]:
        """A página de cartões à mostra e quantas há, com `per` músicas em cada: a da música aberta ou recém-chegada, ou a que a
        pessoa escolheu. Guarda a primeira música dela, e não o número: a janela pode mudar de tamanho e caber mais."""
        at = next((i for i, s in enumerate(songs) if s.id in (self.open_id, self._follow)), None)
        self._follow = None
        pages = max(1, -(-len(songs) // per))
        page = min(pages - 1, (self.first if at is None else at) // per)
        if at is not None or self.first >= len(songs):
            self.first = page * per
        return page, pages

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
        form = self._form(m, inner, v, t) if self.open_id else None
        cols = max(1, int((inner + GAP) // (CARD_MIN_W + GAP)))
        page, pages = self._turn_to(songs, cols * CARD_ROWS)
        cards, cards_h = self._arrange(m, songs[page * cols * CARD_ROWS:][:cols * CARD_ROWS], cols, (inner - (cols - 1) * GAP) / cols,
                                       form, v, t)
        if pages > 1:                       # a última página, com menos músicas, tem a altura das outras: os botões não andam
            cards_h = max(cards_h, CARD_ROWS * self._card_height(OPENS_H) + (CARD_ROWS - 1) * GAP)

        found = [(n, p) for n, p in suggestions(v.loose, v.ignored) if not (v.kind == "new" and n == v.name)]
        fresh = found if self.all_new else found[:NEW_SHOWN]
        more = len(found) > NEW_SHOWN
        new_h = 2 + 36 + 18 + 12 + len(fresh) * NEW_ROW_H - 12 + (MORE_H if more else 0)
        empty = "" if songs or self._draft and not v.songs else t("rep_songs_empty_filter" if v.songs else "rep_songs_empty")
        songs_h = 40 + (cards_h if songs else K.paragraph_height(m, empty, EMPTY, inner)) if songs or empty else 0
        side = self._side(m, v, t)
        stage_h = 40 + form["h"] if self._draft else self._idle_height(m, inner, t) if v.kind == "idle" else \
            max(STAGE_H, 30 + side["h"] + 28)
        total = PAD_TOP + 36 + GAP + stage_h + (GAP + new_h if found else 0) + (GAP + songs_h if songs_h else 0) + PAD_BOTTOM
        # Os botões de página ficam em cima dos cartões se a página cabe na janela; se é preciso rolar, embaixo, onde se chega rolando.
        pager_up = pages > 1 and total + 8 <= self.view_height
        if pages > 1:
            total += 8 if pager_up else GAP + PAGER_H

        p = K.Painter(width, total, scale)
        regions: list[K.Region] = []
        fields: list[K.Field] = []
        sheet = None
        y, right = PAD_TOP, width - PAD_X
        p.text(PAD_X, y + 3, t("rep_title"), TITLE)
        segs: list[K.Region] = []
        if v.songs:
            labels = [t("rep_all"), t("rep_filter_learning"), t("rep_filter_ready")]
            sw, _h, segs = K.segmented(p, right, y, labels, FILTERS.index(self.filter), list(FILTERS),
                                       [lambda k=k: self.set_filter(k) for k in FILTERS])
            right -= sw + 10
        if not self._draft:
            self._button(p, right, y + 1, t("rep_new_song"), self._new_song, "new", regions, anchor="r")
        regions += segs
        y += 36 + GAP

        if self._draft:
            p.text(PAD_X, y + 8, t("rep_new_song"), DRAFT_TITLE)
            self._draw_form(p, PAD_X, y + 40, inner, self._draft, form, regions, fields, t)
        else:
            self._stage(p, PAD_X, y, inner, stage_h, v, side, regions, t)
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

        if songs_h:
            p.text(PAD_X, y + (8 if pager_up else 10), t("rep_songs"), H3)
            if pager_up:
                self._pager(p, inner, y, page, pages, cols * CARD_ROWS, True, regions, t)
            y += 48 if pager_up else 40
            if pages > 1 and not pager_up:
                self._pager(p, inner, y + cards_h + GAP, page, pages, cols * CARD_ROWS, False, regions, t)
            if not songs:
                p.paragraph(PAD_X, y, empty, EMPTY, inner)
        for x, dy, w, h, song, parts in cards:
            if song.id == self.open_id:
                self._draw_form(p, PAD_X, y + dy, w, self.find(song.id), form, regions, fields, t)
            else:
                self._card(p, PAD_X + x, y + dy, w, h, song, parts, v, regions, t)
                if song.note and song.id != self._removing:
                    sheet = self._memo(p, PAD_X + x, y + dy, w, song, regions) or sheet
        if not sheet:                                       # o cartão saiu do filtro, ou a anotação foi apagada
            self.note_open = None
        elif sheet.y + sheet.h + PAD_BOTTOM > total:        # a anotação do último cartão passa do fim da página
            total = sheet.y + sheet.h + PAD_BOTTOM
            taller = K.Painter(width, total, scale)
            taller.img.paste(p.img)
            p = taller
        return K.Rendered(p.img, total, regions, fields, sheet)

    def _arrange(self, m: K.Painter, songs: list[Song], cols: int, w: float, form: dict | None, v: View,
                 t: Translator) -> tuple[list[tuple], float]:
        """O lugar de cada cartão, em linhas: [(x, y, largura, altura, música, medidas)] e a altura de tudo. O quadro da música
        aberta ocupa a largura toda, no começo da linha do cartão dela, e os outros seguem embaixo, sem deixar buraco."""
        at = next((i for i, s in enumerate(songs) if s.id == self.open_id), None)
        cut = len(songs) if at is None else at // cols * cols
        placed, y = [], 0.0
        for group in (songs[:cut], None, [s for s in songs[cut:] if s.id != self.open_id]):
            if group is None:
                if at is not None:
                    placed.append((0.0, y, w * cols + GAP * (cols - 1), form["h"], songs[at], None))
                    y += form["h"] + GAP
                continue
            for i in range(0, len(group), cols):
                row = [(song, self._card_parts(m, song, w, v, t)) for song in group[i:i + cols]]
                h = max(parts["h"] for _song, parts in row)
                placed += [(j * (w + GAP), y, w, h, song, parts) for j, (song, parts) in enumerate(row)]
                y += h + GAP
        return placed, max(0.0, y - GAP)

    def _pager(self, p: K.Painter, inner: float, y: float, page: int, pages: int, per: int, up: bool, regions: list,
               t: Translator) -> None:
        """"Anterior", os números e "Próxima": à direita do título ou no centro, embaixo dos cartões."""
        go = lambda n: lambda: self._turn_page(n * per)
        slots = page_slots(page, pages)
        labels = ["…" if n is None else str(n + 1) for n in slots]
        nums = sum(p.measure(text, SEGMENT) + 24 for text in labels) + 2 * (len(labels) - 1) + 8        # como o K.segmented mede
        before, after = p.measure(t("rep_prev"), K.BUTTON) + 28, p.measure(t("rep_next"), K.BUTTON) + 28
        w = before + 8 + nums + 8 + after
        x = PAD_X + (inner - w if up else (inner - w) / 2)
        self._button(p, x, y, t("rep_prev"), go(page - 1), "page_prev", regions, off=page == 0)
        regions += K.segmented(p, x + before + 8 + nums, y, labels, slots.index(page), [f"page:{text}" for text in labels],
                               [None if n is None else go(n) for n in slots])[2]
        self._button(p, x + w, y, t("rep_next"), go(page + 1), "page_next", regions, "r", off=page == pages - 1)

    # ---- peças ----
    @staticmethod
    def _panel(p: K.Painter, x: float, y: float, w: float, h: float, title: str, sub: str) -> None:
        p.rrect(x, y, w, h, 16, K.PANEL, outline=K.PANEL_LINE)
        p.text(x + 21, y + 19, title, H3)
        p.text(x + w - 21, y + 20.5, sub, SUB, anchor="r")

    @staticmethod
    def _button(p: K.Painter, x: float, y: float, text: str, action, key: str, regions: list, anchor: str = "l",
                stage: bool = False, width: float | None = None, arrow: bool = False, off: bool = False) -> float:
        """Botão secundário; com `width`, dessa largura (o texto comprido encurta); com `arrow`, o que abre uma lista; com
        `off`, apagado e sem clique."""
        tw, extra = p.measure(text, K.BUTTON), 28 + (18 if arrow else 0)
        w = width or tw + extra
        x0 = x - w if anchor == "r" else x
        fill, line = (K.PANEL, K.BTN_LINE) if off else (K.BTN_STAGE, K.BTN_STAGE_LINE) if stage else (K.BTN, K.BTN_LINE)
        p.rrect(x0, y, w, 34, 10, fill, outline=line)
        p.text(x0 + max(14, (w - extra + 28 - tw) / 2 if not arrow else 14), y + (34 - K.BUTTON.size * K.BUTTON.line) / 2, text,
               K.BUTTON, max_w=w - extra + 1, color=K.DIM if off else None)
        if arrow:
            p.icon("down", x0 + w - 14 - 13, y + 10.5, 13, K.MUTED, stroke=2.2)
        if not off:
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

    def _side(self, m: K.Painter, v: View, t: Translator) -> dict:
        """A coluna da direita do palco: o que o botão da música abre e, embaixo, o botão ou o recado do momento."""
        if not v.song:
            return {"h": 0.0}
        view, song = self.stage_view, v.song
        says = view.says(song, song.id in v.live, t, hero=True)
        opens = view.opens(m, song.stage, SIDE_W, t)
        opens_h = view.opens_height(opens)
        if says and says["buttons"]:            # uma pergunta ou um erro: o texto toma a coluna
            text_h = K.paragraph_height(m, says["text"], says["style"], SIDE_W)
            return {"h": text_h + 12 + 34, "says": says, "opens": None, "below": text_h + 12}
        below = max(OPENS_H, opens_h) + 22
        return {"h": below + (K.paragraph_height(m, says["text"], says["style"], SIDE_W) if says else 38), "says": says,
                "opens": opens, "below": below}

    def _stage(self, p: K.Painter, x: float, y: float, w: float, h: float, v: View, side: dict, regions: list,
               t: Translator) -> None:
        on = v.kind in ("song", "new", "preset")
        light = K.radial_light(p.px(w), p.px(h), p.px(w * 0.2), p.px(-h * 0.25), p.px(w * 0.55), p.px(h * 1.3),
                               LIGHT if on else LIGHT_OFF)
        p.rrect(x, y, w, h, 18, K.STAGE, light=light)
        sx, sy = x + 28, y + 30
        if v.kind == "idle":
            p.text(sx, y + 30, t("rep_idle_title"), NAME_MD, max_w=w - 56)
            p.paragraph(sx, y + 30 + 46 + 10, t("rep_idle_body"), META, min(600, w - 56))
            return
        time = v.loose.get(v.name, Played()) if v.kind == "new" else v.times[v.song.id]
        name = v.name if v.kind == "new" else v.song.name
        says = {"song": lambda: t("rep_live"), "new": lambda: t("rep_live_new"),
                "preset": lambda: t("rep_live_preset", name=v.name) if v.name else t("rep_live"),
                "last": lambda: t("rep_last_song", when=ago(time.last_day, v.today, t))}[v.kind]()
        text_w = w - 56 - SIDE_W - 24
        p.circle(sx + 4, sy + 9, 4, K.GREEN if on else K.DIM)
        p.text(sx + 16, sy, says, LIVE, max_w=text_w - 16)
        big = next((style for style in (NAME, NAME_MD, NAME_SM) if p.measure(name, style) <= text_w), None)
        if big:
            p.text(sx, sy + 30 + (NAME.size - big.size) / 2, name, big)
        else:                                   # comprido: duas linhas antes de cortar
            first, *rest = p.balanced(name, NAME_TWO, text_w)
            for i, line in enumerate((first, " ".join(rest))):
                p.text(sx, sy + 27 + i * NAME_TWO.size * NAME_TWO.line, line, NAME_TWO, max_w=text_w)
        total = format_time(time.seconds)
        meta = t("rep_practice", t=total) if not on else t("rep_meta", today=format_time(time.today), total=total) \
            if time.today >= 60 else t("rep_meta_total", total=total) if time.seconds >= 60 else t("rep_meta_start")
        p.text(sx, sy + 30 + 54, meta, META, max_w=text_w)
        rx, ry = x + w - 28 - SIDE_W, sy + 2
        if v.kind == "new":
            p.text(rx, sy + 1, t("rep_live_new_hint"), LABEL, max_w=SIDE_W)
            add = (t("rep_add"), lambda: self._add(v.name), "stage_add", regions)
            # um botão aceso por vez: com uma música aberta, ele é o "Guardar" dela
            bw = self._button(p, rx, sy + 28, *add, stage=True) if self.open_id else self._main_button(p, rx, sy + 26, *add)
            self._button(p, rx + bw + 8, sy + 28, t("rep_ignore"), lambda: self._ignore(v.name), "stage_ignore", regions,
                         stage=True)
            return
        if side["opens"] is not None:
            self.stage_view.draw_opens(p, rx, ry, SIDE_W, side["opens"])
        by = ry + side["below"]
        if side["says"]:
            self.stage_view.draw_says(p, rx, ry if side["opens"] is None else by, SIDE_W, by, side["says"], regions, prefix="hero:")
            return
        if not v.song.stage:
            self._button(p, rx, by, t("stage_make"), lambda: self._open_song(v.song.id), "hero:stage_make", regions, stage=True,
                         off=v.song.id == self.open_id)
            return
        do = (t("stage_button"), lambda: self.stage_view.prepare(v.song.id), "hero:stage_button", regions)
        if v.kind == "last" and not self.open_id and not self.stage.busy:
            self._main_button(p, rx, by, *do)
        else:
            self._button(p, rx, by, *do, stage=True, off=self.stage.busy)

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
        iw = p.text(ix, cy - CELL_MUTED.size * CELL_MUTED.line / 2, info, CELL_MUTED, anchor="r")
        p.text(x, cy - SONG.size * SONG.line / 2, name, SONG, max_w=ix - iw - 16 - x)

    # ---- os cartões ----
    def _card_parts(self, m: K.Painter, s: Song, w: float, v: View, t: Translator) -> dict:
        """As medidas de um cartão: o que o botão abre e o recado do momento, que pode precisar de mais linhas."""
        iw, view = w - 2 * CARD_PAD, self.stage_view
        if s.id == self._removing:
            hint_h = K.paragraph_height(m, t("rep_delete_hint"), NOTE, iw)
            return {"h": self._card_height(hint_h - 20), "says": None}
        opens = view.opens(m, s.stage, iw, t)
        says = view.says(s, s.id in v.live, t)
        body, beside = view.opens_height(opens), True
        if says:
            buttons_w = sum(m.measure(text, K.BUTTON) + 28 + 8 for text, _action, _key in says["buttons"])
            line_h = says["style"].size * says["style"].line
            says_w = iw - buttons_w - 4
            beside = K.paragraph_height(m, says["text"], says["style"], says_w) < 2.5 * line_h
            if not beside:                      # comprido: toma o lugar do preset e da faixa, com a largura toda
                body = K.paragraph_height(m, says["text"], says["style"], iw)
        return {"h": self._card_height(body), "opens": opens, "says": says, "beside": beside}

    @staticmethod
    def _card_height(body: float) -> float:
        return CARD_PAD + 53 + max(OPENS_H, body) + 19 + 34 + CARD_PAD

    def _card(self, p: K.Painter, x: float, y: float, w: float, h: float, s: Song, parts: dict, v: View, regions: list,
              t: Translator) -> None:
        live = s.id in v.live
        if live:                                # a música aberta agora fica acesa, como o palco
            light = K.radial_light(p.px(w), p.px(h), p.px(w * 0.3), p.px(-h * 0.2), p.px(w * 0.7), p.px(h * 1.2), LIGHT)
            p.rrect(x, y, w, h, 16, K.STAGE, light=light)
        else:
            p.rrect(x, y, w, h, 16, K.PANEL, outline=K.PANEL_LINE)
        ix, iw, top, by, right = x + CARD_PAD, w - 2 * CARD_PAD, y + CARD_PAD, y + h - CARD_PAD - 34, x + w - CARD_PAD
        if s.id == self._removing:              # a pergunta toma o lugar do cartão
            self._card_name(p, ix, top, iw, self._delete_ask(p, s.name, H3, iw, t))
            p.paragraph(ix, top + 33, t("rep_delete_hint"), NOTE, iw)
            # "Cancelar" fica onde estava o "Apagar": um clique duplo não apaga a música
            bw = self._button(p, right, by, t("rep_cancel"), lambda: self._ask_remove(None), "delete_cancel", regions, "r")
            self._button(p, right - bw - 8, by, t("rep_delete"), self._remove, "delete_do", regions, "r")
            return
        ready = s.status == READY
        status = t("rep_ready" if ready else "rep_learning")
        sw, cy = p.measure(status, STATUS), top + 11
        p.text(right - sw, cy - STATUS.size * STATUS.line / 2, status, STATUS)
        if ready:
            p.icon("check", right - sw - 19, cy - 7, 14, K.GREEN, stroke=2.6)
        else:
            p.circle(right - sw - 11, cy, 3.5, K.AMBER)
        self._card_name(p, ix, top, iw - sw - 34, s.name)
        time = v.times.get(s.id, Played())
        text = t("rep_practice", t=format_time(time.seconds)) if time.last_day else "" if live else t("rep_no_time")
        when = t("rep_now") if live else ago(time.last_day, v.today, t) if time.last_day else ""
        tw = p.text(ix, top + 33 - 8.5, text, SUB)
        if text and when:
            tw += p.text(ix + tw, top + 33 - 8.5, "  ·  ", SUB)
        p.text(ix + tw, top + 33 - 8.5, when, NOW if live else SUB)

        says, view = parts["says"], self.stage_view
        if not says or parts["beside"]:
            view.draw_opens(p, ix, top + 53, iw, parts["opens"])
        if says:
            view.draw_says(p, ix, None if parts["beside"] else top + 53, iw, by, says, regions, right=right)
            return
        if s.stage:
            self._button(p, ix, by, t("stage_button"), lambda: view.prepare(s.id), f"stage_button:{s.id}", regions,
                         off=self.stage.busy)
        else:
            self._button(p, ix, by, t("stage_make"), lambda: self._open_song(s.id), f"stage_make:{s.id}", regions)
        bw = self._button(p, right, by, t("rep_delete"), lambda: self._ask_remove(s.id), f"delete:{s.id}", regions, "r")
        self._button(p, right - bw - 8, by, t("rep_edit"), lambda: self._open_song(s.id), f"edit:{s.id}", regions, "r")

    def _memo(self, p: K.Painter, x: float, y: float, w: float, s: Song, regions: list) -> K.Sheet | None:
        """O ícone de quem tem anotação, embaixo da situação; com ela aberta, o painel que a janela desliza por cima do cartão."""
        on, key = s.id == self.note_open, f"note:{s.id}"
        bx, by = x + w - CARD_PAD - MEMO_W, y + CARD_PAD + 23
        p.rrect(bx, by, MEMO_W, MEMO_H, 8, K.SELECTED if on else K.BTN, outline=K.SHEET_LINE if on else K.BTN_LINE)
        p.icon("memo", bx + 8, by + 4.5, 15, K.TEXT if on else K.TEXT_SOFT, stroke=1.9)
        p.icon("fold" if on else "down", bx + 27, by + 6, 12, K.TEXT_SOFT if on else K.MUTED, stroke=2.4)
        regions.append(K.Region(bx, by, bx + MEMO_W, by + MEMO_H, lambda: self._show_note(None if on else s.id), key,
                                radius=8, toggle=True))
        if not on:
            return None
        sw = w - 20
        lines = p.wrap(s.note, MEMO, sw - 2 * SHEET_PAD_X, split=True)
        text_h = len(lines) * MEMO.size * MEMO.line
        sh = max(SHEET_MIN_H, text_h + 2 * SHEET_PAD_Y)
        body = K.Painter(sw, sh, p.s, K.FIELD)
        for i, line in enumerate(lines):
            body.text(SHEET_PAD_X, (sh - text_h) / 2 + i * MEMO.size * MEMO.line, line, MEMO)
        return K.Sheet(key, x + 10, by + MEMO_H + 5, sw, sh, body.img, lambda: self._show_note(None))

    @staticmethod
    def _delete_ask(p: K.Painter, name: str, style: K.Style, w: float, t: Translator) -> str:
        """A pergunta numa linha: num nome comprido, o corte é nele, e o "?" continua à vista."""
        return t("rep_delete_ask", name=p.fit(name, style, w - p.measure(t("rep_delete_ask", name=""), style)))

    @staticmethod
    def _card_name(p: K.Painter, x: float, y: float, w: float, name: str) -> None:
        style = CARD_NAME if p.measure(name, CARD_NAME) <= w else H3        # comprido: letra menor antes de cortar
        p.text(x, y + (CARD_NAME.size * CARD_NAME.line - style.size * style.line) / 2, name, style, max_w=w)

    # ---- o quadro da música (nova ou aberta) ----
    @staticmethod
    def _flow(m: K.Painter, items: list[tuple[str, str]], w: float) -> tuple[list[tuple], float]:
        """Pílulas ("tracks", "presets") e botões ("add_…", "pick"), quebrando de linha: [(x, y, largura, tipo, texto)] e
        a altura."""
        out, x, y = [], 0.0, 0.0
        for kind, text in items:
            button = kind == "pick" or kind.startswith("add_")
            iw = min(w, m.measure(text, K.BUTTON if button else CHIP) + (46 if kind == "add_tracks" else 28 if button else 40))
            if x and x + iw > w:
                x, y = 0.0, y + 38
            out.append((x, y, iw, kind, text))
            x += iw + 8
        return out, y + 34

    def _form(self, m: K.Painter, w: float, v: View, t: Translator) -> dict:
        """As medidas e o conteúdo do quadro, antes de desenhar: a música de um lado, o palco do outro e, embaixo, o que mais
        conta tempo para ela além do preset e da faixa do palco."""
        s, draft = self.find(self.open_id), bool(self._draft)
        cw = (w - 2 * FORM_PAD - FORM_GAP) / 2
        stage = self.stage_view.form(m, s, cw, v.preset, t)
        loose = sorted((n for n in v.loose if n not in s.tracks), key=lambda n: v.loose[n].last, reverse=True)
        on_stage = track_of(s.stage)
        items = [("tracks", n) for n in s.tracks if n != on_stage] + [("presets", n) for n in s.presets if n != s.stage.preset]
        link = v.preset if v.preset and s.stage.preset and v.preset not in s.presets else None      # sem preset, há o "Usar"
        if not draft or items:                  # numa música nova, a faixa e o preset do palco bastam
            items += [("add_tracks", t("rep_join"))] if loose else []
            items += [("add_presets", t("rep_link_preset", name=link))] if link else []
        extras, extras_h = self._flow(m, items, w - 2 * FORM_PAD) if items else ([], 0.0)
        hint = t("rep_also_hint_preset" if any(kind.endswith("presets") for kind, _text in items) else "rep_also_hint")
        top = 20 + K.paragraph_height(m, hint, SUB, w - 2 * FORM_PAD) + 10          # o título e a explicação, em cima deles
        extras_h += top if extras else 0
        shared = [name for name in s.presets if any(name in o.presets for o in v.songs if o.id != s.id)]
        warning = t("rep_preset_shared", names=", ".join(shared)) if shared else None
        warning_h = K.paragraph_height(m, warning, NOTE, w - 2 * FORM_PAD) if warning else 0.0
        more_h = (16 + extras_h if extras else 0) + (12 + warning_h if warning else 0) + (16 if extras or warning else 0)
        body = max(3 * (LABEL_H + 34 + ROW_GAP) - ROW_GAP + 2, stage["h"])
        return {"cw": cw, "stage": stage, "loose": loose, "link": link, "hint": hint, "top": top, "extras": extras,
                "extras_h": extras_h, "warning": warning, "body": body, "more_h": more_h, "h": 54 + body + 24 + more_h + FOOT_H}

    def _draw_form(self, p: K.Painter, x: float, y: float, w: float, s: Song, form: dict, regions: list, fields: list,
                   t: Translator) -> None:
        self._form_at = (y, y + form["h"])
        p.rrect(x, y, w, form["h"], 16, K.PANEL, outline=K.PANEL_LINE)
        cw, lx, end = form["cw"], x + FORM_PAD, x + w - FORM_PAD
        rx = lx + cw + FORM_GAP
        p.text(lx, y + 22, t("rep_form_song"), H3)
        p.text(rx, y + 22, t("rep_form_stage"), H3)
        p.rect(lx + cw + FORM_GAP / 2, y + 24, 1, 30 + form["body"], K.PANEL_LINE)

        def text_field(part: str, top: float, max_len: int) -> None:
            key = f"{part}:{s.id}"
            K.text_box(p, lx, top, cw, 34, focused=self.focused == key)
            fields.append(K.Field(key, lx, top, cw, 34, self.typed.get(part, getattr(s, part)), t(f"rep_{part}_placeholder"),
                                  max_len, lambda text: self.type_in(part, text)))

        cy = y + 54
        p.text(lx, cy, t("rep_name"), FORM)
        text_field("name", cy + LABEL_H, NAME_MAX)
        cy += LABEL_H + 34 + ROW_GAP
        p.text(lx, cy, t("rep_status"), FORM)
        labels = [t("rep_learning"), t("rep_ready")]
        seg_w = sum(p.measure(text, SEGMENT) + 24 for text in labels) + 2 + 8
        _w, _h, segs = K.segmented(p, lx + seg_w, cy + LABEL_H, labels, 1 if s.status == READY else 0, ["status:0", "status:1"],
                                   [lambda k=k: self.change(status=k) for k in (LEARNING, READY)])
        regions += segs
        cy += LABEL_H + 36 + ROW_GAP
        p.text(lx, cy, t("rep_note"), FORM)
        text_field("note", cy + LABEL_H, NOTE_MAX)
        self.stage_view.draw_form(p, rx, y + 54, cw, s, form["stage"], regions, fields, t)

        cy = y + 54 + form["body"] + 24
        if form["more_h"]:
            p.hline(lx, end, cy, K.PANEL_LINE)
        if form["extras"]:
            p.text(lx, cy + 16, t("rep_also"), FORM)
            p.paragraph(lx, cy + 16 + 20, form["hint"], SUB, end - lx)
            for dx, dy, iw, kind, text in form["extras"]:
                ix, iy = lx + dx, cy + 16 + form["top"] + dy
                if kind == "add_tracks":
                    self._button(p, ix, iy, text, lambda ix=ix, iy=iy: self._pick_track(ix, iy, form["loose"], p.s, t), kind,
                                 regions, width=iw, arrow=True)
                elif kind == "add_presets":
                    self._button(p, ix, iy, text, lambda: self.change(presets=(*s.presets, form["link"])), kind, regions, width=iw)
                else:
                    keep = tuple(n for n in getattr(s, kind) if n != text)
                    self._drop_pill(p, ix, iy, iw, text, lambda kind=kind, keep=keep: self.change(**{kind: keep}),
                                    f"drop_{kind}:{text}", regions)
        if form["warning"]:
            p.paragraph(lx, cy + (16 + form["extras_h"] if form["extras"] else 0) + 12, form["warning"], NOTE, end - lx)

        cy = y + form["h"] - FOOT_H
        p.hline(lx, end, cy, K.PANEL_LINE)
        by = cy + 20
        remove_w = p.measure(t("rep_delete_song"), K.BUTTON) + 28
        if s.id == self._removing:
            bw = self._button(p, lx, by, t("rep_cancel"), lambda: self._ask_remove(None), "delete_cancel", regions,
                              width=max(remove_w, p.measure(t("rep_cancel"), K.BUTTON) + 28))
            bw += 8 + self._button(p, lx + bw + 8, by, t("rep_delete"), self._remove, "delete_do", regions)
            tx = lx + bw + 18
            p.text(tx, by - 1, self._delete_ask(p, s.name, SONG, end - tx, t), SONG)
            p.text(tx, by + 18.5, t("rep_delete_hint"), SUB, max_w=end - tx)
            return
        bw = self._main_button(p, end, by - 2, t("rep_save"), self._save_song, "save", regions, "r")
        if self._draft:
            self._button(p, end - bw - 10, by, t("rep_cancel"), self._cancel_new, "cancel_new", regions, "r")
        else:
            self._button(p, lx, by, t("rep_delete_song"), lambda: self._ask_remove(s.id), f"delete:{s.id}", regions)

    def _drop_pill(self, p: K.Painter, x: float, y: float, w: float, text: str, action, key: str, regions: list) -> None:
        """Uma pílula com ×, numa linha de 34 de altura."""
        self._pill(p, x, y + 4, w, text, close=True)
        regions.append(K.Region(x + w - 30, y + 4, x + w, y + 30, action, key, radius=13))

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
