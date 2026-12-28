"""Monta o estado com que o Guitar Rig 7 abre (`LastEditBuffer.tle`) com outro preset e uma faixa no Tape Deck.

Ao abrir, o Guitar Rig volta para onde estava quando fechou, e é este arquivo que diz onde. Trocar o preset e a
faixa nele, com o Guitar Rig fechado, faz ele abrir já com o palco pronto (`stage.py`). Aqui só se monta o
conteúdo: quem guarda a cópia e grava é o `stage.py`.

O arquivo é um cabeçalho e uma fila de blocos zlib (ver `gr7_state.py`): `info` tem o nome do preset, `prst` o rack
e `guis` a lista de presets da tela. O XML do rack vem depois de b" LMX", u32 (versão) e u32 (tamanho).
"""
from __future__ import annotations

import math
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass
from xml.dom import minidom
from xml.sax.saxutils import quoteattr

from .gr7_state import read_blocks

FILE_SIZE = 8192                           # o Guitar Rig grava em pedaços deste tamanho
PRESET_PARTS = ("Macros", "Preset Volume", "Sidechain Input", "Metronome")     # o que, fora do rack, é do preset
LOOP_MACHINE = '\n      <component id="53000"'


@dataclass(frozen=True)
class Deck:
    """O Tape Deck Pre. Sem arquivo, ele abre vazio. `start` e `end` vão de 0 (começo da faixa) a 1 (fim)."""
    path: str = ""
    speed: int = 100
    pitch: int = 0
    loop: bool = False
    start: float = 0.0
    end: float = 1.0


def split_blocks(data: bytes) -> tuple[bytes, list[tuple[int, bytes, bytes]]]:
    """O cabeçalho e os blocos, já abertos: [(versão, tipo, conteúdo)]. Depois do último pode haver sobra de uma
    gravação maior, que o Guitar Rig não limpa."""
    first = data.find(b"atad")
    if first < 0:
        raise ValueError("sem blocos")
    blocks, at = [], first
    while data[at:at + 4] == b"atad":
        version, kind, packed, size, whole = struct.unpack_from("<I4s4sII", data, at + 4)
        content = zlib.decompress(data[at + 24:at + 24 + size])
        if packed != b"bilz" or len(content) != whole:
            raise ValueError("bloco diferente do esperado")
        blocks.append((version, kind, content))
        at += 24 + size
    return data[:first], blocks


def join_blocks(header: bytes, blocks: list[tuple[int, bytes, bytes]]) -> bytes:
    out = bytearray(header)
    for version, kind, content in blocks:
        packed = zlib.compress(content, 9)
        out += b"atad" + struct.pack("<I4s4sII", version, kind, b"bilz", len(packed), len(content)) + packed
    return bytes(out) + b"\0" * (-len(out) % FILE_SIZE)


def _rack_text(content: bytes) -> str:
    if content[:4] != b" LMX" or struct.unpack_from("<I", content, 8)[0] != len(content) - 12:
        raise ValueError("rack diferente do esperado")
    return content[12:].decode("utf-8")


def _rack_block(content: bytes, text: str) -> bytes:
    raw = text.encode("utf-8")
    return content[:8] + struct.pack("<I", len(raw)) + raw


def _between(data: bytes, tag: str, error: str) -> str:
    """Um pedaço do XML do preset, no formato novo (sem compressão) ou no antigo (com)."""
    first, last = f"<{tag}".encode(), f"</{tag}>".encode()
    for raw in [*read_blocks(data).values(), data]:
        start, end = raw.find(first), raw.find(last)
        if 0 <= start < end:
            return raw[start:end + len(last)].decode("utf-8")
    raise ValueError(error)


def preset_rack(data: bytes) -> str:
    """O XML do rack de um preset `.ngrr`."""
    return _between(data, "gr-instrument-chunk", "preset sem rack")


def _part(rack: str, name: str) -> re.Match | None:
    return re.search(rf'<fix-component id="\d+" name="{re.escape(name)}">.*?</fix-component>', rack, re.S)


def _section(rack: str, tag: str) -> re.Match:
    """A seção inteira. O recuo não importa: um preset que não saiu do Guitar Rig pode ter outro."""
    found = re.search(rf"\n[ \t]*<{tag}\b[^>]*>.*?</{tag}>", rack, re.S)
    if not found:
        raise ValueError(f"rack sem {tag}")
    return found


def _put(text: str, found: re.Match, new: str) -> str:
    return text[:found.start()] + new + text[found.end():]


def with_preset(rack: str, preset: str) -> str:
    """O rack de agora com o som do preset. O resto (afinador, Tape Deck, controles MIDI) continua o da pessoa, e a
    Loop Machine também: ao trocar de preset, o Guitar Rig a mantém no fim do rack."""
    for name in PRESET_PARTS:
        old, new = _part(rack, name), _part(preset, name)
        if old and new:                    # preset de versões antigas não tem todas
            rack = _put(rack, old, new.group(0))
    old, new = _section(rack, "non-fix-components"), _section(preset, "non-fix-components").group(0)
    looper = old.group(0).find(LOOP_MACHINE)
    if looper >= 0 and LOOP_MACHINE not in new:
        new = new[:new.rfind("</")].rstrip() + old.group(0)[looper:]
    rack = _put(rack, old, new)
    return _put(rack, _section(rack, "realtimecontroldb"), _section(preset, "realtimecontroldb").group(0))


