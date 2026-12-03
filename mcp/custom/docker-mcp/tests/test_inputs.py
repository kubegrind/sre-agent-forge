import pytest

from docker_mcp import validation
from docker_mcp.config import Endpoint, Settings, SettingsError, parse_endpoint
from docker_mcp.errors import DockerToolError


@pytest.mark.parametrize("value", ["web", "shop-api-1", "3f2a9c1d7b44", "a.b_c-d"])
def test_valid_container_names(value):
    assert validation.container(value) == value


@pytest.mark.parametrize(
    "value", ["", "../x", "a/b", "a b", "a?b", "-x", "x" * 129, "a..b", "web\n", "%2e"]
)
def test_invalid_container_names(value):
    with pytest.raises(DockerToolError):
        validation.container(value)


@pytest.mark.parametrize(
    "value",
    [
        "nginx",
        "nginx:1.27",
        "library/nginx:1.27-alpine",
        "ghcr.io/org/app:1.2.3",
        "registry.example.com:5000/team/app@sha256:" + "a" * 64,
        "sha256:" + "a" * 64,
        "a" * 12,
    ],
)
def test_valid_images(value):
    assert validation.image(value) == value


@pytest.mark.parametrize(
    "value", ["", "../etc", "nginx/../get", "nginx?x=1", "Nginx", "a//b", "nginx:", "x y"]
)
def test_invalid_images(value):
    with pytest.raises(DockerToolError):
        validation.image(value)


def test_endpoints():
    assert parse_endpoint("unix:///var/run/docker.sock") == Endpoint(
        socket_path="/var/run/docker.sock"
    )
    assert parse_endpoint("tcp://127.0.0.1:23750") == Endpoint(host="127.0.0.1", port=23750)
    assert parse_endpoint("tcp://[::1]:2375") == Endpoint(host="::1", port=2375)
    for bad in ("unix://relative.sock", "tcp://host", "https://host:1", "tcp://h:0", "npipe://x"):
        with pytest.raises(SettingsError):
            parse_endpoint(bad)


def test_no_host_means_no_endpoint():
    assert Settings.from_env({}).endpoint is None


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MAX_LOG_LINES", "0"),
        ("MAX_LOG_BYTES", "abc"),
        ("REQUEST_TIMEOUT_SECONDS", "120"),
        ("CONTAINER_LABEL", "bad label"),
        ("AUDIT_LOG", "relative/audit.log"),
    ],
)
def test_invalid_settings(name, value):
    with pytest.raises(SettingsError):
        Settings.from_env({f"DOCKER_MCP_{name}": value})


def test_settings_from_env():
    settings = Settings.from_env(
        {
            "DOCKER_MCP_HOST": "tcp://127.0.0.1:23750",
            "DOCKER_MCP_CONTAINER_LABEL": "team=sre",
            "DOCKER_MCP_MAX_LOG_LINES": "50",
        }
    )
    assert settings.endpoint.port == 23750
    assert settings.container_label == "team=sre"
    assert settings.max_log_lines == 50
