"""The official CloudWatch and CloudTrail MCP servers against a simulated AWS (moto), on this machine.

  uv run --no-project --with boto3==1.44.13 python tests/live/run_aws_monitoring.py

Needs uv. No AWS account is contacted: the profile points at localhost and holds invented keys. A
second part answers every call with AccessDenied. Logs Insights is only emulated by moto.
"""

from __future__ import annotations

import datetime as dt
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import boto3  # noqa: E402
import check_mcp_tools  # noqa: E402

REGION = "eu-west-2"
CANARY = "EXAMPLE-CANARY-KEY"
problems: list[str] = []
calls = 0


def expect(condition: object, message: str) -> None:
    if not condition:
        problems.append(message)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def profile(folder: Path, name: str, endpoint: str, keys: bool = True) -> str:
    path = folder / name
    text = f"[profile monitoring]\nregion = {REGION}\nendpoint_url = {endpoint}\n"
    if keys:
        text += f"aws_access_key_id = {CANARY}\naws_secret_access_key = {CANARY}\n"
    path.write_text(text, encoding="utf-8")
    return str(path)


class Server:
    def __init__(self, name: str, config: str) -> None:
        os.environ["AWS_MONITORING_CONFIG"] = config
        self.home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.session = check_mcp_tools.Session(check_mcp_tools.find_server(name), self.home.name)

    def __enter__(self) -> Server:
        self.session.__enter__()
        return self

    def __exit__(self, *_: object) -> None:
        self.session.__exit__()

    def call(self, tool: str, **arguments: object) -> tuple[bool, str]:
        global calls
        calls += 1
        self.session.number += 1
        number = self.session.number
        params = {"name": tool, "arguments": arguments}
        self.session.send({"id": number, "method": "tools/call", "params": params})
        for line in self.session.process.stdout:
            try:
                reply = json.loads(line)
            except ValueError:
                continue
            if reply.get("id") != number:
                continue
            result = reply.get("result", {})
            text = " ".join(part.get("text", "") for part in result.get("content", []))
            text = text or json.dumps(reply.get("error", result))
            expect(CANARY not in text, f"{tool}: a credential is in the output")
            return "error" not in reply and not result.get("isError"), text
        raise SystemExit(f"{tool}: the server closed the connection")


def failed_query(text: str) -> str:
    result = json.loads(text)
    return result["message"] if result["status"] == "Error" else ""


def set_up(endpoint: str) -> tuple[dt.datetime, dt.datetime]:
    client = {
        name: boto3.client(
            name,
            region_name=REGION,
            endpoint_url=endpoint,
            aws_access_key_id="x",
            aws_secret_access_key="x",  # noqa: S106
        )
        for name in ("cloudwatch", "logs")
    }
    now = dt.datetime.now(dt.UTC)
    start = now - dt.timedelta(hours=1)
    dimensions = [{"Name": "InstanceId", "Value": "i-0abc"}]
    data = [
        {
            "MetricName": "CPUUtilization",
            "Dimensions": dimensions,
            "Timestamp": start + dt.timedelta(minutes=5 * i),
            "Value": 99.0 if i > 5 else 5.0,
        }
        for i in range(12)
    ]
    client["cloudwatch"].put_metric_data(Namespace="Test/EC2", MetricData=data)
    client["cloudwatch"].put_metric_alarm(
        AlarmName="cpu-high",
        Namespace="Test/EC2",
        MetricName="CPUUtilization",
        Dimensions=dimensions,
        Statistic="Average",
        Period=300,
        EvaluationPeriods=1,
        Threshold=90,
        ComparisonOperator="GreaterThanThreshold",
    )
    client["cloudwatch"].set_alarm_state(
        AlarmName="cpu-high", StateValue="ALARM", StateReason="test"
    )
    client["logs"].create_log_group(logGroupName="/app/api")
    client["logs"].create_log_stream(logGroupName="/app/api", logStreamName="one")
    stamp = int((now - dt.timedelta(minutes=10)).timestamp() * 1000)
    events = [{"timestamp": stamp + i, "message": f"ERROR database refused {i}"} for i in range(5)]
    client["logs"].put_log_events(logGroupName="/app/api", logStreamName="one", logEvents=events)
    return start, now


