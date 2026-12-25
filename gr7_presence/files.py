"""Ler e gravar os arquivos de `dados\\` sem perder o que a pessoa já tem.

No Windows, o antivírus, o OneDrive, o Bloco de Notas ou outra thread podem segurar um arquivo por um
instante, e ler ou gravar nessa hora dá "Acesso negado". Tentar de novo resolve quase sempre. Quando não
resolve, quem chama recebe o OSError e decide: nunca se trata "não consegui ler" como "não existe nada",
porque a próxima gravação apagaria o histórico.
"""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from typing import Callable, TypeVar

TRIES = 8
WAIT = 0.1       # no pior caso, menos de 1 segundo parado

T = TypeVar("T")


def _patiently(action: Callable[[], T]) -> T:
    for left in range(TRIES - 1, -1, -1):
        try:
            return action()
        except PermissionError:
            if not left:
                raise
            time.sleep(WAIT)
    raise AssertionError("inalcançável")


def read_text(path: Path) -> str:
    """O texto do arquivo, com ou sem BOM (o Bloco de Notas antigo põe um)."""
    return _patiently(lambda: path.read_text(encoding="utf-8-sig"))


def write_text(path: Path, text: str) -> None:
    """Grava ao lado e troca de uma vez: quem lê vê o arquivo antigo ou o novo, nunca a metade. O `fsync`
    garante que o conteúdo chegou ao disco antes da troca; sem ele, uma queda de luz deixa o arquivo vazio."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    _patiently(lambda: os.replace(tmp, path))


def aside(path: Path) -> Path:
    """O nome da cópia de um arquivo que não dá para usar: `stats.corrompido-1766700000.json`."""
    return path.with_suffix(f".corrompido-{int(time.time())}{path.suffix}")


def move_aside(path: Path) -> Path:
    """Tira do caminho um arquivo estragado, sem apagar. OSError se não der."""
    target = aside(path)
    _patiently(lambda: os.replace(path, target))
    return target


def copy_aside(path: Path) -> Path | None:
    """Guarda uma cópia de um arquivo que está para ser gravado por cima; None se não der."""
    target = aside(path)
    try:
        shutil.copyfile(path, target)
    except OSError:
        return None
    return target
