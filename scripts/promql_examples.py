"""The named PromQL examples of the observability skills."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = (
    "alert-investigation",
    "host-metrics",
    "incident-metrics-correlation",
    "kubernetes-metrics",
    "latency-investigation",
)


def examples(skill: str) -> dict[str, str]:
    """Each example is a comment with its name, followed by the query."""
    text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
    found: dict[str, str] = {}
    for block in re.findall(r"^```promql\n(.*?)^```", text, re.M | re.S):
        for part in re.split(r"\n\s*\n", block.strip()):
            name, _, query = part.partition("\n")
            if not name.startswith("# ") or not query.strip() or name[2:] in found:
                raise ValueError(f"{skill}: bad example {name!r}")
            found[name[2:]] = query.strip()
    return found


def all_examples() -> dict[str, str]:
    return {f"{s}/{name}": query for s in SKILLS for name, query in examples(s).items()}
