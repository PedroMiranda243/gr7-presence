"""Cópias de segurança: a diária, a limpeza, a segunda pasta e a volta de uma cópia."""
import json
import tempfile
import threading
import unittest
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from gr7_presence import backup as B
from gr7_presence.app import PresenceApp
from gr7_presence.config import Config
from gr7_presence.gr7_state import PresetReader
from gr7_presence.i18n import Translator
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.settings_page import Bad, SettingsPage
from gr7_presence.stats import Stats
from tests.test_achievements import daily

NIGHT = datetime(2026, 12, 24, 20, 14, 30)


def name(when: datetime) -> str:
    return f"gr7-copia-{when:%Y-%m-%d-%H%M%S}.zip"


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "programa" / "dados"
        self.data.mkdir(parents=True)
        self.other = self.root / "OneDrive"
        self.clock = NIGHT
        self.extra = ""
        self.backups = B.Backups(self.data, lambda: self.extra, now=lambda: self.clock.timestamp())

    def write(self, sessions: int = 1, **files):
        (self.data / B.STATS).write_text(json.dumps({"version": 1, "sessions": [{"seconds": 60}] * sessions}), encoding="utf-8")
        for file, text in files.items():
            (self.data / f"{file}.json").write_text(text, encoding="utf-8")

    def names(self, folder: Path | None = None) -> list[str]:
        folder = folder or self.backups.dir
        return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


class MakeTest(Folder):
    def test_what_goes_in(self):
        self.write(conquistas='{"unlocked": {}}', repertorio='{"songs": []}', config='{"language": "en"}')
        made = self.backups.make()
        self.assertEqual((made.when, made.name), (NIGHT, name(NIGHT)))
        self.assertEqual(set(self.backups.read(made.name)), set(B.FILES))
        self.assertEqual(self.names(), [made.name])                       # sem sobras de .tmp

    def test_only_when_something_changed(self):
        self.write()
        self.assertIsNotNone(self.backups.make())
        self.clock += timedelta(days=1)
        self.assertIsNone(self.backups.make())
        self.assertIsNotNone(self.backups.make(force=True))               # o botão "Copiar agora" copia sempre
        self.write(sessions=2)
        self.clock += timedelta(days=1)
        self.assertIsNotNone(self.backups.make())

    def test_two_in_the_same_second(self):
        self.write()
        self.assertEqual(len({self.backups.make(force=True).name for _ in range(3)}), 3)

    def test_nothing_or_broken_files(self):
        self.assertIsNone(self.backups.make(force=True))                  # instalação nova, sem estatísticas
        self.write(conquistas="{estragado")
        with self.assertLogs("gr7_presence.backup", "WARNING"):
            made = self.backups.make()
        self.assertEqual(set(self.backups.read(made.name)), {B.STATS})
        (self.data / B.STATS).write_text("{estragado", encoding="utf-8")
        with self.assertLogs("gr7_presence.backup", "WARNING"):
            self.assertIsNone(self.backups.make(force=True))              # não empurra as boas para fora

    def test_once_a_day(self):
        self.write()
        with mock.patch.object(self.backups, "make", wraps=self.backups.make) as make:
            for _ in range(3):
                self.backups.run_if_due()
            self.assertEqual(make.call_count, 1)
            self.write(sessions=2)
            self.clock += timedelta(days=1)
            self.backups.run_if_due()
            self.assertEqual(make.call_count, 2)
        again = B.Backups(self.data, now=lambda: self.clock.timestamp())  # reabriu no mesmo dia
        self.write(sessions=3)
        again.run_if_due()
        self.assertEqual(len(again.copies()), 2)


    def test_failure_is_tried_again_the_same_day(self):
        self.write()
        with mock.patch("gr7_presence.backup.os.replace", side_effect=PermissionError(13, "preso")):
            with self.assertRaises(OSError):
                self.backups.run_if_due()
        self.backups.run_if_due()                          # não insiste de 5 em 5 segundos
        self.assertEqual(self.backups.copies(), [])
        self.clock += timedelta(seconds=B.RETRY_SECONDS)
        self.backups.run_if_due()
        self.assertEqual(len(self.backups.copies()), 1)


