"""The Signals table of a guide, used by the offline scenarios and the live tests."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def signals(guide: str) -> list[tuple[list[str], str]]:
    text = (ROOT / guide).read_text(encoding="utf-8")
    section = re.search(r"^## Signals\n(.*?)(?=^## )", text, re.M | re.S)[1]
    rows = []
    for line in section.splitlines():
        cells = re.split(r"(?<!\\)\|", line.strip())
        if len(cells) == 5 and "`" in cells[1]:
            patterns = re.findall(r"`([^`]+)`", cells[1].replace("\\|", "|"))
            rows.append((patterns, cells[2].strip()))
    return rows


def classify(guide: str, evidence: str) -> list[str]:
    return [
        cause
        for patterns, cause in signals(guide)
        if any(re.search(pattern, evidence) for pattern in patterns)
    ]
