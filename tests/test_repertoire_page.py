"""A página Repertório: ligar, adicionar, abrir uma música, mudar e tirar; e a chave dela nos Extras."""
import tempfile
import tkinter as tk
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest import mock

from gr7_presence.config import Config
from gr7_presence.gr7_state import PresetInfo
from gr7_presence.i18n import Translator
from gr7_presence.main_window import MainWindow
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.repertoire import READY, REPEAT_PART, Repertoire, Setup, Song
from gr7_presence.repertoire_page import RepertoirePage, ago
from gr7_presence.settings_page import SettingsPage
from gr7_presence.stage import ASKING, DONE, FAILED, RUNNING, Stage, Status
from gr7_presence.stage_view import find_presets, parse_clock, summary
from gr7_presence.stats import Stats
from tests.sinteticos import FUNK, ngrr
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
        library = PresetLibrary(base / "nada", [base / "presets"])
        (base / "presets").mkdir()
        for name in ("Riff Pesado", "Riff de Garagem", "Clean Cristalino", "Solo com Eco"):
            (base / "presets" / f"{name}.ngrr").write_bytes(ngrr({**FUNK, "name": name}))
        self.stage = Stage(library, base / "guitar-rig", base / "LastEditBuffer.tle")
        self.page = RepertoirePage(self.config, self.stats, self.rep, self.stage, today=lambda: TODAY,
                                   app_state=lambda: self.state)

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


