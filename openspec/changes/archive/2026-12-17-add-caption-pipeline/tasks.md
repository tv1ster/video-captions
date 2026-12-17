# Tasks

## 1. Project setup

- [x] 1.1 Create `pyproject.toml` (setuptools, `src/` layout, `captions = "captions.cli:main"` script, dependencies `faster-whisper`, `num2words`, `pillow`, dev extra `pytest`, font package data) and the `src/captions/` package skeleton; verify `python -m venv .venv` + `pip install -e .[dev]` succeeds and `captions --help` runs
- [x] 1.2 Add the bundled font (Montserrat ExtraBold `.ttf` + OFL license) under `src/captions/fonts/` and a `.gitignore` for `.venv/`, caches, and media files; verify the font loads via `importlib.resources` in a one-line Python check

## 2. Style configuration

- [x] 2.1 Implement `style.py`: frozen `Style` dataclass with defaults from the caption-rendering spec, `#RRGGBB` to ASS color conversion, TOML loading with unknown-key and range validation; verify with `tests/test_style.py` covering partial override, typo key error naming the key, and invalid color

## 3. Script alignment

- [x] 3.1 Implement script tokenization and normalization (lowercase, strip punctuation and apostrophes, digits to words) in `align.py`; verify with unit tests for "CapCut", "we're", "10", and punctuation-only tokens
- [x] 3.2 Implement character-level matching with `difflib.SequenceMatcher(autojunk=False)`, the half-of-characters matched rule, and the match-rate computation; verify with unit tests for exact match, "cap cut" vs "CapCut", "we're" vs "we are", "ten" vs "10", and extra filler words being ignored
- [x] 3.3 Implement interpolation for unmatched runs (middle, leading, trailing) and the final ordering pass (no overlaps, end > start, 50 ms minimum); verify with unit tests for the skipped-word and leading-unmatched scenarios plus a property-style check that output is ordered for random word drops

## 4. Recognition and probing

- [x] 4.1 Implement `probe.py` using `ffprobe` JSON output (width, height, fps, duration, audio presence) with clear errors for missing `ffmpeg`/`ffprobe` and no audio track; verify with a test on a synthetic `lavfi` clip with and without audio
- [x] 4.2 Implement `recognize.py` wrapping faster-whisper (`language="en"`, `word_timestamps=True`, `vad_filter=True`, `initial_prompt` from the script, model name parameter, download notice); verify manually on a real clip that it returns ordered words with timestamps

## 5. Chunking and subtitle generation

- [x] 5.1 Implement `chunk.py`: max-words limit, sentence-end breaks, comma/pause (>= 0.4 s) preference, two-line fit in the safe area using Pillow measurement at highlight scale, splitting chunks that don't fit; verify with unit tests for the sentence-boundary, long-run, and long-words scenarios
- [x] 5.2 Implement chunk visibility timing (show at first word, hide at next chunk or 0.5 s after last word, never overlapping); verify with a unit test for the pause-between-sentences scenario
- [x] 5.3 Implement `subs.py`: ASS header with PlayRes from video aspect, style line, each word positioned on its own (`\an5\pos` from measured layout) with the active word on a layer above in highlight color (scale pop only when configured), case transform; verify with unit tests asserting event times, active-word placement, and that no word's position changes while the highlight moves, and a manual check that the file opens in a subtitle viewer

## 6. Rendering

- [x] 6.1 Implement `render.py`: temp working dir with `subs.ass` and `fonts/`, ffmpeg `ass=subs.ass:fontsdir=fonts`, `libx264 -crf 18`, `-c:a copy`, kept fps and pix_fmt, `+faststart`; verify with a test that burns a generated ASS onto a 2-second synthetic 720x1280 clip with audio and checks via ffprobe that duration, fps, and audio stream match

## 7. CLI

- [x] 7.1 Implement `cli.py`: positional video and script, `-o`, `--force`, `--style`, `--model`, `--keep-subs`, `--subs` (mutually exclusive with script), default output path, stage messages, final summary with output path, match rate, and elapsed time, low-match warning, non-zero exits with one-line messages; verify with tests for default output path, refusing to overwrite, style typo failing before recognition, and the `--subs` path skipping recognition (recognizer monkeypatched)
- [x] 7.2 Write `README.md` with setup (venv, `pip install -e .`, `ffmpeg` requirement), usage examples, style file example with all keys, and the `--keep-subs`/`--subs` edit workflow; verify each documented command runs as written

## 8. End-to-end check

- [x] 8.1 Caption a real 9:16 English clip with its script using defaults; verify visually that captions sit in the lower third, the highlight follows speech, script spelling is preserved, and the reported match rate is above 90%
- [x] 8.2 Re-run the same clip with a style file (green highlight, uppercase) and with `--model small.en`; verify the style changes appear and the output still syncs
