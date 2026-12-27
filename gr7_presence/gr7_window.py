"""Faz na janela do Guitar Rig 7, já aberto, o que a pessoa faria com o mouse: carregar um preset e abrir uma faixa.

O Guitar Rig não tem API. Os cliques vão como mensagens do Windows para a janela interna dele (a de fora ignora),
sem mexer no mouse da pessoa, e cada passo é conferido na tela (`live.py`) antes do seguinte: um clique perdido
faria os outros caírem no lugar errado. Se algo não aparece, para e diz em que ponto (`StageError`).

As posições são as da janela em 100 % e sem a lista de presets. Elas não mudam com o tamanho da janela, só com o zoom
do Guitar Rig e a escala do Windows (medido em 100 % e 125 %).
"""
from __future__ import annotations

import ctypes
import difflib
import logging
import re
import time
from ctypes import wintypes
from pathlib import Path
from typing import Callable

import psutil
from PIL import Image

from . import live
from .preset_library import PresetLibrary, skeleton

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.GetWindow.restype = user32.GetDlgItem.restype = wintypes.HWND
WM_SETTEXT, WM_CLOSE, WM_COMMAND, WM_CHAR = 0x000C, 0x0010, 0x0111, 0x0102
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_MOUSEWHEEL = 0x0200, 0x0201, 0x0202, 0x0203, 0x020A
GW_CHILD, SW_RESTORE, IDOK, FILE_NAME_BOX, DIALOG = 5, 9, 1, 0x47C, "#32770"

Point = tuple[float, float]
Box = tuple[float, float, float, float]

# Com a lista de presets à mostra, ela ocupa a esquerda, e o rack vai para a direita dela.
RACK_X, LIST_W = 12, 336
LIST_TAB, SEARCH, SEARCH_CLEAR, ONLY_MINE = (56, 74), (120, 122), (273, 122), (306, 122)
LIST_BUTTON, LIST_BUTTON_HIDDEN = (203, 20), (83, 20)
TABS_BOX, RESULTS_TOP, RESULTS_RIGHT = (0, 58, LIST_W, 92), 330, 262
# Daqui para baixo, a partir do canto do rack (x) e do topo da janela (y).
DECK_BUTTON, DECK_BUTTON_EDGE, SCROLL_BAR = (407, 74), (394, 61), (750, 400)
UNDO, REDO = (620, 64, 639, 84), (643, 64, 662, 84)
DECK_TOP = 114
# E a partir do canto do Tape Deck.
OPEN_FILE, OUTPUT, LOOP = (603, 16), (52, 72), (592, 88)
OUTPUT_BOX, LOOP_BOX = (20, 66, 80, 79), (580, 80, 604, 96)
SPEED_BOX, PITCH_BOX = (202, 24, 312, 44), (452, 24, 548, 44)


