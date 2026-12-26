"""Cópias de segurança das estatísticas, das conquistas, do repertório e dos ajustes.

Uma por dia em que algo mudou, num zip em `dados\\copias\\`. Isso protege de um arquivo estragado, mas não
de perder a pasta do programa: para isso há a segunda pasta, que a pessoa escolhe nos Ajustes (no OneDrive
ou em outro disco) e que recebe as mesmas cópias.

A segunda pasta pode ser lenta ou estar desligada, então só a thread `copias` mexe nela; a janela lê a
última lista vista. Aqui só se copia e se lê: quem troca os dados do programa é o `PresenceApp.restore`.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import threading
import time
import zipfile
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Iterable

log = logging.getLogger(__name__)

STATS, ACHIEVEMENTS, REPERTOIRE, CONFIG = "stats.json", "conquistas.json", "repertorio.json", "config.json"
FILES = (STATS, ACHIEVEMENTS, REPERTOIRE, CONFIG)
KEEP_LAST = 14
KEEP_MONTHS = 12
RETRY_SECONDS = 10 * 60
MAX_BYTES = 50 * 1024 * 1024      # décadas de prática cabem com folga; mais que isso não é uma cópia nossa
# Só mexe em arquivo com este nome: a segunda pasta é da pessoa e pode ter outras coisas.
NAME = re.compile(r"^gr7-copia-(\d{4}-\d{2}-\d{2}-\d{6})\.zip$")


class BackupError(Exception):
    """A cópia não pode ser usada (sumiu, está estragada ou não é nossa)."""


@dataclass(frozen=True, order=True)
class Copy:
    when: datetime
    name: str


def _parse(name: str) -> Copy | None:
    m = NAME.match(name)
    try:
        return Copy(datetime.strptime(m[1], "%Y-%m-%d-%H%M%S"), name) if m else None
    except ValueError:                # nome no formato certo com data impossível
        return None


def _list(folder: Path) -> list[Copy]:
    """As cópias de uma pasta, da mais nova para a mais antiga. OSError se não der para ler."""
    return sorted(filter(None, (_parse(e.name) for e in os.scandir(folder))), reverse=True)


def kept(copies: Iterable[Copy]) -> list[Copy]:
    """As que ficam: as 14 mais novas e, das outras, a última de cada mês, por 12 meses."""
    ordered = sorted(set(copies), reverse=True)
    months: dict[tuple[int, int], Copy] = {}
    for c in ordered[KEEP_LAST:]:
        months.setdefault((c.when.year, c.when.month), c)
    return ordered[:KEEP_LAST] + list(months.values())[:KEEP_MONTHS]


def _check(name: str, raw: bytes) -> dict:
    """O conteúdo de um dos arquivos, se ele tem a forma que o programa grava; senão, ValueError."""
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{name} não é um objeto JSON")
    if name == STATS and not (isinstance(data.get("sessions"), list) and all(isinstance(s, dict) for s in data["sessions"])):
        raise ValueError(f"{name} sem a lista de sessões")
    if name == ACHIEVEMENTS and not isinstance(data.get("unlocked"), dict):
        raise ValueError(f"{name} sem as marcas")
    if name == REPERTOIRE and not isinstance(data.get("songs"), list):
        raise ValueError(f"{name} sem a lista de músicas")
    return data


class Backups:
    def __init__(self, data_dir: Path, extra: Callable[[], str] = lambda: "", now: Callable[[], float] = time.time,
                 locks: Iterable = ()):
        self.data_dir = Path(data_dir)
        self.dir = self.data_dir / "copias"
        self.extra = extra                      # a segunda pasta, ou "" (a opção `backup_folder`)
        self.now = now
        # As travas de quem grava os arquivos (Stats, AchievementTracker e Repertoire). No Windows, gravar por cima de um
        # arquivo que outra thread está lendo dá "Acesso negado", e o loop perderia a gravação.
        self.locks = tuple(locks)
        self.problem: str | None = None         # da segunda pasta: "missing" (não achei) ou "write" (não gravou)
        self._extra_copies: list[Copy] = []
        self._day = None                        # o dia em que a cópia automática já foi conferida
        self._retry_at = 0.0                    # depois de uma falha, quando tentar de novo
        self._lock = threading.RLock()          # uma cópia por vez
        self._sync_lock = threading.Lock()      # e uma visita à segunda pasta por vez

    # ---- o que existe ----
    def _local(self) -> list[Copy]:
        try:
            return _list(self.dir)
        except OSError:                         # ainda não há cópia nenhuma
            return []

    def copies(self) -> list[Copy]:
        """Todas, da mais nova para a mais antiga. As da segunda pasta são as da última visita, para a
        janela não travar esperando um disco de rede; numa instalação nova, é por elas que o histórico volta."""
        return sorted({*self._local(), *self._extra_copies}, reverse=True)

    # ---- copiar ----
    def _sources(self) -> dict[str, bytes]:
        """Os arquivos de agora, só os que abrem. Sem estatísticas que abrem, não há o que guardar."""
        with ExitStack() as held:
            for lock in self.locks:
                held.enter_context(lock)
            return self._read_sources()

    def _read_sources(self) -> dict[str, bytes]:
        out = {}
        for name in FILES:
            try:
                raw = (self.data_dir / name).read_bytes()
                _check(name, raw)
                out[name] = raw
            except FileNotFoundError:
                pass
            except ValueError as exc:           # guardar um arquivo estragado empurraria uma cópia boa para fora
                log.warning("%s fora da cópia de segurança: %s", name, exc)
        return out if STATS in out else {}

    def _same_as_last(self, files: dict[str, bytes]) -> bool:
        last = next(iter(self._local()), None)
        if last is None:
            return False
        try:
            with zipfile.ZipFile(self.dir / last.name) as z:
                return set(z.namelist()) == set(files) and all(z.read(n) == raw for n, raw in files.items())
        except (OSError, zipfile.BadZipFile):
            return False

    def make(self, force: bool = False) -> Copy | None:
        """Faz uma cópia agora. Sem `force`, só se algo mudou desde a última: quem fica semanas sem tocar
        não troca as cópias boas por outras iguais. OSError se não der para gravar."""
        with self._lock:
            files = self._sources()
            if not files or (not force and self._same_as_last(files)):
                return None
            when = datetime.fromtimestamp(self.now()).replace(microsecond=0)
            while any(c.when == when for c in self._local()):   # duas no mesmo segundo: nenhuma cobre a outra
                when += timedelta(seconds=1)
            copy = Copy(when, f"gr7-copia-{when:%Y-%m-%d-%H%M%S}.zip")
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.dir / "copia.tmp"
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for name, raw in files.items():
                    z.writestr(name, raw)
            os.replace(tmp, self.dir / copy.name)
            self._prune(self.dir, self._local())
            log.info("Cópia de segurança feita: %s", copy.name)
            return copy

    def run_if_due(self) -> None:
        """O loop chama a cada passo; a cópia é conferida uma vez por dia e ao abrir o programa. Se ela falha
        (um arquivo preso, o disco cheio), tenta de novo dali a pouco: um dia sem cópia é o dia em que falta."""
        today = datetime.fromtimestamp(self.now()).date()
        if self._day == today or self.now() < self._retry_at:
            return
        last = next(iter(self._local()), None)
        if last is None or last.when.date() != today:
            self._retry_at = self.now() + RETRY_SECONDS
            self.make()
        self._day, self._retry_at = today, 0.0
        self.sync_in_background()

    @staticmethod
    def _prune(folder: Path, copies: list[Copy]) -> None:
        for c in set(copies) - set(kept(copies)):
            try:
                (folder / c.name).unlink()
            except OSError as exc:
                log.debug("Não apaguei a cópia antiga %s: %s", c.name, exc)

    # ---- a segunda pasta ----
    def sync_in_background(self) -> None:
        if self.extra().strip() or self._extra_copies or self.problem:
            threading.Thread(target=self.sync, name="copias", daemon=True).start()

    def sync(self) -> None:
        """Leva para a segunda pasta as cópias que faltam lá e atualiza a lista. Se o disco estava
        desligado, as que se perderam vão na próxima vez."""
        with self._sync_lock:
            text = self.extra().strip()
            if not text:
                self._extra_copies, self.problem = [], None
                return
            folder = Path(text)
            try:
                if not folder.is_dir():         # não cria: um disco desligado viraria uma pasta no lugar errado
                    raise FileNotFoundError(text)
                there = _list(folder)
            except OSError as exc:
                log.info("Segunda pasta das cópias indisponível: %s", exc)
                self.problem = "missing"
                return
            self._extra_copies = there
            try:
                local = self._local()
                for c in set(kept([*there, *local])) & (set(local) - set(there)):
                    tmp = folder / f"{c.name}.tmp"
                    shutil.copyfile(self.dir / c.name, tmp)
                    os.replace(tmp, folder / c.name)
                self._prune(folder, _list(folder))
                self._extra_copies = _list(folder)
                self.problem = None
            except OSError as exc:
                log.warning("Não consegui gravar na segunda pasta das cópias: %s", exc)
                self.problem = "write"

    # ---- ler para restaurar ----
    def read(self, name: str) -> dict[str, dict]:
        """O conteúdo de uma cópia, já conferido: {arquivo: dados}. BackupError se ela não serve."""
        if not _parse(name):
            raise BackupError("nome desconhecido")
        folders = [self.dir] + ([Path(self.extra().strip())] if self.extra().strip() else [])
        path = next((f / name for f in folders if (f / name).is_file()), None)
        if path is None:
            raise BackupError("a cópia não está mais lá")
        try:
            with zipfile.ZipFile(path) as z:
                out = {}
                for info in z.infolist():
                    if info.filename not in FILES:
                        continue
                    if info.file_size > MAX_BYTES:
                        raise BackupError(f"{info.filename} grande demais")
                    out[info.filename] = _check(info.filename, z.read(info))
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            raise BackupError(str(exc)) from exc
        if STATS not in out:
            raise BackupError("sem as estatísticas")
        return out
