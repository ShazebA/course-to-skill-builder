#!/usr/bin/env python3
"""
build_skill.py — Step 2 of the Course Skill Builder pipeline

Usage:
    # Single lesson
    uv run python scripts/build_skill.py output/lesson-01/

    # Combined skill from multiple lessons
    uv run python scripts/build_skill.py output/module-1/
    # where output/module-1/ contains transcribed lesson subfolders

Single mode: reads transcript.txt and screenshots/ directly from the folder.
Combined mode: auto-detected when the folder contains transcribed lesson subdirs
  instead of a direct transcript.txt. Transcripts are concatenated with lesson
  headers; screenshots are sampled evenly across all lessons.
In both modes: validates, packages as a .skill file, and generates evals.json.
"""

import base64
import io
import json
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent
VENDOR_DIR = ROOT_DIR / "vendor" / "skill-creator"


def load_env():
    local_env = ROOT_DIR / "environments" / ".env.local"
    if local_env.exists():
        load_dotenv(local_env)
    else:
        load_dotenv(ROOT_DIR / ".env")


def sample_screenshots(screenshots_dir: Path, max_n: int) -> list[Path]:
    files = sorted(screenshots_dir.glob("*.jpg"))
    if not files:
        return []
    if len(files) <= max_n:
        return files
    step = len(files) / max_n
    return [files[int(i * step)] for i in range(max_n)]


def encode_image(path: Path, max_width: int) -> str:
    from PIL import Image
    with Image.open(path) as img:
        w, h = img.size
        if w > max_width:
            new_h = int(h * max_width / w)
            img = img.resize((max_width, new_h), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return base64.standard_b64encode(buf.getvalue()).decode("utf-8")


SKIP_FILES = {"transcript.txt", "transcript.vtt", "SKILL.md", "evals.json", "audio.wav"}
SKIP_SUFFIXES = {".jpg", ".jpeg", ".png", ".skill", ".pyc"}
SKIP_DIRS = {"screenshots", "__pycache__"}


def extract_supplementary(lesson_dir: Path) -> list[tuple[str, str]]:
    """Return [(filename, text)] for any docx/xlsx/csv files in the lesson folder."""
    results = []
    for path in sorted(lesson_dir.iterdir()):
        if path.is_dir() and path.name in SKIP_DIRS:
            continue
        if path.name in SKIP_FILES or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        text = None
        if path.suffix.lower() == ".docx":
            try:
                from docx import Document
                doc = Document(path)
                text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            except Exception as e:
                print(f"Warning: could not read {path.name}: {e}", file=sys.stderr)
        elif path.suffix.lower() in (".xlsx", ".xls"):
            try:
                import openpyxl
                wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
                rows = []
                for sheet in wb.worksheets:
                    rows.append(f"[Sheet: {sheet.title}]")
                    for row in sheet.iter_rows(values_only=True):
                        line = "\t".join("" if v is None else str(v) for v in row)
                        if line.strip():
                            rows.append(line)
                text = "\n".join(rows)
            except Exception as e:
                print(f"Warning: could not read {path.name}: {e}", file=sys.stderr)
        elif path.suffix.lower() == ".csv":
            try:
                import csv
                with path.open(newline="", encoding="utf-8-sig") as f:
                    text = "\n".join("\t".join(row) for row in csv.reader(f))
            except Exception as e:
                print(f"Warning: could not read {path.name}: {e}", file=sys.stderr)
        if text and text.strip():
            results.append((path.name, text.strip()))
    return results


def get_lesson_subdirs(folder: Path) -> list[Path]:
    """Return sorted subdirs that contain a transcript.txt — i.e. transcribed lessons."""
    return sorted(
        d for d in folder.iterdir()
        if d.is_dir() and (d / "transcript.txt").exists()
    )


def is_combined(folder: Path) -> bool:
    """True if folder contains lesson subdirs rather than a direct transcript.txt."""
    return not (folder / "transcript.txt").exists() and bool(get_lesson_subdirs(folder))


def load_combined_transcript(lesson_subdirs: list[Path]) -> str:
    parts = []
    for i, lesson_dir in enumerate(lesson_subdirs, 1):
        transcript = (lesson_dir / "transcript.txt").read_text(encoding="utf-8").strip()
        parts.append(f"=== Lesson {i}: {lesson_dir.name} ===\n\n{transcript}")
    return "\n\n".join(parts)


def load_combined_screenshots(lesson_subdirs: list[Path], max_n: int) -> list[Path]:
    """Sample up to max_n screenshots spread evenly across all lessons."""
    per_lesson = max(1, max_n // len(lesson_subdirs))
    result = []
    for lesson_dir in lesson_subdirs:
        screenshots_dir = lesson_dir / "screenshots"
        if screenshots_dir.exists():
            result.extend(sample_screenshots(screenshots_dir, per_lesson))
    # Final trim in case rounding pushed us over
    if len(result) > max_n:
        step = len(result) / max_n
        result = [result[int(i * step)] for i in range(max_n)]
    return result


def load_combined_supplementary(lesson_subdirs: list[Path]) -> list[tuple[str, str]]:
    """Collect supplementary files from all lesson subdirs, prefixed with lesson name."""
    results = []
    for lesson_dir in lesson_subdirs:
        for filename, text in extract_supplementary(lesson_dir):
            results.append((f"{lesson_dir.name}/{filename}", text))
    return results


def load_prompt(name: str) -> str:
    path = ROOT_DIR / "prompts" / name
    if not path.exists():
        raise FileNotFoundError(f"Prompt not found: {path}")
    return path.read_text(encoding="utf-8")


def build_skill_message(prompt_template: str, transcript: str, screenshots: list[Path], source_filename: str, max_width: int, supplementary: list[tuple[str, str]] | None = None) -> list[dict]:
    prompt_text = prompt_template.replace("{{TRANSCRIPT}}", transcript).replace("{{SOURCE_FILENAME}}", source_filename)
    content = [{"type": "text", "text": prompt_text}]

    if supplementary:
        content.append({
            "type": "text",
            "text": f"\n\nThe following {len(supplementary)} supplementary file(s) were provided alongside the video. Treat them as additional source material when generating the skill:\n"
        })
        for filename, text in supplementary:
            content.append({
                "type": "text",
                "text": f"\n--- {filename} ---\n{text}\n--- end of {filename} ---"
            })

    if screenshots:
        content.append({
            "type": "text",
            "text": f"\n\nHere are {len(screenshots)} screenshots sampled evenly from the lesson video:\n"
        })
        for i, img_path in enumerate(screenshots, 1):
            content.append({"type": "text", "text": f"Screenshot {i} of {len(screenshots)} ({img_path.stem}):"})
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": encode_image(img_path, max_width),
                },
            })

    content.append({"type": "text", "text": "\n\nNow generate the SKILL.md file exactly as specified above."})
    return content


