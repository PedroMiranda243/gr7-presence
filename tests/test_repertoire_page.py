"""A página Repertório: ligar, adicionar, abrir uma música, mudar e tirar; e a chave dela nos Extras."""
import tempfile
import tkinter as tk
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from gr7_presence.config import Config
from gr7_presence.gr7_state import PresetInfo
from gr7_presence.i18n import Translator
from gr7_presence.main_window import MainWindow
from gr7_presence.repertoire import READY, Repertoire, Song
from gr7_presence.repertoire_page import RepertoirePage, ago
from gr7_presence.settings_page import SettingsPage
from gr7_presence.stats import Stats
from tests.test_repertoire import MIN, TODAY, session


class Page(unittest.TestCase):
    songs = (Song("a", "Estrada de Terra", tracks=("Estrada de Terra",), presets=("Riff Pesado",)),
             Song("b", "Maré Alta", READY, presets=("Clean Cristalino",)))
    sessions = (session(3, {"Vento Sul": 20 * MIN}), session(1, {"Estrada de Terra": 60 * MIN}, {"b": 5 * MIN}),
                session(0, {"Estrada de Terra": 10 * MIN, "Valsa": 6 * MIN, "Curta": 60}))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.config = Config(base / "config.json")
        self.config.update("repertoire", True)
        self.stats = Stats(base / "stats.json")
        self.stats.sessions = [dict(s) for s in self.sessions]
        self.rep = Repertoire(base / "repertorio.json")
        for song in self.songs:
            self.rep.put(song)
        self.state = None
        self.page = RepertoirePage(self.config, self.stats, self.rep, today=lambda: TODAY, app_state=lambda: self.state)

    def playing(self, *tracks, preset="Solto", rack=None):
        self.state = (PresetInfo(name=preset) if preset else None, None, list(tracks), rack)

    def render(self, width=882, scale=1.0, lang="pt"):
        return self.page.render(width, scale, Translator(lang))

    def keys(self) -> list[str]:
        return [r.key for r in self.render().regions]

    def click(self, key: str):
        next(r for r in self.render().regions if r.key == key).action()

    def song(self, song_id: str) -> Song:
        return next(s for s in self.rep.songs() if s.id == song_id)


