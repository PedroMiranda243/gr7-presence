"""O palco pronto: abrir o Guitar Rig já com tudo, trocar com ele aberto, e de quem é o tempo depois."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from gr7_presence import stage as S
from gr7_presence.detector import Target
from gr7_presence.gr7_edit import Deck, _rack_text, split_blocks
from gr7_presence.gr7_state import parse_buffer
from gr7_presence.i18n import STRINGS, Translator
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.repertoire import REPEAT_ALL, REPEAT_PART, Setup, Song
from gr7_presence.stage import ASKING, DONE, FAILED, RUNNING, Stage, Status, make_deck, status_text
from tests.sinteticos import FUNK, RIFF, full_preset, full_rack, state_tle

PID, STARTED = 777, 1000.0


class FakeWindow:
    """A janela do Guitar Rig; o que o palco pede fica em `did`."""
    log: list = []
    on_screen = "Outro"
    dirty = False
    still_same = False
    opens = True
    track_opens = True
    deck_reads = (100, 0)
    fails: str | None = None

    def __init__(self, pid, library):
        self.pid = pid
        self.reader = mock.Mock()

    def did(self, *what):
        type(self).log.append(what)
        if self.fails == what[0]:
            raise S.StageError(f"stage_err_{what[0]}")

    wait_window = responding = lambda self, *_a: self.opens
    wait = staticmethod(lambda test, limit, step=0.2: test())
    has_open = lambda self, path: self.track_opens
    preset = lambda self: self.on_screen
    unsaved = lambda self: self.dirty
    untouched = lambda self: self.still_same
    bring = lambda self: self.did("bring")
    load_preset = lambda self, name: self.did("preset", name)
    load_track = lambda self, path: self.did("track", Path(path).name)

    def set_deck(self, loop):
        self.did("deck", loop)
        return self.deck_reads


class StageCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.track = self.dir / "Estrada de Terra.mp3"
        self.track.write_bytes(b"x")
        (self.dir / "presets").mkdir()
        (self.dir / "presets" / f"{FUNK['name']}.ngrr").write_bytes(full_preset())
        saved = full_rack("salvo", ["Van 51"])
        (self.dir / "presets" / f"{RIFF['name']}.ngrr").write_bytes(full_preset(RIFF, saved))      # o do estado, já salvo
        self.state = self.dir / "LastEditBuffer.tle"
        self.state.write_bytes(state_tle())
        self.stage = Stage(PresetLibrary(self.dir / "nada", [self.dir / "presets"]), self.dir / "guitar-rig", self.state)
        self.ended: list[Status] = []
        self.stage.on_end = self.ended.append
        self.window = type("Window", (FakeWindow,), {"log": []})
        self.running = None
        self.opened: list[str] = []
        self.proc = mock.Mock(pid=PID)
        self.proc.poll.return_value = None
        for name, value in (("GuitarRigWindow", self.window), ("running", lambda: self.running), ("_started", lambda _pid: STARTED),
                            ("find_exe", lambda: self.dir / "Guitar Rig 7.exe"), ("duration", lambda _p: 60.0)):
            patch = mock.patch.object(S, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        for target, value in (("subprocess.Popen", mock.Mock(return_value=self.proc)), ("webbrowser.open", self.opened.append),
                              ("live.loaded_tracks", lambda _pid: [])):
            patch = mock.patch(f"gr7_presence.stage.{target}", value)
            patch.start()
            self.addCleanup(patch.stop)

    def song(self, **setup) -> Song:
        return Song("a", "Estrada", presets=("Riff Pesado",), stage=Setup(**{"preset": FUNK["name"], **setup}))

    def run_stage(self, song: Song, force: bool = False) -> Status:
        """Sem a thread, para o teste ver o fim na hora."""
        self.stage._run(song, force)
        return self.stage.status


class ClosedTest(StageCase):
    def test_opens_ready(self):
        status = self.run_stage(self.song(file=str(self.track), speed=80, pitch=-2, repeat=REPEAT_PART, start=15, end=30))
        self.assertEqual((status.state, status.text, status.left), (DONE, "stage_done", ()))
        info = parse_buffer(self.state.read_bytes())
        self.assertEqual(info.name, FUNK["name"])
        copies = list((self.dir / "guitar-rig").iterdir())
        self.assertEqual([c.read_bytes() for c in copies], [state_tle()])      # o de antes, guardado
        self.assertEqual(self.window.log, [])                                  # nada a fazer na janela
        self.assertEqual(list(self.dir.glob("*.tmp")), [])

    def test_asks_before_losing_a_sound_that_is_nowhere_else(self):
        changed = state_tle(rack=full_rack("mexido", ["Van 51", "Delay Man"]))
        self.state.write_bytes(changed)
        status = self.run_stage(self.song())
        self.assertEqual((status.state, status.text), (ASKING, "stage_ask_closed"))
        self.assertEqual(self.state.read_bytes(), changed)
        S.subprocess.Popen.assert_not_called()
        self.assertEqual(self.run_stage(self.song(), force=True).state, DONE)
        self.assertEqual([c.read_bytes() for c in (self.dir / "guitar-rig").iterdir()], [changed])

    def test_sound_of_a_deleted_preset_is_asked_and_an_empty_rack_is_not(self):
        (self.dir / "presets" / f"{RIFF['name']}.ngrr").unlink()
        self.assertEqual(self.run_stage(self.song()).text, "stage_ask_closed")
        self.state.write_bytes(state_tle(rack=full_rack("vazio", [])))
        self.assertEqual(self.run_stage(self.song()).state, DONE)

    def test_only_a_track_keeps_the_sound(self):
        self.state.write_bytes(state_tle(rack=full_rack("mexido", ["Van 51", "Delay Man"])))
        self.assertEqual(self.run_stage(self.song(preset="", file=str(self.track))).state, DONE)
        self.assertEqual(parse_buffer(self.state.read_bytes()).chain, ["Van 51", "Delay Man"])

    def test_keeps_the_last_copies(self):
        folder = self.dir / "guitar-rig"
        folder.mkdir()
        for i in range(7):
            (folder / f"LastEditBuffer-2026-01-0{i + 1}-000000.tle").write_bytes(b"x")
        self.run_stage(self.song())
        left = sorted(p.name for p in folder.iterdir())
        self.assertEqual((len(left), left[0]), (S.COPIES, "LastEditBuffer-2026-01-04-000000.tle"))

    def test_unknown_state_goes_through_the_window(self):
        good = state_tle()
        broken = good[:200] + b"\xff" * 40 + good[240:]             # um bloco que não abre
        for state in (b"outra coisa", broken, state_tle(rack="<rack>"), None):
            self.window.log.clear()
            self.state.unlink(missing_ok=True)
            if state:
                self.state.write_bytes(state)
            with self.subTest((state or b"")[:12]), self.assertLogs("gr7_presence.stage", "WARNING"):
                self.assertEqual(self.run_stage(self.song(file=str(self.track))).state, DONE)
            self.assertEqual([w[0] for w in self.window.log], ["bring", "preset", "track", "deck"])
            self.assertEqual(self.state.read_bytes() if state else self.state.exists(), state or False)

    def test_track_that_did_not_open_is_tried_in_the_window(self):
        self.window.track_opens = False
        self.window.on_screen = FUNK["name"]
        self.run_stage(self.song(file=str(self.track)))
        self.assertEqual([w[0] for w in self.window.log], ["bring", "track", "deck"])

    def test_a_crash_puts_the_state_back(self):
        self.proc.poll.return_value = 1
        self.window.opens = False
        self.assertEqual(self.run_stage(self.song()).text, "stage_err_open")
        self.assertEqual(self.state.read_bytes(), state_tle())

    def test_missing_things_stop_before_touching_anything(self):
        for setup, key in (({"preset": "Apagado"}, "stage_err_no_preset"), ({"file": str(self.dir / "sumiu.mp3")}, "stage_err_no_file")):
            with self.subTest(key):
                status = self.run_stage(self.song(**setup))
                self.assertEqual((status.state, status.text), (FAILED, key))
        with mock.patch.object(S, "find_exe", return_value=None):
            self.assertEqual(self.run_stage(self.song()).text, "stage_err_no_gr7")
        self.assertEqual(self.state.read_bytes(), state_tle())
        self.assertFalse((self.dir / "guitar-rig").exists())

    def test_without_a_copy_the_state_is_not_touched(self):
        (self.dir / "guitar-rig").write_bytes(b"")            # um arquivo no lugar da pasta: a cópia falha
        with self.assertLogs("gr7_presence.stage", "WARNING"):
            self.run_stage(self.song())
        self.assertEqual(self.state.read_bytes(), state_tle())


class OpenTest(StageCase):
    def setUp(self):
        super().setUp()
        self.running = (PID, STARTED)

    def test_changes_live(self):
        status = self.run_stage(self.song(file=str(self.track), repeat=REPEAT_ALL))
        self.assertEqual((status.state, status.left), (DONE, ()))
        self.assertEqual(self.window.log, [("bring",), ("preset", FUNK["name"]), ("track", "Estrada de Terra.mp3"), ("deck", True)])
        self.assertEqual(self.state.read_bytes(), state_tle())      # com ele aberto, o arquivo não importa
        S.subprocess.Popen.assert_not_called()

    def test_tells_what_is_left(self):
        self.window.deck_reads = (80, None)                         # a velocidade já estava certa; o tom não deu para ler
        song = self.song(file=str(self.track), speed=80, pitch=-2, repeat=REPEAT_PART, start=65, end=90)
        status = self.run_stage(song)
        self.assertEqual(status.left, ("pitch", "part"))
        self.assertEqual(status_text(status, song.stage, Translator("pt")),
                         "Palco pronto. Falta ajustar à mão no Tape Deck: tom em\u00a0−2, repetir de 1:05 a 1:30.")
        self.window.deck_reads = (80, 0)                            # sobrou da música anterior
        self.assertEqual(self.run_stage(self.song(file=str(self.track))).left, ("speed",))

    def test_asks_before_losing_changes(self):
        self.window.dirty = True
        self.assertEqual(self.run_stage(self.song()).state, ASKING)
        self.assertEqual((self.window.log, self.ended), ([("bring",)], []))
        self.stage.dismiss()
        self.assertIsNone(self.stage.status)
        self.assertEqual(self.run_stage(self.song(), force=True).state, DONE)

    def test_the_mark_that_comes_with_opening_is_not_asked(self):
        """O asterisco aparece ao abrir; sem ninguém ter mexido e com o som igual ao do preset, não há o que perder."""
        self.window.dirty = self.window.still_same = True
        self.window.on_screen = RIFF["name"]
        self.assertEqual(self.run_stage(self.song()).state, DONE)
        for state, name in ((state_tle(rack=full_rack("mexido", ["Van 51", "Delay Man"])), RIFF["name"]),     # já abriu mexido
                            (state_tle(), "Outro"), (b"estragado", RIFF["name"])):
            self.state.write_bytes(state)
            self.window.on_screen = name
            with self.subTest(name, state=state[:9]):
                self.assertEqual(self.run_stage(self.song()).text, "stage_ask")

    def test_same_preset_is_not_asked(self):
        self.window.dirty, self.window.on_screen = True, FUNK["name"]
        self.assertEqual(self.run_stage(self.song(file=str(self.track))).state, DONE)
        self.assertNotIn("preset", [w[0] for w in self.window.log])

    def test_stops_where_it_failed(self):
        self.window.fails = "track"
        status = self.run_stage(self.song(file=str(self.track), video=""))
        self.assertEqual((status.state, status.text, self.ended), (FAILED, "stage_err_track", [status]))
        self.assertIsNone(self.stage._on_stage)

    def test_a_track_with_the_wrong_ending_is_explained(self):
        """Um .wav chamado .mp3: o Tape Deck recusa, e sem a explicação a pessoa não tem como saber por quê."""
        self.track.write_bytes(b"RIFF\0\0\0\0WAVEfmt ")
        self.window.fails = "track"
        status = self.run_stage(self.song(file=str(self.track)))
        self.assertEqual((status.state, status.text), (FAILED, "stage_is_wav"))
        says = status_text(status, Setup(), Translator("pt"))
        self.assertTrue(says.startswith(STRINGS["pt"]["stage_err_track"]) and ".wav" in says, says)

    def test_needs_the_screen_reading(self):
        window = self.window
        class NoOcr(window):
            def __init__(self, pid, library):
                super().__init__(pid, library)
                self.reader.ocr.available = False
        with mock.patch.object(S, "GuitarRigWindow", NoOcr):
            self.assertEqual(self.run_stage(self.song()).text, "stage_err_no_ocr")

    def test_the_log_has_no_names(self):
        self.window.fails = "preset"
        with self.assertLogs("gr7_presence.stage") as logs, mock.patch.object(
                self.window, "bring", side_effect=OSError(f"não abriu {self.track}")):
            self.assertEqual(self.run_stage(self.song(file=str(self.track))).text, "stage_err_other")
        self.window.fails = None
        with self.assertLogs("gr7_presence.stage") as more:
            self.run_stage(self.song(file=str(self.track)))
        text = "\n".join(logs.output + more.output)
        self.assertNotIn("Estrada", text)
        self.assertNotIn(FUNK["name"], text)

    def test_one_at_a_time(self):
        self.stage.status = Status("b", RUNNING, "stage_preset")
        with mock.patch.object(S.threading, "Thread") as thread:
            self.stage.prepare(self.song())
            self.stage.dismiss()
            thread.assert_not_called()
            self.assertEqual(self.stage.status.song, "b")
            self.stage.status = None
            self.stage.prepare(self.song())
            thread.return_value.start.assert_called_once()
        self.assertEqual(self.stage.status, Status("a", RUNNING, "stage_checking"))


class LooseTest(StageCase):
    """Um preset sem música: o "Tocar" das Estatísticas e o preset do dia."""

    def deck(self) -> str:
        rack = _rack_text(next(content for _v, kind, content in split_blocks(self.state.read_bytes())[1] if kind == b"tsrp"))
        return rack.split('name="TapeDeck 1">')[1].split("</fix-component>")[0]

    def test_closed_keeps_the_track_of_the_person(self):
        self.run_stage(self.song(file=str(self.track), speed=80))
        before = self.deck()
        self.assertIn("Estrada de Terra", before)
        self.assertEqual(self.run_stage(S.loose(RIFF["name"]), force=True).state, DONE)
        self.assertEqual(self.deck(), before)
        self.assertEqual(parse_buffer(self.state.read_bytes()).name, RIFF["name"])

    def test_live(self):
        self.running = (PID, STARTED)
        self.window.dirty = True
        self.assertEqual(self.run_stage(S.loose(FUNK["name"])).state, ASKING)      # pergunta antes, como o palco
        self.assertEqual(self.run_stage(S.loose(FUNK["name"]), force=True).state, DONE)
        self.assertEqual(self.window.log, [("bring",), ("bring",), ("preset", FUNK["name"])])

    def test_nobody_gets_the_time(self):
        self.running = (PID, STARTED)
        self.run_stage(self.song(video="https://www.youtube.com/watch?v=exemplo"))
        self.assertIsNotNone(self.stage._on_stage)
        self.run_stage(S.loose(FUNK["name"]))
        self.assertIsNone(self.stage._on_stage)

    def test_what_it_says(self):
        t = Translator("pt")
        status = self.run_stage(S.loose("Sumiu"))
        self.assertEqual((status.state, S.loose_text(status, t)), (FAILED, "Este preset não está mais no Guitar Rig."))
        source = Path(S.__file__).read_text(encoding="utf-8") + Path(S.__file__).with_name("gr7_window.py").read_text(encoding="utf-8")
        for key in ("stage_checking", "stage_opening", "stage_preset", "stage_done", "stage_ask", "stage_ask_closed", "stage_err_no_ocr",
                    "stage_err_no_gr7", "stage_err_open", "stage_err_preset", "stage_err_closed", "stage_err_no_preset", "stage_err_other"):
            self.assertIn(key, source)
            says = S.loose_text(Status("preset:x", FAILED, key), t).lower()
            self.assertFalse("música" in says or "palco" in says, says)


class VideoTest(StageCase):
    URL = "https://www.youtube.com/watch?v=exemplo"

    def setUp(self):
        super().setUp()
        self.running = (PID, STARTED)
        self.target = Target("standalone", PID, STARTED)

    def ready(self, tracks=(), **setup):
        with mock.patch.object(S.live, "loaded_tracks", lambda _pid: list(tracks)):
            self.run_stage(self.song(video=self.URL, **setup))
        self.now = time.time() + 1

    def playing(self, preset, tracks=(), owner=None, target=None, seen=None):
        return self.stage.playing(target or self.target, preset, list(tracks), owner, seen or self.now)

    def test_opens_the_video_last(self):
        self.window.fails = "preset"
        self.ready()
        self.assertEqual(self.opened, [])                      # o preset falhou: nada de vídeo por cima do aviso
        self.window.fails = None
        self.ready()
        self.assertEqual(self.opened, [self.URL])

    def test_counts_for_the_song_on_stage(self):
        self.ready()
        self.assertEqual(self.playing(FUNK["name"]), ([], "a"))
        self.assertEqual(self.playing(None), ([], "a"))                 # não deu para ler o preset
        self.assertEqual(self.playing("Solto"), ([], None))             # um preset que não é dela: foi tocar outra coisa
        self.assertEqual(self.playing("Riff Pesado", owner="b"), ([], "a"))     # dividido com outra, mas é dela também
        self.assertEqual(self.playing("Do Outro", owner="b"), ([], "b"))
        self.assertEqual(self.playing(FUNK["name"]), ([], "a"))         # de volta ao preset dela, continua

    def test_a_video_without_presets_stays_until_another_song(self):
        with mock.patch.object(S.live, "loaded_tracks", lambda _pid: []):
            self.run_stage(Song("a", "Estrada", stage=Setup(video=self.URL)))
        self.now = time.time() + 1
        self.assertEqual(self.playing("Solto"), ([], "a"))              # sem preset nenhum, não dá para dizer que não é dela
        self.assertEqual(self.playing("Do Outro", owner="b"), ([], "b"))
        self.assertEqual(self.playing("Solto"), ([], None))

    def test_play_on_the_track_left_from_before_takes_over(self):
        self.stage.tape.counting(["Velha"], True, "Riff Pesado", {}, time.time() - 5)      # tocando quando a pessoa clicou
        self.ready(tracks=["Velha"])
        self.stage.tape.counting(["Velha"], True, FUNK["name"], {}, self.now)
        self.assertEqual(self.playing(FUNK["name"], ["Velha"]), ([], "a"))                 # ainda é o play de antes
        self.stage.tape.counting(["Velha"], False, FUNK["name"], {}, self.now + 5)
        self.stage.tape.counting(["Velha"], True, FUNK["name"], {}, self.now + 10)
        self.assertEqual(self.playing(FUNK["name"], ["Velha"], seen=self.now + 10), (["Velha"], None))

    def test_the_preset_of_a_song_with_a_forgotten_track_does_not_count(self):
        self.now = time.time()
        self.stage.tape.asleep = frozenset({"b"})
        self.assertEqual(self.playing("Do Outro", owner="b"), ([], None))
        self.assertEqual(self.playing("Do Outro", owner="c"), ([], "c"))                   # o de outra música, sim

    def test_the_track_left_from_before_does_not_count(self):
        self.ready(tracks=["Velha"])
        self.assertEqual(self.playing(FUNK["name"], ["Velha"]), ([], "a"))
        self.assertEqual(self.playing(FUNK["name"], ["Velha", "Nova"]), (["Velha", "Nova"], None))

    def test_ends_when_guitar_rig_closes(self):
        self.ready()
        again = Target("standalone", PID, STARTED + 500)
        self.assertEqual(self.playing(FUNK["name"], owner="b", target=again), ([], "b"))
        self.assertIsNone(self.stage._on_stage)

    def test_what_was_read_before_does_not_count(self):
        """O loop leu a tela antes da troca e só agora pergunta: o preset antigo não tira a música do palco."""
        self.ready()
        self.assertEqual(self.playing("Do Outro", owner="b", seen=1.0), ([], "b"))
        self.assertEqual(self.playing(FUNK["name"]), ([], "a"))

    def test_the_window_only_looks(self):
        self.ready()
        self.assertEqual(self.stage.playing(self.target, "Do Outro", [], "b"), ([], "b"))
        self.assertEqual(self.playing(FUNK["name"]), ([], "a"))

    def test_a_song_with_a_track_needs_none_of_this(self):
        self.ready()
        self.run_stage(self.song(file=str(self.track)))
        self.assertEqual(self.playing(FUNK["name"], ["Estrada de Terra"]), (["Estrada de Terra"], None))


class DeckTest(unittest.TestCase):
    def test_section(self):
        setup = Setup(file="x.mp3", speed=90, repeat=REPEAT_PART, start=15, end=30)
        self.assertEqual(make_deck(setup, lambda _p: 60.0), (Deck("x.mp3", 90, 0, True, 0.25, 0.5), ()))
        for end in (0, 10, 500):                               # sem fim, antes do começo ou depois da faixa: vai até o fim
            deck, left = make_deck(Setup(file="x.mp3", repeat=REPEAT_PART, start=15, end=end), lambda _p: 60.0)
            self.assertEqual((deck.start, deck.end, left), (0.25, 1.0, ()))
        for length in (None, 10.0):                            # duração desconhecida, ou o trecho começa depois do fim
            self.assertEqual(make_deck(setup, lambda _p: length), (Deck("x.mp3", 90, 0, False), ("part",)))

    def test_no_file(self):
        self.assertEqual(make_deck(Setup("Riff"), lambda _p: None), (Deck(), ()))

    def test_length_of_a_real_file(self):
        import wave
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "três segundos.wav"
            with wave.open(str(path), "wb") as out:
                out.setnchannels(1), out.setsampwidth(2), out.setframerate(8000)
                out.writeframes(b"\0\0" * 24000)
            self.assertAlmostEqual(S.duration(str(path)) or 3.0, 3.0, delta=0.1)     # sem tocador na CI: None
            self.assertIsNone(S.duration(str(path.with_name("não existe.wav"))))

    def test_what_a_track_is_inside(self):
        aac, video = b"\xff\xf1\x50\x80", b"\0\0\0\x20ftypM4A "
        cases = (("a.wav", b"RIFF\0\0\0\0WAVE", None), ("a.mp3", b"RIFF\0\0\0\0WAVE", "wav"), ("a.WAV", b"RIFF\0\0\0\0WAVE", None),
                 ("a.mp3", b"ID3\x04", None), ("a.mp3", b"\xff\xfb\x90\x64", None), ("a.wav", b"ID3\x04", "mp3"),
                 ("a.aiff", b"FORM\0\0\0\0AIFC", None), ("a.mp3", b"FORM\0\0\0\0AIFF", "aif"), ("a.mp3", video, "other"),
                 ("a.mp3", aac, "other"), ("a.mp3", b"OggS", "other"), ("a.mp3", b"", None), ("a.mp3", b"nada que eu conheca", None))
        with tempfile.TemporaryDirectory() as tmp:
            for name, content, kind in cases:
                path = Path(tmp) / name
                path.write_bytes(content)
                with self.subTest(name, content=content[:12]):
                    self.assertEqual(S.track_problem(str(path)), kind and f"stage_is_{kind}")
            self.assertIsNone(S.track_problem(str(Path(tmp) / "sumiu.mp3")))

    def test_every_message_exists(self):
        import re
        source = "".join((Path(S.__file__).with_name(n)).read_text(encoding="utf-8") for n in ("stage.py", "gr7_window.py", "stage_view.py", "app.py"))
        keys = set(re.findall(r'"(stage_[a-z0-9_]*[a-z0-9])"', source)) | {f"stage_is_{kind}" for kind in ("wav", "mp3", "aif", "other")}
        self.assertGreater(len(keys), 30)
        for lang, strings in STRINGS.items():
            self.assertEqual(sorted(k for k in keys if k not in strings), [], lang)


if __name__ == "__main__":
    unittest.main()
