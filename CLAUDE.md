# Course Skill Builder

A local CLI pipeline that converts MP4 course videos into structured `SKILL.md` files using whisper-cli (transcription), ffmpeg (screenshots), and the Claude API (vision + skill extraction).

---

## Setup

**Prerequisites:** uv, whisper-cli, ffmpeg — all installed via Homebrew. Whisper large-v3 model at `~/whisper-models/ggml-large-v3.bin`.

```bash
# 1. Install Python dependencies
uv sync

# 2. Configure environment
cp .env.example environments/.env.local
# Edit environments/.env.local and add your ANTHROPIC_API_KEY
```

---

## Run Commands

| Command | What it does |
|---|---|
| `bash scripts/transcribe.sh input/lesson-01.mp4` | Transcribe one MP4 + extract screenshots |
| `uv run python scripts/build_skill.py output/lesson-01/` | Generate SKILL.md for one lesson |
| `bash scripts/run_all.sh` | Process all MP4s in `input/` (resumable) |

**Single lesson end-to-end:**
```bash
bash scripts/transcribe.sh input/lesson-01.mp4
uv run python scripts/build_skill.py output/lesson-01/
```

**Full course:**
```bash
bash scripts/run_all.sh
```

Re-running `run_all.sh` skips any lesson that already has a `SKILL.md`. To reprocess a lesson, delete its `SKILL.md` and re-run.

---

## Architecture

```
input/lesson-01.mp4
        │
        ▼
[ scripts/transcribe.sh ]
        ├── whisper-cli  →  output/lesson-01/transcript.txt
        │                   output/lesson-01/transcript.vtt
        └── ffmpeg       →  output/lesson-01/screenshots/0001.jpg ...
        │
        ▼
[ scripts/build_skill.py ]
        ├── reads transcript.txt
        ├── samples up to MAX_SCREENSHOTS screenshots (evenly)
        ├── base64-encodes images for Claude vision API
        ├── loads prompts/skill_prompt.txt
        └── calls Claude API  →  output/lesson-01/SKILL.md
        │
        ▼
output/lesson-01/SKILL.md
```

**Script roles:**
- `scripts/transcribe.sh` — takes a single MP4 path, creates the lesson output folder, runs whisper-cli and ffmpeg
- `scripts/build_skill.py` — takes a lesson output folder path, calls Claude API with transcript + screenshots, writes SKILL.md
- `scripts/run_all.sh` — batch runner; loops over `input/*.mp4`, skips completed lessons, collects errors and reports a summary
- `prompts/skill_prompt.txt` — the prompt template sent to Claude; `{{TRANSCRIPT}}` is replaced at runtime

---

## Configuration Reference

All values live in `.env` (copy from `.env.example`):

| Key | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `WHISPER_MODEL` | `~/whisper-models/ggml-large-v3.bin` | Path to whisper GGML model |
| `SCREENSHOT_INTERVAL` | `30` | Seconds between extracted frames |
| `MAX_SCREENSHOTS` | `20` | Max screenshots sent to Claude per lesson (evenly sampled) |
| `MODEL` | `claude-sonnet-4-6` | Claude model used for skill generation |

---

## Output Structure

```
output/
└── lesson-01-intro/
    ├── transcript.txt       Full whisper transcript
    ├── transcript.vtt       Timestamped VTT
    ├── screenshots/
    │   ├── 0001.jpg
    │   ├── 0002.jpg
    │   └── ...
    └── SKILL.md             Generated skill (commit this after review)
```

`input/` and `output/` are gitignored. Commit individual `SKILL.md` files selectively after reviewing quality.