class StageError(Exception):
    """Não deu; `key` é o texto do i18n que diz por quê."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def amber(image: Image.Image) -> int:
    """Quantos pontos têm o âmbar que o Guitar Rig usa para o que está ligado."""
    colors = image.convert("RGB").getcolors(image.width * image.height) or []
    return sum(n for n, (r, g, b) in colors if r > 170 and 100 < g < 200 and b < 70)


def number(text: str) -> int | None:
    """O número do fim de um texto do OCR: "Speed 80", "Transpose -2", "Transpose O"."""
    found = re.search(r"([-–—]?)\s*([0-9OoQlI]+)\D*$", text.strip())
    if not found:
        return None
    digits = found.group(2).translate(str.maketrans("OoQlI", "00011"))
    return int(digits) * (-1 if found.group(1) else 1) if digits.isdigit() else None


class GuitarRigWindow:
    def __init__(self, pid: int, library: PresetLibrary):
        self.pid = pid
        self.library = library
        self.reader = live.LivePresetReader(library)     # próprio: o do loop é usado noutra thread
        self.hwnd = live.main_window(pid)
        self.zoom = 1.0
        self.list_open = True

    # ---- a janela ------------------------------------------------------------------------------
    def _child(self) -> int:
        return user32.GetWindow(wintypes.HWND(self.hwnd), GW_CHILD) or self.hwnd

    def _post(self, hwnd: int, message: int, w: int = 0, l: int = 0) -> None:
        if not user32.PostMessageW(wintypes.HWND(hwnd), message, wintypes.WPARAM(w), wintypes.LPARAM(l)):
            # Guitar Rig aberto como administrador: o Windows não deixa outro programa mandar cliques
            raise StageError("stage_err_blocked" if ctypes.get_last_error() == 5 else "stage_err_closed")

    def responding(self, ms: int = 300) -> bool:
        out = ctypes.c_size_t()
        return bool(self.hwnd and user32.SendMessageTimeoutW(wintypes.HWND(self.hwnd), 0, wintypes.WPARAM(0),
                                                             wintypes.LPARAM(0), 2, ms, ctypes.byref(out)))

    def wait_window(self, limit: float) -> bool:
        """Espera o Guitar Rig abrir a janela e responder: ao abrir, ele fica uns segundos parado."""
        def ready() -> bool:
            self.hwnd = live.main_window(self.pid)
            return self.responding()
        return bool(self.wait(ready, limit, 0.3))

    def bring(self) -> None:
        """Traz para a frente: minimizado, ele não desenha, e o primeiro clique só traria a janela."""
        if not self.wait(self.responding, 20):
            raise StageError("stage_err_busy")
        if user32.IsIconic(wintypes.HWND(self.hwnd)):
            user32.ShowWindow(wintypes.HWND(self.hwnd), SW_RESTORE)
        user32.SetForegroundWindow(wintypes.HWND(self.hwnd))
        time.sleep(0.3)
        if self.dialogs():                 # uma pergunta aberta no Guitar Rig: os cliques não chegariam ao resto
            raise StageError("stage_err_dialog")
        self.measure()

    def dialogs(self) -> list[int]:
        """As outras janelas abertas pelo Guitar Rig: a de escolher arquivo, um aviso, as preferências."""
        found: list[int] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def callback(hwnd, _l):
            owner, r = wintypes.DWORD(), wintypes.RECT()
            user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(owner))
            if owner.value == self.pid and hwnd != self.hwnd and user32.IsWindowVisible(wintypes.HWND(hwnd)):
                user32.GetClientRect(wintypes.HWND(hwnd), ctypes.byref(r))
                if r.right > 150 and r.bottom > 60:      # as dicas que aparecem com o mouse são menores
                    found.append(hwnd)
            return True
        user32.EnumWindows(callback, 0)
        return found

    def image(self) -> Image.Image:
        image = live.capture(self.hwnd) if self.wait(self.responding, 20) else None
        if image is None:
            raise StageError("stage_err_busy")
        return image

    # ---- mouse e teclado, em pontos da janela --------------------------------------------------
    def click(self, x: float, y: float, double: bool = False) -> None:
        child, at = self._child(), (round(y) << 16) | round(x)
        self._post(child, WM_MOUSEMOVE, 0, at)
        time.sleep(0.05)
        # Sem pausa no meio: com ela, às vezes o Guitar Rig não junta os dois cliques e só seleciona a linha.
        for press in (WM_LBUTTONDOWN, WM_LBUTTONDBLCLK)[:2 if double else 1]:
            self._post(child, press, 1, at)
            self._post(child, WM_LBUTTONUP, 0, at)
        time.sleep(0.05)

    def type(self, text: str) -> None:
        child, raw = self._child(), text.encode("utf-16-le")
        for i in range(0, len(raw), 2):
            self._post(child, WM_CHAR, raw[i] | raw[i + 1] << 8, 1)
            time.sleep(0.01)

    def wheel(self, x: float, y: float, notches: int) -> None:
        child, p = self._child(), wintypes.POINT(round(x), round(y))
        user32.ClientToScreen(wintypes.HWND(child), ctypes.byref(p))     # a rodinha vem em pontos da tela
        self._post(child, WM_MOUSEMOVE, 0, (round(y) << 16) | round(x))
        step, at = ((120 if notches > 0 else -120) & 0xFFFF) << 16, ((p.y & 0xFFFF) << 16) | (p.x & 0xFFFF)
        for _ in range(abs(notches)):
            self._post(child, WM_MOUSEWHEEL, step, at)
            time.sleep(0.02)

    # ---- o que está na tela --------------------------------------------------------------------
    @staticmethod
    def wait(test: Callable[[], object], limit: float, step: float = 0.2):
        """O primeiro resultado que vale, ou None depois de `limit` segundos."""
        end = time.monotonic() + limit
        while True:
            value = test()
            if value:
                return value
            if time.monotonic() >= end:
                return None
            time.sleep(step)

    def still(self, box: Box, limit: float = 3.0) -> None:
        """Espera um pedaço da tela parar de mudar (a lista, enquanto filtra)."""
        last = [self.crop(box).tobytes()]

        def same() -> bool:
            before, last[0] = last[0], self.crop(box).tobytes()
            return before == last[0]
        time.sleep(0.2)
        self.wait(same, limit)

    def crop(self, box: Box) -> Image.Image:
        return self.image().crop(tuple(round(v * self.zoom) for v in box))

    def lines(self, box: Box, scale: int = live.OCR_SCALE) -> list[tuple[str, float, float]]:
        """O texto de um pedaço da janela: [(texto, x, y)], em pontos de 100 %."""
        found = self.reader.ocr.lines(live.prepare_for_ocr(self.crop(box), scale))
        return [(text, box[0] + x / scale / self.zoom, box[1] + y / scale / self.zoom) for text, x, y in found]

    def measure(self) -> None:
        """O zoom (o número ao lado do logo, vezes a escala do Windows) e se a lista de presets está à mostra."""
        try:
            dpi = user32.GetDpiForWindow(wintypes.HWND(self.hwnd)) / 96 or 1.0
        except AttributeError:             # Windows 10 antigo
            dpi = 1.0
        self.zoom = dpi
        for text, _x, _y in self.lines((0, 0, 520, 60), 3):
            found = re.search(r"(\d{2,3})\s*%", text)
            if found and 50 <= int(found.group(1)) <= 400:
                self.zoom = dpi * int(found.group(1)) / 100
                break
        self.list_open = any("component" in text.lower() for text, _x, _y in self.lines(TABS_BOX))

    @property
    def rack_x(self) -> float:
        return RACK_X + (LIST_W if self.list_open else 0)

    def tap(self, point: Point, double: bool = False, x: float = 0.0, y: float = 0.0) -> None:
        """Clica num ponto do desenho de 100 %, contado a partir de `x`, `y`."""
        self.click((x + point[0]) * self.zoom, (y + point[1]) * self.zoom, double)

    # ---- preset --------------------------------------------------------------------------------
    def preset(self) -> str | None:
        reading = self.reader.read(self.pid)
        return reading.name if reading else None

    def unsaved(self) -> bool:
        """O asterisco depois do nome: o som não está salvo, segundo o Guitar Rig. Ao abrir, ele o põe mesmo sem mudança."""
        box = (self.rack_x, 58, self.rack_x + 205, 90)
        return any(text.rstrip().endswith("*") for text, _x, _y in self.lines(box, 3))

    def untouched(self) -> bool:
        """Se ninguém mexeu em nada desde que o Guitar Rig abriu: as setas de desfazer e refazer estão à vista e apagadas
        (claras, chegam a 129; apagadas, a 64, sobre um fundo de 42)."""
        shades = [self.crop((self.rack_x + left, top, self.rack_x + right, bottom)).convert("L").getextrema()[1]
                  for left, top, right, bottom in (UNDO, REDO)]
        return all(54 <= shade <= 90 for shade in shades)

    def load_preset(self, name: str) -> None:
        """Procura o preset na lista da tela e carrega. Depois, deixa a lista como estava."""
        if self.preset() == name:
            return
        hidden = not self.list_open
        if hidden:
            self.tap(LIST_BUTTON_HIDDEN)
            if not self.wait(lambda: self.measure() or self.list_open, 3):
                raise StageError("stage_err_list")
        everyone = False
        try:
            self.tap(LIST_TAB)
            row = self._search(name)
            if not row:                    # "só os meus" ligado esconde os de fábrica
                self.tap(ONLY_MINE)
                everyone = True
                row = self._search(name)
            if not row:
                raise StageError("stage_err_not_listed")
            for _ in range(2):
                self.tap((row[0] + 30, row[1] + 6), double=True)
                if self.wait(lambda: self.preset() == name, 4):
                    return
                row = self._find_row(name) or row
            raise StageError("stage_err_preset")
        finally:
            self._tidy(everyone, hidden)

    def _tidy(self, everyone: bool, hidden: bool) -> None:
        """Limpa a busca e devolve o filtro e a lista ao que eram. Se não der, o preset já está carregado."""
        try:
            self.tap(SEARCH)
            self.tap(SEARCH_CLEAR)
            if everyone:
                self.tap(ONLY_MINE)
            if hidden:
                self.tap(LIST_BUTTON)
                self.wait(lambda: self.measure() or not self.list_open, 3)
        except StageError as exc:
            log.info("A lista de presets não voltou ao que era: %s", exc.key)

    def _search(self, name: str) -> Point | None:
        self.tap(SEARCH)
        self.tap(SEARCH_CLEAR)
        self.tap(SEARCH)
        self.type(name)
        time.sleep(0.3)
        for _ in range(8):                 # nome curto acha muitos: desce a lista até ele aparecer
            self.still((0, RESULTS_TOP, LIST_W, self._height()))
            row = self._find_row(name)
            if row:
                return row
            before = self.crop((0, RESULTS_TOP, LIST_W, self._height() - 30)).tobytes()
            self.wheel(150 * self.zoom, (self._height() - 90) * self.zoom, -4)
            time.sleep(0.3)
            if self.crop((0, RESULTS_TOP, LIST_W, self._height() - 30)).tobytes() == before:
                return None
        return None

    def _height(self) -> float:
        return self.image().height / self.zoom

    def _find_row(self, name: str) -> Point | None:
        """A linha da lista com o nome. O OCR não vê uma linha só no meio do vazio: lê primeiro só o alto da lista."""
        wanted, bottom = skeleton(name), self._height() - 30
        for end in (min(bottom, RESULTS_TOP + 150), bottom):
            for text, x, y in self.lines((0, RESULTS_TOP, RESULTS_RIGHT, end)):
                found = self.library.match(text)
                if found:                  # é o nome de um preset: só serve se for este, e não um parecido ("Riff 2")
                    if found[0] == name:
                        return x, y
                elif difflib.SequenceMatcher(None, wanted, skeleton(text)).ratio() >= 0.9:
                    return x, y
        return None

    # ---- Tape Deck -----------------------------------------------------------------------------
    def open_files(self) -> list[str]:
        try:
            return [f.path for f in psutil.Process(self.pid).open_files()]
        except (psutil.Error, OSError):
            return []

    def has_open(self, path: str) -> bool:
        wanted = Path(path)
        return any(Path(p) == wanted for p in self.open_files())     # no Windows, sem diferença de maiúsculas

    def _deck_shown(self) -> bool:
        """O botão "Pre" da barra fica claro com o Tape Deck à mostra, e âmbar tocando."""
        x, y = self.rack_x + DECK_BUTTON_EDGE[0], DECK_BUTTON_EDGE[1]
        r, g, _b = self.crop((x, y, x + 3, y + 3)).convert("RGB").getpixel((1, 1))
        return max(r, g) > 120

    def deck(self) -> Point:
        """Deixa o Tape Deck Pre à mostra e devolve o canto dele."""
        for _ in range(3):
            if self._deck_shown():
                break
            self.tap(DECK_BUTTON, x=self.rack_x)
            self.wait(self._deck_shown, 1.5)
        else:
            raise StageError("stage_err_deck")
        for _ in range(6):
            at = self._deck_at()
            if at is not None:
                return self.rack_x, at
            self.wheel((self.rack_x + SCROLL_BAR[0]) * self.zoom, SCROLL_BAR[1] * self.zoom, 12)     # volta ao topo do rack
            time.sleep(0.3)
        raise StageError("stage_err_deck")

    def _deck_at(self) -> float | None:
        for text, _x, y in self.lines((self.rack_x, 104, self.rack_x + 200, 330)):
            word = skeleton(text)
            if "tapedeck" in word and "post" not in word:
                return max(DECK_TOP, y - 25)
        return None

    def load_track(self, path: str) -> None:
        """Abre o arquivo no Tape Deck Pre, pela janela de escolher arquivo do próprio Guitar Rig."""
        if self.has_open(path):
            return
        x, y = self.deck()
        before = set(self.dialogs())
        dialog = None
        for _ in range(2):
            self.tap(OPEN_FILE, x=x, y=y)
            dialog = self.wait(lambda: next((h for h in self.dialogs() if h not in before), None), 4)
            if dialog:
                break
        if not dialog:
            raise StageError("stage_err_track")
        box = self.wait(lambda: user32.GetDlgItem(wintypes.HWND(dialog), FILE_NAME_BOX), 4)
        if box:
            time.sleep(0.3)                # a janela põe o texto dela assim que termina de abrir
            user32.SendMessageW(wintypes.HWND(box), WM_SETTEXT, wintypes.WPARAM(0), ctypes.create_unicode_buffer(path))
            self._post(dialog, WM_COMMAND, IDOK)
            if self.wait(lambda: self.has_open(path), 12):
                return
        for hwnd in reversed(self.dialogs()):          # o aviso de "não deu" e a própria janela
            if hwnd not in before:
                self._post(hwnd, WM_CLOSE)
        raise StageError("stage_err_track")

    def set_deck(self, loop: bool) -> tuple[int | None, int | None]:
        """Põe a saída direta e a repetição, e devolve a velocidade e o tom que estão na tela: esses o Guitar Rig só
        muda com o mouse de verdade."""
        x, y = self.deck()
        at = lambda box: (x + box[0], y + box[1], x + box[2], y + box[3])
        lit = lambda box, least: amber(self.crop(at(box))) >= least * self.zoom ** 2
        for point, box, least, wanted in ((OUTPUT, OUTPUT_BOX, 60, True), (LOOP, LOOP_BOX, 90, loop)):
            if lit(box, least) != wanted:
                self.tap(point, x=x, y=y)
                self.wait(lambda: lit(box, least) == wanted, 1.5)
        return self._number(at(SPEED_BOX)), self._number(at(PITCH_BOX))

    def _number(self, box: Box) -> int | None:
        """Um número pequeno do Tape Deck, com folga em volta: colado na borda, o OCR não o vê."""
        cut = self.crop(box).convert("RGB")
        room = Image.new("RGB", (cut.width + 20, cut.height + 20), cut.getpixel((0, 0)))
        room.paste(cut, (10, 10))
        found = self.reader.ocr.lines(live.prepare_for_ocr(room, 4))
        return number(" ".join(text for text, _x, _y in found))
