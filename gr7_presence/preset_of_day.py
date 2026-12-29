"""O preset do dia: um que a pessoa nunca tocou, sugerido no Painel uma vez por dia. Vem desligado (`preset_of_day`).

A biblioteca do Guitar Rig também tem sons de bateria, teclado e voz: só vale o do instrumento que a pessoa mais toca. Para
saber de qual um preset é, precisa abrir o arquivo dele, então a escolha é feita numa thread, sorteando até achar. Ela fica
em `dados\\preset-do-dia.json`, para o de hoje ser o mesmo se o programa reiniciar.
"""
from __future__ import annotations

import json
import logging
import random
import threading
import time
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Callable

from . import files
from .gr7_state import PresetInfo
from .preset_library import PresetLibrary
from .stats import Stats

log = logging.getLogger(__name__)

TRIES = 400                 # presets abertos numa escolha: só 1 em cada 20 é de baixo, e cada um leva uns 5 ms
RETRY_SECONDS = 60.0        # sem nada para sugerir (ou com um erro), só tenta de novo depois disso
PLAYED_SECONDS = 60
GUITAR = "Guitar"
MAX_STYLES = 2


@dataclass(frozen=True)
class Pick:
    """A sugestão de um dia de prática."""
    day: str
    name: str
    factory: bool = True
    amp: str = ""
    styles: tuple[str, ...] = ()


def clean_pick(raw) -> Pick | None:
    """O que está gravado, se tem a forma certa; senão, o programa escolhe outro."""
    if not isinstance(raw, dict) or not all(isinstance(raw.get(key), str) and raw[key] for key in ("day", "name")):
        return None
    styles = raw.get("styles") if isinstance(raw.get("styles"), list) else []
    return Pick(raw["day"], raw["name"], raw.get("factory") is not False, raw["amp"] if isinstance(raw.get("amp"), str) else "",
                tuple(s for s in styles if isinstance(s, str))[:MAX_STYLES])


def instrument(sessions: list[dict]) -> str:
    """A fonte mais tocada ("Guitar" ou "Bass"). O histórico só guarda isso desde a 1.5.0: sem nada, guitarra."""
    total: Counter = Counter()
    for s in sessions:
        total.update({name: secs for name, secs in (s.get("sources") or {}).items() if name in (GUITAR, "Bass")})
    return total.most_common(1)[0][0] if total else GUITAR


class PresetOfDay:
    """A janela pede com `get` a cada desenho; a escolha roda numa thread, uma por vez."""

    def __init__(self, library: PresetLibrary, stats: Stats, path: Path, pick: Callable[[list], None] = random.shuffle):
        self.library = library
        self.stats = stats
        self.path = Path(path)
        self._shuffle = pick
        self._lock = threading.Lock()
        self._pick: Pick | None = None
        self._skipped: list[str] = []          # os recusados no "Sugerir outro", para não voltarem no mesmo dia
        self._choosing = False
        self._last_try = float("-inf")
        self._load()

    # ---- arquivo ----
    def _load(self) -> None:
        try:
            data = json.loads(files.read_text(self.path))
            self._pick = clean_pick(data.get("pick"))
            self._skipped = [name for name in data.get("skipped") or [] if isinstance(name, str)]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError, TypeError) as exc:      # é só uma sugestão: escolhe outra
            log.warning("Não consegui ler o preset do dia (%s)", type(exc).__name__)

    def _save(self) -> None:
        try:
            files.write_text(self.path, json.dumps({"pick": asdict(self._pick) if self._pick else None,
                                                    "skipped": self._skipped}, ensure_ascii=False, indent=1))
        except OSError as exc:
            log.warning("Não consegui gravar o preset do dia: %s", exc)

    # ---- para o Painel ----
    def get(self) -> Pick | None:
        """O preset de hoje; None enquanto ele é escolhido ou se não há nada para sugerir."""
        today = self.stats.today().isoformat()
        with self._lock:
            if self._pick and self._pick.day == today:
                return self._pick
            if self._choosing or time.monotonic() - self._last_try < RETRY_SECONDS:
                return None
            if self._pick:                     # virou o dia: os recusados de ontem podem voltar
                self._pick, self._skipped = None, []
        self._start()
        return None

    def another(self) -> None:
        """"Sugerir outro": o de agora continua à mostra até o novo chegar."""
        with self._lock:
            if self._pick and self._pick.name not in self._skipped:
                self._skipped.append(self._pick.name)
        self._start()

    @property
    def choosing(self) -> bool:
        return self._choosing

    def played(self, pick: Pick) -> float:
        """Os segundos que a pessoa já tocou com ele: antes da sugestão, eram zero."""
        return sum((s.get("presets") or {}).get(pick.name, 0.0) for s in self.stats.snapshot())

    # ---- escolher ----
    def _start(self) -> None:
        with self._lock:
            if self._choosing:
                return
            self._choosing = True
            self._last_try = time.monotonic()
        threading.Thread(target=self._run, name="preset-do-dia", daemon=True).start()

    def _run(self) -> None:
        try:
            found = self.choose()
            with self._lock:
                if found:
                    self._pick = found
                self._save()
        except Exception:
            log.exception("Falha ao escolher o preset do dia")
        finally:
            self._choosing = False

    def choose(self) -> Pick | None:
        sessions = self.stats.snapshot()
        played = {name.lower() for s in sessions for name in s.get("presets") or {}}
        skipped = {name.lower() for name in self._skipped}
        wanted = instrument(sessions)
        left = [entry for key, entry in self.library.index.items() if key not in played and key not in skipped]
        self._shuffle(left)
        for name, _path, factory in left[:TRIES]:
            info = self.library.load(name)
            # O nome de dentro do arquivo é o que vai para o histórico: se não for o mesmo, não daria para saber que foi tocado.
            if info and info.input_source == wanted and (info.name or "").lower() == name.lower():
                return Pick(self.stats.today().isoformat(), info.name, factory, info.amp or "", _styles(info))
        log.info("Nenhum preset para sugerir hoje, entre %d que faltam tocar", len(left))
        return None


def _styles(info: PresetInfo) -> tuple[str, ...]:
    return tuple(dict.fromkeys([*info.genres[:1], *info.characters[:1], *info.genres[1:]]))[:MAX_STYLES]
