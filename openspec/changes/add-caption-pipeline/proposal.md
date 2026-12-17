# Proposal

## Why

Auto-captions are the only paid CapCut feature in use, and the spoken text is always known in advance. A local tool that takes a finished 9:16 video plus its script and burns in highlighted, word-synced captions removes the subscription and gives captions that are spelled exactly as written.

## What Changes

- New local command-line tool that takes a video file and a script text file and produces a new video with burned-in captions.
- Word timing comes from local speech recognition of the video's audio. The script's words are aligned to the recognized words, so the captions show the script's exact text while following the speaker's timing.
- Captions use one fixed style tuned for 9:16 short-form video: short chunks of 2-4 words, at most two lines, lower third of the frame, white text with an outline, and the currently spoken word highlighted with a color change (an optional scale pop is available through the style file).
- Style values (font, size, colors, word spacing, case, vertical position, words per chunk) are configurable through an optional style file, with built-in defaults.
- The intermediate subtitle file can be kept, edited by hand, and re-rendered without re-running recognition.
- English only. No network access needed after the recognition model has been downloaded once.

## Capabilities

### New Capabilities

- `script-alignment`: Producing per-word start/end times for the user's script from the video's audio, including handling of words the speaker skips, adds, or pronounces differently from the script.
- `caption-rendering`: Turning timed script words into on-screen caption chunks with the active-word highlight style and burning them into the output video at a fixed 9:16 layout.
- `caption-cli`: The command-line interface: inputs, options, style file, output files, progress, and error reporting.

### Modified Capabilities

None.

## Impact

- New Python project in this repository (no existing code).
- New dependencies: `faster-whisper` (local speech recognition, English `medium.en` model downloaded on first run, about 1.5 GB) and an `ffmpeg` executable on `PATH` with subtitle (`libass`) support.
- Runs on CPU; a GPU is optional.
