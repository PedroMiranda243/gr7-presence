"""Os avisos dos Extras (resumo da semana, lembrete da meta e de descanso) e a meta da semana."""
import copy
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from gr7_presence import achievements as A
from gr7_presence import reminders as R
from gr7_presence.app import PresenceApp
from gr7_presence.config import DEFAULTS, Config, whole
from gr7_presence.detector import Target
from gr7_presence.gr7_state import PresetReader
from gr7_presence.i18n import Translator
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.settings_page import Bad, SettingsPage
from gr7_presence.stats import Stats
from tests.test_achievements import session

SUN = date(2026, 3, 8)               # um domingo
pt, en = Translator("pt"), Translator("en")


class FakeConfig(dict):
    def __getitem__(self, key):
        return self.get(key, DEFAULTS.get(key))

    def reload_if_changed(self):
        return False


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute)


def played(first: date, minutes: list[float], hour: int = 20) -> list[dict]:
    """Uma sessão por dia a partir de `first`; 0 pula o dia."""
    return [session(at(first + timedelta(days=i), hour), m) for i, m in enumerate(minutes) if m]


class Timing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "avisos.json"
        self.clock = at(SUN, 12)
        self.r = self.again()

    def again(self) -> R.Reminders:
        """O programa reaberto: lê o que ficou gravado."""
        return R.Reminders(self.path, now=lambda: self.clock.timestamp())


class WeekDueTest(Timing):
    def test_once_when_the_week_turns(self):
        self.assertIsNone(self.r.week_due(True, 4))                   # primeira vez de todas: em silêncio
        self.clock = at(SUN + timedelta(days=6), 23)
        self.assertIsNone(self.r.week_due(True, 4))
        self.clock = at(SUN + timedelta(days=7), 1)                   # 1 h do domingo ainda é a noite de sábado
        self.assertIsNone(self.r.week_due(True, 4))
        self.clock = at(SUN + timedelta(days=7), 10)
        self.assertEqual(self.r.week_due(True, 4), SUN)
        self.assertIsNone(self.r.week_due(True, 4))
        self.assertIsNone(self.again().week_due(True, 4))             # reiniciar não repete

    def test_opened_days_later(self):
        self.r.week_due(True, 4)
        self.clock = at(SUN + timedelta(days=17), 10)
        self.assertEqual(self.r.week_due(True, 4), SUN + timedelta(days=7))

    def test_turning_it_on_midweek_brings_nothing_late(self):
        self.r.week_due(False, 4)
        self.clock = at(SUN + timedelta(days=8), 10)
        self.assertIsNone(self.r.week_due(False, 4))
        self.clock = at(SUN + timedelta(days=10), 10)
        self.assertIsNone(self.r.week_due(True, 4))

    def test_paused_waits(self):
        self.r.week_due(True, 4)
        self.clock = at(SUN + timedelta(days=7), 10)
        self.assertIsNone(self.r.week_due(True, 4, quiet=True))
        self.assertEqual(self.r.week_due(True, 4), SUN)

    def test_clock_that_went_back(self):
        self.r.week_due(True, 4)
        self.clock = at(SUN - timedelta(days=20), 10)
        self.assertIsNone(self.r.week_due(True, 4))

    def test_broken_file(self):
        for text in ("{estragado", "[]", '{"week": 3}'):
            self.path.write_text(text, encoding="utf-8")
            self.assertIsNone(self.again().week_due(True, 4))


class GoalDueTest(Timing):
    def due(self, missing=1080, playing=False, hour=20, turn=4, quiet=False):
        return self.r.goal_due(hour, missing, playing, turn, quiet)

    def test_once_a_day_after_the_hour(self):
        self.clock = at(SUN, 19, 59)
        self.assertFalse(self.due())
        self.clock = at(SUN, 20)
        self.assertTrue(self.due())
        self.assertFalse(self.due())
        self.r = self.again()
        self.assertFalse(self.due())
        self.clock = at(SUN + timedelta(days=1), 1)                   # a mesma noite
        self.assertFalse(self.due())
        self.clock = at(SUN + timedelta(days=1), 21)                  # abriu o PC depois da hora
        self.assertTrue(self.due())

    def test_when_it_makes_no_sense(self):
        self.clock = at(SUN, 21)
        self.assertFalse(self.due(hour=0))
        self.assertFalse(self.due(missing=0))
        self.assertFalse(self.due(quiet=True))
        self.assertTrue(self.due())                                    # a pausa acabou: ainda vale

    def test_playing_at_the_hour_counts_as_reminded(self):
        self.clock = at(SUN, 20)
        self.assertFalse(self.due(playing=True))
        self.clock = at(SUN, 20, 10)                                   # fechou logo depois: nada de cobrança
        self.assertFalse(self.due())

    def test_too_late_to_make_it(self):
        self.clock = at(SUN + timedelta(days=1), 3, 50)                # faltam 18 min e o dia vira em 10
        self.assertFalse(self.due())
        self.clock = at(SUN + timedelta(days=1), 23, 50)
        self.assertFalse(self.due(turn=0))


