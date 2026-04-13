#!/usr/bin/env python3
"""
agent.py — Interactive Claude agent powered by your generated skills

Usage:
    uv run python scripts/agent.py output/

Scans output/ for SKILL.md files, builds a skill index, then runs an
interactive chat loop where Claude can read full skill content on demand.
"""

import os
import sys
import zipfile
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent

READ_SKILL_TOOL = {
    "name": "read_skill",
    "description": (
        "Read the full content of a skill by name. Use this when you need "
        "the detailed steps, examples, or pitfalls for a specific skill."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "skill_name": {
                "type": "string",
                "description": "The skill name exactly as listed in the skill index (kebab-case).",
            }
        },
        "required": ["skill_name"],
    },
}


def load_env():
    local_env = ROOT_DIR / "environments" / ".env.local"
    if local_env.exists():
        load_dotenv(local_env)
    else:
        load_dotenv(ROOT_DIR / ".env")


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Return (frontmatter_dict, body) from a SKILL.md string."""
    if not text.startswith("---"):
        return {}, text
    end = text.index("---", 3)
    fm = yaml.safe_load(text[3:end]) or {}
    body = text[end + 3:].strip()
    return fm, body


def load_skill_index(output_dir: Path) -> list[dict]:
    """Return a list of {name, description, path} for every SKILL.md found."""
    skills = []

    # Loose SKILL.md files inside lesson subdirectories
    for skill_md in sorted(output_dir.glob("*/SKILL.md")):
        text = skill_md.read_text(encoding="utf-8")
        fm, _ = parse_frontmatter(text)
        name = fm.get("name", "")
        description = fm.get("description", "")
        if name:
            skills.append({"name": name, "description": description, "path": skill_md})

    # Also check inside .skill ZIP archives for any lesson that lacks a loose SKILL.md
    found_names = {s["name"] for s in skills}
    for skill_zip in sorted(output_dir.glob("**/*.skill")):
        try:
            with zipfile.ZipFile(skill_zip) as z:
                skill_md_entries = [n for n in z.namelist() if n.endswith("SKILL.md")]
                if not skill_md_entries:
                    continue
                text = z.read(skill_md_entries[0]).decode("utf-8")
                fm, _ = parse_frontmatter(text)
                name = fm.get("name", "")
                if name and name not in found_names:
                    skills.append({"name": name, "description": fm.get("description", ""), "path": skill_zip})
                    found_names.add(name)
        except zipfile.BadZipFile:
            continue

    return skills


def read_skill_content(skill_name: str, index: list[dict]) -> str:
    """Return full SKILL.md text for the given skill name (fuzzy match)."""
    # Exact match first
    for skill in index:
        if skill["name"] == skill_name:
            path = skill["path"]
            if path.suffix == ".skill":
                with zipfile.ZipFile(path) as z:
                    entry = next(n for n in z.namelist() if n.endswith("SKILL.md"))
                    return z.read(entry).decode("utf-8")
            return path.read_text(encoding="utf-8")

    # Partial match fallback
    matches = [s for s in index if skill_name.lower() in s["name"].lower()]
    if len(matches) == 1:
        return read_skill_content(matches[0]["name"], index)
    if len(matches) > 1:
        names = ", ".join(m["name"] for m in matches)
        return f"Multiple skills match '{skill_name}': {names}. Please be more specific."

    return f"Skill '{skill_name}' not found. Available skills: {', '.join(s['name'] for s in index)}"


def build_system_prompt(index: list[dict]) -> str:
    lines = [
        "You are a knowledgeable assistant trained on a structured course. "
        "When the user asks how to do something, identify the most relevant skill "
        "and call read_skill to load its full content before responding. "
        "Always ground your answers in the actual skill steps and examples.\n",
        "Available skills:",
    ]
    for skill in index:
        desc = skill["description"] or "(no description)"
        lines.append(f"  - {skill['name']}: {desc}")
    return "\n".join(lines)


def chat(client, model: str, messages: list, index: list[dict]) -> str:
    """Send messages, handle tool calls, return final text response."""
    while True:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            tools=[READ_SKILL_TOOL],
            messages=messages,
        )

        # Collect any text from this turn
        text_parts = [b.text for b in response.content if b.type == "text"]

        if response.stop_reason != "tool_use":
            return "\n".join(text_parts)

        # Process tool calls
        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            skill_name = block.input.get("skill_name", "")
            result = read_skill_content(skill_name, index)
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result,
            })
        messages.append({"role": "user", "content": tool_results})


def main():
    load_env()

    if len(sys.argv) < 2:
        print("Usage: agent.py <output-directory>", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(sys.argv[1]).resolve()
    if not output_dir.is_dir():
        print(f"Error: not a directory: {output_dir}", file=sys.stderr)
        sys.exit(1)

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY not set in environments/.env.local", file=sys.stderr)
        sys.exit(1)

    model = os.getenv("MODEL", "claude-sonnet-4-6")

    index = load_skill_index(output_dir)
    if not index:
        print(f"No skills found in {output_dir}. Run build_skill.py first.", file=sys.stderr)
        sys.exit(1)

    print(f"Loaded {len(index)} skill(s). Type your question or 'quit' to exit.\n")

    try:
        import anthropic
    except ImportError:
        print("Error: anthropic package not installed. Run: uv sync", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    system_prompt = build_system_prompt(index)
    messages = []

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_input:
            continue
        if user_input.lower() in {"quit", "exit", "q"}:
            break

        messages.append({"role": "user", "content": user_input})

        try:
            reply = chat(client, model, messages, index)
        except anthropic.APIError as e:
            print(f"API error: {e}", file=sys.stderr)
            messages.pop()  # Remove the failed user message
            continue

        messages.append({"role": "assistant", "content": reply})
        print(f"\nAssistant: {reply}\n")


if __name__ == "__main__":
    main()
