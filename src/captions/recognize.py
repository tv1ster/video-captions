import os
from collections.abc import Callable
from pathlib import Path

from . import CaptionError
from .align import Word

DEFAULT_MODEL = "medium.en"
PROMPT_WORDS = 150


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

    prompt = " ".join(script.split()[:PROMPT_WORDS])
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