class RestDueTest(Timing):
    def run_for(self, minutes: float, playing=True, limit=60, step=5, quiet=False) -> list[float]:
        out = []
        end = self.clock + timedelta(minutes=minutes)
        while self.clock < end:
            self.clock += timedelta(seconds=step)
            out.append(self.r.rest_due(limit, playing, quiet))
        return [round(x / 60) for x in out if x]

    def test_every_hour_straight(self):
        self.assertEqual(self.run_for(59), [])
        self.assertEqual(self.run_for(3), [60])
        self.assertEqual(self.run_for(60), [120])

    def test_break(self):
        self.run_for(50)
        self.run_for(3, playing=False)                                 # trocou de preset, reabriu: não é pausa
        self.assertEqual(self.run_for(10), [60])
        self.run_for(6, playing=False)
        self.assertEqual(self.run_for(59), [])
        self.assertEqual(self.run_for(3), [60])

    def test_suspended_pc_is_a_break(self):
        self.run_for(50)
        self.clock += timedelta(hours=8)
        self.assertEqual(self.run_for(59), [])

    def test_off_and_paused(self):
        self.assertEqual(self.run_for(200, limit=0), [])
        self.assertEqual(self.run_for(70, quiet=True), [])
        self.assertEqual(self.run_for(5), [])                          # não dispara atrasado quando a pausa acaba


class NotesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stats = Stats(Path(tmp.name) / "stats.json")
        self.stats.turn_hour = lambda: 4

    def week(self, goal=0, t=pt):
        results = A.evaluate(A.collect_facts(self.stats.snapshot(), SUN, 0, 4))
        return R.week_note(self.stats, results, SUN, t, goal)

    def test_week(self):
        self.stats.sessions = played(SUN - timedelta(days=7), [0, 0, 0, 0, 0, 60, 145]) + played(SUN, [60, 60, 0, 35, 60, 60])
        title, body = self.week()
        self.assertEqual(title, "Sua semana: 4 h 35 min")
        self.assertTrue(body.startswith("1 h 10 min a mais que na anterior. 5 dias tocados, sequência de 3. Conquistas: "), body)
        self.assertTrue(self.week(goal=4)[1].startswith("Meta da semana batida! "))
        self.assertNotIn("batida", self.week(goal=5)[1])
        self.assertEqual(self.week(t=en)[0], "Your week: 4 h 35 min")

    def test_streak_less_and_same(self):
        self.stats.sessions = played(SUN - timedelta(days=7), [60] * 7) + played(SUN, [30] * 7)
        self.assertIn("3 h 30 min a menos que na anterior. 7 dias tocados, sequência de 14.", self.week()[1])
        self.stats.sessions = played(SUN - timedelta(days=7), [60]) + played(SUN, [60])
        self.assertIn("O mesmo tempo da anterior. 1 dia tocado.", self.week()[1])

    def test_nothing_played(self):
        self.stats.sessions = played(SUN - timedelta(days=7), [60])
        self.assertIsNone(self.week())
        self.stats.sessions = played(SUN, [30])                        # a primeira semana: não há com que comparar
        self.assertTrue(self.week()[1].startswith("1 dia tocado."), self.week()[1])

    def test_goal(self):
        self.stats.sessions = played(SUN - timedelta(days=12), [30] * 12)
        self.assertEqual(R.goal_note(self.stats, SUN, 1800, pt),
                         ("Faltam 30 min para a meta de hoje", "Você ainda não tocou hoje. Seria o 13º dia seguido."))
        self.stats.sessions += played(SUN, [12])                       # com 5 min, hoje já está na sequência
        self.assertEqual(R.goal_note(self.stats, SUN, 1079, pt), ("Faltam 18 min para a meta de hoje", "Você tocou 12 min."))

    def test_rest(self):
        self.assertIn("há 1 h sem parar", R.rest_note(3602, pt)[1])
        self.assertIn("for 1 h 30 min without", R.rest_note(5400, en)[1])

    def test_fits_the_windows_notice(self):
        """O Windows aceita 63 letras no título e 255 no texto; passar disso derruba o aviso."""
        self.stats.sessions = [session(at(SUN - timedelta(days=9 - i), 20), 80, presets={f"P{i}{j}": 400 for j in range(8)},
                                       amps={f"A{i}": 4800}, genres={g: 1000 for g in "abcdefgh"}) for i in range(9)]
        self.stats.sessions += [session(at(SUN + timedelta(days=i), 10), 700, presets={f"Q{i}{j}": 400 for j in range(30)},
                                        amps={f"B{i}{j}": 4000 for j in range(3)}) for i in range(7)]
        for t in (pt, en):
            for title, body in (self.week(goal=5, t=t), R.goal_note(self.stats, SUN + timedelta(days=9), 5400, t),
                                R.rest_note(36000 + 59 * 60, t)):
                self.assertLessEqual(len(title), 63, title)
                self.assertLessEqual(len(body), 255, body)