class KeepTest(Folder):
    def test_last_14_and_one_a_month(self):
        copies = [B.Copy(NIGHT - timedelta(days=n), name(NIGHT - timedelta(days=n))) for n in range(600)]
        kept = B.kept(copies)
        self.assertEqual(kept[:14], copies[:14])
        rest = kept[14:]
        self.assertEqual(len(rest), 12)
        self.assertEqual(rest[0].when.date(), date(2026, 12, 10))         # a mais nova das que sobraram de dezembro
        self.assertEqual(rest[1].when.date(), date(2026, 11, 30))
        self.assertEqual(B.kept(reversed(copies)), kept)

    def test_leaves_other_files_alone(self):
        self.write()
        self.backups.dir.mkdir()
        for n in range(1, 21):
            (self.backups.dir / name(NIGHT - timedelta(days=n))).write_bytes(b"x")
        (self.backups.dir / "ferias.zip").write_bytes(b"foto")
        (self.backups.dir / "gr7-copia-2026-99-99-000000.zip").write_bytes(b"?")
        self.backups.make()
        self.assertEqual(len(self.backups.copies()), 15)                  # as 14 últimas e uma das outras de dezembro
        self.assertIn("ferias.zip", self.names())
        self.assertIn("gr7-copia-2026-99-99-000000.zip", self.names())


class SecondFolderTest(Folder):
    def test_mirrors_and_catches_up(self):
        self.write()
        self.extra = str(self.other)
        self.backups.make()
        self.backups.sync()
        self.assertEqual(self.backups.problem, "missing")
        self.assertFalse(self.other.exists())                             # disco desligado: não cria a pasta
        self.other.mkdir()
        (self.other / "notas.txt").write_text("minhas", encoding="utf-8")
        self.clock += timedelta(days=1)
        self.backups.make(force=True)
        self.backups.sync()
        self.assertIsNone(self.backups.problem)
        self.assertEqual(self.names(self.other), [*self.names(), "notas.txt"])

    def test_new_install_finds_the_old_history(self):
        """A pasta do programa se perdeu: na instalação nova, a segunda pasta traz as cópias de volta."""
        self.write(sessions=7)
        self.other.mkdir()
        self.extra = str(self.other)
        made = self.backups.make()
        self.backups.sync()
        new_data = self.root / "novo" / "dados"
        new = B.Backups(new_data, lambda: self.extra, now=lambda: self.clock.timestamp())
        self.assertEqual(new.copies(), [])
        new.sync()
        self.assertEqual([c.name for c in new.copies()], [made.name])
        self.assertEqual(len(new.read(made.name)[B.STATS]["sessions"]), 7)

    def test_cannot_write(self):
        self.write()
        self.other.mkdir()
        self.extra = str(self.other)
        self.backups.make()
        with mock.patch("gr7_presence.backup.shutil.copyfile", side_effect=PermissionError("sem acesso")):
            with self.assertLogs("gr7_presence.backup", "WARNING"):
                self.backups.sync()
        self.assertEqual(self.backups.problem, "write")

    def test_dropping_the_folder_keeps_the_files(self):
        self.write()
        self.other.mkdir()
        self.extra = str(self.other)
        self.backups.make()
        self.backups.sync()
        self.extra = ""
        self.backups.sync()
        self.assertEqual(len(self.names(self.other)), 1)
        self.assertIsNone(self.backups.problem)


class ReadTest(Folder):
    def zip(self, **files) -> str:
        self.backups.dir.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.backups.dir / name(NIGHT), "w") as z:
            for file, text in files.items():
                z.writestr(f"{file}.json", text)
        return name(NIGHT)

    def test_refuses_what_is_not_a_good_copy(self):
        good = '{"sessions": []}'
        cases = [dict(stats="{estragado"), dict(stats='{"sessions": {}}'), dict(stats='{"sessions": [1]}'), dict(stats="[]"),
                 dict(config="{}"), dict(stats=good, conquistas='{"unlocked": []}')]
        for files in cases:
            with self.assertRaises(B.BackupError, msg=files):
                self.backups.read(self.zip(**files))
        (self.backups.dir / name(NIGHT)).write_bytes(b"isto nao e um zip")
        with self.assertRaises(B.BackupError):
            self.backups.read(name(NIGHT))
        for wrong in (name(NIGHT + timedelta(days=1)), "../../stats.json", "ferias.zip"):
            with self.assertRaises(B.BackupError):
                self.backups.read(wrong)

    def test_too_big(self):
        with mock.patch.object(B, "MAX_BYTES", 10), self.assertRaises(B.BackupError):
            self.backups.read(self.zip(stats='{"sessions": []}'))

    def test_ignores_extra_entries(self):
        self.zip(stats='{"sessions": []}')
        with zipfile.ZipFile(self.backups.dir / name(NIGHT), "a") as z:
            z.writestr("../fora.json", "{}")
        self.assertEqual(set(self.backups.read(name(NIGHT))), {B.STATS})


