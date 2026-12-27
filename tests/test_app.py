import copy
import tempfile
import unittest
from datetime import date, datetime, timedelta
from unittest import mock
from pathlib import Path

from gr7_presence.app import PresenceApp
from gr7_presence.config import DEFAULTS
from gr7_presence.detector import Target
from gr7_presence.gr7_state import PresetInfo, PresetReader
from gr7_presence.live import LiveReading
from gr7_presence.presence import build_cards
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.repertoire import Song
from gr7_presence.stats import Stats


class FakeConfig(dict):
    def __getitem__(self, key):
        return self.get(key, DEFAULTS.get(key))

    def reload_if_changed(self):
        return False


class LiveStateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), Stats(base / "stats.json"),
                               PresetReader(base / "nao-existe.tle"), PresetLibrary(base, extra_dirs=[]),
                               live_state_path=base / "live_state.json")
        self.target = Target("standalone", 20744, 1_792_985_871.2)

    def tearDown(self):
        self.tmp.cleanup()

    def test_recall_same_run(self):
        self.app._remember_live(self.target, "IVP Bass")
        self.assertEqual(self.app._recall_live(self.target), ("IVP Bass", False))
        self.app._remember_live(self.target, "RTM2 Power", cleared=True)
        self.assertEqual(self.app._recall_live(self.target), ("RTM2 Power", True))

    def test_ignore_other_run(self):
        self.app._remember_live(self.target, "IVP Bass")
        reopened = Target("standalone", 20744, self.target.started_at + 600)   # GR7 reaberto
        self.assertEqual(self.app._recall_live(reopened), (None, False))
        self.assertEqual(self.app._recall_live(Target("standalone", 1, self.target.started_at)), (None, False))

    def test_missing_file(self):
        self.assertEqual(self.app._recall_live(self.target), (None, False))

    def test_strange_file(self):
        for text in ("[]", "null", '{"pid": 20744, "started_at": null}', "{estragado"):
            self.app.live_state_path.write_text(text, encoding="utf-8")
            self.assertEqual(self.app._recall_live(self.target), (None, False), text)


class FakeLive:
    def __init__(self, readings):
        self.readings = list(readings)

    def read(self, pid):
        return self.readings.pop(0)


class RackStateTest(unittest.TestCase):
    """Clear Rack mantém o nome do preset no topo; o programa precisa perceber pelo rack vazio."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), Stats(base / "stats.json"),
                               PresetReader(base / "nao-existe.tle"), PresetLibrary(base, extra_dirs=[]),
                               live_state_path=base / "live_state.json")
        self.target = Target("standalone", 999_999_999, 1_792_985_871.2)   # pid inexistente: sem Tape Deck

    def tearDown(self):
        self.tmp.cleanup()

    def states(self, readings):
        self.app.live = FakeLive(readings)
        out = []
        for _ in readings:
            preset, _tracks, rack_state = self.app._current_state(self.target)
            out.append((preset.name if preset else None, rack_state))
        return out

    def test_clear_build_and_load_another(self):
        self.assertEqual(self.states([
            LiveReading("RTM2 Power", False),   # preset normal
            LiveReading("RTM2 Power", True),    # Clear Rack (o nome continua)
            None,                               # minimizado: mantém o estado
            LiveReading("RTM2 Power", False),   # efeitos adicionados depois de limpar
            LiveReading("Auto Rhythm", False),  # outro preset carregado
        ]), [("RTM2 Power", None), ("RTM2 Power", "empty"), ("RTM2 Power", "empty"),
             ("RTM2 Power", "scratch"), ("Auto Rhythm", None)])

    def test_cleared_state_survives_restart(self):
        self.states([LiveReading("RTM2 Power", True)])
        self.assertEqual(self.app._recall_live(self.target), ("RTM2 Power", True))


class AchievementsInTheLoopTest(unittest.TestCase):
    """O loop grava o que as conquistas usam e confere as conquistas, sem nunca cair por causa delas."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.stats = Stats(self.base / "stats.json")
        self.app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), self.stats, PresetReader(self.base / "x.tle"),
                               PresetLibrary(self.base, extra_dirs=[]), live_state_path=self.base / "l.json")

    def test_tracker_lives_next_to_stats(self):
        self.assertEqual(self.app.achievements.path, self.base / "conquistas.json")

    def test_tick_passes_the_new_fields(self):
        target = Target("standalone", 999_999_999, 1_792_985_871.2)
        preset = PresetInfo(name="Meu Timbre", amp="Bass Pro", is_factory=False, genres=["Rock"], input_source="Bass")
        self.app.detector.find = lambda: target
        self.app._current_state = lambda _t: (preset, ["faixa.wav"], None)
        self.app.paused = True                       # sem Discord neste teste
        with mock.patch.object(self.stats, "tick") as tick:
            self.app.tick()
        tick.assert_called_with("Meu Timbre", "Bass Pro", own=True, genres=("Rock",), source="Bass", backing=True,
                                tracks=(), song=None)      # repertório desligado: o nome da faixa não sai daqui

    def test_a_broken_check_does_not_stop_the_loop(self):
        with mock.patch.object(self.app.achievements, "maybe_check", side_effect=RuntimeError("defeito")):
            with self.assertLogs("gr7_presence.app", "ERROR"):
                self.app._check_achievements()      # registra no log e segue


