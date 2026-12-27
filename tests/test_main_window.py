import copy
import tempfile
import tkinter as tk
import types
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageColor

from gr7_presence.app import PresenceApp
from gr7_presence.config import DEFAULTS
from gr7_presence.gr7_state import PresetReader
from gr7_presence.i18n import Translator
from gr7_presence import ui_kit as K
from gr7_presence.main_window import ITEM_H, MainWindow, render_menu, render_rail
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.stats import Stats
from gr7_presence.stats_page import StatsPage
from gr7_presence.updates import Release, UpdateChecker
from tests.bandeja import tray_ui


class FakeConfig(dict):
    def __getitem__(self, key):
        return self.get(key, DEFAULTS.get(key))


class RailTest(unittest.TestCase):
    def test_update_entry_only_with_a_new_version(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        page = StatsPage(Stats(Path(tmp.name) / "s.json"), lambda: 30)
        t = Translator("pt")
        without = render_rail(640, 1.0, [page], "stats", None, None, t)
        self.assertEqual([r.key for r in without.regions], ["stats"])
        with_update = render_rail(640, 1.5, [page], "stats", "stats", "1.4.0", t)
        self.assertEqual([r.key for r in with_update.regions], ["stats", "update"])
        self.assertEqual(with_update.image.size, (round(78 * 1.5), 960))


    def test_dot_when_a_page_has_news(self):
        """A página Conquistas com conquista não vista ganha o ponto laranja, como a versão nova."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        stats = StatsPage(Stats(Path(tmp.name) / "s.json"), lambda: 30)
        news = [True]
        ach = types.SimpleNamespace(key="achievements", icon="trophy", label_key="nav_achievements",
                                    has_news=lambda: news[0])
        t = Translator("pt")
        y = 12 + 34 + 10 + ITEM_H + 6                      # o segundo item
        dot = (round(7 + 64 - 16 - 3.5), round(y + 8 + 3.5))
        img = render_rail(640, 1.0, [stats, ach], "stats", None, None, t).image
        self.assertEqual(img.getpixel(dot), ImageColor.getrgb(K.ORANGE))
        img = render_rail(640, 1.0, [stats, ach], "achievements", None, None, t).image
        self.assertNotEqual(img.getpixel(dot), ImageColor.getrgb(K.ORANGE))   # na página aberta, não
        news[0] = False
        img = render_rail(640, 1.0, [stats, ach], "stats", None, None, t).image
        self.assertNotEqual(img.getpixel(dot), ImageColor.getrgb(K.ORANGE))
        ach.has_news = mock.Mock(side_effect=RuntimeError("defeito"))
        with self.assertLogs("gr7_presence.main_window", "ERROR"):
            render_rail(640, 1.0, [stats, ach], "stats", None, None, t)


class MainWindowTest(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stats = Stats(Path(tmp.name) / "s.json")

    def test_opens_draws_and_closes(self):
        updates = []
        page = StatsPage(self.stats, lambda: 30)
        win = MainWindow(self.root, [page], lambda: Translator("pt"), lambda: "1.4.0", lambda: updates.append(1))
        self.root.update()
        win.render_page()
        win.render_rail()
        self.assertIsNotNone(win._page)
        self.assertEqual([r.key for r in win._page.regions], ["days", "weeks", "all", "see_all"])
        page.set_period("all")                    # o clique redesenha a página
        self.assertEqual(win._page.regions[2].key, "all")
        win._rail_click(mock.Mock(x=40 * win.scale, y=(640 - 14 - 20) * win.scale))
        self.assertEqual(updates, [1])
        win.close()
        self.assertFalse(win.alive)
        win.render_page()                         # depois de fechada, não faz nada nem quebra


    def test_on_show_when_the_page_appears(self):
        """A página Conquistas marca as novas como vistas quando aparece (ao abrir ou ao trocar de página)."""
        stats = StatsPage(self.stats, lambda: 30)
        shown = types.SimpleNamespace(key="achievements", icon="trophy", label_key="nav_achievements",
                                      render=StatsPage(self.stats, lambda: 30).render, on_show=mock.Mock())
        win = MainWindow(self.root, [stats, shown], lambda: Translator("pt"), lambda: None)
        shown.on_show.assert_not_called()
        win.show("achievements")
        shown.on_show.assert_called_once_with()
        win.show("stats")
        win.close()
        win2 = MainWindow(self.root, [stats, shown], lambda: Translator("pt"), lambda: None, page="achievements")
        self.assertEqual(shown.on_show.call_count, 2)
        win2.close()


class TrayOpensMainWindowTest(unittest.TestCase):
    def test_stats_menu_opens_the_new_window_once(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), Stats(base / "s.json"), PresetReader(base / "x.tle"),
                          PresetLibrary(base, extra_dirs=[]), live_state_path=base / "l.json",
                          updates=UpdateChecker("1.3.1", fetch=lambda: None))
        ui = tray_ui(app)
        self.addCleanup(ui.root.destroy)
        ui._show_stats()
        first = ui._main_window
        self.assertTrue(first.alive)
        self.assertEqual([p.key for p in first.pages], ["dashboard", "stats", "repertoire", "achievements",
                                                       "settings", "update"])
        self.assertIs(first.by_key["achievements"].tracker, app.achievements)
        ui._show_stats()
        self.assertIs(ui._main_window, first)     # a mesma janela volta para a frente
        app.updates.available = Release("1.4.0", "https://exemplo")
        self.assertEqual(first.update_version(), "1.4.0")
        first.close()


class MenuTest(unittest.TestCase):
    """A lista de opções (Jogando, Ouvindo… nos Ajustes; Pausar no Painel) fecha com um clique fora dela,
    como as listas do Windows. Até a 1.4.2 ela só fechava escolhendo uma opção."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.page = StatsPage(Stats(Path(tmp.name) / "s.json"), lambda: 30)
        self.win = MainWindow(self.root, [self.page], lambda: Translator("pt"), lambda: None)
        self.addCleanup(lambda: self.win.alive and self.win.close())
        self.root.update()
        self.win.render_page()
        self.picked = []
        self.win.open_menu(20, 300, 200, [(1, "Um"), (2, "Dois")], 1, self.picked.append)
        self.root.update()
        self.assertIsNotNone(self.win._menu)

    def click(self, widget, x, y, button=1):
        """Um clique na posição (x, y) do `widget`, em pixels de tela. Com a lista aberta, o Tk desvia
        para ela o clique em outra parte da janela, tanto o de verdade quanto este."""
        root_x, root_y = widget.winfo_rootx() + round(x), widget.winfo_rooty() + round(y)
        widget.event_generate(f"<ButtonPress-{button}>", x=round(x), y=round(y), rootx=root_x, rooty=root_y)
        if widget.winfo_exists():   # escolher uma opção fecha a lista no aperto do botão
            widget.event_generate(f"<ButtonRelease-{button}>", x=round(x), y=round(y), rootx=root_x, rooty=root_y)
        self.root.update()

    def test_click_outside_closes_without_reaching_the_page(self):
        button = next(r for r in self.win._page.regions if r.key == "all")   # "Tudo", no alto da página
        s = self.win.scale
        self.click(self.win.view, (button.x0 + button.x1) / 2 * s, (button.y0 + button.y1) / 2 * s)
        self.assertIsNone(self.win._menu)
        self.assertEqual(self.picked, [])
        self.assertNotEqual(self.page.period, "all")   # o clique que fecha a lista não aperta o botão

    def test_right_click_outside_also_closes(self):
        self.click(self.win.view, 600 * self.win.scale, 40 * self.win.scale, button=3)
        self.assertIsNone(self.win._menu)
        self.assertEqual(self.picked, [])

    def test_click_on_an_option_picks_it(self):
        canvas = self.win._menu.winfo_children()[0]
        second = render_menu(200, [(1, "Um"), (2, "Dois")], 1, None, self.win.scale).regions[1]
        s = self.win.scale
        self.click(canvas, 100 * s, (second.y0 + second.y1) / 2 * s)
        self.assertEqual(self.picked, [2])
        self.assertIsNone(self.win._menu)

    def test_zoomed_list_grows_with_the_page(self):
        """O Painel ampliado em tela cheia abre a lista do Pausar ampliada na mesma proporção."""
        self.win.close_menu()
        self.win.open_menu(20, 300, 200, [(1, "Um"), (2, "Dois")], 1, self.picked.append, zoom=2.0)
        self.root.update()
        s = self.win.scale * 2.0
        self.assertEqual(self.win._menu.winfo_width(), round(200 * s))
        second = render_menu(200, [(1, "Um"), (2, "Dois")], 1, None, s).regions[1]
        self.click(self.win._menu.winfo_children()[0], 100 * s, (second.y0 + second.y1) / 2 * s)
        self.assertEqual(self.picked, [2])

    def test_moving_the_window_closes_the_list(self):
        x, y = self.win.win.winfo_x(), self.win.win.winfo_y()
        self.win.win.geometry(f"+{x + 40}+{y + 30}")   # como arrastar pela barra de título
        self.root.update()
        self.assertIsNone(self.win._menu)


class KeyboardTest(unittest.TestCase):
    """Tab anda pelos controles desenhados, Enter aciona, e o contorno âmbar mostra onde está o foco."""

    def test_tab_enter_and_ring(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        page = StatsPage(Stats(Path(tmp.name) / "s.json"), lambda: 30)
        win = MainWindow(root, [page], lambda: Translator("pt"), lambda: None)
        self.addCleanup(lambda: win.alive and win.close())
        root.update()
        win.render_page()
        win.render_rail()
        targets = win._targets()
        self.assertEqual(targets, [("rail", "stats"), ("page", "days"), ("page", "weeks"), ("page", "all"),
                                   ("page", "see_all")])
        win._tab(1)
        win._tab(1)
        win._tab(1)
        self.assertEqual(win._kb, ("page", "weeks"))
        self.assertTrue(win.view.find_withtag("kbring"))
        win._activate()
        self.assertEqual(page.period, "weeks")
        win._tab(-1)
        self.assertEqual(win._kb, ("page", "days"))
        win._view_press(mock.Mock(x=-100, y=-100))   # o mouse tira o contorno
        self.assertFalse(win.view.find_withtag("kbring"))


class ScrollTest(unittest.TestCase):
    """A rodinha rola a página que não cabe na janela, e só ela."""

    def setUp(self):
        self.height = 300
        image = lambda w: Image.new("RGB", (round(w), self.height), K.BG)
        self.page = types.SimpleNamespace(key="p", icon="note", label_key="nav_stats", focused=None,
                                          render=lambda w, s, t: K.Rendered(image(w * s), self.height / s, []))
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.win = MainWindow(root, [self.page], lambda: Translator("pt"), lambda: None)
        self.addCleanup(lambda: self.win.alive and self.win.close())
        root.update()
        self.win.render_page()

    def wheel(self, clicks: int) -> float:
        """Gira a rodinha (positivo = para cima) e devolve quanto a página rolou."""
        for _ in range(abs(clicks)):
            self.win._wheel(mock.Mock(delta=120 if clicks > 0 else -120))
        return self.win.view.canvasy(0)

    def test_page_that_fits_stays_in_place(self):
        for clicks in (5, -5, 20):
            self.assertEqual(self.wheel(clicks), 0)
        self.assertEqual(self.win.view.itemcget(self.win._thumb_item, "state"), "hidden")

    def test_long_page_stops_at_both_ends(self):
        self.height = 2000
        self.win.render_page()
        self.assertGreater(self.wheel(-3), 0)
        self.assertEqual(self.wheel(-99), 2000 - self.win.view.winfo_height())
        self.assertEqual(self.wheel(99), 0)

    def test_page_that_shrinks_comes_back_to_the_top(self):
        self.height = 2000
        self.win.render_page()
        self.wheel(-99)
        self.height = 300                                         # apagou a última música, mudou o filtro…
        self.win.render_page()
        self.assertEqual(self.win.view.canvasy(0), 0)
        self.assertEqual(self.wheel(5), 0)


if __name__ == "__main__":
    unittest.main()
