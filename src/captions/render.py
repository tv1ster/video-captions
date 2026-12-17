import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import CaptionError


def render(video: Path, subs: str, font: Path, output: Path, pix_fmt: str) -> None:
    """Burn ASS subtitles into the video; audio is copied, picture re-encoded at CRF 18."""
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f".{output.stem}.partial{output.suffix}")
    with tempfile.TemporaryDirectory(prefix="captions-") as work:
        # ffmpeg filter arguments treat ':' and '\' specially, so the filter only sees relative names
        Path(work, "subs.ass").write_text(subs, encoding="utf-8")
        Path(work, "fonts").mkdir()
        shutil.copy2(font, Path(work, "fonts", font.name))
        cmd = [
            "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
            "-i", str(video.resolve()),
            "-map", "0:v:0", "-map", "0:a?", "-map_metadata", "0",
            "-vf", "ass=subs.ass:fontsdir=fonts",
            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", pix_fmt,
            "-fps_mode", "passthrough",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(partial.resolve()),
        ]  # fmt: skip
        result = subprocess.run(cmd, cwd=work, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        partial.unlink(missing_ok=True)
        lines = result.stderr.strip().splitlines()
        raise CaptionError(f"ffmpeg failed: {lines[-1] if lines else f'exit code {result.returncode}'}")
    os.replace(partial, output)
