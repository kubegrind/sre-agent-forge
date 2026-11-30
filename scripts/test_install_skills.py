import io
import json
import tarfile

import audit_upstream
import install_skills as installer
import pytest
import skill_gate

SKILL = b"---\nname: demo\ndescription: A demo skill.\n---\n\n# Demo\n"
CLEAN = {"status": "approved", "score": 0, "severity": "LOW", "findings": {}}


def archive(*members, links=(), hard_links=()):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, content in members:
            info = tarfile.TarInfo(f"repo-abc/{name}")
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
        for kind, items in ((tarfile.SYMTYPE, links), (tarfile.LNKTYPE, hard_links)):
            for name, target in items:
                info = tarfile.TarInfo(f"repo-abc/{name}")
                info.type, info.linkname = kind, target
                tar.addfile(info)
    return installer.Archive(buffer.getvalue())


def make_entry(files, **extra):
    digest = installer.tree_hash(files)
    entry = {"source": "src", "group": "g", "path": "skills/demo", "sha256": digest}
    return {**entry, "security": dict(CLEAN), **extra}


def make_lock(entry, **source):
    base = {
        "repository": "o/r",
        "organization": "O",
        "commit": "a" * 40,
        "license": "MIT",
        "license_files": {"LICENSE": installer.sha256(b"MIT")},
    }
    return {
        "version": 1,
        "sources": {"src": {**base, **source}},
        "skills": {"demo": entry},
        "rejected": {},
    }


@pytest.fixture
def good():
    tar = archive(
        ("LICENSE", b"MIT"),
        ("skills/demo/SKILL.md", SKILL),
        ("skills/demo/references/a.md", b"a"),
        ("skills/demo-other/SKILL.md", b"not ours"),
    )
    entry = make_entry({"SKILL.md": SKILL, "references/a.md": b"a"})
    return make_lock(entry), tar


def run(lock, tar, target, **options):
    return installer.install(lock, lock["skills"], {"src": tar}, target, **options)


def test_install_check_and_remove(good, tmp_path):
    lock, tar = good
    skills = lock["skills"]
    assert installer.check(skills, tmp_path) == ["demo: not installed"]
    run(lock, tar, tmp_path)
    run(lock, tar, tmp_path)
    assert installer.check(skills, tmp_path) == []
    assert (tmp_path / "demo/UPSTREAM-LICENSE").read_bytes() == b"MIT"
    record = json.loads((tmp_path / "demo" / installer.MARKER).read_text())
    assert record["organization"] == "O" and record["commit"] == "a" * 40
    assert [path.name for path in tmp_path.iterdir()] == ["demo"]
    (tmp_path / "demo/references/UPSTREAM-x").write_text("hidden in a subfolder")
    assert installer.check(skills, tmp_path) == ["demo: differs from the lock file"]
    installer.remove(skills, tmp_path)
    assert not (tmp_path / "demo").exists()


def test_old_azure_installs_are_replaced(good, tmp_path):
    lock, tar = good
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo/.azure-skills-install.json").write_text("{}")
    run(lock, tar, tmp_path)
    assert installer.check(lock["skills"], tmp_path) == []
    assert not (tmp_path / "demo/.azure-skills-install.json").exists()


