#!/usr/bin/env python3
"""
build_skill.py — Step 2 of the Course Skill Builder pipeline

Usage:
    uv run python scripts/build_skill.py output/lesson-01/

Reads transcript.txt and screenshots/ from the lesson folder,
calls Claude API (with vision), and writes SKILL.md.
"""

import base64
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def load_env():
    root = Path(__file__).parent.parent
    local_env = root / "environments" / ".env.local"
    if local_env.exists():
        load_dotenv(local_env)
    else:
        load_dotenv(root / ".env")


def sample_screenshots(screenshots_dir: Path, max_n: int) -> list[Path]:
    files = sorted(screenshots_dir.glob("*.jpg"))
    if not files:
        return []
    if len(files) <= max_n:
        return files
    step = len(files) / max_n
    return [files[int(i * step)] for i in range(max_n)]


def encode_image(path: Path) -> str:
    return base64.standard_b64encode(path.read_bytes()).decode("utf-8")


def load_prompt_template() -> str:
    prompt_path = Path(__file__).parent.parent / "prompts" / "skill_prompt.txt"
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt template not found: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8")


def build_message_content(prompt_template: str, transcript: str, screenshots: list[Path]) -> list[dict]:
    content = []

    # Inject transcript into the prompt template
    prompt_text = prompt_template.replace("{{TRANSCRIPT}}", transcript)
    content.append({"type": "text", "text": prompt_text})

    # Interleave screenshots
    if screenshots:
        content.append({
            "type": "text",
            "text": f"\n\nHere are {len(screenshots)} screenshots sampled evenly from the lesson video:\n"
        })
        for i, img_path in enumerate(screenshots, 1):
            content.append({
                "type": "text",
                "text": f"Screenshot {i} of {len(screenshots)} ({img_path.stem}):"
            })
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": encode_image(img_path),
                },
            })

    content.append({
        "type": "text",
        "text": "\n\nNow generate the SKILL.md file exactly as specified above."
    })

    return content


def main():
    load_env()

    if len(sys.argv) < 2:
        print("Usage: build_skill.py <lesson-output-folder>", file=sys.stderr)
        sys.exit(1)

    lesson_dir = Path(sys.argv[1]).resolve()

    if not lesson_dir.is_dir():
        print(f"Error: not a directory: {lesson_dir}", file=sys.stderr)
        sys.exit(1)

    transcript_path = lesson_dir / "transcript.txt"
    if not transcript_path.exists():
        print(f"Error: transcript.txt not found in {lesson_dir}", file=sys.stderr)
        sys.exit(1)

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY is not set in .env", file=sys.stderr)
        sys.exit(1)

    model = os.getenv("MODEL", "claude-sonnet-4-6")
    max_screenshots = int(os.getenv("MAX_SCREENSHOTS", "20"))
    lesson_name = lesson_dir.name

    print(f"==> Building skill for: {lesson_name}")

    transcript = transcript_path.read_text(encoding="utf-8").strip()
    if not transcript:
        print("Error: transcript.txt is empty", file=sys.stderr)
        sys.exit(1)

    screenshots_dir = lesson_dir / "screenshots"
    screenshots = sample_screenshots(screenshots_dir, max_screenshots) if screenshots_dir.exists() else []
    print(f"==> Using {len(screenshots)} screenshots (max {max_screenshots})")

    try:
        prompt_template = load_prompt_template()
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Lazy import so startup errors are clear
    try:
        import anthropic
    except ImportError:
        print("Error: anthropic package not installed. Run: uv sync", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    message_content = build_message_content(prompt_template, transcript, screenshots)

    print(f"==> Calling Claude API ({model})...")
    try:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            messages=[{"role": "user", "content": message_content}],
        )
    except anthropic.APIError as e:
        print(f"Error: Claude API call failed: {e}", file=sys.stderr)
        sys.exit(1)

    skill_content = response.content[0].text.strip()

    # Strip accidental code fences if Claude wrapped the output
    if skill_content.startswith("```"):
        lines = skill_content.splitlines()
        # Remove first and last fence lines
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        skill_content = "\n".join(lines)

    output_path = lesson_dir / "SKILL.md"
    output_path.write_text(skill_content + "\n", encoding="utf-8")
    print(f"==> SKILL.md written to {output_path}")


if __name__ == "__main__":
    main()
