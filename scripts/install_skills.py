"""Install reviewed upstream skills, pinned to a commit and hash-verified.

The skills belong to their publishers and are installed with their licenses into git-ignored folders
under skills/. This repository holds no copy of them. They are unmodified, except where the lock file
declares a modification; each one is listed in the installed skill.

  python scripts/install_skills.py                      list the groups and skills
  python scripts/install_skills.py --all                install everything
  python scripts/install_skills.py --group gpu-ai       install one group (repeatable)
  python scripts/install_skills.py red-hat-diagnostics  install by name
  python scripts/install_skills.py --all --check        verify installed files against the lock
  python scripts/install_skills.py --all --remove       delete installed skills
  python scripts/install_skills.py --relock nvidia COMMIT   pin another commit; needs a new review

Add --scan to run SkillSpector before installing, and --report FILE to keep its results.
A skill is refused if its content differs from the lock file, its publisher's signature does not
verify, or its security review is not approved. There is no option to skip these checks.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

import skill_gate
from skill_gate import Files

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "skills/upstream.lock.json"
MARKER = ".upstream-install.json"
LEGACY_MARKERS = (".azure-skills-install.json",)
LICENSE_PREFIX = "UPSTREAM-"
MODIFICATIONS = f"{LICENSE_PREFIX}MODIFICATIONS"
OVERLAYS = "docs/overlays"
SIGNATURE_FILE = "skill.oms.sig"
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024
MAX_FILE_BYTES = 20 * 1024 * 1024
# Dependencies of the verifier are resolved as of this date.
SIGNATURE_TOOL = (
    "-q --python 3.12 --exclude-newer 2026-11-28T00:00:00Z --with certifi==2026.11.20 "
    "--with pyopenssl==26.4.0 --from model-signing==1.1.1 model_signing"
).split()
RESERVED = re.compile(r"(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", re.I)
UNSAFE_CHARACTER = re.compile(r'[<>:"|?*\\\x00-\x1f]')


class InstallError(Exception):
    pass


def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InstallError("the lock file defines a name twice")
    return result


def load_lock(path: Path = LOCK) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
        lock = json.loads(text, object_pairs_hook=reject_duplicates)
    except ValueError as exc:
        raise InstallError(f"the lock file is not valid JSON: {exc}") from exc
    for key in ("sources", "skills", "rejected"):
        if not isinstance(lock, dict) or not isinstance(lock.get(key), dict):
            raise InstallError(f"the lock file has no {key}")
    return lock


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree_hash(files: Files) -> str:
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(f"{name}\0{sha256(files[name])}\n".encode())
    return digest.hexdigest()


def select(lock: dict, names: list[str], groups: list[str], everything: bool) -> dict[str, dict]:
    skills = lock["skills"]
    known_groups = {entry["group"] for entry in skills.values()}
    unknown = [name for name in names if name not in skills]
    unknown += [group for group in groups if group not in known_groups]
    if unknown:
        raise InstallError(f"not in the lock file: {', '.join(unknown)}")
    return {
        name: entry
        for name, entry in skills.items()
        if everything or name in names or entry["group"] in groups
    }


def download(repository: str, commit: str) -> bytes:
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise InstallError("invalid repository name")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise InstallError("commit must be a full 40-character SHA")
    url = f"https://codeload.github.com/{repository}/tar.gz/{commit}"
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - fixed https host
        data = response.read(MAX_ARCHIVE_BYTES + 1)
    if len(data) > MAX_ARCHIVE_BYTES:
        raise InstallError("archive is larger than expected")
    return data


def safe_inner(inner: PurePosixPath) -> bool:
    return bool(inner.parts) and not any(
        part in ("..", ".")
        or UNSAFE_CHARACTER.search(part)
        or part.endswith((".", " "))
        or RESERVED.fullmatch(part)
        for part in inner.parts
    )


class Archive:
    """Regular files and links of a GitHub tarball. Nothing is extracted to disk."""

    def __init__(self, data: bytes) -> None:
        self.members: dict[str, tarfile.TarInfo] = {}
        self._tar = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
        for member in self._tar:
            # The archive has a single top-level folder.
            parts = PurePosixPath(member.name).parts[1:]
            if parts and not member.isdir():
                self.members["/".join(parts)] = member

    def read(self, path: str) -> bytes | None:
        member = self.members.get(path)
        if member is None or not member.isfile():
            return None
        if member.size > MAX_FILE_BYTES:
            raise InstallError(f"{path}: file is larger than expected")
        return self._tar.extractfile(member).read()

    def skill(self, name: str, entry: dict) -> Files:
        """The files of one skill. A link is followed only if the lock file declares it.

        With `include`, only the named files are taken, and all of them must exist.
        """
        root, links = entry["path"], dict(entry.get("symlinks", {}))
        include = entry.get("include")
        files: Files = {}
        for path, member in self.members.items():
            if not path.startswith(f"{root}/"):
                continue
            inner = path[len(root) + 1 :]
            if include is not None and inner not in include:
                continue
            if not safe_inner(PurePosixPath(inner)) or (
                "/" not in inner
                and (inner in (MARKER, *LEGACY_MARKERS) or inner.startswith(LICENSE_PREFIX))
            ):
                raise InstallError(f"{name}: unsupported archive entry {path}")
            if member.issym():
                files[inner] = self._follow(name, path, member.linkname, links.pop(inner, None))
                continue
            content = self.read(path)
            if content is None:
                raise InstallError(f"{name}: unsupported archive entry {path}")
            files[inner] = content
        if links:
            raise InstallError(f"{name}: declared link {min(links)} not found")
        missing = sorted(set(include or ()) - files.keys())
        if missing:
            raise InstallError(f"{name}: {missing[0]} not found at {root}")
        if len({inner.lower() for inner in files}) != len(files):
            raise InstallError(f"{name}: file names differ only in case")
        return files

    def _follow(self, name: str, path: str, link: str, declared: str | None) -> bytes:
        target = posixpath.normpath(posixpath.join(posixpath.dirname(path), link))
        if declared is None or link.startswith("/") or target != declared:
            raise InstallError(f"{name}: unsupported archive entry {path} -> {link}")
        # The target must be a regular file of the same archive, not another link.
        content = self.read(target)
        if content is None:
            raise InstallError(f"{name}: link target {target} not found")
        return content

    def named(self, name: str) -> list[str]:
        """Folders called `name` that hold a SKILL.md. Used to find moved skills."""
        suffix = f"/{name}/SKILL.md"
        return sorted(path[: -len("/SKILL.md")] for path in self.members if path.endswith(suffix))


def read_licenses(archive: Archive, source: dict) -> Files:
    licenses: Files = {}
    for path, expected in source["license_files"].items():
        content = archive.read(path)
        if content is None:
            raise InstallError(f"{source['repository']}: {path} not found")
        if sha256(content) != expected:
            raise InstallError(f"{source['repository']}: {path} changed; review the license")
        licenses[posixpath.basename(path)] = content
    if not licenses:
        raise InstallError(f"{source['repository']}: no license file in the lock file")
    return licenses


def entry_file(entry: dict) -> str:
    """The upstream file that shows that a skill is still where it was."""
    return entry["include"][0] if "include" in entry else "SKILL.md"


def verify(name: str, entry: dict, files: Files) -> None:
    # A partial skill gets a local SKILL.md, which `prepare` checks after it is added.
    problems = [] if "include" in entry else skill_gate.static_problems(name, files)
    if "SKILL.md not found" in problems:
        raise InstallError(f"{name}: SKILL.md not found at {entry['path']}")
    if tree_hash(files) != entry["sha256"]:
        raise InstallError(f"{name}: content does not match the lock file")
    problems += skill_gate.lock_problems(entry)
    if problems:
        raise InstallError(f"{name}: {'; '.join(problems)}")


def final_hash(entry: dict) -> str:
    """The hash of the skill as installed."""
    return entry.get("installed_sha256", entry["sha256"])


def modify(name: str, entry: dict, source: dict, files: Files, root: Path = ROOT) -> Files:
    """Apply the modifications that the lock file declares to a verified skill."""
    changes = entry.get("local_modifications")
    if changes in (None, "none"):
        return files
    if "signature" in source:
        raise InstallError(f"{name}: a signed skill cannot be modified")
    files = dict(files)
    for change in changes["replace"]:
        old, new = change["old"].encode(), change["new"].encode()
        if files.get(change["file"], b"").count(old) != 1:
            raise InstallError(f"{name}: a declared modification no longer applies")
        files[change["file"]] = files[change["file"]].replace(old, new)
    for inner, added in changes["add"].items():
        path = PurePosixPath(added["source"])
        if path.parent.as_posix() != OVERLAYS or not safe_inner(PurePosixPath(inner)):
            raise InstallError(f"{name}: unsafe local file {inner}")
        if inner in files:
            raise InstallError(f"{name}: {inner} already exists upstream")
        content = (root / path).read_bytes()
        if sha256(content) != added["sha256"]:
            raise InstallError(f"{name}: {path} does not match the lock file")
        files[inner] = content
    return files


def prepare(name: str, entry: dict, source: dict, upstream: Files) -> Files:
    """Verify the upstream content first, then the content that is installed."""
    verify(name, entry, upstream)
    files = modify(name, entry, source, upstream)
    if tree_hash(files) != final_hash(entry):
        raise InstallError(f"{name}: modified content does not match the lock file")
    problems = skill_gate.static_problems(name, files) + skill_gate.link_problems(files)
    if problems:
        raise InstallError(f"{name}: {'; '.join(problems)}")
    return files


def verify_signature(name: str, folder: Path, root_certificate: Path) -> None:
    """Check the publisher's signature over every file of the skill."""
    signature = folder / SIGNATURE_FILE
    if not signature.is_file():
        raise InstallError(f"{name}: {SIGNATURE_FILE} not found")
    command = [skill_gate.uvx(), *SIGNATURE_TOOL, "verify", "certificate", str(folder)]
    command += ["--signature", str(signature), "--certificate_chain", str(root_certificate)]
    result = subprocess.run(  # noqa: S603 - fixed command
        command,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=skill_gate.tool_environment(),
        timeout=300,
        check=False,
    )
    if result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()[-1:]
        raise InstallError(f"{name}: signature verification failed: {' '.join(detail)[:200]}")