class RepertoirePageTest(Page):
    def test_off_shows_only_the_button(self):
        self.config.update("repertoire", False)
        self.assertEqual(self.keys(), ["turn_on"])
        self.click("turn_on")
        self.assertTrue(Config(self.config.path)["repertoire"])
        self.assertIn("new", self.keys())

    def test_new_tracks(self):
        keys = self.keys()
        self.assertEqual([k for k in keys if k.startswith("add:")], ["add:Valsa", "add:Vento Sul"])   # "Curta" não
        self.click("ignore:Valsa")
        self.click("add:Vento Sul")
        self.assertEqual([k for k in self.keys() if k.startswith("add:")], [])
        self.assertEqual({s.name for s in self.rep.songs()}, {"Estrada de Terra", "Maré Alta", "Vento Sul"})

    def test_many_new_tracks(self):
        self.stats.sessions.append(session(2, {f"Faixa {i}": 400 for i in range(6)}))
        self.assertEqual(sum(k.startswith("add:") for k in self.keys()), 5)
        self.click("all_new")
        self.assertEqual(sum(k.startswith("add:") for k in self.keys()), 8)
        self.click("all_new")
        self.assertEqual(sum(k.startswith("add:") for k in self.keys()), 5)

    def test_stage(self):
        def kind():
            v = self.page._collect()
            return v.kind, v.song.name if v.song else v.name
        self.assertEqual(kind(), ("last", "Estrada de Terra"))
        self.playing("Estrada de Terra", "Outra")
        self.assertEqual(kind(), ("song", "Estrada de Terra"))
        self.playing("Valsa", preset="Riff Pesado")              # com faixa aberta, o preset não conta
        self.assertEqual(kind(), ("new", "Valsa"))
        self.assertNotIn("add:Valsa", self.keys())               # já está no palco: não se repete na lista
        self.click("stage_ignore")
        self.assertEqual(kind(), ("last", "Estrada de Terra"))
        self.playing(preset="Clean Cristalino")
        self.assertEqual(kind(), ("preset", "Maré Alta"))
        self.playing(preset="Clean Cristalino", rack="empty")
        self.assertEqual(kind()[0], "last")
        self.rep.clear()
        self.stats.sessions = []
        self.assertEqual(kind(), ("idle", ""))
        self.render()

    def test_filter_and_order(self):
        order = lambda: [k for k in self.keys() if k.startswith("edit:")]
        self.assertEqual(order(), ["edit:a", "edit:b"])
        self.playing(preset="Clean Cristalino")                   # a de agora vai para o alto
        self.assertEqual(order(), ["edit:b", "edit:a"])
        self.click("ready")
        self.assertEqual(order(), ["edit:b"])

    def test_change_a_song(self):
        self.playing(preset="Solo com Eco")
        self.click("edit:a")
        self.click("status:1")
        self.click("add_presets")
        self.assertNotIn("add_presets", self.keys())              # já ligado: o botão some
        self.click("drop_presets:Riff Pesado")
        name, note = self.render().fields
        self.assertEqual((name.key, name.value, note.key), ("name:a", "Estrada de Terra", "note:a"))
        note.on_change("Em ré")
        self.assertEqual(self.song("a").note, "")                 # espera a pessoa parar de digitar
        self.page.focus_field(None)
        self.assertEqual(self.song("a"), Song("a", "Estrada de Terra", READY, ("Estrada de Terra",), ("Solo com Eco",), "Em ré"))

    def test_empty_name_keeps_the_old_one(self):
        self.click("edit:a")
        self.render().fields[0].on_change("   ")
        self.click("save")
        self.assertEqual(self.song("a").name, "Estrada de Terra")
        self.assertEqual(self.render().fields, [])

    def test_opening_another_song_saves_this_one(self):
        self.click("edit:a")
        self.render().fields[0].on_change("Estrada")
        self.click("edit:b")
        self.assertEqual((self.song("a").name, self.page.open_id), ("Estrada", "b"))
        self.assertNotIn("edit:b", self.keys())                   # aberta: quem fecha é o "Guardar"
        self.click("save")
        self.assertIsNone(self.page.open_id)

    def test_join_a_track(self):
        self.page.host = mock.Mock()
        self.rep.ignore("Curta")
        self.click("edit:b")
        self.click("add_tracks")
        options, _current, pick = self.page.host.open_menu.call_args.args[3:6]
        self.assertEqual([text for _v, text in options], ["Valsa", "Curta", "Vento Sul"])   # até as ignoradas e as curtas
        pick("Curta")
        self.assertEqual((self.song("b").tracks, self.rep.ignored()), (("Curta",), set()))
        self.click("drop_tracks:Curta")
        self.assertEqual(self.song("b").tracks, ())

    def test_long_track_list_in_pages(self):
        self.page.host = mock.Mock()
        self.stats.sessions = [session(1, {f"Faixa {i:02}": 60 for i in range(23)})]
        self.click("edit:b")
        self.click("add_tracks")
        seen = []
        for _ in range(3):
            options, _current, pick = self.page.host.open_menu.call_args.args[3:6]
            seen += [v for v, _t in options if isinstance(v, str)]
            if isinstance(options[-1][0], int):
                pick(options[-1][0])
        self.assertEqual(len(set(seen)), 23)

    def test_remove_asks_first(self):
        self.click("edit:a")
        self.render().fields[1].on_change("Em ré")
        self.click("delete:a")
        self.assertIsNone(self.page.open_id)
        self.assertEqual(self.song("a").note, "Em ré")            # a pergunta não joga fora o que foi escrito
        self.assertNotIn("edit:a", self.keys())
        self.click("delete_cancel")
        self.assertEqual(len(self.rep.songs()), 2)
        self.click("delete:a")
        self.click("delete_do")
        self.assertEqual([s.id for s in self.rep.songs()], ["b"])
        self.assertNotIn("add:Estrada de Terra", self.keys())     # não volta como faixa nova

    def test_double_click_on_delete_keeps_the_song(self):
        def at(x, y):
            return next(r for r in self.render().regions if r.x0 <= x < r.x1 and r.y0 <= y < r.y1)
        button = next(r for r in self.render().regions if r.key == "delete:a")
        x, y = (button.x0 + button.x1) / 2, (button.y0 + button.y1) / 2
        at(x, y).action()
        self.assertEqual(at(x, y).key, "delete_cancel")

    def test_new_song_by_hand(self):
        self.click("new")
        self.assertFalse([k for k in self.keys() if k.startswith("delete:") and k not in ("delete:a", "delete:b")])
        self.playing(preset="Solo com Eco")
        self.click("add_presets")
        self.render().fields[0].on_change("Nova")
        self.page.focus_field(None)                               # parou de digitar
        self.assertEqual(len(self.rep.songs()), 2)                # só vira música ao guardar
        self.click("save")
        new = next(s for s in self.rep.songs() if s.name == "Nova")
        self.assertEqual(new.presets, ("Solo com Eco",))

    def test_cancel_a_new_song(self):
        self.click("new")
        self.page._join("Valsa")
        self.render().fields[0].on_change("Nova")
        self.click("cancel_new")
        self.assertEqual((len(self.rep.songs()), self.page.open_id), (2, None))
        self.assertIn("add:Valsa", self.keys())                   # a faixa continua à espera

    def test_save_without_a_name_asks_for_it(self):
        self.page.host = mock.Mock()
        self.click("new")
        self.page.host.edit.reset_mock()
        self.click("save")
        self.page.host.edit.assert_called_once_with(f"name:{self.page.open_id}")
        self.assertEqual(len(self.rep.songs()), 2)

    def test_one_lit_button_at_a_time(self):
        self.playing("Valsa")
        with mock.patch.object(RepertoirePage, "_main_button", autospec=True, side_effect=RepertoirePage._main_button) as lit:
            self.render()
            self.assertEqual([c.args[5] for c in lit.call_args_list], ["stage_add"])
            lit.reset_mock()
            self.page.open_id = "a"
            self.render()
            self.assertEqual([c.args[5] for c in lit.call_args_list], ["save"])

    def test_new_song_left_without_a_name(self):
        self.click("new")
        self.page.flush()
        self.assertEqual(len(self.rep.songs()), 2)                # vazia: nada a guardar
        self.click("new")
        self.playing(preset="Solo com Eco")
        self.click("add_presets")
        self.page.flush()                                         # fechou a janela: o preset ligado não se perde
        self.assertEqual({s.name for s in self.rep.songs()}, {"Estrada de Terra", "Maré Alta", "Sem nome"})

    def test_new_song_gets_the_track_name(self):
        self.click("new")
        self.page._join("Valsa")
        self.click("save")
        self.assertEqual(next(s for s in self.rep.songs() if s.tracks == ("Valsa",)).name, "Valsa")

    def test_song_gone_while_open(self):
        """Uma cópia restaurada nos Ajustes pode levar embora a música aberta."""
        self.click("edit:a")
        self.rep.clear()
        self.assertEqual(self.render().fields, [])

    def test_draws_everywhere(self):
        long = "Um Nome de Faixa Bem Comprido que Não Cabe na Linha de Jeito Nenhum (Versão 2)"
        self.rep.put(Song("c", long, tracks=(long, "Outra"), presets=tuple(f"{long} {i}" for i in range(4))))
        self.playing(long)
        self.page.open_id = "c"
        for lang in ("pt", "en"):
            for width, scale in ((782, 1.0), (882, 1.25), (1042, 1.5), (1842, 1.0), (882, 2.0)):
                with self.subTest(lang=lang, width=width, scale=scale):
                    r = self.render(width, scale, lang)
                    self.assertEqual(r.image.size, (round(width * scale), round(r.height * scale)))
                    for x0, y0, x1, y1 in ((b.x0, b.y0, b.x1, b.y1) for b in r.regions):
                        self.assertTrue(0 <= x0 < x1 <= width and 0 <= y0 < y1 <= r.height)

    def test_dates(self):
        t = Translator("pt")
        says = {0: "hoje", 1: "ontem", 2: "há 2 dias", 6: "há 6 dias", 7: "há 1 semana", 13: "há 1 semana", 14: "há 2 semanas",
                29: "há 4 semanas", 30: "há 1 mês", 60: "há 2 meses", 364: "há 12 meses", 365: "há 1 ano", 800: "há 2 anos"}
        self.assertEqual({n: ago(date.fromordinal(TODAY.toordinal() - n), TODAY, t) for n in says}, says)


