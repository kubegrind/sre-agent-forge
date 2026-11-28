"""Protocol-level tests through a real MCP client."""

import asyncio
import os
import sys

import pytest
from mcp import Client, StdioServerParameters

from kubernetes_mcp.config import Settings
from kubernetes_mcp.server import create_server
from tests.conftest import build_gateway

TOOLS = {
    "list_namespaces",
    "list_pods",
    "get_pod_logs",
    "get_pod_events",
    "get_deployment_status",
    "describe_pod",
    "get_node_health",
    "get_resource_usage",
    "get_service_endpoints",
    "get_rollout_status",
}


def call(server, name, arguments):
    async def run():
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return asyncio.run(run())


@pytest.fixture
def server(api):
    settings = Settings(request_timeout_seconds=2)
    return create_server(settings, build_gateway(api.url, settings))


def test_exactly_the_expected_tools_and_all_read_only(server):
    async def run():
        async with Client(server) as client:
            return (await client.list_tools()).tools

    tools = asyncio.run(run())
    assert {tool.name for tool in tools} == TOOLS
    for tool in tools:
        assert tool.description
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


def test_structured_result(api, server):
    api.add_list("/api/v1/pods")
    result = call(server, "list_pods", {})
    assert not result.is_error
    assert result.structured_content == {"count": 0, "pods": [], "truncated": False}


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_pod_logs", {"namespace": "shop"}),
        ("get_pod_logs", {"namespace": "shop", "pod_name": "p", "tail_lines": 99999}),
        ("list_pods", {"limit": 0}),
        ("get_resource_usage", {"scope": "secrets"}),
        ("list_pods", {"namespace": "../secrets"}),
        ("delete_pod", {"namespace": "shop", "pod_name": "p"}),
    ],
)
def test_bad_calls_are_errors_and_never_reach_the_api(name, arguments, api, server):
    try:
        assert call(server, name, arguments).is_error
    except Exception as exc:
        # An unknown tool may surface as a protocol error instead of a tool error.
        assert name == "delete_pod", exc
    assert api.requests == []


def test_api_error_reaches_the_client_without_the_body(api, server):
    api.add("/api/v1/pods", {"message": "leaky-body"}, 403)
    result = call(server, "list_pods", {})
    assert result.is_error
    assert "403" in result.content[0].text
    assert "leaky-body" not in result.content[0].text


def test_stdio_process_starts_without_a_cluster(tmp_path):
    env = {**os.environ, "KUBECONFIG": str(tmp_path / "missing")}
    env.pop("KUBERNETES_SERVICE_HOST", None)
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "kubernetes_mcp.server"], env=env
    )

    async def run():
        async with Client(params) as client:
            tools = (await client.list_tools()).tools
            return tools, await client.call_tool("list_namespaces", {})

    tools, result = asyncio.run(asyncio.wait_for(run(), 60))
    assert {tool.name for tool in tools} == TOOLS
    assert result.is_error
    assert "Could not load Kubernetes credentials" in result.content[0].text
