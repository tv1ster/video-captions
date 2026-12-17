import pytest

from captions import CaptionError, probe
from captions.align import Word
from captions.chunk import TextMeasure, chunk_words
from captions.render import render
from captions.style import Style
from captions.subs import build_ass, play_res
from conftest import needs_ffmpeg


def generated_ass(info, style):
    words = [Word(w, 0.2 + 0.35 * i, 0.5 + 0.35 * i) for i, w in enumerate("Hello there, this is a test.".split())]
    px, _ = play_res(info.width, info.height)
    measure = TextMeasure(style)
    chunks = chunk_words(words, style, measure, style.safe_width * px, info.duration)
    return build_ass(chunks, style, px, measure)


@needs_ffmpeg
def test_burn_keeps_duration_fps_and_audio(clip_with_audio, tmp_path):
    source = probe.probe(clip_with_audio)
    style = Style()
    out = tmp_path / "out dir" / "captioned.mp4"
    render(clip_with_audio, generated_ass(source, style), style.font_path(), out, source.pix_fmt)

    result = probe.probe(out)
    assert (result.width, result.height) == (source.width, source.height)
    assert result.fps == source.fps
    assert result.duration == pytest.approx(source.duration, abs=0.05)
    assert result.has_audio
    assert result.pix_fmt == source.pix_fmt
    assert not list(out.parent.glob(".*partial*"))


@needs_ffmpeg
def test_ffmpeg_failure_leaves_no_output(clip_with_audio, tmp_path):
    out = tmp_path / "bad.mp4"
    with pytest.raises(CaptionError, match="ffmpeg failed"):
        render(clip_with_audio, "", Style().font_path(), out, "not_a_pix_fmt")
    assert list(tmp_path.iterdir()) == []
