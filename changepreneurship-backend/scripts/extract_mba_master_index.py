"""Build the packaged private MBA concept index from the supplied source brief.

Usage:
  python scripts/extract_mba_master_index.py <goal-objective.md> <output.json>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def build(source: Path) -> list[dict]:
    content = source.read_text(encoding="utf-8")
    master = content.split("## What this list does and does not contain", 1)[0]
    discipline = None
    subdiscipline = None
    seen: set[tuple[str, str]] = set()
    concepts: list[dict] = []
    for line in master.splitlines():
        heading = re.match(r"^## (\d+)\. (.+)$", line)
        if heading:
            discipline = heading.group(2).strip()
            subdiscipline = None
            continue
        subheading = re.match(r"^### (.+)$", line)
        if subheading:
            subdiscipline = subheading.group(1).strip()
            continue
        bullet = re.match(r"^\* (.+)$", line)
        if not bullet or not discipline:
            continue
        concept = bullet.group(1).strip()
        key = (discipline, concept.lower())
        if key in seen:
            continue
        seen.add(key)
        concepts.append({
            "id": f"{slug(discipline)}__{slug(concept)}",
            "concept": concept,
            "discipline": discipline,
            "subdiscipline": subdiscipline,
            "definition": None,
            "formula": None,
            "diagnostic_question": f"What evidence makes {concept.lower()} relevant to this venture decision?",
            "venture_phase": None,
            "example": None,
            "prerequisites": [],
            "related_concepts": [],
        })
    return concepts


if __name__ == "__main__":
    source_path, output_path = map(Path, sys.argv[1:3])
    output_path.write_text(json.dumps(build(source_path), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
