import re
import struct
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import ImageFont

from .align import Word, ends_sentence
from .style import Style

PAUSE = 0.4
LINGER = 0.5
_CLOSERS = re.escape("'\"\u2019\u201d)]")
_SOFT_END = re.compile(rf"[,;:\u2014\u2013-][{_CLOSERS}]*$")

Measure = Callable[[str], float]


@dataclass(frozen=True)
class Chunk:
    words: list[Word]
    lines: list[int]
    """Number of words on each displayed line (one or two entries)."""
    start: float
    end: float


def _win_height(path: Path) -> tuple[int, int]:
    """(usWinAscent + usWinDescent, unitsPerEm): libass maps the ASS font size onto the Windows height."""
    data = path.read_bytes()
    count = struct.unpack_from(">H", data, 4)[0]
    tables = {data[12 + 16 * i : 16 + 16 * i]: struct.unpack_from(">I", data, 20 + 16 * i)[0] for i in range(count)}
    upem = struct.unpack_from(">H", data, tables[b"head"] + 18)[0]
    if b"OS/2" in tables:
        ascent, descent = struct.unpack_from(">HH", data, tables[b"OS/2"] + 74)
        if ascent + descent:
            return ascent + descent, upem
    ascent, descent = struct.unpack_from(">hh", data, tables[b"hhea"] + 4)
    return ascent - descent, upem


class TextMeasure:
    """Width of display text in ASS script units, as libass will draw it."""

    def __init__(self, style: Style):
        path = style.font_path()
        height, upem = _win_height(path)
        self._font = ImageFont.truetype(str(path), upem)
        self._scale = style.font_size / height
        self._transform = style.transform
        self._cache: dict[str, float] = {}

    def __call__(self, text: str) -> float:
        width = self._cache.get(text)
        if width is None:
            width = self._cache[text] = self._font.getlength(self._transform(text)) * self._scale
        return width


def line_layout(texts: list[str], measure: Measure, style: Style) -> tuple[float, list[float]]:
    """Width of one line of words and each word's center measured from the line's left edge."""
    gap = measure(" ") + style.word_spacing
    centers = []
    x = 0.0
    for text in texts:
        width = measure(text)
        centers.append(x + width / 2)
        x += width + gap
    return x - gap, centers


def _line_width(texts: list[str], measure: Measure, style: Style) -> float:
    grow = (style.highlight_scale - 100) / 100
    width, _ = line_layout(texts, measure, style)
    return width + grow * max(measure(t) for t in texts) + 2 * style.outline_width


def fit_lines(texts: list[str], measure: Measure, style: Style, max_width: float) -> list[int] | None:
    """Words per line for a layout of at most two lines inside max_width, or None if none fits."""
    if len(texts) == 1 or _line_width(texts, measure, style) <= max_width:
        return [len(texts)]
    best: tuple[float, int] | None = None
    for k in range(1, len(texts)):
        widest = max(_line_width(texts[:k], measure, style), _line_width(texts[k:], measure, style))
        if widest <= max_width and (best is None or widest < best[0]):
            best = (widest, k)
    return None if best is None else [best[1], len(texts) - best[1]]


def chunk_words(words: list[Word], style: Style, measure: Measure, max_width: float, duration: float) -> list[Chunk]:
    groups: list[tuple[list[Word], list[int]]] = []
    start = 0
    for i, w in enumerate(words):
        if ends_sentence(w.text) or i == len(words) - 1:
            groups.extend(_split_sentence(words[start : i + 1], style, measure, max_width))
            start = i + 1

    chunks = []
    for n, (group, lines) in enumerate(groups):
        end = group[-1].end + LINGER
        end = min(end, groups[n + 1][0][0].start if n + 1 < len(groups) else duration)
        chunks.append(Chunk(group, lines, group[0].start, end))
    return chunks


def _split_sentence(words: list[Word], style: Style, measure: Measure, max_width: float):
    """Best split of one sentence into fitting chunks: few, even chunks ending at commas and pauses."""
    n = len(words)
    texts = [w.text for w in words]
    soft = [
        bool(_SOFT_END.search(words[m].text)) or (m + 1 < n and words[m + 1].start - words[m].end >= PAUSE)
        for m in range(n)
    ]

    best: list[tuple[float, int, list[int]] | None] = [None] * (n + 1)
    best[0] = (0.0, 0, [])
    for i in range(1, n + 1):
        for size in range(1, min(style.max_words, i) + 1):
            j = i - size
            if best[j] is None:
                continue
            lines = fit_lines(texts[j:i], measure, style, max_width)
            if lines is None:
                continue
            cost = best[j][0] + 1.0 + 0.1 * (style.max_words - size) ** 2
            if size == 1 and n > 1:
                cost += 1.5
            if i < n and not soft[i - 1]:
                cost += 3.0
            cost += 2.0 * sum(soft[j : i - 1])
            if best[i] is None or cost < best[i][0]:
                best[i] = (cost, j, lines)

    out = []
    i = n
    while i > 0:
        _, j, lines = best[i]
        out.append((words[j:i], lines))
        i = j
    out.reverse()
    return out
