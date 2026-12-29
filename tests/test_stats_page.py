import tempfile
import tkinter as tk
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from PIL import ImageColor

from gr7_presence.achievements import unlocks
from gr7_presence.i18n import Translator
from gr7_presence.main_window import MainWindow
from gr7_presence.repertoire import Song
from gr7_presence.stage import ASKING, Status
from gr7_presence.stats import Stats, clean_session, hour_grid
from gr7_presence import ui_kit as K
from gr7_presence.stats_page import (CAL_GAP, CAL_LEFT, CAL_WEEKS, CHART_W_BASE, LEAD, StatsPage, ago, calendar_grid, heat_level,
                                     hour_words, level, nice_ticks)

TODAY = date(2026, 11, 7)


def make_stats(test: unittest.TestCase, days_back: int = 20, preset: str = "Clean Cristalino") -> Stats:
    tmp = tempfile.TemporaryDirectory()
    stats = Stats(Path(tmp.name) / "stats.json")
    test.addCleanup(tmp.cleanup)
    for back in range(days_back):
        d = TODAY - timedelta(days=back)
        start = datetime(d.year, d.month, d.day, 20).timestamp()
        secs = 900.0 + 60 * (back % 5)
        stats.sessions.append({"start": start, "seconds": secs, "mode": "standalone", "host": None,
                               "days": {d.isoformat(): secs}, "presets": {preset: secs}, "amps": {"Plex": secs},
                               "last_preset": preset})
    return stats


class HelpersTest(unittest.TestCase):
    def test_ticks_like_the_mockup(self):
        ticks, top = nice_ticks(90)
        self.assertEqual(ticks, [0, 30, 60, 90])
        self.assertAlmostEqual(top, 99)
        ticks, _ = nice_ticks(360)
        self.assertEqual(ticks[1], 120)   # semanas: de 2 em 2 horas

    def test_calendar_fills_the_panel(self):
        # Larguras internas do painel: janela mínima, a do exemplo (960), ~1120 e tela cheia em 1920.
        for width in (318, 368, 446, 838):
            weeks, step = calendar_grid(width)
            self.assertGreaterEqual(weeks, CAL_WEEKS)
            self.assertAlmostEqual(CAL_LEFT + weeks * step - CAL_GAP, width)   # a última coluna encosta na borda
            self.assertTrue(12 <= step - CAL_GAP <= 15, (width, step))          # quadradinho perto dos 13 do exemplo
        self.assertGreater(calendar_grid(446)[0], calendar_grid(368)[0])      # janela mais larga: mais semanas

    def test_calendar_levels(self):
        self.assertEqual([level(m * 60) for m in (0, 10, 20, 21, 45, 75, 76)], [0, 1, 1, 2, 2, 3, 4])


