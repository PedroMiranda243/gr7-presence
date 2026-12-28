"""O repertório: guardar as músicas, o tempo de cada uma e o que o loop grava (só quando está ligado)."""
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from gr7_presence import files
from gr7_presence.app import PresenceApp
from gr7_presence.config import DEFAULTS, Config
from gr7_presence.detector import Target
from gr7_presence.gr7_state import PresetInfo, PresetReader
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.repertoire import (LEARNING, READY, REPEAT_PART, Repertoire, Setup, Song, clean_setup, clean_song, new_song, played,
                                     suggestions, top_songs)
from gr7_presence.stage import DONE, FAILED, OnStage, Status, loose
from gr7_presence.stats import Stats

TODAY = date(2026, 12, 26)
MIN = 60


def session(back: int, tracks: dict | None = None, songs: dict | None = None, hour: int = 20) -> dict:
    day = TODAY - timedelta(days=back)
    start = datetime(day.year, day.month, day.day, hour).timestamp()
    seconds = sum((tracks or {}).values()) + sum((songs or {}).values()) or 600
    return {"start": start, "end": start + seconds, "seconds": seconds, "days": {day.isoformat(): seconds},
            "presets": {}, "amps": {}, "mode": "standalone", **({"tracks": tracks} if tracks else {}),
            **({"songs": songs} if songs else {})}


