"""Peças visuais da janela do GR7 Presence (direção "Palco"), desenhadas com o Pillow.

O Tkinter não faz cantos arredondados suaves, degradês, luz nem a fonte Archivo. Aqui tudo vira imagem
do Pillow, que o programa já usa: nenhuma dependência nova. As medidas são em pixels lógicos, os mesmos
dos exemplos aprovados (janela de 960 × 640); o `Painter` multiplica pela escala de DPI da tela, para
o desenho ficar nítido em 125 %, 150 % ou 200 %.

As cores e tamanhos vêm dos exemplos aprovados em 2026-11-07 (contrato em `.impeccable/surfaces/`).
"""
from __future__ import annotations

import functools
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

log = logging.getLogger(__name__)

ASSETS = Path(__file__).resolve().parent.parent / "assets"
ARCHIVO = ASSETS / "fonts" / "Archivo.ttf"
WIN_FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
EMOJI_FONT = WIN_FONTS / "seguiemj.ttf"

# ---- cores ---------------------------------------------------------------------------------------
BG = "#0B0C10"            # o palco
RAIL = "#0F1117"
RAIL_LINE = "#1B1E29"
RAIL_ON = "#1B1E2A"
STAGE = "#11131A"         # painel com luz
PANEL = "#13151C"
PANEL_LINE = "#1E2130"
FIELD = "#151821"
SELECTED = "#272B38"
TRACK = "#232734"
BAR = "#2B3040"
GRID = "#1A1D27"
TEXT = "#F3F1EC"
TEXT_SOFT = "#C9C4BB"
MUTED = "#9EA3B0"
FAINT = "#7A8094"         # 4,6:1 sobre os painéis (o mínimo é 4,5:1)
ICON_OFF = "#8C92A4"
DIM = "#5A6177"
GLOW = "#FFF5EA"
AMBER = "#FFB347"
ORANGE = "#FF5A36"
RED = "#E0141C"
GREEN = "#3DDC97"
CAL_RAMP = ("#1A1D27", "#4A2620", "#8F3A22", "#E0602B", "#FFB347")
SCROLL_THUMB = "#2A2F3D"
FIELD_LINE = "#262A37"
FOCUS_RING = "#3E3124"     # âmbar a 18 % sobre o painel
BAD = "#FF8A6A"
BTN = "#26282E"           # branco a 8 % sobre o painel
BTN_LINE = "#2F3137"
SWITCH_OFF = "#2A2F3D"
CARD = "#1E2027"           # o cartão do Discord na prévia
CARD_LINE = "#2B2D34"
CARD_MUTED = "#B5BAC1"
CARD_BUTTON = "#3A3D46"
TEXT_LEAD = "#D2CCC2"       # o parágrafo sob o título do palco
ON_ACCENT = "#1A0E08"       # texto sobre o degradê do botão principal
ON_ACCENT_OFF = "#3A2E26"   # o mesmo texto com o botão desabilitado
WHITE = "#FFFFFF"           # texto da pílula do amplificador
PILL = "#1F2128"            # pílula da cadeia: branco a 6 % sobre o palco
PILL_LINE = "#26282F"       # e o contorno, a 9 %
PILL_TEXT = "#E7E3DB"
BTN_STAGE = "#24262C"       # botão secundário sobre o palco ou a página (Pausar, Mais tarde)
BTN_STAGE_LINE = "#2C2E34"
EMPTY_LINE = "#2E3342"      # contorno tracejado do cartão vazio
SHEET_LINE = "#343A4B"      # contorno do painel que desliza por cima da página, e do botão dele aberto
BADGE_OFF = "#1C1F29"       # conquista ainda não ganha
BADGE_ICON = "#2A1206"      # ícone sobre a conquista ganha
OK_BG = "#122923"           # sinal de pronto na primeira abertura
WARN_BG = "#2A2416"         # e o do que falta
SELECTION = "#4A3A22"       # texto selecionado nos campos
TITLE_TEXT = "#B9BDC8"      # título na barra de título escura (Windows 11)


# ---- texto ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Style:
    """Um estilo de texto, como no CSS dos exemplos: tamanho em pixels lógicos e altura da linha."""
    size: float
    weight: int = 400
    color: str = TEXT
    display: bool = False     # Archivo (títulos e números grandes) em vez da Segoe UI
    width: int = 100          # largura da Archivo (125 = Expanded)
    line: float = 1.3


@functools.lru_cache(maxsize=256)
def _font(display: bool, px: float, weight: int, width: int, opsz: float) -> ImageFont.FreeTypeFont:
    try:
        return _load_font(display, px, weight, width, opsz)
    except TypeError:   # Pillow anterior à 10.1 só aceita tamanho inteiro
        return _load_font(display, max(1, round(px)), weight, width, opsz)


def _load_font(display: bool, px: float, weight: int, width: int, opsz: float) -> ImageFont.FreeTypeFont:
    if display:
        try:
            f = ImageFont.truetype(str(ARCHIVO), px)
            f.set_variation_by_axes([weight, width])   # eixos da Archivo: peso, largura
            return f
        except (OSError, ValueError) as exc:
            log.warning("Sem a fonte Archivo (%s); usando a Segoe UI", exc)
    try:
        f = ImageFont.truetype(str(WIN_FONTS / "SegUIVar.ttf"), px)   # Windows 11
        f.set_variation_by_axes([min(700, max(300, weight)), opsz])  # peso, tamanho óptico
        return f
    except (OSError, ValueError):
        pass
    static = "segoeuib.ttf" if weight >= 700 else "seguisb.ttf" if weight >= 600 else "segoeui.ttf"
    try:
        return ImageFont.truetype(str(WIN_FONTS / static), px)     # Windows 10
    except OSError:
        try:
            return ImageFont.load_default(round(px))
        except TypeError:   # Pillow anterior à 10.1
            return ImageFont.load_default()


