# Course Skill Builder

A local CLI pipeline that converts MP4 course videos into structured `SKILL.md` files — ready to use as Claude skills.

**Pipeline:** whisper-cli transcribes the video → ffmpeg extracts screenshots → Claude vision API generates a structured, validated skill document.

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

`input/` and `output/` are always gitignored — your raw videos and generated files never get pushed.

---

## Prerequisites

- macOS with Homebrew
- `whisper-cli` — `brew install whisper-cli`
- `ffmpeg` — `brew install ffmpeg`
- Whisper large-v3 model downloaded to `~/whisper-models/ggml-large-v3.bin`
- `uv` — `brew install uv`
- An [Anthropic API key](https://console.anthropic.com)

---

## Setup

```bash
# 1. Install Python dependencies
uv sync

# 2. Download skill-creator vendor scripts (run once after cloning)
bash scripts/fetch_skill_creator.sh

# 3. Configure environment
cp .env.example environments/.env.local
# Open environments/.env.local and add your ANTHROPIC_API_KEY
```

---

## Workflows

### Single lesson
```bash
bash scripts/transcribe.sh input/lesson-01.mp4
uv run python scripts/build_skill.py output/lesson-01/
```

### Full course (resumable)
```bash
bash scripts/run_all.sh
```
Loops over all MP4s in `input/`, skips any lesson that already has a `SKILL.md`. Delete a lesson's `SKILL.md` to reprocess it.

### Batch transcription (3 concurrent)
Run transcription across multiple videos at once without building skills yet:
```bash
# All MP4s in input/
uv run python scripts/batch_transcribe.py

# Specific files
uv run python scripts/batch_transcribe.py input/lesson-01.mp4 input/lesson-02.mp4

# A specific folder
uv run python scripts/batch_transcribe.py path/to/videos/
```
Per-job output streams to `output/<lesson>/transcribe.log`. Terminal shows a clean start/done/fail summary per video.

### Combined skill from multiple lessons
Transcribe each lesson individually, then group them into a parent folder and build one skill covering all of them:

```
output/
└── module-1/               ← point build_skill.py at this
    ├── lesson-01-intro/    ← already transcribed
    ├── lesson-02-deep-dive/
    └── lesson-03-wrap-up/
```
```bash
uv run python scripts/build_skill.py output/module-1/
```
Auto-detected: if the folder has no `transcript.txt` but contains transcribed subfolders, all transcripts are concatenated and screenshots are sampled evenly across lessons. Produces one `SKILL.md`, `.skill`, and `evals.json` in `output/module-1/`.

### Synthesize a new skill from existing skills
Takes already-generated `SKILL.md` files and asks Claude to merge them into a single unified skill — eliminating redundancy and connecting complementary knowledge:

```bash
# From specific skill folders
uv run python scripts/synthesize_skill.py output/lesson-a/ output/lesson-b/ --output output/master-skill/

# From a parent folder (all subfolders with SKILL.md become sources)
uv run python scripts/synthesize_skill.py output/module-1/ --output output/module-1-master/

# From .skill ZIP files
uv run python scripts/synthesize_skill.py output/a.skill output/b.skill --output output/combined/
```

Unlike the combined mode above, synthesis works on finished skills — not raw transcripts. Use it to merge skills from different courses, create master references, or consolidate overlapping lessons after the fact.

### Supplementary files
Drop `.docx`, `.xlsx`, or `.csv` files into any lesson folder before running `build_skill.py`. They are automatically extracted and included as additional source material when Claude generates the skill.

### Skills agent
Chat with an interactive agent that uses all your generated skills as its knowledge base:
```bash
uv run python scripts/agent.py output/
```
Indexes all `SKILL.md` files in `output/`, then starts a chat loop. Claude reads full skill content on demand when answering your questions. Type `quit` to exit.

---

## Output

Each processed lesson produces:

```
output/lesson-01/
├── transcript.txt          Full whisper transcript
├── transcript.vtt          Timestamped captions
├── screenshots/            Extracted frames
├── SKILL.md                Generated + validated skill ← commit after reviewing
├── lesson-01.skill         Distributable package (ZIP) ← commit after reviewing
└── evals.json              Trigger eval set for description optimization
```

---

## Configuration

All settings live in `environments/.env.local` (gitignored). See `.env.example` for all options.

| Key | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `WHISPER_MODEL` | `~/whisper-models/ggml-large-v3.bin` | Path to whisper GGML model |
| `SCREENSHOT_INTERVAL` | `30` | Seconds between extracted frames |
| `MAX_SCREENSHOTS` | `20` | Max screenshots sent to Claude per lesson (evenly sampled) |
| `SCREENSHOT_WIDTH` | `1280` | Max pixel width screenshots are resized to before sending |
| `MODEL` | `claude-sonnet-4-6` | Claude model used for all generation steps |
