import os
from collections.abc import Callable
from pathlib import Path

from . import CaptionError
from .align import Word, ends_sentence, tokenize

DEFAULT_MODEL = "medium.en"
GLOSSARY_TERMS = 40
_PUNCTUATION = "\"'.,!?;:()[]{}\u2018\u2019\u201c\u201d\u2026\u2014\u2013-*_"


def _bare(token: str) -> str:
    return token.strip(_PUNCTUATION)


def _capitalized(word: str) -> bool:
    return word[:1].isupper() and word != "I" and word[:2] not in ("I'", "I\u2019")


def _odd_spelling(word: str) -> bool:
    """Mixed case ("CapCut", "GPU") or letters mixed with digits ("PS5")."""
    has_digit = any(c.isdigit() for c in word)
    has_alpha = any(c.isalpha() for c in word)
    return (has_digit and has_alpha) or any(c.isupper() for c in word[1:])


def glossary(script: str) -> str:
    """Names and odd spellings from the script, for Whisper's prompt.

    Never the running text: a prompt holding the spoken words makes Whisper skip them.
    """
    tokens = tokenize(script)
    words = [_bare(t) for t in tokens]
    starts = [i == 0 or ends_sentence(tokens[i - 1]) for i in range(len(tokens))]
    mid_sentence_caps = {w for w, start in zip(words, starts) if not start and _capitalized(w)}
    terms: list[str] = []
    i = 0
    while i < len(tokens):
        word = words[i]
        if _capitalized(word):
            j = i
            while (
                j + 1 < len(tokens)
                and not ends_sentence(tokens[j])
                and not tokens[j].endswith((",", ";"))
                and _capitalized(words[j + 1])
            ):
                j += 1
            first = i
            if starts[i] and word not in mid_sentence_caps and not _odd_spelling(word):
                first = i + 1
            if first <= j:
                terms.append(" ".join(words[first : j + 1]))
            i = j + 1
        else:
            if _odd_spelling(word):
                terms.append(word)
            i += 1
    return ", ".join(list(dict.fromkeys(terms))[:GLOSSARY_TERMS])


def recognize(
    video: Path,
    model_name: str,
    script: str,
    notify: Callable[[str], None],
    progress: Callable[[float], None],
) -> list[Word]:
    """Recognize English speech in the video with word-level timestamps."""
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    from faster_whisper import WhisperModel, download_model
    from huggingface_hub.errors import LocalEntryNotFoundError

    try:
        model_dir = download_model(model_name, local_files_only=True)
    except ValueError as e:
        raise CaptionError(str(e)) from None
    except LocalEntryNotFoundError:
        notify(f"Downloading recognition model '{model_name}' (first run only; medium.en is about 1.5 GB)...")
        try:
            model_dir = download_model(model_name)
        except Exception as e:
            raise CaptionError(f"could not download model '{model_name}': {e}") from None

    import ctranslate2

    prompt = glossary(script)
    if ctranslate2.get_cuda_device_count() > 0:
        try:
            return _transcribe(WhisperModel(model_dir, device="cuda", compute_type="float16"), video, prompt, progress)
        except RuntimeError as e:
            # CUDA runtime libraries (cuBLAS, cuDNN) are often missing even when a GPU is present
            notify(f"GPU unavailable ({e}); using CPU")
    return _transcribe(WhisperModel(model_dir, device="cpu", compute_type="int8"), video, prompt, progress)


def _transcribe(model, video: Path, prompt: str, progress: Callable[[float], None]) -> list[Word]:
    segments, info = model.transcribe(
        str(video),
        language="en",
        word_timestamps=True,
        vad_filter=True,
        initial_prompt=prompt or None,
    )
    words: list[Word] = []
    for segment in segments:
        words.extend(Word(w.word.strip(), float(w.start), float(w.end)) for w in segment.words or ())
        if info.duration:
            progress(min(segment.end / info.duration, 1.0))
    return words
