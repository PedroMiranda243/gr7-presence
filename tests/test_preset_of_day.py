"""O preset do dia: a escolha, o arquivo e o botão que abre um preset solto."""
import json
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from gr7_presence import preset_of_day as D
from gr7_presence.i18n import Translator
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.preset_of_day import Pick, PresetOfDay, clean_pick, instrument
from gr7_presence.preset_opener import JUST_DONE, PresetOpener
from gr7_presence.stage import ASKING, DONE, FAILED, LOOSE, RUNNING, Status
from gr7_presence.stats import Stats
from gr7_presence.ui_kit import Painter
from tests.sinteticos import FUNK, ngrr

NOON = datetime(2026, 12, 19, 12).timestamp()


def preset(name: str, source: str = "Guitar") -> dict:
    tags = [("Amplifiers", "Plex"), ("Genres", "Funk & Soul"), ("Genres", "Rock"), ("Characters", "Crunch"), ("Input Sources", source)]
    return {**FUNK, "name": name, "tags": tags}


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "presets").mkdir()
        self.stats = Stats(self.dir / "stats.json")
        self.day = datetime(2026, 12, 19).date()
        self.stats.today = lambda: self.day
        self.path = self.dir / "preset-do-dia.json"

    def add(self, name: str, source: str = "Guitar", file: str | None = None) -> None:
        (self.dir / "presets" / f"{file or name}.ngrr").write_bytes(ngrr(preset(name, source)))

    def make(self) -> PresetOfDay:
        """Sem sorteio: na ordem do nome."""
        library = PresetLibrary(self.dir / "nada", [self.dir / "presets"])
        return PresetOfDay(library, self.stats, self.path, pick=lambda left: left.sort())

    def wait(self, day: PresetOfDay) -> Pick | None:
        day.get()
        limit = time.monotonic() + 10
        while day.choosing and time.monotonic() < limit:
            time.sleep(0.005)
        return day.get()

    def play(self, name: str, seconds: float = 600.0, source: str = "Guitar") -> None:
        self.stats.sessions.append({"start": NOON, "end": NOON + seconds, "seconds": seconds, "presets": {name: seconds}, "amps": {},
                                    "sources": {source: seconds}})


class ChooseTest(Folder):
    def test_never_played(self):
        for name in ("Azul", "Branco", "Cinza"):
            self.add(name)
        self.play("azul")                                    # o nome do histórico pode ter outra caixa
        self.assertEqual(self.wait(self.make()), Pick("2026-12-19", "Branco", False, "Plex", ("Funk & Soul", "Crunch")))

    def test_only_of_the_instrument_the_person_plays(self):
        self.add("A Bateria", "Drums")
        self.add("Baixo", "Bass")
        self.add("Guitarra")
        self.assertEqual(self.wait(self.make()).name, "Guitarra")
        self.path.unlink()
        self.play("Outro", source="Bass")
        self.assertEqual(self.wait(self.make()).name, "Baixo")
        self.assertEqual(instrument([{"sources": {"Drums": 900.0, "Bass": 5.0}}, {}]), "Bass")

    def test_name_inside_the_file_must_be_the_same(self):
        self.add("Outro Nome", file="Antigo")                # tocado, ele iria para o histórico com o nome de dentro
        self.assertIsNone(self.wait(self.make()))

    def test_the_same_all_day_and_after_a_restart(self):
        for name in ("Azul", "Branco"):
            self.add(name)
        first = self.wait(self.make())
        self.play(first.name)                                # já tocado hoje: continua sendo o do dia
        again = self.make()
        self.assertEqual(again.get(), first)
        self.assertEqual(again.played(first), 600.0)
        self.day = datetime(2026, 12, 20).date()
        self.assertEqual(self.wait(again).name, "Branco")

    def test_suggest_another(self):
        for name in ("Azul", "Branco"):
            self.add(name)
        day = self.make()
        self.wait(day)
        day.another()
        self.assertIsNotNone(day.get())                      # o de agora fica até o novo chegar
        self.assertEqual(self.wait(day).name, "Branco")
        self.assertEqual(self.wait(self.make()).name, "Branco")
        day.another()                                        # não há mais nenhum: fica o que está
        self.assertEqual(self.wait(day).name, "Branco")

    def test_nothing_to_suggest_does_not_keep_trying(self):
        day = self.make()
        self.assertIsNone(self.wait(day))
        with mock.patch.object(day, "choose") as choose:
            self.assertIsNone(day.get())
            choose.assert_not_called()

    def test_gives_up_after_many(self):
        for i in range(5):
            self.add(f"Bateria {i}", "Drums")
        self.add("Guitarra")
        with mock.patch.object(D, "TRIES", 5):
            self.assertIsNone(self.wait(self.make()))

    def test_an_error_does_not_stop_the_next_day(self):
        self.add("Azul")
        day = self.make()
        with mock.patch.object(day, "choose", side_effect=RuntimeError("x")), self.assertLogs("gr7_presence", "ERROR"):
            self.assertIsNone(self.wait(day))
        self.assertFalse(day.choosing)
        with mock.patch.object(D, "RETRY_SECONDS", 0):
            self.assertEqual(self.wait(day).name, "Azul")


