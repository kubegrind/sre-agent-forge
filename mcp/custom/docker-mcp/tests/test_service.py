import json
import struct

import pytest

from docker_mcp.errors import DockerToolError
from tests.conftest import container


def frame(stream: int, text: str) -> bytes:
    data = text.encode()
    return struct.pack(">BxxxI", stream, len(data)) + data


def test_inspect_never_returns_secret_values(engine, reader):
    engine.add("/containers/web/json", container())
    result = reader.inspect_container("web")
    text = json.dumps(result)
    for secret in ("hunter2-value", "s.secretlabel", "tok-secret", "fake-cmd-value"):
        assert secret not in text
    assert result["config"]["env_names"] == ["PATH", "DB_PASSWORD"]
    assert result["config"]["compose"] == {"com.docker.compose.project": "shop"}
    assert result["host_config"]["LogOptionNames"] == ["splunk-token"]
    assert result["restart_count"] == 4


def test_inspect_reports_oom_and_health(engine, reader):
    health = {
        "Status": "unhealthy",
        "FailingStreak": 9,
        "Log": [{"ExitCode": 1, "Output": f"try {n} password=p{n}"} for n in range(8)],
    }
    engine.add("/containers/web/json", container(OOMKilled=True, ExitCode=137, Health=health))
    result = reader.inspect_container("web")
    assert result["state"]["OOMKilled"] is True and result["state"]["ExitCode"] == 137
    assert result["health"]["status"] == "unhealthy"
    assert len(result["health"]["log"]) == 5
    assert "p7" not in json.dumps(result["health"])


def test_logs_are_demultiplexed_redacted_and_keep_the_newest(engine, make_reader):
    engine.add("/containers/web/json", container())
    lines = [frame(1, f"line {n} token=abc{n}def\n") for n in range(400)]
    engine.add("/containers/web/logs", frame(2, "first\n") + b"".join(lines))
    reader = make_reader(max_log_bytes=1024)
    result = reader.get_container_logs("web", tail_lines=100, since_seconds=60, timestamps=True)
    assert result["truncated"] is True
    assert "line 399" in result["logs"] and "first" not in result["logs"]
    assert "abc399def" not in result["logs"] and "[REDACTED]" in result["logs"]
    assert "\x01" not in result["logs"]
    query = engine.query("/containers/web/logs")
    assert query["tail"] == ["100"] and "follow" not in query
    assert int(query["since"][0]) > 0


def test_log_tail_is_capped_by_settings(engine, make_reader):
    engine.add("/containers/web/json", container())
    engine.add("/containers/web/logs", b"")
    make_reader(max_log_lines=50).get_container_logs("web", 5000, None, False)
    assert engine.query("/containers/web/logs")["tail"] == ["50"]


def test_tty_logs_are_not_demultiplexed(engine, reader):
    payload = container()
    payload["Config"]["Tty"] = True
    engine.add("/containers/web/json", payload)
    engine.add("/containers/web/logs", b"plain output\n")
    assert reader.get_container_logs("web", 10, None, False)["logs"] == "plain output\n"


def test_label_scope_hides_other_containers(engine, make_reader):
    engine.add("/containers/web/json", container())
    reader = make_reader(container_label="team=sre")
    with pytest.raises(DockerToolError, match="404"):
        reader.inspect_container("web")
    with pytest.raises(DockerToolError, match="404"):
        reader.get_container_logs("web", 10, None, False)
    # The logs were never requested.
    assert [path for _, path, _ in engine.requests] == ["/containers/web/json"] * 2


def test_label_scope_filters_lists_and_events(engine, make_reader):
    engine.add("/containers/json", [])
    engine.add("/events", b"")
    reader = make_reader(container_label="team=sre")
    reader.list_containers(all=True, name=None, label=None, limit=10)
    assert json.loads(engine.query("/containers/json")["filters"][0]) == {"label": ["team=sre"]}
    reader.get_events(600, None, None, 10)
    assert json.loads(engine.query("/events")["filters"][0]) == {"label": ["team=sre"]}


