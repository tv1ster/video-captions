from pathlib import Path

from PIL import ImageFont

from .chunk import Chunk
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


def build_ass(chunks: list[Chunk], style: Style, play_res_x: int) -> str:
    base = ass_color(style.base_color)
    highlight = ass_color(style.highlight_color)
    scale = style.highlight_scale
    pop = (
        f"\\fscx100\\fscy100\\t(0,{POP_MS},\\fscx{scale}\\fscy{scale})" if scale != 100 else ""
    )
    position = f"{{\\an5\\pos({play_res_x // 2},{round(PLAY_RES_Y * style.position)})}}"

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
        f"Style: Caption,{font_name(style.font_path())},{style.font_size},&H00{base},&H00{base},&H00000000,"
        f"&H80000000,0,0,0,0,100,100,0,0,1,{style.outline_width:g},{SHADOW},5,0,0,0,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for chunk in chunks:
        texts = [_escape(style.transform(w.text)) for w in chunk.words]
        breaks = {chunk.lines[0]} if len(chunk.lines) == 2 else set()
        for i, word in enumerate(chunk.words):
            start = ass_time(word.start)
            end = ass_time(chunk.words[i + 1].start if i + 1 < len(chunk.words) else chunk.end)
            if start == end:
                continue
            parts = []
            for k, text in enumerate(texts):
                if k:
                    parts.append("\\N" if k in breaks else " ")
                parts.append(f"{{\\c&H{highlight}&{pop}}}{text}{{\\r}}" if k == i else text)
            out.append(f"Dialogue: 0,{start},{end},Caption,,0,0,0,,{position}{''.join(parts)}")
    return "\n".join(out) + "\n"