def write_files(folder: Path, files: Files) -> None:
    for inner, content in files.items():
        path = folder / inner
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def is_ours(folder: Path) -> bool:
    return not folder.is_symlink() and any(
        (folder / marker).is_file() for marker in (MARKER, *LEGACY_MARKERS)
    )


def installed_files(folder: Path) -> Files:
    files = {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and not path.is_symlink()
    }
    return {
        inner: content
        for inner, content in files.items()
        if "/" in inner or (inner != MARKER and not inner.startswith(LICENSE_PREFIX))
    }


def marker(name: str, entry: dict, source: dict) -> bytes:
    record = {
        "skill": name,
        "organization": source["organization"],
        "repository": source["repository"],
        "path": entry["path"],
        "commit": source["commit"],
        "license": source["license"],
        "sha256": final_hash(entry),
        "modified": entry.get("local_modifications", "none") != "none",
    }
    return (json.dumps(record, indent=2) + "\n").encode()


def install(
    lock: dict,
    selected: dict[str, dict],
    archives: dict[str, Archive],
    target: Path,
    run_scan: bool = False,
) -> dict[str, dict]:
    """Verify every selected skill, then install them. Nothing is written if any check fails."""
    for name in selected:
        if not skill_gate.NAME.fullmatch(name):
            raise InstallError(f"{name!r}: invalid skill name")
        folder = target / name
        if (folder.exists() or folder.is_symlink()) and not is_ours(folder):
            raise InstallError(f"{folder} exists and was not installed by this script")
    content = {name: archives[e["source"]].skill(name, e) for name, e in selected.items()}
    licenses = {s: read_licenses(archives[s], lock["sources"][s]) for s in archives}
    for name, entry in selected.items():
        source = lock["sources"][entry["source"]]
        content[name] = prepare(name, entry, source, content[name])

    reports: dict[str, dict] = {}
    staging = Path(tempfile.mkdtemp(prefix=".install-", dir=target))
    try:
        for name, entry in selected.items():
            source = lock["sources"][entry["source"]]
            folder = staging / name
            write_files(folder, content[name])
            if "signature" in source:
                certificate = staging / f"{entry['source']}-root.pem"
                certificate.write_bytes(trust_anchor(archives[entry["source"]], source))
                verify_signature(name, folder, certificate)
            if run_scan:
                report = skill_gate.scan(folder)
                reports[name] = report
                problems = skill_gate.scan_problems(skill_gate.summarize(report), entry)
                if problems:
                    raise InstallError(f"{name}: SkillSpector: {'; '.join(problems)}")
        for name, entry in selected.items():
            source = lock["sources"][entry["source"]]
            folder = staging / name
            extra = {
                f"{LICENSE_PREFIX}{file}": text for file, text in licenses[entry["source"]].items()
            }
            changes = entry.get("local_modifications", "none")
            if changes != "none":
                extra[MODIFICATIONS] = (
                    f"Modified by sre-agent-forge: {changes['reason']}\n".encode()
                )
            write_files(folder, {**extra, MARKER: marker(name, entry, source)})
        for name in selected:
            replace(staging / name, target / name, staging / f"{name}.old")
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return reports


