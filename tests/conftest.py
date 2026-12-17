import shutil
import subprocess

import pytest

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg not on PATH"
)


def make_clip(path, *, audio=True, size="720x1280", rate=30, seconds=2):
    """Synthetic test clip from ffmpeg's lavfi sources."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-shortest", str(path)]
    subprocess.run(cmd, check=True)
    return path


@pytest.fixture(scope="session")
def clip_with_audio(tmp_path_factory):
    return make_clip(tmp_path_factory.mktemp("media") / "with_audio.mp4")


@pytest.fixture(scope="session")
def clip_without_audio(tmp_path_factory):
    return make_clip(tmp_path_factory.mktemp("media") / "silent.mp4", audio=False)
