"""O palco pronto na página Repertório: o que o botão de cada música abre, os recados e a metade "O palco" do quadro dela.

A página cuida dos cartões e de guardar a música; aqui se escolhem o preset, o arquivo ou o vídeo e os ajustes, e se
mostra em que pé o `stage.py` está.
"""
from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog
from typing import Callable
from urllib.parse import urlsplit

from . import ui_kit as K
from .i18n import Translator
from .live import clean_track_name
from .preset_library import PresetLibrary
from .repertoire import LINK_MAX, NAME_MAX, PITCHES, REPEAT_ALL, REPEAT_PART, SPEEDS, Setup, Song
from .settings_page import valid_url
from .stage import ASKING, AUDIO_FILES, DONE, FAILED, RUNNING, Stage, Status, clock, left_text, signed, status_text, track_problem

SPEED_STEP = 5
RESULTS = 6                 # presets à mostra na busca
STEP_W, STEP_VALUE_W, TIME_W = 34, 62, 58
LABEL_H, ROW_GAP = 23, 16   # o rótulo em cima do campo e a folga até o próximo
LINE_H = 24                 # cada linha do que o botão abre
REPEATS = ("", REPEAT_ALL, REPEAT_PART)
JUST_DONE = 20              # segundos: o "Palco pronto" no cartão, até o loop ver a música aberta
DONE_FOR = 600              # e, no palco da página, o que falta ajustar à mão
YOUTUBE = ("youtube.com", "youtu.be")

LABEL = K.Style(12.5, 600, K.MUTED, line=1.3)
VALUE = K.Style(13.5, 600, K.TEXT, line=1.35)
NOTE = K.Style(13, 400, K.MUTED, line=1.45)
PROBLEM = K.Style(13, 500, K.BAD, line=1.45)
OPENS = K.Style(13, 500, K.TEXT_SOFT, line=1.35)
NOTHING = K.Style(13, 400, K.FAINT, line=1.35)
TUNE = K.Style(12.5, 400, K.MUTED, line=1.35)
SEGMENT = K.Style(12.5, 600, K.MUTED, line=1.25)      # o do ui_kit.segmented, para medir antes de desenhar
WORKING, QUESTION, READY, ADJUST, WRONG = (K.Style(13, 600, color, line=1.4) for color in (K.AMBER, K.TEXT, K.GREEN, K.AMBER, K.BAD))


def parse_clock(text: str) -> float | None:
    """"1:05" ou "65" em segundos; None se não é um tempo."""
    parts = text.strip().split(":")
    if not 1 <= len(parts) <= 3 or not all(p.isdigit() and len(p) <= 4 for p in parts):
        return None
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + int(part)
    return float(seconds)


def find_presets(library: PresetLibrary, text: str) -> list[str]:
    """Os presets com todas as palavras escritas: os da pessoa primeiro, e antes os que começam com elas."""
    words = text.lower().split()
    if len("".join(words)) < 2:
        return []
    found = [(factory, not key.startswith(words[0]), key, name) for key, (name, _path, factory) in library.index.items()
             if all(word in key for word in words)]
    return [name for *_order, name in sorted(found)[:RESULTS]]


def track_of(setup: Setup) -> str:
    """O nome com que a faixa do palco aparece no Tape Deck, ou vazio."""
    return clean_track_name(setup.file) if setup.file else ""


def tune(setup: Setup, t: Translator) -> str:
    """"80 %  ·  tom −2  ·  repete de 0:15 a 0:30": o que muda na faixa; vazio se ela toca como é."""
    if not setup.file:
        return ""
    parts = (f"{setup.speed} %" if setup.speed != 100 else "", t("stage_pitch_n", n=signed(setup.pitch)) if setup.pitch else "",
             t("stage_repeat_all_short") if setup.repeat == REPEAT_ALL else
             t("stage_part_n", start=clock(setup.start), end=clock(setup.end)) if setup.repeat == REPEAT_PART else "")
    return "  ·  ".join(part for part in parts if part)


