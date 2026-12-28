"""A retrospectiva de um mês e de um ano: os números e a tela."""
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from gr7_presence import ui_kit as K
from gr7_presence.achievements import collect_facts, evaluate
from gr7_presence.i18n import Translator
from gr7_presence.repertoire import Song
from gr7_presence.retrospective import MONTH, YEAR, Period, first_period, recap, switched
from gr7_presence.retrospective_page import FACT_SUB, RetrospectiveView
from gr7_presence.stats import Stats
from gr7_presence.stats_page import StatsPage

TODAY = date(2026, 12, 19)
NOVEMBER = Period(2026, 11)


def session(day: date, minutes: float = 30, preset: str = "Vidro", amp: str = "Plex", hour: int = 12, **more) -> dict:
    start = datetime(day.year, day.month, day.day, hour).timestamp()
    secs = minutes * 60.0
    return {"start": start, "end": start + secs, "seconds": secs, "mode": "standalone", "host": None, "days": {day.isoformat(): secs},
            "amps": {amp: secs}, "genres": {"Rock": secs}, "last_preset": preset, **{"presets": {preset: secs}, **more}}


class PeriodTest(unittest.TestCase):
    def test_moves_across_the_year(self):
        self.assertEqual(Period(2026, 1).moved(-1), Period(2025, 12))
        self.assertEqual(Period(2025, 12).moved(1), Period(2026, 1))
        self.assertEqual(Period(2026).moved(-1), Period(2025))
        self.assertEqual((NOVEMBER.start, NOVEMBER.end), (date(2026, 11, 1), date(2026, 12, 1)))
        self.assertEqual((Period(2026).start, Period(2026).end), (date(2026, 1, 1), date(2027, 1, 1)))
        self.assertTrue(NOVEMBER.has(date(2026, 11, 30)) and not NOVEMBER.has(date(2026, 12, 1)))

    def test_opens_in_the_last_month_that_ended(self):
        self.assertEqual(first_period([session(date(2026, 11, 3))], TODAY), NOVEMBER)
        self.assertEqual(first_period([session(date(2026, 12, 3))], TODAY), Period(2026, 12))
        self.assertEqual(first_period([], date(2027, 1, 2)), Period(2027, 1))

    def test_month_and_year(self):
        self.assertEqual(switched(NOVEMBER, YEAR, TODAY), Period(2026))
        self.assertEqual(switched(Period(2026), MONTH, TODAY, 11), NOVEMBER)       # volta ao mês em que estava
        self.assertEqual(switched(Period(2025), MONTH, TODAY), Period(2025, 12))
        self.assertEqual(switched(Period(2027), MONTH, date(2027, 1, 5), 11), Period(2027, 1))       # novembro ainda não chegou


