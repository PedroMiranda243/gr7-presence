"""O palco pronto na página Repertório: a faixa com o botão embaixo de cada música, e a parte "Palco" das opções dela.

A página cuida da lista e de guardar a música; aqui se escolhem o preset, o arquivo ou o vídeo e os ajustes, e se
mostra em que pé o `stage.py` está.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from tkinter import filedialog

from . import ui_kit as K
from .i18n import Translator
from .live import clean_track_name
from .preset_library import PresetLibrary
from .repertoire import LINK_MAX, NAME_MAX, PITCHES, REPEAT_ALL, REPEAT_PART, SPEEDS, Setup, Song
from .settings_page import valid_url
from .stage import ASKING, AUDIO_FILES, DONE, FAILED, RUNNING, Stage, clock, signed, status_text, track_problem

SPEED_STEP = 5
RESULTS = 6                 # presets à mostra na busca
STRIP_PAD = 12              # a folga embaixo da faixa do botão
STEP_W, STEP_VALUE_W, TIME_W = 34, 62, 66
REPEATS = ("", REPEAT_ALL, REPEAT_PART)

TITLE = K.Style(14, 600, K.TEXT, line=1.35)
LABEL = K.Style(13, 500, K.TEXT_SOFT, line=1.35)
VALUE = K.Style(13.5, 600, K.TEXT, line=1.35)
NOTE = K.Style(13, 400, K.MUTED, line=1.45)
PROBLEM = K.Style(13, 500, K.BAD, line=1.45)
SEGMENT = K.Style(12.5, 600, K.MUTED, line=1.25)      # o do ui_kit.segmented, para medir antes de desenhar
SAYS = {RUNNING: K.Style(13, 600, K.AMBER, line=1.4), ASKING: K.Style(13, 600, K.TEXT, line=1.4),
        DONE: K.Style(13, 600, K.GREEN, line=1.4), FAILED: K.Style(13, 600, K.ORANGE, line=1.4)}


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


def summary(setup: Setup, t: Translator) -> str:
    """"Riff Pesado · Estrada.mp3 · 80 % · tom −2"."""
    parts = [setup.preset, Path(setup.file).name if setup.file else t("stage_video") if setup.video else ""]
    if setup.file:
        parts += [f"{setup.speed} %" if setup.speed != 100 else "",
                  t("stage_pitch_n", n=signed(setup.pitch)) if setup.pitch else "",
                  t("stage_repeat_all_short") if setup.repeat == REPEAT_ALL else
                  t("stage_part_n", start=clock(setup.start), end=clock(setup.end)) if setup.repeat == REPEAT_PART else ""]
    return "  ·  ".join(part for part in parts if part)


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

    def _prepare(self, song_id: str, force: bool = False) -> None:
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

    # ---- a faixa do botão ------------------------------------------------------------------------
    def _strip(self, m: K.Painter, song: Song, w: float, t: Translator) -> dict:
        """O que vai na faixa e as medidas dela."""
        status = self.stage.status_of(song.id)
        if status and status.state == ASKING:
            buttons = [("stage_swap", lambda: self._prepare(song.id, True)), ("rep_cancel", self._dismiss)]
        else:
            buttons = [("stage_button", lambda: self._prepare(song.id))]
        text = status_text(status, song.stage, t) if status else summary(song.stage, t)
        style = SAYS[status.state] if status else NOTE
        text_w = w - sum(m.measure(t(key), K.BUTTON) + 28 + 8 for key, _action in buttons) - 6
        h = K.paragraph_height(m, text, style, text_w) if status else style.size * style.line
        return {"buttons": buttons, "text": text, "style": style, "text_w": text_w, "text_h": h, "h": max(34, h), "says": bool(status)}

    def strip_height(self, m: K.Painter, song: Song, w: float, t: Translator) -> float:
        return self._strip(m, song, w, t)["h"] + STRIP_PAD if song.stage else 0

    def draw_strip(self, p: K.Painter, x: float, y: float, w: float, song: Song, regions: list, t: Translator) -> None:
        if not song.stage:
            return
        strip, bx = self._strip(p, song, w, t), x
        for key, action in strip["buttons"]:
            text = t(key)
            if self.stage.busy:            # um palco por vez: os botões ficam apagados até ele acabar
                bw = p.measure(text, K.BUTTON) + 28
                p.rrect(bx, y, bw, 34, 10, K.PANEL, outline=K.BTN_LINE)
                p.text(bx + 14, y + (34 - K.BUTTON.size * K.BUTTON.line) / 2, text, replace(K.BUTTON, color=K.DIM))
            else:
                bw = self.page._button(p, bx, y, text, action, f"{key}:{song.id}", regions)
            bx += bw + 8
        ty = y + (34 - strip["text_h"]) / 2 if strip["text_h"] < 34 else y
        if strip["says"]:
            p.paragraph(bx + 6, ty, strip["text"], strip["style"], strip["text_w"])
        else:
            p.text(bx + 6, ty, strip["text"], strip["style"], max_w=strip["text_w"])

    # ---- as opções -------------------------------------------------------------------------------
    def form(self, m: K.Painter, song: Song, w: float, now: str | None, t: Translator) -> dict:
        """As medidas da parte "Palco" das opções, antes de desenhar. `now` é o preset aberto no Guitar Rig."""
        setup = song.stage
        entry = self.library.index.get(now.lower()) if now and not setup.preset else None
        found = [] if setup.preset else find_presets(self.library, self.search)
        results, results_h = self.page._flow(m, tuple(found), None, w) if found else ([], 0.0)
        lines = {"title": 34, "preset": 34 + (4 + results_h if found else 0), "track": 34}
        problem = self._problem(setup.file) if setup.file else None
        if problem:
            lines["problem"] = K.paragraph_height(m, t(problem), PROBLEM, w)
        if setup.file:
            lines |= {"tune": 34, "repeat": 36}
            if setup.speed != 100 or setup.pitch or setup.repeat == REPEAT_PART:
                lines["hint"] = K.paragraph_height(m, t("stage_by_hand"), NOTE, w)
        return {"lines": lines, "h": 10 + sum(h + 12 for h in lines.values()), "now": entry[0] if entry else None, "results": results}

    def draw_form(self, p: K.Painter, lx: float, fx: float, y: float, w: float, song: Song, form: dict, regions: list,
                  fields: list, t: Translator) -> None:
        page, setup, lines = self.page, song.stage, form["lines"]
        p.hline(lx, fx + w, y, K.PANEL_LINE)
        y += 10

        def label(key: str, x: float = lx) -> float:
            return p.text(x, y + (34 - LABEL.size * LABEL.line) / 2, t(key), LABEL)

        def field(part: str, x: float, width: float, value: str, placeholder: str, max_len: int, on_change, on_enter=None,
                  bad: bool = False) -> None:
            key = f"{part}:{song.id}"
            K.text_box(p, x, y, width, 34, focused=page.focused == key, bad=bad)
            fields.append(K.Field(key, x, y, width, 34, value, placeholder, max_len, on_change, on_enter))

        def chosen(text: str, action, key: str) -> None:
            pw = page._flow(p, (text,), None, w)[0][0][2]
            page._pill(p, fx, y + 4, pw, text, close=True)
            regions.append(K.Region(fx + pw - 30, y + 4, fx + pw, y + 30, action, key, radius=13))

        def stepper(x: float, value: str, part: str, now: int, step: int, limits: tuple[int, int]) -> float:
            for i, (sign, way) in enumerate((("−", -step), ("+", step))):
                bx, new = x + i * (STEP_W + STEP_VALUE_W), min(limits[1], max(limits[0], now + way))
                p.rrect(bx, y, STEP_W, 34, 10, K.BTN, outline=K.BTN_LINE)
                p.text(bx + STEP_W / 2, y + (34 - VALUE.size * VALUE.line) / 2, sign, VALUE, anchor="m")
                regions.append(K.Region(bx, y, bx + STEP_W, y + 34, lambda new=new: self._set(page.find(song.id), **{part: new}),
                                        f"{part}:{sign}"))
            p.text(x + STEP_W + STEP_VALUE_W / 2, y + (34 - VALUE.size * VALUE.line) / 2, value, VALUE, anchor="m")
            return x + 2 * STEP_W + STEP_VALUE_W

        p.text(lx, y + 8, t("stage_title"), TITLE)
        p.text(fx, y + 8.5, t("stage_title_hint"), NOTE, max_w=w)
        y += lines["title"] + 12

        label("stage_preset_label")
        if setup.preset:
            chosen(setup.preset, lambda: self._set(song, preset=""), "drop_stage_preset")
        else:
            use = t("stage_use_now", name=form["now"]) if form["now"] else ""
            use_w = min(w * 0.5, p.measure(use, K.BUTTON) + 28) if use else 0
            first = form["results"][0][3] if form["results"] else None
            field("search", fx, w - (use_w + 8 if use else 0), self.search, t("stage_search"), NAME_MAX, self._type_search,
                  (lambda: self._pick_preset(song, first)) if first else None,
                  bad=len(self.search.strip()) > 1 and not form["results"])
            if use:
                page._button(p, fx + w - use_w, y, use, lambda: self._pick_preset(song, form["now"]), "stage_use_now", regions,
                             width=use_w)
            for dx, dy, bw, name in form["results"]:
                page._button(p, fx + dx, y + 34 + 4 + dy, name, lambda name=name: self._pick_preset(song, name),
                             f"stage_pick:{name}", regions, width=bw)
        y += lines["preset"] + 12

        label("stage_track_label")
        if setup.file:
            chosen(Path(setup.file).name, lambda: self._drop_file(song), "drop_stage_track")
        elif setup.video:
            chosen(setup.video, lambda: self._drop_file(song), "drop_stage_track")
        else:
            bw = page._button(p, fx, y, t("stage_choose_file"), lambda: self._pick_file(song, t), "pick_file", regions)
            field("link", fx + bw + 8, w - bw - 8, self.link, t("stage_link"), LINK_MAX, lambda text: self._type_link(song, text),
                  bad=len(self.link.strip()) > 8)
        y += lines["track"] + 12
        if not setup.file:
            return
        if "problem" in lines:
            p.paragraph(fx, y, t(self._problem(setup.file)), PROBLEM, w)
            y += lines["problem"] + 12

        label("stage_speed")
        x = stepper(fx, f"{setup.speed} %", "speed", setup.speed, SPEED_STEP, SPEEDS) + 28
        x += label("stage_pitch", x) + 12
        stepper(x, signed(setup.pitch), "pitch", setup.pitch, 1, PITCHES)
        y += lines["tune"] + 12

        label("stage_repeat")
        labels = [t("stage_repeat_no"), t("stage_repeat_all"), t("stage_repeat_part")]
        seg_w = sum(p.measure(text, SEGMENT) + 24 for text in labels) + 4 + 8
        _w, _h, segs = K.segmented(p, fx + seg_w, y, labels, REPEATS.index(setup.repeat), [f"repeat:{r}" for r in REPEATS],
                                   [lambda r=r: self._set(page.find(song.id), repeat=r) for r in REPEATS])
        regions += segs
        if setup.repeat == REPEAT_PART:
            x = fx + seg_w + 16
            for part, key in (("start", "stage_from"), ("end", "stage_to")):
                x += label(key, x) + 8
                typed = page.typed.get(part)
                bad = typed is not None and parse_clock(typed) is None or part == "end" and setup.end <= setup.start
                field(part, x, TIME_W, typed if typed is not None else clock(getattr(setup, part)), "0:00", 8,
                      lambda text, part=part: page.type_in(part, text), bad=bad)
                x += TIME_W + 10
        y += lines["repeat"] + 12
        if "hint" in lines:
            p.paragraph(fx, y, t("stage_by_hand"), NOTE, w)