def check_reads(endpoint: str, folder: Path) -> None:
    start, end = (moment.isoformat(timespec="seconds") for moment in set_up(endpoint))
    config = profile(folder, "ok", endpoint)
    with Server("cloudwatch", config) as server:
        exposed = {tool["name"] for tool in server.session.tools()}
        expect(check_mcp_tools.agent_tools("cloudwatch") <= exposed, "an agent tool is missing")
        ok, text = server.call("get_active_alarms")
        expect(ok and "cpu-high" in text, f"get_active_alarms: {text[:200]}")
        # moto lacks alarm history and query definitions, so these only show a clean failure.
        for tool, arguments in (
            ("get_alarm_history", {"alarm_name": "cpu-high"}),
            ("describe_log_groups", {"log_group_name_prefix": "/app"}),
        ):
            ok, text = server.call(tool, **arguments)
            expect(not ok and tool in text, f"{tool}: {text[:200]}")
        ok, text = server.call(
            "get_metric_data",
            namespace="Test/EC2",
            metric_name="CPUUtilization",
            start_time=start,
            end_time=end,
            dimensions=[{"name": "InstanceId", "value": "i-0abc"}],
            statistics="Maximum",
        )
        expect(ok and "99" in text, f"get_metric_data: {text[:300]}")
        ok, text = server.call(
            "get_metric_metadata", namespace="AWS/EC2", metric_name="CPUUtilization"
        )
        expect(ok and "CPU" in text, f"get_metric_metadata: {text[:200]}")
        ok, text = server.call(
            "execute_log_insights_query",
            log_group_names=["/app/api"],
            start_time=start,
            end_time=end,
            query_string="fields @timestamp, @message | limit 20",
            limit=20,
        )
        expect(ok and "database refused" in text, f"execute_log_insights_query: {text[:300]}")
        ok, text = server.call("get_active_alarms", profile_name="admin")
        expect(not ok, f"another profile was accepted: {text[:200]}")
        ok, text = server.call(
            "execute_log_insights_query",
            log_group_names=["/missing"],
            start_time=start,
            end_time=end,
            query_string="fields @message | limit 1",
        )
        failed = failed_query(text)
        expect("ResourceNotFound" in failed, f"a missing log group gave no error: {text[:200]}")
    with Server("cloudtrail", config) as server:
        ok, text = server.call("lookup_events", start_time=start, end_time=end, max_results=5)
        # moto has no event history. What matters is a clear answer, not a crash.
        expect(text, "lookup_events gave no answer")


def check_errors(folder: Path) -> None:
    class Denied(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            json_call = "json" in self.headers.get("Content-Type", "")
            text = (
                '{"__type":"AccessDeniedException","message":"not authorized to perform: test"}'
                if json_call
                else "<ErrorResponse><Error><Code>AccessDenied</Code><Message>not authorized to "
                "perform: test</Message></Error></ErrorResponse>"
            )
            self.send_response(400 if json_call else 403)
            self.send_header("Content-Type", self.headers.get("Content-Type", "text/xml"))
            self.send_header("Content-Length", str(len(text)))
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *_: object) -> None:
            pass

    denied = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Denied)
    threading.Thread(target=denied.serve_forever, daemon=True).start()
    endpoint = f"http://127.0.0.1:{denied.server_port}"
    now = dt.datetime.now(dt.UTC)
    start = (now - dt.timedelta(hours=1)).isoformat(timespec="seconds")
    end = now.isoformat(timespec="seconds")
    for label, config, words in (
        ("denied", profile(folder, "denied", endpoint), ("AccessDenied", "not authorized")),
        ("no credentials", profile(folder, "empty", endpoint, keys=False), ("credentials",)),
    ):
        for name, tool, arguments in (
            ("cloudwatch", "get_active_alarms", {}),
            ("cloudwatch", "describe_log_groups", {}),
            (
                "cloudwatch",
                "execute_log_insights_query",
                {
                    "log_group_names": ["/app/api"],
                    "start_time": start,
                    "end_time": end,
                    "query_string": "fields @message | limit 1",
                },
            ),
            ("cloudtrail", "lookup_events", {"start_time": start, "end_time": end}),
        ):
            with Server(name, config) as server:
                ok, text = server.call(tool, **arguments)
                if tool == "execute_log_insights_query":
                    # The call succeeds, and the result says that the query failed, and why.
                    failed = failed_query(text)
                    expect(any(w in failed for w in words), f"{tool}, {label}: {text[:200]}")
                else:
                    # The server hides the reason. The skill tells the agent not to guess it.
                    expect(not ok and tool in text, f"{tool}, {label}: {text[:200]}")
    denied.shutdown()


def main() -> int:
    port = free_port()
    uvx = shutil.which("uvx")
    moto = subprocess.Popen(  # noqa: S603
        [
            uvx,
            "-q",
            "--python",
            "3.13",
            "--from",
            "moto[server]==5.2.6",
            "moto_server",
            "-p",
            str(port),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    endpoint = f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(endpoint, timeout=2)  # noqa: S310 - local
                break
            except OSError:
                time.sleep(1)
        else:
            raise SystemExit("moto did not start")
        # Credentials that the servers must ignore.
        os.environ |= {"AWS_ACCESS_KEY_ID": "OTHER", "AWS_SECRET_ACCESS_KEY": "OTHER"}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            check_reads(endpoint, Path(folder))
            check_errors(Path(folder))
    finally:
        if os.name == "nt":
            subprocess.run(  # noqa: S603
                ["taskkill", "/F", "/T", "/PID", str(moto.pid)],  # noqa: S607
                capture_output=True,
                check=False,
            )
        moto.kill()
        moto.wait()
    print(
        "\n".join(problems)
        or f"cloudwatch, cloudtrail: {calls} calls on a simulated AWS as expected."
    )
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
