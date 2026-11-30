"""Protocol-level tests through a real MCP client."""

import asyncio
import inspect
import os
import sys

import pytest
from mcp import Client, StdioServerParameters

from kubernetes_mcp import server as server_module
from kubernetes_mcp.config import Settings
from kubernetes_mcp.server import create_server
from kubernetes_mcp.service import KubernetesReader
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


# Every parameter of every tool, with values that differ from each other and from the defaults.
CALLS = {
    "list_namespaces": {"limit": 7},
    "list_pods": {"namespace": "shop", "label_selector": "app=web", "limit": 7},
    "get_pod_logs": {
        "namespace": "shop",
        "pod_name": "web-1",
        "container": "app",
        "previous": True,
        "tail_lines": 11,
        "since_seconds": 13,
        "timestamps": False,
    },
    "get_pod_events": {"namespace": "shop", "pod_name": "web-1", "limit": 7},
    "get_deployment_status": {"namespace": "shop", "deployment_name": "web"},
    "describe_pod": {"namespace": "shop", "pod_name": "web-1"},
    "get_node_health": {"node_name": "n1", "limit": 7},
    "get_resource_usage": {"scope": "nodes", "namespace": "shop", "limit": 7},
    "get_service_endpoints": {"namespace": "shop", "service_name": "web-svc"},
    "get_rollout_status": {"namespace": "shop", "deployment_name": "web"},
}


def test_every_tool_has_a_call():
    assert CALLS.keys() == TOOLS


@pytest.mark.parametrize("name", CALLS)
def test_arguments_reach_the_parameter_of_the_same_name(name, monkeypatch):
    seen = []

    def record(self, *args, **kwargs):
        signature = inspect.signature(getattr(KubernetesReader, name))
        bound = signature.bind(self, *args, **kwargs)
        seen.append({k: v for k, v in bound.arguments.items() if k != "self"})
        return {"tool": name}

    recorder = type("Recorder", (), {"__init__": lambda *_: None, name: record})
    monkeypatch.setattr(server_module, "KubernetesReader", recorder)
    result = call(create_server(Settings()), name, CALLS[name])
    assert not result.is_error
    assert result.structured_content == {"tool": name}
    assert seen == [CALLS[name]]
    parameters = inspect.signature(getattr(KubernetesReader, name)).parameters
    assert CALLS[name].keys() == parameters.keys() - {"self"}


def add_cluster(api):
    shop, metrics = "/api/v1/namespaces/shop", "/apis/metrics.k8s.io/v1beta1"
    item = {"metadata": {"name": "web", "namespace": "shop", "uid": "u1"}}
    api.add_list("/api/v1/namespaces", {"metadata": {"name": "shop"}})
    api.add_list(f"{shop}/pods", {"metadata": {"name": "web-1"}})
    api.add(f"{shop}/pods/web-1", {"metadata": {"name": "web-1"}})
    api.add(f"{shop}/pods/web-1/log", "hello from web-1")
    api.add_list(f"{shop}/events", {"reason": "Started"})
    api.add(f"{shop}/services/web-svc", {"spec": {"type": "ClusterIP"}})
    api.add("/api/v1/nodes/n1", {"metadata": {"name": "n1"}})
    api.add("/apis/apps/v1/namespaces/shop/deployments/web", item)
    api.add_list("/apis/apps/v1/namespaces/shop/replicasets")
    api.add_list("/apis/discovery.k8s.io/v1/namespaces/shop/endpointslices")
    api.add_list(f"{metrics}/nodes", {"metadata": {"name": "n1"}, "usage": {"cpu": "1"}})
    api.add_list(f"{metrics}/namespaces/shop/pods", {"metadata": {"name": "web-1"}})


@pytest.mark.parametrize(
    ("name", "arguments", "expected"),
    [
        *((name, CALLS[name], "") for name in CALLS if name != "get_resource_usage"),
        ("get_pod_logs", CALLS["get_pod_logs"], "hello from web-1"),
        ("get_resource_usage", {"scope": "nodes"}, "n1"),
        ("get_resource_usage", {"namespace": "shop"}, "web-1"),
    ],
)
def test_every_tool_succeeds_through_the_protocol(name, arguments, expected, api, server):
    add_cluster(api)
    result = call(server, name, arguments)
    assert not result.is_error, result.content
    assert result.structured_content
    assert expected in result.content[0].text
    assert {method for method, *_ in api.requests} == {"GET"}


HOSTILE = "\x1b[31m\u202e\u200b\x07"


def poison(value):
    if isinstance(value, str):
        return value + HOSTILE
    if isinstance(value, list):
        return [poison(item) for item in value]
    if isinstance(value, dict):
        return {key: poison(item) for key, item in value.items()}
    return value


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from strings(item)


@pytest.mark.parametrize("name", CALLS)
def test_no_control_sequence_reaches_the_output(name, api, server):
    """Every string the API returns is hostile, also in fields that the API normally validates."""
    add_cluster(api)
    involved = {"kind": "Pod", "name": "web-1"}
    api.add_list(
        "/api/v1/namespaces/shop/events",
        {"type": "Warning", "reason": "r", "message": "m", "involvedObject": involved},
    )
    api.add(
        "/api/v1/nodes/n1",
        {
            "metadata": {"name": "n1"},
            "spec": {"taints": [{"key": "k", "value": "v", "effect": "e"}]},
            "status": {
                "conditions": [{"type": "Ready", "status": "True"}],
                "nodeInfo": {"osImage": "os", "kubeletVersion": "v1"},
            },
        },
    )
    api.add(
        "/api/v1/namespaces/shop/pods/web-1",
        {
            "metadata": {"name": "web-1", "ownerReferences": [{"kind": "ReplicaSet", "name": "r"}]},
            "spec": {
                "nodeSelector": {"a": "b"},
                "tolerations": [{"key": "k"}],
                "containers": [{"name": "app", "resources": {"limits": {"cpu": "1"}}}],
            },
        },
    )
    for path, (status, body) in api.routes.items():
        # An empty or different continue token would start another page.
        api.routes[path] = (status, poison(body))
    arguments = {"scope": "nodes"} if name == "get_resource_usage" else CALLS[name]
    result = call(server, name, arguments)
    assert not result.is_error, result.content
    found = list(strings(result.structured_content))
    assert found
    for text in found:
        assert not set(text) & set(HOSTILE.replace("[31m", "")), text


def test_long_event_fields_are_cut(api, server):
    add_cluster(api)
    long = "x" * 5000
    api.add_list(
        "/api/v1/namespaces/shop/events",
        {"type": long, "involvedObject": {"kind": long, "name": long}},
    )
    result = call(server, "get_pod_events", {"namespace": "shop"})
    item = result.structured_content["events"][0]
    assert len(item["type"]) < 200 and len(item["object"]) < 400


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
