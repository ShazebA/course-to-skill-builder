# Course Skill Builder — Product Requirements Document

## Overview

A local CLI pipeline that takes MP4 course videos, transcribes them, captures screenshots, and uses the Claude API to generate structured `SKILL.md` files. The goal is to systematically convert a multi-lesson video course into a library of reusable Claude skills.

---

## Goals

- Automate the tedious work of watching, noting, and documenting course content
- Produce high-quality `SKILL.md` files that Claude can use as reference during tasks
- Process an entire course folder with a single command
- Keep everything local, private, and version-controlled

---

## Current State

- whisper-cli is installed via Homebrew
- large-v3 GGML model is downloaded at: `~/whisper-models/ggml-large-v3.bin`
- ffmpeg is installed via Homebrew
- Nothing else has been set up yet

---

## System Requirements

- macOS (M5 MacBook Pro, 48GB RAM)
- Homebrew
- whisper-cli (installed)
- ffmpeg (installed)
- Python 3
- Anthropic API key (to be configured via `.env`)

---

## Folder Structure

```
course-skill-builder/
├── input/                        # Drop raw MP4 files here
├── output/
│   └── lesson-01-intro/
│       ├── transcript.txt        # Full whisper transcript
│       ├── transcript.vtt        # Timestamped VTT format
│       ├── screenshots/
│       │   ├── 0000.jpg
│       │   ├── 0030.jpg
│       │   └── ...
│       └── SKILL.md              # Final generated skill
├── scripts/
│   ├── transcribe.sh             # Step 1: whisper + ffmpeg pipeline
│   ├── build_skill.py            # Step 2: Claude API skill generator
│   └── run_all.sh                # Full pipeline runner for all MP4s
├── prompts/
│   └── skill_prompt.txt          # The prompt template sent to Claude API
├── .env                          # ANTHROPIC_API_KEY (gitignored)
├── .gitignore
└── README.md
```

---

## Pipeline Flow

```
input/lesson-01.mp4
        │
        ▼
[ transcribe.sh ]
        │
        ├──▶ whisper-cli → transcript.txt + transcript.vtt
        └──▶ ffmpeg → screenshots/ (one frame every 30 seconds)
        │
        ▼
[ build_skill.py ]
        │
        ├── Reads transcript.txt
        ├── Lists screenshot filenames for context
        └── Calls Claude API (claude-sonnet-4-20250514)
        │
        ▼
output/lesson-01/SKILL.md
```

---

## Script Details

### transcribe.sh

**Input:** path to a single MP4 file
**Output:** `output/<lesson-name>/transcript.txt`, `transcript.vtt`, `screenshots/`

Steps:
1. Create output folder named after the MP4 file (without extension)
2. Run `whisper-cli` with `large-v3` model, outputting both `.txt` and `.vtt`
3. Run `ffmpeg` to extract one screenshot every 30 seconds as JPG

```bash
# Example whisper-cli call
whisper-cli \
  -m ~/whisper-models/ggml-large-v3.bin \
  -f input/lesson-01.mp4 \
  --output-txt \
  --output-vtt \
  -o output/lesson-01/

# Example ffmpeg call
ffmpeg -i input/lesson-01.mp4 \
  -vf "fps=1/30" \
  output/lesson-01/screenshots/%04d.jpg
```

### build_skill.py

**Input:** path to output lesson folder containing `transcript.txt`
**Output:** `SKILL.md` written to same folder

Steps:
1. Load `transcript.txt`
2. Load list of screenshot filenames
3. Construct prompt using template from `prompts/skill_prompt.txt`
4. Call Claude API (`claude-sonnet-4-20250514`)
5. Write response to `SKILL.md`

### run_all.sh

Loops over every `.mp4` in `input/`, runs `transcribe.sh` then `build_skill.py` for each.
Skips files that already have a completed `SKILL.md` to allow resuming interrupted runs.

---

## SKILL.md Output Format

Each generated skill should follow this structure:

```markdown
---
name: lesson-name
description: "One sentence description of what this skill teaches Claude to do."
source: lesson-01.mp4
---

# Skill Title

## Overview
What this skill is for and when to use it.

## Key Concepts
The main ideas, frameworks, or techniques taught in the lesson.

## Step-by-Step Process
How to apply the skill, in order.

## Examples
Concrete examples extracted or inferred from the lesson content.

## Pitfalls / Watch Out For
Common mistakes or edge cases mentioned in the lesson.

## Notes
Any extra context, caveats, or references.
```

---

## Prompt Template (prompts/skill_prompt.txt)

The prompt sent to the Claude API should:
- Provide the full transcript
- List the screenshot filenames with timestamps
- Instruct Claude to extract the core teachable skill
- Ask Claude to output a `SKILL.md` file in the format above
- Ask Claude to be specific, actionable, and avoid vague summarization

---

## Configuration

`.env` file (gitignored):
```
ANTHROPIC_API_KEY=your-key-here
WHISPER_MODEL=~/whisper-models/ggml-large-v3.bin
SCREENSHOT_INTERVAL=30
```

---

## Git Setup

```bash
git init
git add .
git commit -m "initial project structure"
```

`.gitignore` should exclude:
```
.env
input/
output/
*.bin
__pycache__/
*.pyc
```

The `input/` and `output/` folders are excluded from git because:
- Input MP4s are large binary files
- Output is generated/reproducible
- Skills can be committed selectively once reviewed

---

## Success Criteria

- [ ] Single command processes an entire course folder
- [ ] Transcripts are accurate (large-v3 quality)
- [ ] Screenshots capture one frame every 30 seconds
- [ ] Generated `SKILL.md` files are specific and actionable, not vague summaries
- [ ] Pipeline is resumable (skips already-processed lessons)
- [ ] All scripts are idempotent (safe to re-run)
- [ ] Project is version-controlled with git

---

## Out of Scope (for now)

- GUI or web interface
- Speaker diarization (identifying who is speaking)
- Automatic screenshot selection based on content changes
- Uploading screenshots to Claude API as images (text-only for now)
- Notion or other integrations

---

## Future Ideas

- Use Claude vision to analyze screenshots and include visual context in skills
- Auto-tag skills by topic/category
- Build a skill index across the full course
- Evaluate skill quality with a second Claude pass
