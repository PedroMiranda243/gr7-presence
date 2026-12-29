import json
import tempfile
import time
import tkinter as tk
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from PIL import Image

from gr7_presence import ui_kit as K
from gr7_presence.achievements import AchievementTracker
from gr7_presence.config import DEFAULTS, Config
from gr7_presence.detector import Target
from gr7_presence.gr7_state import PresetInfo
from gr7_presence.i18n import Translator
from gr7_presence.main_window import MainWindow
from gr7_presence.settings_page import SettingsPage, valid_url
from gr7_presence.stats import Stats

PRESET = PresetInfo(name="Clean Cristalino", amp="Jump", chain=["Noise Gate", "Jump", "Studio Reverb"],
                    genres=["Rock"], characters=["Clean"])


class FakeAutostart:
    def __init__(self):
        self.enabled = False

    def is_enabled(self):
        return self.enabled

    def set_enabled(self, value):
        self.enabled = value


class SettingsPageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.config = Config(self.base / "config.json")
        self.stats = Stats(self.base / "stats.json")
        self.opened = []
        self.state = (PRESET, Target("standalone", 0, time.time() - 60), [], None)
        self.page = SettingsPage(self.config, self.stats, None, lambda: self.state, autostart=FakeAutostart(),
                                 open_path=self.opened.append)
        self.changes = []
        self.page.on_change = lambda: self.changes.append(1)

    def render(self, lang="pt", scale=1.0):
        return self.page.render(538, scale, Translator(lang))

    def region(self, key):
        return next(r for r in self.render().regions if r.key == key)

    def saved(self) -> dict:
        return json.loads(self.config.path.read_text(encoding="utf-8"))

    def test_renders_both_columns_at_every_scale(self):
        for scale in (1.0, 1.5, 2.0):
            r = self.render(scale=scale)
            self.assertEqual(r.image.width, round(538 * scale))
            side = self.page.render_side(344, 640, scale, Translator("pt"))
            self.assertEqual(side.image.size, (round(344 * scale), round(640 * scale)))
        self.assertEqual([f.key for f in self.render().fields], ["btn0_label", "btn0_url", "btn1_label", "btn1_url"])

    def test_switch_saves_and_reloads_the_loop(self):
        self.region("show_preset").action()
        self.assertFalse(self.saved()["show_preset"])
        self.assertTrue(self.config.reload_if_changed())   # o loop vê a mudança e reaplica
        self.assertTrue(self.changes)

    def test_preset_of_the_day_is_an_extra(self):
        self.assertFalse(self.config["preset_of_day"])        # o que aparece sozinho vem desligado
        self.region("preset_of_day").action()
        self.assertTrue(self.saved()["preset_of_day"])

    def test_preview_follows_the_options(self):
        t = Translator("pt")
        activities, _ = self.page.preview(t)
        self.assertEqual(activities[0]["details"], "🎸 Clean Cristalino")
        self.config.update("show_preset", False)
        self.config.update("show_tags", False)
        self.config.update("show_stats", False)
        activities, _ = self.page.preview(t)
        self.assertEqual(len(activities), 1)
        self.assertEqual(activities[0]["details"], "🎸 Tocando guitarra")

    def test_preview_with_guitar_rig_closed(self):
        self.state = None
        activities, target = self.page.preview(Translator("pt"))
        self.assertEqual(activities[0]["details"], "🎸 Meu preset")   # ninguém tocou ainda: um exemplo
        self.assertLess(target.started_at, time.time())

    def test_slider_snaps_to_5_seconds_and_saves_on_release(self):
        r = self.region("rotate_seconds")
        r.drag(r.x0 + 4 + 8 + (150 - 16) * 0.5, 0)            # metade: 37,5 → 40 s
        self.assertEqual(self.page._rotate_value(), 40)
        self.assertEqual(self.saved()["rotate_seconds"], 20)  # ainda não gravou
        self.page.end_drag()
        self.assertEqual(self.saved()["rotate_seconds"], 40)
        r.drag(r.x0 - 500, 0)
        self.page.end_drag()
        self.assertEqual(self.saved()["rotate_seconds"], 15)  # nunca abaixo do limite do Discord

    def test_slider_with_the_keyboard(self):
        r = self.region("rotate_seconds")
        r.step(1)
        self.assertEqual(self.saved()["rotate_seconds"], 25)
        for _ in range(20):
            self.region("rotate_seconds").step(-1)
        self.assertEqual(self.saved()["rotate_seconds"], 15)

    def test_buttons_are_saved_when_typing_stops(self):
        host = mock.Mock()
        self.page.host = host
        field = next(f for f in self.render().fields if f.key == "btn1_url")
        field.on_change("www.sem-https.com")
        self.assertEqual(host.later.call_args.kwargs["key"], "buttons")
        self.assertTrue(self.render().image)   # com o aviso de link errado
        host.later.call_args.args[1]()          # o tempo de espera passou
        self.assertEqual(self.saved()["buttons"][1]["url"], "www.sem-https.com")
        activities, _ = self.page.preview(Translator("pt"))
        self.assertEqual(len(activities[0].get("buttons", [])), 1)   # o botão com link errado não vai

    def test_valid_url(self):
        self.assertTrue(valid_url("https://youtube.com/@canal"))
        self.assertFalse(valid_url("www.youtube.com"))
        self.assertFalse(valid_url("https://"))

    def test_autostart_shows_at_once(self):
        r = next(r for r in self.render().regions if r.key == "Iniciar com o Windows")
        r.action()
        self.assertTrue(self.page._autostart_on())
        for _ in range(50):
            if self.page.autostart.enabled:
                break
            time.sleep(0.02)
        self.assertTrue(self.page.autostart.enabled)

    def test_advanced_buttons_open_files(self):
        self.region("Abrir config.json").action()
        self.assertEqual(self.opened, [self.config.path])

    def test_language_and_goal(self):
        self.region("en").action()
        self.assertEqual(self.saved()["language"], "en")
        self.config.data["daily_goal_minutes"] = 40     # valor fora da lista entra nas opções
        self.assertGreater(self.render(lang="en").height, 900)

    def test_select_opens_the_menu_and_picks(self):
        host = mock.Mock()
        self.page.host = host
        self.region("activity_type").action()
        args = host.open_menu.call_args.args
        self.assertEqual([v for v, _ in args[3]], ["playing", "listening", "watching", "competing"])
        args[5]("watching")
        self.assertEqual(self.saved()["activity_type"], "watching")


