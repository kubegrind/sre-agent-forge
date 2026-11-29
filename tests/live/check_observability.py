"""Runs inside the client container of run_observability.py."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, "/repo/scripts")

import check_mcp_tools  # noqa: E402
import promql_examples  # noqa: E402

VERSION = "0.19.0-rc.0"
SHA256 = "3a0e5aae0c74cb61dc5bc73d3c525e97523792488be932dcd3b07acec4084138"
URL = (
    "https://github.com/prometheus/prometheus-mcp/releases/download/"
    f"v{VERSION}/prometheus-mcp-{VERSION}.linux-amd64.tar.gz"
)
TOKEN = Path("/tmp/token")  # noqa: S108 - container of the test
BINARY = Path("/tmp/prometheus-mcp")  # noqa: S108
PASSWORD = Path("/repo/tests/live/observability/password").read_text().strip()
GRAFANA = "http://grafana:3000"
EXAMPLES = promql_examples.all_examples()
problems: list[str] = []
outputs: list[str] = []


def expect(condition: object, message: str) -> None:
    if not condition:
        problems.append(message)


def install_binary() -> None:
    with urllib.request.urlopen(URL, timeout=120) as response:  # noqa: S310 - fixed https address
        data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit("prometheus-mcp: wrong hash")
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        member = next(m for m in tar if m.name.endswith("/prometheus-mcp") and m.isfile())
        BINARY.write_bytes(tar.extractfile(member).read())
    BINARY.chmod(0o755)


def grafana(method: str, path: str, body: dict | None = None, token: str = "") -> tuple[int, dict]:
    password = os.environ["GF_SECURITY_ADMIN_PASSWORD"]
    basic = base64.b64encode(f"admin:{password}".encode()).decode()
    request = urllib.request.Request(  # noqa: S310 - test network
        GRAFANA + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}" if token else f"Basic {basic}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, {}


def wait_for(check, seconds: int, what: str) -> None:
    for _ in range(seconds):
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(1)
    raise SystemExit(f"{what} did not become ready")


def warm_up() -> None:
    """Download the Grafana server before the time limit of a session starts."""
    package = check_mcp_tools.find_server("grafana")["args"][0]
    for attempt in range(3):
        try:
            subprocess.run(["uvx", "-q", package, "--version"], timeout=90, check=True)  # noqa: S603, S607
            return
        except subprocess.SubprocessError:
            time.sleep(attempt)
    raise SystemExit("mcp-grafana could not be downloaded")


def set_up() -> None:
    install_binary()
    warm_up()
    wait_for(lambda: grafana("GET", "/api/health")[0] == 200, 90, "Grafana")
    _, account = grafana("POST", "/api/serviceaccounts", {"name": "reader", "role": "Viewer"})
    _, token = grafana("POST", f"/api/serviceaccounts/{account['id']}/tokens", {"name": "live"})
    TOKEN.write_text(token["key"])
    with urllib.request.urlopen("http://app:8000/deployed", timeout=10) as response:  # noqa: S310
        deployed = int(response.read())
    time.sleep(max(0, deployed / 1000 + 30 - time.time()))
    note = {"time": deployed, "tags": ["deploy"], "text": "api 1.4", "dashboardUID": "api-live"}
    grafana("POST", "/api/annotations", note)


class Server:
    def __init__(self, name: str) -> None:
        self.home = tempfile.TemporaryDirectory()
        self.session = check_mcp_tools.Session(check_mcp_tools.find_server(name), self.home.name)

    def __enter__(self) -> Server:
        self.session.__enter__()
        return self

    def __exit__(self, *_: object) -> None:
        self.session.__exit__()

    def call(self, tool: str, **arguments: object) -> tuple[bool, str]:
        self.session.number += 1
        number = self.session.number
        params = {"name": tool, "arguments": arguments}
        self.session.send({"id": number, "method": "tools/call", "params": params})
        for line in self.session.process.stdout:
            reply = json.loads(line)
            if reply.get("id") != number:
                continue
            if "error" in reply:
                text, ok = json.dumps(reply["error"]), False
            else:
                content = reply["result"].get("content", [])
                text = " ".join(part.get("text", "") for part in content)
                ok = not reply["result"].get("isError")
            outputs.append(text)
            return ok, text
        raise SystemExit(f"{tool}: the server closed the connection")


def value(text: str, label: str) -> float:
    """The sample of the one series that carries a label, or NaN."""
    lines = [line for line in json.loads(text)["result"].splitlines() if label in line]
    found = re.search(r"=> (\S+) @", lines[0]) if len(lines) == 1 else None
    return float(found[1]) if found else math.nan


def check_prometheus() -> None:
    with Server("prometheus") as server:
        exposed = {tool["name"] for tool in server.session.tools()}
        used = check_mcp_tools.agent_tools("prometheus")
        expect(used <= exposed, f"not exposed: {used - exposed}")
        for tool in ("quit", "reload", "delete_series", "clean_tombstones", "snapshot", "config"):
            expect(tool not in exposed, f"{tool} is exposed")
            arguments = {"matches": ["up"]} if tool == "delete_series" else {}
            ok, _ = server.call(tool, **arguments)
            expect(not ok, f"{tool} was accepted")

        arguments = {
            "query": {"query": "up"},
            "range_query": {"query": "up", "step": "5s", "start_time": "now-1m", "end_time": "now"},
            "series": {"matches": ["up"]},
            "label_names": {},
            "label_values": {"label": "__name__"},
            "metric_metadata": {"metric": "http_requests_total"},
            "targets_metadata": {"match_target": '{job="api"}'},
            "exemplar_query": {"query": "http_requests_total"},
        }
        for tool in sorted(used):
            ok, text = server.call(tool, **arguments.get(tool, {}))
            expect(ok, f"{tool}: failed: {text[:160]}")

        for name, query in EXAMPLES.items():
            ok, text = server.call("query", query=query)
            expect(ok, f"{name}: refused by Prometheus: {text[:160]}")

        _, text = server.call(
            "query", query=EXAMPLES["incident-metrics-correlation/p95-by-version"]
        )
        slow, fast = value(text, 'version="1.4"'), value(text, 'version="1.3"')
        expect(slow > 1 and fast <= 0.1, f"p95 by version: {text[:300]}")
        query = EXAMPLES["incident-metrics-correlation/error-ratio-by-version"]
        _, text = server.call("query", query=query)
        failed, control = value(text, 'version="1.4"'), value(text, 'version="1.3"')
        expect(abs(failed - 0.2) < 0.02 and control == 0, f"error ratio: {text[:300]}")
        _, text = server.call("query", query="count by (path) (cache_entries)")
        expect("/users/" in text, "cardinality: the path label is not visible")
        _, text = server.call("tsdb_stats")
        expect("cache_entries" in text, "tsdb_stats does not rank cache_entries")
        _, text = server.call("query", query=EXAMPLES["alert-investigation/target-down"])
        expect("broken" in text and '"api"' not in text, f"down target: {text[:300]}")
        _, text = server.call("list_targets")
        expect("app:9999" in text, "list_targets does not show the broken target")
        _, text = server.call("list_alerts")
        expect("HighErrorRate" in text and "firing" in text, f"alerts: {text[:300]}")
        _, text = server.call("list_rules")
        expect("service:http_requests:rate1m" in text, "list_rules misses the recording rule")
        for name in ("host-metrics/cpu-busy", "host-metrics/memory-available-ratio"):
            _, text = server.call("query", query=EXAMPLES[name])
            expect("node:9100" in text, f"{name}: no value from a real node exporter: {text[:200]}")
        _, text = server.call("query", query='no_such_metric{job="api"}')
        expect("/users/" not in text and "node:9100" not in text, "a missing metric gave data")


def check_grafana() -> None:
    token = TOKEN.read_text()
    with Server("grafana") as server:
        exposed = {tool["name"] for tool in server.session.tools()}
        used = check_mcp_tools.agent_tools("grafana")
        expect(used <= exposed, f"not exposed: {used - exposed}")
        for tool in ("update_dashboard", "alerting_rules_write", "create_annotation", "query_sql"):
            expect(tool not in exposed, f"{tool} is exposed")
            ok, _ = server.call(tool, dashboardUid="api-live")
            expect(not ok, f"{tool} was accepted")
        window = {"startTime": "now-10m", "endTime": "now"}
        p95 = EXAMPLES["latency-investigation/p95"]
        calls = {
            "search_dashboards": ({"query": "API"}, "api-live"),
            "get_dashboard_summary": ({"uid": "api-live"}, "p95"),
            "get_dashboard_property": ({"uid": "api-live", "jsonPath": "$.title"}, "API latency"),
            "get_dashboard_panel_queries": ({"uid": "api-live"}, "histogram_quantile"),
            "list_datasources": ({}, "prom"),
            "check_datasources_health": ({"uids": ["prom"]}, "prom"),
            "query_prometheus": (
                {"datasourceUid": "prom", "expr": p95, "queryType": "instant", "endTime": "now"},
                "api",
            ),
            "query_prometheus_histogram": (
                {
                    "datasourceUid": "prom",
                    "metric": "http_request_duration_seconds",
                    "percentile": 95,
                    **window,
                },
                "",
            ),
            "list_prometheus_metric_names": (
                {"datasourceUid": "prom", "regex": "http_.*"},
                "http_",
            ),
            "list_prometheus_label_values": (
                {"datasourceUid": "prom", "labelName": "version"},
                "1.4",
            ),
            "alerting_rules_read": (
                {"operation": "list", "datasource_uid": "prom"},
                "HighErrorRate",
            ),
            "alerting_silences_read": ({"operation": "list"}, ""),
            "get_annotations": ({"dashboardUid": "api-live"}, "api 1.4"),
            "get_annotation_tags": ({}, "deploy"),
            "generate_deeplink": (
                {"resourceType": "dashboard", "dashboardUid": "api-live"},
                "/d/api-live",
            ),
        }
        for tool in sorted(used - calls.keys()):
            # These need Loki, which this test does not run.
            expect("loki" in tool, f"{tool} is not tested")
        for tool, (arguments, expected) in calls.items():
            ok, text = server.call(tool, **arguments)
            expect(ok and expected in text, f"{tool}: {text[:220]}")
        ok, text = server.call("get_annotations", dashboardUid="api-live")
        times = [int(v) for v in re.findall(r'"time":\s*(\d{13})', text.replace('\\"', '"'))]
        expect(times and time.time() - min(times) / 1000 < 600, "the deployment has no time")
        ok, _ = server.call(
            "query_prometheus",
            datasourceUid="prom",
            expr="up",
            queryType="range",
            startTime="now-60d",
            endTime="now",
            stepSeconds=60,
        )
        expect(not ok, "the query guardrail let a 60 day range through")
    for method, path, body in (
        ("POST", "/api/dashboards/db", {"dashboard": {"title": "x"}, "overwrite": False}),
        ("DELETE", "/api/dashboards/uid/api-live", None),
        ("POST", "/api/v1/provisioning/alert-rules", {"title": "x"}),
    ):
        code, _ = grafana(method, path, body, token)
        expect(code in (401, 403), f"the Viewer token could call {method} {path}: {code}")


def check_down(phase: str) -> None:
    with Server("prometheus") as server:
        for tool, arguments in (("query", {"query": "up"}), ("ready", {}), ("list_alerts", {})):
            ok, text = server.call(tool, **arguments)
            expect(not ok and text, f"{tool}: no error although Prometheus is down: {text[:160]}")
    with Server("grafana") as server:
        ok, text = server.call(
            "query_prometheus", datasourceUid="prom", expr="up", queryType="instant", endTime="now"
        )
        expect(not ok and text, f"query_prometheus: no error while down: {text[:160]}")
        ok, _ = server.call("search_dashboards", query="API")
        expect(ok == (phase == "prometheus-down"), f"search_dashboards: {ok} in {phase}")


def main(phase: str) -> int:
    if phase == "up":
        set_up()
    os.environ |= {
        "PROMETHEUS_MCP_PATH": str(BINARY),
        "PROMETHEUS_URL": "http://prometheus:9090",
        "PROMETHEUS_MCP_HTTP_CONFIG": "/repo/tests/live/observability/http.yml",
        "GRAFANA_URL": GRAFANA,
        "GRAFANA_SERVICE_ACCOUNT_TOKEN": TOKEN.read_text(),
    }
    if phase == "up":
        check_prometheus()
        check_grafana()
    else:
        check_down(phase)
    everything = "\n".join(outputs)
    for name, secret in (("password", PASSWORD), ("token", TOKEN.read_text())):
        expect(secret not in everything, f"the {name} is in a tool output")
    print("\n".join(problems) or f"observability, {phase}: {len(outputs)} calls as expected.")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