def with_deck(rack: str, deck: Deck) -> str:
    """O rack com a faixa e os ajustes no Tape Deck Pre. Com faixa, ele fica à mostra e toca direto na saída: "At
    input", ela passaria pelo amplificador."""
    found = _part(rack, "TapeDeck 1")
    if not found:
        raise ValueError("rack sem Tape Deck")
    text = found.group(0)

    def change(pattern: str, new: str) -> None:     # sem os "\\" do caminho do arquivo virarem comandos do re
        nonlocal text
        text, n = re.subn(pattern, lambda m: m.group(1) + new, text, count=1, flags=re.S)
        if not n:
            raise ValueError("Tape Deck diferente do esperado")

    change(r"()<tapedeckbase\b[^>]*/>", f"<tapedeckbase filename={quoteattr(deck.path)}/>" if deck.path else "<tapedeckbase/>")
    values = {"te": deck.speed, "tr": deck.pitch, "l": int(deck.loop), "ls": f"{deck.start:.6f}", "le": f"{deck.end:.6f}"}
    if deck.path:
        values["iP"] = 1
        change(r'(<view\b[^>]*? )visible="[^"]*"', 'visible="true"')
    for key, value in values.items():
        change(rf'(<parameter id="{key}" name="[^"]*" )value="[^"]*"', f'value="{value}"')
    return _put(rack, found, text)


def _sound_info(data: bytes) -> str:
    """O nome, o autor e as etiquetas do preset, como o Guitar Rig copia para o estado ao carregá-lo."""
    return _between(data, "soundinfo", "preset sem nome")


def _sound(rack: str) -> list[tuple[str, dict[str, list[str]]]]:
    """O que faz o som: cada componente e os valores dele. A Loop Machine fica de fora, porque não é do preset."""
    root = ET.fromstring(rack)
    parts = [*root.findall("gr-rack/non-fix-components/*"),
             *(c for c in root.iter("fix-component") if c.get("name") in ("Macros", "Preset Volume"))]
    out = []
    for part in parts:
        name, values = part.get("name"), {}
        if name and not name.startswith("Loop Machine"):
            for p in part.iter("parameter"):
                values.setdefault(p.get("id"), []).append(p.get("value"))
            out.append((name, values))
    return out


def _same_value(a: str | None, b: str | None) -> bool:
    try:
        return math.isclose(float(a), float(b), rel_tol=1e-4, abs_tol=1e-4)
    except (TypeError, ValueError):
        return a == b


def is_saved(state: bytes, preset: bytes) -> bool:
    """Se o som do estado é o do preset salvo. O asterisco do Guitar Rig não serve para saber: ele aparece em todo
    preset da pessoa que volta ao abrir. Os presets de versões antigas têm menos valores: só os dos dois lados contam."""
    parts = {kind: content for _version, kind, content in split_blocks(state)[1]}
    if b"tsrp" not in parts:
        raise ValueError("faltam blocos")
    mine, saved = _sound(_rack_text(parts[b"tsrp"])), _sound(preset_rack(preset))
    fixed = ("Macros", "Preset Volume")
    if [name for name, _v in mine if name not in fixed] != [name for name, _v in saved if name not in fixed]:
        return False
    by_name = dict(saved)
    pairs = [(a, b) for (name, a), (_n, b) in zip(mine, saved) if name not in fixed] + \
            [(a, by_name[name]) for name, a in mine if name in fixed and name in by_name]
    return all(_same_value(x, y) for a, b in pairs for key in a.keys() & b.keys() for x, y in zip(a[key], b[key]))


def _preset_uri(name: str, factory: bool, current: str) -> str:
    """O endereço do preset na lista da tela: só deixa a linha dele marcada."""
    if not factory:
        return f"GR7://RackPreset/User/{name}"
    edition = re.search(r"GR7://RackPreset/Factory/([^/\"]+)/", current)
    return f"GR7://RackPreset/Factory/{edition.group(1) if edition else 'Guitar Rig 7 Pro'}/{name}"


def build_state(state: bytes, deck: Deck | None, preset: bytes | None = None, name: str = "", factory: bool = False) -> bytes:
    """O novo LastEditBuffer.tle, a partir do que está no disco; com `deck` None, o Tape Deck fica como estava. ValueError
    se algo não tem a forma conhecida: aí ninguém grava nada, e o Guitar Rig abre como abriria."""
    header, blocks = split_blocks(state)
    kinds = [kind for _version, kind, _content in blocks]
    if not {b"ofni", b"tsrp", b"siug"} <= set(kinds):
        raise ValueError("faltam blocos")
    parts = dict(zip(kinds, (content for _version, _kind, content in blocks)))
    rack = _rack_text(parts[b"tsrp"])
    if preset is not None:
        rack = with_preset(rack, preset_rack(preset))
        info, screen = parts[b"ofni"].decode("utf-8"), parts[b"siug"].decode("utf-8")
        info, n = re.subn(r"<soundinfo\b.*</soundinfo>", lambda _m: _sound_info(preset), info, count=1, flags=re.S)
        if not n:
            raise ValueError("estado sem nome")
        uri = quoteattr(_preset_uri(name, factory, screen))
        screen = re.sub(r'value="GR7://RackPreset/[^"]*"', lambda _m: f"value={uri}", screen)
        parts[b"ofni"], parts[b"siug"] = info.encode("utf-8"), screen.encode("utf-8")
    if deck:
        rack = with_deck(rack, deck)
    minidom.parseString(rack.encode("utf-8"))      # um XML quebrado deixaria o Guitar Rig abrir vazio
    parts[b"tsrp"] = _rack_block(parts[b"tsrp"], rack)
    return join_blocks(header, [(version, kind, parts[kind]) for version, kind, _content in blocks])
