"""A página Repertório: ligar, adicionar, abrir uma música, mudar e tirar; e a chave dela nos Extras."""
import tempfile
import time
import tkinter as tk
import types
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest import mock

from PIL import Image

from gr7_presence import ui_kit as K
from gr7_presence.config import Config
from gr7_presence.detector import Target
from gr7_presence.gr7_state import PresetInfo
from gr7_presence.i18n import Translator
from gr7_presence.main_window import RAIL_W, SIZE, MainWindow
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.repertoire import READY, REPEAT_PART, Repertoire, Setup, Song
from gr7_presence.repertoire_page import PAGE_SLOTS, RepertoirePage, ago, page_slots
from gr7_presence.settings_page import SettingsPage
from gr7_presence.stage import ASKING, DONE, FAILED, RUNNING, Stage, Status
from gr7_presence.stage_view import DONE_FOR, JUST_DONE, find_presets, parse_clock, tune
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
    """O botão "Deixar palco pronto", os recados dele e a metade "O palco" do quadro da música."""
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
        self.click("stage_make:a")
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
        with mock.patch("gr7_presence.stage_view.track_problem", return_value="stage_is_wav") as look:
            self.page.stage_view.set_file(self.song("a"), self.FILE)
            told = self.render().image.height
            self.render()
        look.assert_called_once_with(self.FILE)                     # uma vez por arquivo, e não a cada desenho
        self.page.stage_view.set_file(self.song("a"), r"D:\Faixas\Outra.mp3")
        self.assertGreater(told, self.render().image.height)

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
        self.page.filter = READY                                    # só o cartão de "b"; "a" fica no palco da página
        self.assertIn("hero:stage_button", self.keys())
        self.page.filter = "all"
        with mock.patch.object(self.stage, "prepare") as prepare:
            self.click("stage_button:a")
            prepare.assert_called_once_with(self.song("a"), False)
            self.stage.status = Status("a", RUNNING, "stage_preset")
            self.assertEqual([k for k in self.keys() if "stage_" in k], [])        # um por vez
            self.stage.status = Status("a", ASKING, "stage_ask")
            self.click("stage_swap:a")
            prepare.assert_called_with(self.song("a"), True)
        self.click("rep_cancel:a")
        self.assertIsNone(self.stage.status)
        self.assertIn("stage_button:a", self.keys())

    def says(self, status: Status, live: bool = False, hero: bool = False) -> tuple | None:
        self.stage.status = status
        for lang in ("pt", "en"):
            for width in (782, 1842):
                self.render(width, lang=lang)
        told = self.page.stage_view.says(self.song("a"), live, Translator("pt"), hero)
        return told and (told["text"], [key for _text, _action, key in told["buttons"]])

    def test_what_went_wrong(self):
        """O erro que se resolve no quadro leva a ele; os outros, a tentar de novo. "Fechar" devolve o cartão."""
        self.set_stage(preset="Riff Pesado")
        for text, first in (("stage_err_no_file", "rep_edit:a"), ("stage_err_no_preset", "rep_edit:a"), ("stage_is_wav", "rep_edit:a"),
                            ("stage_err_blocked", "stage_retry:a"), ("stage_err_other", "stage_retry:a")):
            with self.subTest(text):
                self.assertEqual(self.says(Status("a", FAILED, text))[1], [first, "stage_close:a"])
        with mock.patch.object(self.stage, "prepare") as prepare:
            self.click("stage_retry:a")
        prepare.assert_called_once_with(self.song("a"), False)
        self.click("stage_close:a")
        self.assertIn("stage_button:a", self.keys())
        self.stage.status = Status("a", FAILED, "stage_err_no_file")
        self.click("hero:rep_edit:a")
        self.assertEqual((self.page.open_id, self.stage.status), ("a", None))

    def test_a_long_message_makes_the_card_taller(self):
        self.set_stage(preset="Riff Pesado")
        height = self.render().height
        self.stage.status = Status("b", FAILED, "stage_err_no_file")
        self.assertEqual(self.render().height, height)
        self.stage.status = Status("b", FAILED, "stage_is_wav")
        self.assertGreater(self.render().height, height)

    def test_what_is_left_to_adjust(self):
        self.set_stage(file=self.FILE, speed=80, pitch=-2)
        now, left = time.time(), ("speed", "pitch")
        done = lambda age, left=left: Status("a", DONE, "stage_done", left, now - age)
        items = "Falta ajustar à mão no Tape Deck:\nvelocidade em 80\u00a0%, tom em\u00a0−2"
        self.assertEqual(self.says(done(60), True, True), (items, []))
        self.assertEqual(self.says(done(60, ()), True, True), ("Palco pronto.", []))
        self.assertIsNone(self.says(done(DONE_FOR + 1), True, True))              # não fica lembrando para sempre
        self.assertIsNone(self.says(done(1), True))                               # o cartão da música aberta só acende
        self.assertEqual(self.says(done(1)), ("Palco pronto.", []))               # e, até o programa ver que abriu, diz
        self.assertIsNone(self.says(done(JUST_DONE + 1)))

    def test_what_is_being_typed_goes_along(self):
        self.set_stage(file=self.FILE, repeat=REPEAT_PART, start=5, end=9)
        self.click("edit:a")
        self.field("end").on_change("0:20")
        with mock.patch.object(self.stage, "prepare") as prepare:
            self.click("hero:stage_button")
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
        self.assertEqual(tune(Setup("Riff", self.FILE, "", 80, -2, REPEAT_PART, 15, 30), Translator("pt")),
                         "80 %  ·  tom −2  ·  repete de 0:15 a 0:30")

    def test_icons_have_the_same_size(self):
        p, t = K.Painter(300, 60, 1.0), Translator("pt")
        with mock.patch.object(p, "icon") as icon:
            self.page.stage_view.draw_opens(p, 0, 0, 300, self.page.stage_view.opens(p, Setup(preset="Riff", file=self.FILE), 300, t))
        self.assertEqual([(c.args[0], c.args[3]) for c in icon.call_args_list], [("stack", 18), ("note", 18)])

    def test_what_the_button_opens(self):
        view, t, m = self.page.stage_view, Translator("pt"), K.Painter(1, 1, 1.0)
        opens = lambda w=370, **setup: [(icon, text or nothing, extra) for icon, text, nothing, extra in view.opens(m, Setup(**setup), w, t)]
        self.assertEqual(opens(), [("stack", "Sem palco ainda", "")])
        self.assertEqual(opens(preset="Riff"), [("stack", "Riff", ""), ("note", "Sem faixa", "")])
        self.assertEqual(opens(file=self.FILE, speed=80), [("stack", "Sem preset", ""), ("note", "Valsa.mp3", "  ·  80 %")])
        self.assertEqual(opens(200, file=self.FILE, speed=80, repeat=REPEAT_PART, end=9)[1:],
                         [("note", "Valsa.mp3", ""), ("", "", "80 %  ·  repete de 0:00 a 0:09")])       # não cabe ao lado: desce
        for link, name in (("https://www.youtube.com/watch?v=x", "Vídeo do YouTube"), ("https://youtu.be/x", "Vídeo do YouTube"),
                           ("https://notyoutube.com/x", "Vídeo"), ("https://exemplo.com/youtube.com", "Vídeo")):
            self.assertEqual(opens(video=link)[1], ("play", name, ""), link)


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
        self.state = (PresetInfo(name="Clean Cristalino"), Target("standalone", 1, 0.0), [], None)
        self.assertEqual(kind(), ("preset", "Maré Alta"))
        self.stage.tape.asleep = frozenset({"b"})                 # a faixa dela está esquecida no Tape Deck: não conta nem pelo preset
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
        self.assertNotIn("add_presets", self.keys())              # sem preset no palco, o "Usar" já faz isso
        self.page.stage_view._pick_preset(self.song("a"), "Riff de Garagem")
        self.click("add_presets")
        self.assertNotIn("add_presets", self.keys())              # já ligado: o botão some
        self.click("drop_presets:Riff Pesado")
        name, note = self.render().fields[:2]
        self.assertEqual((name.key, name.value, note.key), ("name:a", "Estrada de Terra", "note:a"))
        note.on_change("Em ré")
        self.assertEqual(self.song("a").note, "")                 # espera a pessoa parar de digitar
        self.page.focus_field(None)
        self.assertEqual(self.song("a"), Song("a", "Estrada de Terra", READY, ("Estrada de Terra",), ("Riff de Garagem", "Solo com Eco"),
                                              "Em ré", stage=Setup("Riff de Garagem")))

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

    def test_other_versions_say_what_they_are_for(self):
        """O título sozinho não foi entendido; e o preset, que só conta sem faixa, avisa isso quando está ali."""
        told = []
        self.rep.put(replace(self.song("a"), presets=()))
        with mock.patch.object(K.Painter, "paragraph", lambda p, x, y, text, *a: told.append(text) or 0):
            self.click("edit:a")
            self.render()
            self.assertIn("O tempo tocado com elas também soma aqui.", told)
            self.rep.put(replace(self.song("a"), presets=("Solo com Eco",)))
            told.clear()
            self.render()
        self.assertTrue([text for text in told if text.endswith("Um preset só conta sem faixa aberta no Tape Deck.")])

    def test_the_stage_is_not_repeated_in_what_counts_time(self):
        self.rep.put(replace(self.song("a"), stage=Setup("Riff Pesado", r"D:\Faixas\Estrada de Terra.mp3")))
        self.click("edit:a")
        self.assertEqual([k for k in self.keys() if k.startswith("drop_")], ["drop_stage_preset", "drop_stage_track"])
        self.click("drop_stage_track")                            # saiu do palco, mas o tempo dela continua contando
        self.assertIn("drop_tracks:Estrada de Terra", self.keys())

    def test_remove_from_the_card(self):
        self.click("delete:a")
        self.assertFalse({"edit:a", "stage_make:a"} & set(self.keys()))
        self.click("delete_cancel")
        self.assertEqual(len(self.rep.songs()), 2)
        self.click("delete:a")
        self.click("delete_do")
        self.assertEqual([s.id for s in self.rep.songs()], ["b"])

    def test_remove_from_the_form(self):
        self.click("edit:a")
        self.render().fields[1].on_change("Em ré")
        self.click("delete:a")
        self.assertEqual((self.page.open_id, self.song("a").note), ("a", "Em ré"))      # não joga fora o que foi escrito
        self.assertNotIn("save", self.keys())
        self.click("delete_cancel")
        self.assertIn("save", self.keys())
        self.click("delete:a")
        self.click("delete_do")
        self.assertIsNone(self.page.open_id)
        self.assertEqual([s.id for s in self.rep.songs()], ["b"])
        self.assertNotIn("add:Estrada de Terra", self.keys())     # não volta como faixa nova

    def test_double_click_on_delete_keeps_the_song(self):
        def at(x, y):
            return next(r for r in self.render().regions if r.x0 <= x < r.x1 and r.y0 <= y < r.y1)
        for form in (False, True):
            with self.subTest(form=form):
                if form:
                    self.click("edit:a")
                button = next(r for r in self.render().regions if r.key == "delete:a")
                x, y = (button.x0 + button.x1) / 2, (button.y0 + button.y1) / 2
                at(x, y).action()
                self.assertEqual(at(x, y).key, "delete_cancel")
                at(x, y).action()

    def test_cards_side_by_side(self):
        """Quantos cabem em cada largura, e o quadro no lugar do cartão, sem deixar buraco."""
        for i in range(5):
            self.rep.put(Song(f"n{i}", f"Outra {i}"))
        def edits(width):
            return [(r.y0, r.x0) for r in self.render(width).regions if r.key.startswith("edit:")]
        for width, cols in ((782, 2), (882, 2), (1042, 2), (1842, 4)):
            with self.subTest(width=width):
                self.assertEqual(sum(y == edits(width)[0][0] for y, _x in edits(width)), cols)
        order = [r.key for r in self.render().regions if r.key.startswith("edit:")]
        self.click(order[3])                                      # o segundo da segunda linha
        r = self.render()
        save = next(g for g in r.regions if g.key == "save")
        above = [g.key for g in r.regions if g.key.startswith("edit:") and g.y0 < save.y0]
        below = [g.key for g in r.regions if g.key.startswith("edit:") and g.y0 > save.y0]
        self.assertEqual((above, below), (order[:2], [order[2], *order[4:]]))

    def test_new_song_by_hand(self):
        self.click("new")
        self.assertFalse([k for k in self.keys() if k.startswith("delete:") and k not in ("delete:a", "delete:b")])
        self.assertFalse({"new", "add_tracks"} & set(self.keys()))
        self.playing(preset="Solo com Eco")
        self.click("stage_use_now")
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
            lit.reset_mock()
            self.state = None
            self.rep.put(replace(self.song("a"), stage=Setup("Riff Pesado")))
            self.render()
            self.assertEqual([c.args[5] for c in lit.call_args_list], ["save"])
            lit.reset_mock()
            self.page.open_id = None                              # nada aberto: a última música espera com o botão aceso
            self.render()
            self.assertEqual([c.args[5] for c in lit.call_args_list], ["hero:stage_button"])
            lit.reset_mock()
            self.page._new_song()                                 # o quadro da nova toma o lugar do palco
            self.render()
            self.assertEqual([c.args[5] for c in lit.call_args_list], ["save"])

    def test_new_song_left_without_a_name(self):
        self.click("new")
        self.page.flush()
        self.assertEqual(len(self.rep.songs()), 2)                # vazia: nada a guardar
        self.click("new")
        self.playing(preset="Solo com Eco")
        self.click("stage_use_now")
        self.page.flush()                                         # fechou a janela: o preset escolhido não se perde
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
        stage = Setup(f"{long} 0", rf"D:\Faixas\{long}.mp3", "", 80, -2, REPEAT_PART, 15, 30)
        self.rep.put(Song("c", long, tracks=(long, "Outra"), presets=tuple(f"{long} {i}" for i in range(4)), stage=stage))
        self.playing(long)
        for lang in ("pt", "en"):
            for width, scale, open_id in ((782, 1.0, "c"), (782, 1.0, None), (882, 1.25, "c"), (1042, 1.5, None), (1842, 1.0, "c"),
                                          (882, 2.0, None)):
                self.page.open_id = open_id
                with self.subTest(lang=lang, width=width, scale=scale, open_id=open_id):
                    r = self.render(width, scale, lang)
                    self.assertEqual(r.image.size, (round(width * scale), round(r.height * scale)))
                    for x0, y0, x1, y1 in ((b.x0, b.y0, b.x1, b.y1) for b in r.regions):
                        self.assertTrue(0 <= x0 < x1 <= width and 0 <= y0 < y1 <= r.height)

    def test_a_long_name_is_not_cut_early(self):
        """No palco, duas linhas antes das reticências; na pergunta, o corte é no nome, e o "?" fica."""
        drawn, real = [], K.Painter.text
        def text(p, x, top, s, style, anchor="l", max_w=None, color=None):
            drawn.append(p.fit(s, style, max_w) if max_w is not None else s)
            return real(p, x, top, s, style, anchor, max_w, color)
        name = "Uma Canção de Nome Bem Comprido"
        self.rep.put(replace(self.song("a"), name=name))
        with mock.patch.object(K.Painter, "text", text):
            self.render()
            two = [s for s in drawn if s and s != name and s in name and len(s) > 8]
            self.assertEqual(" ".join(two), name)
            self.rep.put(replace(self.song("a"), name=name * 3))
            for form in (False, True):
                self.page.open_id = "a" if form else None
                self.page._ask_remove("a")
                drawn.clear()
                self.render()
                ask = next(s for s in drawn if s.startswith("Apagar \"Uma"))
                self.assertTrue(ask.endswith("…\"?"), ask)
                self.page._ask_remove(None)

    def test_note_icon_only_on_songs_with_a_note(self):
        self.assertFalse([k for k in self.keys() if k.startswith("note:")])
        self.rep.put(replace(self.song("a"), note="Afinação em ré."))
        self.assertEqual([k for k in self.keys() if k.startswith("note:")], ["note:a"])
        self.assertIsNone(self.render().sheet)
        self.click("delete:a")                                    # a pergunta toma o lugar do cartão
        self.assertNotIn("note:a", self.keys())

    def test_note_opens_over_the_card(self):
        self.rep.put(replace(self.song("a"), note="Afinação em ré."))
        self.rep.put(replace(self.song("b"), note="Palhetar para baixo. " * 13))
        places = [(r.key, r.x0, r.y0) for r in self.render().regions]
        self.click("note:a")
        page = self.render()
        icon, sheet = next(r for r in page.regions if r.key == "note:a"), page.sheet
        self.assertEqual(sheet.key, icon.key)
        self.assertTrue(icon.toggle)
        self.assertTrue(icon.y1 < sheet.y < icon.y1 + 10 and sheet.x < icon.x0 and icon.x1 < sheet.x + sheet.w)
        self.assertEqual(places, [(r.key, r.x0, r.y0) for r in page.regions])      # os cartões não saem do lugar
        self.click("note:b")
        self.assertGreater(self.render().sheet.h, sheet.h)         # do tamanho do texto
        self.assertEqual(self.render().sheet.key, "note:b")
        self.click("note:b")
        self.assertIsNone(self.render().sheet)

    def test_note_of_the_last_card_fits_in_the_page(self):
        for song_id in ("a", "b"):
            self.rep.put(replace(self.song(song_id), note="Palhetar só para baixo. " * 11))
        for scale in (1.0, 1.5):
            before = self.render(782, scale)
            last = [r.key for r in before.regions if r.key.startswith("note:")][-1]
            next(r for r in before.regions if r.key == last).action()
            page = self.render(782, scale)
            self.assertGreaterEqual(page.height, page.sheet.y + page.sheet.h + 24)
            self.assertEqual(page.image.height, round(page.height * scale))
            self.assertEqual(page.image.width, before.image.width)
            self.click(last)
            self.assertEqual(self.render(782, scale).height, before.height)

    def test_note_closes_when_its_card_is_gone(self):
        self.rep.put(replace(self.song("a"), note="Afinação em ré."))
        self.click("note:a")
        self.page.set_filter(READY)
        self.assertIsNone(self.render().sheet)
        self.page.set_filter("all")
        self.assertIsNone(self.render().sheet)                    # voltou à lista, mas não reabre sozinha
        self.click("note:a")
        self.rep.put(replace(self.song("a"), note=""))
        self.assertIsNone(self.render().sheet)
        self.page.note_open = "a"
        self.page.on_show()
        self.assertIsNone(self.page.note_open)

    def test_note_closes_the_form(self):
        """Os campos de texto ficam por cima de qualquer desenho: com o quadro aberto, eles furariam o painel."""
        self.rep.put(replace(self.song("a"), note="Afinação em ré."))
        self.click("edit:b")
        self.page.type_in("name", "Maré Baixa")
        self.click("note:a")
        self.assertIsNone(self.page.open_id)
        self.assertEqual(self.song("b").name, "Maré Baixa")        # e o que foi digitado fica guardado
        self.assertEqual(self.render().sheet.key, "note:a")

    def test_dates(self):
        t = Translator("pt")
        says = {0: "hoje", 1: "ontem", 2: "há 2 dias", 6: "há 6 dias", 7: "há 1 semana", 13: "há 1 semana", 14: "há 2 semanas",
                29: "há 4 semanas", 30: "há 1 mês", 60: "há 2 meses", 364: "há 12 meses", 365: "há 1 ano", 800: "há 2 anos"}
        self.assertEqual({n: ago(date.fromordinal(TODAY.toordinal() - n), TODAY, t) for n in says}, says)