class LoopTest(unittest.TestCase):
    """O loop inteiro, com o relógio na mão."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.config = FakeConfig(copy.deepcopy(DEFAULTS), check_updates=False)
        self.stats = Stats(base / "stats.json")
        self.app = PresenceApp(self.config, self.stats, PresetReader(base / "x.tle"), PresetLibrary(base, extra_dirs=[]),
                               live_state_path=base / "l.json")
        self.notes = []
        self.app.on_note = lambda title, body: self.notes.append(title)
        self.app._current_state = lambda _t: (None, [], None)
        self.app._ensure_connected = lambda: False
        self.target = None
        self.app.detector.find = lambda: self.target
        self.clock = at(SUN, 12)
        self.app.reminders.now = lambda: self.clock.timestamp()
        patch = mock.patch("gr7_presence.stats.time.time", side_effect=lambda: self.clock.timestamp())
        patch.start()
        self.addCleanup(patch.stop)

    def test_all_off_by_default(self):
        self.stats.sessions = played(SUN, [30] * 7)
        self.target = Target("standalone", 999_999_999, self.clock.timestamp())
        self.app.config["notify_achievements"] = False
        for day in range(9):
            for hour in (10, 21):
                self.clock = at(SUN + timedelta(days=day), hour)
                self.app.tick()
        self.assertEqual(self.notes, [])

    def test_each_one(self):
        self.config.update(notify_week=True, goal_reminder_hour=20, rest_reminder_minutes=30, notify_achievements=False,
                           notify_goal=False)
        self.stats.sessions = played(SUN, [60] * 5)
        self.app.tick()
        self.clock = at(SUN + timedelta(days=7), 21)
        self.app.tick()
        self.assertEqual(self.notes, ["Sua semana: 5 h", "Faltam 30 min para a meta de hoje"])
        self.target = Target("standalone", 999_999_999, self.clock.timestamp())
        for _ in range(31 * 12 + 1):
            self.clock += timedelta(seconds=5)
            self.app.tick()
        self.assertEqual(self.notes[2:], ["Hora de descansar as mãos"])

    def test_paused_says_nothing(self):
        self.config.update(notify_week=True, goal_reminder_hour=20)
        self.stats.sessions = played(SUN, [60] * 5)
        self.app.tick()
        self.app.set_paused(True)
        self.clock = at(SUN + timedelta(days=7), 21)
        self.app.tick()
        self.assertEqual(self.notes, [])
        self.app.set_paused(False)
        self.app.tick()
        self.assertEqual(len(self.notes), 2)

    def test_a_defect_does_not_stop_the_loop(self):
        with mock.patch.object(self.app.reminders, "week_due", side_effect=RuntimeError("defeito")):
            with self.assertLogs("gr7_presence.app", "ERROR"):
                self.app.tick()


class OptionsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Config(Path(tmp.name) / "config.json")
        self.page = SettingsPage(self.config, Stats(Path(tmp.name) / "stats.json"), autostart=mock.Mock(is_enabled=lambda: False))
        self.page.host = mock.Mock()

    def options(self, key, t=pt):
        next(r for r in self.page.render(538, 1.0, t).regions if r.key == key).action()
        return self.page.host.open_menu.call_args.args

    def test_reading_numbers(self):
        for written, value in ((5, 5), ("7", 7), (None, 0), ("oito", 0), (-1, 0), (24, 0)):
            self.assertEqual(whole({"x": written}, "x", 23), value, written)

    def test_choices(self):
        args = self.options("goal_reminder_hour")
        self.assertEqual((args[3][0], args[4]), ((0, "Desligado"), 0))
        self.assertIn((20, "20 h"), args[3])
        self.assertIn((20, "20:00"), self.options("goal_reminder_hour", en)[3])
        args[5](20)
        self.assertEqual(json.loads(self.config.path.read_text(encoding="utf-8"))["goal_reminder_hour"], 20)
        self.assertIn((90, "1 h 30"), self.options("rest_reminder_minutes")[3])
        self.assertEqual(self.options("weekly_goal_hours")[3][0], (0, "Sem meta"))
        self.config.update("weekly_goal_hours", 9)                      # escrito à mão: entra na lista
        self.assertIn((9, "9 h"), self.options("weekly_goal_hours")[3])

    def test_reminder_without_a_daily_goal(self):
        self.config.update("daily_goal_minutes", 0)
        for hour, bad in ((0, False), (20, True)):                       # só vira erro com o lembrete ligado
            self.config.update("goal_reminder_hour", hour)
            with mock.patch.object(self.page, "_select_row", wraps=self.page._select_row) as row:
                self.page.render(538, 1.0, pt)
            hint = next(c.args[2] for c in row.call_args_list if c.args[0] == "goal_reminder_hour")
            self.assertEqual((str(hint), isinstance(hint, Bad)), ("Precisa de uma meta diária, na seção Prática.", bad))


if __name__ == "__main__":
    unittest.main()