def font(style: Style, scale: float) -> ImageFont.FreeTypeFont:
    # Tamanho inteiro: em tamanho pequeno a fonte arredonda a largura de cada letra (hinting), e um
    # tamanho "quebrado" não fica entre os dois vizinhos; ele só muda as quebras de linha de lugar.
    return _font(style.display, max(1, round(style.size * scale)), style.weight, style.width,
                 min(36.0, max(5.0, style.size)))


@functools.lru_cache(maxsize=32)
def _emoji_font(px: float) -> ImageFont.FreeTypeFont | None:
    try:
        return ImageFont.truetype(str(EMOJI_FONT), max(1, round(px)))
    except OSError:
        return None


def _is_emoji(ch: str) -> bool:
    o = ord(ch)
    return (o >= 0x1F000 or 0x2600 <= o <= 0x27BF or 0x2300 <= o <= 0x23FF or 0x2B00 <= o <= 0x2BFF
            or o in (0xFE0F, 0x200D))


def _runs(text: str) -> list[tuple[str, bool]]:
    """Separa o texto em trechos de letras e de emoji: o emoji sai colorido, da Segoe UI Emoji."""
    runs: list[tuple[str, bool]] = []
    for ch in text:
        if ch == "\uFE0F":   # seletor de variação: sem o Raqm, o Pillow desenha um espaço vazio no lugar
            continue
        emoji = _is_emoji(ch)
        if runs and runs[-1][1] == emoji:
            runs[-1] = (runs[-1][0] + ch, emoji)
        else:
            runs.append((ch, emoji))
    return runs


# ---- máscaras e degradês --------------------------------------------------------------------------
SS = 4   # superamostragem: desenha 4× maior e reduz, para as bordas ficarem suaves


@functools.lru_cache(maxsize=256)
def _corner(r: int) -> Image.Image:
    big = Image.new("L", (r * SS * 2, r * SS * 2), 0)
    ImageDraw.Draw(big).ellipse((0, 0, r * SS * 2 - 1, r * SS * 2 - 1), fill=255)
    return big.resize((r * 2, r * 2), Image.LANCZOS).crop((0, 0, r, r))


