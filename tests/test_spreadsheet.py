"""A planilha do histórico, e o botão dela nas Estatísticas."""
import csv
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from gr7_presence import spreadsheet
from gr7_presence.i18n import Translator
from gr7_presence.repertoire import Song
from gr7_presence.stats import Stats
from gr7_presence.stats_page import StatsPage

TODAY = date(2026, 12, 19)
SONGS = [Song("a", "Estrada", tracks=("estrada.mp3",)), Song("b", "Chuva")]


def session(day: int, hour: int = 12, **more) -> dict:
    start = datetime(2026, 12, day, hour, 5).timestamp()
    return {"start": start, "end": start + 1830, "seconds": 1830.0, "mode": "standalone", "host": None, "presets": {}, "amps": {}, **more}


class RowsTest(unittest.TestCase):
    def rows(self, *sessions: dict, songs=None, lang="pt") -> list[list[str]]:
        return spreadsheet.rows(list(sessions), songs, Translator(lang))

    def test_one_line_per_session(self):
        s = session(19, presets={"Fumaça": 60.0, "Vidro": 1200.0, "Névoa": 600.0}, amps={"Jump": 30.0, "Plex": 1800.0}, note="solo limpo")
        title, line = self.rows(s)
        self.assertEqual(title, ["Data", "Início", "Fim", "Minutos", "Preset", "Outros presets", "Amplificador", "Anotação"])
        self.assertEqual(line, ["19/12/2026", "12:05", "12:35", "30", "Vidro", "Névoa, Fumaça", "Plex", "solo limpo"])

    def test_presets_only_passed_by_are_left_out(self):
        s = session(19, presets={"Fumaça": 59.0, "Vidro": 1200.0, "Névoa": 600.0, "Eco": 5.0})
        self.assertEqual(self.rows(s)[1][4:6], ["Vidro", "Névoa"])
        self.assertEqual(self.rows(session(19, presets={"Eco": 5.0, "Fumaça": 2.0}))[1][4:6], ["Eco", ""])      # o da sessão fica

    def test_the_newest_first(self):
        self.assertEqual([line[0] for line in self.rows(session(2), session(19), session(7))[1:]], ["19/12/2026", "07/12/2026", "02/12/2026"])

    def test_songs_only_with_the_repertoire(self):
        s = session(19, tracks={"estrada.mp3": 60.0, "outra.mp3": 900.0}, songs={"b": 300.0})
        self.assertEqual(self.rows(s, songs=SONGS)[1][7], "Chuva, Estrada")       # a faixa sem música não entra
        self.assertEqual(self.rows(s, songs=[])[1][7], "")
        self.assertNotIn("Música", self.rows(s)[0])

    def test_in_a_daw(self):
        self.assertEqual(self.rows(session(19, mode="plugin", host="REAPER"))[1][4], Translator("pt")("plugin_host", host="REAPER"))

    def test_a_note_is_not_a_formula(self):
        for note in ("=1+1", "- solo a 80 %", "+ grave", "@todos"):
            self.assertEqual(self.rows(session(19, note=note))[1][-1], "'" + note)

    def test_strange_sessions(self):
        line = self.rows({"start": datetime(2026, 12, 19, 12).timestamp()})[1]
        self.assertEqual(line, ["19/12/2026", "12:00", "12:00", "0", "", "", "", ""])

    def test_english(self):
        title, line = self.rows(session(19), lang="en")
        self.assertEqual((title[0], line[0]), ("Date", Translator("en")("date_full", d=19, m=12, y=2026)))


class SaveTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "planilhas"
        self.t = Translator("pt")

    def save(self, *sessions: dict) -> Path:
        return spreadsheet.save(self.folder, list(sessions), None, self.t, TODAY)

    def test_opens_in_excel(self):
        with mock.patch.object(spreadsheet, "list_separator", return_value=";"):
            path = self.save(session(19, note='diz "assim"; e segue'))
        self.assertEqual(path.name, "Histórico de prática 2026-12-19.csv")
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))                          # sem ela, o Excel estraga os acentos
        self.assertEqual(raw.count(b"\r\n"), 2)
        with path.open(encoding="utf-8-sig", newline="") as f:
            lines = list(csv.reader(f, delimiter=";"))
        self.assertEqual((lines[0][1], lines[1][-1]), ("Início", 'diz "assim"; e segue'))

    def test_never_replaces_one(self):
        first = self.save(session(19))
        first.write_text("a pessoa escreveu aqui", encoding="utf-8")
        self.assertEqual(self.save(session(19)).name, "Histórico de prática 2026-12-19 (2).csv")
        self.assertEqual(self.save(session(19)).name, "Histórico de prática 2026-12-19 (3).csv")
        self.assertEqual(first.read_text(encoding="utf-8"), "a pessoa escreveu aqui")

    def test_half_a_file_is_not_left_behind(self):
        with mock.patch.object(spreadsheet.csv, "writer", side_effect=OSError("disco cheio")), self.assertRaises(OSError):
            self.save(session(19))
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_separator_of_windows(self):
        for found, expected in ((",", ","), (";", ";"), ("|", ";"), ("", ";")):
            with mock.patch.object(spreadsheet.winreg, "QueryValueEx", return_value=(found, 1)):
                self.assertEqual(spreadsheet.list_separator(), expected)
        with mock.patch.object(spreadsheet.winreg, "OpenKey", side_effect=OSError):
            self.assertEqual(spreadsheet.list_separator(), ";")


class ButtonTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stats = Stats(Path(tmp.name) / "stats.json")
        self.stats.sessions[:] = [session(d) for d in (2, 19)]
        self.shown: list[Path] = []
        self.page = StatsPage(self.stats, lambda: 30, today=lambda: TODAY, show_file=self.shown.append)

    def region(self, key: str, width: float = 882):
        return next((r for r in self.page.render(width, 1.0, Translator("pt")).regions if r.key == key), None)

    def test_saves_and_shows(self):
        self.region("export").action()
        saved = list((self.stats.path.parent / "planilhas").iterdir())
        self.assertEqual(len(saved), 1)
        self.assertIsNone(self.region("export"))
        self.region("show_sheet").action()
        self.assertEqual(self.shown, saved)
        self.page.on_show()                       # quem volta à página pode salvar outra
        self.assertTrue(self.region("export"))

    def test_error_and_try_again(self):
        with mock.patch.object(spreadsheet, "save", side_effect=OSError("cheio")), self.assertLogs("gr7_presence", "WARNING"):
            self.region("export").action()
        self.assertIsNone(self.region("show_sheet"))
        self.region("export").action()
        self.assertTrue(self.region("show_sheet"))

    def test_the_note_being_written_goes_too(self):
        self.page._open_note(self.stats.sessions[1]["start"])
        self.page._typed = "ainda escrevendo"
        self.region("export").action()
        saved = next((self.stats.path.parent / "planilhas").iterdir())
        self.assertIn("ainda escrevendo", saved.read_text(encoding="utf-8-sig"))

    def test_fits_every_width(self):
        for sheet in (None, Path("x.csv")):
            self.page._sheet = sheet
            for songs in (None, SONGS):
                self.page.songs = lambda songs=songs: songs
                for width in (782, 882, 1842):
                    r = self.region("show_sheet" if sheet else "export", width)
                    self.assertGreater(r.x0, 24)
                    self.assertLess(r.x1, width - 24)


if __name__ == "__main__":
    unittest.main()
