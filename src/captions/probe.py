import json
import shutil
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from . import CaptionError


@dataclass(frozen=True)
class VideoInfo:
    width: int
    height: int
    fps: Fraction
    duration: float
    has_audio: bool
    pix_fmt: str


def require_tools() -> None:
    """Fail early unless ffmpeg (with libass) and ffprobe are on PATH."""
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise CaptionError(f"{tool} is required and must be on PATH (install ffmpeg, e.g. `winget install Gyan.FFmpeg`)")
    filters = subprocess.run(
        ["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, check=False
    ).stdout
    if not any(line.split()[1:2] == ["ass"] for line in filters.splitlines()):
        raise CaptionError("ffmpeg on PATH has no subtitle support (libass); install a full ffmpeg build")


def probe(path: Path) -> VideoInfo:
    if shutil.which("ffprobe") is None:
        raise CaptionError("ffprobe is required and must be on PATH (it ships with ffmpeg)")
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()
        raise CaptionError(f"cannot read video {path}: {detail[-1] if detail else 'ffprobe failed'}")
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise CaptionError(f"{path} has no video stream")

    width, height = int(video["width"]), int(video["height"])
    rotation = next((int(sd.get("rotation", 0)) for sd in video.get("side_data_list", []) if "rotation" in sd), 0)
    if abs(rotation) % 180 == 90:
        width, height = height, width

    rate = video.get("avg_frame_rate", "0/0")
    fps = Fraction(rate if rate != "0/0" else video["r_frame_rate"])
    duration = float(data.get("format", {}).get("duration") or video.get("duration") or 0.0)
    return VideoInfo(
        width=width,
        height=height,
        fps=fps,
        duration=duration,
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
        pix_fmt=video.get("pix_fmt", "yuv420p"),
    )
