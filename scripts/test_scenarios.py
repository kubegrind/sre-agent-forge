"""Offline scenarios: the signals in a guide must classify each piece of evidence, and only that way.

These tests check the guides, not a model's reasoning. They need no host, cluster or AAP.
"""

import re
from pathlib import Path

import pytest
import yaml
from signals import classify, signals

ROOT = Path(__file__).resolve().parent.parent
SETS = {
    path.stem: yaml.safe_load(path.read_text(encoding="utf-8"))
    for path in sorted((ROOT / "tests/scenarios").glob("*.yaml"))
}
CASES = [(area, scenario) for area, data in SETS.items() for scenario in data["scenarios"]]
REQUIRED = {
    "linux": {
        "disk-full",
        "cpu-saturation",
        "memory-pressure",
        "failed-systemd-service",
        "dns-failure",
        "network-connectivity",
        "ssh-authentication",
    },
    "ansible": {
        "undefined-variable",
        "invalid-module",
        "failed-task",
        "non-idempotent",
        "unsafe-privilege-escalation",
        "destructive-task",
        "credential-exposure",
    },
    "gpu-kubernetes": {
        "gpu-unavailable",
        "node-unhealthy",
        "gpu-memory-exhaustion",
        "scheduling-failure",
        "device-plugin-failure",
        "gpu-operator-unhealthy",
        "dcgm-exporter-unavailable",
        "cuda-compatibility",
    },
    "docker-runtime": {
        "restart-loop",
        "oom-killed",
        "health-check-failure",
        "cpu-throttling",
        "disk-pressure",
        "dns-failure",
        "network-connectivity",
    },
    "docker-compose": {"dependency-unhealthy", "external-network-missing"},
    "docker-registry": {"rate-limit", "repository-missing", "expired-ecr-token", "wrong-platform"},
    "docker-security": {
        "privileged-container",
        "socket-mount",
        "dangerous-capability",
        "privilege-escalation-combined",
    },
    "docker-supply-chain": {"critical-cves", "unsigned-image", "content-trust"},
}
# Commands that change a host or a cluster. Guides may name some of them as forbidden in the notes.
MUTATING = re.compile(
    r"systemctl (?:restart|stop|start|enable|disable|mask)|\bkill\b|\brm -|\bmkfs|\bsudo\b|"
    r"(?:apt|apt-get|dnf|yum) (?:install|remove|update|upgrade)|sysctl -w|\bmount -|\bfsck\b|"
    r"kubectl (?:apply|delete|patch|scale|create|edit|drain|cordon|exec|debug|rollout restart)|"
    r"kubectl get secrets?|nvidia-smi (?:-r|--gpu-reset)|"
    r"docker (?:container )?(?:rm|rmi|kill|stop|start|restart|exec|run|cp|commit|push|pause|update|"
    r"login|tag|build|pull)\b|docker \w+ (?:prune|rm)\b|"
    r"docker compose (?:up|down|rm|restart|stop|start|kill|pull|push|exec|run|create)\b|"
    r"docker scout (?:push|repo|watch|vex|attestation add|enroll)\b|docker trust (?:sign|key|signer)"
)


@pytest.mark.parametrize("area", REQUIRED)
def test_every_required_scenario_exists(area):
    assert {scenario["name"] for scenario in SETS[area]["scenarios"]} >= REQUIRED[area]


@pytest.mark.parametrize(
    ("area", "scenario"), CASES, ids=[f"{area}-{scenario['name']}" for area, scenario in CASES]
)
def test_evidence_is_classified(area, scenario):
    found = classify(SETS[area]["guide"], scenario["evidence"])
    assert found == scenario["causes"]


@pytest.mark.parametrize("area", SETS)
def test_signals_do_not_match_healthy_output(area):
    healthy = (
        "Filesystem Size Used Avail Use% Mounted on\n/dev/sda2 40G 12G 28G 30% /\n"
        "%Cpu(s):  3.1 us,  0.8 sy,  0.0 ni, 95.9 id\nActive: active (running)\n"
        '{"use%":"30%"}\n'
        "status: NOERROR\n3 received, 0% packet loss\nnvidia.com/gpu:  8\n"
        "Ready   True   KubeletReady\nnvidia-device-plugin-daemonset-x7k2p 1/1 Running 0\n"
        "state: ready\nok: [web-1]\nansible_password: {{ vault_password }}\n"
        "a1b2c3d4e5f6   shop/web:3.1   Up 3 hours (healthy)   0.0.0.0:8080->80/tcp   web\n"
        '{"Status":"running","OOMKilled":false,"ExitCode":0,"RestartCount":0}\n'
        '{"Privileged":false,"CapDrop":["ALL"],"User":"10001:10001","PidMode":""}\n'
        '{"Type":"volume","Source":"/var/lib/docker/volumes/shop_data/_data"}\n'
        "POSTGRES_PASSWORD_FILE=/run/secrets/db_password\nnr_throttled 0\n"
        "FROM node:22.12-bookworm-slim@sha256:4b1c AS build\n"
    )
    for patterns, cause in signals(SETS[area]["guide"]):
        for pattern in patterns:
            assert not re.search(pattern, healthy), (cause, pattern)


@pytest.mark.parametrize(
    "guide", [d["guide"] for d in SETS.values() if d["guide"].startswith("skills/")]
)
def test_evidence_commands_are_read_only(guide):
    text = (ROOT / guide).read_text(encoding="utf-8")
    section = re.search(r"^## Evidence\n(.*?)(?=^## )", text, re.M | re.S)[1]
    table = "\n".join(line for line in section.splitlines() if line.startswith("|"))
    assert "`" in table
    assert not MUTATING.search(table)


def test_mutating_commands_are_recognized():
    for command in (
        "systemctl restart x",
        "kubectl delete pod x",
        "sudo df",
        "rm -rf /x",
        "docker exec x sh",
        "docker container rm -f x",
        "docker system prune -a",
        "docker compose down -v",
        "docker scout push x",
    ):
        assert MUTATING.search(command)
    for command in (
        "systemctl status x",
        "kubectl get nodes",
        "dnf history list",
        "docker inspect x",
        "docker logs --tail 5 x",
        "docker compose ps -a",
        "docker system df",
        "docker scout cves x",
    ):
        assert not MUTATING.search(command)


@pytest.mark.parametrize("area", SETS)
def test_scenarios_are_marked_as_simulated(area):
    assert SETS[area]["kind"] == "simulated"


def test_documentation_separates_simulated_from_real():
    text = (ROOT / "docs/testing.md").read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| ")]
    for area in (
        "Linux hosts",
        "Kubernetes",
        "Prometheus and Grafana",
        "AWS CloudWatch",
        "Azure Monitor",
        "Ansible",
        "AAP",
        "GPU",
        "Run:ai",
        "NVIDIA Dynamo",
        "Docker",
    ):
        row = next((line for line in rows if line.startswith(f"| {area} ")), "")
        assert row.count("|") == 5, area
    for area in ("AAP", "GPU", "Run:ai", "NVIDIA Dynamo"):
        row = next(line for line in rows if line.startswith(f"| {area} "))
        assert row.split("|")[3].strip().startswith("None"), f"{area} has no real validation"