class TapeInTheLoopTest(unittest.TestCase):
    """A faixa esquecida no Tape Deck sai do perfil e para de somar; a que toca, volta."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), Stats(base / "stats.json"), PresetReader(base / "x.tle"),
                               PresetLibrary(base, extra_dirs=[]), live_state_path=base / "l.json")
        self.app.ipc = FakeIpc()
        self.app.ipc.client_id = DEFAULTS["client_id"]
        self.app._version = lambda exe: None
        self.target = Target("standalone", 999_999_999, 1_792_985_871.2)
        self.app.detector.find = lambda: self.target
        self.now, self.preset, self.playing, self.tracks = 1_800_000_000.0, "Riff Pesado", False, ["Estrada de Terra"]
        self.app.live = mock.Mock(minimized=False, read=lambda pid: LiveReading(self.preset, False, self.playing))
        for target, value in (("app.loaded_tracks", lambda pid: list(self.tracks)), ("app.time.time", lambda: self.now)):
            patch = mock.patch(f"gr7_presence.{target}", value)
            patch.start()
            self.addCleanup(patch.stop)

    def go(self, playing, seconds=5.0, preset=None) -> bool:
        """Uma volta do loop; devolve se a faixa está entre os cartões."""
        self.playing, self.preset, self.now = playing, preset or self.preset, self.now + seconds
        with mock.patch("gr7_presence.app.build_cards", wraps=build_cards) as cards:
            self.app.tick()
        return "Estrada de Terra" in cards.call_args.args[5]

    def test_leaves_the_profile_and_comes_back(self):
        self.assertTrue(self.go(True))
        self.assertTrue(self.go(False, 240))
        self.assertFalse(self.go(False, 120))
        self.assertEqual(self.app.last_state[2], [])                 # a página Repertório vê o mesmo
        self.assertTrue(self.go(True))

    def test_time_only_goes_to_the_song_being_played(self):
        self.app.config["repertoire"] = True
        rep = self.app.repertoire
        rep.put(Song("a", "Estrada", tracks=("Estrada de Terra",), presets=("Riff Pesado",)))
        rep.put(Song("b", "Valsa", presets=("Clean Cristalino",)))
        self.go(True)
        with mock.patch.object(self.app.stats, "tick", wraps=self.app.stats.tick) as tick:
            seen = lambda: (tick.call_args.kwargs["tracks"], tick.call_args.kwargs["song"], tick.call_args.kwargs["backing"])
            self.go(True)
            self.assertEqual(seen(), (("Estrada de Terra",), None, True))
            self.go(False, preset="Solto")
            self.assertEqual(seen(), ((), None, False))              # pausou e foi para um preset que não é dela
            self.go(False, preset="Clean Cristalino")
            self.assertEqual(seen(), ((), "b", False))               # o preset de outra música: o tempo é dela
            self.go(False, preset="Riff Pesado")
            self.assertEqual(seen(), (("Estrada de Terra",), None, True))
            self.go(False, 600)
            self.assertEqual(seen(), ((), None, False))              # esquecida: nem pelo preset dela
            self.tracks = []
            self.go(False)
            self.assertEqual(seen(), ((), "a", False))               # sem faixa aberta, o preset conta
            self.assertEqual(tick.call_args.args[0], "Riff Pesado")  # a prática do preset nunca parou


class AchievementNoticeTest(unittest.TestCase):
    """O aviso de conquista: um por vez, um só para várias, um só na primeira vez; e o cartão de 24 h."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.stats = Stats(self.base / "stats.json")
        self.app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), self.stats, PresetReader(self.base / "x.tle"),
                               PresetLibrary(self.base, extra_dirs=[]), live_state_path=self.base / "l.json")
        self.notes = []
        self.app.on_note = lambda title, body: self.notes.append((title, body))

    def played(self, day: date, minutes: float):
        start = datetime(day.year, day.month, day.day, 20).timestamp()
        secs = minutes * 60
        self.stats.sessions.append({"start": start, "end": start + secs, "seconds": secs, "mode": "standalone",
                                    "days": {day.isoformat(): secs}, "presets": {"Clean Cristalino": secs}})

    def test_first_time_one_notice_then_one_per_unlock(self):
        for i in range(12):
            self.played(date(2026, 1, 1) + timedelta(days=i), 60)
        self.app._check_achievements(force=True)
        self.assertEqual(len(self.notes), 1)
        self.assertEqual(self.notes[0][0], "As conquistas chegaram")
        self.app._check_achievements(force=True)                  # nada novo: nada de aviso
        self.assertEqual(len(self.notes), 1)
        self.played(date(2026, 1, 13), 130)                        # mais de 2 h numa sessão
        self.app._check_achievements(force=True)
        self.assertEqual(len(self.notes), 2)
        self.assertIn("Maratona (Prata)", self.notes[1][0] + self.notes[1][1])

    def test_new_user_gets_no_first_notice(self):
        self.app._check_achievements(force=True)                  # sem histórico: nada a contar
        self.assertEqual(self.notes, [])
        self.played(date(2026, 1, 1), 30)
        self.app._check_achievements(force=True)
        self.assertEqual(self.notes[0][0], "Conquista nova: Primeiros acordes")

    def test_notice_can_be_turned_off(self):
        self.app.config["notify_achievements"] = False
        self.app._check_achievements(force=True)
        self.played(date(2026, 1, 1), 30)
        self.app._check_achievements(force=True)
        self.assertEqual(self.notes, [])
        self.assertIn("first", {u.key for u in self.app.achievements.timeline()})   # registrada mesmo assim

    def test_a_broken_notice_does_not_stop_the_loop(self):
        self.app.on_note = mock.Mock(side_effect=RuntimeError("bandeja"))
        self.app._check_achievements(force=True)
        self.played(date(2026, 1, 1), 30)
        with self.assertLogs("gr7_presence.app", "ERROR"):
            self.app._check_achievements(force=True)

    def test_card_goes_to_discord_for_24_hours(self):
        self.app._check_achievements(force=True)
        self.played(date(2026, 1, 1), 30)
        self.app._check_achievements(force=True)                  # "Primeiros acordes": o cartão vale 24 h
        achievement, _level = self.app._achievement_bits()
        self.assertEqual(achievement[0], "🏆 Conquista: Primeiros acordes")
        self.app.ipc = FakeIpc()
        target = Target("standalone", 999_999_999, 1_792_985_871.2)
        self.app._update_discord(target, PresetInfo(name="Clean Cristalino", amp="Jump", chain=["Jump"]), [], None)
        self.assertEqual(self.app.showing["count"], 3)              # timbre, tempo e a conquista
        with mock.patch.object(self.app.achievements, "card", side_effect=RuntimeError("defeito")):
            with self.assertLogs("gr7_presence.app", "ERROR"):
                self.assertEqual(self.app._achievement_bits(), (None, None))


