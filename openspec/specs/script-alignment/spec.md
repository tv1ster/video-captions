# script-alignment Specification

## Purpose

Produces start and end times for every word of the user's script by aligning it to speech recognized in the video's audio, so captions show the script's exact text in sync with the speaker.

## Requirements

### Requirement: Script text is the source of caption wording
The system SHALL use the words of the user's script, with their original spelling, capitalization, and attached punctuation, as the caption text. Recognized speech SHALL only supply timing and SHALL never replace script words.

#### Scenario: Recognition misspells a brand name
- **WHEN** the script contains "CapCut" and recognition hears "cap cut"
- **THEN** the timed output contains the single word "CapCut" spanning the time of both recognized words

#### Scenario: Punctuation preserved
- **WHEN** the script contains "Wait, really?"
- **THEN** the timed output words are "Wait," and "really?"

### Requirement: Every script word receives a time span
The system SHALL assign each script word a start and end time inside the audio duration. Times SHALL be non-decreasing in script order, each word's end SHALL be greater than its start, and words SHALL not overlap.

#### Scenario: Ordered, non-overlapping output
- **WHEN** alignment completes for any script and video
- **THEN** for every pair of consecutive words, the first word's end is less than or equal to the second word's start

### Requirement: Matching tolerates differences between script and speech
The system SHALL match script words to recognized words ignoring case and punctuation, and SHALL tolerate merged or split words, contractions, and number formatting differences (for example "going to" vs "gonna", "10" vs "ten").

#### Scenario: Contraction spoken differently
- **WHEN** the script says "we are" and recognition hears "we're"
- **THEN** both script words are timed within the span of the recognized word "we're"

#### Scenario: Number written as digits
- **WHEN** the script says "10 tips" and recognition hears "ten tips"
- **THEN** "10" is timed to the recognized word "ten"

### Requirement: Unmatched script words get interpolated timing
When a script word has no matching recognized word (skipped, mumbled, or misrecognized), the system SHALL time it by distributing the gap between its nearest matched neighbors across the unmatched words in proportion to their character length.

#### Scenario: Speaker skips a word
- **WHEN** the script is "this is really cool", "really" is not recognized, "is" ends at 1.0 s and "cool" starts at 1.4 s
- **THEN** "really" is timed between 1.0 s and 1.4 s

#### Scenario: Unmatched words at the start
- **WHEN** the first script words have no match before the first matched word
- **THEN** they are timed in the span between the first recognized speech and the first matched word

### Requirement: Extra spoken words do not appear in captions
Recognized words that have no counterpart in the script SHALL be ignored and SHALL NOT produce caption text.

#### Scenario: Speaker adds a filler word
- **WHEN** recognition hears "so um today" and the script is "So today"
- **THEN** the timed output contains only "So" and "today"

### Requirement: Poor alignment is reported
The system SHALL report the share of script words that matched recognized speech. When fewer than half of the script words match, the system SHALL warn that the script may not belong to this video and still produce output.

#### Scenario: Wrong script supplied
- **WHEN** a script for a different video is supplied and only 20% of its words match
- **THEN** a warning stating the match rate is shown and an output video is still written
