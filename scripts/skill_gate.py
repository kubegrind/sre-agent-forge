"""Checks that a skill must pass before it is installed.

`static_problems` needs no network and always runs. `scan` runs SkillSpector; its findings are
compared with the findings a person reviewed and recorded in skills/upstream.lock.json. A clean
scan is not proof that a skill is safe.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

Files = dict[str, bytes]

# The release of the commit below. The validator requires it in every review of the lock file, so
# a new scanner needs new reviews.
SKILLSPECTOR_VERSION = "2.13.7"
SKILLSPECTOR = (
    "git+https://github.com/NVIDIA/SkillSpector.git@c323ad4c43e3c8f2de051572cc25b2711d11e648"
)
SCAN_TIMEOUT_SECONDS = 300
BLOCKING = ("HIGH", "CRITICAL")
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FRONT_MATTER = re.compile(r"---\r?\n(.*?)\r?\n---\r?\n", re.S)
# Tools a skill must not pre-approve: a skill can otherwise skip the permission prompt.
DANGEROUS_TOOL = re.compile(
    r"(?<![\w-])(?:Bash|PowerShell|Write|Edit|MultiEdit|NotebookEdit|WebFetch|Agent|Task)(?![\w-])"
    r"|(?<![\w-])\*(?![\w-])|mcp__[\w-]+__\*"
)
# !`command` in SKILL.md runs the command while the skill loads.
INJECTED_COMMAND = re.compile(r"(?:^|\s)!`[^`\n]+`|^```!", re.M)
# Zero-width, bidirectional and tag characters, as numbers so that this file holds none of them.
HIDDEN_RANGES = (
    (0x200B, 0x200B),
    (0x200E, 0x200F),
    (0x202A, 0x202E),
    (0x2060, 0x2064),
    (0x2066, 0x2069),
    (0xE0000, 0xE007F),
)
HIDDEN = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in HIDDEN_RANGES) + "]")
LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s*(```|~~~).*?^\s*\1\s*$", re.M | re.S)
TEXT_SUFFIXES = {".md", ".txt", ".py", ".sh", ".ps1", ".js", ".json", ".yaml", ".yml", ".toml"}


def front_matter_value(text: str, key: str) -> str | None:
    """The raw value of a top-level key, including its indented continuation lines."""
    match = re.search(rf"^{re.escape(key)}:(.*(?:\n(?:[ \t]+.*|[ \t]*-.*|))*)", text, re.M)
    return match[1].strip() if match else None


def static_problems(name: str, files: Files) -> list[str]:
    problems = []
    if not NAME.fullmatch(name):
        problems.append("invalid skill name")
    try:
        text = files["SKILL.md"].decode("utf-8")
    except KeyError:
        return [*problems, "SKILL.md not found"]
    except UnicodeDecodeError:
        return [*problems, "SKILL.md is not UTF-8"]
    match = FRONT_MATTER.match(text)
    if not match:
        return [*problems, "SKILL.md has no frontmatter"]
    front = match[1].replace("\r\n", "\n")
    if (front_matter_value(front, "name") or "").strip("'\"") != name:
        problems.append("the name in SKILL.md differs from the lock file")
    if not front_matter_value(front, "description"):
        problems.append("SKILL.md has no description")
    dangerous = DANGEROUS_TOOL.search(front_matter_value(front, "allowed-tools") or "")
    if dangerous:
        problems.append(f"allowed-tools pre-approves {dangerous[0]}")
    if re.search(r"^hooks:", front, re.M):
        problems.append("SKILL.md defines hooks")
    if INJECTED_COMMAND.search(text):
        problems.append("SKILL.md runs a command while loading")
    for inner, content in files.items():
        if Path(inner).suffix.lower() in TEXT_SUFFIXES:
            hidden = HIDDEN.search(content.decode("utf-8", "replace"))
            if hidden:
                problems.append(f"{inner}: hidden character U+{ord(hidden[0]):04X}")
    return problems


def link_problems(files: Files) -> list[str]:
    """Links in a skill that leave its folder or point at nothing once it is installed."""
    problems = []
    for inner, content in files.items():
        if not inner.endswith(".md"):
            continue
        text = FENCE.sub("", content.decode("utf-8", "replace"))
        text = re.sub(r"(?<!\[)`[^`\n]*`(?!\])", "", text)
        for target in LINK.findall(text):
            path = unquote(target.split("#")[0])
            if not path or re.match(r"[a-z][a-z0-9+.-]*:|<", path, re.I):
                continue
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(inner), path))
            if path.startswith("/") or resolved == ".." or resolved.startswith("../"):
                problems.append(f"{inner}: link leaves the skill: {path}")
            elif resolved != "." and not any(
                name == resolved or name.startswith(f"{resolved}/") for name in files
            ):
                problems.append(f"{inner}: broken link: {path}")
    return problems


def uvx() -> str:
    executable = shutil.which("uvx")
    if not executable:
        raise FileNotFoundError("uvx not found. Install uv: https://docs.astral.sh/uv/")
    return executable


def tool_environment() -> dict[str, str]:
    # UV_PYTHON would override the Python version these tools need.
    env = {key: value for key, value in os.environ.items() if key != "UV_PYTHON"}
    return {**env, "PYTHONUTF8": "1"}


def scan(folder: Path) -> dict:
    """Run SkillSpector without an LLM, and return its report."""
    command = [uvx(), "-q", "--python", "3.13", "--from", SKILLSPECTOR, "skillspector"]
    result = subprocess.run(  # noqa: S603 - fixed command
        [*command, "scan", str(folder), "--no-llm", "--format", "json"],
        capture_output=True,
        encoding="utf-8",
        env=tool_environment(),
        timeout=SCAN_TIMEOUT_SECONDS,
        check=False,
    )
    try:
        report = json.loads(result.stdout)
        report["risk_assessment"]["severity"]
        report["issues"]
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(f"SkillSpector gave no report: {result.stderr[-300:]}") from exc
    return report


def summarize(report: dict) -> dict:
    """The part of a report that is recorded in the lock file."""
    risk = report["risk_assessment"]
    findings = Counter(f"{issue['severity']}:{issue['id']}" for issue in report["issues"])
    return {
        "score": risk["score"],
        "severity": risk["severity"],
        "findings": dict(sorted(findings.items())),
    }


def scan_problems(summary: dict, entry: dict) -> list[str]:
    """Findings that nobody reviewed, and blocking findings without a recorded exception."""
    security = entry["security"]
    # A skill that waits for its review has no recorded findings.
    reviewed = security.get("findings", {})
    problems = [
        f"{finding} found {count} times, {reviewed.get(finding, 0)} reviewed"
        for finding, count in summary["findings"].items()
        if count > reviewed.get(finding, 0)
    ]
    blocking = any(finding.startswith(BLOCKING) for finding in summary["findings"])
    if (blocking or summary["severity"] in BLOCKING) and not security.get("exception"):
        problems.append(f"{summary['severity']} risk without a recorded exception")
    return problems


def lock_problems(entry: dict) -> list[str]:
    """Why a lock entry may not be installed, from its recorded review."""
    security = entry.get("security", {})
    if security.get("status") != "approved":
        return [f"security status is {security.get('status', 'missing')!r}, not 'approved'"]
    if not {"severity", "findings", "score"} <= security.keys():
        return ["no recorded scan"]
    return scan_problems(security, entry)
