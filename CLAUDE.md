# Course Skill Builder

A local CLI pipeline that converts MP4 course videos into structured `SKILL.md` files using whisper-cli (transcription), ffmpeg (screenshots), and the Claude API (vision + skill extraction). Generated skills are validated and packaged using the official [Anthropic skill-creator toolkit](https://github.com/anthropics/skills/tree/main/skills/skill-creator).

---

## Setup

**Prerequisites:** uv, whisper-cli, ffmpeg — all installed via Homebrew. Whisper large-v3 model at `~/whisper-models/ggml-large-v3.bin`.

```bash
# 1. Install Python dependencies
uv sync

# 2. Download skill-creator vendor scripts (run once after cloning)
bash scripts/fetch_skill_creator.sh

# 3. Configure environment
cp .env.example environments/.env.local
# Edit environments/.env.local and add your ANTHROPIC_API_KEY
```

---

## Run Commands

| Command | What it does |
|---|---|
| `bash scripts/transcribe.sh input/lesson-01.mp4` | Transcribe one MP4 + extract screenshots |
| `uv run python scripts/batch_transcribe.py` | Transcribe all MP4s in `input/` — 3 concurrent |
| `uv run python scripts/build_skill.py output/lesson-01/` | Build SKILL.md for a single lesson |
| `uv run python scripts/build_skill.py output/module-1/` | Build one combined skill from multiple lesson subfolders |
| `uv run python scripts/synthesize_skill.py output/a/ output/b/ --output output/new/` | Synthesize a new skill from existing SKILL.md files |
| `bash scripts/run_all.sh` | Transcribe + build all MP4s in `input/` (resumable) |
| `uv run python scripts/agent.py output/` | Chat with an agent powered by all generated skills |

---

## Workflows

### Single lesson end-to-end
```bash
bash scripts/transcribe.sh input/lesson-01.mp4
uv run python scripts/build_skill.py output/lesson-01/
```

### Full course (resumable)
```bash
bash scripts/run_all.sh
```
Skips any lesson that already has a `SKILL.md`. Delete its `SKILL.md` to reprocess.

### Batch transcription only (3 concurrent)
```bash
# All MP4s in input/
uv run python scripts/batch_transcribe.py

# Specific files or directory
uv run python scripts/batch_transcribe.py input/lesson-01.mp4 input/lesson-02.mp4
uv run python scripts/batch_transcribe.py path/to/videos/
```
Per-job output streams to `output/<lesson>/transcribe.log`. Terminal shows start/done/fail per job.

### Combined skill from multiple lessons
Create a parent folder containing already-transcribed lesson subfolders, then run `build_skill.py` on it:
```
output/
└── module-1/               ← run build_skill.py on this
    ├── lesson-01-intro/    ← already transcribed (has transcript.txt + screenshots/)
    ├── lesson-02-deep-dive/
    └── lesson-03-wrap-up/
```
```bash
uv run python scripts/build_skill.py output/module-1/
```
Auto-detected: if the folder has no `transcript.txt` but contains transcribed subfolders, combined mode runs. Transcripts are concatenated with `=== Lesson N: name ===` headers; screenshots are sampled evenly across all lessons.

### Synthesize a new skill from existing skills
Takes already-generated `SKILL.md` files and asks Claude to merge them into one unified skill:
```bash
# From specific skill folders
uv run python scripts/synthesize_skill.py output/lesson-a/ output/lesson-b/ output/lesson-c/ --output output/master-skill/

# From a parent folder (all subfolders with SKILL.md become sources)
uv run python scripts/synthesize_skill.py output/module-1/ --output output/module-1-master/

# From .skill ZIP files
uv run python scripts/synthesize_skill.py output/a.skill output/b.skill --output output/combined/
```
Different from combined mode: input is finished skills, not raw transcripts. Claude synthesizes the knowledge — merging, connecting, and deduplicating — rather than re-generating from video content.

### Supplementary files
Drop `.docx`, `.xlsx`, or `.csv` files into any lesson folder before running `build_skill.py`. They are automatically extracted and passed to Claude as additional source material alongside the transcript and screenshots.

### Skills agent
```bash
uv run python scripts/agent.py output/
```
Scans `output/` for all `SKILL.md` files, builds an index, and starts an interactive chat loop. Claude reads full skill content on demand via a tool call when you ask questions. Type `quit` to exit.

---

## Architecture

```
input/lesson-01.mp4
        │
        ▼
[ scripts/transcribe.sh ]           or [ scripts/batch_transcribe.py ] for multiple
        ├── ffmpeg (audio extract)  →  audio.wav (temp, deleted after)
        ├── whisper-cli             →  output/lesson-01/transcript.txt
        │                              output/lesson-01/transcript.vtt
        └── ffmpeg (screenshots)   →  output/lesson-01/screenshots/0001.jpg ...
        │
        ▼
[ scripts/build_skill.py ]
        ├── Phase 1: Generate  →  calls Claude vision API → SKILL.md
        ├── Phase 2: Validate  →  vendor/skill-creator/quick_validate.py
        ├── Phase 3: Package   →  vendor/skill-creator/package_skill.py → lesson-01.skill
        └── Phase 4: Evals     →  second Claude API call → evals.json
        │
        ▼
output/lesson-01/
  ├── SKILL.md            ← validated against official schema
  ├── lesson-01.skill     ← distributable package (ZIP)
  └── evals.json          ← trigger eval set for description optimizer

        ─── optionally ───

[ scripts/synthesize_skill.py ]
        └── Multiple SKILL.md inputs → Claude synthesis → new SKILL.md + .skill + evals.json

[ scripts/agent.py ]
        └── Indexes all SKILL.md files → interactive Claude chat with read_skill tool
```

**Script roles:**
- `scripts/transcribe.sh` — single MP4: extracts audio, runs whisper-cli, runs ffmpeg screenshots
- `scripts/batch_transcribe.py` — runs transcribe.sh on multiple videos, 3 concurrent, logs per job
- `scripts/build_skill.py` — single or combined lesson folder: generate → validate → package → evals
- `scripts/synthesize_skill.py` — takes 2+ existing SKILL.md files, synthesizes a new unified skill
- `scripts/agent.py` — interactive chat agent that indexes and queries all generated skills
- `scripts/run_all.sh` — batch runner: transcribe + build all MP4s in `input/`, skips completed
- `scripts/fetch_skill_creator.sh` — one-time setup; downloads validator and packager from the official skill-creator repo
- `prompts/skill_prompt.txt` — Claude prompt for SKILL.md generation; `{{TRANSCRIPT}}` and `{{SOURCE_FILENAME}}` replaced at runtime
- `prompts/synthesis_prompt.txt` — Claude prompt for skill synthesis; `{{SKILLS}}`, `{{SKILL_COUNT}}`, `{{SOURCE_NAMES}}` replaced at runtime
- `prompts/evals_prompt.txt` — Claude prompt for evals.json generation; `{{SKILL_CONTENT}}` replaced at runtime
- `vendor/skill-creator/` — vendored scripts from the official Anthropic skill-creator toolkit

---

## Description Optimizer (manual step)

`evals.json` is automatically generated for each lesson. It contains 16 test prompts (8 should-trigger, 8 should-not) that can be used with the skill-creator's description optimization loop.

To run the optimizer on a skill after reviewing it:

1. Clone the skill-creator repo:
   ```bash
   git clone https://github.com/anthropics/skills.git ~/anthropic-skills
   ```
2. Run `run_loop.py` pointing at the lesson output folder:
   ```bash
   cd ~/anthropic-skills/skills/skill-creator
   python scripts/run_loop.py --skill output/lesson-01/ --evals output/lesson-01/evals.json
   ```
   This iterates on the `description` field until trigger accuracy is maximized.

3. Copy the optimized `SKILL.md` back and re-package:
   ```bash
   uv run python scripts/build_skill.py output/lesson-01/
   ```

---

## Configuration Reference

All values live in `environments/.env.local` (gitignored). See `.env.example` for a template.

| Key | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `WHISPER_MODEL` | `~/whisper-models/ggml-large-v3.bin` | Path to whisper GGML model |
| `SCREENSHOT_INTERVAL` | `30` | Seconds between extracted frames |
| `MAX_SCREENSHOTS` | `20` | Max screenshots sent to Claude per lesson (evenly sampled) |
| `SCREENSHOT_WIDTH` | `1280` | Max width in pixels screenshots are resized to before sending |
| `MODEL` | `claude-sonnet-4-6` | Claude model used for skill generation, synthesis, and evals |

---

## Output Structure

```
output/
└── lesson-01-intro/
    ├── transcript.txt          Full whisper transcript
    ├── transcript.vtt          Timestamped VTT
    ├── transcribe.log          Per-job log (batch_transcribe.py only)
    ├── screenshots/            Extracted frames
    ├── SKILL.md                Generated + validated skill (commit after review)
    ├── lesson-01-intro.skill   Distributable package / ZIP (commit after review)
    └── evals.json              Trigger eval set for description optimizer
```

`input/` and `output/` are gitignored. Commit `SKILL.md` and `.skill` files selectively after reviewing quality.