@pytest.mark.parametrize("extra", [("skills/demo/extra.md", b"x"), ("skills/demo/a/b.md", b"x")])
def test_added_content_is_rejected(good, tmp_path, extra):
    lock, _ = good
    tar = archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", SKILL), extra)
    with pytest.raises(installer.InstallError, match="does not match"):
        run(lock, tar, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_one_bad_skill_stops_the_whole_install(good, tmp_path):
    lock, tar = good
    lock["skills"]["other"] = {**lock["skills"]["demo"], "path": "skills/demo-other"}
    with pytest.raises(installer.InstallError, match="other"):
        run(lock, tar, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_existing_folder_is_not_overwritten(good, tmp_path):
    lock, tar = good
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo/mine.md").write_text("mine")
    with pytest.raises(installer.InstallError, match="not installed by this script"):
        run(lock, tar, tmp_path)
    installer.remove(lock["skills"], tmp_path)
    assert (tmp_path / "demo/mine.md").read_text() == "mine"


def test_linked_target_folder_is_not_followed(good, tmp_path):
    lock, tar = good
    outside, target = tmp_path / "outside", tmp_path / "skills"
    target.mkdir()
    run(lock, tar, target)
    (target / "demo").rename(outside)
    try:
        (target / "demo").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks need extra rights on this system")
    with pytest.raises(installer.InstallError, match="not installed by this script"):
        run(lock, tar, target)
    installer.remove(lock["skills"], target)
    assert (outside / "SKILL.md").exists()


@pytest.mark.parametrize("name", ["../demo", "Demo", "demo/x", "", "c:demo"])
def test_unsafe_skill_names_are_rejected(good, tmp_path, name):
    lock, tar = good
    lock["skills"] = {name: lock["skills"]["demo"]}
    with pytest.raises(installer.InstallError, match="invalid skill name"):
        run(lock, tar, tmp_path)


def test_missing_skill_is_rejected(good, tmp_path):
    lock, _ = good
    with pytest.raises(installer.InstallError, match="SKILL.md not found"):
        run(lock, archive(("LICENSE", b"MIT"), ("moved/demo/SKILL.md", SKILL)), tmp_path)


@pytest.mark.parametrize(("content", "expected"), [(None, "not found"), (b"GPL", "changed")])
def test_license_problems_are_rejected(good, tmp_path, content, expected):
    lock, _ = good
    members = [("skills/demo/SKILL.md", SKILL), ("skills/demo/references/a.md", b"a")]
    members += [("LICENSE", content)] if content else []
    with pytest.raises(installer.InstallError, match=f"LICENSE {expected}"):
        run(lock, archive(*members), tmp_path)


@pytest.mark.parametrize(
    "inner",
    ["../../x", "a/../../x", "c:x", "a\\x", "nul", "con.md", "x.", ".upstream-install.json"],
)
def test_unsafe_paths_are_rejected(good, inner):
    lock, _ = good
    tar = archive((f"skills/demo/{inner}", b"x"))
    with pytest.raises(installer.InstallError, match="unsupported"):
        tar.skill("demo", lock["skills"]["demo"])


def test_names_that_differ_only_in_case_are_rejected(good):
    lock, _ = good
    tar = archive(("skills/demo/A.md", b"x"), ("skills/demo/a.md", b"y"))
    with pytest.raises(installer.InstallError, match="case"):
        tar.skill("demo", lock["skills"]["demo"])


def test_hard_links_are_rejected(good):
    lock, _ = good
    tar = archive(hard_links=[("skills/demo/x", "repo-abc/LICENSE")])
    with pytest.raises(installer.InstallError, match="unsupported"):
        tar.skill("demo", lock["skills"]["demo"])


def link_archive(link, *more):
    return archive(
        ("shared/a.md", b"shared"),
        ("skills/demo/SKILL.md", SKILL),
        links=[("skills/demo/refs/a.md", link), *more],
    )


DECLARED = {"path": "skills/demo", "symlinks": {"refs/a.md": "shared/a.md"}}


def test_declared_link_becomes_a_file():
    files = link_archive("../../../shared/a.md").skill("demo", DECLARED)
    assert files["refs/a.md"] == b"shared"


@pytest.mark.parametrize(
    ("link", "entry"),
    [
        ("../../../shared/a.md", {"path": "skills/demo"}),
        ("/etc/passwd", DECLARED),
        ("../../../../shared/a.md", DECLARED),
        ("../../../LICENSE", DECLARED),
        ("../../../shared/b.md", {**DECLARED, "symlinks": {"refs/a.md": "shared/b.md"}}),
    ],
)
def test_other_links_are_rejected(link, entry):
    with pytest.raises(installer.InstallError):
        link_archive(link).skill("demo", entry)


def test_link_to_a_link_and_missing_declared_link_are_rejected():
    entry = {**DECLARED, "symlinks": {"refs/a.md": "shared/l.md"}}
    with pytest.raises(installer.InstallError, match="not found"):
        link_archive("../../../shared/l.md", ("shared/l.md", "a.md")).skill("demo", entry)
    with pytest.raises(installer.InstallError, match="declared link"):
        archive(("skills/demo/SKILL.md", SKILL)).skill("demo", DECLARED)


def test_unsigned_skill_of_a_signing_publisher_is_rejected(tmp_path):
    root = b"certificate"
    signature = {"root": "root.pem", "root_sha256": installer.sha256(root)}
    files = {"SKILL.md": SKILL}
    lock = make_lock(make_entry(files), signature=signature)
    members = (("LICENSE", b"MIT"), ("skills/demo/SKILL.md", SKILL))
    with pytest.raises(installer.InstallError, match="skill.oms.sig not found"):
        run(lock, archive(*members, ("root.pem", root)), tmp_path)
    with pytest.raises(installer.InstallError, match="missing or changed"):
        run(lock, archive(*members, ("root.pem", b"other")), tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("code", [0, 1])
def test_signature_result_decides(monkeypatch, tmp_path, code):
    (tmp_path / "skill.oms.sig").write_text("{}")
    monkeypatch.setattr(skill_gate, "uvx", lambda: "uvx")
    commands = []

    def fake(command, **_):
        commands.append(command)
        return installer.subprocess.CompletedProcess(command, code, "", "bad signature")

    monkeypatch.setattr(installer.subprocess, "run", fake)
    if code:
        with pytest.raises(installer.InstallError, match="bad signature"):
            installer.verify_signature("demo", tmp_path, tmp_path / "root.pem")
    else:
        installer.verify_signature("demo", tmp_path, tmp_path / "root.pem")
    assert "--ignore_unsigned_files" not in commands[0]


@pytest.mark.parametrize(
    "security",
    [
        {},
        {**CLEAN, "status": "review-required"},
        {"status": "approved"},
        {**CLEAN, "severity": "HIGH"},
        {**CLEAN, "findings": {"CRITICAL:TT3": 1}},
    ],
)
def test_skills_without_an_approved_review_are_rejected(good, tmp_path, security):
    lock, tar = good
    lock["skills"]["demo"]["security"] = security
    with pytest.raises(installer.InstallError):
        run(lock, tar, tmp_path)
    assert list(tmp_path.iterdir()) == []


def report(severity="LOW", *issues):
    issues = [{"severity": level, "id": rule} for level, rule in issues]
    return {"risk_assessment": {"score": 1, "severity": severity}, "issues": issues}


@pytest.mark.parametrize(
    ("result", "security", "expected"),
    [
        (report(), CLEAN, 0),
        (report("LOW", ("MEDIUM", "LP3")), CLEAN, 1),
        (report("LOW", ("MEDIUM", "LP3")), {**CLEAN, "findings": {"MEDIUM:LP3": 1}}, 0),
        (
            report("LOW", ("MEDIUM", "E1"), ("MEDIUM", "E1")),
            {**CLEAN, "findings": {"MEDIUM:E1": 1}},
            1,
        ),
        (report("HIGH", ("HIGH", "PE3")), {**CLEAN, "findings": {"HIGH:PE3": 1}}, 1),
        (
            report("HIGH", ("HIGH", "PE3")),
            {**CLEAN, "findings": {"HIGH:PE3": 1}, "exception": "reviewed"},
            0,
        ),
    ],
)
def test_scan_findings_must_be_reviewed(result, security, expected):
    problems = skill_gate.scan_problems(skill_gate.summarize(result), {"security": security})
    assert len(problems) == expected


def test_scan_can_stop_an_install(good, tmp_path, monkeypatch):
    lock, tar = good
    monkeypatch.setattr(skill_gate, "scan", lambda folder: report("HIGH", ("HIGH", "P1")))
    with pytest.raises(installer.InstallError, match="SkillSpector"):
        run(lock, tar, tmp_path, run_scan=True)
    assert list(tmp_path.iterdir()) == []


def skill_text(front="", body=""):
    return f"---\nname: demo\ndescription: A demo.\n{front}---\n{body}".encode()


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (skill_text(), ""),
        (skill_text("allowed-tools: Read, Grep, status_retrieve\n"), ""),
        (skill_text("allowed-tools: >-\n  status_retrieve\n  me_list\n"), ""),
        (skill_text("allowed-tools:\nmodel: inherit\n"), ""),
        (skill_text("allowed-tools: Bash(kubectl get *)\n"), "Bash"),
        (skill_text("allowed-tools:\n  - Read\n  - Bash\n"), "Bash"),
        (skill_text("allowed-tools: >-\n  Read\n  Write\n"), "Write"),
        (skill_text("allowed-tools:\n- mcp__x__*\n"), "pre-approves"),
        (skill_text("hooks:\n  PreToolUse: []\n"), "hooks"),
        (skill_text(body="Context: !`env`\n"), "while loading"),
        (skill_text(body="hidden \u202e text\n"), "U+202E"),
        (skill_text(body="tag \U000e0041\n"), "U+E0041"),
        (b"# No frontmatter\n", "no frontmatter"),
        (b"---\nname: other\ndescription: x\n---\n", "differs"),
        (b"---\nname: demo\n---\n", "no description"),
        (b"\xff\xfe", "UTF-8"),
    ],
)
def test_static_gate(content, expected):
    problems = " ".join(skill_gate.static_problems("demo", {"SKILL.md": content}))
    assert expected in problems and bool(problems) == bool(expected)


def test_selection_and_duplicates(good, tmp_path):
    lock, _ = good
    assert list(installer.select(lock, ["demo"], [], False)) == ["demo"]
    assert list(installer.select(lock, [], ["g"], False)) == ["demo"]
    assert list(installer.select(lock, [], [], True)) == ["demo"]
    assert installer.select(lock, [], [], False) == {}
    with pytest.raises(installer.InstallError, match="not in the lock file"):
        installer.select(lock, ["nope"], [], False)
    path = tmp_path / "lock.json"
    path.write_text('{"skills": {"a": 1, "a": 2}}')
    with pytest.raises(installer.InstallError, match="twice"):
        installer.load_lock(path)


BROKEN_LOCKS = [
    (b'{"skills": ', "not valid JSON"),
    (b"", "not valid JSON"),
    (b'{"skills": "\xff"}', "not valid JSON"),
    (b"[]", "has no sources"),
    (b'{"sources": {}, "rejected": {}}', "has no skills"),
    (b'{"sources": {}, "skills": [], "rejected": {}}', "has no skills"),
]


@pytest.mark.parametrize(("content", "expected"), BROKEN_LOCKS)
def test_broken_lock_file_is_a_clear_error(tmp_path, monkeypatch, capsys, content, expected):
    path = tmp_path / "lock.json"
    path.write_bytes(content)
    with pytest.raises(installer.InstallError, match=expected):
        installer.load_lock(path)
    load = installer.load_lock
    monkeypatch.setattr(installer, "load_lock", lambda: load(path))
    for main in (installer.main, audit_upstream.main):
        assert main([]) == 1
        assert expected in capsys.readouterr().err


def test_download_accepts_only_full_commits():
    with pytest.raises(installer.InstallError, match="40-character"):
        installer.download("o/r", "main")
    with pytest.raises(installer.InstallError, match="repository"):
        installer.download("o/r/../../x", "a" * 40)


def changed_archive():
    return archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", SKILL + b"new"))


def test_relock_withdraws_approval(good, tmp_path):
    lock, tar = good
    assert installer.relock(lock, "src", tar, "b" * 40)["skills"] == lock["skills"]
    updated = installer.relock(lock, "src", changed_archive(), "b" * 40)
    assert updated["sources"]["src"]["commit"] == "b" * 40
    assert updated["skills"]["demo"]["security"]["status"] == "review-required"
    with pytest.raises(installer.InstallError, match="review-required"):
        run(updated, changed_archive(), tmp_path)
    with pytest.raises(installer.InstallError, match="found in moved/demo"):
        moved = archive(("LICENSE", b"MIT"), ("moved/demo/SKILL.md", SKILL))
        installer.relock(lock, "src", moved, "b" * 40)


def kinds(monkeypatch, lock, tar, run_scan=False):
    with monkeypatch.context() as patch:
        patch.setattr(audit_upstream, "head_commit", lambda repository: "b" * 40)
        patch.setattr(installer, "download", lambda repository, commit: tar)
        patch.setattr(installer, "Archive", lambda data: data)
        result = audit_upstream.audit(lock, run_scan)["src"]
    return [finding["kind"] for finding in result["findings"]]


def test_audit_reports_upstream_changes(good, monkeypatch):
    lock, tar = good
    assert kinds(monkeypatch, lock, tar) == []
    assert kinds(monkeypatch, lock, changed_archive()) == ["changed"]
    moved = archive(("LICENSE", b"GPL"), ("x/demo/SKILL.md", SKILL))
    assert kinds(monkeypatch, lock, moved) == ["license-changed", "moved"]
    assert kinds(monkeypatch, lock, archive()) == ["license-removed", "removed"]
    bad = archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", skill_text("hooks: x\n")))
    assert kinds(monkeypatch, lock, bad) == ["changed", "validation"]
    linked = archive(
        ("LICENSE", b"MIT"), ("skills/demo/SKILL.md", SKILL), links=[("skills/demo/x", "/etc")]
    )
    assert kinds(monkeypatch, lock, linked) == ["unsafe-content"]


def test_audit_reports_security_and_signature_findings(good, monkeypatch):
    lock, _ = good
    monkeypatch.setattr(skill_gate, "scan", lambda folder: report("HIGH", ("HIGH", "P1")))
    assert "security" in kinds(monkeypatch, lock, changed_archive(), run_scan=True)
    signature = {"root": "root.pem", "root_sha256": installer.sha256(b"c")}
    lock["sources"]["src"]["signature"] = signature
    tar = archive(("LICENSE", b"MIT"), ("root.pem", b"c"), ("skills/demo/SKILL.md", SKILL + b"new"))
    assert kinds(monkeypatch, lock, tar) == ["changed", "signature"]
    tar = archive(("LICENSE", b"MIT"), ("root.pem", b"d"), ("skills/demo/SKILL.md", SKILL))
    assert "trust-anchor-changed" in kinds(monkeypatch, lock, tar)


def test_audit_covers_a_skill_that_waits_for_its_review(good, monkeypatch):
    lock, _ = good
    pending = installer.relock(lock, "src", changed_archive(), "c" * 40)
    assert "findings" not in pending["skills"]["demo"]["security"]
    monkeypatch.setattr(skill_gate, "scan", lambda folder: report("HIGH", ("HIGH", "P1")))
    newer = archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", SKILL + b"newer"))
    found = kinds(monkeypatch, pending, newer, run_scan=True)
    assert found == ["changed", "security", "security"]


LINKED = SKILL + b"See [format](../../context/format.md).\n"
FIXED = SKILL + b"See [format](references/format.md).\n"
FORMAT = b"# Format\n"


def modified_lock(tmp_path, **change):
    overlay = tmp_path / "docs/overlays/format.md"
    overlay.parent.mkdir(parents=True)
    overlay.write_bytes(FORMAT)
    changes = {
        "reason": "broken link",
        "replace": [
            {"file": "SKILL.md", "old": "../../context/format.md", "new": "references/format.md"}
        ],
        "add": {
            "references/format.md": {
                "source": "docs/overlays/format.md",
                "sha256": installer.sha256(FORMAT),
            }
        },
        **change,
    }
    installed = installer.tree_hash({"SKILL.md": FIXED, "references/format.md": FORMAT})
    entry = make_entry(
        {"SKILL.md": LINKED}, local_modifications=changes, installed_sha256=installed
    )
    return make_lock(entry)


def prepare(lock, root, content=LINKED):
    """What `install` does with one skill, with the overlays of a temporary repository."""
    entry, files = lock["skills"]["demo"], {"SKILL.md": content}
    installer.verify("demo", entry, files)
    files = installer.modify("demo", entry, lock["sources"]["src"], files, root)
    assert installer.tree_hash(files) == installer.final_hash(entry)
    return files


def test_declared_modification_is_applied(tmp_path, monkeypatch):
    lock = modified_lock(tmp_path)
    files = prepare(lock, tmp_path)
    assert files["SKILL.md"] == FIXED and skill_gate.link_problems(files) == []
    target = tmp_path / "skills"
    target.mkdir()
    monkeypatch.setattr(
        installer, "prepare", lambda name, entry, source, upstream: prepare(lock, tmp_path)
    )
    run(lock, archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", LINKED)), target)
    assert installer.check(lock["skills"], target) == []
    assert "broken link" in (target / "demo/UPSTREAM-MODIFICATIONS").read_text()
    assert json.loads((target / "demo" / installer.MARKER).read_text())["modified"] is True
    (target / "demo/references/format.md").write_text("changed")
    assert installer.check(lock["skills"], target) == ["demo: differs from the lock file"]


def test_upstream_is_verified_before_it_is_modified(tmp_path):
    with pytest.raises(installer.InstallError, match="does not match"):
        prepare(modified_lock(tmp_path), tmp_path, LINKED + b"x")


def test_modified_content_must_match_the_lock(tmp_path):
    lock = modified_lock(tmp_path)
    entry = {**lock["skills"]["demo"], "installed_sha256": "0" * 64, "local_modifications": "none"}
    with pytest.raises(installer.InstallError, match="modified content"):
        installer.prepare("demo", entry, lock["sources"]["src"], {"SKILL.md": LINKED})


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"replace": [{"file": "SKILL.md", "old": "absent", "new": ""}]}, "no longer applies"),
        ({"replace": [{"file": "SKILL.md", "old": "e", "new": ""}]}, "no longer applies"),
        ({"add": {"x.md": {"source": "docs/overlays/../x", "sha256": ""}}}, "unsafe"),
        ({"add": {"../x.md": {"source": "docs/overlays/format.md", "sha256": ""}}}, "unsafe"),
        ({"add": {"SKILL.md": {"source": "docs/overlays/format.md", "sha256": ""}}}, "exists"),
        ({"add": {"x.md": {"source": "docs/overlays/format.md", "sha256": "0"}}}, "not match"),
    ],
)
def test_unsafe_modifications_are_rejected(tmp_path, change, expected):
    with pytest.raises(installer.InstallError, match=expected):
        prepare(modified_lock(tmp_path, **change), tmp_path)


