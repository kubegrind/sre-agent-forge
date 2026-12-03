"""A stub Docker Engine API on localhost, so tests run the real gateway, service and MCP layers."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from docker_mcp.config import Endpoint, Settings
from docker_mcp.gateway import ReadOnlyGateway
from docker_mcp.service import DockerReader


class StubEngine:
    def __init__(self):
        self.routes: dict[str, tuple[int, bytes]] = {}
        self.requests: list[tuple[str, str, dict[str, list[str]]]] = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self):
                parts = urlsplit(self.path)
                stub.requests.append((self.command, parts.path, parse_qs(parts.query)))
                status, raw = stub.routes.get(parts.path, (404, b'{"message":"leaky-body"}'))
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = _handle

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def add(self, path: str, body: object, status: int = 200) -> None:
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.routes[path] = (status, raw)

    def query(self, path: str) -> dict[str, list[str]]:
        return next(query for _, seen, query in reversed(self.requests) if seen == path)


@pytest.fixture
def engine():
    stub = StubEngine()
    yield stub
    stub.server.shutdown()
    stub.server.server_close()


def settings_for(engine: StubEngine, **overrides) -> Settings:
    endpoint = Endpoint(host="127.0.0.1", port=engine.port)
    return Settings(endpoint=endpoint, request_timeout_seconds=2, **overrides)


@pytest.fixture
def make_reader(engine):
    def make(**overrides) -> DockerReader:
        settings = settings_for(engine, **overrides)
        return DockerReader(ReadOnlyGateway(settings), settings)

    return make


@pytest.fixture
def reader(make_reader):
    return make_reader()


def container(name="web", **state) -> dict:
    """An inspect payload with a secret in its environment and a label outside Compose."""
    return {
        "Id": "3f2a9c1d7b44" + "0" * 52,
        "Name": f"/{name}",
        "Created": "2026-12-03T09:00:00Z",
        "Image": "sha256:" + "a" * 64,
        "RestartCount": 4,
        "State": {"Status": "running", "Running": True, "ExitCode": 0, "OOMKilled": False} | state,
        "Config": {
            "Image": "shop/web:3.1",
            "User": "",
            "Cmd": ["serve", "--token=fake-cmd-value"],
            "Env": ["PATH=/usr/bin", "DB_PASSWORD=hunter2-value"],
            "Tty": False,
            "Labels": {"com.docker.compose.project": "shop", "vault.token": "s.secretlabel"},
        },
        "HostConfig": {
            "Privileged": False,
            "Memory": 268435456,
            "LogConfig": {"Type": "json-file", "Config": {"splunk-token": "tok-secret"}},
        },
        "Mounts": [{"Type": "volume", "Name": "data", "Destination": "/data", "RW": True}],
        "NetworkSettings": {"Networks": {"shop_default": {"IPAddress": "172.20.0.4"}}},
    }