class WindowTest(Page):
    def test_write_in_the_window(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        win = MainWindow(root, [self.page], lambda: Translator("pt"), lambda: None)
        self.addCleanup(lambda: win.alive and win.close())
        root.update()
        win.render_page()
        self.page._new_song()
        root.update()
        key = f"name:{self.page.open_id}"
        entry = win._entries[key]
        # o cursor já está no nome; `page.focused` só muda se a janela estiver na frente das outras
        self.assertEqual(str(win.win.focus_lastfor()), str(entry.widget))
        entry.widget.insert(0, "Escrita na Janela")
        root.update()
        self.assertNotIn("Escrita na Janela", {s.name for s in self.rep.songs()})
        win.close()
        self.assertIn("Escrita na Janela", {s.name for s in self.rep.songs()})


class SettingsRowTest(Page):
    """A chave nos Extras: desligar pergunta se guarda ou apaga, só quando há algo guardado."""

    def setUp(self):
        super().setUp()
        self.forgot = []
        self.has = True
        self.settings = SettingsPage(self.config, self.stats, None, lambda: None, open_path=lambda _p: None,
                                     forget_songs=lambda: self.forgot.append(self.config["repertoire"]), has_songs=lambda: self.has)

    def press(self, key: str):
        regions = self.settings.render(538, 1.0, Translator("pt")).regions
        next(r for r in regions if r.key == key).action()

    def test_nothing_saved_just_turns_off(self):
        self.has = False
        self.press("repertoire")
        self.assertFalse(self.config["repertoire"])
        self.press("repertoire")
        self.assertTrue(self.config["repertoire"])

    def test_asks_and_can_give_up(self):
        self.press("repertoire")
        self.assertTrue(self.settings._leaving_songs)
        self.assertTrue(self.config["repertoire"])                # ainda ligado: só perguntou
        self.settings.render(538, 1.0, Translator("en"))
        self.settings._leave_songs(None)
        self.assertTrue(self.config["repertoire"])

    def test_keep_or_erase(self):
        self.press("repertoire")
        self.settings._leave_songs(False)
        self.assertEqual((self.config["repertoire"], self.forgot), (False, []))
        self.config.update("repertoire", True)
        self.press("repertoire")
        self.settings._leave_songs(True)
        self.assertEqual(self.forgot, [False])                    # desligado antes de apagar: o loop não grava mais


if __name__ == "__main__":
    unittest.main()
