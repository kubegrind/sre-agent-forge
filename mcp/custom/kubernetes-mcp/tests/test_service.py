import json
from types import SimpleNamespace

import pytest

from kubernetes_mcp import service
from kubernetes_mcp.errors import ForbiddenRequestError, KubernetesToolError

HIDDEN = "hidden" + "Value42"


def pod(**status):
    return {
        "metadata": {
            "name": "web-1",
            "namespace": "shop",
            "labels": {"app": "web"},
            "annotations": {"last-applied": HIDDEN},
        },
        "spec": {
            "nodeName": "n1",
            "containers": [
                {
                    "name": "app",
                    "image": "web:1",
                    "command": ["run", HIDDEN],
                    "args": [HIDDEN],
                    "env": [
                        {"name": "PLAIN", "value": HIDDEN},
                        {
                            "name": "FROM_SECRET",
                            "valueFrom": {"secretKeyRef": {"name": "db", "key": "pw"}},
                        },
                    ],
                    "envFrom": [{"configMapRef": {"name": "settings"}}],
                    "livenessProbe": {
                        "httpGet": {
                            "path": "/healthz",
                            "port": 80,
                            "httpHeaders": [{"name": "X", "value": HIDDEN}],
                        }
                    },
                    "readinessProbe": {"exec": {"command": [HIDDEN]}},
                    "resources": {"limits": {"memory": "64Mi"}},
                }
            ],
            "volumes": [{"name": "v", "secret": {"secretName": "tls"}}],
        },
        "status": {
            "phase": "Running",
            "containerStatuses": [
                {
                    "name": "app",
                    "ready": False,
                    "restartCount": 7,
                    "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                    "lastState": {"terminated": {"reason": "OOMKilled", "exitCode": 137}},
                }
            ],
            **status,
        },
    }


def event(name, time):
    return {
        "reason": name,
        "lastTimestamp": time,
        "type": "Warning",
        "involvedObject": {"kind": "Pod", "name": "web-1"},
        "message": f"token={HIDDEN}",
    }


def deployment(generation=2, observed=2, **status):
    return {
        "metadata": {"name": "web", "namespace": "shop", "uid": "u1", "generation": generation},
        "spec": {"replicas": 3, "template": {"spec": {"containers": [{"image": "web:2"}]}}},
        "status": {"observedGeneration": observed, **status},
    }


DONE = {"replicas": 3, "updatedReplicas": 3, "availableReplicas": 3, "readyReplicas": 3}
DEPLOYMENT = "/apis/apps/v1/namespaces/shop/deployments/web"
REPLICA_SETS = "/apis/apps/v1/namespaces/shop/replicasets"
EVENTS = "/api/v1/namespaces/shop/events"
POD = "/api/v1/namespaces/shop/pods/web-1"
SLICES = "/apis/discovery.k8s.io/v1/namespaces/shop/endpointslices"
SERVICE = "/api/v1/namespaces/shop/services/web"


def test_list_namespaces(api, reader):
    api.add_list(
        "/api/v1/namespaces",
        {"metadata": {"name": "shop"}, "status": {"phase": "Active"}},
        more=True,
    )
    result = reader.list_namespaces()
    assert result["namespaces"][0]["name"] == "shop"
    assert result["truncated"] is True


def test_list_pods(api, reader):
    api.add_list("/api/v1/namespaces/shop/pods", pod())
    result = reader.list_pods("shop", "app=web", 5)
    assert result["pods"][0] | {"created": None} == {
        "namespace": "shop",
        "name": "web-1",
        "phase": "Running",
        "reason": None,
        "terminating": False,
        "ready": "0/1",
        "restarts": 7,
        "problem_reasons": ["CrashLoopBackOff"],
        "node": "n1",
        "created": None,
    }
    query = api.query("/api/v1/namespaces/shop/pods")
    assert query == {"labelSelector": ["app=web"], "limit": ["5"]}


def test_list_pods_all_namespaces_and_cap(api, make_reader):
    api.add_list("/api/v1/pods", pod(), pod())
    assert make_reader(max_items=1).list_pods(limit=500)["count"] == 1
    assert api.query("/api/v1/pods")["limit"] == ["1"]