class Files(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "repertorio.json"
        self.rep = Repertoire(self.path)

    def again(self) -> Repertoire:
        return Repertoire(self.path)


class SongsTest(Files):
    def test_saved_and_read_back(self):
        song = new_song("Estrada de Terra", ["Estrada de Terra"], now=100.0)
        self.rep.put(song)
        self.rep.put(Song(song.id, "Estrada", READY, ("Estrada de Terra", "Mais Lenta"), ("Riff Pesado",), "Em ré", 100.0))
        self.assertEqual(self.again().songs(), [Song(song.id, "Estrada", READY, ("Estrada de Terra", "Mais Lenta"),
                                                     ("Riff Pesado",), "Em ré", 100.0)])

    def test_a_track_belongs_to_one_song(self):
        a, b = new_song("A", ["Faixa 1", "Faixa 2"]), new_song("B")
        self.rep.put(a)
        self.rep.put(b)
        self.rep.put(Song(b.id, "B", tracks=("Faixa 2",)))
        self.assertEqual({s.name: s.tracks for s in self.rep.songs()}, {"A": ("Faixa 1",), "B": ("Faixa 2",)})

    def test_removed_song_does_not_come_back_as_a_suggestion(self):
        song = new_song("A", ["Faixa 1"])
        self.rep.put(song)
        self.rep.remove(song.id)
        self.assertEqual((self.again().songs(), self.again().ignored()), ([], {"Faixa 1"}))
        self.rep.put(new_song("B", ["Faixa 1"]))        # juntar de novo tira da lista das ignoradas
        self.assertEqual(self.again().ignored(), set())

    def test_preset_counts_only_when_linked_to_one_song(self):
        a, b = Song("a", "A", presets=("Riff", "Solo")), Song("b", "B", presets=("Solo",))
        self.rep.put(a)
        self.rep.put(b)
        self.assertEqual(self.rep.song_for_preset("Riff"), "a")
        self.assertIsNone(self.rep.song_for_preset("Solo"))
        self.assertIsNone(self.rep.song_for_preset("Outro"))
        self.assertIsNone(self.rep.song_for_preset(None))

    def test_wrong_types_are_dropped(self):
        self.assertIsNone(clean_song({"name": "sem id"}))
        self.assertIsNone(clean_song("texto"))
        self.assertEqual(clean_setup("texto"), Setup())
        good = {"preset": "P", "file": "C:/f.mp3", "video": "", "speed": 80, "pitch": -2, "repeat": REPEAT_PART, "start": 5.0, "end": 9.5}
        self.assertEqual(clean_setup(good), Setup("P", "C:/f.mp3", "", 80, -2, REPEAT_PART, 5.0, 9.5))
        self.assertEqual(clean_setup({"preset": 3, "file": None, "video": "arquivo://x", "speed": 900, "pitch": True, "repeat": "x",
                                      "start": "5", "end": float("nan")}), Setup())
        self.assertEqual(clean_setup({**good, "video": "https://a.b"}).video, "")      # os dois não: vale o arquivo
        self.assertEqual(clean_song({"id": "a", "name": 5, "status": "x", "tracks": ["F", 3, "F"], "presets": "P", "note": None,
                                     "added": True}), Song("a", "", LEARNING, ("F",)))


class DiskTest(Files):
    def test_broken_file_is_kept_aside_without_names_in_the_log(self):
        self.path.write_text('{"songs": "Nome Secreto"', encoding="utf-8")
        with self.assertLogs("gr7_presence.repertoire", "ERROR") as logs:
            rep = self.again()
        self.assertEqual(rep.songs(), [])
        self.assertNotIn("Secreto", "".join(logs.output))
        self.assertEqual(len(list(self.path.parent.glob("repertorio.corrompido-*.json"))), 1)

    def test_locked_file_is_never_overwritten(self):
        self.rep.put(new_song("Antiga"))
        with mock.patch.object(files, "read_text", side_effect=PermissionError("preso")):
            with self.assertLogs("gr7_presence.repertoire", "WARNING"):
                rep = self.again()
                rep.put(new_song("Nova"))
        self.assertEqual([s["name"] for s in json.loads(self.path.read_text(encoding="utf-8"))["songs"]], ["Antiga"])
        rep.now = lambda: rep._last_try + 61
        rep.save_if_due()                               # o loop tenta de novo, e as duas ficam
        self.assertEqual([s.name for s in self.again().songs()], ["Antiga", "Nova"])

    def test_full_disk_tries_again(self):
        with mock.patch.object(files, "write_text", side_effect=OSError("cheio")):
            with self.assertLogs("gr7_presence.repertoire", "WARNING"):
                self.rep.put(new_song("Nova"))
        self.rep.save_if_due()                          # ainda não passou 1 minuto
        self.assertFalse(self.path.exists())
        self.rep.now = lambda: self.rep._last_try + 61
        self.rep.save_if_due()
        self.assertEqual([s.name for s in self.again().songs()], ["Nova"])

    def test_replace_and_clear(self):
        self.rep.put(new_song("Nova"))
        self.rep.replace({"songs": [{"id": "a", "name": "Da Cópia"}, "lixo"], "ignored": ["F"]})
        self.assertEqual([s.name for s in self.again().songs()], ["Da Cópia"])
        with self.assertRaises(ValueError):
            self.rep.replace({"songs": None})
        self.rep.clear()
        self.assertEqual((self.again().songs(), self.again().ignored()), ([], set()))


class TimeTest(unittest.TestCase):
    def setUp(self):
        self.a = Song("a", "A", tracks=("Faixa 1", "Faixa 1 lenta"), presets=("Riff",))
        self.b = Song("b", "B")

    def test_tracks_and_presets_add_up(self):
        sessions = [session(9, {"Faixa 1": 10 * MIN, "Solta": 4 * MIN}), session(1, {"Faixa 1 lenta": 20 * MIN}),
                    session(0, {"Solta": 3 * MIN}, {"a": 5 * MIN, "apagada": 60}), session(0)]
        by_song, loose = played(sessions, [self.a, self.b], TODAY)
        a = by_song["a"]
        self.assertEqual((a.seconds, a.today, len(a.days), a.last_day), (35 * MIN, 5 * MIN, 3, TODAY))
        self.assertEqual((by_song["b"].seconds, by_song["b"].last_day), (0, None))
        self.assertEqual({n: (p.seconds, len(p.days)) for n, p in loose.items()}, {"Solta": (7 * MIN, 2)})

    def test_practice_day(self):
        """Às 2 h da manhã ainda é o dia anterior; a sessão que passa da virada divide o tempo de hoje."""
        late = session(0, {"Faixa 1": 10 * MIN}, hour=2)
        self.assertEqual(played([late], [self.a], TODAY, 4)[0]["a"].today, 0)
        self.assertEqual(played([late], [self.a], TODAY - timedelta(days=1), 4)[0]["a"].today, 10 * MIN)
        across = session(0, {"Faixa 1": 2 * 3600}, hour=3)       # das 3 h às 5 h, com a virada às 4 h
        self.assertAlmostEqual(played([across], [self.a], TODAY, 4)[0]["a"].today, 3600, delta=1)

    def test_suggestions(self):
        sessions = [session(5, {"Velha": 20 * MIN}), session(1, {"Curta": 4 * MIN, "Nova": 3 * MIN}),
                    session(0, {"Nova": 2 * MIN, "Chata": 60 * MIN})]
        loose = played(sessions, [], TODAY)[1]
        self.assertEqual([n for n, _p in suggestions(loose, {"Chata"})], ["Nova", "Velha"])

    def test_top_songs_in_a_period(self):
        sessions = [session(30, {"Faixa 1": 90 * MIN}), session(2, {"Faixa 1": 10 * MIN}), session(1, songs={"b": 15 * MIN})]
        songs = [self.a, self.b]
        self.assertEqual(top_songs(sessions, songs, None), [("A", 100 * MIN), ("B", 15 * MIN)])
        self.assertEqual(top_songs(sessions, songs, TODAY - timedelta(days=13)), [("B", 15 * MIN), ("A", 10 * MIN)])
        self.assertEqual(top_songs(sessions, songs, None, n=1), [("A", 100 * MIN)])


class SessionTest(unittest.TestCase):
    """O que a sessão guarda: `Stats.tick` com as faixas."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stats = Stats(Path(tmp.name) / "stats.json")
        self.stats.start(1_792_985_871.0, "standalone")
        self.at = self.stats._tick_at

    def tick(self, **kwargs):
        self.at += 20
        self.stats.tick("Riff", "Plex", self.at, **kwargs)

    def test_two_open_tracks_share_the_time(self):
        self.tick(tracks=("A",))
        self.tick(tracks=("A", "B"))
        self.tick(song="x")
        cur = self.stats.current
        self.assertEqual((cur["tracks"], cur["songs"], cur["seconds"]), ({"A": 30.0, "B": 10.0}, {"x": 20.0}, 60.0))

    def test_window_reads_while_the_loop_adds(self):
        self.tick(tracks=("A",))
        seen = self.stats.snapshot()[0]
        self.tick(tracks=("B",))
        self.assertEqual(seen["tracks"], {"A": 20.0})

    def test_forget(self):
        self.stats.sessions = [session(1, {"A": 600}, {"x": 60})]
        for _ in range(4):
            self.tick(tracks=("A",))
        self.stats.forget_songs()
        text = self.stats.path.read_text(encoding="utf-8")
        self.assertNotIn("tracks", text)
        self.assertNotIn("songs", text)
        self.assertEqual([s["seconds"] for s in json.loads(text)["sessions"]], [660, 80])      # o tempo tocado fica
        self.tick(tracks=("A",))                            # a sessão segue normalmente
        self.assertEqual(self.stats.current["tracks"], {"A": 20.0})


class LoopTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.config = Config(self.base / "config.json")
        self.app = PresenceApp(self.config, Stats(self.base / "stats.json"), PresetReader(self.base / "x.tle"),
                               PresetLibrary(self.base, extra_dirs=[]), live_state_path=self.base / "l.json")
        self.app.updates.due = lambda: False
        self.app.detector.find = lambda: Target("standalone", 999_999_999, 1_792_985_871.2)
        self.app.paused = True                       # sem Discord: na pausa, o tempo continua contando
        self.app.repertoire.put(Song("a", "A", presets=("Riff",)))

    def passed(self, preset="Riff", tracks=(), rack=None) -> tuple:
        self.app._current_state = lambda _t: (PresetInfo(name=preset) if preset else None, list(tracks), rack)
        with mock.patch.object(self.app.stats, "tick") as tick:
            self.app.tick()
        return tick.call_args.kwargs["tracks"], tick.call_args.kwargs.get("song")

    def test_off_by_default_and_no_name_goes_out(self):
        self.assertFalse(DEFAULTS["repertoire"])
        self.assertEqual(self.passed(tracks=["Nome Secreto"]), ((), None))
        self.assertEqual(self.passed(), ((), None))

    def test_on(self):
        self.config.update("repertoire", True)
        self.assertEqual(self.passed(tracks=["Faixa"]), (("Faixa",), None))       # com faixa, o preset não conta
        self.assertEqual(self.passed(), ((), "a"))
        self.assertEqual(self.passed(rack="scratch"), ((), None))                 # montado do zero: não é o preset
        self.assertEqual(self.passed(preset=None), ((), None))

    def test_the_song_on_stage_counts(self):
        """Com o vídeo no navegador não há faixa no Tape Deck: conta a música que o palco pronto deixou."""
        self.config.update("repertoire", True)
        self.app.stage._on_stage = OnStage("b", ("Riff",), (999_999_999, 1_792_985_871.2), frozenset({"Velha"}), 0.0)
        self.assertEqual(self.passed(), ((), "b"))                                # e não a "a", dona do preset
        self.assertEqual(self.passed(tracks=["Velha"]), ((), "b"))
        self.assertEqual(self.passed(preset=None, rack="scratch"), ((), "b"))     # mexeu no som: a música é a mesma
        self.assertEqual(self.passed(tracks=["Nova"]), (("Nova",), None))
        self.assertEqual(self.passed(), ((), "a"))

    def test_the_stage_tells_what_the_person_cannot_see(self):
        """O Guitar Rig fica na frente da janela: a falha e o que falta ajustar viram aviso do Windows."""
        notes = []
        self.app.on_note = lambda title, body: notes.append((title, body))
        self.app.repertoire.put(Song("a", "A", stage=Setup("Riff", "x.mp3", speed=80)))
        for status in (Status("a", DONE, "stage_done"), Status("a", DONE, "stage_done", ("speed",)),
                       Status("a", FAILED, "stage_err_open"), Status("outra", FAILED, "stage_err_open")):
            self.app.stage.on_end(status)
        self.assertEqual(notes, [("Palco pronto.", "Palco pronto. Falta ajustar à mão no Tape Deck: velocidade em 80\u00a0%."),
                                 ("O palco não ficou pronto", "O Guitar Rig não abriu.")])
        notes.clear()                             # um preset solto não é música nenhuma: só a falha vira aviso
        for status in (Status(loose("Riff").id, DONE, "stage_done"), Status(loose("Riff").id, FAILED, "stage_err_no_preset")):
            self.app.stage.on_end(status)
        self.assertEqual(notes, [("O preset não abriu", "Este preset não está mais no Guitar Rig.")])

    def test_names_never_reach_the_log(self):
        self.config.update("repertoire", True)
        with self.assertLogs("gr7_presence", "DEBUG") as logs:
            self.app._current_state = lambda _t: (PresetInfo(name="Riff"), ["Nome Secreto"], None)
            self.app.tick()
            self.app.repertoire.put(new_song("Nome Secreto", ["Nome Secreto"]))
            self.app.forget_songs()
        self.assertNotIn("Secreto", "\n".join(logs.output))

    def test_has_songs_and_forget(self):
        self.app.repertoire.clear()
        self.assertFalse(self.app.has_songs())
        self.app.stats.sessions = [session(1, {"Faixa": 600})]
        self.assertTrue(self.app.has_songs())
        copy_ = self.app.stage._keep(b"estado com o caminho de uma faixa")
        self.app.forget_songs()
        self.assertFalse(copy_.exists())
        self.assertFalse(self.app.has_songs())

    def test_backup_has_the_songs(self):
        self.app.stats.sessions = [session(1, {"Faixa": 600})]
        self.app.stats.save()
        copy_ = self.app.backups.make(force=True)
        self.app.forget_songs()
        self.app.restore(copy_.name)
        self.assertEqual([s.name for s in self.app.repertoire.songs()], ["A"])
        self.assertEqual(self.app.stats.sessions[0]["tracks"], {"Faixa": 600})

    def test_backup_from_before_the_songs_keeps_them(self):
        self.app.stats.sessions = [session(1)]
        self.app.stats.save()
        self.app.repertoire.path.unlink()
        copy_ = self.app.backups.make(force=True)
        self.app.restore(copy_.name)
        self.assertEqual([s.name for s in self.app.repertoire.songs()], ["A"])


if __name__ == "__main__":
    unittest.main()
