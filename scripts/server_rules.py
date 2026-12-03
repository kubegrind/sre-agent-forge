"""What each MCP server in mcp/configs must look like. A server without an entry here is rejected.

A rule takes the server's configuration and returns its problems. To add a server, add its rules to
SERVER_RULES: which program or address it is, and what keeps it read-only. Agents may list only the
tools that `agent_tools_of` returns.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from check_mcp_tools import REVIEWED_TOOLS, allowlist

Rule = Callable[[dict], list[str]]

SECRET_KEY = re.compile(r"token|secret|password|authorization|_key$|pat$", re.I)
SECRET_TOOL = re.compile(r"secret|appsettings|credential|password|kubectl|connection-?string")
# The only versions of the AWS servers that were reviewed as read-only.
AWS_SERVERS = {name: package for name, (package, _) in REVIEWED_TOOLS.items()}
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
# The tools an agent may list, for servers whose configuration does not name its tools. Read what a
# tool does before adding it here: several of these servers also have write tools.
AGENT_TOOLS: dict[str, set[str]] = {
    "aks-mcp": {
        "aks_advisor_recommendation",
        "aks_detector",
        "aks_monitoring",
        "aks_network_resources",
    },
    "argocd": {
        "get_application",
        "get_application_resource_tree",
        "get_resource_events",
        "list_applications",
    },
    "aws-mcp": {
        "aws___read_documentation",
        "aws___search_documentation",
    },
    "azure-devops": {
        "pipelines_build",
        "pipelines_run",
        "repo_pull_request",
    },
    "docker-docs": {"search_docker_docs"},
    "github": {
        "actions_list",
        "get_commit",
        "get_file_contents",
        "list_code_scanning_alerts",
        "list_commits",
        "list_dependabot_alerts",
        "list_pull_requests",
        "list_secret_scanning_alerts",
        "pull_request_read",
    },
    "grafana": {
        "alerting_rules_read",
        "alerting_silences_read",
        "check_datasources_health",
        "generate_deeplink",
        "get_annotation_tags",
        "get_annotations",
        "get_dashboard_panel_queries",
        "get_dashboard_property",
        "get_dashboard_summary",
        "list_datasources",
        "list_loki_label_names",
        "list_prometheus_label_values",
        "list_prometheus_metric_names",
        "query_loki_logs",
        "query_prometheus",
        "query_prometheus_histogram",
        "search_dashboards",
    },
    "linux-mcp": {
        "get_cpu_information",
        "get_disk_usage",
        "get_hardware_information",
        "get_journal_logs",
        "get_listening_ports",
        "get_memory_information",
        "get_network_connections",
        "get_network_interfaces",
        "get_process_info",
        "get_service_logs",
        "get_service_status",
        "get_system_information",
        "list_block_devices",
        "list_directories",
        "list_processes",
        "list_services",
        "pcp_list_metrics",
        "pcp_performance_summary",
        "pcp_query_metrics",
    },
    "microsoft-learn": {
        "microsoft_docs_fetch",
        "microsoft_docs_search",
    },
    "terraform": {
        "get_latest_module_version",
        "get_latest_provider_version",
        "get_module_details",
        "get_provider_details",
        "search_modules",
        "search_provider_docs",
    },
}
AZURE_DEVOPS_DOMAINS = {"core", "pipelines", "repositories"}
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


def launcher_of(server: dict) -> str:
    """The program name without a path or a Windows extension."""
    return Path(server.get("command", "")).stem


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


# --- rules for every server


def pins(server: dict) -> list[str]:
    launcher = launcher_of(server)
    if launcher not in LAUNCHERS:
        return []
    return [
        f"must pin a version, not {package!r}"
        for package in packages(launcher, server.get("args", []))
        if not PINNED[launcher].fullmatch(package)
    ]


def no_inline_secrets(server: dict) -> list[str]:
    values = {**server.get("env", {}), **server.get("headers", {})}
    # AZURE_TOKEN_CREDENTIALS names a credential type and holds no secret.
    values.pop("AZURE_TOKEN_CREDENTIALS", None)
    return [
        f"{key} must be a variable reference"
        for key, value in values.items()
        if SECRET_KEY.search(key) and not re.fullmatch(r"(?:Bearer )?\$\{\w+\}", value)
    ]


def no_secret_tools(server: dict) -> list[str]:
    args = server.get("args", [])
    tools = [args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "--tool"]
    return [f"{tool} can return secrets" for tool in tools if SECRET_TOOL.search(tool)]


COMMON_RULES: tuple[Rule, ...] = (pins, no_inline_secrets, no_secret_tools)


# --- rules that are built for one server


def runs(launcher: str, package: str) -> Rule:
    """The server is this package and no other, in any pinned version."""

    def rule(server: dict) -> list[str]:
        found = (
            packages(launcher, server.get("args", [])) if launcher_of(server) == launcher else []
        )
        names = [re.sub(r"(?:(?<!^)@|==|:).*", "", item) for item in found]
        return [] if names == [package] else [f"must run {package} with {launcher}"]

    return rule


def command(value: str) -> Rule:
    return lambda server: [] if server.get("command") == value else [f"must run {value}"]


def address(url: str, message: str = "") -> Rule:
    return lambda server: [] if server.get("url") == url else [message or f"must use {url}"]


def uses(*required: str) -> Rule:
    return lambda server: [
        f"must use {arg}" for arg in required if arg not in server.get("args", [])
    ]


def no_env(server: dict) -> list[str]:
    # TFE_TOKEN would turn on HCP Terraform tools. It can also be passed as a docker option.
    options = {"-e", "--env", "--env-file"}
    passed = any(arg.split("=")[0] in options for arg in server.get("args", []))
    return ["must not receive credentials"] if passed or server.get("env") else []


def local_server(name: str) -> Rule:
    """A custom server of this repository, run from its lock file."""

    def rule(server: dict) -> list[str]:
        args = server.get("args", [])
        local = any(arg.endswith(f"/mcp/custom/{name}") for arg in args)
        right = server.get("command") == "uv" and local and args[-1:] == [name]
        return (
            []
            if right and "--locked" in args
            else [f"must run the locked {name} of this repository"]
        )

    return rule


def docker_host(server: dict) -> list[str]:
    # The value is the user's: a proxy address. A fixed socket path here would skip the proxy.
    kept = server.get("env", {}).get("DOCKER_MCP_HOST") == "${DOCKER_MCP_HOST}"
    return [] if kept else ["must take DOCKER_MCP_HOST from the environment"]


def aks(server: dict) -> list[str]:
    args = server.get("args", [])
    levels = [args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "--access-level"]
    return [] if levels == ["readonly"] else ["must use --access-level readonly"]


def argocd(server: dict) -> list[str]:
    read_only = server.get("env", {}).get("MCP_READ_ONLY") == "true"
    return [] if read_only else ["must set MCP_READ_ONLY to true"]


def azure_devops(server: dict) -> list[str]:
    # The server has no read-only switch, so fewer domains mean fewer write tools.
    args = server.get("args", [])
    domains = args[args.index("-d") + 1 :] if "-d" in args else []
    if not domains or not set(domains) <= AZURE_DEVOPS_DOMAINS:
        return [f"must limit -d to {', '.join(sorted(AZURE_DEVOPS_DOMAINS))}"]
    return []


def linux(server: dict) -> list[str]:
    args, env = server.get("args", []), server.get("env", {})
    expected = {
        "LINUX_MCP_TOOLSET": "fixed",
        "LINUX_MCP_HOST_MODE": "remote-only",
        "LINUX_MCP_VERIFY_HOST_KEYS": "True",
        "LINUX_MCP_REDACTION__ENABLED": "true",
        # No default: a relative path would depend on the working directory.
        "LINUX_MCP_POLICY_PATH": "${LINUX_MCP_POLICY_PATH}",
    }
    kept = (
        expected.items() <= env.items()
        and any("os.path.isabs(p) and os.path.isfile(p) or sys.exit" in arg for arg in args)
        and any(re.fullmatch(r"linux-mcp-server==[\d.]+", arg) for arg in args)
    )
    return [] if kept else ["must keep its pin, policy, redaction and fixed toolset"]


def aws(name: str) -> Rule:
    def rule(server: dict) -> list[str]:
        args = server.get("args", [])
        problems = []
        if AWS_SERVERS[name] not in args or "-I" not in args:
            problems.append("must keep its reviewed version and isolated start")
        if server.get("env") != {"AWS_MONITORING_CONFIG": "${AWS_MONITORING_CONFIG}"}:
            problems.append("must take its profile from AWS_MONITORING_CONFIG only")
        for guard in (
            "os.path.isabs(p) and os.path.isfile(p) or sys.exit",
            "len(s) == 1 and s[0].startswith('profile ') or sys.exit",
            "'source_profile') and sys.exit",
            "os.environ.pop(k)",
        ):
            # A tool call can name any profile of the file, so the file must hold only one.
            if not any(guard in arg for arg in args):
                problems.append("must refuse other profiles")
        return problems

    return rule


def prometheus_allowlist(server: dict) -> set[str]:
    prefix = "--mcp.tools="
    return {a.removeprefix(prefix) for a in server.get("args", []) if a.startswith(prefix)}


def prometheus_tools(server: dict) -> list[str]:
    tools = prometheus_allowlist(server)
    if not tools or tools & DENIED_PROMETHEUS_TOOLS or any("," in tool for tool in tools):
        # Without an allowlist the server also exposes quit and reload.
        return ["must name read tools with --mcp.tools"]
    return []


def aap(server: dict) -> list[str]:
    kept = server.get("url", "").endswith("/mcp/sre_read_only")
    return [] if kept else ["must use the sre_read_only toolset"]


def coolify(server: dict) -> list[str]:
    # The abilities of the token are the only limit, so its name must say what it is.
    kept = server.get("headers", {}).get("Authorization") == "Bearer ${COOLIFY_READ_TOKEN}"
    return [] if kept else ["must use COOLIFY_READ_TOKEN"]


SERVER_RULES: dict[str, tuple[Rule, ...]] = {
    "aap-mcp": (aap,),
    "aks-mcp": (command("${AKS_MCP_PATH}"), aks),
    "argocd": (runs("npx", "argocd-mcp"), argocd),
    "aws-mcp": (runs("uvx", "mcp-proxy-for-aws-cli"), uses("--read-only")),
    # Proxied tools can sign in with an account other than the pinned credential.
    "azure": (runs("npx", "@azure/mcp"), uses("--read-only", "--disable-proxy-tools", "--tool")),
    "azure-arm": (runs("npx", "@azure/mcp"), uses("--read-only", "--tool")),
    "azure-devops": (runs("npx", "@azure-devops/mcp"), azure_devops),
    "cloudflare-docs": (address("https://docs.mcp.cloudflare.com/mcp"),),
    "cloudtrail": (runs("uvx", "awslabs.cloudtrail-mcp-server"), aws("cloudtrail")),
    "cloudwatch": (runs("uvx", "awslabs.cloudwatch-mcp-server"), aws("cloudwatch")),
    "coolify": (address("${COOLIFY_URL}/mcp"), coolify),
    "github": (
        address("https://api.githubcopilot.com/mcp/readonly", "must use the read-only endpoint"),
    ),
    "grafana": (runs("uvx", "mcp-grafana"), uses("--disable-write", "--usage-stats=disabled")),
    "docker-docs": (address("https://ai-backend-service.docker.com/mcp"),),
    "docker-mcp": (local_server("docker-mcp"), docker_host),
    "kubernetes-mcp": (local_server("kubernetes-mcp"),),
    "linux-mcp": (runs("uvx", "linux-mcp-server"), linux),
    "microsoft-learn": (address("https://learn.microsoft.com/api/mcp"),),
    "prometheus": (
        command("${PROMETHEUS_MCP_PATH}"),
        uses("--no-dangerous.enable-tsdb-admin-tools", "--web.listen-address=127.0.0.1:0"),
        prometheus_tools,
    ),
    "terraform": (runs("docker", "hashicorp/terraform-mcp-server"), no_env),
}


def problems(name: str, server: dict) -> list[str]:
    rules = SERVER_RULES.get(name)
    found = [] if rules else ["has no rules, add them to SERVER_RULES in scripts/server_rules.py"]
    for rule in (*COMMON_RULES, *(rules or ())):
        found += rule(server)
    return [f"{name}: {problem}" for problem in found]


def agent_tools_of(name: str, server: dict) -> set[str]:
    """The tools of a server that an agent may list. Anything not named is refused."""
    if name in REVIEWED_TOOLS:
        return REVIEWED_TOOLS[name][1]
    if name == "prometheus":
        return (prometheus_allowlist(server) - DENIED_PROMETHEUS_TOOLS) | PROMETHEUS_CORE_TOOLS
    return AGENT_TOOLS.get(name, set()) | allowlist(server.get("args", []))
