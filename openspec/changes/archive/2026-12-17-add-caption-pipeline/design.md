# Design

## Context

The repository is empty. The target machine is Windows with Python 3.13 and `ffmpeg` 9 (full build, `ass` filter available) on `PATH`; `uv` is not installed. Videos are English, 9:16, already edited. See proposal.md for motivation and specs/ for behavior.

## Goals / Non-Goals

**Goals:**
- One pure-Python package with a `captions` console command, installable with `pip install -e .` into a venv.
- Alignment and chunking as pure functions over plain data, unit-testable without audio or video.
- Deterministic layout: the font used to measure line widths is the same font libass draws with.

**Non-Goals:**
- Languages other than English, GPU-specific tuning, batch mode, preview UI, multiple caption styles, animated emoji or per-word colors beyond the single highlight.

## Pipeline

```
 video.mp4 ----+--> ffprobe: size, fps, has audio, duration
               |
               +--> faster-whisper (medium.en, word_timestamps, vad_filter,
               |     initial_prompt = start of script)
               |          |
               |          v
               |   recognized words [{text, start, end}]
               |          |
 script.txt ---+--> align(script words, recognized words)
                          |
                          v
                   timed script words + match rate
                          |
                          v
                   chunk(words, style, measure)   -- Pillow measures with bundled font
                          |
                          v
                   write .ass (PlayRes from video aspect, per-word positions)
                          |
                          v
 video.mp4 ------> ffmpeg -vf ass=subs.ass:fontsdir=fonts  -c:a copy --> out.mp4
```

Package layout:

```
pyproject.toml
src/captions/
  cli.py          argument parsing, stage reporting, error -> exit code
  style.py        Style dataclass, defaults, TOML loading and validation
  probe.py        ffprobe wrapper (dimensions, fps, audio presence, duration)
  recognize.py    faster-whisper call, returns recognized words
  align.py        script tokenization, normalization, alignment, interpolation
  chunk.py        grouping words into chunks, fitting into two lines
  subs.py         ASS document generation
  render.py       ffmpeg burn-in
  fonts/          bundled font + its OFL license
tests/
```

## Decisions

### Recognition: faster-whisper `medium.en`, decoding the video directly
`faster-whisper` decodes any container through its bundled PyAV, so no separate audio-extraction step or temp WAV is needed. Settings: `language="en"`, `word_timestamps=True`, `vad_filter=True` (cuts silence and stops hallucinated words in pauses), `device="auto"`, and `compute_type="int8"` on CPU. A glossary of the script's distinctive terms (capitalized runs that are not just a sentence's first word, mixed-case words like "CapCut", letter-digit words like "PS5") is passed as `initial_prompt` so recognition leans toward the script's names and spellings. The script text itself is never the prompt: a prompt containing the spoken text makes Whisper treat it as already transcribed and skip it (measured on a real clip: 9 of 64 words heard, 14% match, versus 95% with a glossary or no prompt).
- Alternatives: `whisper-1` / Groq API (needs network and a key; rejected per discussion); WhisperX (true forced alignment, but adds torch and a wav2vec2 model, which is heavy on Windows, and character-level matching against the script gives most of the benefit).

### Alignment: character-level diff between normalized script and recognized text
1. Tokenize the script on whitespace; each token keeps its display text (with punctuation).
2. Normalize each script token and each recognized word: lowercase, digits converted to words (`num2words`), punctuation and apostrophes removed. "10" becomes "ten", "we're" becomes "were", "CapCut" becomes "capcut".
3. Concatenate each side into a character string, remembering which token each character came from. Recognized characters get times by linear interpolation inside their word's span.
4. Run `difflib.SequenceMatcher(autojunk=False)` over the two character strings.
5. A script token is **matched** when at least half of its characters fall in matching blocks; its span is the earliest to latest time of its matched characters.
6. Unmatched runs of script tokens are interpolated between the neighboring matched tokens, in proportion to character length. Leading and trailing runs use the first or last recognized speech boundary.
7. A final pass enforces ordering: no overlaps, end greater than start, with a minimum word duration of 50 ms taken from the neighbor gap.

Working on characters rather than words handles merges and splits ("cap cut" vs "CapCut"), partial contractions, and misspelled recognition without a hand-written rule table. Contractions that change letters ("gonna" vs "going to") still match partially, and interpolation covers the rest.
- Alternatives: word-level `SequenceMatcher` (fails on merges and splits); Needleman-Wunsch in pure Python (O(n*m), too slow for 3-minute scripts); an LLM pass (non-deterministic, needs network).