class StatsPageTest(unittest.TestCase):
    def render(self, stats: Stats, scale: float = 1.0, width: float = 882, lang: str = "pt", goal: int = 60):
        page = StatsPage(stats, lambda: goal, today=lambda: TODAY)
        return page, page.render(width, scale, Translator(lang))

    def test_renders_at_every_scale(self):
        stats = make_stats(self)
        for scale in (1.0, 1.25, 1.5, 2.0):
            _page, r = self.render(stats, scale)
            self.assertEqual(r.image.size, (round(882 * scale), round(r.height * scale)))

    def test_empty_and_english(self):
        _page, r = self.render(make_stats(self, 0))
        self.assertGreater(r.height, 600)
        _page, r = self.render(make_stats(self), lang="en", goal=0)
        self.assertGreater(r.height, 600)

    def test_goal_written_wrong_means_no_goal(self):
        page = StatsPage(make_stats(self), lambda: "meia hora", today=lambda: TODAY)
        self.assertEqual(page._collect()["goal"], 0)
        self.assertGreater(page.render(882, 1.0, Translator("pt")).height, 600)

    def test_long_names_and_narrow_window(self):
        stats = make_stats(self, preset="ABCD - Post Punk Lead 6 (Remastered Version With A Very Long Name)")
        _page, r = self.render(stats, width=782)
        self.assertEqual(r.image.width, 782)

    def track_widths(self, width: float) -> list[float]:
        """Largura dos trilhos das barras de presets e amplificadores, desenhados com o tom TRACK e 6 de altura."""
        widths = []
        original = K.Painter.rrect

        def spy(painter, x, y, w, h, r, fill, *args, **kwargs):
            if fill == K.TRACK and h == 6:
                widths.append(round(w, 1))
            return original(painter, x, y, w, h, r, fill, *args, **kwargs)

        with mock.patch.object(K.Painter, "rrect", spy):
            self.render(make_stats(self), width=width)
        return widths

    def test_list_bars_take_the_extra_width(self):
        self.assertEqual(set(self.track_widths(882)), {92})       # na janela do exemplo, como no exemplo
        wide = self.track_widths(1042)                            # janela de ~1120 px
        self.assertEqual(len(set(wide)), 1)
        self.assertAlmostEqual(wide[0], 92 + (1042 - 882) / 2, delta=0.1)   # o que a coluna cresceu vai para a barra

    def bar_widths(self, width: float, period: str = "days") -> set[float]:
        """As larguras das barras do gráfico (as com tempo; dia sem tempo é um traço)."""
        widths = []
        original = K.Painter.top_rounded_bar

        def spy(painter, x, y, w, h, *args, **kwargs):
            widths.append(round(w, 1))
            return original(painter, x, y, w, h, *args, **kwargs)

        page = StatsPage(make_stats(self), lambda: 30, today=lambda: TODAY)
        page.period = period
        with mock.patch.object(K.Painter, "top_rounded_bar", spy):
            page.render(width, 1.0, Translator("pt"))
        return set(widths)

    def test_bars_grow_in_full_screen(self):
        """Opção B, escolhida pelo dono do projeto: em tela cheia a barra engorda até 44 px; na janela
        padrão, continua a do exemplo."""
        self.assertEqual(self.bar_widths(882), {22})
        self.assertEqual(self.bar_widths(882, "weeks"), {19.5})         # 16 semanas: 62 % do espaço, como antes
        for period in ("days", "weeks", "all"):
            self.assertEqual(self.bar_widths(1842, period), {44})       # janela maximizada em 1920 px
        middle = self.bar_widths(1042).pop()                            # janela de ~1120 px: no meio do caminho
        self.assertTrue(22 < middle < 44, middle)

    def test_chart_width_in_the_default_window(self):
        """A barra só engorda num gráfico mais largo que o da janela padrão: confere que a constante bate."""
        seen = []
        original = StatsPage._bars

        def spy(page, p, x0, y0, w, *args, **kwargs):
            seen.append(w)
            return original(page, p, x0, y0, w, *args, **kwargs)

        with mock.patch.object(StatsPage, "_bars", spy):
            self.render(make_stats(self), width=882)
        self.assertEqual(seen, [CHART_W_BASE])

    def test_goal_line_in_front_of_the_bars(self):
        order = []
        hline, bar = K.Painter.hline, K.Painter.top_rounded_bar

        def spy_hline(painter, x1, x2, y, color, width=1, dash=None):
            if color == K.AMBER and dash:
                order.append("meta")
            return hline(painter, x1, x2, y, color, width, dash)

        def spy_bar(painter, *args, **kwargs):
            order.append("barra")
            return bar(painter, *args, **kwargs)

        with mock.patch.object(K.Painter, "hline", spy_hline), mock.patch.object(K.Painter, "top_rounded_bar", spy_bar):
            self.render(make_stats(self), goal=15)
        self.assertEqual(order[:15], ["barra"] * 14 + ["meta"])   # as 14 barras do gráfico, depois a meta

    def test_goal_outline_only_over_the_bars(self):
        """Sobre a barra, o traço ganha contorno escuro (a barra de hoje também é âmbar); fora dela, não."""
        p = K.Painter(200, 20, 1.0, K.BG)
        p.rect(90, 0, 22, 20, K.AMBER)                          # a barra de hoje, de x = 90 a 112
        StatsPage._goal_line(p, 0, 200, 10, [90], 22)
        color = lambda x, y: p.img.getpixel((x, y))[:3]         # noqa: E731
        self.assertEqual(color(92, 9), ImageColor.getrgb(K.AMBER))   # o traço
        self.assertEqual(color(92, 8), ImageColor.getrgb(K.STAGE))   # o contorno, na barra
        self.assertEqual(color(96, 8), ImageColor.getrgb(K.AMBER))   # entre dois traços, a barra aparece
        self.assertEqual(color(2, 9), ImageColor.getrgb(K.AMBER))    # o traço fora da barra
        self.assertEqual(color(2, 8), ImageColor.getrgb(K.BG))       # sem contorno fora da barra

    def test_total_with_hours_and_minutes(self):
        page = StatsPage(make_stats(self), lambda: 30, today=lambda: TODAY)
        facts = page._facts(page._collect(), Translator("pt"))
        self.assertEqual(facts[2][0], "5 h 40 min")   # 20 sessões, 20 400 s; antes aparecia só "5 h"

    def test_period_buttons(self):
        page, r = self.render(make_stats(self))
        changed = []
        page.on_change = lambda: changed.append(page.period)
        self.assertEqual([reg.key for reg in r.regions if not reg.key.startswith("write:")],
                         ["days", "weeks", "all", "retro", "see_all", "export"])
        r.regions[1].action()
        self.assertEqual((page.period, changed), ("weeks", ["weeks"]))
        r.regions[1].action()                      # de novo no mesmo: não redesenha à toa
        self.assertEqual(changed, ["weeks"])
        for period in ("weeks", "all"):
            page.period = period
            self.assertGreater(page.render(882, 1.0, Translator("pt")).height, 600)

    def test_achievements_row_and_see_all(self):
        """Uma linha de 5 medalhas, a mais recente primeiro, e o "Ver todas" abre a página Conquistas."""
        page, r = self.render(make_stats(self))
        d = page._collect()
        badges = page._badges(d, Translator("pt"))
        self.assertEqual(len(badges), 5)
        newest = unlocks(d["achievements"])[0]
        self.assertEqual((badges[0].key, badges[0].level), (newest.key, newest.level))
        self.assertIsNotNone(badges[0].colors)
        shown = []
        page.host = mock.Mock(show=shown.append)
        next(reg for reg in r.regions if reg.key == "see_all").action()
        self.assertEqual(shown, ["achievements"])

    def test_achievements_from_the_tracker(self):
        """Com o registro, a linha usa a conta dele (a mesma da página Conquistas)."""
        tracker = mock.Mock()
        tracker.current.return_value = []
        page = StatsPage(make_stats(self), lambda: 30, today=lambda: TODAY, achievements=tracker)
        self.assertEqual(page._collect()["achievements"], [])
        tracker.current.assert_called_once_with(TODAY)

    def test_live_session_shows_now(self):
        stats = make_stats(self, 3)
        start = datetime(2026, 11, 7, 21).timestamp()
        stats.start(start, "plugin", "REAPER")
        page = StatsPage(stats, lambda: 30, today=lambda: TODAY)
        facts = page._facts(page._collect(), Translator("pt"))
        self.assertEqual(facts[0][0], "3 dias seguidos")
        self.assertEqual(facts[0][1], "tocando. É o seu recorde!")


