"""Errors whose text is safe to show to the model."""

from mcp.server.mcpserver.exceptions import ToolError


class KubernetesToolError(ToolError):
    """An anticipated failure. The message must never contain credentials or raw API bodies."""


class ForbiddenRequestError(KubernetesToolError):
    """The request is outside the read-only allowlist. Reaching this means a server bug."""