### Layout: fixed PlayRes derived from the video, bundled font measured with Pillow
- ASS `PlayResY = 1920` and `PlayResX = round(1920 * width / height)`. libass scales uniformly to the real frame, so 720x1280 and 1080x1920 look identical, and a non-9:16 frame keeps undistorted text.
- The default font is bundled (Montserrat ExtraBold, SIL Open Font License) and passed to libass through `fontsdir`, so output doesn't depend on installed system fonts. The same file is loaded with Pillow `ImageFont` to measure word widths, including the highlight scale for the widest case, when deciding chunk breaks. A custom font in the style file is a path to a `.ttf` or `.otf`, handled the same way.
- Alternative: let libass wrap and guess widths from an average character width. Rejected because it can't guarantee the two-line rule.

### Highlight: every word placed on its own, highlight on a layer above
Each word of a chunk is its own `Dialogue` event with `\an5\pos(x,y)` at the word's center, computed from the Pillow measurement: lines are centered on the caption position, one font size apart, and each word's x comes from the measured widths of the words before it plus one space and the style's extra `word_spacing` per gap (the same layout the chunker uses to fit lines). Word *i* is active from its start to word *i+1*'s start (the last one to the chunk's end). While active it is drawn on layer 1 at the same center with `\c&H<highlight>&` and, only when the style's highlight scale is above the default 100%, a short `\t(0,80,...)` from 100% to that scale for a pop; outside that span it is drawn on layer 0 in the base style. Scaling happens around the word's own center, so no other word moves. Chunk visibility rules are unchanged, so only one chunk is ever visible.
- Alternative: one event per word containing the whole chunk line with the active word scaled inline. Rejected after real-clip testing: libass re-lays out the line when one word grows, so every other word jumps sideways at each highlight change.
- Alternative: ASS karaoke tags (`\k`) can only sweep color, not scale, and give less control.

### Burn-in: ffmpeg run in a temp working directory
ffmpeg filter arguments treat `:` and `\` specially, and Windows paths contain both. The ASS file and a copy of the font directory are written to a temp directory, ffmpeg runs with that directory as its working directory, and the filter uses relative names (`ass=subs.ass:fontsdir=fonts`). Inputs and outputs are passed as absolute paths, which ffmpeg accepts as normal arguments. Encoding: `libx264 -crf 18 -preset medium`, input `pix_fmt` and frame rate kept, `-c:a copy`, `-movflags +faststart`.

### Style file: TOML via stdlib `tomllib`, validated into a frozen dataclass
Keys map one to one onto `Style` fields. Colors are written as `#RRGGBB` in TOML and converted to ASS `&HBBGGRR&` internally. Unknown keys and out-of-range values raise before any heavy work starts.

### Packaging
`pyproject.toml` with the setuptools backend, `src/` layout, a `captions = "captions.cli:main"` console script, and font files included as package data. Runtime dependencies: `faster-whisper`, `num2words`, `pillow`. Dev dependency: `pytest`. The README documents venv creation, `pip install -e .[dev]`, and the `ffmpeg` requirement.

## Risks / Trade-offs

- [A scaled active word grows into the space around it and overlapped neighbors on a real clip] → The default highlight is color only (scale 100%). A style file can still set a scale; width measurement then reserves the scaled width so lines never overflow the safe area, and `word_spacing` can be raised to keep the grown word clear of its neighbors.
- [Word positions are computed for the generated text, so a hand edit in the kept subtitle file that changes a word's length can leave uneven spacing] → For more than a small fix, correct the script and re-run.
- [Whisper timestamps can be early or late by tens of milliseconds, and VAD can clip word edges] → Acceptable for chunk-level display. The highlight stays on the last spoken word between words, so small errors don't cause flicker.
- [CPU recognition with `medium.en` is slow on long videos] → Short-form clips are usually under 90 s. Model size is a `--model` option for speed when needed.
- [First run downloads about 1.5 GB] → The CLI prints a message before the download; the Hugging Face cache handles reuse.
- [Re-encoding the video loses some quality] → Burned-in captions require re-encoding; CRF 18 is visually lossless for typical uploads.
- [The glossary prompt can bias recognition toward script terms that weren't actually spoken] → It holds only names and odd spellings, never running text, so it cannot make Whisper skip speech; a wrong bias only affects timing confidence, never the displayed text, and interpolation bounds the error to the neighbor gap.
