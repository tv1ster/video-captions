import argparse
import sys
import time
from pathlib import Path

from . import CaptionError, probe, recognize, render
from .align import align, tokenize
from .chunk import TextMeasure, chunk_words
from .style import load_style
from .subs import build_ass, play_res

LOW_MATCH = 0.5
# video players auto-load subtitle files next to a video whose name contains the video's name
KEPT_SUBS_DIR = "captions-edit"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="captions",
        description="Burn word-synced, highlighted captions into a video using its script.",
    )
    p.add_argument("video", type=Path, help="input video")
    p.add_argument("script", type=Path, nargs="?", help="script text file (UTF-8) with the spoken words")
    p.add_argument("-o", "--output", type=Path, help="output video (default: <video>.captioned.mp4 next to the input)")
    p.add_argument("--force", action="store_true", help="overwrite the output file if it exists")
    p.add_argument("--style", type=Path, help="TOML file overriding caption style values")
    p.add_argument("--model", default=recognize.DEFAULT_MODEL, help=f"recognition model (default: {recognize.DEFAULT_MODEL})")
    p.add_argument("--keep-subs", action="store_true", help=f"also write the generated .ass subtitle file to {KEPT_SUBS_DIR}/ next to the output")
    p.add_argument("--subs", type=Path, help="burn this .ass file instead of a script (no recognition)")
    return p


def _stage(message: str) -> None:
    print(message, flush=True)


def _warn(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr, flush=True)


def _progress(fraction: float) -> None:
    print(f"\r  {fraction:4.0%}", end="", flush=True)


def _elapsed(seconds: float) -> str:
    minutes, seconds = divmod(seconds, 60)
    return f"{int(minutes)} min {seconds:02.0f} s" if minutes else f"{seconds:.1f} s"


def _require_file(path: Path, what: str) -> None:
    if not path.is_file():
        raise CaptionError(f"{what} not found: {path}")


def run(args: argparse.Namespace) -> None:
    started = time.monotonic()
    _require_file(args.video, "video")
    if args.subs:
        _require_file(args.subs, "subtitle file")
    else:
        _require_file(args.script, "script")
    style = load_style(args.style)
    output = args.output or args.video.with_name(f"{args.video.stem}.captioned.mp4")
    if output.exists() and not args.force:
        raise CaptionError(f"output already exists: {output} (use --force to overwrite)")
    probe.require_tools()

    _stage(f"Reading video {args.video}")
    info = probe.probe(args.video)
    if abs(info.width * 16 - info.height * 9) > 0.01 * info.height * 9:
        _warn(f"video is {info.width}x{info.height}, not 9:16; captions use the same relative layout")

    match_rate = None
    if args.subs:
        subs = args.subs.read_text(encoding="utf-8-sig")
    else:
        script = args.script.read_text(encoding="utf-8-sig")
        tokens = tokenize(script)
        if not tokens:
            raise CaptionError(f"script is empty: {args.script}")
        if not info.has_audio:
            raise CaptionError(f"{args.video} has no audio track, so there is no speech to align the script against")

        _stage(f"Recognizing speech ({args.model})")
        heard = recognize.recognize(args.video, args.model, script, _stage, _progress)
        print()

        _stage("Aligning script")
        alignment = align(tokens, heard, info.duration)
        match_rate = alignment.match_rate
        if match_rate < LOW_MATCH:
            _warn(f"only {match_rate:.0%} of script words matched the speech; the script may not belong to this video")

        play_x, _ = play_res(info.width, info.height)
        measure = TextMeasure(style)
        chunks = chunk_words(alignment.words, style, measure, style.safe_width * play_x, info.duration)
        subs = build_ass(chunks, style, play_x, measure)
        if args.keep_subs:
            subs_path = output.parent / KEPT_SUBS_DIR / f"{output.stem}.ass"
            subs_path.parent.mkdir(parents=True, exist_ok=True)
            subs_path.write_text(subs, encoding="utf-8")
            _stage(f"Subtitles written to {subs_path}")

    _stage("Rendering")
    render.render(args.video, subs, style.font_path(), output, info.pix_fmt)

    print(f"Done in {_elapsed(time.monotonic() - started)}")
    print(f"Output: {output}")
    if match_rate is not None:
        print(f"Match rate: {match_rate:.0%}")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if (args.script is None) == (args.subs is None):
        parser.error("give either a script file or --subs <file>, not both")
    try:
        run(args)
    except CaptionError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    return 0
