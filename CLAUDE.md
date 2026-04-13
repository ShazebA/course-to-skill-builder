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
| `uv run python scripts/batch_transcribe.py` | Transcribe all MP4s in `input/` (3 concurrent) |
| `uv run python scripts/build_skill.py output/lesson-01/` | Generate, validate, and package SKILL.md |
| `uv run python scripts/build_skill.py output/module-1/` | Build one combined skill from multiple lesson subfolders |
| `uv run python scripts/synthesize_skill.py output/a/ output/b/ --output output/new/` | Synthesize a new skill from existing skills |
| `bash scripts/run_all.sh` | Process all MP4s in `input/` (resumable) |
| `uv run python scripts/agent.py output/` | Chat with an agent powered by all generated skills |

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

**Combined skill from multiple lessons:**
```
output/
└── module-1/               ← run build_skill.py on this
    ├── lesson-01-intro/    ← already transcribed
    ├── lesson-02-deep-dive/
    └── lesson-03-wrap-up/
```
```bash
uv run python scripts/build_skill.py output/module-1/
```
Auto-detected when the folder has no `transcript.txt` but contains transcribed lesson subfolders. Transcripts are concatenated with lesson headers; screenshots are sampled evenly across all lessons. Produces `SKILL.md`, `.skill`, and `evals.json` in `output/module-1/`.

**Synthesize a new skill from existing skills:**
```bash
# From specific skill folders
uv run python scripts/synthesize_skill.py output/lesson-a/ output/lesson-b/ output/lesson-c/ --output output/master-skill/

# From a parent folder (all subfolders with SKILL.md are used as sources)
uv run python scripts/synthesize_skill.py output/module-1/ --output output/module-1-synthesized/
```
Reads the `SKILL.md` from each source, sends them all to Claude, and generates a new unified skill that merges the knowledge. Validates, packages, and generates `evals.json` in the output folder.

**Chat with a skills agent:**
```bash
uv run python scripts/agent.py output/
```
Scans `output/` for all `SKILL.md` files, loads them as a skill index, then starts an interactive chat loop. Claude will call the relevant skill on demand when you ask questions about course topics. Type `quit` to exit.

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
        ├── Phase 1: Generate  →  calls Claude vision API → SKILL.md
        ├── Phase 2: Validate  →  vendor/skill-creator/quick_validate.py
        ├── Phase 3: Package   →  vendor/skill-creator/package_skill.py → lesson-01.skill
        └── Phase 4: Evals     →  second Claude API call → evals.json
        │
        ▼
output/lesson-01/
  ├── SKILL.md          ← validated against official schema
  ├── lesson-01.skill   ← distributable package
  └── evals.json        ← trigger eval set for description optimizer
```

**Script roles:**
- `scripts/transcribe.sh` — takes a single MP4 path, creates the lesson output folder, runs whisper-cli and ffmpeg
- `scripts/build_skill.py` — takes a lesson output folder path, runs the full 4-phase pipeline: generate → validate → package → evals
- `scripts/run_all.sh` — batch runner; loops over `input/*.mp4`, skips completed lessons, reports a summary
- `scripts/fetch_skill_creator.sh` — one-time setup; downloads validator and packager from the official skill-creator repo
- `prompts/skill_prompt.txt` — Claude prompt for SKILL.md generation; `{{TRANSCRIPT}}` and `{{SOURCE_FILENAME}}` replaced at runtime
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
| `MODEL` | `claude-sonnet-4-6` | Claude model used for skill generation and evals |

---

## Output Structure

```
output/
└── lesson-01-intro/
    ├── transcript.txt       Full whisper transcript
    ├── transcript.vtt       Timestamped VTT
    ├── screenshots/         Extracted frames
    ├── SKILL.md             Generated + validated skill (commit after review)
    ├── lesson-01-intro.skill  Distributable package (commit after review)
    └── evals.json           Trigger eval set for description optimizer
```

`input/` and `output/` are gitignored. Commit `SKILL.md` and `.skill` files selectively after reviewing quality.
