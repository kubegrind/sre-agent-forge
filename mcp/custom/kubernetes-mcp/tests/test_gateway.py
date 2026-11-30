import pytest
from kubernetes.config import ConfigException

from kubernetes_mcp import gateway as gateway_module
from kubernetes_mcp.config import Settings
from kubernetes_mcp.errors import ForbiddenRequestError, KubernetesToolError
from kubernetes_mcp.gateway import check_path, load_configuration
from tests.conftest import build_gateway


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/secrets",
        "/api/v1/namespaces/default/secrets",
        "/api/v1/namespaces/default/secrets/db",
        "/api/v1/namespaces/default/configmaps/app",
        "/api/v1/namespaces/default/pods/web/exec",
        "/api/v1/namespaces/default/pods/web/attach",
        "/api/v1/namespaces/default/pods/web/portforward",
        "/api/v1/namespaces/default/pods/web/proxy",
        "/api/v1/namespaces/default/services/web/proxy",
        "/api/v1/nodes/n1/proxy",
        "/api/v1/namespaces/default/serviceaccounts/default/token",
        "/api/v1/namespaces/default/pods/../secrets",
        "/api/v1/namespaces/default/pods/..%2Fsecrets",
        "/api/v1/namespaces/default/pods/web/log/../exec",
        "/api/v1/namespaces/default/pods/web\n",
        "/version",
        "",
    ],
)
def test_paths_outside_allowlist_are_blocked(path, api):
    with pytest.raises(ForbiddenRequestError):
        check_path(path)
    with pytest.raises(ForbiddenRequestError):
        build_gateway(api.url, Settings()).get_json(path)
    assert api.requests == []


@pytest.mark.parametrize("key", ["watch", "follow", "insecureSkipTLSVerifyBackend"])
def test_unlisted_query_parameters_are_blocked(key, api):
    with pytest.raises(ForbiddenRequestError):
        build_gateway(api.url, Settings()).get_json("/api/v1/pods", {key: "true"})
    assert api.requests == []


def test_request_is_get_with_bearer_token(api):
    api.add_list("/api/v1/pods")
    build_gateway(api.url, Settings()).get_json("/api/v1/pods")
    method, _, _, headers = api.requests[0]
    assert method == "GET"
    assert {k.lower(): v for k, v in headers.items()}["authorization"] == "Bearer stub-token"


def test_host_with_path_prefix_is_supported(api):
    # Rancher-style API server address.
    api.add_list("/k8s/clusters/c-1/api/v1/pods")
    result = build_gateway(api.url + "/k8s/clusters/c-1", Settings()).get_json("/api/v1/pods")
    assert result["items"] == []


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (400, "Bad request"),
        (401, "Unauthorized"),
        (403, "RBAC"),
        (404, "Not found"),
        (410, "expired"),
        (429, "Rate limited"),
        (500, "Request failed"),
    ],
)
def test_api_errors_are_mapped_without_leaking_the_body(status, expected, api):
    api.add("/api/v1/pods", {"message": "leaky-body"}, status)
    with pytest.raises(KubernetesToolError, match=expected) as caught:
        build_gateway(api.url, Settings()).get_json("/api/v1/pods")
    assert "leaky-body" not in str(caught.value)


@pytest.mark.parametrize("status", [404, 503])
def test_missing_metrics_api_is_explained(status, api):
    path = "/apis/metrics.k8s.io/v1beta1/nodes"
    api.add(path, {}, status)
    with pytest.raises(KubernetesToolError, match="metrics-server"):
        build_gateway(api.url, Settings()).get_json(path)


def test_unreachable_cluster():
    gateway = build_gateway("http://127.0.0.1:1", Settings(request_timeout_seconds=1))
    with pytest.raises(KubernetesToolError, match="Could not reach"):
        gateway.get_json("/api/v1/pods")


@pytest.mark.parametrize("body", ["not json", "[]"])
def test_malformed_payload(body, api):
    api.add("/api/v1/pods", body)
    with pytest.raises(KubernetesToolError):
        build_gateway(api.url, Settings()).get_json("/api/v1/pods")


def test_oversized_response_is_rejected(api, monkeypatch):
    monkeypatch.setattr(gateway_module, "MAX_RESPONSE_BYTES", 10)
    api.add_list("/api/v1/pods", {"metadata": {"name": "x" * 100}})
    with pytest.raises(KubernetesToolError, match="too large"):
        build_gateway(api.url, Settings()).get_json("/api/v1/pods")


def test_redirects_are_not_followed(api):
    configuration_gateway = build_gateway(api.url, Settings())
    configuration_gateway._configuration.retries = gateway_module.urllib3.Retry(
        total=1, redirect=0, raise_on_redirect=False
    )
    api.add("/api/v1/pods", {}, 302)
    with pytest.raises(KubernetesToolError, match="302"):
        configuration_gateway.get_json("/api/v1/pods")


@pytest.mark.parametrize(
    ("mode", "in_cluster_env", "expected"),
    [
        ("auto", True, "in-cluster"),
        ("auto", False, "kubeconfig"),
        ("in-cluster", False, "in-cluster"),
        ("kubeconfig", True, "kubeconfig"),
    ],
)
def test_auth_mode_selection(mode, in_cluster_env, expected, monkeypatch):
    calls = []
    monkeypatch.delenv("KUBERNETES_SERVICE_HOST", raising=False)
    if in_cluster_env:
        monkeypatch.setenv("KUBERNETES_SERVICE_HOST", "10.0.0.1")
    monkeypatch.setattr(
        gateway_module.config,
        "load_incluster_config",
        lambda **kwargs: calls.append(("in-cluster", kwargs)),
    )
    monkeypatch.setattr(
        gateway_module.config,
        "load_kube_config",
        lambda **kwargs: calls.append(("kubeconfig", kwargs)),
    )
    load_configuration(Settings(auth_mode=mode, context="dev"))
    assert [name for name, _ in calls] == [expected]
    if expected == "kubeconfig":
        assert calls[0][1]["context"] == "dev"
        assert calls[0][1]["persist_config"] is False


def test_kubeconfig_file_is_loaded(tmp_path, monkeypatch):
    path = tmp_path / "config"
    path.write_text(
        "apiVersion: v1\nkind: Config\ncurrent-context: a\n"
        "contexts: [{name: a, context: {cluster: c, user: u}}]\n"
        "clusters: [{name: c, cluster: {server: 'https://cluster.invalid:6443'}}]\n"
        "users: [{name: u, user: {token: stub}}]\n"
    )
    monkeypatch.setattr("kubernetes.config.kube_config.KUBE_CONFIG_DEFAULT_LOCATION", str(path))
    configuration = load_configuration(Settings(auth_mode="kubeconfig"))
    assert configuration.host == "https://cluster.invalid:6443"
    assert configuration.verify_ssl is True


def test_configuration_failure_hides_details(monkeypatch):
    def fail(**_):
        raise ConfigException("secret path /home/someone/.kube/config")

    monkeypatch.setattr(gateway_module.config, "load_kube_config", fail)
    with pytest.raises(KubernetesToolError, match="Could not load") as caught:
        load_configuration(Settings(auth_mode="kubeconfig"))
    assert "/home/someone" not in str(caught.value)
