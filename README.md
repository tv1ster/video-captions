# video-captions

Burns word-synced captions into a finished 9:16 video using the script you already have. Speech recognition runs locally and only supplies timing, so the captions show your script's exact spelling. The word being spoken is highlighted.

## Quickstart

Put the video and its script in `temp/` (ignored by git), then from the repository root:

```powershell
.venv\Scripts\activate
captions temp\video.mp4 temp\script.txt
```

This writes `temp\video.captioned.mp4`; the input video is never changed. Add `--force` to re-run over an existing output. The script must be plain text: Markdown markers such as `**bold**` would show up in the captions.

With a custom look, here the green, uppercase example in `examples\style.toml`:

```powershell
captions temp\video.mp4 temp\script.txt --style examples\style.toml -o temp\video.styled.mp4
```

## Setup

Requirements:

- Python 3.11 or newer
- `ffmpeg` and `ffprobe` on `PATH`, built with subtitle (`libass`) support. On Windows, `winget install Gyan.FFmpeg` installs a full build.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e .
```

To run the tests, install the dev extra instead: `pip install -e .[dev]`, then run `pytest`.

On first use, `captions` downloads the speech recognition model (`medium.en`, about 1.5 GB) into the Hugging Face cache. Later runs reuse the cached model and work offline. Recognition runs on the CPU unless a CUDA GPU with its runtime libraries is available.

## Usage

```powershell
captions clip.mp4 script.txt
```

This writes `clip.captioned.mp4` next to `clip.mp4`. The script is a UTF-8 text file with the words that are spoken. Line breaks don't matter.

```powershell
captions clip.mp4 script.txt -o out\final.mp4   # choose the output path
captions clip.mp4 script.txt --force            # overwrite an existing output
captions clip.mp4 script.txt --model small.en   # faster, slightly less accurate recognition
captions clip.mp4 script.txt --style style.toml # custom look
```

When the run finishes, `captions` prints the output path and the match rate: the share of script words that were found in the speech. Words that weren't found still get captions, timed between their neighbors. A match rate under 50% usually means the script doesn't belong to the video.

## Style file

Every key is optional; missing keys keep their defaults. Sizes are in pixels of a 1920-pixel-high frame, so captions look the same at any resolution.

```toml
# font = "fonts/MyFont-Bold.ttf"  # .ttf or .otf, relative to this file; default: bundled Montserrat ExtraBold
font_size = 92                  # 10-400
base_color = "#FFFFFF"          # color of the other words
highlight_color = "#FFE000"     # color of the spoken word
highlight_scale = 100           # spoken word size in percent, 100-200; above 100 adds a pop that can overlap neighbors
outline_width = 7.0             # black outline, 0-30
word_spacing = 10.0             # extra space between words, 0-100
case = "original"               # original, upper or lower
position = 0.70                 # vertical center of the captions, as a fraction of frame height from the top
max_words = 4                   # most words shown at once, 1-10
safe_width = 0.70               # widest a line may get, as a fraction of frame width; longer chunks wrap to two lines
```

An unknown key or invalid value stops the run before any processing, with an error naming the key.

## Fixing captions by hand

Keep the generated subtitle file, edit it, and burn it again without re-running recognition:

```powershell
captions clip.mp4 script.txt --keep-subs
# edit captions-edit\clip.captioned.ass in a text editor or a subtitle editor such as Aegisub
captions clip.mp4 --subs captions-edit\clip.captioned.ass --force
```

The subtitle file goes into a `captions-edit` folder because video players automatically show a subtitle file that sits next to a video with a matching name, which would draw the captions a second time on top of the burned-in ones.

Every word is placed on its own, so a word appears on up to three lines of the file: before, while, and after it is spoken (the highlighted one is on layer 1). A spelling fix has to be made on each of them. Positions are computed for the original text, so a fix that changes a word's length can leave uneven spacing; for anything bigger, correct the script and re-run. Pass the same `--style` when re-rendering with a custom font.