class DayTurnTest(unittest.TestCase):
    """A hora em que o dia de prática vira, na seção Prática."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Config(Path(tmp.name) / "config.json")
        self.page = SettingsPage(self.config, Stats(Path(tmp.name) / "stats.json"), autostart=FakeAutostart())
        self.page.host = mock.Mock()

    def options(self, lang="pt"):
        self.page.host.open_menu.reset_mock()
        next(r for r in self.page.render(538, 1.0, Translator(lang)).regions if r.key == "day_turn_hour").action()
        return self.page.host.open_menu.call_args.args

    def test_pick_an_hour(self):
        args = self.options()
        self.assertEqual([label for _h, label in args[3]], ["Meia-noite", "3 h", "4 h", "5 h", "6 h"])
        self.assertEqual(args[4], 4)
        args[5](0)                                              # escolheu meia-noite: 0 não pode virar o padrão
        self.assertEqual(json.loads(self.config.path.read_text(encoding="utf-8"))["day_turn_hour"], 0)
        self.assertEqual(self.options("en")[4], 0)

    def test_hour_written_by_hand(self):
        self.config.update("day_turn_hour", 2)
        self.assertIn((2, "2 h"), self.options()[3])
        self.config.update("day_turn_hour", "tarde")
        self.assertEqual(self.options()[4], 4)


class AchievementOptionsTest(unittest.TestCase):
    """As três opções das conquistas, na seção Prática, e o cartão de 24 h na prévia do perfil."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.config = Config(self.base / "config.json")
        self.stats = Stats(self.base / "stats.json")
        self.tracker = AchievementTracker(self.base / "conquistas.json", self.stats, lambda: 30)
        state = (PRESET, Target("standalone", 0, time.time() - 60), [], None)
        self.page = SettingsPage(self.config, self.stats, None, lambda: state, autostart=FakeAutostart(),
                                 open_path=lambda _p: None, achievements=self.tracker)

    def test_switches(self):
        self.assertEqual((self.config["notify_achievements"], self.config["show_achievement_card"],
                          self.config["show_level"]), (True, True, False))
        regions = {r.key: r for r in self.page.render(538, 1.0, Translator("pt")).regions}
        for key in ("notify_achievements", "show_achievement_card", "show_level"):
            self.assertIn(key, regions)
        regions["show_level"].action()
        self.assertTrue(json.loads(self.config.path.read_text(encoding="utf-8"))["show_level"])

    def test_preview_has_the_achievement_card(self):
        self.tracker.check()
        before = [a.get("state") for a in self.page.preview(Translator("pt"))[0]]
        self.assertFalse(any("Conquista" in (s or "") for s in before))
        start = datetime(2026, 1, 1, 20).timestamp()              # às 20 h: só "Primeiros acordes"
        self.stats.sessions.append({"start": start, "end": start + 1800, "seconds": 1800, "mode": "standalone",
                                    "days": {"2026-01-01": 1800}, "presets": {"Clean Cristalino": 1800}})
        self.tracker.check()
        states = [a.get("state") for a in self.page.preview(Translator("pt"))[0]]
        self.assertIn("🏆 Conquista: Primeiros acordes", states)
        self.page.render_side(344, 640, 1.0, Translator("pt"))     # a prévia desenha com o cartão a mais


    def test_rotation_text_is_never_cut(self):
        """Com 5 cartões (o máximo), a frase inteira não cabe num monitor a 125 %: entra a curta."""
        def shown(lang, scale, cards):
            activity = {"details": "Riff", "state": "Jump", "timestamps": {}, "assets": {}}
            target = Target("standalone", 0, time.time() - 60)
            with mock.patch.object(self.page, "preview", return_value=([activity] * cards, target)), \
                    mock.patch.object(K.Painter, "text", autospec=True, side_effect=K.Painter.text) as text:
                self.page.render_side(320, 700, scale, Translator(lang))
            return next((c.args[0], c.args[3], c.args[4], c.kwargs["max_w"]) for c in text.call_args_list if f" {cards} · " in str(c.args[3]))

        self.assertEqual(shown("pt", 1.0, 5)[1], "cartão 1 de 5 · troca a cada 20 s")
        self.assertEqual(shown("pt", 1.25, 4)[1], "cartão 1 de 4 · troca a cada 20 s")
        self.assertEqual(shown("pt", 1.25, 5)[1], "1 de 5 · a cada 20 s")
        for seconds in (20, 120):
            self.config.set("rotate_seconds", seconds)
            for lang in ("pt", "en"):
                for scale in (1.0, 1.25, 1.5, 2.0):
                    for cards in (1, 4, 5):
                        with self.subTest(lang=lang, scale=scale, cards=cards, seconds=seconds):
                            p, text, style, room = shown(lang, scale, cards)
                            self.assertLessEqual(p.measure(text, style), room)