def fix_in_edit(status: Status) -> bool:
    """O erro que se resolve escolhendo outro preset ou outra faixa; os demais podem ser só tentar de novo."""
    return status.text in ("stage_err_no_preset", "stage_err_no_file") or status.text.startswith("stage_is_")


class StageView:
    def __init__(self, page, stage: Stage):
        self.page = page                   # RepertoirePage: guarda a música e redesenha
        self.stage = stage
        self.library = stage.library
        self.search = ""
        self.link = ""                     # o link enquanto não serve
        self._seen = None
        self._problems: dict[str, str | None] = {}       # o que cada arquivo tem de errado, lido uma vez por música aberta

    # ---- ações -----------------------------------------------------------------------------------
    def reset(self) -> None:
        """Outra música aberta: o que estava escrito na busca era da anterior."""
        self.search = self.link = ""
        self._problems.clear()

    def _problem(self, path: str) -> str | None:
        if path not in self._problems:
            self._problems[path] = track_problem(path)
        return self._problems[path]

    def prepare(self, song_id: str, force: bool = False) -> None:
        self.page.save_typed()
        song = self.page.find(song_id)
        if song and song.stage:
            self.stage.prepare(song, force)
            self._watch()
            self.page.on_change()

    def _watch(self) -> None:
        """Redesenha a cada passo do palco, enquanto ele roda na thread dele."""
        if self.stage.status is not self._seen:
            self._seen = self.stage.status
            self.page.on_change()
        if self.page.host and self.stage.busy:
            self.page.host.later(200, self._watch, key="stage")

    def _dismiss(self) -> None:
        self.stage.dismiss()
        self.page.on_change()

    def _fix(self, song_id: str) -> None:
        self.stage.dismiss()
        self.page._open_song(song_id)

    def _set(self, song: Song, **values) -> None:
        self.page.change(stage=replace(song.stage, **values))

    def _pick_preset(self, song: Song, name: str) -> None:
        """O preset do palco também conta tempo para a música."""
        self.search = ""
        presets = song.presets if name in song.presets else (*song.presets, name)
        self.page.change(stage=replace(song.stage, preset=name), presets=presets)

    def _pick_file(self, song: Song, t: Translator) -> None:
        host = self.page.host
        picked = filedialog.askopenfilename(
            parent=host.win, title=t("stage_choose_file"),
            filetypes=[(t("stage_audio"), " ".join(f"*{ext}" for ext in AUDIO_FILES))]) if host else ""
        if picked:
            self.set_file(song, str(Path(picked)))

    def set_file(self, song: Song, path: str) -> None:
        """A faixa do palco também conta tempo para a música, se não for de outra."""
        self.link = ""
        track = clean_track_name(path)
        taken = any(track in s.tracks for s in self.page.repertoire.songs() if s.id != song.id)
        tracks = song.tracks if taken or track in song.tracks else (*song.tracks, track)
        self.page.change(stage=replace(song.stage, file=path, video=""), tracks=tracks, name=song.name or track[:NAME_MAX])

    def _drop_file(self, song: Song) -> None:
        self.page.change(stage=Setup(preset=song.stage.preset))      # os ajustes eram daquela faixa

    def _type_link(self, song: Song, text: str) -> None:
        self.link = text
        if valid_url(text):
            self.link = ""
            self._set(song, video=text.strip(), file="")
        else:
            self.page.on_change()

    def _type_search(self, text: str) -> None:
        self.search = text
        self.page.on_change()

    @staticmethod
    def with_typed(setup: Setup, typed: dict[str, str]) -> Setup:
        """O palco com o começo e o fim do trecho que a pessoa escreveu; o que não é um tempo fica como estava."""
        times = {part: parse_clock(typed[part]) for part in ("start", "end") if part in typed}
        return replace(setup, **{part: seconds for part, seconds in times.items() if seconds is not None})

    # ---- o que o botão abre ----------------------------------------------------------------------
    def opens(self, m: K.Painter, setup: Setup, w: float, t: Translator) -> list[tuple]:
        """As linhas [(ícone, texto, ajustes)] do preset e da faixa, para um cartão ou para o palco. Os ajustes que não cabem
        ao lado do nome da faixa descem para uma linha só deles."""
        if not setup:
            return [("amp", "", t("stage_none"), "")]
        track = Path(setup.file).name if setup.file else ""
        if setup.video:
            host = (urlsplit(setup.video).hostname or "").lower()
            track = t("stage_youtube" if any(host == site or host.endswith("." + site) for site in YOUTUBE) else "stage_video")
        lines = [("amp", setup.preset, t("stage_no_preset"), ""), ("play" if setup.video else "note", track, t("stage_no_track"), "")]
        extra = tune(setup, t)
        if extra and m.measure(track, OPENS) + m.measure(f"  ·  {extra}", TUNE) <= w - 25:
            lines[1] = (*lines[1][:3], f"  ·  {extra}")
        elif extra:
            lines.append(("", "", "", extra))
        return lines

    @staticmethod
    def opens_height(lines: list[tuple]) -> float:
        return len(lines) * LINE_H - 6

    @staticmethod
    def draw_opens(p: K.Painter, x: float, y: float, w: float, lines: list[tuple]) -> None:
        for icon, text, nothing, extra in lines:
            color = K.AMBER if text else K.DIM
            if icon == "amp":
                p.icon("amp", x - 1, y - 1, 19, color)
                p.icon("amp_grille", x - 1, y - 1, 19, color, stroke=1.5)
            elif icon:
                p.icon(icon, x, y + 1, 16, color)
            style, tw = (OPENS if text else NOTHING), 0.0
            if icon:
                tw = p.text(x + 25, y + 9 - style.size * style.line / 2, text or nothing, style, max_w=w - 25 - p.measure(extra, TUNE))
            if extra:
                p.text(x + 25 + tw, y + 9 - TUNE.size * TUNE.line / 2, extra, TUNE, max_w=w - 25 - tw)
            y += LINE_H

    # ---- os recados ------------------------------------------------------------------------------
    def says(self, song: Song, live: bool, t: Translator, hero: bool = False) -> dict | None:
        """O recado do palco desta música agora, com os botões que respondem a ele; None se não há nada a dizer. No palco da
        página (`hero`), o que falta ajustar à mão fica um tempo; no cartão, a música aberta só acende."""
        status = self.stage.status_of(song.id)
        if not status:
            return None

        def button(key: str, action: Callable[[], None]) -> tuple:
            return t(key), action, f"{key}:{song.id}"

        close = lambda: button("stage_close", self._dismiss)
        age = time.time() - status.at
        if status.state == RUNNING:
            style, text, buttons = WORKING, t(status.text), []
        elif status.state == ASKING:
            style, text = QUESTION, t(status.text)
            buttons = [button("stage_swap", lambda: self.prepare(song.id, True)), button("rep_cancel", self._dismiss)]
        elif status.state == FAILED:
            style, text = WRONG, status_text(status, song.stage, t)
            fix = button("rep_edit", lambda: self._fix(song.id)) if fix_in_edit(status) else \
                button("stage_retry", lambda: self.prepare(song.id))
            buttons = [fix, close()]
        elif hero and status.left and age < DONE_FOR:
            style, text, buttons = ADJUST, f"{t('stage_left')}\n{left_text(status, song.stage, t)}", []
        elif age < (DONE_FOR if hero and live else JUST_DONE if hero or not live else 0):
            style, text, buttons = READY, t("stage_done"), []
        else:
            return None
        return {"text": text, "style": style, "buttons": buttons}

    def draw_says(self, p: K.Painter, x: float, y: float | None, w: float, by: float, says: dict, regions: list, prefix: str = "",
                  right: float | None = None) -> None:
        """O recado e os botões dele, que ficam em `by`: a partir de `x` ou, com `right`, encostados à direita. O texto fica em
        `y` com a largura toda ou, sem `y`, na linha dos botões, no espaço que eles deixam."""
        style, buttons = says["style"], says["buttons"]
        widths = [p.measure(text, K.BUTTON) + 28 for text, _action, _key in buttons]
        total = sum(widths) + 8 * len(widths)
        bx = x if right is None else right - total + 8
        for (text, action, key), bw in zip(buttons, widths):
            self.page._button(p, bx, by, text, action, prefix + key, regions, stage=bool(prefix))
            bx += bw + 8
        if y is None:
            w -= total + 4 if buttons else 0
            y = by + (34 - K.paragraph_height(p, says["text"], style, w)) / 2
        p.paragraph(x, y, says["text"], style, w)

    # ---- a metade "O palco" do quadro --------------------------------------------------------------
    def form(self, m: K.Painter, song: Song, w: float, now: str | None, t: Translator) -> dict:
        """As medidas da metade do palco, antes de desenhar. `now` é o preset aberto no Guitar Rig."""
        setup = song.stage
        entry = self.library.index.get(now.lower()) if now and not setup.preset else None
        found = [] if setup.preset else find_presets(self.library, self.search)
        results, results_h = self.page._flow(m, [("pick", name) for name in found], w) if found else ([], 0.0)
        parts = {"preset": LABEL_H + 34 + (6 + results_h if found else 0), "track": LABEL_H + 34}
        problem = self._problem(setup.file) if setup.file else None
        if problem:
            parts["problem"] = K.paragraph_height(m, t(problem), PROBLEM, w)
        labels = [t("stage_repeat_no"), t("stage_repeat_all"), t("stage_repeat_part")]
        seg_w = sum(m.measure(text, SEGMENT) + 24 for text in labels) + 4 + 8
        times_w = 2 * TIME_W + 16 + m.measure(t("stage_to"), NOTE)
        below = setup.repeat == REPEAT_PART and seg_w + 12 + times_w > w       # sem lugar ao lado, o trecho desce
        if setup.file:
            parts |= {"tune": LABEL_H + 34, "repeat": LABEL_H + 36 + (8 + 34 if below else 0)}
        elif not setup.video:
            parts["hint"] = K.paragraph_height(m, t("stage_track_hint"), NOTE, w)
        return {"parts": parts, "h": sum(parts.values()) + ROW_GAP * (len(parts) - 1), "now": entry[0] if entry else None,
                "results": results, "labels": labels, "seg_w": seg_w, "below": below}

    def draw_form(self, p: K.Painter, x: float, y: float, w: float, song: Song, form: dict, regions: list, fields: list,
                  t: Translator) -> None:
        page, setup, parts = self.page, song.stage, form["parts"]

        def field(part: str, fx: float, fy: float, width: float, value: str, placeholder: str, max_len: int, on_change,
                  on_enter=None, bad: bool = False) -> None:
            key = f"{part}:{song.id}"
            K.text_box(p, fx, fy, width, 34, focused=page.focused == key, bad=bad)
            fields.append(K.Field(key, fx, fy, width, 34, value, placeholder, max_len, on_change, on_enter))

        def chosen(text: str, top: float, action, key: str) -> None:
            page._drop_pill(p, x, top, page._flow(p, [("tracks", text)], w)[0][0][2], text, action, key, regions)

        def stepper(sx: float, top: float, value: str, part: str, now: int, step: int, limits: tuple[int, int]) -> None:
            for i, (sign, way) in enumerate((("−", -step), ("+", step))):
                bx, new = sx + i * (STEP_W + STEP_VALUE_W), min(limits[1], max(limits[0], now + way))
                p.rrect(bx, top, STEP_W, 34, 10, K.BTN, outline=K.BTN_LINE)
                p.text(bx + STEP_W / 2, top + (34 - VALUE.size * VALUE.line) / 2, sign, VALUE, anchor="m")
                regions.append(K.Region(bx, top, bx + STEP_W, top + 34, lambda new=new: self._set(page.find(song.id), **{part: new}),
                                        f"{part}:{sign}"))
            p.text(sx + STEP_W + STEP_VALUE_W / 2, top + (34 - VALUE.size * VALUE.line) / 2, value, VALUE, anchor="m")

        p.text(x, y, t("stage_preset_label"), LABEL)
        top = y + LABEL_H
        if setup.preset:
            chosen(setup.preset, top, lambda: self._set(song, preset=""), "drop_stage_preset")
        else:
            use = t("stage_use_now", name=form["now"]) if form["now"] else ""
            use_w = min(w * 0.5, p.measure(use, K.BUTTON) + 28) if use else 0
            first = form["results"][0][4] if form["results"] else None
            field("search", x, top, w - (use_w + 8 if use else 0), self.search, t("stage_search"), NAME_MAX, self._type_search,
                  (lambda: self._pick_preset(song, first)) if first else None,
                  bad=len(self.search.strip()) > 1 and not form["results"])
            if use:
                page._button(p, x + w - use_w, top, use, lambda: self._pick_preset(song, form["now"]), "stage_use_now", regions,
                             width=use_w)
            for dx, dy, bw, _kind, name in form["results"]:
                page._button(p, x + dx, top + 34 + 6 + dy, name, lambda name=name: self._pick_preset(song, name),
                             f"stage_pick:{name}", regions, width=bw)
        y += parts["preset"] + ROW_GAP

        p.text(x, y, t("stage_track_label"), LABEL)
        top = y + LABEL_H
        if setup.file or setup.video:
            chosen(Path(setup.file).name if setup.file else setup.video, top, lambda: self._drop_file(song), "drop_stage_track")
        else:
            bw = page._button(p, x, top, t("stage_choose_file"), lambda: self._pick_file(song, t), "pick_file", regions)
            field("link", x + bw + 8, top, w - bw - 8, self.link, t("stage_link"), LINK_MAX, lambda text: self._type_link(song, text),
                  bad=len(self.link.strip()) > 8)
        y += parts["track"] + ROW_GAP
        if "hint" in parts:
            p.paragraph(x, y, t("stage_track_hint"), NOTE, w)
        if "problem" in parts:
            p.paragraph(x, y, t(self._problem(setup.file)), PROBLEM, w)
            y += parts["problem"] + ROW_GAP
        if not setup.file:
            return

        second = x + 2 * STEP_W + STEP_VALUE_W + 28
        p.text(x, y, t("stage_speed"), LABEL)
        p.text(second, y, t("stage_pitch"), LABEL)
        stepper(x, y + LABEL_H, f"{setup.speed} %", "speed", setup.speed, SPEED_STEP, SPEEDS)
        stepper(second, y + LABEL_H, signed(setup.pitch), "pitch", setup.pitch, 1, PITCHES)
        y += parts["tune"] + ROW_GAP

        p.text(x, y, t("stage_repeat"), LABEL)
        top = y + LABEL_H
        _w, _h, segs = K.segmented(p, x + form["seg_w"], top, form["labels"], REPEATS.index(setup.repeat),
                                   [f"repeat:{r}" for r in REPEATS], [lambda r=r: self._set(page.find(song.id), repeat=r) for r in REPEATS])
        regions += segs
        if setup.repeat == REPEAT_PART:
            tx, ty = (x, top + 36 + 8) if form["below"] else (x + form["seg_w"] + 12, top + 0.5)
            for part in ("start", "end"):
                typed = page.typed.get(part)
                bad = typed is not None and parse_clock(typed) is None or part == "end" and setup.end <= setup.start
                field(part, tx, ty, TIME_W, typed if typed is not None else clock(getattr(setup, part)), "0:00", 8,
                      lambda text, part=part: page.type_in(part, text), bad=bad)
                tx += TIME_W + 8
                if part == "start":
                    tx += p.text(tx, ty + (34 - NOTE.size * NOTE.line) / 2, t("stage_to"), NOTE) + 8
