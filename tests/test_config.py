import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from gr7_presence import files
from gr7_presence.config import DEFAULTS, Config

STRANGE = [None, "", [], {}, "abc", -5, 1.5, True, 10**9, float("inf"), [1], {"a": 1}]


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "config.json"

    def write(self, text: str, later: int = 0) -> None:
        self.path.write_text(text, encoding="utf-8")
        if later:            # numa máquina rápida, duas gravações caem no mesmo instante
            when = self.path.stat().st_mtime + later
            os.utime(self.path, (when, when))

    def on_disk(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_first_time_writes_the_defaults(self):
        self.assertEqual(Config(self.path).data, DEFAULTS)
        self.assertEqual(self.on_disk(), DEFAULTS)

    def test_wrong_types_become_the_default(self):
        """Um tipo trocado à mão fazia cada volta do loop dar erro, e o perfil parava."""
        for key, default in DEFAULTS.items():
            for value in STRANGE:
                self.write(json.dumps({key: value}))
                got = Config(self.path)[key]
                if isinstance(default, (dict, list, bool, str)):
                    self.assertIsInstance(got, type(default), (key, value))
                else:
                    int(got or 0)                     # número, ou vazio
        self.write(json.dumps({"assets": {"logo": 5, "amp": None, "tape": ["x"]}, "buttons": [1, {"label": "a"}]}))
        config = Config(self.path)
        self.assertEqual([config["assets"][k] for k in ("logo", "amp", "tape", "fire")], ["5", "", "tape", "fire"])
        self.assertEqual(config["buttons"], [{"label": "a"}])

    def test_typo_keeps_what_the_person_wrote(self):
        """Uma vírgula a mais, e a primeira opção mudada na janela apagava o arquivo inteiro."""
        broken = '{"language": "en",, }'
        self.write(broken)
        config = Config(self.path)
        config.update("show_tags", False)
        self.assertFalse(self.on_disk()["show_tags"])
        kept = [p for p in self.path.parent.iterdir() if ".corrompido-" in p.name]
        self.assertEqual([p.read_text(encoding="utf-8") for p in kept], [broken])

    def test_not_even_text(self):
        self.path.write_bytes(b"\xff\x00\xfe")
        self.assertEqual(Config(self.path).data, DEFAULTS)

    def test_held_file_is_read_later(self):
        self.write('{"rotate_seconds": 45}')
        with mock.patch.object(files, "read_text", side_effect=PermissionError(13, "preso")):
            config = Config(self.path)
        self.assertEqual(config["rotate_seconds"], DEFAULTS["rotate_seconds"])
        self.assertTrue(config.reload_if_changed())
        self.assertEqual(config["rotate_seconds"], 45)

    def test_window_change_keeps_a_hand_edit(self):
        config = Config(self.path)
        self.write('{"rotate_seconds": 45}', later=5)
        config.update("show_tags", False)          # antes de o loop reler o arquivo
        self.assertEqual((self.on_disk()["rotate_seconds"], self.on_disk()["show_tags"]), (45, False))

    def test_the_loop_hears_the_window_once(self):
        config = Config(self.path)
        self.assertFalse(config.reload_if_changed())
        config.set("welcome_done", True)
        self.assertFalse(config.reload_if_changed())
        config.update("language", "en")
        self.assertTrue(config.reload_if_changed())
        self.assertFalse(config.reload_if_changed())

    def test_disk_that_refuses(self):
        """Sem gravar, a opção vale até fechar o programa; a janela não dá erro."""
        config = Config(self.path)
        with mock.patch("gr7_presence.files.os.replace", side_effect=OSError("disco cheio")):
            config.update("language", "en")
        self.assertEqual((config["language"], self.on_disk()["language"]), ("en", "pt"))
        self.assertTrue(config.reload_if_changed())
        self.assertEqual(config["language"], "en")

    def test_window_and_loop_at_the_same_time(self):
        """O loop relia o arquivo no meio da gravação: "Acesso negado", ou a opção voltava ao que era."""
        config, stop = Config(self.path), threading.Event()

        def loop():
            while not stop.is_set():
                config._mtime = None               # como se o arquivo tivesse mudado no disco
                config.reload_if_changed()
        thread = threading.Thread(target=loop)
        thread.start()
        try:
            for i in range(60):
                config.update("rotate_seconds", 20 + i)
                self.assertEqual(config["rotate_seconds"], 20 + i)
        finally:
            stop.set()
            thread.join()
        self.assertEqual(self.on_disk()["rotate_seconds"], 79)


if __name__ == "__main__":
    unittest.main()
