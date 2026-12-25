import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pystray
from PIL import Image

from gr7_presence.app import PresenceApp
from gr7_presence.config import DEFAULTS
from gr7_presence.gr7_state import PresetReader
from gr7_presence.preset_library import PresetLibrary
from gr7_presence.stats import Stats
from gr7_presence.updates import Release, UpdateChecker
from tests.bandeja import keep, tray_ui


class FakeConfig(dict):
    def __getitem__(self, key):
        return self.get(key, DEFAULTS.get(key))


class NotificationTest(unittest.TestCase):
    """O pystray põe o ícone na bandeja um instante depois de abrir; notificação antes disso some."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        app = PresenceApp(FakeConfig(copy.deepcopy(DEFAULTS)), Stats(base / "s.json"), PresetReader(base / "x.tle"),
                          PresetLibrary(base, extra_dirs=[]), live_state_path=base / "l.json",
                          updates=UpdateChecker("1.2.0", fetch=lambda: None))
        self.ui = tray_ui(app)
        self.addCleanup(self.ui.root.destroy)
        self.ui.icon = mock.Mock(visible=False)

    def test_waits_for_the_icon(self):
        self.ui.app.on_update(Release("1.3.0", "https://exemplo"))
        self.ui._drain()
        self.ui.icon.notify.assert_not_called()
        self.ui.icon.update_menu.assert_called()   # o item do menu não espera nada

        self.ui.icon.visible = True
        self.ui._drain()
        self.ui.icon.notify.assert_called_once()
        self.assertIn("1.3.0", self.ui.icon.notify.call_args.args[1])
        self.ui._drain()
        self.ui.icon.notify.assert_called_once()   # e só uma vez

    def test_release_found_before_the_tray_existed(self):
        app = self.ui.app
        app.updates.available = Release("1.3.0", "https://exemplo")   # achada antes da bandeja
        ui = tray_ui(app)
        self.addCleanup(ui.root.destroy)
        ui.icon = mock.Mock(visible=True)
        ui._drain()
        ui.icon.notify.assert_called_once()
        self.assertIn("1.3.0", ui.icon.notify.call_args.args[1])

    def test_update_result_also_waits(self):
        with mock.patch("gr7_presence.tray.updates.pop_last_result", return_value={"ok": True, "para": "1.3.0"}):
            self.ui._announce_last_update()
        self.ui.icon.notify.assert_not_called()
        self.ui.icon.visible = True
        self.ui._drain()
        self.assertIn("1.3.0", self.ui.icon.notify.call_args.args[0])

    def test_one_bad_request_does_not_kill_the_tray(self):
        """Com o Explorer reiniciando, trocar o ícone dá erro. A fila parava de ser lida, e nem o "Sair" do menu
        funcionava mais."""
        self.ui.icon.update_menu.side_effect = OSError("a bandeja não respondeu")
        self.ui._queue.put(("status", "x", True))
        self.ui._queue.put(("note", "Título", "Texto"))
        with self.assertLogs("gr7_presence.tray", "ERROR"), mock.patch.object(self.ui.root, "after") as after:
            self.ui._drain()
        self.assertEqual(self.ui._notes, [("Título", "Texto")])
        after.assert_called_once_with(250, self.ui._drain)

    def test_opened_again_shows_the_window(self):
        asked = [True]
        self.ui.asked_to_show = lambda: bool(asked) and asked.pop()
        with mock.patch.object(self.ui, "_show_main") as show:
            self.ui._drain()
            self.ui._drain()
        show.assert_called_once_with("dashboard")

    def test_icon_waits_for_the_taskbar(self):
        """No login, a barra de tarefas pode não estar pronta: o ícone é posto assim que ela aceitar."""
        class Icon:
            tries, shown = 0, False

            @property
            def visible(self):
                return self.shown

            @visible.setter
            def visible(self, value):
                self.tries += 1
                if self.tries < 3:
                    raise OSError("sem barra de tarefas")
                self.shown = value
        icon = Icon()
        with mock.patch("gr7_presence.tray.ICON_WAIT", 0):
            self.ui._put_icon(icon)
        self.assertEqual((icon.visible, icon.tries), (True, 3))

    def test_window_errors_go_to_the_log(self):
        """O pythonw não tem terminal: o erro num clique sumia sem deixar rastro."""
        with self.assertLogs("gr7_presence.tray", "ERROR") as logs:
            self.ui.root.after(0, lambda: 1 / 0)
            self.ui.root.update()
        self.assertIn("ZeroDivisionError", logs.output[0])



class IconRegistrationTest(unittest.TestCase):
    """O pystray registra cada ícone com o endereço do objeto: guardados (tests/bandeja.py), não colidem."""

    def test_many_icons_in_one_run(self):
        image = Image.new("RGB", (16, 16))
        for _ in range(30):   # sem o keep, o segundo nasce no endereço do primeiro e o Windows recusa
            keep(pystray.Icon("gr7_presence", image, "GR7 Presence"))


if __name__ == "__main__":
    unittest.main()
