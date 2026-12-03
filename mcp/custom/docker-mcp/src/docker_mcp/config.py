"""Settings, read from environment variables only."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from docker_mcp.errors import DockerToolError
from docker_mcp.validation import label

PREFIX = "DOCKER_MCP_"
_TCP = re.compile(r"tcp://([A-Za-z0-9.-]{1,253}|\[[0-9A-Fa-f:]{2,39}\]):(\d{1,5})")


class SettingsError(ValueError):
    """Invalid configuration."""


@dataclass(frozen=True)
class Endpoint:
    """Where the Docker API is: a Unix socket path, or a host and port reached over plain HTTP."""

    socket_path: str | None = None
    host: str | None = None
    port: int | None = None

    def __str__(self) -> str:
        return (
            f"unix://{self.socket_path}" if self.socket_path else f"tcp://{self.host}:{self.port}"
        )


def parse_endpoint(value: str) -> Endpoint:
    if value.startswith("unix://"):
        path = value.removeprefix("unix://")
        if not Path(path).is_absolute() and not path.startswith("/"):
            raise SettingsError(f"{PREFIX}HOST: a unix:// path must be absolute")
        return Endpoint(socket_path=path)
    match = _TCP.fullmatch(value)
    if match and 0 < int(match[2]) < 65536:
        return Endpoint(host=match[1].strip("[]"), port=int(match[2]))
    raise SettingsError(f"{PREFIX}HOST must be unix:///absolute/path or tcp://host:port")


@dataclass(frozen=True)
class Settings:
    endpoint: Endpoint | None = None
    container_label: str | None = None
    max_log_lines: int = 500
    max_log_bytes: int = 64 * 1024
    max_items: int = 200
    max_events: int = 500
    request_timeout_seconds: int = 15
    audit_log: str | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        # No default: the server never falls back to the root-equivalent local socket by itself.
        raw = env.get(f"{PREFIX}HOST", "").strip()
        endpoint = parse_endpoint(raw) if raw else None
        scope = env.get(f"{PREFIX}CONTAINER_LABEL", "").strip() or None
        if scope:
            try:
                label(scope)
            except DockerToolError as exc:
                raise SettingsError(f"{PREFIX}CONTAINER_LABEL: {exc}") from exc
        audit = env.get(f"{PREFIX}AUDIT_LOG", "").strip() or None
        if audit and not Path(audit).is_absolute():
            raise SettingsError(f"{PREFIX}AUDIT_LOG must be an absolute path")
        return cls(
            endpoint=endpoint,
            container_label=scope,
            max_log_lines=_int(env, "MAX_LOG_LINES", cls.max_log_lines, 1, 5000),
            max_log_bytes=_int(env, "MAX_LOG_BYTES", cls.max_log_bytes, 1024, 512 * 1024),
            max_items=_int(env, "MAX_ITEMS", cls.max_items, 1, 500),
            max_events=_int(env, "MAX_EVENTS", cls.max_events, 1, 2000),
            request_timeout_seconds=_int(
                env, "REQUEST_TIMEOUT_SECONDS", cls.request_timeout_seconds, 1, 60
            ),
            audit_log=audit,
        )


def _int(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = env.get(PREFIX + name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise SettingsError(f"{PREFIX}{name} must be an integer") from None
    if not low <= value <= high:
        raise SettingsError(f"{PREFIX}{name} must be between {low} and {high}")
    return value
