"""python -m gr7_presence [--console] [--debug] [--preview] [--autostart on|off]"""
from __future__ import annotations

import argparse
import ctypes
import json
import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from .config import DATA_DIR, LOG_PATH, STATS_PATH, Config, turn_hour


def _setup_logging(debug: bool, console: bool) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [RotatingFileHandler(LOG_PATH, maxBytes=512_000, backupCount=2, encoding="utf-8")]
    if console and sys.stdout:
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.DEBUG if debug else logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    for noisy in ("asyncio", "PIL"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def _preview(config: Config) -> int:
    """Mostra os cartões que iriam para o Discord, sem conectar."""
    import time

    from .detector import Target
    from .gr7_state import PresetReader
    from .i18n import Translator
    from .presence import build_activity, build_cards
    from .stats import Stats

    t = Translator(config["language"])
    preset = PresetReader().read()
    target = Target("standalone", 0, time.time() - 3600)
    stats = Stats(STATS_PATH)
    stats.turn_hour = lambda: turn_hour(config)
    summary = stats.summary()
    for card in build_cards(preset, target, summary, config, t):
        activity = build_activity(card, target, config, t, preset.edition if preset else None, "7.0.2")
        print(json.dumps(activity, ensure_ascii=False, indent=2))
    return 0


def _tell_fatal(exc: BaseException) -> None:
    """O programa não conseguiu abrir. Sem terminal (pythonw), só uma mensagem na tela conta para a pessoa."""
    from .i18n import Translator
    try:
        language = Config().data["language"]
    except Exception:
        language = "pt"
    t = Translator(language)
    ctypes.windll.user32.MessageBoxW(None, t("fatal_body", error=f"{type(exc).__name__}: {exc}", path=LOG_PATH),
                                     "GR7 Presence", 0x10)     # ícone de erro


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except Exception as exc:
        logging.getLogger(__name__).exception("O GR7 Presence não conseguiu abrir")
        if sys.stdout is None:
            _tell_fatal(exc)
            return 1
        raise


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gr7_presence", description="Discord Rich Presence para o Guitar Rig 7")
    parser.add_argument("--console", action="store_true", help="roda sem bandeja, com log no terminal")
    parser.add_argument("--debug", action="store_true", help="log detalhado")
    parser.add_argument("--preview", action="store_true", help="mostra os cartões e sai")
    parser.add_argument("--autostart", choices=["on", "off"], help="liga/desliga o início com o Windows e sai")
    args = parser.parse_args(argv)

    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _setup_logging(args.debug, args.console or args.preview)
    from .app_icon import set_app_id
    from .live import set_dpi_aware
    from .migrate import migrate
    set_dpi_aware()
    set_app_id()   # antes de qualquer janela: senão a barra de tarefas mostra o ícone do Python
    threading.excepthook = lambda args: logging.getLogger(__name__).error(
        "Erro na thread %s", args.thread.name if args.thread else "?", exc_info=args[:3])
    try:
        migrate()
    except Exception:      # dados de uma versão antiga em mau estado não podem impedir de abrir
        logging.getLogger(__name__).exception("Não trouxe os dados antigos")
    config = Config()

    if args.preview:
        return _preview(config)
    if args.autostart:
        from . import autostart
        autostart.set_enabled(args.autostart == "on")
        print("Início com o Windows:", "ligado" if autostart.is_enabled() else "desligado")
        return 0

    from .single_instance import SingleInstance
    lock = SingleInstance("GR7PresenceSingleInstance")
    if not lock.acquired:
        logging.getLogger(__name__).info("Já existe uma cópia rodando; mostrando a janela dela")
        lock.ask_to_show()
        return 0

    from .app import PresenceApp
    from .stats import Stats

    app = PresenceApp(config, Stats(STATS_PATH))
    if args.console:
        try:
            app.run()
        except KeyboardInterrupt:
            app.stop()
            app._shutdown()
        return 0

    from .tray import TrayUI
    ui = TrayUI(app, lock.asked_to_show)   # antes do loop: os avisos do loop (versão nova, status) já têm para onde ir
    worker = threading.Thread(target=app.run, name="presence", daemon=True)
    worker.start()
    ui.run()                   # bloqueia até "Sair"
    app.stop()
    worker.join(timeout=10)
    return 0


if __name__ == "__main__":
    sys.exit(main())
