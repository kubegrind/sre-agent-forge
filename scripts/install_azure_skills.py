"""Install selected skills from microsoft/azure-skills, pinned and hash-verified.

The skills are Microsoft's, unmodified, under the MIT license. They are installed into
git-ignored folders under skills/, so this repository holds no copy of them.

  python scripts/install_azure_skills.py            install or update to the locked version
  python scripts/install_azure_skills.py --check    verify that installed files match the lock
  python scripts/install_azure_skills.py --remove   delete the installed skills
  python scripts/install_azure_skills.py --relock COMMIT   pin another commit, then review the diff
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "skills/azure-skills.lock.json"
LICENSE_NAME = "LICENSE.azure-skills"
MARKER = ".azure-skills-install.json"
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024
Files = dict[str, bytes]


class InstallError(Exception):
    pass


def load_lock(path: Path = LOCK) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def tree_hash(files: Files) -> str:
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(f"{name}\0{hashlib.sha256(files[name]).hexdigest()}\n".encode())
    return digest.hexdigest()


def download(repository: str, commit: str) -> bytes:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise InstallError("commit must be a full 40-character SHA")
    url = f"https://codeload.github.com/{repository}/tar.gz/{commit}"
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - fixed https host
        data = response.read(MAX_ARCHIVE_BYTES + 1)
    if len(data) > MAX_ARCHIVE_BYTES:
        raise InstallError("archive is larger than expected")
    return data


def read_archive(data: bytes, paths: dict[str, str]) -> tuple[dict[str, Files], bytes]:
    """Return the files of each skill and the license. Links and special files are rejected."""
    skills: dict[str, Files] = {name: {} for name in paths}
    license_text = b""
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            # The archive has a single top-level folder.
            relative = PurePosixPath(*PurePosixPath(member.name).parts[1:])
            if str(relative) == "LICENSE" and member.isfile():
                license_text = archive.extractfile(member).read()
            for name, path in paths.items():
                if not relative.is_relative_to(path) or member.isdir():
                    continue
                inner = relative.relative_to(path)
                if not member.isfile() or ".." in inner.parts:
                    raise InstallError(f"{name}: unsupported archive entry {member.name}")
                skills[name][inner.as_posix()] = archive.extractfile(member).read()
    return skills, license_text


def verify(lock: dict, skills: dict[str, Files]) -> None:
    for name, entry in lock["skills"].items():
        if "SKILL.md" not in skills[name]:
            raise InstallError(f"{name}: SKILL.md not found at {entry['path']}")
        if tree_hash(skills[name]) != entry["sha256"]:
            raise InstallError(f"{name}: content does not match the lock file")


def installed_files(folder: Path) -> Files:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and path.name not in (MARKER, LICENSE_NAME)
    }


def is_ours(folder: Path) -> bool:
    return (folder / MARKER).is_file()


def install(lock: dict, skills: dict[str, Files], license_text: bytes, target: Path) -> None:
    verify(lock, skills)
    if not license_text:
        raise InstallError("upstream LICENSE not found")
    for name in lock["skills"]:
        if (target / name).exists() and not is_ours(target / name):
            raise InstallError(f"{target / name} exists and was not installed by this script")
    for name, files in skills.items():
        staging = Path(tempfile.mkdtemp(prefix=f".{name}-", dir=target))
        try:
            for inner, content in files.items():
                path = staging / inner
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            (staging / LICENSE_NAME).write_bytes(license_text)
            source = {key: lock[key] for key in ("repository", "commit", "license")}
            (staging / MARKER).write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
            if (target / name).exists():
                shutil.rmtree(target / name)
            staging.rename(target / name)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise


def check(lock: dict, target: Path) -> list[str]:
    problems = []
    for name, entry in lock["skills"].items():
        folder = target / name
        if not is_ours(folder):
            problems.append(f"{name}: not installed")
        elif tree_hash(installed_files(folder)) != entry["sha256"]:
            problems.append(f"{name}: differs from the lock file")
    return problems


def remove(lock: dict, target: Path) -> None:
    for name in lock["skills"]:
        if is_ours(target / name):
            shutil.rmtree(target / name)


def relock(lock: dict, commit: str) -> dict:
    paths = {name: entry["path"] for name, entry in lock["skills"].items()}
    skills, _ = read_archive(download(lock["repository"], commit), paths)
    entries = {}
    for name, path in paths.items():
        if "SKILL.md" not in skills[name]:
            raise InstallError(f"{name}: SKILL.md not found at {path} in {commit}")
        entries[name] = {"path": path, "sha256": tree_hash(skills[name])}
    return {**lock, "commit": commit, "skills": entries}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--remove", action="store_true")
    group.add_argument("--relock", metavar="COMMIT")
    args = parser.parse_args(argv)
    target = LOCK.parent
    lock = load_lock()
    try:
        if args.check:
            problems = check(lock, target)
            print("\n".join(problems) or f"{len(lock['skills'])} Azure skills match the lock file.")
            return bool(problems)
        if args.remove:
            remove(lock, target)
            print("Removed.")
            return 0
        if args.relock:
            updated = relock(lock, args.relock)
            LOCK.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8", newline="\n")
            print("Lock file updated. Review the upstream changes before committing it.")
            return 0
        paths = {name: entry["path"] for name, entry in lock["skills"].items()}
        skills, license_text = read_archive(download(lock["repository"], lock["commit"]), paths)
        install(lock, skills, license_text, target)
    except (InstallError, OSError, tarfile.TarError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Installed {len(skills)} skills from {lock['repository']} at {lock['commit'][:12]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
