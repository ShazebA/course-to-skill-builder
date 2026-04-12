#!/usr/bin/env bash
# run_all.sh — Full pipeline runner for all MP4s in input/
#
# Usage: bash scripts/run_all.sh
#
# Processes every .mp4 in input/, running transcribe.sh then build_skill.py.
# Skips lessons that already have a completed SKILL.md (resumable).
# Prints a summary at the end; exits 1 if any lesson failed.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

INPUT_DIR="$ROOT_DIR/input"
OUTPUT_DIR="$ROOT_DIR/output"

SUCCEEDED=()
SKIPPED=()
FAILED=()

shopt -s nullglob
MP4_FILES=("$INPUT_DIR"/*.mp4)

if [[ ${#MP4_FILES[@]} -eq 0 ]]; then
  echo "No .mp4 files found in $INPUT_DIR"
  exit 0
fi

echo "==> Found ${#MP4_FILES[@]} MP4 file(s) to process"
echo ""

for MP4 in "${MP4_FILES[@]}"; do
  LESSON_NAME=$(basename "$MP4" .mp4 | tr '[:upper:]' '[:lower:]' | tr ' _' '-')
  SKILL_FILE="$OUTPUT_DIR/$LESSON_NAME/SKILL.md"

  if [[ -f "$SKILL_FILE" ]]; then
    echo "--- Skipping $LESSON_NAME (SKILL.md already exists)"
    SKIPPED+=("$LESSON_NAME")
    continue
  fi

  echo "==> Processing: $LESSON_NAME"

  # Step 1: Transcribe
  if ! bash "$SCRIPT_DIR/transcribe.sh" "$MP4"; then
    echo "!!! transcribe.sh failed for: $LESSON_NAME" >&2
    FAILED+=("$LESSON_NAME (transcription failed)")
    continue
  fi

  # Step 2: Build skill
  if ! uv run python "$SCRIPT_DIR/build_skill.py" "$OUTPUT_DIR/$LESSON_NAME"; then
    echo "!!! build_skill.py failed for: $LESSON_NAME" >&2
    FAILED+=("$LESSON_NAME (skill generation failed)")
    continue
  fi

  SKILL_PKG="$OUTPUT_DIR/$LESSON_NAME/$LESSON_NAME.skill"
  if [[ -f "$SKILL_PKG" ]]; then
    SUCCEEDED+=("$LESSON_NAME  →  $SKILL_PKG")
  else
    SUCCEEDED+=("$LESSON_NAME")
  fi
  echo ""
done

# Summary
echo ""
echo "============================================"
echo "  Pipeline Summary"
echo "============================================"
echo "  Succeeded : ${#SUCCEEDED[@]}"
echo "  Skipped   : ${#SKIPPED[@]}"
echo "  Failed    : ${#FAILED[@]}"

if [[ ${#SUCCEEDED[@]} -gt 0 ]]; then
  echo ""
  echo "  Succeeded:"
  for name in "${SUCCEEDED[@]}"; do echo "    + $name"; done
fi

if [[ ${#SKIPPED[@]} -gt 0 ]]; then
  echo ""
  echo "  Skipped (already done):"
  for name in "${SKIPPED[@]}"; do echo "    ~ $name"; done
fi

if [[ ${#FAILED[@]} -gt 0 ]]; then
  echo ""
  echo "  Failed:"
  for name in "${FAILED[@]}"; do echo "    x $name"; done
  echo ""
  exit 1
fi

echo ""