class StageViewTest(Page):
    """O botão "Deixar palco pronto" e a parte "Palco" das opções."""
    FILE = r"D:\Faixas\Valsa.mp3"

    def setUp(self):
        super().setUp()
        self.page.host = mock.Mock()

    def field(self, part: str):
        return next(f for f in self.render().fields if f.key.startswith(f"{part}:"))

    def set_stage(self, song_id="a", **setup):
        self.rep.put(replace(self.song(song_id), stage=Setup(**setup)))

    def test_choose_everything(self):
        self.assertNotIn("stage_button:a", self.keys())            # sem nada escolhido não há o que abrir
        self.click("edit:a")
        self.field("search").on_change("riff")
        self.assertEqual([k for k in self.keys() if k.startswith("stage_pick:")], ["stage_pick:Riff de Garagem", "stage_pick:Riff Pesado"])
        self.click("stage_pick:Riff de Garagem")
        with mock.patch("gr7_presence.stage_view.filedialog.askopenfilename", return_value="D:/Faixas/Valsa.mp3"):
            self.click("pick_file")
        for _ in range(4):
            self.click("speed:−")
        self.click("pitch:−")
        self.click("repeat:part")
        self.field("start").on_change("1:05")
        self.field("end").on_change("1:3")                          # ainda digitando
        self.field("end").on_change("1:30")
        self.click("save")
        song = self.song("a")
        self.assertEqual(song.stage, Setup("Riff de Garagem", self.FILE, "", 80, -1, REPEAT_PART, 65.0, 90.0))
        self.assertEqual(song.presets, ("Riff Pesado", "Riff de Garagem"))      # contam tempo para ela
        self.assertEqual(song.tracks, ("Estrada de Terra", "Valsa"))
        self.assertEqual(Repertoire(self.rep.path).songs()[0].stage, song.stage)
        self.assertIn("stage_button:a", self.keys())

    def test_the_file_of_another_song_stays_with_it(self):
        self.rep.put(replace(self.song("b"), tracks=("Valsa",)))
        self.click("edit:a")
        self.page.stage_view.set_file(self.song("a"), self.FILE)
        self.assertEqual((self.song("a").stage.file, self.song("a").tracks, self.song("b").tracks),
                         (self.FILE, ("Estrada de Terra",), ("Valsa",)))

    def test_tells_when_the_file_is_not_what_its_name_says(self):
        self.click("edit:a")
        height = self.render().image.height
        with mock.patch("gr7_presence.stage_view.track_problem", return_value="stage_is_wav") as look:
            self.page.stage_view.set_file(self.song("a"), self.FILE)
            told = self.render().image.height
            self.render()
        look.assert_called_once_with(self.FILE)                     # uma vez por arquivo, e não a cada desenho
        self.page.stage_view.set_file(self.song("a"), r"D:\Faixas\Outra.mp3")
        self.assertGreater(told, self.render().image.height)
        self.assertGreater(told, height)

    def test_new_song_from_the_file(self):
        self.click("new")
        self.page.stage_view.set_file(self.page.find(self.page.open_id), self.FILE)
        self.assertNotIn(f"stage_button:{self.page.open_id}", self.keys())       # só depois de guardada
        self.click("save")
        self.assertIn(("Valsa", self.FILE), [(s.name, s.stage.file) for s in self.rep.songs()])

    def test_video(self):
        self.click("edit:b")
        self.field("link").on_change("youtube")
        self.assertEqual((self.song("b").stage, self.field("link").value), (Setup(), "youtube"))
        self.field("link").on_change(" https://www.youtube.com/watch?v=exemplo ")
        self.assertEqual(self.song("b").stage, Setup(video="https://www.youtube.com/watch?v=exemplo"))
        self.assertNotIn("speed:+", self.keys())                    # os ajustes são do Tape Deck
        self.click("drop_stage_track")
        self.assertEqual(self.song("b").stage, Setup())

    def test_use_the_preset_open_now(self):
        self.playing(preset="Solo com Eco")
        self.click("edit:b")
        self.click("stage_use_now")
        self.assertEqual((self.song("b").stage.preset, self.song("b").presets), ("Solo com Eco", ("Clean Cristalino", "Solo com Eco")))
        self.click("drop_stage_preset")
        self.assertEqual(self.song("b").stage, Setup())

    def test_removing_the_file_forgets_its_settings(self):
        self.set_stage(preset="Riff Pesado", file=self.FILE, speed=80, repeat="all")
        self.click("edit:a")
        self.click("drop_stage_track")
        self.assertEqual(self.song("a").stage, Setup("Riff Pesado"))

    def test_limits(self):
        self.set_stage(file=self.FILE, speed=150, pitch=12)
        self.click("edit:a")
        self.click("speed:+")
        self.click("pitch:+")
        self.assertEqual((self.song("a").stage.speed, self.song("a").stage.pitch), (150, 12))

    def test_button_and_answers(self):
        self.set_stage(preset="Riff Pesado")
        self.set_stage("b", preset="Clean Cristalino")
        with mock.patch.object(self.stage, "prepare") as prepare:
            self.click("stage_button:a")
            prepare.assert_called_once_with(self.song("a"), False)
            self.stage.status = Status("a", RUNNING, "stage_preset")
            self.assertEqual([k for k in self.keys() if k.startswith("stage_")], [])        # um por vez
            self.stage.status = Status("a", ASKING, "stage_ask")
            self.click("stage_swap:a")
            prepare.assert_called_with(self.song("a"), True)
        self.click("rep_cancel:a")
        self.assertIsNone(self.stage.status)
        for state, text, left in ((DONE, "stage_done", ()), (DONE, "stage_done", ("speed", "part")), (FAILED, "stage_err_blocked", ())):
            self.stage.status = Status("a", state, text, left)
            for lang in ("pt", "en"):
                self.render(lang=lang)
            self.assertIn("stage_button:a", self.keys())

    def test_what_is_being_typed_goes_along(self):
        self.set_stage(file=self.FILE, repeat=REPEAT_PART, start=5, end=9)
        self.click("edit:a")
        self.field("end").on_change("0:20")
        with mock.patch.object(self.stage, "prepare") as prepare:
            self.click("stage_button:a")
        self.assertEqual(prepare.call_args.args[0].stage.end, 20.0)

    def test_no_button_while_asking_to_delete(self):
        self.set_stage(preset="Riff Pesado")
        self.click("delete:a")
        self.assertNotIn("stage_button:a", self.keys())

    def test_the_song_on_stage_shows_up_as_open(self):
        with mock.patch.object(self.stage, "playing", return_value=([], "b")):
            self.state = (PresetInfo(name="Riff Pesado"), mock.sentinel.target, ["Velha"], None)
            v = self.page._collect()
        self.assertEqual((v.kind, v.song.id, v.live), ("preset", "b", {"b"}))

    def test_every_size(self):
        self.set_stage(preset="Riff Pesado", file=self.FILE, speed=80, pitch=-2, repeat=REPEAT_PART, start=5, end=9)
        self.click("edit:a")
        for width in (782, 882, 1042, 1842):
            for scale in (1.0, 1.25, 1.5, 2.0):
                r = self.render(width, scale)
                with self.subTest(width=width, scale=scale):
                    self.assertTrue(all(0 <= g.x0 < g.x1 <= width and g.y1 <= r.height for g in [*r.regions]))
                    self.assertTrue(all(f.x + f.w <= width - 24 for f in r.fields))

    def test_helpers(self):
        for text, seconds in (("1:05", 65), ("65", 65), (" 0:09 ", 9), ("1:00:00", 3600), ("", None), ("1:", None), ("a", None), ("-5", None)):
            with self.subTest(text):
                self.assertEqual(parse_clock(text), seconds)
        library = self.stage.library
        self.assertEqual(find_presets(library, "eco solo"), ["Solo com Eco"])
        self.assertEqual((find_presets(library, "r"), find_presets(library, "nada disso")), ([], []))
        t = Translator("pt")
        self.assertEqual(summary(Setup("Riff", self.FILE, "", 80, -2, REPEAT_PART, 15, 30), t),
                         "Riff  ·  Valsa.mp3  ·  80 %  ·  tom −2  ·  repete de 0:15 a 0:30")
        self.assertEqual(summary(Setup(video="https://a.b"), t), "vídeo")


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
        name, note = self.render().fields[:2]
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