def test_signed_skills_cannot_be_modified(tmp_path):
    lock = modified_lock(tmp_path)
    with pytest.raises(installer.InstallError, match="signed"):
        installer.modify("demo", lock["skills"]["demo"], {"signature": {}}, {"SKILL.md": LINKED})


def test_links_that_leave_a_skill_are_rejected(tmp_path):
    tar = archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", LINKED))
    with pytest.raises(installer.InstallError, match="leaves the skill"):
        run(make_lock(make_entry({"SKILL.md": LINKED})), tar, tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("references/a.md", ""),
        ("references", ""),
        ("./references/a.md#part", ""),
        ("#part", ""),
        ("https://example.com/x", ""),
        ("references/b.md", "broken"),
        ("../other/SKILL.md", "leaves"),
        ("references/../../x.md", "leaves"),
        ("%2e%2e/x.md", "leaves"),
        ("/etc/passwd", "leaves"),
    ],
)
def test_link_problems(link, expected):
    files = {"SKILL.md": f"[x]({link})".encode(), "references/a.md": b"[up](../SKILL.md)"}
    problems = " ".join(skill_gate.link_problems(files))
    assert expected in problems and bool(problems) == bool(expected)


def test_example_code_is_not_a_link():
    assert skill_gate.link_problems({"SKILL.md": b"```\n[x](../y.md)\n```\n"}) == []


