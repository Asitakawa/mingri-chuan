"""Verify the untracked pre-development baseline. Never regenerate it from the working tree."""
from pathlib import Path
from hashlib import sha256
import json
import sys

project = Path(__file__).resolve().parents[1]
repo = project.parent
baseline = json.loads((project / ".local/legacy-baseline.json").read_text(encoding="utf-8-sig"))
bad = 0
for name, expected in baseline.items():
    path = (repo / name).resolve()
    if not path.is_relative_to(repo) or not path.is_file():
        print("Missing or outside repository:", name)
        bad += 1
    elif sha256(path.read_bytes()).hexdigest() != expected:
        print("Changed:", name)
        bad += 1
print(f"Legacy baseline: {len(baseline)-bad}/{len(baseline)} files match. Differences: {bad}.")
sys.exit(1 if bad else 0)
