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

import install_skills
import skill_gate
import yaml
from check_mcp_tools import REVIEWED_TOOLS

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
MCP_TOOL = re.compile(r"mcp__([a-z0-9-]+)__([a-z0-9_-]+)")
WRITE_WORD = re.compile(
    r"(?:^|[_-])(?:create|update|delete|write|run|sync|apply|patch|merge|push|exec|execute|add|"
    r"remove|set|restart|scale|deploy|rollback|start|stop|cancel)(?:[_-]|$)"
)
# Read-only despite the name.
READ_ONLY_TOOLS = {
    "mcp__azure-devops__pipelines_run",
    "mcp__azure-arm__arm_execute_query",
    "mcp__cloudwatch__execute_log_insights_query",
}
# Alerts name the secret type and location; the agent must not repeat values.
SECRET_TOOLS_ALLOWED = {"mcp__github__list_secret_scanning_alerts"}
SECRET_TOOL = re.compile(r"secret|appsettings|credential|password|kubectl|connection-?string")
AWS_READ_ACTION = re.compile(
    r"(?:cloudwatch|logs|cloudtrail):(?:Describe|Get|List|Lookup|StartQuery)\w*"
)
UPSTREAM_PAGES = ("docs/azure.md", "docs/upstream-skills.md")
SOURCE_KEYS = {"repository", "organization", "label", "commit", "license", "license_files"}
SKILL_KEYS = {
    "source",
    "group",
    "path",
    "sha256",
    "requires",
    "integrated",
    "audited",
    "verification",
    "validation",
    "local_modifications",
    "integration",
    "security",
}
INTEGRATIONS = ("usable", "guidance-only")
SHELL_TOOLS = {"Bash", "Edit", "Write"}
# Every other agent proposes changes and never runs commands or edits files.
SHELL_AGENTS = {
    "azure-infrastructure-engineer": {"Bash", "Edit", "Write"},
    "incident-responder": {"Bash"},
    "kubernetes-troubleshooter": {"Bash"},
    "log-triage-agent": {"Bash"},
    "security-auditor": {"Bash"},
    "terraform-engineer": {"Bash", "Edit", "Write"},
}
GITHUB_URL = "https://api.githubcopilot.com/mcp/readonly"
# Options that name the package to run, options that name a further package, and other options
# that take a value. The first positional argument is the package if the first kind is absent.
LAUNCHERS: dict[str, tuple[set[str], set[str], set[str]]] = {
    "npx": ({"-p", "--package"}, set(), set()),
    "uvx": ({"--from"}, {"--with", "-w"}, {"--python", "-p", "--exclude-newer"}),
    "docker": (
        set(),
        set(),
        {"-e", "--env", "-v", "--volume", "--mount", "--network", "--name"},
    ),
}
PINNED = {
    "npx": re.compile(r"(?:@[\w.-]+/)?[\w.-]+@\d+\.\d+\.\d+(?:[-+][\w.+-]+)?"),
    "uvx": re.compile(
        r"[\w.-]+(?:\[[\w,.-]+\])?(?:==|@)\d+(?:\.\d+)+(?:(?:a|b|rc|\.post|\.dev)\d+)*"
        r"|git\+https://\S+@[0-9a-f]{40}"
    ),
    "docker": re.compile(
        r"[\w./:-]+:v?\d+\.\d+\.\d+(?:-[\w.-]+)?(?:@sha256:[0-9a-f]{64})?"
        r"|[\w./:-]+@sha256:[0-9a-f]{64}"
    ),
}
# Reads that can expose credentials or arbitrary files.
DENIED_LINUX_TOOLS = ("read_file", "read_log_file", "list_files")
# The only tools of the AWS servers that were reviewed as read-only, see check_mcp_tools.py.
AWS_SERVERS = {
    "cloudwatch": "awslabs.cloudwatch-mcp-server==0.3.2",
    "cloudtrail": "awslabs.cloudtrail-mcp-server==0.1.2",
}
# prometheus-mcp always loads these, whatever --mcp.tools says.
PROMETHEUS_CORE_TOOLS = {
    "docs_list",
    "docs_read",
    "docs_search",
    "label_names",
    "label_values",
    "metric_metadata",
    "query",
    "range_query",
    "runbooks_list",
    "runbooks_read",
    "series",
}
# These stop or reload Prometheus, delete data, or can show internal addresses.
DENIED_PROMETHEUS_TOOLS = {
    "all",
    "clean_tombstones",
    "config",
    "delete_series",
    "flags",
    "quit",
    "reload",
    "snapshot",
}
DENIED_AAP_TOOL = re.compile(
    r"credential|setting|variable|activity|authenticator|token|webhook|stdout|launch|relaunch|"
    r"survey|ad_hoc"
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
    vendor = vendor_skills(root, errors)
    for folder in sorted(path for path in (root / "skills").glob("[!.]*") if path.is_dir()):
        if folder.name in vendor:
            if not install_skills.is_ours(folder):
                errors.append(f"{folder}: name is reserved by upstream.lock.json")
            continue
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
    return skills | vendor


def vendor_skills(root: Path, errors: list[str]) -> set[str]:
    """Upstream skills named in the lock file. They are installed on demand and never committed."""
    path = root / "skills/upstream.lock.json"
    try:
        lock = install_skills.load_lock(path)
    except install_skills.InstallError as exc:
        errors.append(f"{path}: {exc}")
        return set()
    ignored = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
    pages = {name: (root / name).read_text(encoding="utf-8") for name in UPSTREAM_PAGES}
    for name, source in lock["sources"].items():
        for key in sorted(SOURCE_KEYS - source.keys()):
            errors.append(f"{path}: {name}: {key} is missing")
        commit = source.get("commit", "")
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            errors.append(f"{path}: {name}: commit must be a full SHA")
        if source.get("label") not in ("official", "community"):
            errors.append(f"{path}: {name}: label must be official or community")
        if not source.get("license_files"):
            errors.append(f"{path}: {name}: no license file")
        if name == "nvidia" and not source.get("signature", {}).get("root_sha256"):
            errors.append(f"{path}: nvidia: signature verification must stay on")
        if commit[:12] not in pages["docs/upstream-skills.md"]:
            errors.append(f"docs/upstream-skills.md: does not name the locked commit of {name}")
    for name, entry in lock["skills"].items():
        for key in sorted(SKILL_KEYS - entry.keys()):
            errors.append(f"{path}: {name}: {key} is missing")
        if not NAME.fullmatch(name) or not re.fullmatch(r"[0-9a-f]{64}", entry.get("sha256", "")):
            errors.append(f"{path}: {name}: invalid name or hash")
        if entry.get("source") not in lock["sources"]:
            errors.append(f"{path}: {name}: unknown source")
        for problem in skill_gate.lock_problems(entry):
            errors.append(f"{path}: {name}: {problem}")
        if entry.get("integration") not in INTEGRATIONS:
            errors.append(f"{path}: {name}: integration must be one of {INTEGRATIONS}")
        check_modifications(root, path, name, entry, lock, errors)
        check_guidance_only(root, name, entry, pages, errors)
        if f"/skills/{name}/" not in ignored:
            errors.append(f".gitignore: /skills/{name}/ is missing")
        page = "docs/azure.md" if entry.get("group") == "azure" else "docs/upstream-skills.md"
        if f"| `{name}` |" not in pages[page]:
            errors.append(f"{page}: {name} is not listed")
    for name in sorted(lock["rejected"].keys() & lock["skills"].keys()):
        errors.append(f"{path}: {name} is rejected and cannot be installed")
    return set(lock["skills"])


def check_modifications(
    root: Path, path: Path, name: str, entry: dict, lock: dict, errors: list[str]
) -> None:
    changes = entry.get("local_modifications", "none")
    if (changes == "none") == ("installed_sha256" in entry):
        errors.append(f"{path}: {name}: a modified skill needs installed_sha256, others must not")
    if changes == "none":
        return
    if "signature" in lock["sources"].get(entry.get("source"), {}):
        errors.append(f"{path}: {name}: a signed skill cannot be modified")
    if not changes.get("reason"):
        errors.append(f"{path}: {name}: a modification needs a reason")
    for added in changes["add"].values():
        source = root / added["source"]
        if not source.is_file() or install_skills.sha256(source.read_bytes()) != added["sha256"]:
            errors.append(f"{path}: {name}: {added['source']} does not match the lock file")


def check_guidance_only(
    root: Path, name: str, entry: dict, pages: dict[str, str], errors: list[str]
) -> None:
    """A skill without its live integration must say so wherever it is offered."""
    if entry.get("integration") != "guidance-only":
        return
    for label, text in pages.items():
        for line in text.splitlines():
            if line.startswith(f"| `{name}` |") and "guidance only" not in line.lower():
                errors.append(f"{label}: {name} must be marked as guidance only")
    for path in sorted((root / ".claude/agents").glob("*.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(f"- `{name}` ") and "guidance only" not in line.lower():
                errors.append(f"{path}: {name} must be marked as guidance only")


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


def check_aap_config(root: Path, errors: list[str]) -> set[str]:
    """The read-only toolset that agents may use."""
    path = root / "mcp/configs/aap-mcp.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key in ("allow_write_operations", "skills_enabled", "ignore-certificate-errors"):
        if config.get(key) is not False:
            errors.append(f"{path}: {key} must be false")
    if set(config["toolsets"]) != {"sre_read_only"}:
        errors.append(f"{path}: sre_read_only must be the only toolset")
    names = {tool.split(".")[-1] for tools in config["toolsets"].values() for tool in tools}
    for name in sorted(names):
        if not name.endswith(("_list", "_retrieve")) or DENIED_AAP_TOOL.search(name):
            errors.append(f"{path}: {name} is not an allowed read tool")
    return names


def check_linux_policy(root: Path, errors: list[str]) -> None:
    path = root / "mcp/configs/linux-mcp-policy.example.yaml"
    for rule in yaml.safe_load(path.read_text(encoding="utf-8"))["rules"]:
        if rule["action"] == "deny":
            continue
        tools = set(rule["tools"])
        if "@run_script" in tools or "*" in tools or rule["host"] in ("*", "localhost"):
            errors.append(f"{path}: {rule['host']}: rule is too broad")
        for name in DENIED_LINUX_TOOLS:
            if name in tools or ("@fixed" in tools and f"-{name}" not in tools):
                errors.append(f"{path}: {name} must be denied")


def check_agents(root: Path, skills: set[str], servers: dict, errors: list[str]) -> None:
    index = (root / "README.md").read_text(encoding="utf-8")
    known_kubernetes = kubernetes_tools(root)
    aap_tools = check_aap_config(root, errors)
    check_linux_policy(root, errors)
    check_aws_policy(root, errors)
    for path in sorted((root / ".claude/agents").glob("*.md")):
        data, body = front_matter(path, errors)
        check_identity(path, path.stem, data, errors)
        check_sections(path, body, AGENT_SECTIONS, errors)
        if f"`{path.stem}`" not in index:
            errors.append(f"README.md: {path.stem} is not listed")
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
            if WRITE_WORD.search(name) and tool not in READ_ONLY_TOOLS:
                errors.append(f"{path}: {tool} looks like a write tool")
            if SECRET_TOOL.search(name) and tool not in SECRET_TOOLS_ALLOWED:
                errors.append(f"{path}: {tool} can return secrets")
            args = servers.get(server, {}).get("args", [])
            if "--tool" in args and name not in args:
                errors.append(f"{path}: {tool} is not in the server's --tool allowlist")
            if server == "linux-mcp" and name in DENIED_LINUX_TOOLS:
                errors.append(f"{path}: {tool} is denied by the linux-mcp policy")
            if server in AWS_SERVERS and name not in REVIEWED_TOOLS[server][1]:
                errors.append(f"{path}: {tool} is not a reviewed read tool")
            if server == "prometheus" and name in DENIED_PROMETHEUS_TOOLS:
                errors.append(f"{path}: {tool} is not allowed")
            if server == "aap-mcp" and name not in aap_tools:
                errors.append(f"{path}: {tool} is not in the read-only AAP toolset")
        shell = SHELL_TOOLS & set(map(str, tools))
        for tool in sorted(shell - SHELL_AGENTS.get(path.stem, set())):
            errors.append(f"{path}: must not have {tool}, see SHELL_AGENTS")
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


def check_configs(root: Path, errors: list[str]) -> dict:
    folder = root / "mcp/configs"
    documented: set[str] = set()
    for path in sorted([folder / "env.example", *folder.glob("*-environment.example")]):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                documented.add(line.split("=")[0])
                if not re.fullmatch(r"[A-Z][A-Z0-9_]*=", line):
                    errors.append(f"{path}: {line.split('=')[0]} must have no value")
    servers: dict = {}
    for path in sorted(folder.glob("*.example.json")):
        try:
            found = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
        except (ValueError, KeyError) as exc:
            errors.append(f"{path}: invalid config: {exc!r}")
            continue
        for name in found.keys() & servers.keys():
            errors.append(f"{path}: {name} is already defined in another config")
        servers |= found
        for variable in sorted(set(re.findall(r"\$\{([A-Z0-9_]+)", json.dumps(found)))):
            if variable not in documented:
                errors.append(f"{path}: {variable} is not in an environment example")
        for name, server in found.items():
            check_server(path, name, server, errors)
    return servers


def packages(launcher: str, args: list[str]) -> list[str]:
    """The packages or the image that a launcher runs. An unknown option's value counts as one."""
    primary, further, valued = LAUNCHERS[launcher]
    if launcher == "docker" and args[:1] == ["run"]:
        args = args[1:]
    found: list[str] = []
    named = False
    rest = iter(args)
    for arg in rest:
        option, equals, value = arg.partition("=")
        if option in primary | further:
            found.append(value if equals else next(rest, ""))
            named = named or option in primary
        elif option in valued:
            if not equals:
                next(rest, None)
        elif not arg.startswith("-"):
            return found if named else [*found, arg]
    return found or [""]


def check_pins(path: Path, name: str, server: dict, errors: list[str]) -> None:
    launcher = Path(server.get("command", "")).stem
    if launcher not in LAUNCHERS:
        return
    for package in packages(launcher, server.get("args", [])):
        if not PINNED[launcher].fullmatch(package):
            errors.append(f"{path}: {name} must pin a version, not {package!r}")


def check_server(path: Path, name: str, server: dict, errors: list[str]) -> None:
    for key, value in {**server.get("env", {}), **server.get("headers", {})}.items():
        # AZURE_TOKEN_CREDENTIALS names a credential type and holds no secret.
        if key == "AZURE_TOKEN_CREDENTIALS":
            continue
        if SECRET_KEY.search(key) and not re.fullmatch(r"(?:Bearer )?\$\{\w+\}", value):
            errors.append(f"{path}: {name}.{key} must be a variable reference")
    args = server.get("args", [])
    check_pins(path, name, server, errors)
    if name in ("azure", "azure-arm") and "--read-only" not in args:
        errors.append(f"{path}: {name} must use --read-only")
    if name == "azure" and "--disable-proxy-tools" not in args:
        # Proxied tools can sign in with an account other than the pinned credential.
        errors.append(f"{path}: azure must use --disable-proxy-tools")
    if name == "aks-mcp" and "readonly" not in args:
        errors.append(f"{path}: aks-mcp must use --access-level readonly")
    if name == "aws-mcp" and "--read-only" not in args:
        errors.append(f"{path}: aws-mcp must use --read-only")
    if name == "github" and server.get("url") != GITHUB_URL:
        errors.append(f"{path}: github must use the read-only endpoint")
    env = server.get("env", {})
    if name == "argocd" and env.get("MCP_READ_ONLY") != "true":
        errors.append(f"{path}: argocd must set MCP_READ_ONLY to true")
    if name == "linux-mcp" and (
        env.get("LINUX_MCP_TOOLSET") != "fixed"
        or env.get("LINUX_MCP_HOST_MODE") != "remote-only"
        or env.get("LINUX_MCP_VERIFY_HOST_KEYS") != "True"
        or env.get("LINUX_MCP_REDACTION__ENABLED") != "true"
        # No default: a relative path would depend on the working directory.
        or env.get("LINUX_MCP_POLICY_PATH") != "${LINUX_MCP_POLICY_PATH}"
        or not any("os.path.isabs(p) and os.path.isfile(p) or sys.exit" in arg for arg in args)
        or not any(re.fullmatch(r"linux-mcp-server==[\d.]+", arg) for arg in args)
    ):
        errors.append(f"{path}: linux-mcp must keep its pin, policy, redaction and fixed toolset")
    if name == "grafana" and not {"--disable-write", "--usage-stats=disabled"} <= set(args):
        errors.append(f"{path}: grafana must use --disable-write and --usage-stats=disabled")
    if name in AWS_SERVERS:
        check_aws_server(path, name, server, errors)
    if name == "prometheus":
        check_prometheus_server(path, args, errors)
    if name == "aap-mcp" and not server.get("url", "").endswith("/mcp/sre_read_only"):
        errors.append(f"{path}: aap-mcp must use the sre_read_only toolset")
    for tool in (args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "--tool"):
        if SECRET_TOOL.search(tool):
            errors.append(f"{path}: {name}: {tool} can return secrets")


def check_aws_server(path: Path, name: str, server: dict, errors: list[str]) -> None:
    args = server.get("args", [])
    if AWS_SERVERS[name] not in args or "-I" not in args:
        errors.append(f"{path}: {name} must keep its reviewed version and isolated start")
    if server.get("env") != {"AWS_MONITORING_CONFIG": "${AWS_MONITORING_CONFIG}"}:
        errors.append(f"{path}: {name} must take its profile from AWS_MONITORING_CONFIG only")
    for guard in (
        "os.path.isabs(p) and os.path.isfile(p) or sys.exit",
        "len(s) == 1 and s[0].startswith('profile ') or sys.exit",
        "'source_profile') and sys.exit",
        "os.environ.pop(k)",
    ):
        # A tool call can name any profile of the file, so the file must hold only one.
        if not any(guard in arg for arg in args):
            errors.append(f"{path}: {name} must refuse other profiles")


def check_aws_policy(root: Path, errors: list[str]) -> None:
    path = root / "mcp/configs/aws-monitoring-policy.json"
    statements = json.loads(path.read_text(encoding="utf-8"))["Statement"]
    for statement in statements:
        if statement["Effect"] != "Allow":
            continue
        for action in statement["Action"]:
            if "*" in action or not AWS_READ_ACTION.fullmatch(action):
                errors.append(f"{path}: {action} is not a read action")
    if not any(s["Effect"] == "Deny" and "logs:Unmask" in s["Action"] for s in statements):
        errors.append(f"{path}: logs:Unmask must be denied")


def check_prometheus_server(path: Path, args: list[str], errors: list[str]) -> None:
    for required in ("--no-dangerous.enable-tsdb-admin-tools", "--web.listen-address=127.0.0.1:0"):
        if required not in args:
            errors.append(f"{path}: prometheus must use {required}")
    tools = {arg.split("=", 1)[1] for arg in args if arg.startswith("--mcp.tools=")}
    if not tools or tools & DENIED_PROMETHEUS_TOOLS or any("," in tool for tool in tools):
        # Without an allowlist the server also exposes quit and reload.
        errors.append(f"{path}: prometheus must name read tools with --mcp.tools")


def check_links(root: Path, errors: list[str]) -> None:
    vendor = vendor_skills(root, [])
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root)
        if SKIP_DIRS & set(relative.parts) or relative.parts[:2] == (".claude", "skills"):
            continue
        if relative.parts[0] == "skills" and relative.parts[1] in vendor:
            continue
        text = FENCE.sub("", path.read_text(encoding="utf-8"))
        for target in LINK.findall(re.sub(r"`[^`\n]*`", "", text)):
            if re.match(r"[a-z][a-z0-9+.-]*:|#", target):
                continue
            if not (path.parent / unquote(target.split("#")[0])).exists():
                errors.append(f"{relative}: broken link {target}")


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
