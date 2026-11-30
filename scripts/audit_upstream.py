"""Compare the locked upstream skills with the current upstream state, and report.

  python scripts/audit_upstream.py --json audit.json --markdown audit.md

Reports new commits, changed, moved and removed skills, license and trust anchor changes, failed
signatures and new security findings. It changes nothing: a person reviews the report, then uses
install_skills.py --relock. The exit status is 1 only if a source could not be audited.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import install_skills as installer
import skill_gate


def head_commit(repository: str) -> str:
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise installer.InstallError("invalid repository name")
    result = subprocess.run(  # noqa: S603 - fixed command, validated repository
        ["git", "ls-remote", f"https://github.com/{repository}.git", "HEAD"],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    match = re.match(r"([0-9a-f]{40})\s+HEAD", result.stdout)
    if not match:
        raise installer.InstallError(f"{repository}: cannot read HEAD")
    return match[1]


def audit_files(archive: installer.Archive, source: dict) -> list[dict]:
    """License and trust anchor changes."""
    expected = {path: ("license", digest) for path, digest in source["license_files"].items()}
    if "signature" in source:
        signature = source["signature"]
        expected[signature["root"]] = ("trust-anchor", signature["root_sha256"])
    findings = []
    for path, (kind, digest) in expected.items():
        content = archive.read(path)
        if content is None:
            findings.append({"kind": f"{kind}-removed", "detail": path})
        elif installer.sha256(content) != digest:
            findings.append({"kind": f"{kind}-changed", "detail": path})
    return findings


def audit_skill(
    name: str, entry: dict, source: dict, archive: installer.Archive, run_scan: bool
) -> list[dict]:
    def finding(kind: str, detail: str) -> dict:
        return {"kind": kind, "skill": name, "detail": detail}

    if archive.read(f"{entry['path']}/{installer.entry_file(entry)}") is None:
        moved = archive.named(name)
        if moved:
            return [finding("moved", f"now at {', '.join(moved)}")]
        return [finding("removed", f"{entry['path']} no longer exists")]
    try:
        files = archive.skill(name, entry)
    except installer.InstallError as exc:
        return [finding("unsafe-content", str(exc))]
    if installer.tree_hash(files) == entry["sha256"]:
        return []
    findings = [finding("changed", f"new hash {installer.tree_hash(files)}")]
    try:
        installed = installer.modify(name, entry, source, files)
        texts = skill_gate.static_problems(name, installed) + skill_gate.link_problems(installed)
        findings += [finding("validation", text) for text in texts]
    except installer.InstallError as exc:
        findings.append(finding("modification", str(exc)))
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / name
        installer.write_files(folder, files)
        if "signature" in source:
            try:
                certificate = Path(temporary) / "root.pem"
                certificate.write_bytes(installer.trust_anchor(archive, source))
                installer.verify_signature(name, folder, certificate)
            except installer.InstallError as exc:
                findings.append(finding("signature", str(exc)))
        if run_scan:
            summary = skill_gate.summarize(skill_gate.scan(folder))
            findings += [
                finding("security", text) for text in skill_gate.scan_problems(summary, entry)
            ]
    return findings


def audit_source(lock: dict, name: str, run_scan: bool) -> dict:
    source = lock["sources"][name]
    head = head_commit(source["repository"])
    result = {"repository": source["repository"], "locked": source["commit"], "head": head}
    if head == source["commit"]:
        return {**result, "findings": []}
    archive = installer.Archive(installer.download(source["repository"], head))
    findings = audit_files(archive, source)
    for skill, entry in lock["skills"].items():
        if entry["source"] == name:
            findings += audit_skill(skill, entry, source, archive, run_scan)
    return {**result, "findings": findings}


def audit(lock: dict, run_scan: bool) -> dict:
    report = {}
    for name in lock["sources"]:
        try:
            report[name] = audit_source(lock, name, run_scan)
        except (
            installer.InstallError,
            OSError,
            RuntimeError,
            subprocess.TimeoutExpired,
            tarfile.TarError,
        ) as exc:
            report[name] = {"error": str(exc)}
    return report


def clean(text: str) -> str:
    """Upstream text is untrusted: keep it inside one table cell."""
    return re.sub(r"[^\w .,:;/()'=-]", " ", text)[:200]


def markdown(report: dict) -> str:
    lines = ["# Upstream skill audit", "", "Nothing was installed or changed.", ""]
    for name, result in report.items():
        lines.append(f"## {name}")
        if "error" in result:
            lines += [f"Audit failed: {clean(result['error'])}", ""]
            continue
        lines.append(f"{result['repository']}: locked `{result['locked'][:12]}`, ")
        lines[-1] += f"upstream `{result['head'][:12]}`"
        if result["findings"]:
            lines += ["", "| Kind | Skill | Detail |", "|---|---|---|"]
            lines += [
                f"| {item['kind']} | {item.get('skill', '')} | {clean(item['detail'])} |"
                for item in result["findings"]
            ]
        else:
            lines += ["", "No change affects the locked skills."]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--no-scan", action="store_true", help="skip SkillSpector")
    args = parser.parse_args(argv)
    try:
        lock = installer.load_lock()
    except (OSError, installer.InstallError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    report = audit(lock, not args.no_scan)
    text = markdown(report)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        args.markdown.write_text(text, encoding="utf-8")
    print(text)
    return any("error" in result for result in report.values())


if __name__ == "__main__":
    sys.exit(main())
