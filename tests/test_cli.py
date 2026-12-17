import shutil

import pytest

from captions import cli
from captions.align import Word
from conftest import make_clip, needs_ffmpeg

SCRIPT = "Hello there, this is a test.\nIt works."


@pytest.fixture
def clip(clip_with_audio, tmp_path):
    return shutil.copy(clip_with_audio, tmp_path / "clip.mp4")


@pytest.fixture
def script(tmp_path):
    path = tmp_path / "script.txt"
    path.write_text(SCRIPT, encoding="utf-8")
    return path


@pytest.fixture
def fake_recognizer(monkeypatch):
    calls = []

    def fake(video, model, script, notify, progress):
        calls.append(model)
        return [Word(w, 0.1 + 0.2 * i, 0.25 + 0.2 * i) for i, w in enumerate(SCRIPT.lower().split())]

    monkeypatch.setattr("captions.recognize.recognize", fake)
    return calls


@pytest.fixture
def no_recognition(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("recognition must not run")

    monkeypatch.setattr("captions.recognize.recognize", fail)


@needs_ffmpeg
def test_default_output_path_and_summary(clip, script, fake_recognizer, capsys):
    assert cli.main([str(clip), str(script), "--model", "small.en"]) == 0
    assert (clip.parent / "clip.captioned.mp4").is_file()
    assert fake_recognizer == ["small.en"]
    out = capsys.readouterr().out.strip().splitlines()
    assert out[-2] == f"Output: {clip.parent / 'clip.captioned.mp4'}"
    assert out[-1] == "Match rate: 100%"


@needs_ffmpeg
def test_explicit_output_and_keep_subs(clip, script, fake_recognizer, tmp_path):
    out = tmp_path / "out" / "final.mp4"
    assert cli.main([str(clip), str(script), "-o", str(out), "--keep-subs"]) == 0
    assert out.is_file()
    assert "Hello" in (tmp_path / "out" / "captions-edit" / "final.ass").read_text(encoding="utf-8")
    assert not list((tmp_path / "out").glob("*.ass"))


def test_refuses_to_overwrite(clip_with_audio, script, no_recognition, tmp_path, capsys):
    existing = tmp_path / "taken.mp4"
    existing.write_bytes(b"keep me")
    assert cli.main([str(clip_with_audio), str(script), "-o", str(existing)]) == 1
    assert existing.read_bytes() == b"keep me"
    assert str(existing) in capsys.readouterr().err


def test_style_typo_fails_before_recognition(clip_with_audio, script, no_recognition, tmp_path, capsys):
    style = tmp_path / "style.toml"
    style.write_text('higlight_color = "#00FF00"\n', encoding="utf-8")
    assert cli.main([str(clip_with_audio), str(script), "--style", str(style), "-o", str(tmp_path / "o.mp4")]) == 1
    assert "higlight_color" in capsys.readouterr().err


@needs_ffmpeg
def test_subs_path_skips_recognition(clip, script, fake_recognizer, monkeypatch):
    assert cli.main([str(clip), str(script), "--keep-subs"]) == 0
    subs = clip.parent / "captions-edit" / "clip.captioned.ass"
    subs.write_text(subs.read_text(encoding="utf-8").replace("Hello", "Howdy"), encoding="utf-8")
    rendered = []
    monkeypatch.setattr("captions.recognize.recognize", lambda *a: pytest.fail("recognition ran"))
    monkeypatch.setattr("captions.render.render", lambda video, text, font, output, pix_fmt: rendered.append(text))
    assert cli.main([str(clip), "--subs", str(subs), "--force"]) == 0
    assert "Howdy" in rendered[0] and "Hello" not in rendered[0]


def test_script_and_subs_are_mutually_exclusive(clip_with_audio, script):
    with pytest.raises(SystemExit) as e:
        cli.main([str(clip_with_audio), str(script), "--subs", "x.ass"])
    assert e.value.code == 2


@needs_ffmpeg
def test_video_without_audio(clip_without_audio, script, no_recognition, tmp_path, capsys):
    assert cli.main([str(clip_without_audio), str(script), "-o", str(tmp_path / "o.mp4")]) == 1
    assert "no audio" in capsys.readouterr().err


@needs_ffmpeg
def test_empty_script(clip_with_audio, no_recognition, tmp_path, capsys):
    empty = tmp_path / "empty.txt"
    empty.write_text(" \n\n — \n", encoding="utf-8")
    assert cli.main([str(clip_with_audio), str(empty), "-o", str(tmp_path / "o.mp4")]) == 1
    assert "script is empty" in capsys.readouterr().err


def test_missing_video(script, tmp_path, capsys):
    assert cli.main([str(tmp_path / "nope.mp4"), str(script)]) == 1
    assert "video not found" in capsys.readouterr().err


def test_missing_ffmpeg(clip_with_audio, script, no_recognition, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("captions.probe.shutil.which", lambda name: None)
    assert cli.main([str(clip_with_audio), str(script), "-o", str(tmp_path / "o.mp4")]) == 1
    assert "ffmpeg is required and must be on PATH" in capsys.readouterr().err


@needs_ffmpeg
def test_low_match_warns_and_still_writes(clip, tmp_path, monkeypatch, capsys):
    wrong = tmp_path / "wrong.txt"
    wrong.write_text("Subscribe for more cooking videos every single week", encoding="utf-8")
    monkeypatch.setattr(
        "captions.recognize.recognize",
        lambda *a: [Word(w, 0.1 + 0.2 * i, 0.25 + 0.2 * i) for i, w in enumerate("the quick brown fox".split())],
    )
    assert cli.main([str(clip), str(wrong)]) == 0
    captured = capsys.readouterr()
    assert "warning: only" in captured.err
    assert (clip.parent / "clip.captioned.mp4").is_file()


@needs_ffmpeg
def test_non_vertical_video_warns(tmp_path, script, fake_recognizer, capsys):
    wide = make_clip(tmp_path / "wide.mp4", size="640x360")
    assert cli.main([str(wide), str(script)]) == 0
    assert "not 9:16" in capsys.readouterr().err
