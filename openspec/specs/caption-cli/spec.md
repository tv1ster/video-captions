# caption-cli Specification

## Purpose

Defines the command-line interface for captioning a video from a script: inputs, options, style configuration, output files, and how progress and errors are reported.

## Requirements

### Requirement: Caption a video in one command
The tool SHALL accept a video path and a script text file path and write a captioned video. Without an explicit output path, the output SHALL be written next to the input as `<name>.captioned.mp4`.

#### Scenario: Default output path
- **WHEN** the user runs `captions clip.mp4 script.txt`
- **THEN** `clip.captioned.mp4` is written in the same folder as `clip.mp4`

#### Scenario: Explicit output path
- **WHEN** the user runs `captions clip.mp4 script.txt -o out/final.mp4`
- **THEN** the captioned video is written to `out/final.mp4`

### Requirement: Existing output is not overwritten silently
The tool SHALL refuse to overwrite an existing output file unless the user passes `--force`.

#### Scenario: Output exists
- **WHEN** the output file already exists and `--force` is not given
- **THEN** the tool exits with a non-zero status and an error naming the file, without modifying it

### Requirement: Script file format
The script SHALL be read as UTF-8 plain text. Line breaks and blank lines SHALL be treated as whitespace; caption chunking SHALL NOT depend on how the script is wrapped.

#### Scenario: Script wrapped across lines
- **WHEN** a sentence is split across two lines in the script file
- **THEN** the captions are the same as if the sentence were on one line

### Requirement: Optional style file
The tool SHALL accept `--style <file>` pointing to a TOML file whose keys override individual default style values (font, font size, base color, highlight color, highlight scale, outline width, word spacing, case, vertical position, maximum words per chunk, safe width). Unknown keys or invalid values SHALL cause an error naming the key before any processing starts.

#### Scenario: Partial override
- **WHEN** the style file sets only the highlight color to green
- **THEN** captions use green highlights and all other defaults

#### Scenario: Typo in a key
- **WHEN** the style file contains `higlight_color`
- **THEN** the tool exits with an error naming `higlight_color` before running recognition

### Requirement: Keep and re-render the subtitle file
With `--keep-subs`, the tool SHALL also write the generated subtitle file into a `captions-edit` folder next to the output video, so video players don't load it automatically as an extra subtitle track on top of the burned-in captions. With `--subs <file>` in place of a script, the tool SHALL burn that subtitle file into the video without running recognition, so hand edits to text or timing are respected.

#### Scenario: Kept subtitles are not picked up by players
- **WHEN** the user runs `captions clip.mp4 script.txt --keep-subs`
- **THEN** the subtitle file is written as `captions-edit/clip.captioned.ass` and no subtitle file is written next to `clip.mp4`

#### Scenario: Fix one word by hand
- **WHEN** the user edits a word in the kept subtitle file and runs `captions clip.mp4 --subs captions-edit/clip.captioned.ass --force`
- **THEN** the output video shows the edited word and recognition is not run

### Requirement: Progress and summary
The tool SHALL show which stage is running (reading the video, recognition, alignment, rendering) and, on success, print the output path, the alignment match rate, and the total time taken.

#### Scenario: Successful run
- **WHEN** a run completes
- **THEN** the last lines printed include the output path and the match rate as a percentage

### Requirement: Clear errors for missing prerequisites and inputs
The tool SHALL exit with a non-zero status and a one-line actionable message when the video or script file is missing, the video has no audio track, the script is empty, or `ffmpeg` with subtitle support is not available.

#### Scenario: ffmpeg missing
- **WHEN** `ffmpeg` is not found on `PATH`
- **THEN** the tool exits non-zero with a message saying `ffmpeg` is required and must be on `PATH`

#### Scenario: Video without audio
- **WHEN** the input video has no audio track
- **THEN** the tool exits non-zero with a message that the video has no audio to align against

### Requirement: Recognition model is fetched once and reused
The tool SHALL use the English `medium.en` recognition model by default and accept `--model <name>` to choose another model size. It SHALL download a model on first use, report that it is doing so, and reuse the cached model on later runs without network access.

#### Scenario: Smaller model for speed
- **WHEN** the user passes `--model small.en`
- **THEN** recognition uses `small.en` and the rest of the pipeline is unchanged

#### Scenario: Offline second run
- **WHEN** the model was downloaded on a previous run and the machine is offline
- **THEN** captioning completes normally
