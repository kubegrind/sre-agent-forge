"""Security tests of the only path to the engine."""

import socket

import pytest

from docker_mcp.config import Endpoint, Settings
from docker_mcp.errors import DockerToolError, ForbiddenRequestError
from docker_mcp.gateway import ReadOnlyGateway, check_request
from tests.conftest import settings_for

BLOCKED_PATHS = [
    # Read files or whole filesystems
    "/containers/web/archive",
    "/containers/web/export",
    "/images/get",
    "/images/busybox/get",
    "/images/busybox:1.37/get",
    # Run commands or attach to processes
    "/containers/web/exec",
    "/exec/abc/json",
    "/exec/abc/start",
    "/containers/web/attach",
    "/containers/web/attach/ws",
    # Swarm, plugins, sessions and other surfaces
    "/secrets",
    "/configs",
    "/services",
    "/nodes",
    "/swarm",
    "/plugins",
    "/session",
    "/distribution/busybox/json",
    "/auth",
    "/build",
    # Traversal and encoding tricks
    "/containers/web/../web/archive",
    "/containers/../secrets",
    "/containers/web/json/../archive",
    "//containers/json",
    "/containers/%2e%2e/archive",
    "/containers/web/json\n",
    "/v1.44/containers/web/archive",
    "",
]


@pytest.mark.parametrize("path", BLOCKED_PATHS)
def test_paths_outside_allowlist_are_blocked(path, engine):
    with pytest.raises(ForbiddenRequestError):
        check_request(path, {})
    with pytest.raises(ForbiddenRequestError):
        ReadOnlyGateway(settings_for(engine)).get_json(path)
    assert engine.requests == []


@pytest.mark.parametrize(
    ("path", "query"),
    [
        ("/containers/web/logs", {"follow": "true"}),
        ("/containers/web/stats", {"stream": "true"}),
        ("/containers/web/stats", {}),
        ("/containers/web/top", {"ps_args": "aux"}),
        ("/containers/json", {"size": "true"}),
        ("/events", {"since": "1"}),
        ("/events", {"until": "2", "follow": "1"}),
    ],
)
def test_streaming_and_unlisted_queries_are_blocked(path, query, engine):
    with pytest.raises(ForbiddenRequestError):
        check_request(path, query)
    with pytest.raises(ForbiddenRequestError):
        ReadOnlyGateway(settings_for(engine)).get_bytes(path, query, 1024)
    assert engine.requests == []


@pytest.mark.parametrize(
    "path",
    [
        "/version",
        "/info",
        "/containers/json",
        "/containers/web/json",
        "/containers/3f2a9c1d7b44/logs",
        "/images/ghcr.io/org/app:1.2/json",
        "/images/busybox@sha256:" + "a" * 64 + "/history",
        "/networks/shop_default",
        "/system/df",
    ],
)
def test_allowed_paths(path):
    check_request(path, {"stream": "false"} if path.endswith("/stats") else {})


def test_only_get_is_sent(engine):
    engine.add("/containers/json", [])
    ReadOnlyGateway(settings_for(engine)).get_json("/containers/json", {"all": True})
    assert [(method, path) for method, path, _ in engine.requests] == [("GET", "/containers/json")]
    assert engine.query("/containers/json") == {"all": ["true"]}


def test_error_body_is_withheld(engine):
    engine.add("/containers/web/json", {"message": "leaky-body ghp_" + "x" * 30}, status=500)
    with pytest.raises(DockerToolError) as error:
        ReadOnlyGateway(settings_for(engine)).get_json("/containers/web/json")
    assert "leaky" not in str(error.value)
    assert "500" in str(error.value)


def test_proxy_denial_is_explained(engine):
    engine.add("/containers/web/json", b"Forbidden", status=403)
    with pytest.raises(DockerToolError, match="proxy"):
        ReadOnlyGateway(settings_for(engine)).get_json("/containers/web/json")


def test_unset_host_is_a_clear_error(engine):
    with pytest.raises(DockerToolError, match="DOCKER_MCP_HOST is not set"):
        ReadOnlyGateway(Settings()).get_json("/version")


def test_response_size_is_limited(engine):
    engine.add("/containers/web/logs", b"x" * 5000)
    body, truncated = ReadOnlyGateway(settings_for(engine)).get_bytes(
        "/containers/web/logs", {"tail": 5}, 1000
    )
    assert len(body) == 1000 and truncated


def test_unreachable_engine_is_a_clear_error(engine):
    engine.server.shutdown()
    engine.server.server_close()
    with pytest.raises(DockerToolError, match="Could not reach"):
        ReadOnlyGateway(settings_for(engine)).get_json("/version")


def test_slow_engine_times_out():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    settings = Settings(
        endpoint=Endpoint(host="127.0.0.1", port=listener.getsockname()[1]),
        request_timeout_seconds=1,
    )
    try:
        with pytest.raises(DockerToolError, match="TimeoutError|timeout"):
            ReadOnlyGateway(settings).get_json("/version")
    finally:
        listener.close()
