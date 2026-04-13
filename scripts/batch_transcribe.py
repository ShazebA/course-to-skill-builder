#!/usr/bin/env python3
"""
batch_transcribe.py — Run transcribe.sh on multiple videos, max 3 concurrent

Usage:
    uv run python scripts/batch_transcribe.py              # all *.mp4 in input/
    uv run python scripts/batch_transcribe.py input/       # all *.mp4 in a directory
    uv run python scripts/batch_transcribe.py input/a.mp4 input/b.mp4  # specific files

Each job streams its output to <output-dir>/transcribe.log.
Progress is printed to the terminal as jobs start and finish.
"""

import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

MAX_WORKERS = 3
ROOT_DIR = Path(__file__).parent.parent
TRANSCRIBE_SH = ROOT_DIR / "scripts" / "transcribe.sh"

print_lock = threading.Lock()


def log(msg: str) -> None:
    with print_lock:
        print(msg, flush=True)


def transcribe(mp4: Path, index: int, total: int) -> tuple[Path, bool]:
    # Derive output dir the same way transcribe.sh does: output/<stem>/
    lesson_name = mp4.stem
    output_dir = ROOT_DIR / "output" / lesson_name
    output_dir.mkdir(parents=True, exist_ok=True)
    log_path = output_dir / "transcribe.log"

    log(f"[{index}/{total}] Starting:  {mp4.name}")

    with log_path.open("w", encoding="utf-8") as log_file:
        result = subprocess.run(
            ["bash", str(TRANSCRIBE_SH), str(mp4)],
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )

    ok = result.returncode == 0
    status = "DONE" if ok else "FAIL"
    detail = "" if ok else f" — see {log_path.relative_to(ROOT_DIR)}"
    log(f"[{index}/{total}] {status}:     {mp4.name}{detail}")
    return mp4, ok


def resolve_videos(args: list[str]) -> list[Path]:
    if not args:
        return sorted((ROOT_DIR / "input").glob("*.mp4"))
    paths = [Path(a) for a in args]
    if len(paths) == 1 and paths[0].is_dir():
        return sorted(paths[0].glob("*.mp4"))
    return paths


def main():
    videos = resolve_videos(sys.argv[1:])

    if not videos:
        print("No .mp4 files found.")
        sys.exit(0)

    total = len(videos)
    print(f"==> Transcribing {total} video(s), {MAX_WORKERS} at a time\n")

    passed, failed = [], []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(transcribe, mp4, i, total): mp4
            for i, mp4 in enumerate(videos, 1)
        }
        for future in as_completed(futures):
            mp4, ok = future.result()
            (passed if ok else failed).append(mp4)

    print(f"\n==> {len(passed)}/{total} succeeded", end="")
    if failed:
        print(f", {len(failed)} failed:")
        for f in failed:
            print(f"      {f.name}")
        sys.exit(1)
    else:
        print()


if __name__ == "__main__":
    main()
