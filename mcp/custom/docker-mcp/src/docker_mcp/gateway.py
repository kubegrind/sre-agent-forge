"""The only path to the Docker Engine API: GET requests against an explicit allowlist.

Whoever reaches the Docker API is root on the host, so this layer is not the access control. Put a
proxy that allows only these requests in front of the socket (see the README). This layer makes
exec, attach, file copy and export, image export, secrets, plugins, swarm objects and every write
unreachable from this process even when the proxy is missing or too broad.
"""

from __future__ import annotations

import http.client
import json
import logging
import re
import socket
from typing import Any
from urllib.parse import urlencode

from docker_mcp.config import Endpoint, Settings
from docker_mcp.errors import DockerToolError, ForbiddenRequestError
from docker_mcp.redaction import strip_all

logger = logging.getLogger(__name__)

MAX_RESPONSE_BYTES = 16 * 1024 * 1024

_ID = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"
_IMAGE = r"[A-Za-z0-9][A-Za-z0-9._/:@-]{0,511}"
# Path pattern, then the query keys allowed on it. "follow" and "stream=true" are never allowed:
# they hold the connection open. archive, export, attach, exec and get are absent on purpose:
# they read files or whole filesystems, or run commands.
_RULES: tuple[tuple[re.Pattern[str], frozenset[str]], ...] = tuple(
    (re.compile(pattern), frozenset(keys))
    for pattern, keys in (
        (r"/_ping", ()),
        (r"/version", ()),
        (r"/info", ()),
        (r"/containers/json", ("all", "limit", "filters")),
        (rf"/containers/{_ID}/json", ()),
        (rf"/containers/{_ID}/logs", ("stdout", "stderr", "since", "until", "timestamps", "tail")),
        (rf"/containers/{_ID}/stats", ("stream",)),
        (rf"/containers/{_ID}/top", ()),
        (rf"/containers/{_ID}/changes", ()),
        (r"/events", ("since", "until", "filters")),
        (r"/images/json", ("filters", "digests")),
        (rf"/images/{_IMAGE}/json", ()),
        (rf"/images/{_IMAGE}/history", ()),
        (r"/networks", ("filters",)),
        (rf"/networks/{_ID}", ()),
        (r"/volumes", ("filters",)),
        (r"/system/df", ()),
    )
)


def check_request(path: str, query: dict[str, str]) -> None:
    """Raise unless the request is on the allowlist. Called on what is actually sent."""
    if ".." in path or "//" in path:
        raise ForbiddenRequestError("Request blocked: path is not on the read-only allowlist.")
    rule = next((keys for pattern, keys in _RULES if pattern.fullmatch(path)), None)
    if rule is None:
        raise ForbiddenRequestError("Request blocked: path is not on the read-only allowlist.")
    if not set(query) <= rule:
        raise ForbiddenRequestError("Request blocked: query parameter is not allowed.")
    if path == "/events" and "until" not in query:
        raise ForbiddenRequestError("Request blocked: events need an end time.")
    if path.endswith("/stats") and query.get("stream") != "false":
        raise ForbiddenRequestError("Request blocked: stats must not stream.")


class _UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float):
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect(self._path)
        except OSError:
            sock.close()
            raise
        self.sock = sock


class ReadOnlyGateway:
    def __init__(self, settings: Settings):
        self._settings = settings

    def _connection(self, endpoint: Endpoint, timeout: float) -> http.client.HTTPConnection:
        if endpoint.socket_path:
            return _UnixConnection(endpoint.socket_path, timeout)
        return http.client.HTTPConnection(endpoint.host, endpoint.port, timeout=timeout)

    def get_json(self, path: str, query: dict[str, Any] | None = None) -> Any:
        body, truncated = self.get_bytes(path, query, MAX_RESPONSE_BYTES)
        if truncated:
            raise DockerToolError("Response too large. Narrow the filter.")
        try:
            # Stripped here rather than per field, so that no field can be forgotten.
            return strip_all(json.loads(body))
        except (ValueError, RecursionError) as exc:
            raise DockerToolError("Docker API returned invalid JSON.") from exc

    def get_bytes(
        self, path: str, query: dict[str, Any] | None, max_bytes: int, timeout: int | None = None
    ) -> tuple[bytes, bool]:
        endpoint = self._settings.endpoint
        if endpoint is None:
            raise DockerToolError(
                "DOCKER_MCP_HOST is not set. Point it at a read-only socket proxy, see the README."
            )
        query = {
            key: (str(value).lower() if isinstance(value, bool) else str(value))
            for key, value in (query or {}).items()
            if value is not None
        }
        check_request(path, query)
        target = path + (f"?{urlencode(query)}" if query else "")
        connection = self._connection(endpoint, timeout or self._settings.request_timeout_seconds)
        try:
            connection.request("GET", target, headers={"Accept": "application/json"})
            response = connection.getresponse()
            if not 200 <= response.status <= 299:
                raise _status_error(response.status)
            body = response.read(max_bytes + 1)
        except (OSError, http.client.HTTPException) as exc:
            logger.warning("Docker API unreachable: %s", type(exc).__name__)
            raise DockerToolError(
                f"Could not reach the Docker API at {endpoint} ({type(exc).__name__}). Check that "
                "the proxy runs and DOCKER_MCP_HOST points at it."
            ) from exc
        finally:
            connection.close()
        return body[:max_bytes], len(body) > max_bytes


def _status_error(status: int) -> DockerToolError:
    """Map a status to guidance. The body is withheld: it can carry engine-controlled text."""
    message = {
        400: "Bad request. Check the arguments.",
        401: "Unauthorized by the proxy in front of the Docker API.",
        403: "Forbidden by the proxy in front of the Docker API: the read is not on its allowlist.",
        404: "Not found. Check the name or ID.",
        409: "Conflict. The container may not be running.",
        500: "The Docker engine reported an internal error.",
        503: "The Docker engine is unavailable.",
    }.get(status, "Request failed.")
    return DockerToolError(f"Docker API error {status}: {message}")