class Program(unittest.TestCase):
    """O programa com 12 dias de prática e uma cópia feita."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "dados"
        self.config = Config(self.base / "config.json")
        self.stats = Stats(self.base / "stats.json")
        self.app = PresenceApp(self.config, self.stats, PresetReader(self.base / "x.tle"),
                               PresetLibrary(self.base, extra_dirs=[]), live_state_path=self.base / "l.json")
        self.stats.sessions = daily(date(2026, 1, 1), 12)
        self.stats.save()
        self.config.set("language", "en")
        self.app.achievements.check(date(2026, 2, 1))
        self.old = self.app.backups.make()

    def later(self):
        """Depois da cópia: mais prática, outra opção e a segunda pasta escolhida."""
        self.stats.sessions += daily(date(2026, 2, 1), 30)
        self.config.set("language", "pt")
        self.config.set("backup_folder", str(self.root / "disco"))
        self.app.achievements.check(date(2026, 3, 20))


class RestoreTest(Program):
    """A volta de uma cópia: estatísticas, conquistas e ajustes."""

    def test_goes_back_and_can_be_undone(self):
        self.later()
        marks = len(self.app.achievements.timeline())
        self.app.restore(self.old.name)
        self.assertEqual(len(self.stats.sessions), 12)
        self.assertEqual(len(json.loads(self.stats.path.read_text(encoding="utf-8"))["sessions"]), 12)
        self.assertLess(len(self.app.achievements.timeline()), marks)
        self.assertEqual(self.config["language"], "en")
        self.assertEqual(self.config["backup_folder"], str(self.root / "disco"))    # a segunda pasta é a de agora
        self.assertTrue(self.config.reload_if_changed())                             # o loop reaplica as opções
        self.app.restore(self.app.backups.copies()[0].name)                         # a mais nova é a de antes
        self.assertEqual(len(self.stats.sessions), 42)
        self.assertEqual(len(self.app.achievements.timeline()), marks)
        self.assertEqual(self.config["language"], "pt")

    def test_bad_copy_changes_nothing(self):
        self.later()
        (self.app.backups.dir / self.old.name).write_bytes(b"estragada")
        with self.assertRaises(B.BackupError):
            self.app.restore(self.old.name)
        self.assertEqual((len(self.stats.sessions), self.config["language"]), (42, "pt"))
        self.assertEqual(len(self.app.backups.copies()), 1)

    def test_disk_full_keeps_the_history(self):
        self.later()
        with mock.patch("gr7_presence.files.os.replace", side_effect=OSError("disco cheio")):
            with self.assertRaises(OSError):
                self.stats.replace([])
        self.assertEqual(len(self.stats.sessions), 42)

    def test_session_going_on(self):
        """A sessão de agora continua; o pedaço dela que veio na cópia não conta duas vezes."""
        start = datetime(2026, 3, 5, 20).timestamp()
        self.stats.start(start, "standalone")
        self.stats.current["seconds"] = 600.0
        self.stats.save()
        middle = self.app.backups.make(force=True)
        self.stats.current["seconds"] = 1800.0
        self.app.restore(middle.name)
        saved = json.loads(self.stats.path.read_text(encoding="utf-8"))["sessions"]
        self.assertEqual([s["seconds"] for s in saved if s["start"] == start], [1800.0])
        self.app.restore(self.old.name)
        self.assertEqual(self.stats.current["seconds"], 1800.0)

    def test_loop_saving_at_the_same_time(self):
        """O loop salva enquanto a janela restaura: no fim, o arquivo é o restaurado, nunca o de antes."""
        self.later()
        stop, errors = threading.Event(), []

        def loop():
            while not stop.is_set():
                try:
                    self.stats.save()
                    self.app.achievements.check(date(2026, 3, 20))
                except Exception as exc:
                    errors.append(exc)
        thread = threading.Thread(target=loop)
        thread.start()
        try:
            for _ in range(5):
                self.app.restore(self.old.name)
                self.assertEqual(len(self.stats.sessions), 12)
        finally:
            stop.set()
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(json.loads(self.stats.path.read_text(encoding="utf-8"))["sessions"]), 12)

    def test_a_broken_backup_does_not_stop_the_loop(self):
        with mock.patch.object(self.app.backups, "run_if_due", side_effect=OSError("disco cheio")):
            with self.assertLogs("gr7_presence.app", "ERROR"):
                self.app._check_backup()


class SettingsBackupTest(Program):
    """A seção dos Ajustes: copiar agora, escolher a pasta e restaurar com confirmação."""

    def setUp(self):
        super().setUp()
        self.t = Translator("pt")
        self.picked = ""
        self.page = SettingsPage(self.config, self.stats, backups=self.app.backups, restore=self.app.restore,
                                 autostart=mock.Mock(is_enabled=lambda: False), pick_folder=lambda host, title: self.picked)
        self.page.host = mock.Mock()
        self.app.backups.sync_in_background = self.app.backups.sync          # na hora, para o teste ver

    def click(self, key: str):
        next(r for r in self.page.render(538, 1.0, self.t).regions if r.key == key).action()

    def rows(self) -> list[tuple[str, str]]:
        return [(row[0], str(row[1])) for row in self.page._backup_rows(self.t)]

    def test_copy_now(self):
        self.click("Copiar agora")
        self.assertEqual(len(self.app.backups.copies()), 2)
        self.assertTrue(self.rows()[0][0].startswith("Última cópia: hoje, "))
        self.assertIn("Cópia feita", self.rows()[0][1])
        with mock.patch.object(self.app.backups, "make", side_effect=OSError("disco cheio")):
            with self.assertLogs("gr7_presence.settings_page", "WARNING"):
                self.click("Copiar agora")
        self.assertIsInstance(self.page._backup_rows(self.t)[0][1], Bad)
        self.page.on_show()                                                  # reabrir a página limpa o recado
        self.assertIn("Uma por dia", self.rows()[0][1])

    def test_choose_the_folder(self):
        self.click("Escolher pasta")                                         # desistiu na janela do Windows
        self.assertEqual(self.config["backup_folder"], "")
        self.picked = str(self.root / "dados" / "copias")
        self.click("Escolher pasta")
        self.assertEqual(self.config["backup_folder"], "")
        self.assertIn("dentro da do programa", self.rows()[1][1])

    def test_folder_on_another_disk(self):
        with tempfile.TemporaryDirectory() as other:
            self.picked = other
            self.click("Escolher pasta")
            self.assertEqual(self.config["backup_folder"], str(Path(other).resolve()))
            self.assertEqual([p.name for p in Path(other).iterdir()], [self.old.name])
            self.click("Tirar")
            self.assertEqual(self.config["backup_folder"], "")
            self.assertEqual(len(list(Path(other).iterdir())), 1)
        self.config.set("backup_folder", other)                              # a pasta sumiu
        self.app.backups.sync()
        self.assertIsInstance(self.page._backup_rows(self.t)[1][1], Bad)

    def test_restore_asks_first(self):
        self.later()
        self.click("restore")
        options, pick = self.page.host.open_menu.call_args.args[3], self.page.host.open_menu.call_args.args[5]
        self.assertEqual(options[0][0], self.old)
        pick(self.old)
        self.assertEqual(len(self.stats.sessions), 42)                       # só perguntou
        self.assertTrue(self.rows()[2][0].startswith("Voltar para hoje, "))
        self.click("Cancelar")
        self.assertEqual(self.rows()[2][0], "Restaurar")
        pick(self.old)
        self.click("Restaurar")
        self.assertEqual(len(self.stats.sessions), 12)
        self.assertIn("Pronto: voltou para hoje", self.rows()[2][1])

    def test_restore_error_in_plain_words(self):
        (self.app.backups.dir / self.old.name).write_bytes(b"estragada")
        self.page._restoring = self.old
        with self.assertLogs("gr7_presence.settings_page", "WARNING"):
            self.click("Restaurar")
        hint = self.page._backup_rows(self.t)[2][1]
        self.assertIsInstance(hint, Bad)
        self.assertIn("ficaram como estavam", hint)

    def test_long_list_in_pages(self):
        copies = [B.Copy(NIGHT - timedelta(days=40 * n), name(NIGHT - timedelta(days=40 * n))) for n in range(23)]
        self.app.backups.copies = lambda: copies
        self.click("restore")
        menu = self.page.host.open_menu
        self.assertEqual((len(menu.call_args.args[3]), menu.call_args.args[3][-1]), (11, (1, "Mais antigas…")))
        menu.call_args.args[5](1)
        menu.call_args.args[5](2)
        self.assertEqual([c for c, _label in menu.call_args.args[3]], copies[20:])
        self.assertIn("/2024, ", menu.call_args.args[3][-1][1])               # de outro ano: a data inteira

    def test_draws_everywhere(self):
        for width in (462, 562, 722, 1522):
            for scale in (1.0, 1.25, 1.5, 2.0):
                for lang in ("pt", "en"):
                    self.assertEqual(self.page.render(width, scale, Translator(lang)).image.width, round(width * scale))
        self.assertEqual(self.page._short_path(r"D:\Musica"), r"D:\Musica")
        self.assertEqual(self.page._short_path(r"C:\a\b\c\d\GR7"), r"C:\…\d\GR7")
        self.assertLessEqual(len(self.page._short_path("C:\\" + "x" * 90)), 44)


if __name__ == "__main__":
    unittest.main()
