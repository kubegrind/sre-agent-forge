"""The proxy example must allow what the gateway sends, and nothing the gateway refuses."""

import re
from pathlib import Path

import pytest

from tests.test_gateway import BLOCKED_PATHS

COMPOSE = Path(__file__).resolve().parent.parent / "deploy/socket-proxy.compose.yaml"


def proxy_rule() -> re.Pattern[str]:
    line = next(line for line in COMPOSE.read_text().splitlines() if '"-allowGET=' in line)
    pattern = line.split('"-allowGET=', 1)[1].rsplit('"', 1)[0].replace("\\\\", "\\")
    # socket-proxy anchors the expression itself.
    return re.compile(f"^{pattern}$")


@pytest.mark.parametrize(
    "path",
    [
        "/_ping",
        "/version",
        "/info",
        "/containers/json",
        "/containers/web/json",
        "/containers/web/logs",
        "/containers/web/stats",
        "/containers/web/top",
        "/containers/web/changes",
        "/events",
        "/images/json",
        "/images/ghcr.io/org/app:1.2/json",
        "/images/busybox:1.37/history",
        "/networks",
        "/networks/shop_default",
        "/volumes",
        "/system/df",
    ],
)
def test_proxy_allows_what_the_gateway_sends(path):
    assert proxy_rule().match(path)


@pytest.mark.parametrize(
    "path", [p for p in BLOCKED_PATHS if p and ".." not in p and "//" not in p and "\n" not in p]
)
def test_proxy_refuses_what_the_gateway_refuses(path):
    assert not proxy_rule().match(path)


def test_proxy_is_pinned_and_confined():
    text = COMPOSE.read_text()
    assert re.search(r"socket-proxy:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}", text)
    for setting in ("read_only: true", "cap_drop: [ALL]", "no-new-privileges", "127.0.0.1:"):
        assert setting in text
    assert "allowPOST" not in text and "allowDELETE" not in text and "allowPUT" not in text
