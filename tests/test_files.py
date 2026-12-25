import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gr7_presence import files


class FilesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "dados" / "x.json"
        wait = mock.patch.object(files, "WAIT", 0)
        wait.start()
        self.addCleanup(wait.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_write_and_read(self):
        files.write_text(self.path, "é")
        self.assertEqual(files.read_text(self.path), "é")
        self.path.write_text("é", encoding="utf-8-sig")          # salvo pelo Bloco de Notas antigo
        self.assertEqual(files.read_text(self.path), "é")
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["x.json"])

    def test_waits_for_a_file_held_for_a_moment(self):
        files.write_text(self.path, "antigo")
        real, tries = files.os.replace, []

        def busy(a, b):
            tries.append(1)
            if len(tries) < 3:
                raise PermissionError(13, "preso")
            real(a, b)
        with mock.patch("gr7_presence.files.os.replace", busy):
            files.write_text(self.path, "novo")
        self.assertEqual((files.read_text(self.path), len(tries)), ("novo", 3))

    def test_gives_up_and_keeps_the_old_one(self):
        files.write_text(self.path, "antigo")
        with mock.patch("gr7_presence.files.os.replace", side_effect=PermissionError(13, "preso")) as replace:
            with self.assertRaises(PermissionError):
                files.write_text(self.path, "novo")
        self.assertEqual((files.read_text(self.path), replace.call_count), ("antigo", files.TRIES))

    def test_missing_is_missing(self):
        with self.assertRaises(FileNotFoundError):
            files.read_text(self.path)


if __name__ == "__main__":
    unittest.main()