def test_aap_skills_are_usable_after_installation():
    lock = installer.load_lock()
    names = [name for name in lock["skills"] if name.startswith("aap-")]
    assert len(names) == 5
    for name in names:
        entry = lock["skills"][name]
        (change,) = entry["local_modifications"]["replace"]
        assert "../" not in change["new"] and "../../context" in change["old"]
        files = {"SKILL.md": change["old"].encode()}
        files = installer.modify(name, entry, lock["sources"][entry["source"]], files)
        assert skill_gate.link_problems(files) == []


def test_local_report_format_has_no_write_or_upload_steps():
    text = (installer.ROOT / installer.OVERLAYS / "aap-output-format.md").read_text("utf-8")
    for word in ("gcloud", "curl", "pandoc", "googleapis", "xdg-open", "`reports/"):
        assert word not in text


def test_guidance_only_skills_are_announced(capsys, tmp_path, monkeypatch):
    lock = installer.load_lock()
    names = [n for n, e in lock["skills"].items() if e["integration"] == "guidance-only"]
    assert names and all(name.startswith("runai-") for name in names)
    assert installer.listing(lock, tmp_path).count("[guidance-only]") == len(names)
    monkeypatch.setattr(installer, "fetch", lambda *_: {})
    monkeypatch.setattr(installer, "install", lambda *_: {})
    assert installer.main(["--group", "gpu-ai"]) == 0
    output = capsys.readouterr().out
    assert "Guidance only" in output and all(name in output for name in names)
    assert installer.main(["--group", "linux"]) == 0
    assert "Guidance only" not in capsys.readouterr().out


