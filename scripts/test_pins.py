"""Workflows and documents cannot import pins.py, so their copies are compared with it."""

import re
from pathlib import Path

import pins

ROOT = Path(__file__).resolve().parent.parent


def test_prometheus_mcp_has_one_version_and_hash():
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert re.findall(r"PROM_MCP_RELEASE: (\S+)", ci) == [pins.PROMETHEUS_MCP_VERSION]
    assert re.findall(r"PROM_MCP_SHA256: (\S+)", ci) == [pins.PROMETHEUS_MCP_SHA256]
    catalog = (ROOT / "mcp/catalog/prometheus.md").read_text(encoding="utf-8")
    assert set(re.findall(r"prometheus-mcp-(\d\S*?)\.linux", catalog)) == {
        pins.PROMETHEUS_MCP_VERSION
    }
    assert pins.PROMETHEUS_MCP_SHA256 in catalog


def test_ansible_version_is_named_once():
    pattern = re.compile(r"ansible-core==\d")
    files = [*(ROOT / "scripts").glob("*.py"), *(ROOT / "tests").rglob("*.py")]
    named = {p.name for p in files if pattern.search(p.read_text(encoding="utf-8"))}
    assert named - {"test_pins.py"} == {"pins.py"}