class RecapTest(unittest.TestCase):
    def test_a_month(self):
        sessions = [session(date(2026, 10, 9), 60), session(date(2026, 11, 2), 20), session(date(2026, 11, 3), 90, "Fumaça", "Jump"),
                    session(date(2026, 11, 4), 20), session(date(2026, 11, 20), 20), session(date(2026, 12, 1), 10)]
        r = recap(sessions, NOVEMBER, TODAY)
        self.assertEqual((len(r.bars), r.total, r.before, r.open, r.days, r.streak, r.sessions), (30, 9000, 3600, False, 4, 3, 4))
        self.assertEqual([b.start.day for b in r.bars if b.current], [3])
        self.assertEqual(r.longest, (5400, date(2026, 11, 3)))
        self.assertEqual((r.presets, r.new_presets), (2, 1))                       # o Vidro já tinha sido tocado em outubro
        self.assertEqual({k: v[0] for k, v in r.top.items()}, {"presets": "Fumaça", "amps": "Jump", "genres": "Rock"})
        self.assertEqual((r.older, r.newer), (True, True))

    def test_presets_only_passed_by_do_not_count(self):
        passing = {"presets": {"Vidro": 1740.0, "Eco": 5.0, "Névoa": 40.0, "Brisa": 30.0}}
        r = recap([session(date(2026, 10, 9), **passing), session(date(2026, 11, 2), **passing),
                   session(date(2026, 11, 3), presets={"Névoa": 40.0, "Vidro": 1700.0})], NOVEMBER, TODAY)
        self.assertEqual((r.presets, r.new_presets), (2, 1))      # a Névoa passou de 1 minuto em novembro; em outubro, só 40 s

    def test_a_year(self):
        r = recap([session(date(2026, 3, 5), 30), session(date(2026, 11, 5), 60)], Period(2026), TODAY)
        self.assertEqual((len(r.bars), r.open, r.older, r.newer), (12, True, False, False))
        self.assertEqual([b.start.month for b in r.bars if b.current], [11])

    def test_the_last_night_of_the_month(self):
        late = session(date(2026, 12, 1), 30, hour=1)                              # 1 h da manhã do dia 1º: ainda é 30 de novembro
        self.assertEqual(recap([late], NOVEMBER, TODAY, turn_hour=4).total, 1800)
        self.assertEqual(recap([late], NOVEMBER, TODAY).total, 0)

    def test_nothing_played(self):
        r = recap([], NOVEMBER, TODAY)
        self.assertEqual((r.total, r.days, r.streak, r.longest, r.top, r.unlocked, r.older), (0, 0, 0, None, {}, [], False))
        self.assertFalse(any(b.current for b in r.bars))

    def test_first_of_two_equal_sessions(self):
        r = recap([session(date(2026, 11, 2)), session(date(2026, 11, 9))], NOVEMBER, TODAY)
        self.assertEqual(r.longest[1], date(2026, 11, 2))

    def test_songs_only_with_the_repertoire(self):
        s = session(date(2026, 11, 2), 30, tracks={"Estrada.mp3": 600.0})
        songs = [Song("a", "Estrada", tracks=("Estrada.mp3",))]
        self.assertEqual(recap([s], NOVEMBER, TODAY, songs=songs).top["songs"], ("Estrada", 600.0))
        self.assertNotIn("songs", recap([s], NOVEMBER, TODAY).top)

    def test_achievements_of_the_period(self):
        sessions = [session(date(2026, m, d), 60, f"P{m}-{d}") for m in (10, 11) for d in range(1, 26)]
        results = evaluate(collect_facts(sessions, TODAY))
        r = recap(sessions, NOVEMBER, TODAY, results=results)
        self.assertTrue(r.unlocked and all(NOVEMBER.has(u.got) for u in r.unlocked))
        self.assertEqual(len({u.key for u in r.unlocked}), len(r.unlocked))         # uma por conquista
        self.assertEqual([u.points for u in r.unlocked], sorted((u.points for u in r.unlocked), reverse=True))
        self.assertGreaterEqual(r.marks, len(r.unlocked))
        self.assertGreaterEqual(r.points, sum(u.points for u in r.unlocked))


class ViewTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stats = Stats(Path(tmp.name) / "stats.json")
        self.page = StatsPage(self.stats, lambda: 30, today=lambda: TODAY)
        self.changes = mock.Mock()
        self.page.on_change = self.changes
        self.t = Translator("pt")

    def play(self, *sessions: dict) -> RetrospectiveView:
        self.stats.sessions[:] = sessions
        self.page.retro.open()
        return self.page.retro

    def lead(self, period: Period, lang: str = "pt") -> str:
        self.page.retro.period = period
        return self.page.retro._lead(self.page.retro.recap(), Translator(lang))

    def press(self, key: str) -> None:
        next(r for r in self.page.render(882, 1.0, self.t).regions if r.key == key).action()

    def test_what_it_says(self):
        self.play(session(date(2026, 10, 5), 60), session(date(2026, 11, 5), 80), session(date(2026, 11, 6), 45), session(date(2026, 12, 2), 30))
        self.assertEqual(self.lead(NOVEMBER), "tocando em 2 dias. São 1 h 5 min a mais que em outubro.")
        self.assertEqual(self.lead(Period(2026, 10)), "tocando em 1 dia.")                      # nada em setembro para comparar
        self.assertEqual(self.lead(Period(2026, 12)), "tocando em 1 dia, até agora.")           # o mês ainda não acabou
        self.assertEqual(self.lead(Period(2026, 9)), "Você não tocou em setembro de 2026.")
        self.assertEqual(self.lead(Period(2025)), "Você não tocou em 2025.")
        self.assertEqual(self.lead(NOVEMBER, "en"), "played over 2 days. That's 1 h 5 min more than in October.")
        self.stats.sessions[:] = [session(date(2026, 10, 5), 60), session(date(2026, 11, 5), 60)]
        self.assertEqual(self.lead(NOVEMBER), "tocando em 1 dia. O mesmo tempo que em outubro.")
        self.stats.sessions[:] = [session(date(2026, 10, 5), 60), session(date(2026, 11, 5), 50)]
        self.assertEqual(self.lead(NOVEMBER), "tocando em 1 dia. São 10 min a menos que em outubro.")
        self.stats.sessions.clear()
        self.assertEqual(self.lead(Period(2026, 12)), "Você ainda não tocou em dezembro de 2026.")

    def test_the_numbers(self):
        view = self.play(session(date(2026, 11, 5), 80))
        facts = dict(view._facts(view.recap(), self.t))
        self.assertEqual(facts["1 dia"], "seguido, no máximo")
        self.assertEqual(facts["1 h 20 min"], "a maior sessão, dia 5")
        self.assertEqual(facts["1 preset"], "1 pela primeira vez")
        self.assertEqual(len(view._facts(view.recap(), self.t)), 4)
        view.period = Period(2026)
        self.assertIn("a maior sessão, dia 5 de novembro", [small for _big, small in view._facts(view.recap(), self.t)])
        view.period = Period(2026, 9)
        self.assertEqual(view._facts(view.recap(), self.t), [])

    def test_getting_around(self):
        self.stats.sessions[:] = [session(date(2025, 11, 5)), session(date(2026, 11, 5))]
        self.press("retro")
        self.assertEqual(self.page.retro.period, NOVEMBER)
        self.press("older")
        self.assertEqual(self.page.retro.period, Period(2026, 10))
        self.press(YEAR)
        self.assertEqual(self.page.retro.period, Period(2026))
        self.assertNotIn("newer", [r.key for r in self.page.render(882, 1.0, self.t).regions])      # 2027 ainda não chegou
        self.press("older")
        self.assertNotIn("older", [r.key for r in self.page.render(882, 1.0, self.t).regions])      # nada antes de 2025
        self.press(MONTH)
        self.assertEqual(self.page.retro.period, Period(2025, 10))
        self.press("back")
        self.assertFalse(self.page.retro.is_open)
        self.assertGreaterEqual(self.changes.call_count, 6)

    def test_goes_to_the_top(self):
        self.page.host = mock.Mock()
        self.play(session(date(2026, 11, 5)))
        self.page.host.view.yview_moveto.assert_called_with(0)

    def test_another_tab_closes_it(self):
        self.play(session(date(2026, 11, 5)))
        self.page.go_home()
        self.assertFalse(self.page.retro.is_open)
        self.page.retro.open()
        self.page.on_show()
        self.assertFalse(self.page.retro.is_open)

    def test_nothing_played_ever(self):
        keys = [r.key for r in self.page.render(882, 1.0, self.t).regions]
        self.assertNotIn("retro", keys)
        self.assertNotIn("export", keys)

    def test_draws_everywhere(self):
        long = "Um Nome de Preset Muito Comprido Mesmo Com Tudo Ligado"
        view = self.play(*(session(date(2026, m, d), 40 + d, f"{long} {d}") for m in (10, 11, 12) for d in range(1, 18)))
        for lang in ("pt", "en"):
            for width in (782, 882, 1042, 1842):
                for period in (NOVEMBER, Period(2026, 12), Period(2026), Period(2026, 9), Period(2025)):
                    view.period = period
                    r = self.page.render(width, 1.0, Translator(lang))
                    self.assertEqual(r.image.size, (width, round(r.height)))
        for scale in (1.25, 1.5, 2.0):
            r = self.page.render(882, scale, self.t)
            self.assertEqual(r.image.size, (round(882 * scale), round(r.height * scale)))

    def test_no_text_is_cut_in_the_narrow_window(self):
        """Os números e a frase cabem na janela mínima, nas duas línguas, e um não encosta no outro."""
        view = self.play(*(session(date(2026, m, d), 100 + 20 * (m == 11 and d == 28), f"P{m}-{d}") for m in range(1, 12) for d in range(1, 29)))
        real, cut, seen = K.Painter.text, [], []

        def watching(p, x, top, text, style, anchor="l", max_w=None, color=None):
            if max_w is not None and p.measure(text, style) > max_w:
                cut.append(text)
            if style is FACT_SUB:
                seen.append((x, p.measure(text, style)))
            return real(p, x, top, text, style, anchor, max_w, color)

        with mock.patch.object(K.Painter, "text", watching):
            for lang in ("pt", "en"):
                for scale in (1.0, 1.25):
                    for period in (NOVEMBER, Period(2026)):
                        view.period = period
                        seen.clear()
                        self.page.render(782, scale, Translator(lang))
                        self.assertEqual(len(seen), 4)
                        for (x, w), (following, _w) in zip(seen, seen[1:]):
                            self.assertGreater(following - x - w, 8, (lang, period))
        self.assertEqual(cut, [])


if __name__ == "__main__":
    unittest.main()