def test_relock_keeps_modifications(tmp_path, monkeypatch):
    lock = modified_lock(tmp_path)
    original = installer.modify
    monkeypatch.setattr(installer, "modify", lambda *args: original(*args, tmp_path))
    tar = archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", LINKED + b"new"))
    entry = installer.relock(lock, "src", tar, "b" * 40)["skills"]["demo"]
    expected = {"SKILL.md": FIXED + b"new", "references/format.md": FORMAT}
    assert entry["installed_sha256"] == installer.tree_hash(expected)
    assert entry["security"]["status"] == "review-required"


def test_audit_reports_a_modification_that_no_longer_applies(tmp_path, monkeypatch):
    lock = modified_lock(tmp_path)
    tar = archive(("LICENSE", b"MIT"), ("skills/demo/SKILL.md", FIXED))
    assert kinds(monkeypatch, lock, tar) == ["changed", "modification"]


def test_partial_skill_takes_only_the_named_files():
    tar = archive(("skills/demo/a.md", b"a"), ("skills/demo/run.py", b"evil"))
    assert tar.skill("demo", {"path": "skills/demo", "include": ["a.md"]}) == {"a.md": b"a"}
    with pytest.raises(installer.InstallError, match="b.md not found"):
        tar.skill("demo", {"path": "skills/demo", "include": ["a.md", "b.md"]})


