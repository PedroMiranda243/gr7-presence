"""A planilha do histórico: um arquivo .csv que o Excel abre, com uma linha por sessão, da mais nova para a mais antiga.

Fica em `dados\\planilhas\\` e nunca substitui uma que já existe: a pessoa pode ter escrito nela. O separador é o que o
Windows usa (`;` em português, `,` em inglês): com o outro, o Excel põe a linha inteira numa coluna só. O arquivo começa
com a marca do UTF-8 (BOM), sem a qual o Excel estraga os acentos.
"""
from __future__ import annotations

import csv
import winreg
from datetime import date, datetime
from pathlib import Path

from .achievements import DISTINCT_SECONDS
from .i18n import Translator
from .repertoire import Song, song_names

FOLDER = "planilhas"
FORMULA = ("=", "+", "-", "@")      # com um destes no começo, o Excel lê o texto como uma conta e mostra um erro


def list_separator() -> str:
    """O separador de lista do Windows, que o Excel usa para abrir um .csv."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
            found = str(winreg.QueryValueEx(key, "sList")[0])
    except OSError:
        found = ""
    return found if found in (";", ",") else ";"


def _text(value: str) -> str:
    """Um texto da pessoa numa célula: "- solo a 80 %" é uma anotação, não uma conta."""
    return f"'{value}" if value.startswith(FORMULA) else value


def _by_time(values: dict | None) -> list[str]:
    return sorted(values or {}, key=lambda name: -values[name])


def _others(values: dict | None) -> str:
    """Os outros presets da sessão. Quem procura um som passa por dezenas: só entram os de 1 minuto ou mais, como nas conquistas."""
    return ", ".join(name for name in _by_time(values)[1:] if values[name] >= DISTINCT_SECONDS)


def rows(sessions: list[dict], songs: list[Song] | None, t: Translator) -> list[list[str]]:
    """O título das colunas e uma linha por sessão. A coluna das músicas só existe com o repertório ligado."""
    columns = ["date", "start", "end", "minutes", "preset", "others", "amp", *(["song"] if songs is not None else []), "note"]
    out = [[t(f"sheet_{column}") for column in columns]]
    for s in sorted(sessions, key=lambda s: s.get("start", 0), reverse=True):
        seconds = s.get("seconds") or 0
        start = datetime.fromtimestamp(s.get("start", 0))
        end = datetime.fromtimestamp(max(s.get("start", 0), s.get("end") or s.get("start", 0) + seconds))
        presets, amps = _by_time(s.get("presets")), _by_time(s.get("amps"))
        name = presets[0] if presets else t("plugin_host", host=s["host"]) if s.get("mode") == "plugin" and s.get("host") else ""
        values = {"date": t("date_full", d=start.day, m=start.month, y=start.year), "start": f"{start:%H:%M}", "end": f"{end:%H:%M}",
                  "minutes": str(int(seconds // 60)), "preset": _text(name), "others": _text(_others(s.get("presets"))),
                  "amp": _text(amps[0] if amps else ""), "note": _text(s.get("note") or "")}
        if songs is not None:
            values["song"] = _text(", ".join(song_names(s, songs)))
        out.append([values[column] for column in columns])
    return out


def save(folder: Path, sessions: list[dict], songs: list[Song] | None, t: Translator, today: date) -> Path:
    """Grava a planilha com a data no nome e devolve onde ela ficou. OSError se não der."""
    content = rows(sessions, songs, t)
    folder.mkdir(parents=True, exist_ok=True)
    name, n = t("sheet_file", day=today.isoformat()), 1
    while (path := folder / (f"{name}.csv" if n == 1 else f"{name} ({n}).csv")).exists():
        n += 1
    try:
        with path.open("x", encoding="utf-8-sig", newline="") as out:
            csv.writer(out, delimiter=list_separator()).writerows(content)
    except OSError:                       # disco cheio: metade de uma planilha é pior que nenhuma
        path.unlink(missing_ok=True)
        raise
    return path
