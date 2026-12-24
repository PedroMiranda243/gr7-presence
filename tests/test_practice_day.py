"""O dia de prática: a noite de quem toca de madrugada conta inteira no dia em que começou."""
import copy
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from gr7_presence import achievements as A
from gr7_presence import stats as S
from gr7_presence.app import PresenceApp
from gr7_presence.config import DEFAULTS, turn_hour
from gr7_presence.gr7_state import PresetReader
from gr7_presence.i18n import Translator
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.stats import Stats
from gr7_presence.stats_page import StatsPage
from tests.test_achievements import session

FRI = date(2026, 3, 13)      # uma sexta-feira 13
SAT = FRI + timedelta(days=1)


class FakeConfig(dict):
    def __getitem__(self, key):
        return self.get(key, DEFAULTS.get(key))


def days(s: dict, hour: int = 5) -> dict[date, int]:
    return {d: round(v / 60) for d, v in S.practice_days(s, hour).items()}


class SplitTest(unittest.TestCase):
    def test_dates(self):
        two_am = datetime(2026, 3, 14, 2).timestamp()
        self.assertEqual(S.practice_date(two_am), SAT)                 # sem virada: o relógio
        self.assertEqual(S.practice_date(two_am, 5), FRI)
        self.assertEqual(S.practice_date(datetime(2026, 3, 14, 5).timestamp(), 5), SAT)

    def test_a_night_is_one_day(self):
        s = session(datetime(2026, 3, 13, 23), 180)                    # 23 h às 2 h
        self.assertEqual(days(s, 0), {FRI: 60, SAT: 120})
        self.assertEqual(days(s), {FRI: 180})

    def test_only_after_midnight(self):
        self.assertEqual(days(session(datetime(2026, 3, 14, 1), 60)), {FRI: 60})
        self.assertEqual(days(session(datetime(2026, 3, 14, 5), 60)), {SAT: 60})
        self.assertEqual(days(session(datetime(2026, 3, 13, 20), 60)), {FRI: 60})

    def test_through_the_turn(self):
        s = session(datetime(2026, 3, 14, 4), 120)                     # 4 h às 6 h: metade para cada dia
        self.assertEqual(days(s), {FRI: 60, SAT: 60})
        s = session(datetime(2026, 3, 13, 23), 420)                    # 23 h às 6 h: passa das duas
        self.assertEqual(days(s), {FRI: 360, SAT: 60})

    def test_nothing_is_lost(self):
        for start in range(24):
            for minutes in (3, 90, 600, 1700):
                s = session(datetime(2026, 3, 13, start), minutes)
                for hour in range(7):
                    self.assertAlmostEqual(sum(S.practice_days(s, hour).values()), s["seconds"], places=3)

    def test_counted_time_shorter_than_the_clock(self):
        """PC suspenso no meio: o tempo contado é menor que o do relógio, e o total gravado é que vale."""
        s = session(datetime(2026, 3, 14, 4), 120)
        s["days"] = {SAT.isoformat(): 1200.0}
        self.assertEqual(days(s), {FRI: 10, SAT: 10})

    def test_old_or_broken_sessions(self):
        start = datetime(2026, 3, 14, 1).timestamp()
        self.assertEqual(days({"start": start, "seconds": 600}), {FRI: 10})             # sem "days" nem "end"
        self.assertEqual(days({"start": start, "seconds": 600, "days": {"ontem": 600}}), {})
        odd = {"start": start, "seconds": 600, "days": {"2026-03-20": 600}}             # dia fora da sessão
        self.assertEqual(sum(days(odd).values()), 10)


class NumbersTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.stats = Stats(self.base / "stats.json")
        # Três noites: 22 h, 1 h da manhã (da noite anterior) e 23 h. Pelo relógio, falta o meio.
        self.stats.sessions = [session(datetime(2026, 3, 9, 22), 60), session(datetime(2026, 3, 11, 1), 60),
                               session(datetime(2026, 3, 11, 23), 180)]

    def test_streak(self):
        self.assertEqual(self.stats.summary(today=date(2026, 3, 11)).best_streak, 2)      # 11 e 12, pelo relógio
        self.stats.turn_hour = lambda: 5
        s = self.stats.summary(today=date(2026, 3, 11))
        self.assertEqual((s.streak, s.best_streak, s.today), (3, 3, 10800))
        self.assertEqual(self.stats.seconds_on(date(2026, 3, 10)), 3600)
        self.assertEqual(self.stats.seconds_on(date(2026, 3, 12)), 0)

    def test_today_before_the_turn(self):
        self.stats.turn_hour = lambda: 5
        with mock.patch("gr7_presence.stats.time.time", return_value=datetime(2026, 3, 12, 2).timestamp()):
            self.assertEqual(self.stats.today(), date(2026, 3, 11))
            self.assertEqual(self.stats.summary().today, 10800)                       # "Hoje" no Discord

    def test_stats_page(self):
        """À 1 h da manhã, o gráfico está no dia da noite, e as sessões recentes mostram a hora do relógio."""
        self.stats.turn_hour = lambda: 5
        page = StatsPage(self.stats, lambda: 30, today=lambda: date(2026, 3, 11), clock_today=lambda: date(2026, 3, 12))
        d = page._collect()
        self.assertEqual(d["bars"][-1].seconds, 10800)
        self.assertEqual(d["week_sessions"], 3)
        self.assertGreater(page.render(882, 1.0, Translator("pt")).height, 600)

    def test_the_file_keeps_the_clock_days(self):
        self.stats.turn_hour = lambda: 5
        self.stats.start(datetime(2026, 3, 14, 1).timestamp(), "standalone")
        self.stats._tick_at = datetime(2026, 3, 14, 1).timestamp()
        self.stats.tick("Riff Pesado", None, now=datetime(2026, 3, 14, 1, 0, 20).timestamp())
        self.assertEqual(list(self.stats.current["days"]), ["2026-03-14"])