def trust_anchor(archive: Archive, source: dict) -> bytes:
    path, expected = source["signature"]["root"], source["signature"]["root_sha256"]
    content = archive.read(path)
    if content is None or sha256(content) != expected:
        raise InstallError(f"{source['repository']}: {path} is missing or changed")
    return content


def replace(new: Path, folder: Path, old: Path) -> None:
    if folder.exists():
        folder.rename(old)
    try:
        new.rename(folder)
    except OSError:
        if old.exists():
            old.rename(folder)
        raise


def check(selected: dict[str, dict], target: Path) -> list[str]:
    problems = []
    for name, entry in selected.items():
        folder = target / name
        if not is_ours(folder):
            problems.append(f"{name}: not installed")
        elif tree_hash(installed_files(folder)) != final_hash(entry):
            problems.append(f"{name}: differs from the lock file")
        else:
            problems += [f"{name}: {problem}" for problem in skill_gate.lock_problems(entry)]
    return problems


def remove(selected: dict[str, dict], target: Path) -> None:
    for name in selected:
        if is_ours(target / name):
            shutil.rmtree(target / name)


def relock(lock: dict, source_name: str, archive: Archive, commit: str) -> dict:
    """Pin another commit. A skill whose content changed loses its approval."""
    sources = lock["sources"]
    if source_name not in sources:
        raise InstallError(f"{source_name}: unknown source")
    # License and trust anchor hashes are left alone, so that a change there is a manual decision.
    read_licenses(archive, sources[source_name])
    skills = {}
    for name, entry in lock["skills"].items():
        if entry["source"] == source_name:
            files = archive.skill(name, entry)
            if entry_file(entry) not in files:
                moved = ", ".join(archive.named(name)) or "nowhere else"
                raise InstallError(f"{name}: not at {entry['path']}; found in {moved}")
            if tree_hash(files) != entry["sha256"]:
                pending = {"status": "review-required", "reason": f"content changed at {commit}"}
                entry = {**entry, "sha256": tree_hash(files), "security": pending}
                if "installed_sha256" in entry:
                    changed = modify(name, entry, sources[source_name], files)
                    entry["installed_sha256"] = tree_hash(changed)
        skills[name] = entry
    return {
        **lock,
        "sources": {**sources, source_name: {**sources[source_name], "commit": commit}},
        "skills": skills,
    }


