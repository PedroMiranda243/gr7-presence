"""Os cliques na janela do Guitar Rig, contra uma janela de mentira que responde como ele."""
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from gr7_presence import gr7_window as W
from gr7_presence.gr7_window import GuitarRigWindow, StageError, amber, number
from gr7_presence.preset_library import PresetLibrary

MINE = ["Riff Pesado", "Riff Pesado 2", "Clean Cristalino"]
FACTORY = [f"Eco {i}" for i in range(30)] + ["Eco", "Metal de Teste"]
LIST_ROWS = 12


def library() -> PresetLibrary:
    lib = PresetLibrary(Path("nada"), [])
    lib._index = {n.lower(): (n, Path(f"{n}.ngrr"), n in FACTORY) for n in (*MINE, *FACTORY)}
    return lib


class FakeRig(GuitarRigWindow):
    """O Guitar Rig pelo lado de fora: cliques e teclas mudam o que as leituras da tela devolvem."""

    def __init__(self, list_open=True, only_mine=True, zoom=1.0, lazy=0):
        self.pid, self.library, self.hwnd = 1, library(), 1
        self.zoom, self.list_open = zoom, list_open
        self.shown, self.only_mine, self.text, self.typing = list_open, only_mine, "", False
        self.loaded, self.scroll, self.lazy = "Outro", 0, lazy      # `lazy`: quantos duplos cliques se perdem
        self.deck_shown, self.loop, self.output, self.scrolled = False, False, False, False

    def rows(self) -> list[str]:
        found = [n for n in (MINE if self.only_mine else [*MINE, *FACTORY]) if all(w in n.lower() for w in self.text.lower().split())]
        return found[self.scroll:self.scroll + LIST_ROWS]

    def measure(self):
        self.list_open = self.shown

    def image(self):
        return Image.new("RGB", (round(1440 * self.zoom), round(780 * self.zoom)))

    def crop(self, box):
        marks = [self.shown, self.only_mine, self.scroll, *map(ord, self.text)]
        cut = Image.new("RGB", (max(2, round(box[2] - box[0])), 4))
        cut.putdata([(m % 256, 0, 0) for m in marks] + [(0, 0, 0)] * (cut.width * 4 - len(marks)))
        return cut

    def lines(self, box, scale=2):
        return [(name, 24.0, y) for name, y in ((n, 402.0 + 24 * i) for i, n in enumerate(self.rows())) if self.shown and box[1] <= y < box[3]]

    def click(self, x, y, double=False):
        x, y = x / self.zoom, y / self.zoom
        near = lambda p: abs(x - p[0]) < 8 and abs(y - p[1]) < 8
        self.typing = near(W.SEARCH) if self.shown else False
        if near(W.LIST_BUTTON if self.shown else W.LIST_BUTTON_HIDDEN):
            self.shown = not self.shown
        elif self.shown and near(W.SEARCH_CLEAR):
            self.text, self.scroll = "", 0
        elif self.shown and near(W.ONLY_MINE):
            self.only_mine, self.scroll = not self.only_mine, 0
        elif self.shown and double and y > 395 and x < 262:
            row = int((y - 396) // 24)
            if self.lazy:
                self.lazy -= 1
            elif row < len(self.rows()):
                self.loaded = self.rows()[row]
        elif near((self.rack_x + W.DECK_BUTTON[0], W.DECK_BUTTON[1])):
            self.deck_shown = not self.deck_shown

    def type(self, text):
        if self.typing:
            self.text += text

    def wheel(self, x, y, notches):
        self.scroll = min(max(0, self.scroll - 3 * notches), max(0, len(FACTORY) + len(MINE) - LIST_ROWS))

    def preset(self):
        return self.loaded


@mock.patch.object(W.time, "sleep", lambda _s: None)
class PresetTest(unittest.TestCase):
    def test_a_preset_of_mine(self):
        rig = FakeRig()
        rig.load_preset("Riff Pesado")                       # e não o "Riff Pesado 2"
        self.assertEqual((rig.loaded, rig.text, rig.only_mine, rig.shown), ("Riff Pesado", "", True, True))

    def test_factory_preset_puts_the_filter_back(self):
        rig = FakeRig(zoom=1.25)
        rig.load_preset("Metal de Teste")
        self.assertEqual((rig.loaded, rig.text, rig.only_mine), ("Metal de Teste", "", True))

    def test_hidden_list_is_hidden_again(self):
        rig = FakeRig(list_open=False)
        rig.load_preset("Clean Cristalino")
        self.assertEqual((rig.loaded, rig.shown), ("Clean Cristalino", False))

    def test_short_name_below_the_fold(self):
        rig = FakeRig(only_mine=False)
        rig.load_preset("Eco")                               # antes dele na lista há 30 com "Eco" no nome
        self.assertEqual(rig.loaded, "Eco")

    def test_a_lost_double_click_is_repeated(self):
        rig = FakeRig(lazy=1)
        with mock.patch.object(FakeRig, "wait", lambda self, test, limit, step=0.2: test() or None):
            rig.load_preset("Riff Pesado")
        self.assertEqual(rig.loaded, "Riff Pesado")

    def test_failures_leave_the_list_as_it_was(self):
        for name, lazy, key in (("Não Existe", 0, "stage_err_not_listed"), ("Riff Pesado", 9, "stage_err_preset")):
            rig = FakeRig(lazy=lazy)
            with self.subTest(name), mock.patch.object(FakeRig, "wait", lambda self, test, limit, step=0.2: test() or None):
                with self.assertRaises(StageError) as raised:
                    rig.load_preset(name)
                self.assertEqual((raised.exception.key, rig.loaded, rig.text, rig.only_mine), (key, "Outro", "", True))

    def test_already_loaded_does_nothing(self):
        rig = FakeRig(list_open=False)
        rig.loaded = "Riff Pesado"
        with mock.patch.object(FakeRig, "click", side_effect=AssertionError("clicou")):
            rig.load_preset("Riff Pesado")


class ReadingTest(unittest.TestCase):
    def test_numbers(self):
        for text, value in (("Speed 80", 80), ("Transpose -2", -2), ("–12", -12), ("O", 0), ("1O0", 100), ("Speed", None), ("", None)):
            with self.subTest(text):
                self.assertEqual(number(text), value)

    def test_amber(self):
        image = Image.new("RGB", (10, 10), (40, 40, 40))
        self.assertEqual(amber(image), 0)
        image.paste((238, 164, 0), (0, 0, 5, 4))
        self.assertEqual(amber(image), 20)

    def test_blocked_and_closed_windows(self):
        rig = GuitarRigWindow.__new__(GuitarRigWindow)
        for error, key in ((5, "stage_err_blocked"), (1400, "stage_err_closed")):
            with mock.patch.object(W, "user32") as user32, mock.patch.object(W.ctypes, "get_last_error", return_value=error):
                user32.PostMessageW.return_value = 0
                with self.assertRaises(StageError) as raised:
                    rig._post(1, W.WM_CHAR)
                self.assertEqual(raised.exception.key, key)


class RealWindowTest(unittest.TestCase):
    """As partes que falam com o Windows, sem uma janela de verdade."""

    def window(self) -> GuitarRigWindow:
        window = GuitarRigWindow.__new__(GuitarRigWindow)
        window.hwnd, window.zoom, window.list_open = 1, 1.25, True
        return window

    def test_the_double_click_goes_at_once(self):
        """Com uma pausa entre os dois cliques, às vezes o Guitar Rig só seleciona a linha."""
        window, sent = self.window(), []
        window._child = lambda: 9
        window._post = lambda hwnd, message, w=0, l=0: sent.append((hwnd, message, l))
        with mock.patch.object(W.time, "sleep", lambda _s: sent.append("pausa")):
            window.click(10, 20, double=True)
        at = 20 << 16 | 10
        self.assertEqual(sent, [(9, W.WM_MOUSEMOVE, at), "pausa", (9, W.WM_LBUTTONDOWN, at), (9, W.WM_LBUTTONUP, at),
                                (9, W.WM_LBUTTONDBLCLK, at), (9, W.WM_LBUTTONUP, at), "pausa"])

    def test_knows_when_nobody_touched_the_sound(self):
        for undo, redo, same in ((64, 64, True), (129, 64, False), (64, 129, False), (42, 42, False), (0, 0, False)):
            image = Image.new("RGB", (1800, 975), (42, 42, 42))
            for (left, top, *_), shade in ((W.UNDO, undo), (W.REDO, redo)):
                x, y = round((W.RACK_X + W.LIST_W + left + 6) * 1.25), round((top + 6) * 1.25)
                image.paste((shade,) * 3, (x, y, x + 8, y + 2))
            window = self.window()
            window.image = lambda image=image: image
            with self.subTest(undo=undo, redo=redo):
                self.assertEqual(window.untouched(), same)


if __name__ == "__main__":
    unittest.main()
