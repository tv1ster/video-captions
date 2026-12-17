import re

import pytest

from captions.align import Word
from captions.chunk import Chunk
from captions.style import Style
from captions.subs import ass_time, build_ass, font_name, play_res

DIALOGUE = re.compile(r"Dialogue: (\d),([^,]+),([^,]+),Caption,,0,0,0,,\{\\an5\\pos\(([\d.]+),([\d.]+)\)([^}]*)\}(.*)")
HL = r"\c&H00E0FF&"


def seconds(t):
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def events(ass):
    return [
        {"layer": int(m[1]), "start": seconds(m[2]), "end": seconds(m[3]),
         "pos": (float(m[4]), float(m[5])), "tags": m[6], "text": m[7]}
        for m in DIALOGUE.finditer(ass)
    ]  # fmt: skip


def visible(evs, t):
    return [e for e in evs if e["start"] <= t < e["end"]]


def char_measure(text):
    return 10.0 * len(text)


def chunk(*words, lines=None, end):
    ws = [Word(*w) for w in words]
    return Chunk(ws, lines or [len(ws)], ws[0].start, end)


TODAY = chunk(("today", 1.0, 1.4), ("we're", 1.5, 1.8), ("going", 1.9, 2.3), end=2.8)


def test_play_res_keeps_height_and_aspect():
    assert play_res(1080, 1920) == (1080, 1920)
    assert play_res(720, 1280) == (1080, 1920)
    assert play_res(1920, 1080) == (3413, 1920)


def test_header_and_style_line():
    ass = build_ass([TODAY], Style(), 1080, char_measure)
    assert "PlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2" in ass
    assert "Style: Caption,Montserrat ExtraBold,110,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000," in ass
    assert ",1,7,3,5,0,0,0,1" in ass


@pytest.mark.parametrize("t, active", [(1.2, "today"), (1.45, "today"), (1.6, "we're"), (1.85, "we're"), (2.5, "going")])
def test_every_word_drawn_once_with_one_highlight(t, active):
    shown = visible(events(build_ass([TODAY], Style(), 1080, char_measure)), t)
    assert sorted(e["text"] for e in shown) == ["going", "today", "we're"]
    (top,) = [e for e in shown if e["layer"] == 1]
    assert top["text"] == active
    assert top["tags"] == HL
    assert all(e["tags"] == "" for e in shown if e["layer"] == 0)


def test_highlight_never_moves_any_word():
    evs = events(build_ass([TODAY], Style(), 1080, char_measure))
    positions = {}
    for e in evs:
        positions.setdefault(e["text"], set()).add(e["pos"])
    # three 50-wide words with 10 (space) + 10 (word_spacing) between them: 190 wide, centred on x=540
    assert positions == {"today": {(470.0, 1440.0)}, "we're": {(540.0, 1440.0)}, "going": {(610.0, 1440.0)}}


def test_scale_pop_only_when_configured():
    evs = events(build_ass([TODAY], Style(highlight_scale=112), 1080, char_measure))
    assert {e["tags"] for e in evs if e["layer"] == 1} == {HL + r"\fscx100\fscy100\t(0,80,\fscx112\fscy112)"}


def test_highlight_follows_word_starts_and_chunk_end():
    tops = [(e["start"], e["end"], e["text"]) for e in events(build_ass([TODAY], Style(), 1080, char_measure)) if e["layer"] == 1]
    assert tops == [(1.0, 1.5, "today"), (1.5, 1.9, "we're"), (1.9, 2.8, "going")]


def test_nothing_visible_outside_chunk():
    evs = events(build_ass([TODAY], Style(), 1080, char_measure))
    assert visible(evs, 0.99) == [] and visible(evs, 2.8) == []


def test_two_lines_and_case_transform():
    two = chunk(("one", 0.0, 0.2), ("two", 0.2, 0.4), ("three", 0.4, 0.6), lines=[1, 2], end=1.0)
    evs = events(build_ass([two], Style(case="upper"), 1080, char_measure))
    pos = {e["text"]: e["pos"] for e in evs}
    assert pos == {"ONE": (540.0, 1385.0), "TWO": (505.0, 1495.0), "THREE": (565.0, 1495.0)}


def test_braces_and_backslashes_cannot_inject_tags():
    odd = chunk(("{\\b1}hi", 0.0, 0.5), end=1.0)
    assert "{\\b1}" not in build_ass([odd], Style(), 1080, char_measure)


def test_ass_time_rounds_to_centiseconds():
    assert ass_time(0) == "0:00:00.00"
    assert ass_time(61.236) == "0:01:01.24"
    assert ass_time(3725.5) == "1:02:05.50"


def test_bundled_font_name():
    assert font_name(Style().font_path()) == "Montserrat ExtraBold"