def fetch(lock: dict, selected: dict[str, dict]) -> dict[str, Archive]:
    used = sorted({entry["source"] for entry in selected.values()})
    sources = lock["sources"]
    return {
        name: Archive(download(sources[name]["repository"], sources[name]["commit"]))
        for name in used
    }


def listing(lock: dict, target: Path) -> str:
    groups: dict[str, list[str]] = {}
    for name, entry in lock["skills"].items():
        state = "installed" if is_ours(target / name) else "-"
        source = lock["sources"][entry["source"]]
        mode = "" if entry["integration"] == "usable" else f"  [{entry['integration']}]"
        groups.setdefault(entry["group"], []).append(
            f"  {name:38} {source['repository']:38} {state}{mode}"
        )
    lines = [f"{group}\n" + "\n".join(rows) for group, rows in groups.items()]
    return "\n".join([*lines, "\nChoose names, --group GROUP or --all."])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("names", nargs="*", metavar="SKILL")
    parser.add_argument("--group", action="append", default=[])
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--scan", action="store_true")
    parser.add_argument("--report", type=Path, metavar="FILE")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--remove", action="store_true")
    actions.add_argument("--relock", nargs=2, metavar=("SOURCE", "COMMIT"))
    args = parser.parse_args(argv)
    if args.report and not args.scan:
        parser.error("--report needs --scan")
    target = LOCK.parent
    try:
        lock = load_lock()
        if args.relock:
            source, commit = args.relock
            if source not in lock["sources"]:
                raise InstallError(f"{source}: unknown source")
            archive = Archive(download(lock["sources"][source]["repository"], commit))
            updated = relock(lock, source, archive, commit)
            LOCK.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8", newline="\n")
            print("Lock file updated. Review the upstream changes before approving them.")
            return 0
        selected = select(lock, args.names, args.group, args.all)
        if not selected:
            print(listing(lock, target))
            return 0
        if args.check:
            problems = check(selected, target)
            print("\n".join(problems) or f"{len(selected)} skills match the lock file.")
            return bool(problems)
        if args.remove:
            remove(selected, target)
            print("Removed.")
            return 0
        reports = install(lock, selected, fetch(lock, selected), target, args.scan)
        if args.report:
            args.report.write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")
    except (
        InstallError,
        OSError,
        RuntimeError,
        subprocess.TimeoutExpired,
        tarfile.TarError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Installed {len(selected)} skills.")
    guidance = [name for name, entry in selected.items() if entry["integration"] != "usable"]
    if guidance:
        print(f"Guidance only, not connected to a live system here: {', '.join(guidance)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
