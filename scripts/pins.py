"""Versions that more than one script or live test uses. test_pins.py compares the other copies."""

PROMETHEUS_MCP_VERSION = "0.19.0-rc.0"
PROMETHEUS_MCP_SHA256 = "3a0e5aae0c74cb61dc5bc73d3c525e97523792488be932dcd3b07acec4084138"
# ansible-core, with its dependencies resolved as of this date.
ANSIBLE_UVX = [
    *("uvx", "-q", "--python", "3.13", "--exclude-newer", "2026-11-28T00:00:00Z"),
    *("--from", "ansible-core==2.22.0"),
]
