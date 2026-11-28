"""Structural checks for skills, agents, the MCP catalog, example configs and local links.

Run: uv run --no-project --with pyyaml==6.0.4 python scripts/validate_repo.py
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

import yaml

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
BUILTIN_TOOLS = {"Read", "Grep", "Glob", "Bash", "Skill", "Edit", "Write"}
SKILL_SECTIONS = ("When to Use", "When Not to Use")
AGENT_SECTIONS = ("Workflow", "Boundaries", "Output Format", "Skills")
MCP_AGENT_SECTIONS = ("MCP Servers", "Permissions", "Escalation")
CATALOG_SECTIONS = (
    "Repository",
    "Installation",
    "Configuration",
    "Authentication",
    "Capabilities",
    "Permissions",
    "Security",
    "Related agents",
    "Related skills",
)
MCP_TOOL = re.compile(r"mcp__([a-z0-9-]+)__([a-z0-9_]+)")
# Verbs that mark a tool as mutating. "aws___run_script" can call any AWS API.
WRITE_WORD = re.compile(
    r"(?:^|_)(?:create|update|delete|write|run|sync|apply|patch|merge|push|exec|execute|add|"
    r"remove|set|restart|scale|deploy|rollback)(?:_|$)"
)
LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s*(```|~~~).*?^\s*\1\s*$", re.M | re.S)
SECRET_KEY = re.compile(r"token|secret|password|authorization|_key$|pat$", re.I)
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", ".pytest_cache", ".ruff_cache"}


def front_matter(path: Path, errors: list[str]) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not match:
        errors.append(f"{path}: missing frontmatter")
        return {}, text
    try:
        data = yaml.safe_load(match[1])
    except yaml.YAMLError as exc:
        errors.append(f"{path}: invalid frontmatter YAML: {str(exc).splitlines()[0]}")
        return {}, match[2]
    if not isinstance(data, dict):
        errors.append(f"{path}: frontmatter must be a mapping")
        return {}, match[2]
    return data, match[2]


def check_identity(path: Path, expected: str, data: dict, errors: list[str]) -> None:
    if data.get("name") != expected or not NAME.fullmatch(expected):
        errors.append(f"{path}: name must be kebab-case and equal {expected!r}")
    description = data.get("description")
    if not isinstance(description, str) or len(description) < 40:
        errors.append(f"{path}: description is missing or too short")
    elif len(description) > 1024:
        errors.append(f"{path}: description exceeds 1024 characters")


def check_sections(path: Path, body: str, sections: tuple[str, ...], errors: list[str]) -> None:
    headings = set(re.findall(r"^## (.+?)\s*$", body, re.M))
    for section in sections:
        if section not in headings:
            errors.append(f"{path}: missing section '## {section}'")


def check_skills(root: Path, errors: list[str]) -> set[str]:
    skills: set[str] = set()
    index = (root / "skills/README.md").read_text(encoding="utf-8")
    for folder in sorted(path for path in (root / "skills").iterdir() if path.is_dir()):
        path = folder / "SKILL.md"
        if not path.is_file():
            errors.append(f"{folder}: missing SKILL.md")
            continue
        skills.add(folder.name)
        data, body = front_matter(path, errors)
        check_identity(path, folder.name, data, errors)
        check_sections(path, body, SKILL_SECTIONS, errors)
        if not re.search(rf"^- {re.escape(folder.name)},", index, re.M):
            errors.append(f"skills/README.md: {folder.name} is not listed")
    return skills


def kubernetes_tools(root: Path) -> set[str]:
    """Tool functions are the ones decorated with @server.tool(...)."""
    path = root / "mcp/custom/kubernetes-mcp/src/kubernetes_mcp/server.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and any(
            isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "tool"
            for d in node.decorator_list
        )
    }


def check_agents(root: Path, skills: set[str], servers: set[str], errors: list[str]) -> None:
    index = (root / "agents/README.md").read_text(encoding="utf-8")
    known_kubernetes = kubernetes_tools(root)
    for path in sorted((root / ".claude/agents").glob("*.md")):
        data, body = front_matter(path, errors)
        check_identity(path, path.stem, data, errors)
        check_sections(path, body, AGENT_SECTIONS, errors)
        if f"`{path.stem}`" not in index:
            errors.append(f"agents/README.md: {path.stem} is not listed")
        tools = data.get("tools")
        if not isinstance(tools, list) or not tools:
            errors.append(f"{path}: tools must be a non-empty list")
            continue
        used: set[str] = set()
        for tool in tools:
            match = MCP_TOOL.fullmatch(str(tool))
            if tool in BUILTIN_TOOLS:
                continue
            if not match:
                errors.append(f"{path}: {tool!r} is not a known tool or mcp__<server>__<tool>")
                continue
            server, name = match.groups()
            used.add(server)
            if server not in servers:
                errors.append(f"{path}: server {server!r} is not in the example config")
            if server == "kubernetes-mcp" and name not in known_kubernetes:
                errors.append(f"{path}: kubernetes-mcp has no tool {name!r}")
            if WRITE_WORD.search(name):
                errors.append(f"{path}: {tool} looks like a write tool")
        if len(tools) != len(set(map(str, tools))):
            errors.append(f"{path}: duplicate tools")
        if used:
            check_sections(path, body, MCP_AGENT_SECTIONS, errors)
        section = re.search(r"^## MCP Servers\n(.*?)(?=^## )", body, re.M | re.S)
        for server in used:
            if section and f"`{server}`" not in section[1]:
                errors.append(f"{path}: MCP Servers section does not mention {server}")
        section = re.search(r"^## Skills\n(.*)", body, re.M | re.S)
        for line in section[1].splitlines() if section else []:
            # Only the part before the dash names skills: - `a` / `b` (description)
            for name in re.findall(r"`([a-z0-9-]+)`", line.split("—")[0]):
                if name not in skills:
                    errors.append(f"{path}: unknown skill {name!r}")


def check_catalog(root: Path, skills: set[str], errors: list[str]) -> None:
    index = (root / "mcp/catalog/README.md").read_text(encoding="utf-8")
    agents = {path.stem for path in (root / ".claude/agents").glob("*.md")}
    for path in sorted((root / "mcp/catalog").glob("*.md")):
        if path.name == "README.md":
            continue
        body = path.read_text(encoding="utf-8")
        check_sections(path, body, CATALOG_SECTIONS, errors)
        if "**Status:**" not in body:
            errors.append(f"{path}: missing **Status:**")
        if f"({path.name})" not in index:
            errors.append(f"mcp/catalog/README.md: {path.name} is not listed")
        for heading, known in (("Related agents", agents), ("Related skills", skills)):
            section = re.search(rf"^## {heading}\n(.*?)(?=^## |\Z)", body, re.M | re.S)
            for name in re.findall(r"`([a-z0-9-]+)`", section[1] if section else ""):
                if name not in known:
                    errors.append(f"{path}: {heading}: unknown {name!r}")


def check_configs(root: Path, errors: list[str]) -> set[str]:
    path = root / "mcp/configs/claude-code.example.json"
    try:
        servers = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
    except (ValueError, KeyError) as exc:
        errors.append(f"{path}: invalid config: {exc!r}")
        return set()
    documented = set(
        re.findall(r"^([A-Z][A-Z0-9_]*)=", (path.parent / "env.example").read_text("utf-8"), re.M)
    )
    for variable in set(re.findall(r"\$\{([A-Z0-9_]+)", json.dumps(servers))):
        if variable not in documented:
            errors.append(f"{path}: {variable} is not in env.example")
    for name, server in servers.items():
        for key, value in {**server.get("env", {}), **server.get("headers", {})}.items():
            if SECRET_KEY.search(key) and not re.fullmatch(r"(?:Bearer )?\$\{\w+\}", value):
                errors.append(f"{path}: {name}.{key} must be a variable reference")
        if any(arg.endswith("@latest") for arg in server.get("args", [])):
            errors.append(f"{path}: {name} must pin a version")
    for line in (path.parent / "env.example").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and not re.fullmatch(r"[A-Z][A-Z0-9_]*=", line):
            errors.append(f"env.example: {line.split('=')[0]} must have no value")
    return set(servers)


def check_links(root: Path, errors: list[str]) -> None:
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root)
        if SKIP_DIRS & set(relative.parts) or relative.parts[:2] == (".claude", "skills"):
            continue
        text = FENCE.sub("", path.read_text(encoding="utf-8"))
        for target in LINK.findall(re.sub(r"`[^`\n]*`", "", text)):
            if re.match(r"[a-z][a-z0-9+.-]*:|#", target):
                continue
            if not (path.parent / unquote(target.split("#")[0])).exists():
                errors.append(f"{relative}: broken link {target}")
        if relative.parts[0] in ("docs", "mcp") or len(relative.parts) == 1:
            if re.search(r"pip3? install[^\n]*--break-system-packages", text):
                errors.append(f"{relative}: uses --break-system-packages")


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    skills = check_skills(root, errors)
    servers = check_configs(root, errors)
    check_agents(root, skills, servers, errors)
    check_catalog(root, skills, errors)
    check_links(root, errors)
    return [error.replace(str(root), "").lstrip("\\/") for error in errors]


if __name__ == "__main__":
    problems = validate(Path(__file__).resolve().parent.parent)
    print("\n".join(problems) or "Repository structure is valid.")
    sys.exit(bool(problems))
