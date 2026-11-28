"""Input validation. Values reach a URL path or selector only after passing through here."""

from __future__ import annotations

import re

from kubernetes_mcp.errors import KubernetesToolError

_LABEL = r"[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?"
_DNS_LABEL = re.compile(_LABEL)
_DNS_SUBDOMAIN = re.compile(rf"{_LABEL}(?:\.{_LABEL})*")
# Equality and set-based selectors use only these characters.
_LABEL_SELECTOR = re.compile(r"[A-Za-z0-9_./\-=!,() ]+")


def _check(kind: str, value: str, pattern: re.Pattern[str], max_length: int) -> str:
    if not isinstance(value, str) or len(value) > max_length or not pattern.fullmatch(value):
        # The rejected value is not echoed back.
        raise KubernetesToolError(
            f"Invalid {kind}: expected a Kubernetes name of at most {max_length} characters "
            "(lowercase letters, digits and '-'; object names may also contain '.')."
        )
    return value


def validate_namespace(value: str) -> str:
    return _check("namespace", value, _DNS_LABEL, 63)


def validate_container(value: str) -> str:
    return _check("container name", value, _DNS_LABEL, 63)


def validate_service(value: str) -> str:
    return _check("service name", value, _DNS_LABEL, 63)


def validate_name(kind: str, value: str) -> str:
    # Object names are DNS subdomains; a single segment may be longer than 63 characters.
    if isinstance(value, str) and "." not in value and len(value) > 63:
        return _check(f"{kind} name", value, _LONG_NAME, 253)
    return _check(f"{kind} name", value, _DNS_SUBDOMAIN, 253)


_LONG_NAME = re.compile(r"[a-z0-9](?:[-a-z0-9]*[a-z0-9])?")


def validate_label_selector(value: str) -> str:
    if not isinstance(value, str) or len(value) > 512 or not _LABEL_SELECTOR.fullmatch(value):
        raise KubernetesToolError(
            "Invalid label selector: use Kubernetes syntax such as 'app=web,tier!=cache' "
            "(at most 512 characters)."
        )
    return value
