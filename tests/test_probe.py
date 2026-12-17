from fractions import Fraction

import pytest

from captions import CaptionError, probe
from conftest import needs_ffmpeg


@needs_ffmpeg
def test_probe_clip_with_audio(clip_with_audio):
    info = probe.probe(clip_with_audio)
    assert (info.width, info.height) == (720, 1280)
    assert info.fps == Fraction(30)
    assert info.duration == pytest.approx(2.0, abs=0.1)
    assert info.has_audio
    assert info.pix_fmt == "yuv420p"


@needs_ffmpeg
def test_probe_clip_without_audio(clip_without_audio):
    assert not probe.probe(clip_without_audio).has_audio


@needs_ffmpeg
def test_probe_unreadable_file(tmp_path):
    bad = tmp_path / "notavideo.mp4"
    bad.write_text("hello")
    with pytest.raises(CaptionError, match="cannot read video"):
        probe.probe(bad)


@needs_ffmpeg
def test_require_tools_passes_with_full_ffmpeg():
    probe.require_tools()


def test_missing_ffmpeg_is_reported(monkeypatch):
    monkeypatch.setattr(probe.shutil, "which", lambda name: None)
    with pytest.raises(CaptionError, match="ffmpeg is required and must be on PATH"):
        probe.require_tools()
    with pytest.raises(CaptionError, match="ffprobe is required"):
        probe.probe("x.mp4")