class HabitsTest(unittest.TestCase):
    """A linha dos horários e dos presets esquecidos."""

    def page(self, stage=None, turn: int = 4) -> StatsPage:
        self.stats = make_stats(self)
        self.stats.turn_hour = lambda: turn
        return StatsPage(self.stats, lambda: 30, today=lambda: TODAY, stage=stage)

    def forget(self, *names: str, back: int = 47) -> None:
        d = TODAY - timedelta(days=back)
        start = datetime(d.year, d.month, d.day, 12).timestamp()
        self.stats.sessions.insert(0, {"start": start, "end": start + 3600, "seconds": 3600.0, "days": {d.isoformat(): 3600.0},
                                       "presets": {name: 900.0 + i for i, name in enumerate(names)}, "amps": {}, "last_preset": names[0]})

    def fake_stage(self, *names: str):
        return mock.Mock(busy=False, library=mock.Mock(index={n.lower(): (n, None, True) for n in names}), status_of=lambda _id: None)

    def test_the_sentence(self):
        page = self.page()
        said = []
        with mock.patch.object(K.Painter, "text", lambda p, x, top, text, *a, **k: said.append(text) or 0):
            for sessions in ([], [{"start": datetime(2026, 11, 4, 21).timestamp(), "end": datetime(2026, 11, 4, 23).timestamp(), "seconds": 7200.0}],
                             [{"start": datetime(2026, 11, 8, 1).timestamp(), "end": datetime(2026, 11, 8, 3).timestamp(), "seconds": 7200.0}]):
                page._hours(K.Painter(400, 300, 1.0), 0, 0, 368, {"hours": hour_grid(sessions, turn_hour=4), "turn": 4}, Translator("pt"))
        self.assertEqual(said, ["Aparece aqui quando você tocar um pouco.", "Você toca mais na quarta, das 21 h às 23 h.",
                                "Você toca mais no sábado, da 1 h às 3 h."])        # a madrugada de domingo é a noite de sábado

    def test_every_sentence_fits(self):
        m = K.Painter(1, 1, 1.0)
        for lang in ("pt", "en"):
            t = Translator(lang)
            for day in t("weekdays_on").split(","):
                for hour in range(24):
                    text = t("hours_best", day=day, start=hour_words("hour_from", hour, t), end=hour_words("hour_to", (hour + 2) % 24, t))
                    self.assertLessEqual(m.measure(text, LEAD), 318, text)            # a coluna da janela mínima

    def test_shades(self):
        self.assertEqual([heat_level(s) for s in (0, 0.02, 0.03, 0.25, 0.5, 0.51, 0.75, 0.76, 1)], [0, 0, 1, 1, 2, 3, 3, 4, 4])

    def test_how_long_ago(self):
        t = Translator("pt")
        said = [ago(TODAY - timedelta(days=n), TODAY, t) for n in (30, 59, 60, 364, 365, 800)]
        self.assertEqual(said, ["há 30 dias", "há 59 dias", "há 2 meses", "há 12 meses", "há 1 ano", "há 2 anos"])

    def test_play_again(self):
        stage = self.fake_stage("Vidro", "Névoa")
        page = self.page(stage)
        self.forget("Vidro", "Névoa", "Apagado")
        regions = page.render(882, 1.0, Translator("pt")).regions
        self.assertEqual([r.key for r in regions if r.key.startswith("play:")], ["play:Névoa", "play:Vidro"])   # o apagado não está
        next(r for r in regions if r.key == "play:Vidro").action()
        self.assertEqual(stage.prepare.call_args.args[0].stage.preset, "Vidro")
        stage.busy = True                                       # um de cada vez
        self.assertFalse([r for r in page.render(882, 1.0, Translator("pt")).regions if r.key.startswith("play:")])

    def test_question_in_the_line(self):
        stage = self.fake_stage("Vidro")
        page = self.page(stage)
        self.forget("Vidro")
        stage.status_of = lambda song: Status(song, ASKING, "stage_ask")
        for width in (782, 882, 1842):
            keys = [r.key for r in page.render(width, 1.0, Translator("pt")).regions]
            self.assertTrue({"stage_swap:Vidro", "rep_cancel:Vidro"} <= set(keys))
        self.forget("Névoa", "Brisa", "Fumaça")                 # com quatro na lista, o painel cresce para a pergunta caber
        stage.library.index = {}
        asking = page.render(882, 1.0, Translator("pt")).height
        stage.status_of = lambda _song: None
        self.assertGreater(asking, page.render(882, 1.0, Translator("pt")).height)

    def test_without_the_library_there_is_a_list_but_no_button(self):
        page = self.page(self.fake_stage())
        self.forget("Vidro")
        self.assertEqual([name for name, *_ in page._collect()["forgotten"]], ["Vidro"])
        self.assertFalse([r for r in page.render(882, 1.0, Translator("pt")).regions if r.key.startswith("play:")])

    def test_coming_back_while_a_preset_opens(self):
        stage = self.fake_stage("Vidro")
        page = self.page(stage)
        page.host = mock.Mock()
        page.on_show()
        page.host.later.assert_not_called()
        stage.busy = True
        page.on_show()
        page.host.later.assert_called_once()

    def test_draws_everywhere(self):
        long = "Um Nome de Preset Muito Comprido Mesmo Com Tudo Ligado"
        page = self.page(self.fake_stage(*(f"{long} {i}" for i in range(4))))
        self.forget(*(f"{long} {i}" for i in range(4)))
        for lang in ("pt", "en"):
            for width in (782, 882, 1042, 1842):
                r = page.render(width, 1.0, Translator(lang))
                self.assertEqual(r.image.size, (width, round(r.height)))