class PagesTest(Page):
    """Os cartões em páginas de duas fileiras: 2 x 2 na janela normal, 2 x 4 em tela cheia."""
    songs = tuple(Song(f"s{i:02}", f"Música {i:02}", READY if i % 2 else "learning", added=100.0 - i)
                  for i in range(11))
    sessions = ()

    def cards(self, width=882) -> list[str]:
        return [r.key[5:] for r in self.render(width).regions if r.key.startswith("edit:")]

    def pager(self, width=882) -> dict[str, float]:
        return {r.key: r.y0 for r in self.render(width).regions if r.key.startswith("page")}

    def test_four_per_page(self):
        self.assertEqual(self.cards(), ["s00", "s01", "s02", "s03"])
        self.assertEqual(list(self.pager()), ["page:1", "page:2", "page:3", "page_next"])      # na primeira, "Anterior" fica apagado
        height = self.render().height
        self.click("page_next")
        self.assertEqual(self.cards(), ["s04", "s05", "s06", "s07"])
        self.click("page:3")
        self.assertEqual(self.cards(), ["s08", "s09", "s10"])
        self.assertEqual(list(self.pager()), ["page_prev", "page:1", "page:2", "page:3"])
        self.assertEqual(self.render().height, height)             # com menos cartões, os botões não andam
        self.click("page_prev")
        self.assertEqual(self.cards()[0], "s04")

    def test_no_buttons_when_everything_fits_in_one(self):
        for song in self.rep.songs()[4:]:
            self.rep.remove(song.id)
        self.assertEqual(len(self.cards()), 4)
        self.assertFalse(self.pager())

    def test_full_screen_fits_eight(self):
        self.assertEqual(len(self.cards(1842)), 8)
        self.click("page:3")                                       # a janela cresce: fica na página que tem as mesmas músicas
        self.assertEqual(self.cards(1842), ["s08", "s09", "s10"])
        self.assertEqual(self.cards(), ["s08", "s09", "s10"])

    def test_buttons_go_where_the_eyes_are(self):
        """Em cima dos cartões se a página cabe na janela; se é preciso rolar, embaixo deles."""
        first_card = lambda: min(r.y0 for r in self.render().regions if r.key.startswith("edit:"))
        last_card = lambda: max(r.y1 for r in self.render().regions if r.key.startswith("edit:"))
        self.page.view_height = 640
        self.assertGreater(self.render().height, 640)
        self.assertGreater(self.pager()["page_next"], last_card())
        self.page.view_height = 1000
        self.assertLess(self.pager()["page_next"], first_card())
        fits = self.render().height
        self.assertLessEqual(fits, 1000)
        self.page.view_height = fits                               # cabe na conta certa, com os botões e tudo
        self.assertLess(self.pager()["page_next"], first_card())
        self.page.view_height = fits - 1
        self.assertGreater(self.pager()["page_next"], last_card())

    def test_a_whole_page_fits_the_default_window(self):
        """A janela padrão tem a altura de uma página cheia, com os botões em cima e o recado do momento no palco."""
        self.page.view_height = SIZE[1]
        self.rep.put(replace(self.song("s00"), tracks=("Valsa",), stage=Setup("Riff Pesado", r"D:\Faixas\Valsa.mp3", speed=80, pitch=-2)))
        self.playing("Valsa")
        for status in (None, Status("s00", RUNNING, "stage_opening"), Status("s00", ASKING, "stage_ask"),
                       Status("s00", DONE, "stage_done", ("speed", "pitch"), time.time() - 1)):
            self.stage.status = status
            for lang in ("pt", "en"):
                for scale in (1.0, 1.25, 1.5):
                    r = self.render(SIZE[0] - RAIL_W, scale, lang)
                    self.assertLessEqual(r.height, SIZE[1], (status, lang, scale))
                    top = {g.key: g.y0 for g in r.regions}
                    self.assertLess(top["page_next"], top["edit:s01"])

    def test_starts_again_from_the_first(self):
        for leave in (lambda: self.page.set_filter("all"), self.page.on_leave, self.page.go_home):
            self.click("page:3")
            leave()
            self.assertEqual(self.cards()[0], "s00")
        self.click("page:2")
        self.page.set_filter(READY)
        self.assertEqual(self.cards(), ["s01", "s03", "s05", "s07"])

    def test_the_last_song_of_a_page_is_deleted(self):
        self.rep.remove("s09")
        self.rep.remove("s10")
        self.click("page:3")
        self.assertEqual(self.cards(), ["s08"])
        self.click("delete:s08")
        self.click("delete_do")
        self.assertEqual(self.cards(), ["s04", "s05", "s06", "s07"])

    def test_the_form_stays_on_its_page(self):
        self.click("page:2")
        self.click("edit:s06")
        self.assertEqual(self.cards(), ["s04", "s05", "s07"])
        self.page.type_in("name", "Outro Nome")
        self.click("save")
        self.assertEqual(self.cards(), ["s04", "s05", "s06", "s07"])
        self.click("edit:s06")
        self.page.type_in("name", "Mais Um Nome")
        self.click("page_next")                                    # mudar de página fecha o quadro, com o que foi escrito
        self.assertIsNone(self.page.open_id)
        self.assertEqual(self.cards(), ["s08", "s09", "s10"])
        self.assertEqual(self.song("s06").name, "Mais Um Nome")
        self.page._open_song("s01")                                # aberta de outro lugar (o "Montar o palco" do alto)
        self.assertEqual(self.cards(), ["s00", "s02", "s03"])

    def test_goes_to_the_song_that_just_came_in(self):
        self.click("page:3")
        self.page._new_song()
        self.page.type_in("name", "Recém-chegada")
        self.click("save")
        new = next(s.id for s in self.rep.songs() if s.name == "Recém-chegada")
        self.assertIn(new, self.cards())
        self.click("page:3")                                       # e depois a pessoa anda livre
        self.assertNotIn(new, self.cards())
        self.page._add("Faixa Nova")
        self.assertIn(next(s.id for s in self.rep.songs() if s.name == "Faixa Nova"), self.cards())

    def test_many_pages(self):
        for pages in range(1, 15):
            for page in range(pages):
                slots = page_slots(page, pages)
                self.assertEqual(len(slots), min(pages, PAGE_SLOTS))
                shown = [n for n in slots if n is not None]
                self.assertEqual(shown, sorted(set(shown)))
                self.assertTrue({0, page, pages - 1, max(0, page - 1), min(pages - 1, page + 1)} <= set(shown), (page, pages, slots))
                for before, after in zip(slots, slots[1:]):        # o "…" só no lugar de quem falta
                    self.assertTrue(None in (before, after) or after == before + 1, slots)
        for i in range(60):
            self.rep.put(Song(f"x{i}", f"Mais {i}", added=1.0))
        for lang in ("pt", "en"):
            for scale in (1.0, 1.5):
                regions = self.render(782, scale, lang).regions
                self.assertFalse([r for r in regions if r.key == "page:…"])
                mine = sorted((r for r in regions if r.key.startswith("page")), key=lambda r: r.x0)
                self.assertTrue(all(a.x1 <= b.x0 for a, b in zip(mine, mine[1:])))
                self.assertTrue(24 <= mine[0].x0 and mine[-1].x1 <= 782 - 24)


