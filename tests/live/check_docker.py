"""Runs in docker-mcp's environment, started by run_docker.py. Not for direct use."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from signals import classify  # noqa: E402

RUN = os.environ["LIVE_RUN"]
LABEL = os.environ["LIVE_LABEL"]
PROXY = os.environ["LIVE_PROXY"]
AUDIT = os.environ["LIVE_AUDIT"]
EVIDENCE = json.loads(Path(os.environ["LIVE_EVIDENCE"]).read_text(encoding="utf-8"))
RUNTIME = "skills/docker-runtime-troubleshooting/SKILL.md"
COMPOSE = "skills/docker-compose-operations/SKILL.md"
REGISTRY = "skills/docker-registry-operations/SKILL.md"
SECURITY = "skills/docker-security/SKILL.md"
results: list[tuple[bool, str]] = []
# When the engine never flagged the OOM kill, the guide can only see a kill by signal. That is the
# right answer for that evidence, and the run says so instead of claiming the memory diagnosis.
OOM_FLAGGED = EVIDENCE["oom-attempts"] != "0"
OOM_CAUSE = {"Container memory limit reached"} if OOM_FLAGGED else {"Killed by a signal"}
OOM_EVENT = {"Container memory limit reached"} if OOM_FLAGGED else set()


def expect(condition: object, message: str) -> None:
    results.append((bool(condition), message))


def expect_causes(guide: str, text: str, wanted: set[str], what: str) -> None:
    found = set(classify(guide, text))
    expect(wanted <= found, f"{what}: {sorted(wanted)} in {sorted(found)}")


def server(scope: str) -> StdioServerParameters:
    env = {
        **os.environ,
        "DOCKER_MCP_HOST": PROXY,
        "DOCKER_MCP_CONTAINER_LABEL": scope,
        "DOCKER_MCP_AUDIT_LOG": AUDIT if scope == LABEL else "",
    }
    return StdioServerParameters(command=sys.executable, args=["-m", "docker_mcp.server"], env=env)


def check_cli() -> None:
    """Real CLI output, classified by the guides as if a user pasted it."""
    expect_causes(RUNTIME, EVIDENCE["events"], {*OOM_EVENT, "Failing health check"}, "CLI events")
    expect_causes(RUNTIME, EVIDENCE["state-oom"], OOM_CAUSE, "CLI OOM")
    expect_causes(RUNTIME, EVIDENCE["state-sick"], {"Failing health check"}, "CLI health")
    expect_causes(RUNTIME, EVIDENCE["ps"], {"Restart loop"}, "CLI ps restart loop")
    expect_causes(RUNTIME, EVIDENCE["logs-dns"], {"DNS failure in a container"}, "CLI DNS")
    expect_causes(
        RUNTIME, EVIDENCE["logs-conn"], {"Container network path failure"}, "CLI connection"
    )
    expect_causes(RUNTIME, EVIDENCE["logs-disk"], {"Docker disk exhausted"}, "CLI full disk")
    expect_causes(
        SECURITY,
        EVIDENCE["risky"],
        {
            "Privileged container",
            "Docker socket mounted into a container",
            "Dangerous added capability",
            "Host namespace shared",
            "Secret in an environment variable",
        },
        "CLI risky container",
    )
    expect_causes(REGISTRY, EVIDENCE["pull"], {"Repository missing or private"}, "CLI pull")
    expect_causes(
        COMPOSE,
        EVIDENCE["compose"],
        {"Dependency failed or never became healthy"},
        "CLI Compose dependency",
    )


async def call(client: Client, tool: str, arguments: dict) -> tuple[bool, dict, str]:
    result = await client.call_tool(tool, arguments)
    text = result.content[0].text if result.content else ""
    return result.is_error, result.structured_content or {}, text


async def check_server() -> int:
    calls = 0
    async with Client(server(LABEL)) as client:

        async def ok(tool: str, **arguments) -> dict:
            nonlocal calls
            calls += 1
            error, data, text = await call(client, tool, arguments)
            expect(not error, f"{tool} {arguments}: {'error ' + text[:120] if error else 'ok'}")
            return data

        listed = await ok("list_containers", all=True)
        expect(listed.get("count", 0) >= 10, f"list_containers sees the run: {listed.get('count')}")
        oom = await ok("inspect_container", name=f"{RUN}-oom")
        expect_causes(RUNTIME, json.dumps(oom), OOM_CAUSE, "MCP OOM")
        sick = await ok("inspect_container", name=f"{RUN}-sick")
        expect_causes(RUNTIME, json.dumps(sick), {"Failing health check"}, "MCP health")
        crash = await ok("inspect_container", name=f"{RUN}-crash")
        expect_causes(RUNTIME, json.dumps(crash), {"Restart loop"}, "MCP restart loop")
        logs = await ok("get_container_logs", name=f"{RUN}-crash", tail_lines=20)
        text = logs.get("logs", "")
        expect("[REDACTED]" in text and "hunter2-live" not in text, "MCP logs are redacted")
        stats = await ok("get_container_stats", name=f"{RUN}-cpu")
        expect_causes(RUNTIME, json.dumps(stats), {"CPU limit throttling"}, "MCP CPU throttling")
        for name, cause in (
            ("dns", "DNS failure in a container"),
            ("conn", "Container network path failure"),
            ("disk", "Docker disk exhausted"),
        ):
            logs = await ok("get_container_logs", name=f"{RUN}-{name}", tail_lines=10)
            expect_causes(RUNTIME, logs.get("logs", ""), {cause}, f"MCP logs {name}")
        risky = await ok("inspect_container", name=f"{RUN}-risky")
        expect_causes(
            SECURITY,
            json.dumps(risky),
            {
                "Privileged container",
                "Docker socket mounted into a container",
                "Dangerous added capability",
                "Host namespace shared",
                "Container runs as root",
            },
            "MCP risky container",
        )
        expect("live-not-real" not in json.dumps(risky), "MCP never returns environment values")
        events = await ok("get_events", since_seconds=600, event_type="container")
        expect_causes(
            RUNTIME,
            json.dumps(events),
            {*OOM_EVENT, "Failing health check"},
            "MCP events",
        )
        expect(events.get("exec_events_hidden", 0) > 0, "MCP hides health check exec events")
        await ok("get_container_processes", name=f"{RUN}-cpu")
        changes = await ok("get_container_changes", name=f"{RUN}-disk")
        expect("count" in changes, "MCP changes")
        await ok("get_engine_info")
        await ok("get_disk_usage")
        await ok("list_images", reference="busybox")
        await ok("inspect_image", image=os.environ["LIVE_IMAGE"])
        await ok("list_networks")
        network = await ok("inspect_network", name=RUN)
        expect(len(network.get("containers", [])) >= 2, "MCP network shows its containers")
        await ok("list_volumes")
        calls += 1
        error, _, _ = await call(client, "get_container_logs", {"name": "../secrets"})
        expect(error, "MCP refuses an invalid name")
    async with Client(server("another-team")) as client:
        error, _, text = await call(client, "inspect_container", {"name": f"{RUN}-oom"})
        expect(error and "404" in text, "MCP label scope hides other containers")
    return calls


def check_proxy() -> None:
    base = "http://" + PROXY.removeprefix("tcp://")
    target = f"{RUN}-oom"
    for method, path, wanted in (
        ("GET", "/_ping", 200),
        ("POST", f"/containers/{target}/start", 405),
        ("DELETE", f"/containers/{target}", 405),
        ("GET", f"/containers/{target}/archive?path=/etc", 403),
        ("GET", f"/containers/{target}/export", 403),
        ("GET", "/images/busybox:1.37/get", 403),
        ("GET", "/secrets", 403),
    ):
        request = urllib.request.Request(base + path, method=method)  # noqa: S310 - test proxy
        try:
            with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
                status = response.status
        except urllib.error.HTTPError as exc:
            status = exc.code
        expect(status == wanted, f"proxy {method} {path.split('?')[0]}: {status}, wanted {wanted}")


def check_audit(calls: int) -> None:
    lines = Path(AUDIT).read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    expect(len(records) == calls, f"audit: {len(records)} lines for {calls} calls")
    expect(
        all({"time", "tool", "arguments", "outcome", "ms"} <= r.keys() for r in records),
        "audit fields",
    )
    expect("hunter2" not in "".join(lines), "audit holds no log content")


def main() -> int:
    if OOM_FLAGGED:
        print(f"NOTE the engine flagged the OOM kill on attempt {EVIDENCE['oom-attempts']}")
    else:
        print(
            "NOTE the engine did not flag the OOM kill in 3 attempts (exit 137, OOMKilled false, "
            "no oom event). The memory diagnosis was not verified in this run; only the fallback"
        )
    check_cli()
    calls = asyncio.run(check_server())
    check_proxy()
    check_audit(calls)
    for passed, message in results:
        print(("PASS " if passed else "FAIL ") + message)
    failed = sum(not passed for passed, _ in results)
    print(f"{len(results) - failed} passed, {failed} failed")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