def test_stats(engine, reader):
    engine.add("/containers/web/json", container())
    engine.add(
        "/containers/web/stats",
        {
            "cpu_stats": {
                "cpu_usage": {"total_usage": 3_000_000},
                "system_cpu_usage": 20_000_000,
                "online_cpus": 2,
                "throttling_data": {"periods": 10, "throttled_periods": 7, "throttled_time": 5},
            },
            "precpu_stats": {
                "cpu_usage": {"total_usage": 1_000_000},
                "system_cpu_usage": 10_000_000,
            },
            "memory_stats": {"usage": 200, "limit": 1000, "stats": {"inactive_file": 50}},
        },
    )
    result = reader.get_container_stats("web")
    assert result["cpu_percent"] == 40.0
    assert result["throttling"]["throttled_periods"] == 7
    assert result["memory"]["usage_bytes"] == 150 and result["memory"]["percent"] == 15.0
    assert result["memory"]["limit_set"] is True
    assert engine.query("/containers/web/stats") == {"stream": ["false"]}


def test_stats_of_a_stopped_container(engine, reader):
    engine.add("/containers/web/json", container(Running=False, Status="exited"))
    with pytest.raises(DockerToolError, match="not running"):
        reader.get_container_stats("web")


def test_events_hide_exec_keep_newest_and_are_bounded(engine, reader):
    lines = [
        {"Type": "container", "Action": "exec_start: /bin/sh -c curl -f localhost", "Actor": {}},
        *(
            {
                "Type": "container",
                "Action": "die",
                "Actor": {
                    "ID": "f" * 64,
                    "Attributes": {"name": f"c{n}", "exitCode": "137", "secret.label": "x"},
                },
                "timeNano": n,
            }
            for n in range(5)
        ),
    ]
    engine.add("/events", "\n".join(json.dumps(line) for line in lines).encode())
    result = reader.get_events(600, None, "container", 3)
    assert result["exec_events_hidden"] == 1
    assert [event["attributes"]["name"] for event in result["events"]] == ["c2", "c3", "c4"]
    assert "secret.label" not in json.dumps(result)
    query = engine.query("/events")
    assert int(query["until"][0]) - int(query["since"][0]) == 600
    assert json.loads(query["filters"][0]) == {"type": ["container"]}


def test_image_history_is_redacted(engine, reader):
    engine.add(
        "/images/shop/api:2.4/json",
        {"Id": "sha256:" + "b" * 64, "Config": {"Env": ["API_KEY=zzz-secret"], "User": "10001"}},
    )
    engine.add(
        "/images/shop/api:2.4/history",
        [{"CreatedBy": "RUN fetch --auth 'Bearer fake-history-value' x", "Size": 1}],
    )
    result = reader.inspect_image("shop/api:2.4")
    text = json.dumps(result)
    assert "zzz-secret" not in text and "fake-history-value" not in text
    assert result["config"]["env_names"] == ["API_KEY"]


def test_disk_usage_summary(engine, reader):
    engine.add(
        "/system/df",
        {
            "LayersSize": 10,
            "Images": [{"Containers": 0}, {"Containers": 2}],
            "Containers": [{"Names": ["/a"], "SizeRw": 5}],
            "Volumes": [{"Name": "v", "UsageData": {"Size": -1, "RefCount": 0}}],
            "BuildCache": [{"Size": 7, "InUse": False}, {"Size": 3, "InUse": True}],
        },
    )
    result = reader.get_disk_usage()
    assert result["images"] == {"count": 2, "unused": 1}
    assert result["volumes"]["size_bytes"] == 0 and result["volumes"]["unused"] == 1
    assert result["build_cache"]["reclaimable_bytes"] == 7


def test_engine_info_redacts_proxy_credentials(engine, reader):
    engine.add("/version", {"Version": "29.8.2"})
    engine.add("/info", {"HTTPProxy": "http://user:p4ssw0rd@proxy:3128", "Warnings": ["x"]})
    result = reader.get_engine_info()
    assert "p4ssw0rd" not in json.dumps(result)