class SettingsWindowTest(unittest.TestCase):
    def test_fields_and_side_panel_in_the_window(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        page = SettingsPage(Config(base / "c.json"), Stats(base / "s.json"), None, lambda: None,
                            autostart=FakeAutostart(), open_path=lambda _p: None)
        win = MainWindow(root, [page], lambda: Translator("pt"), lambda: None, lambda: None)
        self.addCleanup(lambda: win.alive and win.close())
        root.update()
        win.render_page()
        win.render_side()
        self.assertEqual(set(win._entries), {"btn0_label", "btn0_url", "btn1_label", "btn1_url"})
        self.assertIsNotNone(win._side)
        entry = win._entries["btn1_label"]
        self.assertTrue(entry.showing_placeholder)      # o texto de exemplo, não um valor
        win.open_menu(100, 100, 200, [(1, "Um"), (2, "Dois")], 1, lambda _v: None)
        self.assertIsNotNone(win._menu)
        win.close_menu()
        self.assertIsNone(win._menu)

    def window(self, lang=lambda: "pt"):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = Config(Path(tmp.name) / "c.json")
        page = SettingsPage(config, Stats(Path(tmp.name) / "s.json"), None, lambda: None, autostart=FakeAutostart(),
                            open_path=lambda _p: None)
        win = MainWindow(root, [page], lambda: Translator(lang()), lambda: None)
        self.addCleanup(lambda: win.alive and win.close())
        root.update()
        win.render_page()
        return win, config

    def test_the_standard_button_follows_the_language(self):
        """Em inglês, o botão que vem no programa continuava em português no perfil."""
        win, config = self.window()
        self.assertEqual(config["buttons"][0]["label"], Translator("pt")("button_default"))
        win.page._set_language("en")
        self.assertEqual((config["language"], config["buttons"][0]["label"]), ("en", "Discover Guitar Rig 7"))
        win.page._set_language("pt")
        self.assertEqual(config["buttons"], DEFAULTS["buttons"])
        config.update("buttons", [{"label": "Minha banda", "url": "https://exemplo.com"}])
        win.page._set_language("en")
        self.assertEqual(config["buttons"][0]["label"], "Minha banda")

    def test_leaving_the_settings_draws_at_the_full_width(self):
        """Sem o painel da direita, a página nova é mais larga. O primeiro desenho saía na largura antiga, com o
        texto do Painel por cima do cartão, e só depois se arrumava."""
        win, _config = self.window()
        widths = []

        def render(width, scale, _t):
            widths.append(width)
            return K.Rendered(Image.new("RGB", (round(width * scale), 10)), 10, [])

        win.by_key["stats"] = mock.Mock(key="stats", side_width=0, refresh_ms=1000, render=render)
        win.show("stats")
        self.assertAlmostEqual(widths[0] * win.scale, win.win.winfo_width() - win.rail.winfo_width(), delta=2)

    def test_closing_right_after_typing_keeps_the_text(self):
        """O texto dos botões espera a pessoa parar de digitar; fechar a janela antes disso o perdia."""
        win, config = self.window()
        win._entries["btn1_label"]._focus_in(None)
        win._entries["btn1_label"].var.set("Meu canal")
        win.close()
        self.assertEqual(config["buttons"][1]["label"], "Meu canal")

    def test_fields_follow_the_options(self):
        """Restaurar uma cópia ou editar o config.json muda os campos; trocar o idioma, o texto de exemplo."""
        lang = ["pt"]
        win, config = self.window(lambda: lang[0])
        config.update("buttons", [{"label": "", "url": "https://exemplo.com"}, {"label": "Site", "url": ""}])
        lang[0] = "en"
        win.render_page()
        first, second = win._entries["btn0_label"], win._entries["btn1_label"]
        self.assertEqual((first.showing_placeholder, first.var.get()), (True, Translator("en")("set_button_placeholder")))
        self.assertEqual((second.showing_placeholder, second.var.get()), (False, "Site"))
        self.assertEqual(config["buttons"][1], {"label": "Site", "url": ""})      # desenhar não grava nada
        self.assertIsNone(win.page._buttons)


if __name__ == "__main__":
    unittest.main()
