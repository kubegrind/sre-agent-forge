"""Settings, read from environment variables only."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from kubernetes_mcp.errors import KubernetesToolError
from kubernetes_mcp.validation import validate_namespace

PREFIX = "KUBERNETES_MCP_"
AUTH_MODES = ("auto", "kubeconfig", "in-cluster")


class SettingsError(ValueError):
    """Invalid configuration."""


@dataclass(frozen=True)
class Settings:
    auth_mode: str = "auto"
    context: str | None = None
    allowed_namespaces: frozenset[str] = frozenset()
    max_log_lines: int = 500
    max_log_bytes: int = 64 * 1024
    max_items: int = 200
    request_timeout_seconds: int = 15

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        auth_mode = env.get(f"{PREFIX}AUTH_MODE", "").strip() or cls.auth_mode
        if auth_mode not in AUTH_MODES:
            raise SettingsError(f"{PREFIX}AUTH_MODE must be one of: {', '.join(AUTH_MODES)}")
        raw = env.get(f"{PREFIX}ALLOWED_NAMESPACES", "")
        names = [name.strip() for name in raw.split(",") if name.strip()]
        # A value such as "," must not silently mean "every namespace".
        if raw.strip() and not names:
            raise SettingsError(f"{PREFIX}ALLOWED_NAMESPACES is set but names no namespace")
        try:
            namespaces = frozenset(validate_namespace(name) for name in names)
        except KubernetesToolError as exc:
            raise SettingsError(f"{PREFIX}ALLOWED_NAMESPACES: {exc}") from exc
        return cls(
            auth_mode=auth_mode,
            context=env.get(f"{PREFIX}CONTEXT", "").strip() or None,
            allowed_namespaces=namespaces,
            max_log_lines=_int(env, "MAX_LOG_LINES", cls.max_log_lines, 1, 5000),
            max_log_bytes=_int(env, "MAX_LOG_BYTES", cls.max_log_bytes, 1024, 512 * 1024),
            max_items=_int(env, "MAX_ITEMS", cls.max_items, 1, 500),
            request_timeout_seconds=_int(
                env, "REQUEST_TIMEOUT_SECONDS", cls.request_timeout_seconds, 1, 60
            ),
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
