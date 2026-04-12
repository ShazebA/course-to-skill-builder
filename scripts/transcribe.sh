#!/usr/bin/env bash
set -euo pipefail

# transcribe.sh — Step 1 of the Course Skill Builder pipeline
# Usage: bash scripts/transcribe.sh input/lesson-01.mp4
#
# Outputs to output/<lesson-name>/:
#   transcript.txt      Full whisper transcript
#   transcript.vtt      Timestamped VTT format
#   screenshots/        One JPG frame every SCREENSHOT_INTERVAL seconds

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Load environments/.env.local if present, fall back to .env
if [[ -f "$ROOT_DIR/environments/.env.local" ]]; then
  set -o allexport
  source "$ROOT_DIR/environments/.env.local"
  set +o allexport
elif [[ -f "$ROOT_DIR/.env" ]]; then
  set -o allexport
  source "$ROOT_DIR/.env"
  set +o allexport
fi

# Defaults
WHISPER_MODEL="${WHISPER_MODEL:-~/whisper-models/ggml-large-v3.bin}"
SCREENSHOT_INTERVAL="${SCREENSHOT_INTERVAL:-30}"
# Expand ~ in model path
WHISPER_MODEL="${WHISPER_MODEL/#\~/$HOME}"

# Validate input
if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path-to-mp4>" >&2
  exit 1
fi

INPUT_FILE="$1"

if [[ ! -f "$INPUT_FILE" ]]; then
  echo "Error: file not found: $INPUT_FILE" >&2
  exit 1
fi

# Derive lesson name: strip extension, lowercase, replace spaces/underscores with hyphens
LESSON_NAME=$(basename "$INPUT_FILE" .mp4 | tr '[:upper:]' '[:lower:]' | tr ' _' '-')
OUTPUT_DIR="$ROOT_DIR/output/$LESSON_NAME"
SCREENSHOTS_DIR="$OUTPUT_DIR/screenshots"

echo "==> Lesson: $LESSON_NAME"
echo "==> Output: $OUTPUT_DIR"

mkdir -p "$SCREENSHOTS_DIR"

# Step 1: Extract audio from MP4 (whisper-cli only accepts flac/mp3/ogg/wav)
AUDIO_FILE="$OUTPUT_DIR/audio.wav"
echo "==> Extracting audio from MP4..."
ffmpeg -i "$INPUT_FILE" \
  -ar 16000 -ac 1 -c:a pcm_s16le \
  "$AUDIO_FILE" \
  -hide_banner -loglevel error

# Step 2: Transcribe with whisper-cli
echo "==> Running whisper-cli..."
whisper-cli \
  -m "$WHISPER_MODEL" \
  -f "$AUDIO_FILE" \
  --output-txt \
  --output-vtt \
  -o "$OUTPUT_DIR"

# whisper-cli names outputs after the audio file; rename to canonical names
if [[ -f "$OUTPUT_DIR/audio.txt" ]]; then
  mv "$OUTPUT_DIR/audio.txt" "$OUTPUT_DIR/transcript.txt"
fi
if [[ -f "$OUTPUT_DIR/audio.vtt" ]]; then
  mv "$OUTPUT_DIR/audio.vtt" "$OUTPUT_DIR/transcript.vtt"
fi

# Clean up intermediate audio file
rm -f "$AUDIO_FILE"

echo "==> Transcript written to $OUTPUT_DIR/transcript.txt"

# Step 3: Extract screenshots with ffmpeg
echo "==> Extracting screenshots every ${SCREENSHOT_INTERVAL}s..."
ffmpeg -i "$INPUT_FILE" \
  -vf "fps=1/${SCREENSHOT_INTERVAL}" \
  -q:v 2 \
  "$SCREENSHOTS_DIR/%04d.jpg" \
  -hide_banner -loglevel error

SCREENSHOT_COUNT=$(ls "$SCREENSHOTS_DIR"/*.jpg 2>/dev/null | wc -l | tr -d ' ')
echo "==> $SCREENSHOT_COUNT screenshots written to $SCREENSHOTS_DIR"
echo "==> transcribe.sh done for: $LESSON_NAME"