class GoalNoteTest(unittest.TestCase):
    """O aviso de meta batida sai uma vez, na virada, e só com o programa aberto."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        cfg = FakeConfig(copy.deepcopy(DEFAULTS))
        cfg["daily_goal_minutes"] = 10
        self.stats = Stats(base / "stats.json")
        self.app = PresenceApp(cfg, self.stats, PresetReader(base / "nao-existe.tle"), PresetLibrary(base, extra_dirs=[]),
                               live_state_path=base / "live_state.json")
        self.notes = []
        self.app.on_note = lambda title, body: self.notes.append((title, body))
        self.today = date.today()

    def play(self, seconds):
        start = datetime.combine(self.today, datetime.min.time()).timestamp() + 12 * 3600     # meio-dia: de madrugada,
        # antes da virada (4 h), o tempo de agora é do dia anterior, e o teste falharia só nesse horário
        self.stats.start(start, "standalone")
        self.stats._tick_at = start
        self.stats.tick("P", "A", now=start + 1)
        self.stats.current["days"][self.today.isoformat()] = seconds

    def test_notifies_once_when_crossing(self):
        self.play(500)
        self.app._check_goal(self.today)       # primeira volta: só marca o ponto de partida
        self.play(590)
        self.app._check_goal(self.today)
        self.assertEqual(self.notes, [])
        self.play(601)
        self.app._check_goal(self.today)
        self.assertEqual(len(self.notes), 1)
        self.assertEqual(self.notes[0][0], "Meta de hoje batida")
        self.assertIn("10 min", self.notes[0][1])
        self.play(900)
        self.app._check_goal(self.today)
        self.assertEqual(len(self.notes), 1)   # uma vez por dia

    def test_opening_above_the_goal_does_not_notify(self):
        self.play(1200)
        self.app._check_goal(self.today)
        self.play(1300)
        self.app._check_goal(self.today)
        self.assertEqual(self.notes, [])

    def test_switch_off_and_no_goal(self):
        self.app.config["notify_goal"] = False
        self.play(500)
        self.app._check_goal(self.today)
        self.play(700)
        self.app._check_goal(self.today)
        self.app.config["notify_goal"] = True
        self.app.config["daily_goal_minutes"] = 0
        self.play(800)
        self.app._check_goal(self.today)
        self.assertEqual(self.notes, [])

class FakeIpc:
    connected = True

    def __init__(self):
        self.sent = []

    def poll(self):
        pass

    def set_activity(self, activity):
        self.sent.append(activity)
        return {"data": {"assets": activity.get("assets")}}

    def clear_activity(self):
        self.sent.append(None)


class DashboardStateTest(unittest.TestCase):
    """O que o loop guarda para o Painel: o cartão no perfil, a tela minimizada e a pausa de 1 hora."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), Stats(base / "stats.json"),
                               PresetReader(base / "nao-existe.tle"), PresetLibrary(base, extra_dirs=[]),
                               live_state_path=base / "live_state.json")
        self.notes = []
        self.app.on_note = lambda title, body: self.notes.append((title, body))
        self.target = Target("standalone", 999_999_999, 1_792_985_871.2)

    def test_showing_follows_what_was_sent(self):
        self.app.ipc = FakeIpc()
        preset = PresetInfo(name="Clean Cristalino", amp="Jump", chain=["Jump"])
        self.app._update_discord(self.target, preset, [], None)
        self.assertEqual(self.app.showing["activity"]["details"], "🎸 Clean Cristalino")
        self.assertEqual(self.app.showing["index"], 0)
        self.assertGreaterEqual(self.app.showing["count"], 1)
        self.app._clear()
        self.assertIsNone(self.app.showing)

    def test_minimized_notice_once_per_guitar_rig_run(self):
        preset = PresetInfo(name="Clean Cristalino")
        self.app.live.minimized = True
        self.app._check_minimized(self.target, preset)
        self.app._check_minimized(self.target, preset)
        self.assertEqual(self.app.screen, "minimized")
        self.assertEqual(len(self.notes), 1)
        self.assertEqual(self.notes[0][0], "Guitar Rig minimizado")
        self.assertIn("Clean Cristalino", self.notes[0][1])
        self.app.live.minimized = False
        self.app._check_minimized(self.target, preset)
        self.assertIn(self.app.screen, ("reading", "no_ocr"))
        other = Target("standalone", 123, 1_792_999_999.0)       # o Guitar Rig foi aberto de novo
        self.app.live.minimized = True
        self.app._check_minimized(other, preset)
        self.assertEqual(len(self.notes), 2)

    def test_minimized_notice_can_be_turned_off(self):
        self.app.config["notify_minimized"] = False
        self.app.live.minimized = True
        self.app._check_minimized(self.target, None)
        self.assertEqual(self.notes, [])
        self.assertEqual(self.app.screen, "minimized")

    def loop_with_guitar_rig(self) -> FakeIpc:
        """O Guitar Rig aberto num preset e o Discord ligado, com o primeiro cartão já no perfil."""
        self.app.ipc = FakeIpc()
        self.app.ipc.client_id = DEFAULTS["client_id"]
        self.app._current_state = lambda target: (PresetInfo(name="Clean Cristalino", amp="Jump"), [], None)
        self.app._version = lambda exe: None
        self.app.detector.find = lambda: self.target
        self.app.tick()
        self.assertEqual(self.app.ipc.sent[-1]["details"], "🎸 Clean Cristalino")
        return self.app.ipc

    def test_pause_takes_the_card_off_the_profile(self):
        """Até a 1.6.0, pausar só parava de atualizar: o último cartão ficava no perfil."""
        ipc = self.loop_with_guitar_rig()
        self.app.set_paused(True)
        self.app.tick()
        self.assertIsNone(ipc.sent[-1])
        self.app.tick()
        self.assertEqual(ipc.sent.count(None), 1)
        self.app.set_paused(False)
        self.app.tick()
        self.assertEqual(ipc.sent[-1]["details"], "🎸 Clean Cristalino")

    def test_option_changed_and_guitar_rig_closed_together(self):
        """Mudar uma opção pede o reenvio do cartão; se o Guitar Rig fecha na mesma volta, ele sai do perfil."""
        ipc = self.loop_with_guitar_rig()
        self.app.config.reload_if_changed = lambda: True
        self.app.detector.find = lambda: None
        self.app.tick()
        self.assertIsNone(ipc.sent[-1])

    def test_disk_error_does_not_stop_discord(self):
        ipc = self.loop_with_guitar_rig()
        self.app.stats.current["seconds"] = 600.0
        self.app.stats._last_save = self.app._last_sent = 0
        with mock.patch("gr7_presence.files.os.replace", side_effect=OSError("disco cheio")):
            self.app.tick()
            self.assertEqual(len(ipc.sent), 2)
            self.app.detector.find = lambda: None
            self.app.tick()
        self.assertIsNone(ipc.sent[-1])
        self.assertEqual(len(self.app.stats.sessions), 1)

    def test_discord_is_known_before_guitar_rig_opens(self):
        """O Painel dizia "Discord: fechado" com ele aberto, até o Guitar Rig abrir pela primeira vez."""
        for paused, target in ((False, None), (True, self.target)):
            self.app.ipc, self.app._last_connect_try, self.app.paused = None, 0.0, paused
            self.app._current_state = lambda target: (None, [], None)
            self.app.detector.find = lambda: target
            ipc = FakeIpc()
            ipc.connect = mock.Mock()
            with mock.patch("gr7_presence.app.DiscordIPC", return_value=ipc):
                self.app.tick()
            self.assertTrue(self.app.discord_connected)
            self.assertEqual(self.app.status_text, self.app.t("tray_paused" if paused else "tray_waiting"))
            self.assertEqual(ipc.sent, [])

    def test_closed_discord_is_logged_once(self):
        with self.assertLogs("gr7_presence.app", "INFO") as logs:
            for _ in range(3):
                self.app._last_connect_try = 0.0
                self.assertFalse(self.app._connect())
        self.assertEqual(len(logs.output), 1)

    def test_pause_for_an_hour_ends_by_itself(self):
        self.app.set_paused(True, 3600)
        self.assertTrue(self.app.paused)
        self.app.pause_until = 1.0                    # a hora já passou
        with mock.patch.object(self.app.detector, "find", return_value=None):
            self.app.tick()
        self.assertFalse(self.app.paused)
        self.assertIsNone(self.app.pause_until)

if __name__ == "__main__":
    unittest.main()
