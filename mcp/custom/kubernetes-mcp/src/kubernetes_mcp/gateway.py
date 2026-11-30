"""The only path to the Kubernetes API: GET requests against an explicit allowlist.

RBAC is the real access control. This layer makes Secrets, ConfigMaps, exec, port-forward,
proxy and every write unreachable from this process even when RBAC is too broad.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from typing import Any
from urllib.parse import urlsplit

import urllib3
from kubernetes import client, config
from kubernetes.config import ConfigException

from kubernetes_mcp.config import Settings
from kubernetes_mcp.errors import ForbiddenRequestError, KubernetesToolError
from kubernetes_mcp.redaction import strip_all

logger = logging.getLogger(__name__)

MAX_RESPONSE_BYTES = 32 * 1024 * 1024

_N = r"[a-z0-9][-a-z0-9.]{0,252}"
_ALLOWED_PATHS = tuple(
    re.compile(pattern)
    for pattern in (
        rf"/api/v1/namespaces(?:/{_N})?",
        r"/api/v1/pods",
        rf"/api/v1/namespaces/{_N}/pods(?:/{_N}(?:/log)?)?",
        rf"/api/v1/namespaces/{_N}/events",
        rf"/api/v1/namespaces/{_N}/services/{_N}",
        rf"/api/v1/nodes(?:/{_N})?",
        rf"/apis/apps/v1/namespaces/{_N}/deployments/{_N}",
        rf"/apis/apps/v1/namespaces/{_N}/replicasets",
        rf"/apis/discovery\.k8s\.io/v1/namespaces/{_N}/endpointslices",
        r"/apis/metrics\.k8s\.io/v1beta1/nodes",
        rf"/apis/metrics\.k8s\.io/v1beta1/namespaces/{_N}/pods",
    )
)
# "follow" and "watch" are absent on purpose: they hold the connection open.
_ALLOWED_QUERY = frozenset(
    {
        "limit",
        "continue",
        "labelSelector",
        "fieldSelector",
        "container",
        "previous",
        "sinceSeconds",
        "tailLines",
        "limitBytes",
        "timestamps",
    }
)


def check_path(path: str) -> None:
    if not any(pattern.fullmatch(path) for pattern in _ALLOWED_PATHS):
        raise ForbiddenRequestError("Request blocked: path is not on the read-only allowlist.")


def load_configuration(settings: Settings) -> client.Configuration:
    """Build client configuration from the service account or a kubeconfig."""
    configuration = client.Configuration()
    mode = settings.auth_mode
    if mode == "auto":
        mode = "in-cluster" if os.environ.get("KUBERNETES_SERVICE_HOST") else "kubeconfig"
    try:
        if mode == "in-cluster":
            config.load_incluster_config(client_configuration=configuration)
        else:
            # persist_config=False: never write refreshed tokens back to the user's file.
            config.load_kube_config(
                context=settings.context,
                client_configuration=configuration,
                persist_config=False,
            )
    except (ConfigException, OSError) as exc:
        logger.warning("Kubernetes configuration failed: %s", type(exc).__name__)
        raise KubernetesToolError(
            f"Could not load Kubernetes credentials (mode: {mode}). Check KUBECONFIG, "
            "KUBERNETES_MCP_CONTEXT or the pod's service account."
        ) from exc
    configuration.retries = urllib3.Retry(total=1, redirect=0, raise_on_redirect=False)
    return configuration


class ReadOnlyGateway:
    def __init__(self, settings: Settings, configuration: client.Configuration | None = None):
        self._settings = settings
        self._configuration = configuration
        self._api: client.ApiClient | None = None
        self._lock = threading.Lock()

    def _client(self) -> client.ApiClient:
        # Lazy, so the server starts and lists tools without a reachable cluster.
        with self._lock:
            if self._api is None:
                configuration = self._configuration or load_configuration(self._settings)
                self._api = client.ApiClient(configuration)
            return self._api

    def get_json(self, path: str, query: dict[str, Any] | None = None) -> dict[str, Any]:
        body, truncated = self._get(path, query, MAX_RESPONSE_BYTES, "application/json")
        if truncated:
            raise KubernetesToolError("Response too large. Narrow the namespace or selector.")
        try:
            # Stripped here rather than per field, so that no field can be forgotten.
            parsed = strip_all(json.loads(body))
        except (ValueError, RecursionError) as exc:
            raise KubernetesToolError("Kubernetes API returned invalid JSON.") from exc
        if not isinstance(parsed, dict):
            raise KubernetesToolError("Kubernetes API returned an unexpected payload.")
        return parsed

    def get_text(self, path: str, query: dict[str, Any], max_bytes: int) -> tuple[str, bool]:
        body, truncated = self._get(path, query, max_bytes, "*/*")
        return body.decode("utf-8", errors="replace"), truncated

    def _get(
        self, path: str, query: dict[str, Any] | None, max_bytes: int, accept: str
    ) -> tuple[bytes, bool]:
        check_path(path)
        query = {key: value for key, value in (query or {}).items() if value is not None}
        if not set(query) <= _ALLOWED_QUERY:
            raise ForbiddenRequestError("Request blocked: query parameter is not allowed.")
        try:
            body = self._send(path, query, max_bytes + 1, accept)
        except urllib3.exceptions.HTTPError as exc:
            logger.warning("Kubernetes API unreachable: %s", type(exc).__name__)
            raise KubernetesToolError(
                f"Could not reach the Kubernetes API ({type(exc).__name__}). Check the cluster "
                "address, network access and TLS trust."
            ) from exc
        except (client.ApiException, ConfigException) as exc:
            raise _status_error(getattr(exc, "status", None) or 0, path) from exc
        return body[:max_bytes], len(body) > max_bytes

    def _send(self, path: str, query: dict[str, Any], max_bytes: int, accept: str) -> bytes:
        api = self._client()
        params = [(k, str(v).lower() if isinstance(v, bool) else v) for k, v in query.items()]
        method, url, *rest = api.param_serialize(
            "GET",
            path,
            query_params=params,
            header_params={"Accept": accept},
            auth_settings=["BearerToken"],
        )
        # Check what is actually sent, after the client built the URL.
        base = urlsplit(api.configuration.host).path.rstrip("/")
        check_path(urlsplit(url).path.removeprefix(base))
        if method != "GET":
            raise ForbiddenRequestError("Request blocked: only GET is allowed.")
        timeout = self._settings.request_timeout_seconds
        response = api.call_api(method, url, *rest, _request_timeout=(min(timeout, 5), timeout))
        try:
            if not 200 <= response.status <= 299:
                raise _status_error(response.status, path)
            return response.response.read(max_bytes, decode_content=True)
        finally:
            # close() rather than release_conn(): the body may be only partly read.
            response.response.close()


def _status_error(status: int, path: str) -> KubernetesToolError:
    """Map a status to guidance. The API body is withheld: it can carry user-controlled text."""
    metrics = path.startswith("/apis/metrics.k8s.io/")
    if status == 404 and metrics:
        message = "Metrics API not found. metrics-server is probably not installed."
    elif status == 503 and metrics:
        message = "Metrics API unavailable. Check metrics-server health."
    else:
        message = {
            400: "Bad request. For logs, check the container name, that the container has "
            "started, and that a previous instance exists when previous=true.",
            401: "Unauthorized. Credentials are missing or expired.",
            403: "Forbidden. The identity lacks RBAC for this read; see deploy/rbac.yaml.",
            404: "Not found. Check the name and namespace.",
            410: "The list expired while it was read. Retry.",
            429: "Rate limited by the Kubernetes API. Retry later.",
        }.get(status, "Request failed.")
    return KubernetesToolError(f"Kubernetes API error {status or 'unknown'}: {message}")
