import io
import json
import tarfile

import check_mcp_tools
import install_azure_skills as installer
import pytest

PATHS = {"demo": "skills/demo"}


def archive(*members, links=()):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, content in members:
            info = tarfile.TarInfo(f"repo-abc/{name}")
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
        for name, target in links:
            info = tarfile.TarInfo(f"repo-abc/{name}")
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return buffer.getvalue()


@pytest.fixture
def good():
    data = archive(
        ("LICENSE", b"MIT"),
        ("skills/demo/SKILL.md", b"hello"),
        ("skills/demo/references/a.md", b"a"),
        ("skills/demo-other/SKILL.md", b"not ours"),
    )
    skills, license_text = installer.read_archive(data, PATHS)
    entry = {"path": "skills/demo", "sha256": installer.tree_hash(skills["demo"])}
    lock = {"repository": "o/r", "commit": "a" * 40, "license": "MIT", "skills": {"demo": entry}}
    return lock, skills, license_text


def test_install_check_and_remove(good, tmp_path):
    lock, skills, license_text = good
    assert set(skills["demo"]) == {"SKILL.md", "references/a.md"}
    assert installer.check(lock, tmp_path) == ["demo: not installed"]
    installer.install(lock, skills, license_text, tmp_path)
    installer.install(lock, skills, license_text, tmp_path)
    assert installer.check(lock, tmp_path) == []
    assert (tmp_path / "demo" / installer.LICENSE_NAME).read_bytes() == b"MIT"
    assert [path.name for path in tmp_path.iterdir()] == ["demo"]
    (tmp_path / "demo/SKILL.md").write_text("edited")
    assert installer.check(lock, tmp_path) == ["demo: differs from the lock file"]
    installer.remove(lock, tmp_path)
    assert not (tmp_path / "demo").exists()


@pytest.mark.parametrize("change", [{"SKILL.md": b"evil"}, {"extra.md": b"x"}])
def test_changed_content_is_rejected(good, tmp_path, change):
    lock, skills, license_text = good
    skills["demo"] |= change
    with pytest.raises(installer.InstallError, match="does not match"):
        installer.install(lock, skills, license_text, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_existing_folder_is_not_overwritten(good, tmp_path):
    lock, skills, license_text = good
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo/mine.md").write_text("mine")
    with pytest.raises(installer.InstallError, match="not installed by this script"):
        installer.install(lock, skills, license_text, tmp_path)
    installer.remove(lock, tmp_path)
    assert (tmp_path / "demo/mine.md").read_text() == "mine"


def test_missing_skill_and_license_are_rejected(good, tmp_path):
    lock, skills, _ = good
    with pytest.raises(installer.InstallError, match="LICENSE"):
        installer.install(lock, skills, b"", tmp_path)
    with pytest.raises(installer.InstallError, match="SKILL.md not found"):
        installer.install(lock, {"demo": {}}, b"MIT", tmp_path)


def test_unsafe_archive_entries_are_rejected():
    with pytest.raises(installer.InstallError, match="unsupported"):
        installer.read_archive(archive(links=[("skills/demo/x", "/etc/passwd")]), PATHS)
    with pytest.raises(installer.InstallError, match="unsupported"):
        installer.read_archive(archive(("skills/demo/../../x", b"x")), PATHS)


def test_short_commit_is_rejected():
    with pytest.raises(installer.InstallError, match="40-character"):
        installer.download("o/r", "main")


def tool(name, read_only=True):
    return {"name": name, "annotations": {"readOnlyHint": read_only}}


@pytest.mark.parametrize(
    ("tools", "wanted", "allowed", "expected"),
    [
        ([tool("a")], {"a"}, {"a"}, []),
        ([tool("a"), tool("w", False)], {"a"}, set(), []),
        ([tool("a")], {"a", "b"}, set(), ["b: not exposed by the server"]),
        ([tool("a", False)], {"a"}, set(), ["a: not marked read-only"]),
        ([{"name": "a"}], {"a"}, set(), ["a: not marked read-only"]),
        ([tool("a"), tool("b")], {"a"}, {"a"}, ["b: exposed, not in --tool"]),
        ([tool("a")], set(), {"a", "b"}, ["b: in --tool but missing"]),
    ],
)
def test_tool_problems(tools, wanted, allowed, expected):
    assert check_mcp_tools.find_problems(tools, wanted, allowed) == expected


def test_expand():
    assert check_mcp_tools.expand("${A:-b}/${C}", {"C": "c"}) == "b/c"
    assert check_mcp_tools.expand("${A}", {}) == "example"


def test_agents_use_only_allowed_azure_tools():
    args = check_mcp_tools.find_server("azure")["args"]
    used = check_mcp_tools.agent_tools("azure")
    assert used and used <= check_mcp_tools.allowlist(args)
    assert json.dumps(args).count("--read-only") == 1
