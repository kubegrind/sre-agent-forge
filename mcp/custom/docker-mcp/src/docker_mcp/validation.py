"""Input validation. Values reach a URL path or a filter only after passing through here."""

from __future__ import annotations

import re

from docker_mcp.errors import DockerToolError

# Container and network names as Docker accepts them, or a hexadecimal ID prefix.
_OBJECT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
# A Docker image reference: [registry[:port]/]path[:tag][@digest]. No "..", no "//", no "?".
_COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
_IMAGE = re.compile(
    rf"(?:[A-Za-z0-9.-]+(?::\d{{1,5}})?/)?{_COMPONENT}(?:/{_COMPONENT}){{0,8}}"
    r"(?::[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?(?:@sha256:[a-f0-9]{64})?"
    r"|sha256:[a-f0-9]{12,64}|[a-f0-9]{12,64}"
)
# key or key=value, as in Docker label filters.
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\-/]{0,127}(?:=[A-Za-z0-9_.\-/:@]{0,128})?")
_VOLUME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,254}")


def _check(kind: str, value: str, pattern: re.Pattern[str], hint: str) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value) or ".." in value:
        raise DockerToolError(f"Invalid {kind}: expected {hint}.")
    return value


def container(value: str) -> str:
    return _check(
        "container", value, _OBJECT, "a container name or ID (letters, digits, '_', '.', '-')"
    )


def network(value: str) -> str:
    return _check("network", value, _OBJECT, "a network name or ID")


def volume(value: str) -> str:
    return _check("volume", value, _VOLUME, "a volume name")


def image(value: str) -> str:
    return _check(
        "image", value, _IMAGE, "an image reference such as nginx:1.27, ghcr.io/org/app@sha256:..."
    )


def label(value: str) -> str:
    return _check("label filter", value, _LABEL, "'key' or 'key=value'")