def test_unscheduled_pod_without_statuses(api, reader):
    api.add_list("/api/v1/pods", {"metadata": {"name": "p"}, "spec": {}, "status": {}})
    assert reader.list_pods()["pods"][0]["ready"] == "0/0"


def test_describe_pod_never_returns_values(api, reader):
    api.add(POD, pod())
    api.add_list(EVENTS, event("BackOff", "2026-01-01T00:00:00Z"))
    result = reader.describe_pod("shop", "web-1")
    assert HIDDEN not in json.dumps(result)
    container = result["containers"][0]
    assert container["last_state"]["reason"] == "OOMKilled"
    assert container["env"] == [
        {"name": "PLAIN", "source": "literal"},
        {"name": "FROM_SECRET", "source": "secretKeyRef", "ref": "db", "key": "pw"},
        {"source": "configMapRef", "ref": "settings"},
    ]
    assert result["volumes"] == [{"name": "v", "type": "secret", "ref": "tls"}]
    assert result["events"][0]["reason"] == "BackOff"


def test_describe_pod_reports_missing_events(api, reader):
    api.add(POD, pod())
    api.add(EVENTS, {}, 403)
    result = reader.describe_pod("shop", "web-1")
    assert result["events"] is None
    assert "403" in result["events_error"]


def test_events_are_newest_first_and_limited(api, reader):
    api.add_list(
        EVENTS,
        event("old", "2026-01-01T00:00:00Z"),
        event("new", "2026-01-03T00:00:00Z"),
        {"reason": "bare", "eventTime": "2026-01-02T00:00:00.000000Z"},
    )
    result = reader.get_pod_events("shop", "web-1", 2)
    assert [item["reason"] for item in result["events"]] == ["new", "bare"]
    assert result["truncated"] is True
    assert api.query(EVENTS)["fieldSelector"] == [
        "involvedObject.kind=Pod,involvedObject.name=web-1"
    ]
    reader.get_pod_events("shop")
    assert "fieldSelector" not in api.query(EVENTS)


def test_newest_event_on_a_later_page_is_found(api, reader):
    api.add_pages(
        EVENTS,
        [event("old", "2026-01-01T00:00:00Z")],
        [event("older", "2025-12-31T00:00:00Z")],
        [event("new", "2026-01-03T00:00:00Z")],
    )
    result = reader.get_pod_events("shop", "web-1", 2)
    assert [item["reason"] for item in result["events"]] == ["new", "old"]
    assert result["newest_may_be_missing"] is False
    assert "fetch_error" not in result
    queries = [query for _, path, query, _ in api.requests if path == EVENTS]
    assert [query.get("continue") for query in queries] == [None, ["1"], ["2"]]
    # A continued list must repeat the selector and the limit of the first request.
    assert all(query["limit"] == ["500"] and "fieldSelector" in query for query in queries)


def test_complete_events_are_not_reported_as_missing(api, reader):
    api.add_list(EVENTS, event("a", "2026-01-01T00:00:00Z"))
    result = reader.get_pod_events("shop")
    assert (result["truncated"], result["newest_may_be_missing"]) == (False, False)


def test_event_pages_are_limited_and_reported(api, reader, monkeypatch):
    monkeypatch.setattr(service, "MAX_PAGES", 2)
    pages = [[event(str(i), f"2026-01-0{i}T00:00:00Z")] for i in (1, 2, 3)]
    api.add_pages(EVENTS, *pages)
    result = reader.get_pod_events("shop")
    assert [item["reason"] for item in result["events"]] == ["2", "1"]
    assert (result["truncated"], result["newest_may_be_missing"]) == (True, True)
    assert len(api.requests) == 2


