# caption-rendering Specification

## Purpose

Turns timed script words into short on-screen caption chunks with an active-word highlight and burns them into a 9:16 video at a fixed, platform-safe position.

## Requirements

### Requirement: Words are grouped into short chunks
The system SHALL group consecutive words into chunks of between 1 and the configured maximum words (default 4). A chunk SHALL end at sentence-ending punctuation, and SHALL prefer to end at commas and at pauses between words of 0.4 s or more.

#### Scenario: Sentence boundary ends a chunk
- **WHEN** the words are "That's it. Now watch this"
- **THEN** "That's it." is one chunk and "Now watch this" starts a new chunk

#### Scenario: Long run of words is split
- **WHEN** nine words are spoken with no punctuation or pause and the maximum is 4
- **THEN** no chunk contains more than 4 words

### Requirement: Chunks fit the frame
Each chunk SHALL be displayed on at most two lines and SHALL stay within the horizontal safe area (default 70% of frame width). A chunk that would not fit SHALL be split into smaller chunks.

#### Scenario: Long words
- **WHEN** a 4-word chunk at the configured font size is wider than two lines of the safe area
- **THEN** it is split so every displayed chunk fits in two lines

### Requirement: Chunk visibility follows speech
A chunk SHALL appear at its first word's start time and remain until the next chunk appears, or until 0.5 s after its last word ends if the next chunk starts later than that. Two chunks SHALL never be visible at the same time.

#### Scenario: Pause between sentences
- **WHEN** a chunk's last word ends at 3.0 s and the next chunk starts at 5.0 s
- **THEN** the first chunk is hidden at 3.5 s and nothing is shown until 5.0 s

### Requirement: Active word is highlighted
While a chunk is visible, the word currently being spoken SHALL be drawn in the highlight color (default yellow), optionally scaled up (default 100%, so color only). All other words in the chunk SHALL use the base color (default white). Between words, the most recently spoken word SHALL stay highlighted. Highlighting a word SHALL NOT move or resize any other word of the chunk.

#### Scenario: Highlight moves word by word
- **WHEN** a chunk "today we're going" is visible and the time is inside "we're"
- **THEN** "we're" is drawn in the highlight color while "today" and "going" are drawn in the base color

#### Scenario: Highlighted word never covers a neighbor
- **WHEN** the default style is used
- **THEN** the highlighted word keeps its normal size, so it never overlaps the words next to it

#### Scenario: Neighbors stay still
- **WHEN** the highlight moves from one word of a visible chunk to the next
- **THEN** every word of the chunk stays at the same position, and only the highlighted word changes color and size

### Requirement: Fixed 9:16 layout
Captions SHALL be laid out for a 9:16 frame, horizontally centered, with their vertical center at the configured position (default 75% of frame height from the top). The layout SHALL scale with the video's resolution so it looks the same at 720x1280 and 1080x1920.

#### Scenario: Different resolutions
- **WHEN** the same script and style are rendered onto a 720x1280 video and a 1080x1920 video
- **THEN** captions occupy the same relative position and size in both outputs

#### Scenario: Non-9:16 input
- **WHEN** the input video is not 9:16
- **THEN** the system warns and still renders using the same relative layout

### Requirement: Readable default style
The default style SHALL be a bold sans-serif font, white text with a black outline and shadow thick enough to read over bright backgrounds. Text case SHALL be configurable as original, upper, or lower, defaulting to original.

#### Scenario: Uppercase style
- **WHEN** the style sets case to upper
- **THEN** all caption text is displayed in uppercase while timing is unchanged

### Requirement: Output keeps the source video's audio and format
The output video SHALL keep the input's resolution, frame rate, duration, and audio track unchanged. Only the picture SHALL change, by the addition of captions.

#### Scenario: Audio untouched
- **WHEN** a video is captioned
- **THEN** the output has the same duration and frame rate as the input and its audio is a copy of the input audio
