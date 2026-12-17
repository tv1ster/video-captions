import random

import pytest

from captions.align import MIN_WORD, Word, align, normalize, tokenize


def heard(*items):
    """Recognized words from (text, start, end) triples."""
    return [Word(t, s, e) for t, s, e in items]


def sequential(words, start=0.0, length=0.3, gap=0.05):
    out, t = [], start
    for w in words:
        out.append(Word(w, t, t + length))
        t += length + gap
    return out


def by_text(alignment):
    return {w.text: (w.start, w.end) for w in alignment.words}


# --- 3.1 tokenization and normalization ---


@pytest.mark.parametrize(
    "raw, norm",
    [
        ("CapCut", "capcut"),
        ("we're", "were"),
        ("We\u2019re", "were"),
        ("10", "ten"),
        ("1,000", "onethousand"),
        ("21st", "twentyfirst"),
        ("really?", "really"),
        ("—", ""),
        ("...", ""),
        (" Hello,", "hello"),
    ],
)
def test_normalize(raw, norm):
    assert normalize(raw) == norm


def test_tokenize_keeps_display_text_and_ignores_line_breaks():
    assert tokenize("Wait, really?\n\nYes  it\nis.") == ["Wait,", "really?", "Yes", "it", "is."]


def test_tokenize_attaches_punctuation_only_tokens():
    assert tokenize("wait — really ...") == ["wait —", "really ..."]
    assert tokenize("\u201c hello") == ["\u201c hello"]


# --- 3.2 character-level matching ---


def test_exact_match():
    rec = sequential(["hello", "there", "friend"])
    result = align(tokenize("Hello there, friend!"), rec, 5.0)
    assert [w.text for w in result.words] == ["Hello", "there,", "friend!"]
    assert result.match_rate == 1.0
    for w, r in zip(result.words, rec):
        assert w.start == pytest.approx(r.start)
        assert w.end == pytest.approx(r.end)


def test_merged_brand_name_spans_both_recognized_words():
    rec = heard(("try", 0.0, 0.3), ("cap", 0.4, 0.6), ("cut", 0.6, 0.9), ("now", 1.0, 1.2))
    result = align(tokenize("Try CapCut now"), rec, 5.0)
    assert [w.text for w in result.words] == ["Try", "CapCut", "now"]
    assert by_text(result)["CapCut"] == pytest.approx((0.4, 0.9))
    assert result.match_rate == 1.0


def test_split_contraction_timed_inside_recognized_word():
    rec = heard(("so", 0.0, 0.3), ("we're", 0.5, 1.0), ("here", 1.1, 1.4))
    result = align(tokenize("so we are here"), rec, 5.0)
    times = by_text(result)
    for word in ("we", "are"):
        start, end = times[word]
        assert 0.5 <= start < end <= 1.0
    assert result.match_rate == 1.0


def test_digits_match_spoken_number():
    rec = heard(("ten", 0.2, 0.5), ("tips", 0.6, 1.0))
    result = align(tokenize("10 tips"), rec, 5.0)
    assert by_text(result)["10"] == pytest.approx((0.2, 0.5))
    assert result.match_rate == 1.0


def test_extra_filler_words_are_ignored():
    rec = heard(("so", 0.0, 0.2), ("um", 0.3, 0.6), ("today", 0.8, 1.2))
    result = align(tokenize("So today"), rec, 5.0)
    assert [w.text for w in result.words] == ["So", "today"]
    assert by_text(result)["today"] == pytest.approx((0.8, 1.2))


def test_wrong_script_has_low_match_rate():
    rec = sequential("the quick brown fox jumps over the lazy dog".split())
    result = align(tokenize("Subscribe for more cooking videos every week"), rec, 10.0)
    assert result.match_rate < 0.5
    assert len(result.words) == 7


# --- 3.3 interpolation and ordering ---


def test_skipped_word_is_interpolated_between_neighbours():
    rec = heard(("this", 0.2, 0.5), ("is", 0.6, 1.0), ("cool", 1.4, 1.8))
    result = align(tokenize("this is really cool"), rec, 5.0)
    start, end = by_text(result)["really"]
    assert 1.0 <= start < end <= 1.4
    assert result.matched == 3


def test_leading_unmatched_words_fill_from_first_speech():
    rec = heard(("uh", 0.2, 0.4), ("welcome", 1.0, 1.4), ("back", 1.5, 1.8))
    result = align(tokenize("Hey there welcome back"), rec, 5.0)
    times = by_text(result)
    assert 0.2 <= times["Hey"][0] < times["there"][1] <= 1.0
    assert times["welcome"] == pytest.approx((1.0, 1.4))


def test_trailing_unmatched_words_fill_to_last_speech():
    rec = heard(("see", 0.0, 0.3), ("you", 0.4, 0.6), ("mm", 0.8, 1.6))
    result = align(tokenize("see you tomorrow"), rec, 5.0)
    start, end = by_text(result)["tomorrow"]
    assert 0.6 <= start < end <= 1.6


def test_zero_length_words_get_minimum_duration():
    rec = heard(("a", 1.0, 1.0), ("b", 1.0, 1.0), ("c", 1.0, 1.0))
    result = align(["a", "b", "c"], rec, 5.0)
    for w in result.words:
        assert w.end - w.start >= MIN_WORD - 1e-9


def test_no_recognized_speech_spreads_over_duration():
    result = align(["one", "two"], [], 4.0)
    assert result.match_rate == 0.0
    assert result.words[0].start == 0.0
    assert result.words[-1].end == pytest.approx(4.0)


def assert_well_formed(words, duration):
    for a, b in zip(words, words[1:]):
        assert a.end <= b.start + 1e-9
    for w in words:
        assert 0.0 <= w.start < w.end <= duration + 1e-9


@pytest.mark.parametrize("seed", range(30))
def test_output_is_ordered_for_random_word_drops(seed):
    rng = random.Random(seed)
    vocab = "alpha bravo charlie delta echo fox golf hotel india juliet kilo lima mike".split()
    script = [rng.choice(vocab) for _ in range(rng.randint(5, 60))]
    spoken = [w for w in script if rng.random() > 0.3]
    if rng.random() < 0.5:
        spoken.insert(rng.randint(0, len(spoken)), "um")
    rec = sequential(spoken, start=rng.uniform(0, 1), length=rng.uniform(0.0, 0.4), gap=rng.uniform(0, 0.2))
    duration = (rec[-1].end if rec else 0) + 0.5
    result = align(script, rec, duration)
    assert [w.text for w in result.words] == script
    assert_well_formed(result.words, duration)
