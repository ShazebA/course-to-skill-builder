#!/usr/bin/env python3
"""
synthesize_skill.py — Generate a new skill by combining existing skills

Usage:
    # From specific skill folders
    uv run python scripts/synthesize_skill.py output/lesson-a/ output/lesson-b/ --output output/combined/

    # From a parent folder (uses all subfolders that contain SKILL.md)
    uv run python scripts/synthesize_skill.py output/module-1/ --output output/module-1-combined/

Reads SKILL.md from each source, sends them all to Claude, and generates
a new synthesized SKILL.md. Validates, packages, and generates evals.json.
"""

import os
import sys
import zipfile
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent
VENDOR_DIR = ROOT_DIR / "vendor" / "skill-creator"

# Re-use helpers from build_skill
sys.path.insert(0, str(Path(__file__).parent))
from build_skill import (
    load_env,
    load_prompt,
    strip_code_fences,
    validate_skill,
    package_skill,
    generate_evals,
)


def read_skill_md(path: Path) -> str | None:
    """Read SKILL.md from a folder or a .skill ZIP."""
    if path.is_dir():
        skill_md = path / "SKILL.md"
        if skill_md.exists():
            return skill_md.read_text(encoding="utf-8")
    elif path.suffix == ".skill":
        try:
            with zipfile.ZipFile(path) as z:
                entries = [n for n in z.namelist() if n.endswith("SKILL.md")]
                if entries:
                    return z.read(entries[0]).decode("utf-8")
        except zipfile.BadZipFile:
            pass
    return None


def resolve_sources(args: list[str]) -> list[tuple[str, str]]:
    """
    Return [(label, skill_md_text), ...] from the given paths.
    If a single directory is given and contains no SKILL.md itself but has
    subdirs with SKILL.md, treat those subdirs as the sources.
    """
    paths = [Path(a) for a in args]

    # Expand a single parent folder into its skill-bearing children
    if len(paths) == 1 and paths[0].is_dir() and not (paths[0] / "SKILL.md").exists():
        children = sorted(
            d for d in paths[0].iterdir()
            if d.is_dir() and (d / "SKILL.md").exists()
        )
        if children:
            paths = children

    sources = []
    for path in paths:
        text = read_skill_md(path)
        if text:
            sources.append((path.name, text))
        else:
            print(f"Warning: no SKILL.md found in {path} — skipping", file=sys.stderr)

    return sources


def build_synthesis_message(prompt_template: str, sources: list[tuple[str, str]]) -> list[dict]:
    skills_block = "\n\n".join(
        f"--- Skill {i}: {label} ---\n{text}\n--- end of {label} ---"
        for i, (label, text) in enumerate(sources, 1)
    )
    source_names = ", ".join(label for label, _ in sources)

    prompt_text = (
        prompt_template
        .replace("{{SKILL_COUNT}}", str(len(sources)))
        .replace("{{SKILLS}}", skills_block)
        .replace("{{SOURCE_NAMES}}", source_names)
    )
    return [{"role": "user", "content": prompt_text}]


def main():
    load_env()

    args = sys.argv[1:]
    output_flag = None

    # Parse --output / -o
    if "--output" in args:
        idx = args.index("--output")
        output_flag = args[idx + 1]
        args = args[:idx] + args[idx + 2:]
    elif "-o" in args:
        idx = args.index("-o")
        output_flag = args[idx + 1]
        args = args[:idx] + args[idx + 2:]

    if not args or not output_flag:
        print(
            "Usage: synthesize_skill.py <source> [<source> ...] --output <output-folder>\n"
            "  source: a skill folder (with SKILL.md), a .skill file, or a parent folder\n"
            "          containing skill subfolders",
            file=sys.stderr,
        )
        sys.exit(1)

    output_dir = Path(output_flag).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY is not set in environments/.env.local", file=sys.stderr)
        sys.exit(1)

    model = os.getenv("MODEL", "claude-sonnet-4-6")

    sources = resolve_sources(args)
    if len(sources) < 2:
        print(f"Error: need at least 2 skills to synthesize (found {len(sources)})", file=sys.stderr)
        sys.exit(1)

    print(f"==> Synthesizing {len(sources)} skill(s) → {output_dir.name}")
    for label, _ in sources:
        print(f"      - {label}")

    try:
        synthesis_prompt = load_prompt("synthesis_prompt.txt")
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        import anthropic
    except ImportError:
        print("Error: anthropic package not installed. Run: uv sync", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    messages = build_synthesis_message(synthesis_prompt, sources)

    # --- Phase 1: Synthesize ---
    print(f"==> Calling Claude API ({model}) for skill synthesis...")
    try:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            messages=messages,
        )
    except anthropic.APIError as e:
        print(f"Error: Claude API call failed: {e}", file=sys.stderr)
        sys.exit(1)

    skill_content = strip_code_fences(response.content[0].text.strip())
    output_path = output_dir / "SKILL.md"
    output_path.write_text(skill_content + "\n", encoding="utf-8")
    print(f"==> SKILL.md written to {output_path}")

    # --- Phase 2: Validate ---
    print("==> Validating SKILL.md...")
    if not validate_skill(output_dir):
        sys.exit(1)

    # --- Phase 3: Package ---
    print("==> Packaging skill...")
    skill_file = package_skill(output_dir)
    if skill_file:
        print(f"==> Packaged: {skill_file}")

    # --- Phase 4: Evals (best-effort) ---
    print("==> Generating evals.json...")
    generate_evals(client, model, skill_content, output_dir)

    print(f"==> Done: {output_dir.name}")


if __name__ == "__main__":
    main()
