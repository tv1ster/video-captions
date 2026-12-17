import pytest

from captions.align import Word
from captions.chunk import LINGER, TextMeasure, chunk_words, fit_lines
from captions.style import Style

WIDE = 10_000.0


def char_measure(text):
    return 10.0 * len(text)


def timed(text, start=0.0, length=0.3, gap=0.05):
    out, t = [], start
    for w in text.split():
        out.append(Word(w, t, t + length))
        t += length + gap
    return out


def texts(chunks):
    return [" ".join(w.text for w in c.words) for c in chunks]


# --- 5.1 grouping and fitting ---


def test_sentence_boundary_ends_a_chunk():
    chunks = chunk_words(timed("That's it. Now watch this"), Style(), char_measure, WIDE, 10.0)
    assert texts(chunks) == ["That's it.", "Now watch this"]


def test_long_run_is_split_into_at_most_max_words():
    words = timed("one two three four five six seven eight nine")
    chunks = chunk_words(words, Style(), char_measure, WIDE, 10.0)
    assert all(len(c.words) <= 4 for c in chunks)
    assert [w for c in chunks for w in c.words] == words
    assert texts(chunks) == ["one two three", "four five six", "seven eight nine"]


def test_comma_is_preferred_break():
    chunks = chunk_words(timed("Wait, I think this works"), Style(), char_measure, WIDE, 10.0)
    assert texts(chunks)[0] == "Wait,"


def test_pause_is_preferred_break():
    words = timed("so here is") + timed("the thing now", start=2.0)
    chunks = chunk_words(words, Style(), char_measure, WIDE, 10.0)
    assert texts(chunks) == ["so here is", "the thing now"]


def test_max_words_from_style():
    chunks = chunk_words(timed("a b c d e f"), Style(max_words=2), char_measure, WIDE, 10.0)
    assert all(len(c.words) <= 2 for c in chunks)


def test_long_words_are_split_to_fit_two_lines():
    style = Style()
    measure = TextMeasure(style)
    max_width = 0.85 * 1080
    words = timed("Internationalization responsibilities extraordinarily uncharacteristically")
    assert fit_lines([w.text for w in words], measure, style, max_width) is None
    chunks = chunk_words(words, style, measure, max_width, 10.0)
    assert len(chunks) > 1
    for c in chunks:
        assert c.lines == fit_lines([w.text for w in c.words], measure, style, max_width)
        assert len(c.lines) <= 2


def test_two_lines_used_before_splitting():
    style = Style(outline_width=0, word_spacing=0)
    # "aaaa bbbb cccc" is 140 wide; fits only as two lines in 100
    assert fit_lines(["aaaa", "bbbb", "cccc"], char_measure, style, 100) == [1, 2]
    assert fit_lines(["aaaa", "bbbb", "cccc"], char_measure, style, 200) == [3]


def test_fit_accounts_for_highlight_scale_word_spacing_and_outline():
    plain = Style(outline_width=0, word_spacing=0)
    assert fit_lines(["aaaaa", "bbbbb"], char_measure, plain, 110) == [2]
    for wider in (Style(outline_width=0, word_spacing=0, highlight_scale=120), Style(outline_width=0, word_spacing=10), Style(word_spacing=0)):
        assert fit_lines(["aaaaa", "bbbbb"], char_measure, wider, 110) == [1, 1]


def test_uppercase_changes_measured_width():
    lower = TextMeasure(Style())
    upper = TextMeasure(Style(case="upper"))
    assert upper("caption") > lower("caption")


# --- 5.2 visibility ---


def test_pause_between_sentences_hides_chunk():
    words = [Word("Done.", 2.5, 3.0), Word("Next", 5.0, 5.3), Word("one.", 5.3, 5.6)]
    first, second = chunk_words(words, Style(), char_measure, WIDE, 10.0)
    assert (first.start, first.end) == (2.5, 3.0 + LINGER)
    assert second.start == 5.0


def test_chunk_stays_until_next_chunk_when_close():
    words = [Word("Hi.", 0.0, 0.4), Word("There.", 0.6, 1.0)]
    first, second = chunk_words(words, Style(), char_measure, WIDE, 10.0)
    assert first.end == 0.6
    assert second.end == pytest.approx(1.0 + LINGER)


def test_last_chunk_ends_within_duration():
    (only,) = chunk_words([Word("Bye.", 0.0, 1.8)], Style(), char_measure, WIDE, 2.0)
    assert only.end == 2.0


def test_chunks_never_overlap():
    words = timed("a b c, d e f g. h i j k l m n o p", gap=0.2)
    chunks = chunk_words(words, Style(), char_measure, WIDE, 100.0)
    for a, b in zip(chunks, chunks[1:]):
        assert a.end <= b.start
        assert a.start < a.end
