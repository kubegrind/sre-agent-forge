"""Protocol-level tests through a real MCP client."""

import asyncio
import json
import logging
import os
import subprocess
import sys

import pytest
from mcp import Client

from docker_mcp.gateway import ReadOnlyGateway
from docker_mcp.server import create_server
from tests.conftest import container, settings_for

TOOLS = {
    "get_engine_info",
    "list_containers",
    "inspect_container",
    "get_container_logs",
    "get_container_stats",
    "get_container_processes",
    "get_container_changes",
    "get_events",
    "list_images",
    "inspect_image",
    "list_networks",
    "inspect_network",
    "list_volumes",
    "get_disk_usage",
}


def call(server, name, arguments):
    async def run():
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return asyncio.run(run())


@pytest.fixture
def server(engine):
    settings = settings_for(engine)
    return create_server(settings, ReadOnlyGateway(settings))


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


def test_structured_result(engine, server):
    engine.add("/containers/json", [])
    result = call(server, "list_containers", {})
    assert not result.is_error
    assert result.structured_content == {"count": 0, "containers": [], "truncated": False}


def test_invalid_argument_is_an_error_and_sends_nothing(engine, server):
    result = call(server, "get_container_logs", {"name": "../secrets"})
    assert result.is_error
    assert engine.requests == []


def test_audit_line_per_call_without_results(engine, server, caplog):
    engine.add("/containers/web/json", container())
    with caplog.at_level(logging.INFO, logger="docker_mcp.audit"):
        call(server, "inspect_container", {"name": "web"})
        call(server, "inspect_container", {"name": "missing"})
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == "docker_mcp.audit"]
    assert [(r["tool"], r["arguments"], r["outcome"]) for r in records] == [
        ("inspect_container", {"name": "web"}, "ok"),
        ("inspect_container", {"name": "missing"}, "DockerToolError"),
    ]
    assert "hunter2" not in caplog.text and "172.20.0.4" not in caplog.text


def test_server_refuses_invalid_settings():
    env = {**os.environ, "DOCKER_MCP_HOST": "tcp://nowhere"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "docker_mcp.server"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode != 0
    assert "DOCKER_MCP_HOST" in result.stderr
