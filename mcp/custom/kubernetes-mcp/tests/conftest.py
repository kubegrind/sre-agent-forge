"""A stub Kubernetes API on localhost, so tests run the real client, gateway and MCP layers."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest
import urllib3
from kubernetes import client

from kubernetes_mcp.config import Settings
from kubernetes_mcp.gateway import ReadOnlyGateway
from kubernetes_mcp.service import KubernetesReader


class StubApi:
    def __init__(self):
        self.routes: dict[str, tuple[int, object]] = {}
        self.pages: dict[str, list[tuple[int, object]]] = {}
        self.requests: list[tuple[str, str, dict[str, list[str]], dict[str, str]]] = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self):
                parts = urlsplit(self.path)
                stub.requests.append(
                    (self.command, parts.path, parse_qs(parts.query), dict(self.headers))
                )
                status, body = stub.routes.get(parts.path, (404, {"message": "leaky-body"}))
                if parts.path in stub.pages:
                    number = int(parse_qs(parts.query).get("continue", ["0"])[0])
                    status, body = stub.pages[parts.path][number]
                raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def add(self, path: str, body: object, status: int = 200) -> None:
        self.routes[path] = (status, body)

    def add_list(self, path: str, *items: dict, more: bool = False) -> None:
        self.add(path, {"metadata": {"continue": "next"} if more else {}, "items": list(items)})

    def add_pages(self, path: str, *pages: list[dict] | int, more: bool = False) -> None:
        """Each page names the next one. A number is an error status instead of a page."""
        self.pages[path] = []
        for number, page in enumerate(pages, 1):
            if isinstance(page, int):
                self.pages[path].append((page, {"message": "leaky-body"}))
                continue
            metadata = {"continue": str(number)} if more or number < len(pages) else {}
            self.pages[path].append((200, {"metadata": metadata, "items": page}))

    def query(self, path: str) -> dict[str, list[str]]:
        return next(query for _, seen, query, _ in reversed(self.requests) if seen == path)


@pytest.fixture
def api():
    stub = StubApi()
    yield stub
    stub.server.shutdown()
    stub.server.server_close()


def build_gateway(url: str, settings: Settings) -> ReadOnlyGateway:
    configuration = client.Configuration()
    configuration.host = url
    configuration.proxy = None
    configuration.no_proxy = "*"
    configuration.api_key = {"authorization": "Bearer stub-token"}
    configuration.retries = urllib3.Retry(total=0)
    return ReadOnlyGateway(settings, configuration)


@pytest.fixture
def make_reader(api):
    def make(**overrides) -> KubernetesReader:
        settings = Settings(request_timeout_seconds=2, **overrides)
        return KubernetesReader(build_gateway(api.url, settings), settings)

    return make


@pytest.fixture
def reader(make_reader):
    return make_reader()