def rounded_mask(w: int, h: int, r: int) -> Image.Image:
    """Máscara de um retângulo de cantos redondos, com os cantos suavizados."""
    m = Image.new("L", (max(1, w), max(1, h)), 255)
    r = int(min(r, w // 2, h // 2))
    if r <= 0:
        return m
    c = _corner(r)
    m.paste(c, (0, 0))
    m.paste(c.transpose(Image.FLIP_LEFT_RIGHT), (w - r, 0))
    m.paste(c.transpose(Image.FLIP_TOP_BOTTOM), (0, h - r))
    m.paste(c.transpose(Image.ROTATE_180), (w - r, h - r))
    return m


def ring_image(w: int, h: int, r: int, color: str, width: int) -> Image.Image:
    """Contorno de cantos redondos, suavizado, sobre fundo transparente (RGBA): o foco do teclado."""
    w, h = max(2, w), max(2, h)
    r = int(min(r, w // 2, h // 2))
    outer = rounded_mask(w, h, r)
    inner = Image.new("L", (w, h), 0)
    inner.paste(rounded_mask(max(1, w - 2 * width), max(1, h - 2 * width), max(0, r - width)), (width, width))
    out = Image.new("RGBA", (w, h), color)
    out.putalpha(ImageChops.subtract(outer, inner))
    return out


def _rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def gradient(w: int, h: int, top: str, bottom: str, horizontal: bool = False) -> Image.Image:
    """Degradê de duas cores; `horizontal` vai da esquerda para a direita."""
    ramp = Image.linear_gradient("L")
    if horizontal:
        ramp = ramp.rotate(90, expand=True)   # o lado de cima (preto, `top`) vai para a esquerda
    ramp = ramp.resize((max(1, w), max(1, h)))
    return Image.composite(Image.new("RGB", ramp.size, bottom), Image.new("RGB", ramp.size, top), ramp)


def radial_light(w: int, h: int, cx: int, cy: int, rx: int, ry: int,
                 stops: list[tuple[float, tuple[int, int, int, float]]]) -> Image.Image:
    """Luz elíptica em RGBA, do tamanho do painel (w × h, pixels de tela), com centro em (cx, cy) e
    raios rx, ry. `stops` são como os do radial-gradient do CSS: (posição de 0 a 1, (r, g, b, alfa))."""
    dist = Image.radial_gradient("L").resize((max(1, 2 * rx), max(1, 2 * ry)))
    # No radial_gradient do Pillow, a borda do círculo inscrito vale ~181 (128 × √2).
    def channel(i: int):
        lut = []
        for v in range(256):
            t = min(1.0, v / 181.0)
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t <= t1:
                    k = 0 if t1 == t0 else (t - t0) / (t1 - t0)
                    a, b = c0[i], c1[i]
                    lut.append(round(((a + (b - a) * k) * (255 if i == 3 else 1))))
                    break
            else:
                lut.append(round(stops[-1][1][i] * (255 if i == 3 else 1)))
        return dist.point(lut)
    light = Image.merge("RGBA", [channel(i) for i in range(4)])
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(light, (cx - rx, cy - ry))
    return out


# ---- ícones (traço, no estilo dos exemplos, caixa de 24 × 24) -------------------------------------
ICONS: dict[str, list[tuple]] = {
    "dash": [("rect", 3, 3, 7, 9, 1.5), ("rect", 14, 3, 7, 5, 1.5), ("rect", 14, 12, 7, 9, 1.5), ("rect", 3, 16, 7, 5, 1.5)],
    "chart": [("path", "M4 20V11M10 20V5M16 20v-6M21 20H3")],
    "sliders": [("path", "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h12"), ("circle", 15, 6, 2), ("circle", 9, 12, 2), ("circle", 18, 18, 2)],
    "up": [("circle", 12, 12, 9), ("path", "M12 16V8M8.5 11.5 12 8l3.5 3.5")],
    "down": [("path", "m6 9 6 6 6-6")],
    "fold": [("path", "m6 15 6-6 6 6")],
    "flame": [("path", "M12 21c-3.9 0-7-2.7-7-6.6 0-3.1 2-5 3.5-6.6.3 1.9 1.3 3 2.5 3.4-.4-3.2.8-6.1 3.3-8.2.3 3.4 4.7 5.4 4.7 10.6 0 4.3-3.1 7.4-7 7.4Z")],
    "clock": [("circle", 12, 12, 9), ("path", "M12 7v5l3 2")],
    "target": [("circle", 12, 12, 9), ("circle", 12, 12, 5), ("circle", 12, 12, 1.2)],
    "check": [("path", "M5 12.5 9.8 17.3 19 7.5")],
    "pause": [("path", "M8 5v14M16 5v14")],
    "play": [("path", "M8 5v14l11-7Z")],
    # o amplificador da prévia do cartão (o desenho do exemplo, de 40 para 24)
    "amp": [("path", "M9.6 5.4V3.9h4.8v1.5"), ("rect", 3, 5.4, 18, 13.8, 1.8), ("path", "M3 9h18"),
            ("circle", 6, 7.2, 0.25), ("circle", 8.4, 7.2, 0.25), ("circle", 10.8, 7.2, 0.25)],
    "amp_grille": [("path", "M6 12.3h12M6 14.7h12M6 17.1h12")],
    # a caixa angulada com o cabeçote: o preset de uma música. O `amp`, com a alça, parecia uma maleta em tamanho pequeno
    "stack": [("path", "M15 22V14.6L16.6 8.2L3.6 8.8L2 14.4V20.2L15 22M15 22 22 19.8V8.9L16.6 8.2"),
              ("path", "M3.6 8.8V4.2L16.6 2.4V8.2M16.6 2.4 22 4.3V8.9"),
              ("path", "M11.9 14.8C11.9 16.68 10.47 18.2 8.7 18.2C6.93 18.2 5.5 16.68 5.5 14.8"
                       "C5.5 12.92 6.93 11.4 8.7 11.4C10.47 11.4 11.9 12.92 11.9 14.8Z")],
    "right": [("path", "m9 6 6 6-6 6")],
    # as conquistas (os desenhos aprovados nos exemplos)
    "trophy": [("path", "M7 4H17V9C17 11.8 14.8 14 12 14C9.2 14 7 11.8 7 9Z"),
               ("path", "M7 6H4.5C4.5 8.8 5.6 10.4 7.6 10.9M17 6H19.5C19.5 8.8 18.4 10.4 16.4 10.9M12 14V17.5"),
               ("rect", 8, 17.5, 8, 3, 1)],
    "moon": [("path", "M20 14.6C18.9 15.2 17.6 15.5 16.3 15.5C11.7 15.5 8 11.8 8 7.2C8 5.9 8.3 4.6 8.9 3.5"
                      "C5.4 4.6 3 7.9 3 11.7C3 16.6 6.9 20.5 11.8 20.5C15.6 20.5 18.9 18.1 20 14.6Z")],
    "sun": [("circle", 12, 12, 4), ("path", "M12 2.5V4.5M12 19.5V21.5M4.6 4.6 6 6M18 18 19.4 19.4M2.5 12H4.5"
                                            "M19.5 12H21.5M4.6 19.4 6 18M18 6 19.4 4.6")],
    "calendar": [("rect", 3.5, 5, 17, 15.5, 2), ("path", "M3.5 10H20.5M8 3V7M16 3V7")],
    "hourglass": [("path", "M6.5 3H17.5M6.5 21H17.5"),
                  ("path", "M8 3C8 7.5 16 7.5 16 12C16 16.5 8 16.5 8 21M16 3C16 7.5 8 7.5 8 12C8 16.5 16 16.5 16 21")],
    "bolt": [("path", "M13 2.5 5 13.5H11.5L10.5 21.5 18.5 10.5H12Z")],
    "star": [("path", "M12 3.5 14.6 8.8 20.4 9.6 16.2 13.7 17.2 19.5 12 16.8 6.8 19.5 7.8 13.7 3.6 9.6 9.4 8.8Z")],
    "flag": [("path", "M5.5 21V3.5M5.5 4H16.5L14.5 8 16.5 12H5.5")],
    "compass": [("circle", 12, 12, 9), ("path", "M15.5 8.5 13.4 13.4 8.5 15.5 10.6 10.6Z")],
    "heart": [("path", "M12 20C12 20 3.5 14.8 3.5 9.2C3.5 6.6 5.5 4.5 8 4.5C9.7 4.5 11.1 5.4 12 6.8"
                       "C12.9 5.4 14.3 4.5 16 4.5C18.5 4.5 20.5 6.6 20.5 9.2C20.5 14.8 12 20 12 20Z")],
    "globe": [("circle", 12, 12, 9), ("path", "M3 12H21"),
              ("path", "M12 3C9.6 5.5 8.4 8.6 8.4 12C8.4 15.4 9.6 18.5 12 21C14.4 18.5 15.6 15.4 15.6 12C15.6 8.6 14.4 5.5 12 3Z")],
    "pen": [("path", "M15.5 4.5 19.5 8.5 8.5 19.5H4.5V15.5ZM13.5 6.5 17.5 10.5")],
    "memo": [("path", "M4.5 5.5C4.5 4.7 5.2 4 6 4H18C18.8 4 19.5 4.7 19.5 5.5V14L14 19.5H6C5.2 19.5 4.5 18.8 4.5 18Z"
                      "M19.5 14H15.5C14.7 14 14 14.7 14 15.5V19.5"),
             ("path", "M8.3 8.6H15.7M8.3 12H12.5")],
    "headphones": [("path", "M4 15V12C4 7.6 7.6 4 12 4C16.4 4 20 7.6 20 12V15"),
                   ("rect", 3, 14, 4.5, 6.5, 1.5), ("rect", 16.5, 14, 4.5, 6.5, 1.5)],
    "note": [("path", "M9 18V5.5L19 3.5V16"), ("circle", 6.5, 18, 2.5), ("circle", 16.5, 16, 2.5)],
    "return": [("path", "M4.5 4V8.5H9"),
               ("path", "M5 8.3C6.5 5.7 9.1 4 12 4C16.4 4 20 7.6 20 12C20 16.4 16.4 20 12 20C8.7 20 5.9 18 4.7 15.1")],
    "swap": [("path", "M4 8H19M15.5 4.5 19 8 15.5 11.5M20 16H5M8.5 12.5 5 16 8.5 19.5")],
    "gift": [("rect", 3.5, 8, 17, 4, 1), ("rect", 5, 12, 14, 8.5, 1), ("path", "M12 8V20.5"),
             ("path", "M12 8C10.6 5.2 7 4.6 7 6.6C7 8 9.6 8 12 8C14.4 8 17 8 17 6.6C17 4.6 13.4 5.2 12 8")],
    "trend": [("path", "M3 17 9 11 13 15 21 7M15.5 7H21V12.5")],
    "close": [("path", "M7 7 17 17M17 7 7 17")],
    "question": [("circle", 12, 12, 9),
                 ("path", "M9.4 9.4C9.4 7.9 10.6 6.8 12 6.8C13.4 6.8 14.6 7.9 14.6 9.3C14.6 11.3 12 11.6 12 13.6"),
                 ("circle", 12, 17, 0.35)],
    "strings": [("path", "M7 3V21M10.3 3V21M13.7 3V21M17 3V21")],
}

# As medalhas das conquistas: (topo do degradê, pé do degradê, cor do ícone). Cada nível tem a sua cor
# (aprovadas nos exemplos); a única usa o degradê aceso do Palco e a secreta vai do brasa ao vermelho.
MEDAL_BRONZE = ("#F3B48C", "#B8693F", BADGE_ICON)
MEDAL_SILVER = ("#F4F6FA", "#A2ABBA", "#232733")
MEDAL_GOLD = ("#FFD978", "#F29B26", BADGE_ICON)
MEDAL_PLATINUM = ("#CFF5FF", "#4EA8D1", "#0B2533")
MEDAL_DIAMOND = ("#EADFFF", "#8B6EFF", "#1F1446")
MEDAL_LEVELS = (MEDAL_BRONZE, MEDAL_SILVER, MEDAL_GOLD, MEDAL_PLATINUM, MEDAL_DIAMOND)
MEDAL_SINGLE = (AMBER, ORANGE, BADGE_ICON)
MEDAL_SECRET = ("#FF9466", RED, "#2A0606")
_NUM = re.compile(r"[-+]?(?:\d*\.\d+|\d+)")


def _path_points(d: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """Subconjunto do path do SVG (M L H V C Q Z, absolutos e relativos) em linhas poligonais."""
    out: list[tuple[list[tuple[float, float]], bool]] = []
    pts: list[tuple[float, float]] = []
    x = y = 0.0
    for cmd, args in re.findall(r"([MmLlHhVvCcQqZz])([^MmLlHhVvCcQqZz]*)", d):
        nums = [float(n) for n in _NUM.findall(args)]
        rel = cmd.islower()
        c = cmd.upper()
        if c == "Z":
            if pts:
                out.append((pts, True))
                x, y = pts[0]
            pts = []
            continue
        size = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4}[c]
        for i in range(0, len(nums), size):
            a = nums[i:i + size]
            if c in "ML":
                nx, ny = (x + a[0], y + a[1]) if rel else (a[0], a[1])
                if c == "M" and i == 0:
                    if pts:
                        out.append((pts, False))
                    pts = [(nx, ny)]
                else:
                    pts.append((nx, ny))
                x, y = nx, ny
            elif c == "H":
                x = x + a[0] if rel else a[0]
                pts.append((x, y))
            elif c == "V":
                y = y + a[0] if rel else a[0]
                pts.append((x, y))
            else:
                ctrl = [(x + a[k], y + a[k + 1]) if rel else (a[k], a[k + 1]) for k in range(0, size, 2)]
                p0 = (x, y)
                for step in range(1, 13):
                    t = step / 12
                    if c == "C":
                        (x1, y1), (x2, y2), (x3, y3) = ctrl
                        px = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3 * x3
                        py = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3 * y3
                    else:
                        (x1, y1), (x2, y2) = ctrl
                        px = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * x1 + t * t * x2
                        py = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * y1 + t * t * y2
                    pts.append((px, py))
                x, y = ctrl[-1]
    if pts:
        out.append((pts, False))
    return out


@functools.lru_cache(maxsize=128)
def icon_image(name: str, px: int, color: str, stroke: float = 1.8) -> Image.Image:
    """Ícone em RGBA, `px` × `px` pixels de tela."""
    k = px * SS / 24
    big = Image.new("L", (px * SS, px * SS), 0)
    d = ImageDraw.Draw(big)
    w = max(1, round(stroke * k))

    def cap(p):
        r = w / 2
        d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=255)

    for item in ICONS[name]:
        if item[0] == "rect":
            _, x, y, rw, rh, rr = item
            d.rounded_rectangle((x * k, y * k, (x + rw) * k, (y + rh) * k), radius=rr * k, outline=255, width=w)
        elif item[0] == "circle":
            _, cx, cy, r = item
            d.ellipse(((cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k), outline=255, width=w)
        else:
            for pts, closed in _path_points(item[1]):
                scaled = [(px_ * k, py_ * k) for px_, py_ in pts]
                if closed:
                    scaled.append(scaled[0])
                if len(scaled) > 1:
                    d.line(scaled, fill=255, width=w, joint="curve")
                for p in (scaled[0], scaled[-1]):
                    cap(p)
    mask = big.resize((px, px), Image.LANCZOS)
    out = Image.new("RGBA", (px, px), color)
    out.putalpha(mask)
    return out


# ---- o pintor -------------------------------------------------------------------------------------
class Painter:
    """Uma imagem RGB em pixels de tela, desenhada com medidas lógicas (multiplicadas por `scale`)."""

    def __init__(self, width: float, height: float, scale: float, bg: str = BG):
        self.s = scale
        self.img = Image.new("RGB", (self.px(width), self.px(height)), bg)
        self.draw = ImageDraw.Draw(self.img)

    def px(self, v: float) -> int:
        return round(v * self.s)

    # ---- formas ----
    def rect(self, x: float, y: float, w: float, h: float, fill: str) -> None:
        self.draw.rectangle((self.px(x), self.px(y), self.px(x + w) - 1, self.px(y + h) - 1), fill=fill)

    def rrect(self, x: float, y: float, w: float, h: float, r: float, fill: str | Image.Image,
              outline: str | None = None, light: Image.Image | None = None) -> None:
        """Retângulo arredondado; `fill` pode ser uma cor ou uma imagem (degradê) do mesmo tamanho."""
        X, Y, W, H, R = self.px(x), self.px(y), self.px(x + w) - self.px(x), self.px(y + h) - self.px(y), self.px(r)
        if W <= 0 or H <= 0:
            return
        tile = fill.resize((W, H)) if isinstance(fill, Image.Image) else Image.new("RGB", (W, H), fill)
        if light is not None:
            tile = Image.alpha_composite(tile.convert("RGBA"), light.crop((0, 0, W, H))).convert("RGB")
        mask = rounded_mask(W, H, R)
        self.img.paste(tile, (X, Y), mask)
        if outline:
            b = max(1, self.px(1))
            inner = Image.new("L", (W, H), 0)
            inner.paste(rounded_mask(W - 2 * b, H - 2 * b, max(0, R - b)), (b, b))
            self.img.paste(Image.new("RGB", (W, H), outline), (X, Y), ImageChops.subtract(mask, inner))

    def top_rounded_bar(self, x: float, y: float, w: float, h: float, r: float, fill: str | Image.Image) -> None:
        """Barra de gráfico: cantos redondos só em cima."""
        X, Y, W, H = self.px(x), self.px(y), self.px(x + w) - self.px(x), self.px(y + h) - self.px(y)
        if W <= 0 or H <= 0:
            return
        R = min(self.px(r), W // 2, H)
        tile = fill.resize((W, H)) if isinstance(fill, Image.Image) else Image.new("RGB", (W, H), fill)
        mask = rounded_mask(W, H + R, R).crop((0, 0, W, H))
        self.img.paste(tile, (X, Y), mask)

    def circle(self, cx: float, cy: float, r: float, fill: str) -> None:
        R = max(1, self.px(r))
        big = Image.new("L", (R * 2 * SS, R * 2 * SS), 0)
        ImageDraw.Draw(big).ellipse((0, 0, R * 2 * SS - 1, R * 2 * SS - 1), fill=255)
        self.img.paste(fill, (self.px(cx) - R, self.px(cy) - R), big.resize((R * 2, R * 2), Image.LANCZOS))

    def hline(self, x1: float, x2: float, y: float, color: str, width: float = 1, dash: tuple[float, float] | None = None) -> None:
        w = max(1, self.px(width))
        Y = self.px(y) - w // 2
        if not dash:
            self.draw.rectangle((self.px(x1), Y, self.px(x2) - 1, Y + w - 1), fill=color)
            return
        on, off = dash
        x = x1
        while x < x2:
            self.draw.rectangle((self.px(x), Y, self.px(min(x + on, x2)) - 1, Y + w - 1), fill=color)
            x += on + off

    def shadow(self, x: float, y: float, w: float, h: float, r: float, color: tuple[int, int, int, int],
               dy: float, blur: float, spread: float = 0) -> None:
        """Sombra com deslocamento e desfoque, como o box-shadow do CSS."""
        pad = self.px(blur * 2 + abs(spread) + abs(dy))
        W, H = self.px(w + 2 * spread), self.px(h + 2 * spread)
        if W <= 0 or H <= 0:
            return
        mask = Image.new("L", (W + 2 * pad, H + 2 * pad), 0)
        mask.paste(rounded_mask(W, H, self.px(r)), (pad, pad))
        mask = mask.filter(ImageFilter.GaussianBlur(self.px(blur) / 2))
        alpha = mask.point(lambda v: v * color[3] // 255)
        self.img.paste(color[:3], (self.px(x - spread) - pad, self.px(y - spread + dy) - pad), alpha)

    def icon(self, name: str, x: float, y: float, size: float, color: str, stroke: float = 1.8,
             alpha: float = 1.0) -> None:
        img = icon_image(name, self.px(size), color, stroke)
        mask = img.getchannel("A") if alpha >= 1 else img.getchannel("A").point(lambda v: round(v * alpha))
        self.img.paste(img, (self.px(x), self.px(y)), mask)

    def picture(self, path: Path, x: float, y: float, size: float) -> None:
        try:
            img = _picture(str(path), self.px(size))
        except OSError:
            return
        self.img.paste(img, (self.px(x), self.px(y)), img)

    # ---- texto ----
    def measure(self, text: str, style: Style) -> float:
        f = font(style, self.s)
        total = 0.0
        for run, emoji in _runs(text):
            ef = _emoji_font(f.size) if emoji else None
            total += (ef or f).getlength(run)
        return total / self.s

    def text(self, x: float, top: float, text: str, style: Style, anchor: str = "l",
             max_w: float | None = None, color: str | None = None) -> float:
        """Uma linha de texto. `top` é o topo da caixa da linha (altura = tamanho × `line`), como no
        CSS; `anchor` alinha `x` à esquerda (l), no meio (m) ou à direita (r). Devolve a largura."""
        if max_w is not None:
            text = self.fit(text, style, max_w)
        f = font(style, self.s)
        ascent, descent = f.getmetrics()
        line_h = style.size * style.line * self.s
        baseline = round(self.px(top) + (line_h - (ascent + descent)) / 2 + ascent)
        width = self.measure(text, style)
        cx = x * self.s - (width * self.s if anchor == "r" else width * self.s / 2 if anchor == "m" else 0)
        for run, emoji in _runs(text):
            ef = _emoji_font(f.size) if emoji else None
            if ef:
                self.draw.text((round(cx), baseline), run, font=ef, embedded_color=True, anchor="ls")
            else:
                self.draw.text((round(cx), baseline), run, font=f, fill=color or style.color, anchor="ls")
            cx += (ef or f).getlength(run)
        return width

    def baseline_text(self, x: float, baseline: float, text: str, style: Style, color: str | None = None) -> float:
        """Texto apoiado numa linha de base (números grandes ao lado de texto pequeno)."""
        f = font(style, self.s)
        self.draw.text((round(x * self.s), round(baseline * self.s)), text, font=f, fill=color or style.color, anchor="ls")
        return self.measure(text, style)

    def ascent(self, style: Style) -> float:
        return font(style, self.s).getmetrics()[0] / self.s

    def balanced(self, text: str, style: Style, max_w: float) -> list[str]:
        """Quebra em linhas de tamanho parecido (como o text-wrap: balance do CSS) para títulos."""
        lines = self.wrap(text, style, max_w)
        if len(lines) != 2:
            return lines
        words = text.split()
        best = lines
        best_w = max(self.measure(line, style) for line in lines)
        for i in range(1, len(words)):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            wa, wb = self.measure(a, style), self.measure(b, style)
            if max(wa, wb) <= max_w and max(wa, wb) < best_w:
                best, best_w = [a, b], max(wa, wb)
        return best

    def dashed_rrect(self, x: float, y: float, w: float, h: float, r: float, color: str, width: float = 1.5,
                     dash: float = 6, gap: float = 4) -> None:
        """Contorno tracejado de cantos redondos (o cartão vazio do Painel)."""
        X, Y, W, H, R = self.px(x), self.px(y), self.px(x + w) - self.px(x), self.px(y + h) - self.px(y), self.px(r)
        b = max(1, self.px(width))
        outer = rounded_mask(W, H, R)
        inner = Image.new("L", (W, H), 0)
        inner.paste(rounded_mask(W - 2 * b, H - 2 * b, max(0, R - b)), (b, b))
        ring = ImageChops.subtract(outer, inner)
        dashes = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(dashes)
        on, period = self.px(dash), self.px(dash + gap)
        for k in range(R, W - R, period):
            d.rectangle((k, 0, min(k + on, W - R) - 1, H), fill=255)
        for k in range(R, H - R, period):
            d.rectangle((0, k, W, min(k + on, H - R) - 1), fill=255)
        for cx, cy in ((0, 0), (W - R, 0), (0, H - R), (W - R, H - R)):
            d.rectangle((cx, cy, cx + R - 1, cy + R - 1), fill=255)
        self.img.paste(color, (X, Y), ImageChops.multiply(ring, dashes))

    def label(self, x: float, cy: float, text: str, style: Style, anchor: str = "l", color: str | None = None) -> float:
        """Uma linha curta centrada na altura `cy` (rótulos de gráfico)."""
        f = font(style, self.s)
        self.draw.text((round(x * self.s), round(cy * self.s)), text, font=f, fill=color or style.color, anchor=anchor + "m")
        return f.getlength(text) / self.s

    def fit(self, text: str, style: Style, max_w: float) -> str:
        """Corta com reticências o que não cabe em `max_w`."""
        if self.measure(text, style) <= max_w:
            return text
        while text and self.measure(text + "…", style) > max_w:
            text = text[:-1]
        return text.rstrip() + "…"

    def wrap(self, text: str, style: Style, max_w: float, split: bool = False) -> list[str]:
        """Quebra em linhas que cabem em `max_w`; um \n no texto força a quebra, e um espaço que não quebra (\\u00a0) segura as
        duas palavras juntas. Com `split`, uma palavra maior que a linha (um link colado) quebra no meio."""
        lines: list[str] = []
        for part in text.split("\n"):
            line = ""
            for word in filter(None, part.split(" ")):
                while split and len(word) > 1 and self.measure(word, style) > max_w:
                    if line:
                        lines.append(line)
                        line = ""
                    cut = next(i for i in range(len(word) - 1, 0, -1) if i == 1 or self.measure(word[:i], style) <= max_w)
                    lines.append(word[:cut])
                    word = word[cut:]
                trial = f"{line} {word}".strip()
                if line and self.measure(trial, style) > max_w:
                    lines.append(line)
                    line = word
                else:
                    line = trial
            if line:
                lines.append(line)
        return lines

    def paragraph(self, x: float, top: float, text: str, style: Style, max_w: float) -> float:
        """Texto com quebra de linha; devolve a altura usada."""
        lines = self.wrap(text, style, max_w)
        for i, line in enumerate(lines):
            self.text(x, top + i * style.size * style.line, line, style)
        return len(lines) * style.size * style.line


@functools.lru_cache(maxsize=16)
def _picture(path: str, px: int) -> Image.Image:
    return Image.open(path).convert("RGBA").resize((px, px), Image.LANCZOS)


def paragraph_height(painter: Painter, text: str, style: Style, max_w: float) -> float:
    return len(painter.wrap(text, style, max_w)) * style.size * style.line


def _rgba(color: str, alpha: int) -> tuple[int, int, int, int]:
    return (*_rgb(color), alpha)


def medal(p: Painter, cx: float, y: float, size: float, icon: str, colors: tuple[str, str, str] | None) -> None:
    """A medalha de uma conquista, centrada em `cx`: com `colors` (um dos MEDAL_*), acesa, com o brilho
    na cor do pé; sem, apagada (badge-off com o ícone em dim)."""
    x, r = cx - size / 2, size * 0.29
    if colors:
        top, bottom, ink = colors
        p.shadow(x, y, size, size, r, _rgba(bottom, 190), dy=size * 0.19, blur=size * 0.42, spread=-size * 0.19)
        p.rrect(x, y, size, size, r, gradient(p.px(size), p.px(size), top, bottom))
        p.icon(icon, cx - size * 0.23, y + size * 0.27, size * 0.46, ink)
    else:
        p.rrect(x, y, size, size, r, BADGE_OFF, outline=FIELD_LINE)
        p.icon(icon, cx - size * 0.23, y + size * 0.27, size * 0.46, DIM)


def pips(p: Painter, cx: float, cy: float, total: int, level: int) -> None:
    """Os pontinhos de nível sob a medalha: os alcançados na cor de cada nível, os outros em track."""
    gap = 9
    x0 = cx - (total - 1) * gap / 2
    for i in range(total):
        p.circle(x0 + i * gap, cy, 2.4, MEDAL_LEVELS[i][1] if i < level else TRACK)


@dataclass
class Field:
    """Um campo de texto de verdade (tk.Entry), posto pela janela por cima do desenho do campo."""
    key: str
    x: float
    y: float
    w: float
    h: float
    value: str
    placeholder: str = ""
    max_len: int = 512
    on_change: object = None   # função(texto)
    on_enter: object = None    # função sem argumentos para o Enter; sem ela, o Enter só sai do campo


@dataclass
class Rendered:
    """Uma página ou barra desenhada: a imagem, a altura em pixels lógicos, as áreas clicáveis, os
    campos de texto e o painel aberto por cima dela."""
    image: Image.Image
    height: float
    regions: list
    fields: list = field(default_factory=list)
    sheet: Sheet | None = None


@dataclass
class Region:
    """Área clicável de uma imagem, em pixels lógicos."""
    x0: float
    y0: float
    x1: float
    y1: float
    action: object          # função sem argumentos
    key: str = ""
    drag: object = None     # função(x, y) chamada ao clicar e arrastar (o controle deslizante)
    radius: float = 10      # raio dos cantos do controle, para o contorno do teclado acompanhar
    step: object = None     # função(+1 ou -1) para as setas do teclado (o controle deslizante)
    toggle: bool = False    # abre e fecha: o segundo clique de um duplo clique não desfaz o primeiro

    def hit(self, x: float, y: float) -> bool:
        return self.x0 <= x < self.x1 and self.y0 <= y < self.y1


@dataclass
class Sheet:
    """Painel que desliza por cima da página, embaixo do botão `key` (a anotação de uma música). A página diz onde ele fica
    e o que tem dentro; quem desliza é a janela, que o fecha com `close`. As medidas são as dele aberto."""
    key: str
    x: float
    y: float
    w: float
    h: float
    body: Image.Image       # o conteúdo, sobre a cor do painel
    close: object

    def hit(self, x: float, y: float) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h


def sheet_frame(page: Image.Image, sheet: Sheet, part: float, scale: float) -> tuple[int, int, Image.Image]:
    """O painel com uma parte (0 a 1) já aberta, desenhado sobre o pedaço da página que fica atrás dele: o lugar e a imagem, em
    pixels de tela. O conteúdo desce junto com a borda de baixo."""
    room = 60                                   # a sombra em volta
    left, top = max(0, round((sheet.x - room) * scale)), max(0, round((sheet.y - room) * scale))
    p = Painter(1, 1, scale)
    right, bottom = round((sheet.x + sheet.w + room) * scale), round((sheet.y + sheet.h + room) * scale)
    # enquanto o painel fecha, a página pode ter encolhido e acabar antes dele
    p.img = page.crop((left, top, max(left + 1, min(page.width, right)), max(top + 1, min(page.height, bottom))))
    x, y, h = sheet.x - left / scale, sheet.y - top / scale, max(2.0, sheet.h * part)
    p.shadow(x, y, sheet.w, h, 12, (0, 0, 0, 150), dy=8, blur=24)
    p.rrect(x, y, sheet.w, h, 12, FIELD, outline=SHEET_LINE)
    hidden, edge_x, edge_y = p.px(sheet.h - h), p.px(8), p.px(6)        # as beiradas ficam com o contorno
    if p.px(h) > 2 * edge_y:
        p.img.paste(sheet.body.crop((edge_x, hidden + edge_y, sheet.body.width - edge_x, sheet.body.height - edge_y)),
                    (p.px(x) + edge_x, p.px(y) + edge_y))
    return left, top, p.img


def segmented(p: Painter, right: float, top: float, labels: list[str], selected: int,
              keys: list[str] | None = None, actions: list | None = None) -> tuple[float, float, list[Region]]:
    """Controle de abas pequenas (como "14 dias | 16 semanas | Tudo"), alinhado à direita em `right`.
    Devolve largura, altura e as áreas clicáveis; um item com a ação None (o "…" das páginas) não é clicável."""
    style = Style(12.5, 600, MUTED, line=1.25)
    widths = [p.measure(t, style) + 24 for t in labels]
    w = sum(widths) + 2 * (len(labels) - 1) + 8
    h = 3 + 6 + style.size * style.line + 6 + 3 + 2
    x0 = right - w
    p.rrect(x0, top, w, h, 11, FIELD, outline=PANEL_LINE)
    regions = []
    x = x0 + 4
    for i, (label, iw) in enumerate(zip(labels, widths)):
        if i == selected:
            p.rrect(x, top + 4, iw, h - 8, 8, SELECTED)
        p.text(x + iw / 2, top + 4 + 6, label, style, anchor="m", color=TEXT if i == selected else MUTED)
        if actions and actions[i]:
            regions.append(Region(x, top + 4, x + iw, top + h - 4, actions[i], (keys or labels)[i], radius=8))
        x += iw + 2
    return w, h, regions


# ---- controles dos Ajustes ------------------------------------------------------------------------
CONTROL = Style(13.5, 400, TEXT, line=1.3)
BUTTON = Style(13, 600, TEXT, line=1.3)


def switch(p: Painter, x: float, y: float, on: bool) -> None:
    """Chave liga/desliga de 38 × 22, acesa no degradê do palco."""
    if on:
        p.rrect(x, y, 38, 22, 11, gradient(p.px(38), p.px(22), AMBER, ORANGE, horizontal=True))
        p.circle(x + 38 - 3 - 8, y + 11, 8, "#FFFFFF")
    else:
        p.rrect(x, y, 38, 22, 11, SWITCH_OFF)
        p.circle(x + 3 + 8, y + 11, 8, "#C9CDD8")


def text_box(p: Painter, x: float, y: float, w: float, h: float = 34, focused: bool = False, bad: bool = False) -> None:
    """O fundo de um campo; o texto vem de um tk.Entry posto por cima, ou de `select_box`."""
    if focused:
        p.rrect(x - 3, y - 3, w + 6, h + 6, 13, FOCUS_RING)
    p.rrect(x, y, w, h, 10, FIELD, outline=AMBER if focused else ORANGE if bad else FIELD_LINE)


def select_box(p: Painter, x: float, y: float, w: float, text: str, focused: bool = False) -> None:
    text_box(p, x, y, w, 34, focused)
    p.text(x + 12, y + (34 - CONTROL.size * CONTROL.line) / 2, text, CONTROL, max_w=w - 44)
    p.icon("down", x + w - 12 - 14, y + 10, 14, MUTED, stroke=2.2)


def select_width(p: Painter, labels: list[str]) -> float:
    return max(p.measure(label, CONTROL) for label in labels) + 12 + 44


def slider(p: Painter, x: float, y: float, w: float, frac: float) -> None:
    """Controle deslizante de 22 de altura; `frac` de 0 a 1."""
    frac = min(1.0, max(0.0, frac))
    p.rrect(x, y + 8, w, 6, 3, TRACK)
    cx = x + 8 + (w - 16) * frac
    if cx - x > 0:
        p.rrect(x, y + 8, cx - x, 6, 3, gradient(p.px(cx - x), p.px(6), AMBER, ORANGE, horizontal=True))
    p.shadow(cx - 8, y + 3, 16, 16, 8, (0, 0, 0, 128), dy=1, blur=4)
    p.circle(cx, y + 11, 8, "#FFFFFF")


def button(p: Painter, x: float, y: float, text: str, anchor: str = "l") -> float:
    """Botão secundário (fundo claro e translúcido); devolve a largura."""
    w = p.measure(text, BUTTON) + 28
    if anchor == "r":
        x -= w
    p.rrect(x, y, w, 34, 10, BTN, outline=BTN_LINE)
    p.text(x + 14, y + (34 - BUTTON.size * BUTTON.line) / 2, text, BUTTON)
    return w


# ---- prévia do Discord -----------------------------------------------------------------------------
CARD_K = Style(11.5, 700, CARD_MUTED, line=1.38)
CARD_TEXT = Style(13, 400, "#F2F3F5", line=1.38)
CARD_APP = Style(13, 700, "#F2F3F5", line=1.38)
CARD_EL = Style(13, 400, CARD_MUTED, line=1.38)
CARD_BTN = Style(12.5, 600, "#F2F3F5", line=1.3)


def discord_card_height(buttons: int) -> float:
    rows = 4 * 13 * 1.38
    return 12 + 11.5 * 1.38 + 8 + max(64, rows) + (10 + buttons * 30 + (buttons - 1) * 6 if buttons else 0) + 13


def discord_card(p: Painter, x: float, y: float, w: float, verb: str, lines: list[str], buttons: list[str]) -> float:
    """O cartão como o Discord mostra no perfil: título, imagem do amplificador e as 4 linhas."""
    h = discord_card_height(len(buttons))
    p.shadow(x, y, w, h, 8, (0, 0, 0, 191), dy=22, blur=44, spread=-14)
    p.rrect(x, y, w, h, 8, CARD, outline=CARD_LINE)
    p.text(x + 12, y + 12, verb, CARD_K)
    top = y + 12 + 11.5 * 1.38 + 8
    rows_h = 4 * 13 * 1.38
    art_y = top + (max(64, rows_h) - 64) / 2
    p.rrect(x + 12, art_y, 64, 64, 8, gradient(p.px(64), p.px(64), "#FF7A3D", "#B50F17"))
    p.icon("amp", x + 12 + 12, art_y + 12, 40, "#FFFFFF", stroke=1.2)
    p.icon("amp_grille", x + 12 + 12, art_y + 12, 40, "#FFFFFF", stroke=0.9, alpha=0.5)
    tx, tw = x + 12 + 64 + 12, w - 12 - 64 - 12 - 12
    ty = top + (max(64, rows_h) - rows_h) / 2
    for i, (line, style) in enumerate(zip(lines, (CARD_APP, CARD_TEXT, CARD_TEXT, CARD_EL))):
        if line:
            p.text(tx, ty + i * 13 * 1.38, line, style, max_w=tw)
    by = top + max(64, rows_h) + 10
    for label in buttons:
        p.rrect(x + 12, by, w - 24, 30, 4, CARD_BUTTON)
        p.text(x + w / 2, by + (30 - 12.5 * 1.3) / 2, label, CARD_BTN, anchor="m", max_w=w - 40)
        by += 36
    return h


MEMBER_NAME = Style(13.5, 600, TEXT, line=1.3)
MEMBER_LINE = Style(12, 400, MUTED, line=1.3)


def member_row(p: Painter, x: float, y: float, w: float, name: str, line: str) -> float:
    """Como a pessoa aparece na lista de membros do servidor."""
    p.rrect(x, y, w, 52, 10, PANEL, outline=PANEL_LINE)
    p.circle(x + 12 + 16, y + 26, 16, "#3A3F52")
    p.text(x + 12 + 16, y + 26 - 6.5, name[:1].upper(), Style(13, 700, TEXT, line=1.0), anchor="m")
    p.circle(x + 12 + 32 - 4, y + 26 + 16 - 4, 7.5, PANEL)
    p.circle(x + 12 + 32 - 4, y + 26 + 16 - 4, 5, GREEN)
    tx = x + 12 + 32 + 10
    p.text(tx, y + 26 - (13.5 * 1.3 + 12 * 1.3) / 2, name, MEMBER_NAME)
    p.text(tx, y + 26 - (13.5 * 1.3 + 12 * 1.3) / 2 + 13.5 * 1.3, line, MEMBER_LINE, max_w=w - (tx - x) - 12)
    return 52