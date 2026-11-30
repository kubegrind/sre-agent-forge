"""Shape raw API objects into compact summaries.

Fields are picked one by one, so anything not named here (annotations, env values, command
lines, probe commands and headers) is never returned.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from kubernetes_mcp.redaction import clean

Obj = dict[str, Any]


def meta(obj: Obj) -> Obj:
    return obj.get("metadata") or {}


def spec(obj: Obj) -> Obj:
    return obj.get("spec") or {}


def status(obj: Obj) -> Obj:
    return obj.get("status") or {}


def labels(obj: Obj) -> dict[str, str]:
    return {key: clean(value, 128) or "" for key, value in (meta(obj).get("labels") or {}).items()}


def object_ref(ref: Obj) -> str:
    """Kind and name. The API does not validate them, but names must stay readable: no redaction."""
    return f"{str(ref.get('kind'))[:128]}/{str(ref.get('name'))[:256]}"


def conditions(items: Iterable[Obj] | None) -> list[Obj]:
    return [
        {
            "type": clean(item.get("type"), 128),
            "status": clean(item.get("status"), 128),
            "reason": clean(item.get("reason"), 256),
            "message": clean(item.get("message")),
            "last_transition": item.get("lastTransitionTime"),
        }
        for item in items or []
    ]


def container_state(state: Obj | None) -> Obj | None:
    for kind in ("waiting", "terminated", "running"):
        detail = (state or {}).get(kind)
        if detail is None:
            continue
        result: Obj = {"state": kind}
        if kind == "running":
            result["started_at"] = detail.get("startedAt")
        else:
            result["reason"] = clean(detail.get("reason"), 256)
            result["message"] = clean(detail.get("message"))
        if kind == "terminated":
            result["exit_code"] = detail.get("exitCode")
            result["signal"] = detail.get("signal")
            result["finished_at"] = detail.get("finishedAt")
        return result
    return None


def _all_statuses(pod: Obj) -> list[Obj]:
    current = status(pod)
    return [
        *(current.get("initContainerStatuses") or []),
        *(current.get("containerStatuses") or []),
    ]


def pod_summary(pod: Obj) -> Obj:
    statuses = status(pod).get("containerStatuses") or []
    everything = _all_statuses(pod)
    reasons = set()
    for item in everything:
        reason = (container_state(item.get("state")) or {}).get("reason")
        if reason and reason != "Completed":
            reasons.add(reason)
    return {
        "namespace": meta(pod).get("namespace"),
        "name": meta(pod).get("name"),
        "phase": status(pod).get("phase"),
        "reason": clean(status(pod).get("reason"), 256),
        "terminating": bool(meta(pod).get("deletionTimestamp")),
        "ready": f"{sum(bool(item.get('ready')) for item in statuses)}/"
        f"{len(spec(pod).get('containers') or [])}",
        "restarts": sum(item.get("restartCount") or 0 for item in everything),
        "problem_reasons": sorted(reasons),
        "node": spec(pod).get("nodeName"),
        "created": meta(pod).get("creationTimestamp"),
    }


def _probe(probe: Obj | None) -> Obj | None:
    if not probe:
        return None
    kind = next((k for k in ("httpGet", "tcpSocket", "grpc", "exec") if k in probe), None)
    target = (probe.get(kind) or {}) if kind else {}
    return {
        "type": kind,
        "port": target.get("port"),
        "path": clean(target.get("path"), 256),
        "initial_delay_seconds": probe.get("initialDelaySeconds"),
        "period_seconds": probe.get("periodSeconds"),
        "timeout_seconds": probe.get("timeoutSeconds"),
        "failure_threshold": probe.get("failureThreshold"),
    }


def _env(container: Obj) -> list[Obj]:
    """Names and references only. Literal values are never returned."""
    result: list[Obj] = []
    for item in container.get("env") or []:
        source = item.get("valueFrom") or {}
        kind = next(iter(source), "literal")
        entry: Obj = {"name": item.get("name"), "source": kind}
        if kind in ("secretKeyRef", "configMapKeyRef"):
            ref = source.get(kind) or {}
            entry |= {"ref": ref.get("name"), "key": ref.get("key")}
        result.append(entry)
    for item in container.get("envFrom") or []:
        for kind in ("secretRef", "configMapRef"):
            if kind in item:
                result.append({"source": kind, "ref": (item[kind] or {}).get("name")})
    return result


def container_view(container: Obj, current: Obj | None) -> Obj:
    current = current or {}
    security = container.get("securityContext") or {}
    resources = container.get("resources") or {}
    return {
        "name": container.get("name"),
        "image": clean(container.get("image"), 512),
        "ready": current.get("ready"),
        "restarts": current.get("restartCount"),
        "state": container_state(current.get("state")),
        "last_state": container_state(current.get("lastState")),
        "resources": {
            "requests": resources.get("requests") or {},
            "limits": resources.get("limits") or {},
        },
        "ports": [
            {"port": port.get("containerPort"), "protocol": port.get("protocol")}
            for port in container.get("ports") or []
        ],
        "probes": {
            "liveness": _probe(container.get("livenessProbe")),
            "readiness": _probe(container.get("readinessProbe")),
            "startup": _probe(container.get("startupProbe")),
        },
        "env": _env(container),
        "privileged": bool(security.get("privileged")),
        "run_as_non_root": security.get("runAsNonRoot"),
    }


def _volume(volume: Obj) -> Obj:
    kind = next((key for key in volume if key != "name"), None)
    detail = (volume.get(kind) or {}) if kind else {}
    ref = detail.get("secretName") or detail.get("claimName")
    if kind == "configMap":
        ref = detail.get("name")
    return {"name": volume.get("name"), "type": kind, "ref": ref}


def pod_detail(pod: Obj) -> Obj:
    by_name = {item.get("name"): item for item in _all_statuses(pod)}
    pod_spec = spec(pod)
    return {
        **pod_summary(pod),
        "labels": labels(pod),
        "owners": [
            {"kind": owner.get("kind"), "name": owner.get("name")}
            for owner in meta(pod).get("ownerReferences") or []
        ],
        "message": clean(status(pod).get("message")),
        "qos_class": status(pod).get("qosClass"),
        "service_account": pod_spec.get("serviceAccountName"),
        "restart_policy": pod_spec.get("restartPolicy"),
        "host_network": bool(pod_spec.get("hostNetwork")),
        "node_selector": pod_spec.get("nodeSelector") or {},
        "tolerations": [
            {key: item.get(key) for key in ("key", "operator", "value", "effect")}
            for item in pod_spec.get("tolerations") or []
        ],
        "image_pull_secrets": [item.get("name") for item in pod_spec.get("imagePullSecrets") or []],
        "conditions": conditions(status(pod).get("conditions")),
        "init_containers": [
            container_view(item, by_name.get(item.get("name")))
            for item in pod_spec.get("initContainers") or []
        ],
        "containers": [
            container_view(item, by_name.get(item.get("name")))
            for item in pod_spec.get("containers") or []
        ],
        "volumes": [_volume(item) for item in pod_spec.get("volumes") or []],
    }


def event_time(event: Obj) -> str:
    return (
        (event.get("series") or {}).get("lastObservedTime")
        or event.get("lastTimestamp")
        or event.get("eventTime")
        or meta(event).get("creationTimestamp")
        or ""
    )


def event_view(event: Obj) -> Obj:
    involved = event.get("involvedObject") or {}
    return {
        "last_seen": event_time(event) or None,
        "type": clean(event.get("type"), 128),
        "reason": clean(event.get("reason"), 256),
        "object": object_ref(involved),
        "count": (event.get("series") or {}).get("count") or event.get("count") or 1,
        "message": clean(event.get("message")),
    }


def _template_images(workload: Obj) -> list[str | None]:
    template = spec(workload).get("template") or {}
    return [clean(item.get("image"), 512) for item in spec(template).get("containers") or []]


def _desired(deployment: Obj) -> int:
    desired = spec(deployment).get("replicas")
    return 1 if desired is None else desired


def deployment_view(deployment: Obj) -> Obj:
    current = status(deployment)
    strategy = spec(deployment).get("strategy") or {}
    rolling = strategy.get("rollingUpdate") or {}
    return {
        "namespace": meta(deployment).get("namespace"),
        "name": meta(deployment).get("name"),
        "created": meta(deployment).get("creationTimestamp"),
        "replicas": {
            "desired": _desired(deployment),
            "current": current.get("replicas") or 0,
            "updated": current.get("updatedReplicas") or 0,
            "ready": current.get("readyReplicas") or 0,
            "available": current.get("availableReplicas") or 0,
            "unavailable": current.get("unavailableReplicas") or 0,
        },
        "paused": bool(spec(deployment).get("paused")),
        "strategy": {
            "type": strategy.get("type"),
            "max_surge": rolling.get("maxSurge"),
            "max_unavailable": rolling.get("maxUnavailable"),
        },
        "selector": (spec(deployment).get("selector") or {}).get("matchLabels") or {},
        "images": _template_images(deployment),
        "conditions": conditions(current.get("conditions")),
    }


def revision_view(replica_set: Obj) -> Obj:
    raw = (meta(replica_set).get("annotations") or {}).get("deployment.kubernetes.io/revision")
    return {
        "revision": int(raw) if raw and raw.isdecimal() else None,
        "replica_set": meta(replica_set).get("name"),
        "replicas": spec(replica_set).get("replicas"),
        "ready": status(replica_set).get("readyReplicas") or 0,
        "images": _template_images(replica_set),
        "created": meta(replica_set).get("creationTimestamp"),
    }


def rollout_state(deployment: Obj) -> tuple[str, str]:
    """Mirror the decision order of `kubectl rollout status deployment`."""
    current = status(deployment)
    desired = _desired(deployment)
    updated = current.get("updatedReplicas") or 0
    total = current.get("replicas") or 0
    available = current.get("availableReplicas") or 0
    if (meta(deployment).get("generation") or 0) > (current.get("observedGeneration") or 0):
        return "progressing", "Waiting for the deployment spec update to be observed."
    for item in current.get("conditions") or []:
        if item.get("type") == "Progressing" and item.get("reason") == "ProgressDeadlineExceeded":
            return "failed", "Rollout exceeded its progress deadline."
    if updated < desired:
        detail = f"{updated} of {desired} new replicas have been updated."
    elif total > updated:
        detail = f"{total - updated} old replicas are pending termination."
    elif available < updated:
        detail = f"{available} of {updated} updated replicas are available."
    else:
        return "complete", "Rollout successfully completed."
    return ("paused" if spec(deployment).get("paused") else "progressing"), detail


def node_view(node: Obj) -> Obj:
    items = status(node).get("conditions") or []
    by_type = {str(item.get("type")): item.get("status") for item in items}
    ready = by_type.get("Ready")
    pressure = sorted(k for k, value in by_type.items() if k != "Ready" and value == "True")
    info = status(node).get("nodeInfo") or {}
    resources = ("cpu", "memory", "pods", "ephemeral-storage")
    return {
        "name": meta(node).get("name"),
        "healthy": ready == "True" and not pressure,
        "ready": ready,
        "schedulable": not spec(node).get("unschedulable"),
        "problem_conditions": pressure,
        "conditions": conditions(items),
        "taints": [
            {key: taint.get(key) for key in ("key", "value", "effect")}
            for taint in spec(node).get("taints") or []
        ],
        "capacity": {k: (status(node).get("capacity") or {}).get(k) for k in resources},
        "allocatable": {k: (status(node).get("allocatable") or {}).get(k) for k in resources},
        "kubelet_version": clean(info.get("kubeletVersion"), 256),
        "os_image": clean(info.get("osImage"), 256),
        "container_runtime": clean(info.get("containerRuntimeVersion"), 256),
    }


def service_view(service: Obj) -> Obj:
    return {
        "type": spec(service).get("type"),
        "cluster_ip": spec(service).get("clusterIP"),
        "selector": spec(service).get("selector") or {},
        "ports": [
            {key: port.get(key) for key in ("name", "port", "targetPort", "protocol")}
            for port in spec(service).get("ports") or []
        ],
    }


def endpoint_views(slices: Iterable[Obj]) -> list[Obj]:
    # The same endpoint can appear in more than one slice.
    found: dict[str, Obj] = {}
    for endpoint_slice in slices:
        ports = [
            {key: port.get(key) for key in ("name", "port", "protocol")}
            for port in endpoint_slice.get("ports") or []
        ]
        for item in endpoint_slice.get("endpoints") or []:
            state = item.get("conditions") or {}
            target = item.get("targetRef") or {}
            addresses = item.get("addresses") or []
            found[str((addresses, ports))] = {
                "addresses": addresses,
                # An absent "ready" condition means ready in the EndpointSlice API.
                "ready": state.get("ready") is not False,
                "terminating": bool(state.get("terminating")),
                "node": item.get("nodeName"),
                "target": object_ref(target) if target else None,
                "ports": ports,
            }
    return list(found.values())


def endpoint_warnings(service: Obj, endpoints: list[Obj]) -> list[str]:
    if spec(service).get("type") == "ExternalName":
        return ["ExternalName service: it has no endpoints by design."]
    if not endpoints and spec(service).get("selector"):
        return ["No endpoints. Check that the selector matches existing pod labels."]
    if not endpoints:
        return ["No endpoints and no selector. Endpoints must be managed manually."]
    if not any(entry["ready"] for entry in endpoints):
        return ["No ready endpoints. Check pod readiness probes."]
    return []
