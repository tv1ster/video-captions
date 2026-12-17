import re
import tomllib
from dataclasses import dataclass, fields
from importlib.resources import files
from pathlib import Path

from . import CaptionError

BUNDLED_FONT = "Montserrat-ExtraBold.ttf"
CASES = ("original", "upper", "lower")
_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


class StyleError(CaptionError):
    pass


@dataclass(frozen=True)
class Style:
    """Caption look. Sizes are in units of a 1920-pixel-high frame."""

    font: str | None = None
    font_size: int = 110
    base_color: str = "#FFFFFF"
    highlight_color: str = "#FFE000"
    highlight_scale: int = 100
    outline_width: float = 7.0
    word_spacing: float = 10.0
    case: str = "original"
    position: float = 0.75
    max_words: int = 4
    safe_width: float = 0.70

    def font_path(self) -> Path:
        if self.font is None:
            return Path(str(files("captions").joinpath("fonts", BUNDLED_FONT)))
        return Path(self.font)

    def transform(self, text: str) -> str:
        if self.case == "upper":
            return text.upper()
        if self.case == "lower":
            return text.lower()
        return text


def ass_color(color: str) -> str:
    """`#RRGGBB` to the ASS `BBGGRR` hex order."""
    return (color[5:7] + color[3:5] + color[1:3]).upper()


def _number(key: str, value, lo: float, hi: float, integer: bool):
    if isinstance(value, bool) or not isinstance(value, int if integer else (int, float)):
        kind = "an integer" if integer else "a number"
        raise StyleError(f"style key '{key}' must be {kind}, got {value!r}")
    if not lo <= value <= hi:
        raise StyleError(f"style key '{key}' must be between {lo} and {hi}, got {value}")
    return value if integer else float(value)


def _validate(key: str, value, base_dir: Path):
    match key:
        case "font":
            if not isinstance(value, str):
                raise StyleError(f"style key 'font' must be a path to a .ttf or .otf file, got {value!r}")
            path = (base_dir / value).resolve()
            if path.suffix.lower() not in (".ttf", ".otf"):
                raise StyleError(f"style key 'font' must be a .ttf or .otf file, got '{value}'")
            if not path.is_file():
                raise StyleError(f"style key 'font': file not found: {path}")
            return str(path)
        case "font_size":
            return _number(key, value, 10, 400, True)
        case "base_color" | "highlight_color":
            if not isinstance(value, str) or not _COLOR.fullmatch(value):
                raise StyleError(f"style key '{key}' must be a color like \"#FFE000\", got {value!r}")
            return value.upper()
        case "highlight_scale":
            return _number(key, value, 100, 200, True)
        case "outline_width":
            return _number(key, value, 0, 30, False)
        case "word_spacing":
            return _number(key, value, 0, 100, False)
        case "case":
            if value not in CASES:
                raise StyleError(f"style key 'case' must be one of {', '.join(CASES)}, got {value!r}")
            return value
        case "position":
            return _number(key, value, 0.05, 0.95, False)
        case "max_words":
            return _number(key, value, 1, 10, True)
        case "safe_width":
            return _number(key, value, 0.3, 1.0, False)


def load_style(path: Path | None) -> Style:
    if path is None:
        return Style()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise StyleError(f"style file not found: {path}") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise StyleError(f"style file {path} is not valid TOML: {e}") from None
    known = {f.name for f in fields(Style)}
    for key in data:
        if key not in known:
            raise StyleError(f"unknown style key '{key}' in {path} (known keys: {', '.join(sorted(known))})")
    return Style(**{key: _validate(key, value, path.parent) for key, value in data.items()})
