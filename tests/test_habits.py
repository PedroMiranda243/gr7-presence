"""Os horários em que a pessoa toca e os presets que ela largou."""
import unittest
from datetime import date, datetime, timedelta

from gr7_presence.stats import LONGEST_SPAN, best_hours, forgotten, hour_grid, last_played

WEDNESDAY = date(2026, 11, 4)
TODAY = date(2026, 12, 19)


def session(start: datetime, minutes: float, wall: float | None = None, **more) -> dict:
    """`minutes` tocados num intervalo de `wall` minutos (o mesmo, se não disser)."""
    return {"start": start.timestamp(), "end": (start + timedelta(minutes=wall or minutes)).timestamp(), "seconds": minutes * 60, **more}


class HoursTest(unittest.TestCase):
    def rounded(self, grid: dict) -> dict:
        return {cell: round(secs) for cell, secs in grid.items()}

    def test_splits_by_the_hour(self):
        grid = hour_grid([session(datetime(2026, 11, 4, 20, 45), 30)])
        self.assertEqual(self.rounded(grid), {(3, 20): 900, (3, 21): 900})      # quarta é 3: a semana começa no domingo

    def test_paused_time_is_not_counted(self):
        grid = hour_grid([session(datetime(2026, 11, 4, 20), 30, wall=120)])     # 30 minutos tocados em 2 horas
        self.assertEqual(self.rounded(grid), {(3, 20): 900, (3, 21): 900})

    def test_the_night_belongs_to_the_day_it_started(self):
        s = session(datetime(2026, 11, 6, 23), 180)                              # sexta, das 23 h às 2 h
        self.assertEqual(self.rounded(hour_grid([s], turn_hour=4)), {(5, 19): 3600, (5, 20): 3600, (5, 21): 3600})
        self.assertEqual(self.rounded(hour_grid([s])), {(5, 23): 3600, (6, 0): 3600, (6, 1): 3600})

    def test_follows_the_period(self):
        sessions = [session(datetime(2026, 11, 4, 12), 60), session(datetime(2026, 11, 11, 12), 60)]
        self.assertEqual(self.rounded(hour_grid(sessions, since=date(2026, 11, 8))), {(3, 12): 3600})

    def test_strange_sessions(self):
        start = datetime(2026, 11, 4, 12).timestamp()
        no_end = {"start": start, "seconds": 1800.0}
        for end in (None, start - 50, start + LONGEST_SPAN * 100):               # sem fim, antes do começo ou anos depois
            self.assertEqual(self.rounded(hour_grid([{**no_end, "end": end}])), {(3, 12): 1800})
        self.assertEqual(hour_grid([{"start": start, "seconds": 0.0, "end": start + 60}, {}]), {})

    def test_every_second_lands_somewhere(self):
        sessions = [session(datetime(2026, 1, 1, 3, 7, 11) + timedelta(days=i, minutes=37 * i), 95) for i in range(60)]
        self.assertAlmostEqual(sum(hour_grid(sessions, turn_hour=4).values()), 60 * 95 * 60, places=3)

    def test_best_two_hours(self):
        self.assertIsNone(best_hours({}))
        self.assertEqual(best_hours({(2, 20): 60.0}), (2, 20))                   # e não das 19 h às 21 h
        self.assertEqual(best_hours({(2, 20): 60.0, (4, 21): 50.0, (4, 22): 40.0}), (4, 21))
        self.assertEqual(best_hours({(6, 23): 60.0}), (6, 22))                   # a última hora do dia: a dupla que a tem


class ForgottenTest(unittest.TestCase):
    def play(self, back: int, **minutes) -> dict:
        d = TODAY - timedelta(days=back)
        return session(datetime(d.year, d.month, d.day, 12), 60, presets={name: m * 60.0 for name, m in minutes.items()})

    def test_played_a_lot_and_left(self):
        sessions = [self.play(90, Antigo=8, Pouco=9), self.play(40, Antigo=4), self.play(30, Limite=10), self.play(29, Recente=50),
                    self.play(80, Voltou=60), self.play(3, Voltou=1)]
        found = forgotten(sessions, TODAY)
        self.assertEqual([(name, round(secs / 60), (TODAY - day).days) for name, secs, day in found],
                         [("Antigo", 12, 40), ("Limite", 10, 30)])

    def test_the_most_played_first_and_only_four(self):
        sessions = [self.play(60, **{f"P{m}": m}) for m in (11, 15, 12, 14, 13, 16)]
        self.assertEqual([name for name, *_ in forgotten(sessions, TODAY)], ["P16", "P15", "P14", "P13"])

    def test_the_ones_that_are_gone_give_the_place_to_others(self):
        sessions = [self.play(60, **{f"P{m}": m}) for m in (11, 15, 12, 14, 13)]
        found = forgotten(sessions, TODAY, exists=lambda name: name != "P15")
        self.assertEqual([name for name, *_ in found], ["P14", "P13", "P12", "P11"])

    def test_last_day_is_a_practice_day(self):
        late = session(datetime(2026, 11, 20, 1), 60, presets={"P": 3600.0})
        self.assertEqual(last_played([late], 4)["P"], (3600.0, date(2026, 11, 19)))


if __name__ == "__main__":
    unittest.main()
