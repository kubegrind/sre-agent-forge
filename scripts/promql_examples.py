"""The named PromQL examples of the observability skills."""

from __future__ import annotations

import re
from pathlib import Path

from query_examples import named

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
        for name, query in named(block, "# ").items():
            if name in found:
                raise ValueError(f"{skill}: bad example {name!r}")
            found[name] = query
    return found


def all_examples() -> dict[str, str]:
    return {f"{s}/{name}": query for s in SKILLS for name, query in examples(s).items()}