def test_slow_event_pages_stop_at_the_deadline(api, reader, monkeypatch):
    # Start, after page 1, after page 2. The reader's timeout is 2 seconds.
    ticks = iter([0, 1, 2])
    monkeypatch.setattr(service, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    api.add_pages(EVENTS, [], [], [], [])
    result = reader.get_pod_events("shop")
    assert result["newest_may_be_missing"] is True
    assert len(api.requests) == 2


def test_error_on_a_later_page_keeps_the_events_before_it(api, reader):
    api.add_pages(EVENTS, [event("old", "2026-01-01T00:00:00Z")], 410)
    result = reader.get_pod_events("shop")
    assert [item["reason"] for item in result["events"]] == ["old"]
    assert (result["truncated"], result["newest_may_be_missing"]) == (True, True)
    assert "410" in result["fetch_error"] and "leaky-body" not in result["fetch_error"]


def test_error_on_the_first_page_is_an_error(api, reader):
    api.add_pages(EVENTS, 500)
    with pytest.raises(KubernetesToolError, match="500"):
        reader.get_pod_events("shop")


def test_blocked_request_on_a_later_page_is_not_hidden(api, reader, monkeypatch):
    answers = iter([{"metadata": {"continue": "1"}, "items": []}])

    def get_json(path, query=None):
        for answer in answers:
            return answer
        raise ForbiddenRequestError("blocked")

    monkeypatch.setattr(reader._gateway, "get_json", get_json)
    with pytest.raises(ForbiddenRequestError):
        reader.get_pod_events("shop")


def test_describe_pod_says_when_events_may_be_missing(api, reader):
    api.add(POD, pod())
    api.add_pages(EVENTS, [event("old", "2026-01-01T00:00:00Z")], 410)
    result = reader.describe_pod("shop", "web-1")
    assert result["events"][0]["reason"] == "old"
    assert result["events_truncated"] is True
    assert result["events_newest_may_be_missing"] is True
    assert "410" in result["events_fetch_error"]


def test_logs_query_redaction_and_line_cap(api, make_reader):
    api.add(POD + "/log", f"ok\npassword={HIDDEN}\n")
    result = make_reader(max_log_lines=10).get_pod_logs("shop", "web-1", "app", True, 9999, 60)
    assert HIDDEN not in result["logs"]
    assert result["logs"].startswith("ok\n")
    query = api.query(POD + "/log")
    assert query["tailLines"] == ["10"]
    assert query["previous"] == ["true"]
    assert query["container"] == ["app"]
    assert query["sinceSeconds"] == ["60"]
    assert "untrusted" in result["notice"]


def test_logs_keep_the_newest_bytes(api, make_reader):
    api.add(POD + "/log", "old\n" + "x" * 5000 + "\nnewest")
    result = make_reader(max_log_bytes=1024).get_pod_logs("shop", "web-1")
    assert len(result["logs"].encode()) <= 1024
    assert result["logs"].endswith("newest")
    assert result["oldest_output_truncated"] is True
    assert result["newest_output_missing"] is False


def test_deleted_container_log_is_not_application_output(api, reader):
    api.add(POD + "/log", "unable to retrieve container logs for containerd://268881ac")
    result = reader.get_pod_logs("shop", "web-1", previous=True)
    assert result["log_deleted"] is True and result["logs"] == ""


def test_application_output_that_quotes_the_message_is_kept(api, reader):
    api.add(
        POD + "/log", "2026-11-29T00:00:00Z unable to retrieve container logs for containerd://x"
    )
    result = reader.get_pod_logs("shop", "web-1")
    assert result["log_deleted"] is False and "unable to retrieve" in result["logs"]


def test_logs_report_when_newest_lines_are_missing(api, reader, monkeypatch):
    monkeypatch.setattr(service, "RAW_LOG_BYTES", 10)
    api.add(POD + "/log", "x" * 100)
    assert reader.get_pod_logs("shop", "web-1")["newest_output_missing"] is True


def test_secret_split_by_byte_cap_is_not_exposed(api, make_reader):
    api.add(POD + "/log", "password=" + HIDDEN * 200)
    assert HIDDEN not in make_reader(max_log_bytes=1024).get_pod_logs("shop", "web-1")["logs"]


def test_deployment_status(api, reader):
    api.add(DEPLOYMENT, deployment(**DONE))
    result = reader.get_deployment_status("shop", "web")
    assert result["replicas"]["desired"] == result["replicas"]["available"] == 3
    assert result["images"] == ["web:2"]


DEADLINE = [{"type": "Progressing", "status": "False", "reason": "ProgressDeadlineExceeded"}]


@pytest.mark.parametrize(
    ("body", "state"),
    [
        (deployment(**DONE), "complete"),
        (deployment(generation=3, **DONE), "progressing"),
        (deployment(**DONE | {"updatedReplicas": 1}), "progressing"),
        (deployment(**DONE | {"replicas": 4}), "progressing"),
        (deployment(**DONE | {"availableReplicas": 2}), "progressing"),
        (deployment(conditions=DEADLINE, **DONE | {"updatedReplicas": 1}), "failed"),
    ],
)
def test_rollout_states(body, state, api, reader):
    api.add(DEPLOYMENT, body)
    api.add_list(REPLICA_SETS)
    assert reader.get_rollout_status("shop", "web")["state"] == state


def test_rollout_revisions_only_include_owned_replica_sets(api, reader):
    def replica_set(name, revision, uid):
        return {
            "metadata": {
                "name": name,
                "annotations": {"deployment.kubernetes.io/revision": revision},
                "ownerReferences": [{"uid": uid, "controller": True}],
            }
        }

    api.add(DEPLOYMENT, deployment(**DONE))
    api.add_list(
        REPLICA_SETS,
        replica_set("web-a", "9", "u1"),
        replica_set("web-b", "10", "u1"),
        replica_set("other", "11", "u2"),
    )
    revisions = reader.get_rollout_status("shop", "web")["revisions"]
    assert [item["replica_set"] for item in revisions] == ["web-b", "web-a"]


def owned_replica_set(name, revision):
    return {
        "metadata": {
            "name": name,
            "annotations": {"deployment.kubernetes.io/revision": revision},
            "ownerReferences": [{"uid": "u1", "controller": True}],
        }
    }


def test_current_revision_on_a_later_page_is_found(api, reader):
    api.add(DEPLOYMENT, deployment(**DONE))
    api.add_pages(
        REPLICA_SETS, [owned_replica_set("web-a", "1")], [owned_replica_set("web-z", "2")]
    )
    result = reader.get_rollout_status("shop", "web")
    assert [item["replica_set"] for item in result["revisions"]] == ["web-z", "web-a"]
    assert result["revisions_truncated"] is False
    assert result["revisions_newest_may_be_missing"] is False


def test_missing_revisions_are_reported(api, reader):
    api.add(DEPLOYMENT, deployment(**DONE))
    api.add_pages(REPLICA_SETS, [owned_replica_set("web-a", "1")], 410)
    result = reader.get_rollout_status("shop", "web")
    assert result["revisions_truncated"] is True
    assert result["revisions_newest_may_be_missing"] is True
    assert "410" in result["revisions_fetch_error"]


def test_paused_rollout(api, reader):
    body = deployment(**DONE | {"updatedReplicas": 0})
    body["spec"]["paused"] = True
    api.add(DEPLOYMENT, body)
    api.add_list(REPLICA_SETS)
    assert reader.get_rollout_status("shop", "web")["state"] == "paused"


def node(name, ready="True", pressure="False"):
    return {
        "metadata": {"name": name},
        "spec": {"unschedulable": True},
        "status": {
            "conditions": [
                {"type": "Ready", "status": ready},
                {"type": "MemoryPressure", "status": pressure},
            ]
        },
    }


def test_node_health(api, reader):
    api.add_list(
        "/api/v1/nodes", node("ok"), node("down", ready="Unknown"), node("full", pressure="True")
    )
    result = reader.get_node_health()
    assert result["unhealthy"] == ["down", "full"]
    assert result["nodes"][0]["schedulable"] is False
    api.add("/api/v1/nodes/ok", node("ok"))
    assert reader.get_node_health("ok")["total"] == 1


def test_resource_usage(api, reader):
    usage = {"cpu": "5m", "memory": "10Mi"}
    api.add_list(
        "/apis/metrics.k8s.io/v1beta1/namespaces/shop/pods",
        {"metadata": {"name": "web-1"}, "containers": [{"name": "app", "usage": usage}]},
    )
    api.add_list("/apis/metrics.k8s.io/v1beta1/nodes", {"metadata": {"name": "n1"}, "usage": usage})
    pods = reader.get_resource_usage("pods", "shop")
    assert pods["items"][0]["containers"][0]["usage"] == usage
    assert reader.get_resource_usage("nodes")["items"][0]["node"] == "n1"
    for args in (("pods",), ("nodes", "shop"), ("other",)):
        with pytest.raises(KubernetesToolError):
            reader.get_resource_usage(*args)


def test_service_endpoints(api, reader):
    api.add(SERVICE, {"spec": {"type": "ClusterIP", "selector": {"app": "web"}}})
    endpoints = [
        {"addresses": ["10.0.0.1"], "conditions": {"ready": True}},
        {"addresses": ["10.0.0.2"], "conditions": {"ready": False}},
        {"addresses": ["10.0.0.3"], "conditions": {}},
    ]
    # The second slice repeats the first: duplicates must not be counted twice.
    api.add_list(SLICES, {"endpoints": endpoints}, {"endpoints": endpoints[:1]})
    result = reader.get_service_endpoints("shop", "web")
    assert (result["ready_endpoints"], result["not_ready_endpoints"]) == (2, 1)
    assert api.query(SLICES)["labelSelector"] == ["kubernetes.io/service-name=web"]


@pytest.mark.parametrize(
    ("spec", "endpoints", "warning"),
    [
        ({"selector": {"app": "web"}}, None, "selector matches"),
        ({}, None, "managed manually"),
        ({"type": "ExternalName"}, None, "ExternalName"),
        ({}, [{"addresses": ["10.0.0.1"], "conditions": {"ready": False}}], "readiness"),
    ],
)
def test_service_warnings(spec, endpoints, warning, api, reader):
    api.add(SERVICE, {"spec": spec})
    api.add_list(SLICES, {"endpoints": endpoints})
    assert warning in reader.get_service_endpoints("shop", "web")["warnings"][0]


def test_namespace_allowlist_covers_every_namespaced_tool(api, make_reader):
    reader = make_reader(allowed_namespaces=frozenset({"shop"}))
    calls = [
        lambda: reader.list_pods("kube-system"),
        lambda: reader.list_pods(),
        lambda: reader.get_pod_logs("kube-system", "p"),
        lambda: reader.get_pod_events("kube-system"),
        lambda: reader.get_deployment_status("kube-system", "d"),
        lambda: reader.describe_pod("kube-system", "p"),
        lambda: reader.get_resource_usage("pods", "kube-system"),
        lambda: reader.get_service_endpoints("kube-system", "s"),
        lambda: reader.get_rollout_status("kube-system", "d"),
    ]
    for call in calls:
        with pytest.raises(KubernetesToolError, match="ALLOWED_NAMESPACES"):
            call()
    assert api.requests == []
    api.add("/api/v1/namespaces/shop", {"metadata": {"name": "shop"}})
    assert [n["name"] for n in reader.list_namespaces()["namespaces"]] == ["shop"]


def test_invalid_input_never_reaches_the_api(api, reader):
    calls = [
        lambda: reader.list_pods("a/b"),
        lambda: reader.list_pods("shop", "a=b&watch=1"),
        lambda: reader.list_pods("shop", limit=0),
        lambda: reader.get_pod_logs("shop", "../x"),
        lambda: reader.get_pod_logs("shop", "web-1", "A B"),
        lambda: reader.get_pod_logs("shop", "web-1", tail_lines=0),
        lambda: reader.get_pod_events("shop", "x,involvedObject.kind=Secret"),
        lambda: reader.get_node_health("n/proxy"),
        lambda: reader.get_service_endpoints("shop", "web,x=y"),
    ]
    for call in calls:
        with pytest.raises(KubernetesToolError):
            call()
    assert api.requests == []
