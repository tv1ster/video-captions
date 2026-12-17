import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from num2words import num2words

MIN_WORD = 0.05

_APOSTROPHES = re.compile(r"['\u2019\u2018`]")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3})")
_ORDINAL = re.compile(r"(\d+)(st|nd|rd|th)\b")
_NUMBER = re.compile(r"\d+")
_SENTENCE_END = re.compile(r"[.!?\u2026][" + re.escape("'\"\u2019\u201d)]") + r"]*$")


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class Alignment:
    words: list[Word]
    matched: int

    @property
    def match_rate(self) -> float:
        return self.matched / len(self.words) if self.words else 0.0


def normalize(text: str) -> str:
    """Lowercase letters only, with digits spelled out: "10" -> "ten", "we're" -> "were"."""
    text = _APOSTROPHES.sub("", text.casefold())
    text = _THOUSANDS.sub("", text)
    text = _ORDINAL.sub(lambda m: " " + num2words(int(m[1]), to="ordinal") + " ", text)
    text = _NUMBER.sub(lambda m: " " + num2words(int(m[0])) + " ", text)
    return "".join(c for c in text if c.isalpha())


def ends_sentence(token: str) -> bool:
    return bool(_SENTENCE_END.search(token))


def tokenize(script: str) -> list[str]:
    """Whitespace-separated words; punctuation-only tokens attach to the previous word."""
    tokens: list[str] = []
    pending = ""
    for raw in script.split():
        if not normalize(raw):
            if tokens:
                tokens[-1] += " " + raw
            else:
                pending += raw + " "
        else:
            tokens.append(pending + raw)
            pending = ""
    return tokens


def align(tokens: list[str], recognized: list[Word], duration: float) -> Alignment:
    """Time every script token from recognized words, keeping the script's text."""
    norms = [normalize(t) for t in tokens]
    script_chars = "".join(norms)
    owner = [i for i, n in enumerate(norms) for _ in n]

    heard: list[str] = []
    times: list[tuple[float, float]] = []
    for w in recognized:
        n = normalize(w.text)
        step = (w.end - w.start) / len(n) if n else 0.0
        heard.append(n)
        times.extend((w.start + k * step, w.start + (k + 1) * step) for k in range(len(n)))
    heard_chars = "".join(heard)

    hits = [0] * len(tokens)
    spans: list[list[float] | None] = [None] * len(tokens)
    matcher = SequenceMatcher(None, script_chars, heard_chars, autojunk=False)
    for a, b, size in matcher.get_matching_blocks():
        for k in range(size):
            i = owner[a + k]
            s, e = times[b + k]
            hits[i] += 1
            span = spans[i]
            if span is None:
                spans[i] = [s, e]
            else:
                span[1] = e

    matched = [2 * hits[i] >= len(norms[i]) > 0 for i in range(len(tokens))]
    if recognized:
        lo, hi = recognized[0].start, recognized[-1].end
    else:
        lo, hi = 0.0, duration
    timed = _interpolate(norms, [spans[i] if matched[i] else None for i in range(len(tokens))], lo, hi)
    timed = _enforce_order(timed, duration)
    words = [Word(t, s, e) for t, (s, e) in zip(tokens, timed)]
    return Alignment(words, sum(matched))


def _interpolate(norms: list[str], spans: list, lo: float, hi: float) -> list[list[float]]:
    """Fill unmatched runs between matched neighbours, proportional to character length."""
    out = [list(s) if s else None for s in spans]
    n = len(out)
    i = 0
    while i < n:
        if out[i] is not None:
            i += 1
            continue
        j = i
        while j < n and out[j] is None:
            j += 1
        left = out[i - 1][1] if i > 0 else lo
        right = out[j][0] if j < n else hi
        weights = [max(len(norms[k]), 1) for k in range(i, j)]
        total = sum(weights)
        t = left
        for k, w in zip(range(i, j), weights):
            nxt = t + (right - left) * w / total
            out[k] = [t, nxt]
            t = nxt
        i = j
    return out


def _enforce_order(spans: list[list[float]], duration: float) -> list[tuple[float, float]]:
    """No overlaps, end > start, words at least MIN_WORD long when the audio allows it."""
    n = len(spans)
    if not n:
        return []
    min_len = min(MIN_WORD, duration / n)
    prev_end = 0.0
    for span in spans:
        span[0] = max(span[0], prev_end)
        span[1] = max(span[1], span[0] + min_len)
        prev_end = span[1]
    next_start = duration
    for span in reversed(spans):
        span[1] = min(span[1], next_start)
        span[0] = max(0.0, min(span[0], span[1] - min_len))
        next_start = span[0]
    return [(s, e) for s, e in spans]
