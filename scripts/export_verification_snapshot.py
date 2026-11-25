#!/usr/bin/env python3
"""Export an existing commit and optional genuine, credential-free Git context.

Only a new output directory and a current-run temporary directory are written.
No checkout, commit, remote configuration, host metadata copy or provider access.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import unicodedata


class SnapshotError(RuntimeError):
    """A bounded, credential-free export failure."""


def git_environment():
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    env.update({
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ATTR_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "file", "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
        "LC_ALL": "C",
    })
    return env


def _git(executable, repo, *args, input=None, timeout=30):
    try:
        result = subprocess.run(
            # Global attributes have an XDG/HOME default independent of global
            # config. Override only this process; do not store native NUL in
            # metadata that will later be consumed on Linux.
            [executable, "-c", f"core.attributesFile={os.devnull}", "-C", str(repo), *args], input=input,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=git_environment(), timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SnapshotError(f"Git {args[0]} did not complete ({type(exc).__name__})") from None
    if result.returncode:
        # Git stderr may contain local settings, paths or credential-bearing URLs.
        raise SnapshotError(f"Git {args[0]} failed (exit {result.returncode})")
    return result.stdout


def _path_is_within(path, parent):
    return path == parent or parent in path.parents


def _fresh_external_output(output, source):
    if output.exists() or output.is_symlink():
        raise SnapshotError("Output must not exist")
    if _path_is_within(output, source):
        raise SnapshotError("Output must be outside the source repository")
    # Reject other worktrees too, including malformed .git files. Do not follow
    # a parent Git discovery into unrelated host repositories.
    for parent in output.parents:
        if (parent / ".git").exists() or (parent / ".git").is_symlink():
            raise SnapshotError("Output must be outside every Git worktree")
    if not output.parent.is_dir():
        raise SnapshotError("Output parent must already exist")


def _validate_portable_path(name):
    path = PurePosixPath(name)
    forbidden = '<>:"\\|?*'
    devices = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    devices.update(f"{prefix}{digit}" for prefix in ("COM", "LPT") for digit in "123456789¹²³")
    if (
        not name or path.is_absolute() or ".." in path.parts or str(path) != name
        or any(ord(char) < 32 or ord(char) == 127 or char in forbidden for char in name)
        or any(part.endswith((".", " ")) or part.split(".", 1)[0].upper() in devices
               for part in path.parts)
    ):
        raise SnapshotError("Non-portable tree path is unsupported")


def _tree_entries(executable, repo, sha):
    entries = {}
    portable_prefixes = {}
    raw = _git(executable, repo, "ls-tree", "-rz", "--full-tree", sha)
    for item in raw.split(b"\0"):
        if not item:
            continue
        header, raw_path = item.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        try:
            name = raw_path.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            raise SnapshotError("Non-UTF-8 tree paths are unsupported") from None
        _validate_portable_path(name)
        if name in entries:
            raise SnapshotError("Exact duplicate tree path is unsupported")
        if mode not in ("100644", "100755") or kind != "blob":
            raise SnapshotError(f"Unsupported tree mode {mode}; no symlink/submodule export")
        # Compare directory prefixes too: Docs/a + docs/b, or Data + data/a,
        # cannot preserve exact path identity on every supported consumer.
        # This conservative portability guard never renames committed paths.
        parts = PurePosixPath(name).parts
        folded = tuple(unicodedata.normalize("NFC", part).casefold() for part in parts)
        for depth in range(1, len(parts) + 1):
            key = folded[:depth]
            identity = (parts[:depth], depth == len(parts))
            previous = portable_prefixes.get(key)
            if previous is not None and previous != identity:
                raise SnapshotError("Tree paths collide under portable normalization/case comparison")
            portable_prefixes[key] = identity
        entries[name] = {"mode": mode, "git_blob": oid}
    if entries:
        attrs = _git(
            executable, repo, "check-attr", f"--source={sha}", "-z", "--stdin",
            "export-ignore", "export-subst", input=b"\0".join(name.encode() for name in entries) + b"\0",
        ).split(b"\0")
        for position in range(0, len(attrs) - 1, 3):
            if attrs[position + 2] not in (b"unspecified", b"unset"):
                attribute = attrs[position + 1].decode("ascii")
                raise SnapshotError(f"Committed {attribute} is unsupported; refusing transformed/omitted source")
    return entries


def _verify_archive(archive_path, sha, entries):
    seen = set()
    records = []
    with tarfile.open(archive_path, "r:") as archive:
        if archive.pax_headers.get("comment") != sha:
            raise SnapshotError("Archive commit provenance does not match")
        for member in archive:
            _validate_portable_path(member.name.rstrip("/") if member.isdir() else member.name)
            if member.isdir():
                continue
            if not member.isfile() or member.name not in entries or member.name in seen:
                raise SnapshotError("Archive has an unexpected or unsupported entry")
            expected = entries[member.name]
            blob = hashlib.sha1(usedforsecurity=False)
            blob.update(f"blob {member.size}\0".encode("ascii"))
            digest = hashlib.sha256()
            with archive.extractfile(member) as stream:
                while chunk := stream.read(1024 * 1024):
                    blob.update(chunk)
                    digest.update(chunk)
            if blob.hexdigest() != expected["git_blob"]:
                raise SnapshotError("Archive bytes differ from the exact committed Git blob")
            if bool(member.mode & 0o111) != (expected["mode"] == "100755"):
                raise SnapshotError("Archive executable mode differs from the tree")
            seen.add(member.name)
            records.append({"path": member.name, **expected, "size": member.size,
                            "sha256": digest.hexdigest()})
    if seen != entries.keys():
        raise SnapshotError("Archive omitted committed files")
    return sorted(records, key=lambda item: item["path"])


def _sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _metadata_tar(git_dir, destination):
    # Whitelist newly-generated metadata; never copy host .git/config, hooks,
    # remotes, reflogs, FETCH_HEAD, worktrees, credentials or object alternates.
    allowed_files = {"HEAD", "config", "index", "shallow", "refs/heads/snapshot"}
    with tarfile.open(destination, "x:", format=tarfile.PAX_FORMAT) as archive:
        for path in sorted(git_dir.rglob("*")):
            relative = path.relative_to(git_dir).as_posix()
            if path.is_symlink():
                raise SnapshotError("Unexpected symlink in generated Git metadata")
            if not path.is_file():
                continue
            if relative not in allowed_files and not relative.startswith("objects/"):
                raise SnapshotError("Unexpected generated Git metadata file")
            if relative.startswith("objects/info/"):
                raise SnapshotError("Object alternates or auxiliary metadata are unsupported")
            info = archive.gettarinfo(str(path), arcname=f".git/{relative}")
            info.uid = info.gid = info.mtime = 0
            info.uname = info.gname = ""
            info.mode = 0o644
            with path.open("rb") as stream:
                archive.addfile(info, stream)


def export_snapshot(source, commit, output, *, include_git=False):
    """Return a provenance manifest; retain the fresh output even on failure."""
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", commit):
        raise SnapshotError("An explicit 40-character SHA-1 commit is required")
    commit = commit.lower()
    source = Path(source).resolve(strict=True)
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise SnapshotError("Output must not exist")
    output = output.resolve(strict=False)
    _fresh_external_output(output, source)
    executable = shutil.which("git")
    if not executable:
        raise SnapshotError("Real Git is required")
    root = Path(_git(executable, source, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    if source != root:
        raise SnapshotError("Source must be the repository root")
    if _git(executable, source, "cat-file", "-t", commit).strip() != b"commit":
        raise SnapshotError("The explicit SHA must identify an existing commit")
    output.mkdir()  # Exclusive; never overwrite a user directory.
    stage = "prepare"
    try:
        # This task-owned temporary tree is the only tree automatically removed.
        # TemporaryDirectory owns its exact resolved path under output.parent;
        # neither source nor durable output is ever passed to its cleanup.
        with tempfile.TemporaryDirectory(prefix="snapshot-scratch-", dir=output.parent) as temporary:
            scratch = Path(temporary).resolve(strict=True)
            if scratch.parent != output.parent or scratch in (source, output):
                raise SnapshotError("Scratch confinement check failed")
            empty = scratch / "empty-template"
            empty.mkdir()
            repo = scratch / "repository"
            _git(executable, scratch, "init", "--object-format=sha1", "--ref-format=files",
                 f"--template={empty}", "-b", "snapshot", str(repo))
            for key, value in (("core.bare", "false"), ("core.autocrlf", "false"),
                               ("core.eol", "lf"), ("core.filemode", "true"),
                               ("core.ignorecase", "false"), ("core.logAllRefUpdates", "false")):
                _git(executable, repo, "config", "--local", key, value)
            stage = "fetch"
            _git(executable, repo, "-c", "pack.threads=1", "fetch", "--depth=1", "--no-tags",
                 "--no-write-fetch-head", "--no-recurse-submodules", "--no-auto-maintenance",
                 "--no-write-commit-graph", str(source), commit, timeout=120)
            _git(executable, repo, "update-ref", "refs/heads/snapshot", commit, "0" * 40)
            _git(executable, repo, "symbolic-ref", "HEAD", "refs/heads/snapshot")
            _git(executable, repo, "read-tree", commit)
            tree = _git(executable, repo, "rev-parse", "HEAD^{tree}").decode().strip()
            index_tree = _git(executable, repo, "write-tree").decode().strip()
            if _git(executable, repo, "rev-parse", "HEAD").decode().strip() != commit or tree != index_tree:
                raise SnapshotError("Fetched commit/index identity mismatch")
            stage = "archive"
            entries = _tree_entries(executable, repo, commit)
            # Git archives normally apply checkout line endings. Keep the
            # committed bytes in this archive, including Windows entrypoints.
            info = repo / ".git/info"
            info.mkdir(exist_ok=True)
            attributes = info / "attributes"
            with attributes.open("xb") as stream:
                stream.write(b"* -text !eol\n")
            archive_path = scratch / "source.tar"
            try:
                _git(executable, repo, "archive", "--format=tar", f"--output={archive_path}", commit)
            finally:
                attributes.unlink()
            files = _verify_archive(archive_path, commit, entries)
            with archive_path.open("rb") as incoming, (output / "source.tar").open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing)
            manifest = {
                "schema_version": 1, "commit": commit, "tree": tree, "index_tree": index_tree,
                "git_version": _git(executable, repo, "--version").decode().strip(),
                "history_depth": 1, "include_git": include_git,
                "verified_regular_files": len(files), "files": files,
                "logical_source_sha256": hashlib.sha256(
                    json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
                ).hexdigest(),
                "source_sha256": _sha256(output / "source.tar"),
            }
            if include_git:
                stage = "metadata"
                _metadata_tar(repo / ".git", output / "git-metadata.tar")
                manifest["metadata_sha256"] = _sha256(output / "git-metadata.tar")
            with (output / "manifest.json").open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(manifest, stream, sort_keys=True, indent=2)
                stream.write("\n")
            return manifest
    except Exception as exc:
        with (output / "failure.json").open("x", encoding="utf-8", newline="\n") as stream:
            json.dump({"stage": stage, "error_type": type(exc).__name__,
                       "message": str(exc) if isinstance(exc, SnapshotError) else "Export failed"}, stream)
            stream.write("\n")
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--commit", required=True, help="Literal 40-character existing commit SHA")
    parser.add_argument("--output", required=True, type=Path, help="Fresh directory outside every Git worktree")
    parser.add_argument("--include-git", action="store_true", help="Include sanitized genuine depth-one Git metadata")
    args = parser.parse_args(argv)
    try:
        manifest = export_snapshot(args.repo, args.commit, args.output, include_git=args.include_git)
    except (SnapshotError, OSError) as exc:
        parser.exit(1, f"Snapshot export failed: {type(exc).__name__}: {exc}\n")
    print(json.dumps({key: manifest[key] for key in ("commit", "tree", "source_sha256", "include_git")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