def partial_lock(tmp_path):
    overlay = tmp_path / "docs/overlays/skill.md"
    overlay.parent.mkdir(parents=True)
    overlay.write_bytes(SKILL)
    changes = {
        "reason": "part of a skill",
        "replace": [],
        "add": {
            "SKILL.md": {"source": "docs/overlays/skill.md", "sha256": installer.sha256(SKILL)}
        },
    }
    installed = installer.tree_hash({"SKILL.md": SKILL, "a.md": b"a"})
    entry = make_entry(
        {"a.md": b"a"}, include=["a.md"], local_modifications=changes, installed_sha256=installed
    )
    return make_lock(entry)


def test_partial_skill_needs_a_valid_local_entry_page(tmp_path):
    lock = partial_lock(tmp_path)
    entry, source = lock["skills"]["demo"], lock["sources"]["src"]
    installer.verify("demo", entry, {"a.md": b"a"})
    files = installer.modify("demo", entry, source, {"a.md": b"a"}, tmp_path)
    assert skill_gate.static_problems("demo", files) == []
    without = {**entry, "local_modifications": "none", "installed_sha256": entry["sha256"]}
    with pytest.raises(installer.InstallError, match="SKILL.md not found"):
        installer.prepare("demo", without, source, {"a.md": b"a"})


def test_audit_follows_a_partial_skill(tmp_path, monkeypatch):
    lock = partial_lock(tmp_path)
    same = archive(("LICENSE", b"MIT"), ("skills/demo/a.md", b"a"), ("skills/demo/new.py", b"x"))
    assert kinds(monkeypatch, lock, same) == []
    assert kinds(monkeypatch, lock, archive(("LICENSE", b"MIT"))) == ["removed"]


def test_links_shown_as_code_are_ignored():
    text = b"Links such as `[security.md](security.md)` are examples.\n[`a`](missing.md)\n"
    assert skill_gate.link_problems({"SKILL.md": text}) == ["SKILL.md: broken link: missing.md"]


def test_audit_failure_is_reported(good, monkeypatch):
    lock, _ = good

    def fail(repository):
        raise installer.InstallError("cannot read HEAD")

    monkeypatch.setattr(audit_upstream, "head_commit", fail)
    result = audit_upstream.audit(lock, False)
    assert result["src"]["error"] == "cannot read HEAD"
    assert "Audit failed" in audit_upstream.markdown(result)


def test_audit_report_neutralizes_upstream_text():
    assert "|" not in audit_upstream.clean("a | b <img> [x](y)`")
    assert "<" not in audit_upstream.clean("<script>")