class NoteTest(unittest.TestCase):
    """O lápis das sessões recentes: abre um campo na própria linha, com o repertório ligado ou não."""

    def setUp(self):
        self.stats = make_stats(self, 6)
        self.stats.sessions.reverse()                      # como no programa: a mais nova no fim
        self.page = StatsPage(self.stats, lambda: 30, today=lambda: TODAY)
        self.starts = [s["start"] for s in reversed(self.stats.sessions)]

    def render(self, width=882, scale=1.0, lang="pt"):
        return self.page.render(width, scale, Translator(lang))

    def click(self, key: str):
        next(r for r in self.render().regions if r.key == key).action()

    def note(self, i: int) -> str | None:
        saved = Stats(self.stats.path).sessions if self.stats.path.exists() else self.stats.sessions
        return next(s.get("note") for s in saved if s["start"] == self.starts[i])

    def write(self, text: str):
        self.render().fields[0].on_change(text)

    def test_write_and_save(self):
        self.assertEqual([r.key for r in self.render().regions if r.key.startswith("write:")],
                         [f"write:{s}" for s in self.starts[:5]])
        before = self.render().height
        self.click(f"write:{self.starts[1]}")
        self.write("  Solo a 80 %  ")
        self.assertIsNone(self.note(1))                    # espera a pessoa parar de digitar
        self.click("note_save")
        self.assertEqual(self.note(1), "Solo a 80 %")
        self.assertEqual(self.render().fields, [])
        self.assertGreater(self.render().height, before)   # a anotação aparece embaixo do preset

    def test_enter_and_another_session_save_too(self):
        self.click(f"write:{self.starts[0]}")
        self.write("Uma")
        self.render().fields[0].on_enter()
        self.click(f"write:{self.starts[1]}")
        self.write("Duas")
        self.assertNotIn(f"write:{self.starts[1]}", [r.key for r in self.render().regions])     # quem fecha é o "Guardar"
        self.click(f"write:{self.starts[2]}")
        self.write("Três")
        self.click(f"write:{self.starts[3]}")
        self.assertEqual([self.note(i) for i in range(4)], ["Uma", "Duas", "Três", None])
        self.assertEqual(self.render().fields[0].value, "")

    def test_leaving_keeps_the_text(self):
        for i, leave in enumerate((lambda: self.page.focus_field(None), self.page.flush, self.page.on_show)):
            self.click(f"write:{self.starts[i]}")
            self.write("Texto")
            leave()
            self.assertEqual(self.note(i), "Texto")

    def test_erase(self):
        self.stats.set_note(self.starts[0], "Velha")
        self.click(f"write:{self.starts[0]}")
        self.assertEqual(self.render().fields[0].value, "Velha")
        self.write(" ")
        self.click("note_save")
        self.assertNotIn("note", self.stats.sessions[-1])

    def test_session_going_on(self):
        """A de agora também se anota, e a anotação sobrevive ao loop, ao fim da sessão e a um reinício."""
        start = datetime(TODAY.year, TODAY.month, TODAY.day, 22).timestamp()
        self.stats.start(start, "standalone")
        self.stats._tick_at = start
        self.stats.tick("Riff", "Plex", start + 5)
        self.click(f"write:{start}")
        self.write("Começo limpo")
        self.click("note_save")
        self.stats.tick("Riff", "Plex", start + 10)
        self.stats.end()                                   # 10 segundos: sem a anotação, seria descartada
        again = Stats(self.stats.path)
        self.assertEqual((again.sessions[-1]["note"], again.sessions[-1]["seconds"]), ("Começo limpo", 10.0))
        again.start(start, "standalone")
        self.assertEqual(again.current["note"], "Começo limpo")

    def test_wrong_type_in_the_file(self):
        raw = {"start": self.starts[0], "seconds": 60, "note": 5}
        self.assertNotIn("note", clean_session(raw))
        self.assertEqual(clean_session({**raw, "note": "ok"})["note"], "ok")

    def test_draws_everywhere(self):
        self.stats.set_note(self.starts[1], "Uma anotação comprida, com tudo que faltou fazer nesse dia. " * 4)
        self.page.noting = self.starts[0]
        for songs in (None, [], [Song("a", "Uma")]):
            self.page.songs = lambda: songs
            for width, scale, lang in ((782, 1.0, "en"), (882, 1.25, "pt"), (1042, 1.5, "pt"), (1842, 1.0, "en"), (882, 2.0, "pt")):
                with self.subTest(songs=songs, width=width, scale=scale):
                    r = self.render(width, scale, lang)
                    self.assertEqual(r.image.size, (round(width * scale), round(r.height * scale)))
                    for b in r.regions:
                        self.assertTrue(0 <= b.x0 < b.x1 <= width and 0 <= b.y0 < b.y1 <= r.height, b.key)