class AchievementsTest(unittest.TestCase):
    def got(self, sessions, hour, goal=0) -> dict[str, A.Result]:
        return {r.key: r for r in A.evaluate(A.collect_facts(sessions, date(2026, 12, 31), goal, hour))}

    def test_clock_achievements_do_not_move(self):
        after = [session(datetime(2026, 3, 14, 1), 60)]                 # 1 h do sábado, noite da sexta 13
        for hour in (0, 5):
            r = self.got(after, hour)
            self.assertEqual(r["friday13"].level, 0)
            self.assertEqual(r["owl"].dates, (SAT,))
        late = [session(datetime(2026, 12, 26, 0, 30), 60)]             # já passou do Natal no relógio
        self.assertEqual(self.got(late, 5)["christmas"].level, 0)
        self.assertEqual(self.got([session(datetime(2025, 12, 31, 23, 30), 60)], 5)["new_year"].dates, (date(2026, 1, 1),))

    def test_day_achievements_use_the_night(self):
        nights = [session(datetime(2026, 3, 2, 22), 60), session(datetime(2026, 3, 4, 1), 60),
                  session(datetime(2026, 3, 4, 23), 60)]
        self.assertEqual(self.got(nights, 0)["streak"].level, 0)
        self.assertEqual(self.got(nights, 5)["streak"].dates, (date(2026, 3, 4),))
        both = [session(datetime(2026, 3, 2, 22), 60), session(datetime(2026, 3, 3, 1), 30, mode="plugin", host="REAPER")]
        self.assertEqual(self.got(both, 0)["two_worlds"].level, 0)
        self.assertEqual(self.got(both, 5)["two_worlds"].dates, (date(2026, 3, 2),))

    def test_marks_survive_the_option(self):
        """34 dias de meta podem virar 30 quando as noites se juntam: a marca já ganha fica."""
        split = [session(datetime(2026, 3, d, 23), 120) for d in (2, 5, 8)]   # 1 h antes e 1 h depois da meia-noite
        clock = self.got(split, 0, goal=60)["goal_days"]
        self.assertEqual((clock.value, clock.level), (6, 1))
        kept = {mark: day for mark, _level, day in clock.marks()}
        night = A.evaluate(A.collect_facts(split, date(2026, 12, 31), 60, 5), kept)
        self.assertEqual(next(r.level for r in night if r.key == "goal_days"), 1)


class OptionTest(unittest.TestCase):
    def test_reading_the_option(self):
        self.assertEqual(turn_hour(FakeConfig()), 5)
        for written, hour in ((0, 0), ("3", 3), (6, 6), (7, 5), (-1, 5), ("cedo", 5), (None, 5)):
            self.assertEqual(turn_hour(FakeConfig(day_turn_hour=written)), hour, written)

    def test_the_app_connects_it(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        config = FakeConfig(copy.deepcopy(DEFAULTS))
        stats = Stats(base / "stats.json")
        app = PresenceApp(config, stats, PresetReader(base / "x.tle"), PresetLibrary(base, extra_dirs=[]),
                          live_state_path=base / "l.json")
        stats.sessions = [session(datetime(2026, 3, 9, 22), 60), session(datetime(2026, 3, 11, 1), 60),
                          session(datetime(2026, 3, 11, 23), 60)]
        streak = lambda: next(r.value for r in app.achievements.current(date(2026, 3, 12)) if r.key == "streak")
        self.assertEqual(streak(), 3)
        config["day_turn_hour"] = 0                                    # mudou nos Ajustes: vale na próxima conta
        self.assertEqual(stats.turn_hour(), 0)
        self.assertEqual(streak(), 1)

    def test_goal_notice_after_midnight(self):
        """Bater a meta à 0 h 30 somando com o que foi tocado às 23 h: um aviso, e só um."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        stats = Stats(base / "stats.json")
        app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), stats, PresetReader(base / "x.tle"),
                          PresetLibrary(base, extra_dirs=[]), live_state_path=base / "l.json")
        notes = []
        app.on_note = lambda title, body: notes.append(title)
        with mock.patch("gr7_presence.stats.time.time", return_value=datetime(2026, 3, 12, 0, 30).timestamp()):
            stats.sessions = [session(datetime(2026, 3, 11, 23), 20)]
            app._check_goal()
            stats.sessions.append(session(datetime(2026, 3, 12, 0, 10), 15))
            app._check_goal()
            app._check_goal()
        self.assertEqual(notes, ["Meta de hoje batida"])


if __name__ == "__main__":
    unittest.main()
