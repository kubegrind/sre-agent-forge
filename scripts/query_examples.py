"""The named KQL and Logs Insights queries of the cloud monitoring skills."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KQL = ROOT / "skills/azure-incident-response/SKILL.md"
INSIGHTS = ROOT / "docs/overlays/aws-cloudwatch.md"


def named(block: str, mark: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for part in re.split(r"\n\s*\n", block.strip()):
        name, _, query = part.partition("\n")
        if not name.startswith(mark) or not query.strip() or name[len(mark) :] in found:
            raise ValueError(f"bad example {name!r}")
        found[name[len(mark) :]] = query.strip()
    return found


def kql() -> dict[str, str]:
    (block,) = re.findall(r"^```kusto\n(.*?)^```", KQL.read_text(encoding="utf-8"), re.M | re.S)
    return named(block, "// ")


def insights() -> dict[str, str]:
    (block,) = re.findall(r"^```\n(.*?)^```", INSIGHTS.read_text(encoding="utf-8"), re.M | re.S)
    return named(block, "# ")


if __name__ == "__main__":
    import json

    print(json.dumps(kql()))
