from pathlib import Path

from PIL import ImageFont

from .chunk import Chunk, Measure, line_layout
from .style import Style, ass_color

PLAY_RES_Y = 1920
SHADOW = 3
POP_MS = 80


def play_res(width: int, height: int) -> tuple[int, int]:
    """Script resolution with a fixed height, so layout scales uniformly with the frame."""
    return round(PLAY_RES_Y * width / height), PLAY_RES_Y


def font_name(path: Path) -> str:
    family, style = ImageFont.truetype(str(path), 10).getname()
    return family if style in ("Regular", "", None) else f"{family} {style}"


def ass_time(t: float) -> str:
    cs = round(t * 100)
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def _escape(text: str) -> str:
    return text.replace("\\", "\u29f5").replace("{", "(").replace("}", ")")


def word_centers(
    texts: list[str], lines: list[int], measure: Measure, style: Style, cx: float, cy: float
) -> list[tuple[float, float]]:
    """Center of every word with the chunk's lines centered on (cx, cy), one font size apart."""
    out = []
    i = 0
    for row, count in enumerate(lines):
        y = cy + (row - (len(lines) - 1) / 2) * style.font_size
        width, centers = line_layout(texts[i : i + count], measure, style)
        out.extend((cx - width / 2 + c, y) for c in centers)
        i += count
    return out


def build_ass(chunks: list[Chunk], style: Style, play_res_x: int, measure: Measure) -> str:
    """Each word is placed on its own, so the scaled highlight on top never moves its neighbours."""
    highlight = ass_color(style.highlight_color)
    scale = style.highlight_scale
    pop = f"\\fscx100\\fscy100\\t(0,{POP_MS},\\fscx{scale}\\fscy{scale})" if scale != 100 else ""

    out = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {play_res_x}",
        f"PlayResY: {PLAY_RES_Y}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Caption,{font_name(style.font_path())},{style.font_size},&H00{ass_color(style.base_color)},"
        f"&H00{ass_color(style.base_color)},&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,{style.outline_width:g},"
        f"{SHADOW},5,0,0,0,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def event(layer: int, start: float, end: float, text: str) -> None:
        start_s, end_s = ass_time(start), ass_time(end)
        if start_s != end_s:
            out.append(f"Dialogue: {layer},{start_s},{end_s},Caption,,0,0,0,,{text}")

    cx, cy = play_res_x / 2, PLAY_RES_Y * style.position
    for chunk in chunks:
        words = chunk.words
        centers = word_centers([w.text for w in words], chunk.lines, measure, style, cx, cy)
        for k, (word, (x, y)) in enumerate(zip(words, centers)):
            text = _escape(style.transform(word.text))
            place = f"\\an5\\pos({x:.1f},{y:.1f})"
            active_end = words[k + 1].start if k + 1 < len(words) else chunk.end
            event(0, chunk.start, word.start, f"{{{place}}}{text}")
            event(1, word.start, active_end, f"{{{place}\\c&H{highlight}&{pop}}}{text}")
            event(0, active_end, chunk.end, f"{{{place}}}{text}")
    return "\n".join(out) + "\n"