class WindowTest(Page):
    def open_window(self, *others) -> tuple[tk.Tk, MainWindow]:
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        win = MainWindow(root, [self.page, *others], lambda: Translator("pt"), lambda: None)
        self.addCleanup(lambda: win.alive and win.close())
        root.update()
        win.render_page()
        return root, win

    def test_double_click_does_not_reach_what_comes_next(self):
        """"Guardar" fecha o quadro, e a página se rearruma: o segundo clique não pode cair no botão de outra música."""
        self.rep.put(replace(self.song("b"), stage=Setup("Clean Cristalino")))
        _root, win = self.open_window()
        hit = lambda key: next(r for r in win._page.regions if r.key == key)
        press = lambda x, y: win._view_press(mock.Mock(x=x, y=y))
        at = lambda r: (round((r.x0 + r.x1) / 2 * win.scale), round((r.y0 + r.y1) / 2 * win.scale))
        press(*at(hit("edit:a")))
        self.assertEqual(self.page.open_id, "a")
        win.render_page()
        same = at(hit("save"))
        press(*same)
        self.assertIsNone(self.page.open_id)
        did = mock.Mock()
        win._page = replace(win._page, regions=[K.Region(0, 0, 9999, 9999, did, "stage_button:b")])
        press(*same)
        did.assert_not_called()
        press(same[0] + 40, same[1])                              # em outro lugar, é outro clique
        did.assert_called_once_with()
        press(same[0] + 40, same[1])                              # e o mesmo botão atende todos ("+" várias vezes)
        self.assertEqual(did.call_count, 2)
        win._last_press = (None, 0.0, 0, 0)
        press(*same)
        self.assertEqual(did.call_count, 3)

    def test_click_on_the_tab_closes_the_form(self):
        """Com um cartão em edição, o ícone do Repertório na barra lateral volta para os cartões, sem perder o que foi escrito."""
        for i in range(12):
            self.rep.put(Song(f"n{i}", f"Outra {i}"))
        root, win = self.open_window()
        win.render_rail()
        tab = next(r for r in win._rail.regions if r.key == "repertoire")
        click = lambda: win._rail_click(mock.Mock(x=round((tab.x0 + tab.x1) / 2 * win.scale), y=round((tab.y0 + tab.y1) / 2 * win.scale)))
        self.page._open_song("a")
        win.render_page()
        self.page.type_in("name", "Estrada Nova")
        win.view.yview_moveto(1)
        click()
        self.assertIsNone(self.page.open_id)
        self.assertEqual(self.song("a").name, "Estrada Nova")
        self.assertEqual(win.view.canvasy(0), 0)
        self.assertFalse(win._entries)                            # os campos somem junto com o quadro
        self.assertIn("edit:a", [r.key for r in win._page.regions])

        self.page._ask_remove("a")                                # a pergunta de apagar também se desfaz, sem apagar
        click()
        self.assertIsNone(self.page._removing)
        self.song("a")

        before = len(self.rep.songs())
        self.page._new_song()                                     # nova e em branco: não fica nada para trás
        click()
        self.assertEqual((self.page.open_id, len(self.rep.songs())), (None, before))

    def test_coming_back_from_another_tab_closes_the_form(self):
        other = types.SimpleNamespace(key="other", icon="clock", label_key="nav_settings",
                                      render=lambda w, s, t: K.Rendered(Image.new("RGB", (round(w * s), 300), K.BG), 300, []))
        root, win = self.open_window(other)
        self.page._open_song("a")
        win.render_page()
        self.page.type_in("name", "Estrada Nova")
        win.show("other")
        win.show("repertoire")
        self.assertIsNone(self.page.open_id)
        self.assertEqual(self.song("a").name, "Estrada Nova")
        self.assertIn("edit:a", [r.key for r in win._page.regions])
        self.assertFalse(win._entries)
        self.page._new_song()
        self.page.type_in("name", "Outra Nova")                   # a música nova também fica, com o nome dela
        win.show("other")
        self.assertIsNone(self.page.open_id)
        self.assertIn("Outra Nova", [s.name for s in self.rep.songs()])
        for song in self.rep.songs():                             # apagou tudo nos Ajustes: nada volta sozinho
            self.rep.remove(song.id)
        self.config.update("repertoire", False)
        win.show("repertoire")
        self.assertFalse(self.rep.songs())

    def test_the_form_opens_in_sight(self):
        """O cartão pode estar no fim da janela: o quadro dele, bem mais alto, abre onde dá para ver."""
        for i in range(12):
            self.rep.put(Song(f"n{i}", f"Outra {i}"))
        root, win = self.open_window()
        order = [r.key for r in win._page.regions if r.key.startswith("edit:")]
        next(r for r in win._page.regions if r.key == order[-1]).action()
        end = time.time() + 2
        while win.view.canvasy(0) == 0 and time.time() < end:
            root.update()
        top = win.view.canvasy(0) / win.scale
        y0, y1 = self.page._form_at
        self.assertTrue(top <= y0 and y1 <= top + win.view.winfo_height() / win.scale + 1, (top, y0, y1))

    def test_turning_the_page_does_not_scroll(self):
        """Se é preciso rolar, os botões ficam embaixo: ao trocar de página, eles continuam na mão da pessoa."""
        for i in range(9):
            self.rep.put(Song(f"n{i}", f"Outra {i}", added=float(i)))
        root, win = self.open_window()
        win.win.geometry(f"{round(960 * win.scale)}x{round(600 * win.scale)}")
        root.update()
        win.render_page()
        self.assertAlmostEqual(self.page.view_height, win.view.winfo_height() / win.scale)
        win.view.yview_moveto(1)
        root.update()
        at, region = win.view.canvasy(0), lambda key: next(r for r in win._page.regions if r.key == key)
        self.assertGreater(at, 0)
        where = region("page_next")
        for page in (1, 2):
            win._last_press = (None, 0.0, 0, 0)
            win._view_press(mock.Mock(x=round((where.x0 + where.x1) / 2 * win.scale), y=round((where.y0 + where.y1) / 2 * win.scale - at)))
            win.render_page()
            self.assertEqual((self.page.first, win.view.canvasy(0)), (page * 4, at))
        self.assertEqual(region("page_prev").y0, where.y0)

    def test_write_in_the_window(self):
        root, win = self.open_window()
        self.page._new_song()
        root.update()
        key = f"name:{self.page.open_id}"
        entry = win._entries[key]
        # o cursor já está no nome; `page.focused` só muda se a janela estiver na frente das outras
        self.assertEqual(str(win.win.focus_lastfor()), str(entry.widget))
        entry.widget.event_generate("<FocusIn>")                  # atrás das outras, a janela não recebe o foco de verdade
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
