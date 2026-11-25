"""Offline proof of the real Git snapshot exporter, without app imports."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tarfile

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def exporter():
    spec = importlib.util.spec_from_file_location(
        "verification_snapshot_export", ROOT / "scripts/export_verification_snapshot.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(repo, *args, input=None):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file")
    return subprocess.run(
        ["git", "-C", str(repo), *args], input=input, capture_output=True,
        check=True, env=env, timeout=30,
    ).stdout


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "host-repository"
    repo.mkdir()
    empty = tmp_path / "empty-template"
    empty.mkdir()
    git(repo, "init", f"--template={empty}", "-b", "fixture")
    git(repo, "config", "user.name", "Snapshot fixture")
    git(repo, "config", "user.email", "snapshot@example.test")
    git(repo, "config", "core.autocrlf", "true")
    (repo / ".gitattributes").write_bytes(
        b"* text=auto\n*.py text eol=lf\n*.ps1 text eol=crlf\n*.bin -text\nintentional.txt -text\n"
    )
    (repo / ".gitignore").write_bytes(b"docker-compose.override.yml\n")
    (repo / ".gitleaksignore").write_bytes(b"# synthetic fixture\n")
    (repo / "app.py").write_bytes(b"print('fixture')\r\n# host CRLF\r\n")
    (repo / "run.ps1").write_bytes(b"Write-Output 'fixture'\r\n")
    (repo / "intentional.txt").write_bytes(b"intentional\r\nbytes\r\n")
    (repo / "payload.bin").write_bytes(b"\x00\xff\r\n\x80")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "Synthetic fixture")
    sha = git(repo, "rev-parse", "HEAD").decode().strip()
    # Host settings must neither affect the archive nor leak into metadata.
    info = repo / ".git/info"
    info.mkdir(exist_ok=True)
    (info / "attributes").write_text("app.py export-ignore\n", encoding="utf-8")
    git(repo, "config", "remote.private.url",
        "https://fixture-user:fixture-password@example.test/private")
    hooks = tmp_path / "host-hooks"
    hooks.mkdir()
    (hooks / "post-checkout").write_text("host-private-hook", encoding="utf-8")
    git(repo, "config", "core.hooksPath", str(hooks))
    return repo, sha


@pytest.mark.parametrize("include_git", [False, True])
def test_real_snapshot_preserves_blobs_and_optional_real_git_context(
    exporter, repository, tmp_path, include_git,
):
    repo, sha = repository
    output = tmp_path / "export"
    original_files = {path.relative_to(repo).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                      for path in repo.rglob("*") if path.is_file()}
    result = exporter.export_snapshot(repo, sha, output, include_git=include_git)
    assert {path.relative_to(repo).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in repo.rglob("*") if path.is_file()} == original_files
    assert b"\r\n" in (repo / "app.py").read_bytes()
    assert result["commit"] == sha
    assert result["tree"] == git(repo, "rev-parse", "HEAD^{tree}").decode().strip()
    assert result["index_tree"] == result["tree"]
    assert result["verified_regular_files"] == 7
    assert (output / "git-metadata.tar").exists() is include_git
    assert not any(path.name.startswith("snapshot-scratch-") for path in tmp_path.iterdir())
    with tarfile.open(output / "source.tar") as archive:
        assert archive.pax_headers["comment"] == sha
        assert archive.extractfile("app.py").read() == b"print('fixture')\n# host CRLF\n"
        assert archive.extractfile("run.ps1").read() == b"Write-Output 'fixture'\n"
        assert archive.extractfile("intentional.txt").read() == b"intentional\r\nbytes\r\n"
        assert archive.extractfile("payload.bin").read() == b"\x00\xff\r\n\x80"
        source_names = {item.name for item in archive.getmembers() if item.isfile()}
        assert len(source_names) == 7
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest == result
    assert manifest["source_sha256"] == hashlib.sha256((output / "source.tar").read_bytes()).hexdigest()
    assert "fixture-password" not in json.dumps(manifest)
    if not include_git:
        return
    snapshot = tmp_path / "consumer"
    snapshot.mkdir()
    # All archive names are exporter-validated; use the supported safe filter.
    with tarfile.open(output / "source.tar") as archive:
        archive.extractall(snapshot, filter="data")
    with tarfile.open(output / "git-metadata.tar") as archive:
        names = archive.getnames()
        assert all(name == ".git" or name.startswith(".git/") for name in names)
        assert not any(name.startswith((".git/hooks", ".git/logs", ".git/worktrees")) for name in names)
        assert ".git/FETCH_HEAD" not in names
        assert ".git/objects/info/alternates" not in names
        assert ".git/info/attributes" not in names
        archive.extractall(snapshot, filter="data")
    config = (snapshot / ".git/config").read_text(encoding="utf-8")
    assert "remote" not in config and "fixture-password" not in config and "hooksPath" not in config
    assert git(snapshot, "rev-parse", "HEAD").decode().strip() == sha
    assert git(snapshot, "rev-list", "--count", "HEAD").strip() == b"1"
    assert git(snapshot, "write-tree").decode().strip() == result["tree"]
    assert git(snapshot, "ls-files", "--error-unmatch", "--", ".gitleaksignore").strip() == b".gitleaksignore"
    assert git(snapshot, "check-ignore", "--no-index", "--", "docker-compose.override.yml").strip() == b"docker-compose.override.yml"
    git(snapshot, "diff", "--cached", "--exit-code", sha, "--")
    git(snapshot, "diff", "--exit-code", "--")
    # The actual read-only subprocess contract does not refresh/write the index.
    env = exporter.git_environment()
    index = snapshot / ".git/index"
    before = index.read_bytes()
    index.chmod(0o444)
    try:
        result = subprocess.run(
            ["git", "-C", str(snapshot), "diff", "--name-only", "--diff-filter=D", "--",
             "docker-compose.override.yml"], env=env, capture_output=True, timeout=10,
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout == b""
        assert index.read_bytes() == before
    finally:
        index.chmod(0o644)


@pytest.mark.parametrize("sha", ["HEAD", "main", "f" * 39, "f" * 41, "x" * 40])
def test_requires_literal_full_sha_before_creating_output(exporter, tmp_path, sha):
    output = tmp_path / "output"
    with pytest.raises(exporter.SnapshotError, match="40-character"):
        exporter.export_snapshot(tmp_path, sha, output)
    assert not output.exists()


def test_never_overwrites_existing_output(exporter, repository, tmp_path):
    repo, sha = repository
    output = tmp_path / "existing"
    output.mkdir()
    sentinel = output / "precious.txt"
    sentinel.write_text("keep", encoding="utf-8")
    with pytest.raises(exporter.SnapshotError, match="must not exist"):
        exporter.export_snapshot(repo, sha, output)
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_rejects_output_inside_any_worktree(exporter, repository):
    repo, sha = repository
    output = repo / "new-output"
    with pytest.raises(exporter.SnapshotError, match="outside"):
        exporter.export_snapshot(repo, sha, output)
    assert not output.exists()


def test_rejects_existing_output_link_before_resolving(exporter, tmp_path, monkeypatch):
    output = tmp_path / "already-a-link"
    original_is_symlink = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == output or original_is_symlink(path))
    with pytest.raises(exporter.SnapshotError, match="must not exist"):
        exporter.export_snapshot(tmp_path, "f" * 40, output)
    assert not output.exists()


@pytest.mark.parametrize("attributes", ["app.py export-ignore\n", "app.py export-subst\n"])
def test_rejects_committed_export_transformations(exporter, repository, tmp_path, attributes):
    repo, _sha = repository
    # Clear only fixture-owned local attributes so add sees the committed rule.
    (repo / ".git/info/attributes").write_text("", encoding="utf-8")
    (repo / ".gitattributes").write_text(attributes, encoding="utf-8")
    git(repo, "add", ".gitattributes")
    git(repo, "commit", "-m", "Unsupported archive attribute")
    sha = git(repo, "rev-parse", "HEAD").decode().strip()
    with pytest.raises(exporter.SnapshotError, match="export-ignore|export-subst"):
        exporter.export_snapshot(repo, sha, tmp_path / "rejected")
    assert (tmp_path / "rejected/failure.json").is_file()


@pytest.mark.parametrize("mode", ["120000", "160000"])
def test_rejects_symlinks_and_submodules(exporter, repository, tmp_path, mode):
    repo, sha = repository
    oid = sha if mode == "160000" else git(repo, "hash-object", "-w", "--stdin", input=b"app.py").decode().strip()
    git(repo, "update-index", "--add", "--cacheinfo", f"{mode},{oid},unsupported")
    git(repo, "commit", "-m", "Unsupported tree entry")
    sha = git(repo, "rev-parse", "HEAD").decode().strip()
    with pytest.raises(exporter.SnapshotError, match="Unsupported tree mode"):
        exporter.export_snapshot(repo, sha, tmp_path / "rejected")


def test_environment_removes_git_injection(exporter, monkeypatch):
    monkeypatch.setenv("GIT_DIR", "private")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "credential.helper")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "private-helper")
    env = exporter.git_environment()
    assert "GIT_DIR" not in env and "GIT_CONFIG_COUNT" not in env
    assert "GIT_CONFIG_VALUE_0" not in env
    assert env["GIT_CONFIG_GLOBAL"] == os.devnull
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_ALLOW_PROTOCOL"] == "file"
    assert env["GIT_OPTIONAL_LOCKS"] == "0"


def test_default_global_attributes_cannot_poison_exact_export(
    exporter, repository, tmp_path, monkeypatch,
):
    repo, sha = repository
    xdg = tmp_path / "synthetic-xdg"
    attributes = xdg / "git/attributes"
    attributes.parent.mkdir(parents=True)
    attributes.write_text("app.py export-ignore\n", encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    output = tmp_path / "global-attributes-export"
    manifest = exporter.export_snapshot(repo, sha, output, include_git=True)
    assert manifest["verified_regular_files"] == 7
    with tarfile.open(output / "source.tar") as archive:
        assert archive.extractfile("app.py").read() == git(repo, "show", f"{sha}:app.py")
    with tarfile.open(output / "git-metadata.tar") as archive:
        config = archive.extractfile(".git/config").read()
        assert b"attributesfile" not in config.lower()
        assert str(xdg).encode() not in config
    assert attributes.read_text(encoding="utf-8") == "app.py export-ignore\n"


@pytest.mark.parametrize("name", [
    "C:drive", "file:stream", "bad\nname", "bad\tname", "bad\x7fname",
    "CON", "dir/prn.txt", "Aux.anything", "nul", "COM1.md", "lpt9.txt",
    "COM¹.txt", "LPT²", "CONIN$", "CONOUT$", "trailing.", "trailing ",
    "dir./file", "dir /file", "bad<name", 'bad"name', "bad|name", "bad?name",
    "bad*name", "dir\\name", "../escape", "/absolute", "dir//file",
])
def test_tree_rejects_nonportable_windows_paths(exporter, monkeypatch, tmp_path, name):
    raw = b"100644 blob " + b"a" * 40 + b"\t" + name.encode("utf-8") + b"\0"
    monkeypatch.setattr(exporter, "_git", lambda *_args, **_kwargs: raw)
    with pytest.raises(exporter.SnapshotError, match="Non-portable"):
        exporter._tree_entries("git", tmp_path, "b" * 40)


def test_path_guard_rejects_nul(exporter):
    with pytest.raises(exporter.SnapshotError, match="Non-portable"):
        exporter._validate_portable_path("bad\0name")


@pytest.mark.parametrize("name", ["ordinary.txt", "dir/café.py", "COM10.txt", "nul-prefix.txt"])
def test_portable_unicode_and_nondevice_names_remain_allowed(exporter, name):
    exporter._validate_portable_path(name)


@pytest.mark.parametrize("names", [
    ["README.md", "readme.md"],
    ["Docs/first.txt", "docs/second.txt"],
    ["Data", "data/child.txt"],
    ["caf\u00e9.txt", "cafe\u0301.txt"],
    ["Stra\u00dfe.txt", "STRASSE.txt"],
    ["same.txt", "same.txt"],
])
@pytest.mark.parametrize("reverse", [False, True])
def test_tree_rejects_portable_path_collisions(exporter, monkeypatch, tmp_path, names, reverse):
    ordered = list(reversed(names)) if reverse else names
    raw = b"".join(b"100644 blob " + b"a" * 40 + b"\t" + name.encode() + b"\0"
                   for name in ordered)
    monkeypatch.setattr(exporter, "_git", lambda _exe, _repo, command, *_args, **_kwargs:
                        raw if command == "ls-tree" else b"")
    with pytest.raises(exporter.SnapshotError, match="collid|duplicate"):
        exporter._tree_entries("git", tmp_path, "b" * 40)


def test_collision_guard_keeps_distinct_unicode_and_shared_directories(exporter, monkeypatch, tmp_path):
    names = ["docs/caf\u00e9.txt", "docs/notes.txt", "other/CAF\u00c9.txt", "COM10.txt"]
    raw = b"".join(b"100644 blob " + b"a" * 40 + b"\t" + name.encode() + b"\0"
                   for name in names)
    monkeypatch.setattr(exporter, "_git", lambda _exe, _repo, command, *_args, **_kwargs:
                        raw if command == "ls-tree" else b"")
    assert list(exporter._tree_entries("git", tmp_path, "b" * 40)) == names


@pytest.mark.parametrize("names", [
    ["README.md", "readme.md"], ["caf\u00e9.txt", "cafe\u0301.txt"],
])
def test_real_git_export_rejects_colliding_names_without_checkout(exporter, repository, tmp_path, names):
    repo, sha = repository
    oid = git(repo, "rev-parse", f"{sha}:app.py").strip()
    # Build genuine case-sensitive Git objects without creating colliding files
    # on the host's case-insensitive filesystem or editing the source checkout.
    payload = b"".join(b"100644 blob " + oid + b"\t" + name.encode() + b"\0" for name in names)
    tree = git(repo, "mktree", "-z", input=payload).decode().strip()
    commit = git(repo, "commit-tree", tree, "-m", "Colliding fixture tree").decode().strip()
    git(repo, "update-ref", "refs/heads/collision-fixture", commit)
    output = tmp_path / "collision-export"
    with pytest.raises(exporter.SnapshotError, match="collid"):
        exporter.export_snapshot(repo, commit, output, include_git=True)
    failure = json.loads((output / "failure.json").read_text())
    assert failure["stage"] == "archive"
    assert failure["error_type"] == "SnapshotError"
    assert not (output / "source.tar").exists()
    assert not (output / "manifest.json").exists()
    assert git(repo, "rev-parse", "HEAD").decode().strip() == sha
    assert not (repo / names[0]).exists() and not (repo / names[1]).exists()
