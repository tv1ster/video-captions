import re

from captions.align import Word
from captions.chunk import Chunk
from captions.style import Style
from captions.subs import ass_time, build_ass, font_name, play_res

DIALOGUE = re.compile(r"Dialogue: 0,([^,]+),([^,]+),Caption,,0,0,0,,(.*)")


def events(ass):
    return [m.groups() for m in DIALOGUE.finditer(ass)]


def chunk(*words, lines=None, end):
    ws = [Word(*w) for w in words]
    return Chunk(ws, lines or [len(ws)], ws[0].start, end)


TODAY = chunk(("today", 1.0, 1.4), ("we're", 1.5, 1.8), ("going", 1.9, 2.3), end=2.8)


def test_play_res_keeps_height_and_aspect():
    assert play_res(1080, 1920) == (1080, 1920)
    assert play_res(720, 1280) == (1080, 1920)
    assert play_res(1920, 1080) == (3413, 1920)


def test_header_and_style_line():
    ass = build_ass([TODAY], Style(), 1080)
    assert "PlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2" in ass
    assert "Style: Caption,Montserrat ExtraBold,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000," in ass
    assert ",1,7,3,5,0,0,0,1" in ass


def test_one_event_per_word_back_to_back():
    times = [(s, e) for s, e, _ in events(build_ass([TODAY], Style(), 1080))]
    assert times == [("0:00:01.00", "0:00:01.50"), ("0:00:01.50", "0:00:01.90"), ("0:00:01.90", "0:00:02.80")]


def test_active_word_override_placement():
    texts = [t for _, _, t in events(build_ass([TODAY], Style(), 1080))]
    hl = r"{\c&H00E0FF&\fscx100\fscy100\t(0,80,\fscx112\fscy112)}"
    pos = r"{\an5\pos(540,1344)}"
    assert texts[1] == pos + "today " + hl + r"we're{\r} going"
    assert texts[0] == pos + hl + r"today{\r} we're going"
    assert texts[2].endswith(hl + r"going{\r}")


def test_explicit_line_break_and_case_transform():
    two = chunk(("one", 0.0, 0.2), ("two", 0.2, 0.4), ("three", 0.4, 0.6), lines=[1, 2], end=1.0)
    (_, _, text), *_ = events(build_ass([two], Style(case="upper", highlight_scale=100), 1080))
    assert text.endswith(r"{\c&H00E0FF&}ONE{\r}\NTWO THREE")


def test_braces_and_backslashes_cannot_inject_tags():
    odd = chunk(("{\\b1}hi", 0.0, 0.5), end=1.0)
    (_, _, text), = events(build_ass([odd], Style(), 1080))
    assert "{\\b1}" not in text


def test_ass_time_rounds_to_centiseconds():
    assert ass_time(0) == "0:00:00.00"
    assert ass_time(61.236) == "0:01:01.24"
    assert ass_time(3725.5) == "1:02:05.50"


def test_bundled_font_name():
    assert font_name(Style().font_path()) == "Montserrat ExtraBold"
