"""An instrumented service whose second version is slow and fails. Values follow the clock."""

from __future__ import annotations

import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

START = time.time()
DEPLOY = START + 45
RATE = 20
BUCKETS = ("0.1", "0.5", "2", "+Inf")


def version_lines(version: str, seconds: float, slow: bool) -> list[str]:
    total = max(seconds, 0) * RATE
    failed = total * (0.2 if slow else 0)
    labels = f'service="api",version="{version}"'
    shares = (0, 0.1, 1, 1) if slow else (0.95, 1, 1, 1)
    lines = [
        f"app_build_info{{{labels}}} 1",
        f'http_requests_total{{{labels},code="200"}} {total - failed}',
        f'http_requests_total{{{labels},code="500"}} {failed}',
        f"http_request_duration_seconds_sum{{{labels}}} {total * (1.2 if slow else 0.05)}",
        f"http_request_duration_seconds_count{{{labels}}} {total}",
    ]
    for bound, share in zip(BUCKETS, shares, strict=True):
        name = "http_request_duration_seconds_bucket"
        lines.append(f'{name}{{{labels},le="{bound}"}} {total * share}')
    return lines


def metrics() -> str:
    now = time.time()
    lines = ["# TYPE http_requests_total counter", "# TYPE http_request_duration_seconds histogram"]
    lines += version_lines("1.3", now - START, slow=False)
    if now >= DEPLOY:
        lines += version_lines("1.4", now - DEPLOY, slow=True)
    lines += [f'cache_entries{{path="/users/{i}"}} 1' for i in range(300)]
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = (str(int(DEPLOY * 1000)) if self.path == "/deployed" else metrics()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        pass


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()  # noqa: S104 - test network only
