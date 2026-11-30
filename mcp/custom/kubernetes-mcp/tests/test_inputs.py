import time

import pytest

from kubernetes_mcp.config import Settings, SettingsError
from kubernetes_mcp.errors import KubernetesToolError
from kubernetes_mcp.redaction import MASK, clean, redact, strip_all
from kubernetes_mcp.validation import (
    validate_label_selector,
    validate_name,
    validate_namespace,
)

BAD_NAMES = ["", "UPPER", "a/b", "../x", "a b", "-a", "a-", "a\n", "a%2f", "a?x=1", "a,b=c", "é"]


@pytest.mark.parametrize("value", [*BAD_NAMES, "a.b", "a" * 64, None, 5])
def test_bad_namespaces(value):
    with pytest.raises(KubernetesToolError):
        validate_namespace(value)


@pytest.mark.parametrize("value", [*BAD_NAMES, "a..b", ".a", "a.", "a" * 254])
def test_bad_names(value):
    with pytest.raises(KubernetesToolError) as caught:
        validate_name("pod", value)
    if len(value) > 3:
        assert value not in str(caught.value)


@pytest.mark.parametrize("value", ["a", "web-7f9c8d-x2x", "ip-10-0-0-1.ec2.internal", "a" * 200])
def test_good_names(value):
    assert validate_name("pod", value) == value


def test_label_selectors():
    for good in ("app=web", "app in (a, b),!legacy", "app.kubernetes.io/name=x"):
        assert validate_label_selector(good) == good
    for bad in ("", "a=b&watch=true", "a=b#", "a=b\n", "x" * 513):
        with pytest.raises(KubernetesToolError):
            validate_label_selector(bad)


def test_settings_defaults_and_overrides():
    assert Settings.from_env({}) == Settings()
    settings = Settings.from_env(
        {
            "KUBERNETES_MCP_ALLOWED_NAMESPACES": "web, api",
            "KUBERNETES_MCP_MAX_LOG_LINES": "50",
            "KUBERNETES_MCP_CONTEXT": "dev",
        }
    )
    assert settings.allowed_namespaces == {"web", "api"}
    assert (settings.max_log_lines, settings.context) == (50, "dev")


@pytest.mark.parametrize(
    "env",
    [
        {"AUTH_MODE": "magic"},
        {"ALLOWED_NAMESPACES": ","},
        {"ALLOWED_NAMESPACES": "ok,../bad"},
        {"MAX_LOG_LINES": "0"},
        {"MAX_LOG_LINES": "many"},
        {"MAX_LOG_BYTES": "999999999"},
    ],
)
def test_invalid_settings_fail_closed(env):
    with pytest.raises(SettingsError):
        Settings.from_env({f"KUBERNETES_MCP_{key}": value for key, value in env.items()})


# Built by concatenation so secret scanners do not flag this file.
SECRET = "s3cr3t" + "Value99"


@pytest.mark.parametrize(
    "text",
    [
        f"password={SECRET}",
        f"DB_PASSWORD: {SECRET}",
        f'{{"client_secret": "{SECRET}"}}',
        f'{{\\"token\\":\\"{SECRET}\\"}}',
        f"api_key='{SECRET} with spaces'",
        f"GET /?access_token={SECRET}&page=1",
        f"Authorization: Bearer {SECRET}",
        f"Authorization: Basic {SECRET}AAAAAAAA==",
        f"postgres://app:{SECRET}@db:5432/x",
        "ey" + f"Jhbaaaaaaaaaa.eyJzdWI{SECRET}.sig",
        "AK" + "IA" + "ABCDEFGHIJKLMNOP",
        "gh" + "p_" + "a" * 36,
        "xo" + "xb-" + "1234567890-abcdef",
        "gl" + "pat-" + "a" * 20,
    ],
)
def test_credentials_are_redacted(text):
    result = redact(text)
    assert MASK in result
    assert SECRET not in result


PEM = "-----{} RSA PRIVATE" + " KEY-----"


@pytest.mark.parametrize(
    "text",
    [
        f"a\n{PEM.format('BEGIN')}\n{SECRET}\n{PEM.format('END')}\nb",
        f"a\n{PEM.format('BEGIN')}\n{SECRET}",
        f"{SECRET}\n{PEM.format('END')}\nb",
    ],
)
def test_private_keys_are_redacted_even_when_cut(text):
    assert SECRET not in redact(text)


def test_ordinary_text_survives():
    text = 'MountVolume failed: secret "db" not found, retry in 5s\n\tat main.py:10'
    assert redact(text) == text


def test_control_sequences_are_stripped():
    assert redact("\x1b[31mred\x1b[0m\x07 a\u202eb\u200bc") == "red abc"


def test_escape_sequences_cannot_hide_a_secret():
    assert SECRET not in redact(f"pass\x1b[0mword={SECRET}")


def test_strip_all_covers_keys_and_nested_values():
    hostile = {"k\u202e": ["\x1b[31ma", {"b\x07": "c\u200b\n"}], "n": 1, "t": True, "x": None}
    expected = {"k": ["a", {"b": "c\n"}], "n": 1, "t": True, "x": None}
    assert strip_all(hostile) == expected


def test_clean_truncates():
    assert clean(None) is None
    assert clean("x" * 50, 10) == "x" * 10 + "...[truncated]"


@pytest.mark.parametrize(
    "unit", ["a", "token", "token=", 'token="', "://a:", "eyJ", "\x1b[", "pwd"]
)
def test_redaction_is_fast_on_hostile_input(unit):
    size = 512 * 1024
    start = time.perf_counter()
    redact(unit * (size // len(unit)))
    assert time.perf_counter() - start < 5