def strip_code_fences(text: str) -> str:
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines)
    return text


def validate_skill(lesson_dir: Path) -> bool:
    """Run quick_validate.py from the vendored skill-creator toolkit."""
    if not VENDOR_DIR.exists():
        print("Warning: vendor/skill-creator/ not found. Run: bash scripts/fetch_skill_creator.sh", file=sys.stderr)
        return True  # Don't block pipeline if vendor scripts are missing

    # Import directly with vendor dir on sys.path
    if str(VENDOR_DIR) not in sys.path:
        sys.path.insert(0, str(VENDOR_DIR))

    from quick_validate import validate_skill as _validate
    valid, message = _validate(lesson_dir)
    if valid:
        print(f"==> Validation passed: {message}")
    else:
        print(f"Error: Validation failed: {message}", file=sys.stderr)
    return valid


def package_skill(lesson_dir: Path) -> Path | None:
    """Run package_skill.py from the vendored skill-creator toolkit."""
    if not VENDOR_DIR.exists():
        print("Warning: vendor/skill-creator/ not found. Skipping packaging.", file=sys.stderr)
        return None

    if str(VENDOR_DIR) not in sys.path:
        sys.path.insert(0, str(VENDOR_DIR))

    from package_skill import package_skill as _package
    result = _package(lesson_dir, lesson_dir)
    return result


def generate_evals(client, model: str, skill_content: str, lesson_dir: Path) -> None:
    """Generate evals.json using a second Claude API call. Best-effort — won't fail the pipeline."""
    try:
        evals_prompt = load_prompt("evals_prompt.txt")
    except FileNotFoundError:
        print("Warning: evals_prompt.txt not found. Skipping evals generation.", file=sys.stderr)
        return

    prompt_text = evals_prompt.replace("{{SKILL_CONTENT}}", skill_content)

    try:
        response = client.messages.create(
            model=model,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt_text}],
        )
        raw = response.content[0].text.strip()

        # Strip any accidental code fences
        raw = strip_code_fences(raw)
        # Strip json language hint if present
        raw = re.sub(r'^json\s*', '', raw, flags=re.IGNORECASE)

        evals_data = json.loads(raw)
        evals_path = lesson_dir / "evals.json"
        evals_path.write_text(json.dumps(evals_data, indent=2) + "\n", encoding="utf-8")
        print(f"==> evals.json written to {evals_path} ({len(evals_data.get('evals', []))} cases)")
    except Exception as e:
        print(f"Warning: Could not generate evals.json: {e}", file=sys.stderr)