class TopSongsTest(unittest.TestCase):
    """Músicas mais tocadas, só com o repertório ligado; as sessões recentes passam para a largura toda."""

    def test_follows_the_period(self):
        stats = make_stats(self, 30)
        stats.sessions[2]["tracks"] = {"Faixa A": 600.0}
        stats.sessions[20]["tracks"] = {"Faixa B": 900.0}
        songs = [Song("a", "Música A", tracks=("Faixa A",)), Song("b", "Música B", tracks=("Faixa B",))]
        page = StatsPage(stats, lambda: 30, today=lambda: TODAY, songs=lambda: songs)
        self.assertEqual(page._collect()["songs"], [("Música A", 600.0)])
        page.set_period("all")
        self.assertEqual(page._collect()["songs"], [("Música B", 900.0), ("Música A", 600.0)])

    def test_off_keeps_the_page_as_it_was(self):
        stats = make_stats(self)
        off = StatsPage(stats, lambda: 30, today=lambda: TODAY)
        on = StatsPage(stats, lambda: 30, today=lambda: TODAY, songs=lambda: [])
        self.assertIsNone(off._collect()["songs"])
        t = Translator("pt")
        self.assertGreater(on.render(882, 1.0, t).height, off.render(882, 1.0, t).height)


class NoteInTheWindowTest(unittest.TestCase):
    def test_button_puts_the_cursor_and_closing_saves(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        stats = make_stats(self, 6)
        page = StatsPage(stats, lambda: 30, today=lambda: TODAY)
        win = MainWindow(root, [page], lambda: Translator("pt"), lambda: None)
        self.addCleanup(lambda: win.alive and win.close())
        root.update()
        win.render_page()
        start = stats.sessions[0]["start"]
        page._open_note(start)
        root.update()
        # não olha `page.focused`: o Windows só avisa o foco se a janela estiver na frente das outras
        self.assertEqual(str(win.win.focus_lastfor()), str(win._entries[f"note:{start}"].widget))
        self.assertGreater(win.view.canvasy(0), 0)         # rolou até o campo, no fim da página
        # sem o aviso do foco, o texto de exemplo continua no campo e se mistura com o que o teste escreve
        win._entries[f"note:{start}"].widget.event_generate("<FocusIn>")
        win._entries[f"note:{start}"].widget.insert(0, "Escrita na janela")
        root.update()
        win.close()
        self.assertEqual(stats.sessions[0]["note"], "Escrita na janela")


if __name__ == "__main__":
    unittest.main()
