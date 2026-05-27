# Course Skill Builder

A local CLI pipeline that converts MP4 course videos into structured, validated [Claude Skills](https://www.anthropic.com/news/skills) (`SKILL.md` files). Transcribes video with `whisper-cli`, extracts visual context with `ffmpeg`, and uses the Claude API to synthesize each lesson into a packaged, distributable skill — ready to drop into Claude Code, the Claude Agent SDK, or the Anthropic API.

The output of each run is a self-contained `.skill` package: a `SKILL.md` validated against the official Anthropic skill schema, plus a generated evaluation set for description-trigger optimization.

---

## Why this exists

Long-form course content — internal trainings, paid programs, recorded workshops — is high-signal but low-utility once consumed. This tool turns hours of video into a structured knowledge artifact that Claude can reason over on demand. Drop in your MP4s, get back a queryable skill library.

---

## Features

- **End-to-end pipeline** — MP4 in, validated `.skill` package out
- **Multimodal extraction** — combines transcript, evenly-sampled screenshots, and supplementary `.docx` / `.xlsx` / `.csv` files as a single context bundle to Claude
- **Concurrent batch transcription** — process an entire course in parallel
- **Combined skills** — merge multiple lessons under one parent folder and generate a single skill covering the full module
- **Skill synthesis** — take already-finished skills from any source and have Claude merge them into a unified master skill
- **Interactive agent** — chat with a Claude agent that indexes and reads your full skill library on demand
- **Resumable runs** — re-running the pipeline skips lessons that have already been built
- **Official schema validation** — every skill is validated and packaged using the vendored [Anthropic skill-creator toolkit](https://github.com/anthropics/skills/tree/main/skills/skill-creator)

---

## Using this template

This repo is published as a GitHub template. Each course you process gets its own private repo — your source videos and generated artifacts stay isolated, and the tooling stays clean and reusable.

1. Visit [course-to-skill-builder](https://github.com/ShazebA/course-to-skill-builder) on GitHub
2. Click **Use this template → Create a new repository**
3. Name it after the course (e.g. `course-react-advanced`) and set it to **Private**
4. Clone the new repo and follow the Setup section below
5. Drop MP4s into `input/`, run the pipeline, review the generated skills in `output/`, and commit the ones you want to keep

`input/` and `output/` are gitignored — raw video and generated content are never pushed.

---

## Prerequisites

- macOS with Homebrew
- `whisper-cli` — `brew install whisper-cpp`
- `ffmpeg` — `brew install ffmpeg`
- `uv` — `brew install uv`
- Whisper `large-v3` GGML model at `~/whisper-models/ggml-large-v3.bin`
- An [Anthropic API key](https://console.anthropic.com)

---

## Setup

```bash
# 1. Install Python dependencies
uv sync

# 2. Vendor the official skill-creator validator + packager (one-time)
bash scripts/fetch_skill_creator.sh

# 3. Configure environment
cp .env.example environments/.env.local
# Edit environments/.env.local and add your ANTHROPIC_API_KEY
```

---

## Usage

### Process a single lesson

```bash
bash scripts/transcribe.sh input/lesson-01.mp4
uv run python scripts/build_skill.py output/lesson-01/
```

### Process an entire course (resumable)

```bash
bash scripts/run_all.sh
```

Iterates over every MP4 in `input/`, skipping lessons that already have a `SKILL.md`. Delete a lesson's `SKILL.md` to reprocess it.

### Batch transcription only (3 concurrent)

```bash
uv run python scripts/batch_transcribe.py                          # all MP4s in input/
uv run python scripts/batch_transcribe.py input/lesson-01.mp4 ...  # specific files
uv run python scripts/batch_transcribe.py path/to/videos/          # a folder
```

Per-job output streams to `output/<lesson>/transcribe.log`; the terminal shows a clean start/done/fail summary.

### Build one combined skill from multiple lessons

Transcribe each lesson individually, then group them under a parent folder and point `build_skill.py` at the parent:

```
output/
└── module-1/
    ├── lesson-01-intro/
    ├── lesson-02-deep-dive/
    └── lesson-03-wrap-up/
```

```bash
uv run python scripts/build_skill.py output/module-1/
```

Combined mode is auto-detected. Transcripts are concatenated with lesson headers; screenshots are sampled evenly across all lessons.

### Synthesize a new skill from existing skills

Merge already-generated `SKILL.md` files into a single unified skill — deduplicating overlap and connecting complementary knowledge across courses.

```bash
# From specific skill folders
uv run python scripts/synthesize_skill.py output/lesson-a/ output/lesson-b/ --output output/master/

# From a parent folder (all subfolders containing a SKILL.md are used)
uv run python scripts/synthesize_skill.py output/module-1/ --output output/module-1-master/

# From .skill ZIP packages
uv run python scripts/synthesize_skill.py output/a.skill output/b.skill --output output/combined/
```

Unlike combined mode, synthesis operates on finished skills rather than raw transcripts. Useful for building master references across multiple courses.

### Supplementary source material

Drop `.docx`, `.xlsx`, or `.csv` files into any lesson folder before running `build_skill.py`. They are automatically extracted and passed to Claude alongside the transcript and screenshots.

### Interactive skills agent

```bash
uv run python scripts/agent.py output/
```

Indexes every `SKILL.md` under `output/` and starts a chat loop. Claude reads full skill content on demand through a tool call as you ask questions.

---

## Architecture

```
input/lesson-01.mp4
        │
        ▼
[ transcribe.sh ]  (or batch_transcribe.py for parallel runs)
        ├── ffmpeg          → audio.wav  (temporary)
        ├── whisper-cli     → transcript.txt + transcript.vtt
        └── ffmpeg          → screenshots/0001.jpg ...
        │
        ▼
[ build_skill.py ]
        ├── Phase 1: Generate   → Claude vision API → SKILL.md
        ├── Phase 2: Validate   → vendor/skill-creator/quick_validate.py
        ├── Phase 3: Package    → vendor/skill-creator/package_skill.py → lesson-01.skill
        └── Phase 4: Evals      → Claude API → evals.json
        │
        ▼
output/lesson-01/
  ├── SKILL.md              ← validated against the official schema
  ├── lesson-01.skill       ← distributable ZIP package
  └── evals.json            ← 16-prompt trigger eval set

       ─── optional downstream ───

[ synthesize_skill.py ]  multiple SKILL.md → one unified SKILL.md + .skill + evals.json
[ agent.py ]             interactive Claude chat over the full skill library
```

---

## Output

Each processed lesson produces:

```
output/lesson-01/
├── transcript.txt          Full whisper transcript
├── transcript.vtt          Timestamped captions
├── screenshots/            Extracted frames
├── SKILL.md                Generated + validated skill   ← review, then commit
├── lesson-01.skill         Distributable ZIP package    ← review, then commit
└── evals.json              Trigger eval set for description optimization
```

---

## Description optimization (optional)

Every run emits an `evals.json` containing 16 trigger prompts (8 should-trigger, 8 should-not). These plug directly into the official skill-creator's optimization loop, which iterates on the `description` field until trigger accuracy is maximized.

```bash
git clone https://github.com/anthropics/skills.git ~/anthropic-skills
cd ~/anthropic-skills/skills/skill-creator
python scripts/run_loop.py --skill output/lesson-01/ --evals output/lesson-01/evals.json
```

Copy the optimized `SKILL.md` back into the lesson folder and re-run `build_skill.py` to repackage.

---

## Configuration

All settings live in `environments/.env.local` (gitignored). See `.env.example` for the full template.

| Key | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `WHISPER_MODEL` | `~/whisper-models/ggml-large-v3.bin` | Path to whisper GGML model |
| `SCREENSHOT_INTERVAL` | `30` | Seconds between extracted frames |
| `MAX_SCREENSHOTS` | `20` | Max screenshots sent to Claude per lesson (evenly sampled) |
| `SCREENSHOT_WIDTH` | `1280` | Max width screenshots are resized to before upload |
| `MODEL` | `claude-sonnet-4-6` | Claude model used for generation, synthesis, and evals |

---

## License

MIT.