def main():
    load_env()

    if len(sys.argv) < 2:
        print("Usage: build_skill.py <lesson-output-folder>", file=sys.stderr)
        sys.exit(1)

    lesson_dir = Path(sys.argv[1]).resolve()

    if not lesson_dir.is_dir():
        print(f"Error: not a directory: {lesson_dir}", file=sys.stderr)
        sys.exit(1)

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY is not set in environments/.env.local", file=sys.stderr)
        sys.exit(1)

    model = os.getenv("MODEL", "claude-sonnet-4-6")
    max_screenshots = int(os.getenv("MAX_SCREENSHOTS", "20"))
    screenshot_width = int(os.getenv("SCREENSHOT_WIDTH", "1280"))
    lesson_name = lesson_dir.name

    # --- Detect single vs combined mode ---
    if is_combined(lesson_dir):
        lesson_subdirs = get_lesson_subdirs(lesson_dir)
        print(f"==> Building combined skill for: {lesson_name} ({len(lesson_subdirs)} lessons)")
        for sub in lesson_subdirs:
            print(f"      - {sub.name}")

        transcript = load_combined_transcript(lesson_subdirs)
        screenshots = load_combined_screenshots(lesson_subdirs, max_screenshots)
        supplementary = load_combined_supplementary(lesson_subdirs)
        source_filename = lesson_name  # no .mp4 for combined
    else:
        transcript_path = lesson_dir / "transcript.txt"
        if not transcript_path.exists():
            print(
                f"Error: no transcript.txt in {lesson_dir} and no transcribed lesson subdirs found.\n"
                f"Run transcribe.sh first, or place transcribed lesson folders inside this directory.",
                file=sys.stderr,
            )
            sys.exit(1)

        print(f"==> Building skill for: {lesson_name}")
        transcript = transcript_path.read_text(encoding="utf-8").strip()
        if not transcript:
            print("Error: transcript.txt is empty", file=sys.stderr)
            sys.exit(1)

        screenshots_dir = lesson_dir / "screenshots"
        screenshots = sample_screenshots(screenshots_dir, max_screenshots) if screenshots_dir.exists() else []
        supplementary = extract_supplementary(lesson_dir)
        source_filename = lesson_name + ".mp4"

    print(f"==> Using {len(screenshots)} screenshots (max {max_screenshots})")
    if supplementary:
        print(f"==> Found {len(supplementary)} supplementary file(s): {', '.join(f for f, _ in supplementary)}")
    else:
        print("==> No supplementary files found")

    try:
        skill_prompt = load_prompt("skill_prompt.txt")
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        import anthropic
    except ImportError:
        print("Error: anthropic package not installed. Run: uv sync", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    # --- Phase 1: Generate SKILL.md ---
    print(f"==> Resizing screenshots to max {screenshot_width}px wide")
    message_content = build_skill_message(skill_prompt, transcript, screenshots, source_filename, screenshot_width, supplementary)

    print(f"==> Calling Claude API ({model}) for skill generation...")
    try:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            messages=[{"role": "user", "content": message_content}],
        )
    except anthropic.APIError as e:
        print(f"Error: Claude API call failed: {e}", file=sys.stderr)
        sys.exit(1)

    skill_content = strip_code_fences(response.content[0].text.strip())

    output_path = lesson_dir / "SKILL.md"
    output_path.write_text(skill_content + "\n", encoding="utf-8")
    print(f"==> SKILL.md written to {output_path}")

    # --- Phase 2: Validate ---
    print("==> Validating SKILL.md...")
    if not validate_skill(lesson_dir):
        sys.exit(1)

    # --- Phase 3: Package ---
    print("==> Packaging skill...")
    skill_file = package_skill(lesson_dir)
    if skill_file:
        print(f"==> Packaged: {skill_file}")

    # --- Phase 4: Generate evals.json (best-effort) ---
    print("==> Generating evals.json...")
    generate_evals(client, model, skill_content, lesson_dir)

    print(f"==> Done: {lesson_name}")


if __name__ == "__main__":
    main()
