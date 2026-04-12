# Course Skill Builder

A local CLI pipeline that converts MP4 course videos into structured `SKILL.md` files — ready to use as Claude skills.

**Pipeline:** whisper-cli transcribes the video → ffmpeg extracts screenshots → Claude vision API generates a structured skill document.

---

## Using This Template

This repo is a GitHub template. Each new course gets its own repo — the tool stays clean and reusable.

**For every new course:**

1. Go to [course-to-skill-builder](https://github.com/ShazebA/course-to-skill-builder) on GitHub
2. Click **"Use this template"** → **"Create a new repository"**
3. Name it after the course (e.g. `course-react-advanced`) and set it to **Private**
4. Clone the new repo and follow the Setup steps below
5. Drop your MP4 files into `input/` and run the pipeline
6. Review generated `SKILL.md` files in `output/` and commit the ones you want to keep

`input/` and `output/` are always gitignored, so your raw videos and generated files never get pushed.

---

## Prerequisites

- macOS with Homebrew
- `whisper-cli` — `brew install whisper-cli`
- `ffmpeg` — `brew install ffmpeg`
- whisper large-v3 model downloaded to `~/whisper-models/ggml-large-v3.bin`
- `uv` — `brew install uv`
- An [Anthropic API key](https://console.anthropic.com)

---

## Setup

```bash
# 1. Install Python dependencies
uv sync

# 2. Configure environment
cp .env.example environments/.env.local
# Open environments/.env.local and add your ANTHROPIC_API_KEY
```

---

## Running the Pipeline

**Single lesson:**
```bash
bash scripts/transcribe.sh input/lesson-01.mp4
uv run python scripts/build_skill.py output/lesson-01/
```

**Entire course (resumable):**
```bash
bash scripts/run_all.sh
```

Re-running `run_all.sh` skips any lesson that already has a `SKILL.md`. To reprocess a lesson, delete its `SKILL.md` and re-run.

---

## Output

Each processed lesson produces:

```
output/lesson-01/
├── transcript.txt
├── transcript.vtt
├── screenshots/
└── SKILL.md        ← commit this after reviewing
```

---

## Configuration

All settings live in `environments/.env.local` (gitignored). See `.env.example` for all options.

| Key | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `WHISPER_MODEL` | `~/whisper-models/ggml-large-v3.bin` | Path to whisper GGML model |
| `SCREENSHOT_INTERVAL` | `30` | Seconds between extracted frames |
| `MAX_SCREENSHOTS` | `20` | Max screenshots sent to Claude per lesson |
| `MODEL` | `claude-sonnet-4-6` | Claude model used for skill generation |