class FileTest(Folder):
    def test_strange_files(self):
        self.add("Azul")
        for text in ("", "{", "[]", "3", '{"pick": 3, "skipped": 5}', '{"pick": {"day": "2026-12-19", "name": 7}}',
                     '{"pick": {"day": "2026-12-19"}, "skipped": [1, null]}'):
            self.path.write_text(text, encoding="utf-8")
            self.assertEqual(self.wait(self.make()).name, "Azul", text)

    def test_wrong_types_inside(self):
        self.assertEqual(clean_pick({"day": "d", "name": "n", "factory": 0, "amp": 3, "styles": ["Rock", 4, "Blues", "Jazz"]}),
                         Pick("d", "n", True, "", ("Rock", "Blues")))
        self.assertIsNone(clean_pick({"day": "d", "name": ""}))

    def test_what_is_written(self):
        self.add("Azul")
        self.wait(self.make())
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual((data["pick"]["name"], data["skipped"]), ("Azul", []))


class FakeStage:
    def __init__(self):
        self.status = None
        self.busy = False
        self.asked = []

    def prepare(self, song, force=False):
        self.asked.append((song.id, song.stage.preset, song.stage.file, force))
        self.status, self.busy = Status(song.id, RUNNING, "stage_checking"), True

    def end(self, state, text):
        self.status, self.busy = Status(self.status.song, state, text), False

    def dismiss(self):
        self.status = None

    def status_of(self, song_id):
        return self.status if self.status and self.status.song == song_id else None


class OpenerTest(unittest.TestCase):
    def setUp(self):
        self.stage = FakeStage()
        self.page = mock.Mock()
        self.opener = PresetOpener(self.page, self.stage)
        self.t = Translator("pt")

    def says(self) -> str | None:
        found = self.opener.says("Vidro", self.t)
        return found and found["text"]

    def press(self, i: int) -> None:
        self.opener.says("Vidro", self.t)["buttons"][i][1]()

    def test_opens(self):
        self.assertIsNone(self.says())
        self.opener.open("Vidro")
        self.assertEqual(self.stage.asked, [(LOOSE + "Vidro", "Vidro", "", False)])
        self.assertEqual(self.says(), "Trocando o preset no Guitar Rig…")
        self.assertIsNone(self.opener.says("Outro", self.t))
        self.stage.end(DONE, "stage_done")
        self.assertEqual(self.says(), "Aberto no Guitar Rig.")
        self.stage.status = Status(self.stage.status.song, DONE, "stage_done", (), time.time() - JUST_DONE - 1)
        self.assertIsNone(self.says())

    def test_asks_before_losing_a_sound(self):
        self.opener.open("Vidro")
        self.stage.end(ASKING, "stage_ask")
        self.assertEqual(self.says(), self.t("stage_ask"))
        self.press(0)                                        # Trocar
        self.assertEqual(self.stage.asked[-1][-1], True)
        self.stage.end(ASKING, "stage_ask")
        self.press(1)                                        # Cancelar
        self.assertIsNone(self.says())

    def test_failed(self):
        self.opener.open("Vidro")
        self.stage.end(FAILED, "stage_err_no_preset")
        self.assertEqual(self.says(), "Este preset não está mais no Guitar Rig.")
        self.press(0)                                        # Tentar de novo: ainda pergunta, se precisar
        self.assertEqual(self.stage.asked[-1][-1], False)
        self.stage.end(FAILED, "stage_err_closed")
        self.press(1)
        self.assertIsNone(self.says())

    def test_watches_while_it_runs(self):
        self.opener.open("Vidro")
        ms, again = self.page.host.later.call_args.args
        self.page.on_change.reset_mock()
        again()                                              # nada mudou: não redesenha à toa
        self.page.on_change.assert_not_called()
        self.stage.end(DONE, "stage_done")
        self.page.host.later.reset_mock()
        again()
        self.page.on_change.assert_called_once()
        self.page.host.later.assert_not_called()

    def test_height_has_room_for_the_text(self):
        p = Painter(400, 200, 1.0)
        self.opener.open("Vidro")
        self.stage.end(ASKING, "stage_ask_closed")
        says = self.opener.says("Vidro", self.t)
        self.assertGreater(self.opener.height(p, says, 200), self.opener.height(p, says, 380))
        regions: list = []
        self.opener.draw(p, 0, 0, 380, says, regions)
        self.assertEqual(len(regions), 2)
        self.assertAlmostEqual(max(r.y1 for r in regions), self.opener.height(p, says, 380))


if __name__ == "__main__":
    unittest.main()
