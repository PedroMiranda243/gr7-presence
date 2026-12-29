"""O botão que abre um preset solto no Guitar Rig, nas Estatísticas ("Tocar") e no Painel (o preset do dia): o clique, os
recados do palco pronto e os botões que respondem a eles. Quem mexe no Guitar Rig é o `stage.py`.
"""
from __future__ import annotations

import time
from typing import Callable

from . import ui_kit as K
from .i18n import Translator
from .stage import ASKING, DONE, FAILED, LOOSE, RUNNING, Stage, loose, loose_text

JUST_DONE = 20              # segundos com o "Aberto no Guitar Rig", até o tempo com o preset começar a contar
ICON = 24                   # o ícone e a folga até o texto
BUTTON_H = 34
SAYS = {state: K.Style(13.5, 400, color, line=1.4) for state, color in
        ((RUNNING, K.TEXT_SOFT), (DONE, K.TEXT_SOFT), (ASKING, K.TEXT), (FAILED, K.BAD))}


def draw_button(p: K.Painter, x: float, y: float, text: str, action: Callable[[], None], key: str, regions: list,
                anchor: str = "l", off: bool = False) -> float:
    """Um botão secundário com a área de clique; `off`, apagado e sem clique. Devolve a largura."""
    w = p.measure(text, K.BUTTON) + 28
    x = x - w if anchor == "r" else x
    p.rrect(x, y, w, BUTTON_H, 10, K.PANEL if off else K.BTN, outline=K.BTN_LINE)
    p.text(x + 14, y + (BUTTON_H - K.BUTTON.size * K.BUTTON.line) / 2, text, K.BUTTON, color=K.DIM if off else None)
    if not off:
        regions.append(K.Region(x, y, x + w, y + BUTTON_H, action, key))
    return w


class PresetOpener:
    def __init__(self, page, stage: Stage):
        self.page = page                   # quem desenha: usa o `host` e o `on_change` dela
        self.stage = stage
        self._seen = None

    # ---- ações ----
    @property
    def busy(self) -> bool:
        return self.stage.busy

    def open(self, name: str, force: bool = False) -> None:
        self.stage.prepare(loose(name), force)
        self.watch()
        self.page.on_change()

    def watch(self) -> None:
        """Redesenha a cada passo do palco, enquanto ele roda na thread dele."""
        if self.stage.status is not self._seen:
            self._seen = self.stage.status
            self.page.on_change()
        if self.page.host and self.stage.busy:
            self.page.host.later(200, self.watch, key="stage")

    def _dismiss(self) -> None:
        self.stage.dismiss()
        self.page.on_change()

    # ---- os recados ----
    def says(self, name: str, t: Translator) -> dict | None:
        """O recado deste preset agora, com os botões que respondem a ele; None se não há nada a dizer."""
        status = self.stage.status_of(LOOSE + name)
        if not status or status.state == DONE and time.time() - status.at > JUST_DONE:
            return None
        button = lambda key, action: (t(key), action, f"{key}:{name}")
        buttons = {ASKING: [button("stage_swap", lambda: self.open(name, True)), button("rep_cancel", self._dismiss)],
                   FAILED: [button("stage_retry", lambda: self.open(name)), button("stage_close", self._dismiss)]}
        icon = {RUNNING: ("clock", K.AMBER), DONE: ("check", K.GREEN)}.get(status.state)
        return {"text": loose_text(status, t), "style": SAYS[status.state], "icon": icon, "buttons": buttons.get(status.state, [])}

    @staticmethod
    def height(m: K.Painter, says: dict, w: float) -> float:
        h = K.paragraph_height(m, says["text"], says["style"], w - (ICON if says["icon"] else 0))
        return h + (10 + BUTTON_H if says["buttons"] else 0)

    @staticmethod
    def draw(p: K.Painter, x: float, y: float, w: float, says: dict, regions: list) -> None:
        left = 0
        if says["icon"]:
            name, color = says["icon"]
            p.icon(name, x, y + 1.5, 16, color, stroke=2.6 if name == "check" else 1.8)
            left = ICON
        y += p.paragraph(x + left, y, says["text"], says["style"], w - left) + 10
        for text, action, key in says["buttons"]:
            x += draw_button(p, x, y, text, action, key, regions) + 8
