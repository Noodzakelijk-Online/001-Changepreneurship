#!/usr/bin/env python3
"""Pure Python 3 stdlib monthly stable-only version updater across ecosystems."""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

USER_AGENT = "repo-updater-kit/1.0 (+https://github.com)"

# Strict prerelease detector: rejects -alpha, -beta, -rc, -dev, -canary,
# -nightly, -next, -preview, -snapshot, -M1, -SNAPSHOT, and PEP-440 aN/bN/rcN/.devN
# while allowing Docker OS/flavor suffixes like -alpine, -slim, -bookworm, -LTS.
PRERELEASE_RE = re.compile(
    r"(?i)"
    r"(?:"
    r"(?:^|[._-])(?:alpha|beta|rc|dev|canary|nightly|next|preview|snapshot)(?:$|[._\-\d])"
    r"|(?<=\d)(?:a|b|rc)\d+(?:$|[._\-])"
    r"|\.dev\d+(?:$|[._\-])"
    r"|-M\d+(?:$|[._\-])"
    r")"
)
STRICT_SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")

IGNORED_DIR_NAMES = frozenset({
    "legacy",
    "node_modules",
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "target",
    ".test_tmp",
})


def should_ignore_path(path: Path, repo_root: Path) -> bool:
    """Return True if path resides inside an ignored directory."""
    try:
        rel = path.resolve().relative_to(repo_root.resolve())
    except ValueError:
        rel = path
    parts = rel.parts
    for part in parts[:-1]:
        if part in IGNORED_DIR_NAMES:
            return True
    if len(parts) >= 2 and parts[0] == "legacy-source" and parts[1] == "original":
        return True
    return False


def is_stable_version(version: str) -> bool:
    """Return True iff version contains digits and has no prerelease markers."""
    if not version or not isinstance(version, str):
        return False
    v = version.strip()
    if not re.search(r"\d", v):
        return False
    return PRERELEASE_RE.search(v) is None


def parse_version_tuple(version: str) -> tuple[int, ...] | None:
    """Parse numeric dot-separated version parts (stripping leading 'v' or 'go')."""
    v = version.strip()
    if v.startswith("go") and len(v) > 2 and v[2].isdigit():
        v = v[2:]
    v = v.lstrip("v")
    m = re.match(r"^(\d+(?:\.\d+)*)$", v)
    if not m:
        return None
    return tuple(int(x) for x in m.group(1).split("."))


def parse_pep440_tuple(version: str) -> tuple[int, tuple[int, ...], int] | None:
    """Parse a stable PEP-440 version into (epoch, release_tuple, post_num)."""
    if not is_stable_version(version):
        return None
    m = re.fullmatch(r"(?:(\d+)!)?(\d+(?:\.\d+)*)(?:\.post(\d+))?", version.strip())
    if not m:
        return None
    epoch = int(m.group(1) or 0)
    release = tuple(int(x) for x in m.group(2).split("."))
    post = int(m.group(3) or 0)
    return (epoch, release, post)


def compare_versions(a: str, b: str) -> int | None:
    """Compare two numeric versions: -1 if a < b, 0 if a == b, 1 if a > b."""
    ta = parse_version_tuple(a)
    tb = parse_version_tuple(b)
    if ta is None or tb is None:
        return None
    max_len = max(len(ta), len(tb))
    pa = ta + (0,) * (max_len - len(ta))
    pb = tb + (0,) * (max_len - len(tb))
    if pa < pb:
        return -1
    if pa > pb:
        return 1
    return 0


def get_github_token() -> str:
    """Resolve GitHub token from env or `gh auth token`."""
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    gh_bin = shutil.which("gh")
    if gh_bin:
        try:
            res = subprocess.run(
                [gh_bin, "auth", "token"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except OSError:
            pass
    return ""


@dataclasses.dataclass
class VersionPolicy:
    """Optional per-repo version caps and package exclusions (.github/version-policy.json)."""

    max_versions: dict[str, str] = dataclasses.field(default_factory=dict)
    skip_packages: set[str] = dataclasses.field(default_factory=set)

    @classmethod
    def load(cls, repo_root: Path) -> "VersionPolicy":
        policy_path = repo_root / ".github" / "version-policy.json"
        if not policy_path.is_file():
            return cls()
        data = json.loads(policy_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(".github/version-policy.json must be a JSON object")
        max_versions: dict[str, str] = {}
        for eco in ("python", "node", "go", "rust", "gradle", "kotlin", "java"):
            val = data.get(f"max_{eco}")
            if isinstance(val, str) and val.strip():
                max_versions[eco] = val.strip()
        skip_raw = data.get("skip_packages") or []
        skip_packages: set[str] = set()
        if isinstance(skip_raw, list):
            for item in skip_raw:
                if isinstance(item, str) and item.strip():
                    s = item.strip().lower()
                    skip_packages.add(s)
                    skip_packages.add(re.sub(r"[-_.]+", "-", s))
        return cls(max_versions=max_versions, skip_packages=skip_packages)

    def should_skip(self, name: str) -> bool:
        low = name.strip().lower()
        norm = re.sub(r"[-_.]+", "-", low)
        return low in self.skip_packages or norm in self.skip_packages

    def cap_version(self, ecosystem: str, latest: str) -> str:
        cap = self.max_versions.get(ecosystem)
        if not cap:
            return latest
        cmp = compare_versions(latest, cap)
        if cmp is not None and cmp > 0:
            return cap
        return latest


@dataclasses.dataclass
class ChangeRecord:
    ecosystem: str
    file: str
    target: str
    current: str
    latest: str
    applied: bool
    note: str = ""


class RegistryClient:
    """HTTP client using Python stdlib urllib with per-run memoization."""

    def __init__(self, timeout: float = 15.0) -> None:
        self.timeout = timeout
        self._cache: dict[str, Any] = {}
        self._gh_token = get_github_token()

    def _get_raw(self, url: str, headers: dict[str, str] | None = None) -> bytes:
        hdrs = {"User-Agent": USER_AGENT}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read()

    def get_json(self, url: str, github_api: bool = False) -> Any:
        key = f"json:{github_api}:{url}"
        if key in self._cache:
            return self._cache[key]
        headers = {"Accept": "application/json"}
        if github_api:
            headers["Accept"] = "application/vnd.github+json"
            if self._gh_token:
                headers["Authorization"] = f"Bearer {self._gh_token}"
        data = json.loads(self._get_raw(url, headers).decode("utf-8"))
        self._cache[key] = data
        return data

    def get_text(self, url: str) -> str:
        key = f"text:{url}"
        if key in self._cache:
            return self._cache[key]
        text = self._get_raw(url).decode("utf-8")
        self._cache[key] = text
        return text

    # --- Ecosystem lookups ---

    def latest_node(self) -> str:
        items = self.get_json("https://nodejs.org/dist/index.json")
        for item in items:
            ver = item.get("version", "")
            if STRICT_SEMVER_RE.match(ver) and is_stable_version(ver):
                return ver.lstrip("v")
        raise RuntimeError("No stable Node.js release found")

    def latest_python(self, max_version: str | None = None) -> str:
        items = self.get_json("https://endoflife.date/api/python.json")
        cap_tuple = parse_version_tuple(max_version) if max_version else None
        best: tuple[tuple[int, ...], str] | None = None
        for item in items:
            latest = str(item.get("latest", ""))
            if STRICT_SEMVER_RE.match(latest) and is_stable_version(latest):
                vt = parse_version_tuple(latest)
                if not vt:
                    continue
                if cap_tuple is not None:
                    if len(cap_tuple) == 2 and vt[:2] > cap_tuple:
                        continue
                    if len(cap_tuple) >= 3 and vt > cap_tuple:
                        continue
                if best is None or vt > best[0]:
                    best = (vt, latest)
        if best is None:
            if max_version and parse_version_tuple(max_version):
                return max_version
            raise RuntimeError("No stable Python release found")
        return best[1]

    def latest_go(self) -> str:
        items = self.get_json("https://go.dev/dl/?mode=json")
        best: tuple[tuple[int, ...], str] | None = None
        for item in items:
            if item.get("stable") is not True:
                continue
            ver = str(item.get("version", "")).removeprefix("go")
            if STRICT_SEMVER_RE.match(ver) and is_stable_version(ver):
                vt = parse_version_tuple(ver)
                if vt and (best is None or vt > best[0]):
                    best = (vt, ver)
        if best is None:
            raise RuntimeError("No stable Go release found")
        return best[1]

    def latest_rust(self) -> str:
        toml_text = self.get_text("https://static.rust-lang.org/dist/channel-rust-stable.toml")
        m = re.search(r'(?ms)^\[pkg\.rust\]\s+version\s*=\s*"([^"]+)"', toml_text)
        if not m:
            raise RuntimeError("Could not parse stable Rust version")
        ver = m.group(1).split()[0]
        if not (STRICT_SEMVER_RE.match(ver) and is_stable_version(ver)):
            raise RuntimeError(f"Non-stable Rust version returned: {ver}")
        return ver

    def latest_java_major(self, lts_only: bool = True) -> str:
        avail = self.get_json("https://api.adoptium.net/v3/info/available_releases")
        if lts_only:
            return str(avail["most_recent_lts"])
        return str(avail["most_recent_feature_release"])

    def latest_kotlin(self) -> str:
        rels = self.get_json(
            "https://api.github.com/repos/JetBrains/kotlin/releases?per_page=15",
            github_api=True,
        )
        for rel in rels:
            if rel.get("draft") or rel.get("prerelease"):
                continue
            tag = str(rel.get("tag_name", ""))
            if STRICT_SEMVER_RE.match(tag) and is_stable_version(tag):
                return tag.lstrip("v")
        raise RuntimeError("No stable Kotlin release found")

    def latest_gradle(self) -> str:
        data = self.get_json("https://services.gradle.org/versions/current")
        ver = str(data.get("version", ""))
        if not (STRICT_SEMVER_RE.match(ver) and is_stable_version(ver)):
            raise RuntimeError(f"Non-stable Gradle version returned: {ver}")
        return ver

    def latest_npm_package(self, package: str) -> str | None:
        encoded = urllib.parse.quote(package, safe="@/")
        data = self.get_json(f"https://registry.npmjs.org/{encoded}")
        dist_tags = data.get("dist-tags") or {}
        latest = str(dist_tags.get("latest", ""))
        if re.fullmatch(r"\d+\.\d+\.\d+", latest) and is_stable_version(latest):
            return latest
        # Fallback: scan versions if dist-tags.latest was a prerelease
        versions = data.get("versions") or {}
        best: tuple[tuple[int, ...], str] | None = None
        for ver in versions:
            if re.fullmatch(r"\d+\.\d+\.\d+", ver) and is_stable_version(ver):
                vt = parse_version_tuple(ver)
                if vt and (best is None or vt > best[0]):
                    best = (vt, ver)
        return best[1] if best else None

    def latest_pypi_package(self, package: str) -> str | None:
        norm = re.sub(r"[-_.]+", "-", package).lower()
        data = self.get_json(f"https://pypi.org/pypi/{urllib.parse.quote(norm)}/json")
        info_ver = str((data.get("info") or {}).get("version", ""))
        releases = data.get("releases") or {}
        best: tuple[tuple[int, tuple[int, ...], int], str] | None = None
        for ver, files in releases.items():
            parsed = parse_pep440_tuple(ver)
            if parsed is None:
                continue
            if isinstance(files, list) and files and all(f.get("yanked") for f in files):
                continue
            if best is None or parsed > best[0]:
                best = (parsed, ver)
        if best is not None:
            return best[1]
        if parse_pep440_tuple(info_ver) is not None:
            return info_ver
        return None

    def latest_crate(self, crate: str) -> str | None:
        data = self.get_json(
            f"https://crates.io/api/v1/crates/{urllib.parse.quote(crate)}"
        )
        versions = data.get("versions") or []
        best: tuple[tuple[int, ...], str] | None = None
        for v in versions:
            if v.get("yanked"):
                continue
            num = str(v.get("num", ""))
            if re.fullmatch(r"\d+\.\d+\.\d+", num) and is_stable_version(num):
                vt = parse_version_tuple(num)
                if vt and (best is None or vt > best[0]):
                    best = (vt, num)
        if best:
            return best[1]
        max_stable = str((data.get("crate") or {}).get("max_stable_version", ""))
        if re.fullmatch(r"\d+\.\d+\.\d+", max_stable) and is_stable_version(max_stable):
            return max_stable
        return None

    def latest_maven_artifact(self, group: str, artifact: str) -> str | None:
        group_path = group.replace(".", "/")
        url = f"https://repo1.maven.org/maven2/{group_path}/{artifact}/maven-metadata.xml"
        xml_text = self.get_text(url)
        root = ET.fromstring(xml_text)
        best: tuple[tuple[int, ...], str] | None = None
        for elem in root.findall("./versioning/versions/version"):
            ver = (elem.text or "").strip()
            if STRICT_SEMVER_RE.match(ver) and is_stable_version(ver):
                vt = parse_version_tuple(ver)
                if vt and (best is None or vt > best[0]):
                    best = (vt, ver)
        return best[1] if best else None

    def latest_github_action(self, owner_repo: str) -> tuple[str, str] | None:
        """Return (tag_name, 40-char_commit_sha) for highest-SemVer stable release."""
        rels = list(
            self.get_json(
                f"https://api.github.com/repos/{owner_repo}/releases?per_page=30",
                github_api=True,
            )
            or []
        )
        try:
            latest_rel = self.get_json(
                f"https://api.github.com/repos/{owner_repo}/releases/latest",
                github_api=True,
            )
            if isinstance(latest_rel, dict) and latest_rel.get("tag_name"):
                rels.append(latest_rel)
        except Exception:
            pass

        best: tuple[tuple[int, ...], str] | None = None
        for rel in rels:
            if not isinstance(rel, dict):
                continue
            if rel.get("draft") or rel.get("prerelease"):
                continue
            tag = str(rel.get("tag_name", ""))
            if not is_stable_version(tag):
                continue
            vt = parse_version_tuple(tag)
            if vt is None:
                m = re.search(r"v?(\d+(?:\.\d+)*)", tag)
                vt = parse_version_tuple(m.group(1)) if m else None
            if vt is None:
                continue
            if best is None or vt > best[0]:
                best = (vt, tag)

        if not best:
            return None
        chosen_tag = best[1]
        encoded_tag = urllib.parse.quote(chosen_tag, safe="")
        ref = self.get_json(
            f"https://api.github.com/repos/{owner_repo}/git/ref/tags/{encoded_tag}",
            github_api=True,
        )
        obj = ref["object"]
        obj_type = obj["type"]
        sha = obj["sha"]
        # Dereference annotated tag objects to underlying commit SHA
        hops = 0
        while obj_type == "tag" and hops < 5:
            tag_obj = self.get_json(
                f"https://api.github.com/repos/{owner_repo}/git/tags/{sha}",
                github_api=True,
            )
            obj_type = tag_obj["object"]["type"]
            sha = tag_obj["object"]["sha"]
            hops += 1
        if obj_type != "commit" or not SHA40_RE.fullmatch(sha):
            return None
        return (chosen_tag, sha)

    def latest_docker_tag(
        self, image: str, current_tag: str, max_version: str | None = None
    ) -> tuple[str, str | None] | None:
        """Resolve latest stable tag (preserving flavor suffix) and optional sha256 digest."""
        repo = image if "/" in image else f"library/{image}"
        if repo.count("/") > 1:
            # Non-DockerHub registry (e.g. ghcr.io/...); skip safely
            return None
        m = re.match(r"^(\d+(?:\.\d+)*)(-[A-Za-z0-9._-]+)?$", current_tag)
        if not m:
            return None
        cur_ver = m.group(1)
        suffix = m.group(2) or ""
        cur_parts = len(cur_ver.split("."))
        cap_tuple = parse_version_tuple(max_version) if max_version else None

        url = (
            f"https://hub.docker.com/v2/repositories/{repo}/tags"
            f"?page_size=100"
        )
        if suffix:
            url += f"&name={urllib.parse.quote(suffix.lstrip('-'))}"
        data = self.get_json(url)
        results = data.get("results") or []

        best: tuple[tuple[int, ...], str, str | None] | None = None
        for entry in results:
            name = str(entry.get("name", ""))
            if not is_stable_version(name):
                continue
            tm = re.match(r"^(\d+(?:\.\d+)*)(-[A-Za-z0-9._-]+)?$", name)
            if not tm:
                continue
            cand_ver, cand_suffix = tm.group(1), (tm.group(2) or "")
            if cand_suffix != suffix:
                continue
            if len(cand_ver.split(".")) != cur_parts:
                continue
            vt = parse_version_tuple(cand_ver)
            if vt is None:
                continue
            if cap_tuple is not None and vt > cap_tuple:
                continue
            digest = entry.get("digest")
            if not digest:
                imgs = entry.get("images") or []
                for img in imgs:
                    if img.get("digest"):
                        digest = img["digest"]
                        break
            if best is None or vt > best[0]:
                best = (vt, name, digest)
        if best is None:
            return None
        return (best[1], best[2])


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8", newline="\n")


def _detect_json_indent(raw: str) -> int:
    for line in raw.splitlines():
        m = re.match(r"^(\s+)\S", line)
        if m:
            return len(m.group(1))
    return 2


def _parse_npm_spec(spec: str) -> tuple[str, str] | None:
    s = spec.strip()
    if any(
        s.startswith(p)
        for p in ("workspace:", "file:", "link:", "git+", "http://", "https://", "npm:", "jsr:")
    ):
        return None
    if s in ("*", "latest", ""):
        return None
    m = re.fullmatch(r"(\^|~|>=|=)?\s*v?(\d+\.\d+\.\d+)", s)
    if not m:
        return None
    return (m.group(1) or "", m.group(2))


def _upgrade_npm_spec(spec: str, latest: str) -> str | None:
    parsed = _parse_npm_spec(spec)
    if parsed is None:
        return None
    prefix, current = parsed
    cmp = compare_versions(current, latest)
    if cmp is not None and cmp < 0:
        return f"{prefix}{latest}"
    return None


def update_node(
    repo_root: Path,
    client: RegistryClient,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
    commands_run: list[str],
    policy: VersionPolicy | None = None,
) -> None:
    pol = policy or VersionPolicy()
    node_latest: str | None = None

    def get_node() -> str:
        nonlocal node_latest
        if node_latest is None:
            node_latest = pol.cap_version("node", client.latest_node())
        return node_latest

    # .nvmrc and .node-version
    for fname in (".nvmrc", ".node-version"):
        for p in sorted(repo_root.rglob(fname)):
            if should_ignore_path(p, repo_root):
                continue
            raw = _read_text(p)
            cur = raw.strip()
            if not cur or cur.lower().startswith("lts/"):
                continue
            if not re.fullmatch(r"v?\d+(?:\.\d+){0,2}", cur):
                continue
            try:
                latest = get_node()
            except Exception as exc:
                errors.append(f"node lookup failed for {p}: {exc}")
                continue
            cmp = compare_versions(cur, latest)
            if cmp is not None and cmp < 0:
                new_val = f"v{latest}" if cur.startswith("v") else latest
                if apply:
                    _write_text(p, new_val + "\n")
                changes.append(
                    ChangeRecord(
                        "node",
                        str(p.relative_to(repo_root).as_posix()),
                        fname,
                        cur,
                        new_val,
                        apply,
                    )
                )

    # package.json
    pkg_updated_dirs: list[Path] = []
    for p in sorted(repo_root.rglob("package.json")):
        if should_ignore_path(p, repo_root):
            continue
        raw = _read_text(p)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {p}: {exc}")
            continue
        if not isinstance(data, dict):
            continue
        rel = str(p.relative_to(repo_root).as_posix())
        modified = False

        # engines.node
        engines = data.get("engines")
        if isinstance(engines, dict) and isinstance(engines.get("node"), str):
            eng_spec = engines["node"].strip()
            m_eng = re.fullmatch(r"(>=|\^|~|=)?\s*v?(\d+(?:\.\d+){0,2})", eng_spec)
            if m_eng:
                try:
                    latest = get_node()
                    cmp = compare_versions(m_eng.group(2), latest)
                    if cmp is not None and cmp < 0:
                        prefix = m_eng.group(1) or ""
                        new_eng = f"{prefix}{latest}"
                        engines["node"] = new_eng
                        modified = True
                        changes.append(
                            ChangeRecord("node", rel, "engines.node", eng_spec, new_eng, apply)
                        )
                except Exception as exc:
                    errors.append(f"node lookup failed for {rel}: {exc}")

        # packageManager
        pm = data.get("packageManager")
        if isinstance(pm, str):
            m_pm = re.match(r"^(pnpm|npm)@(\d+\.\d+\.\d+)(?:\+.+)?$", pm.strip())
            if m_pm and not pol.should_skip(m_pm.group(1)):
                tool_name, cur_ver = m_pm.group(1), m_pm.group(2)
                try:
                    latest_tool = client.latest_npm_package(tool_name)
                    if latest_tool:
                        cmp = compare_versions(cur_ver, latest_tool)
                        if cmp is not None and cmp < 0:
                            new_pm = f"{tool_name}@{latest_tool}"
                            data["packageManager"] = new_pm
                            modified = True
                            changes.append(
                                ChangeRecord("node", rel, "packageManager", pm, new_pm, apply)
                            )
                except Exception as exc:
                    errors.append(f"npm lookup failed for {tool_name}: {exc}")

        # dependencies / devDependencies / optionalDependencies
        deps_changed = False
        for section in ("dependencies", "devDependencies", "optionalDependencies"):
            sec_obj = data.get(section)
            if not isinstance(sec_obj, dict):
                continue
            for dep_name, cur_spec in list(sec_obj.items()):
                if (
                    not isinstance(cur_spec, str)
                    or pol.should_skip(dep_name)
                    or _parse_npm_spec(cur_spec) is None
                ):
                    continue
                try:
                    latest_dep = client.latest_npm_package(dep_name)
                except Exception as exc:
                    errors.append(f"npm lookup failed for {dep_name}: {exc}")
                    continue
                if not latest_dep:
                    continue
                new_spec = _upgrade_npm_spec(cur_spec, latest_dep)
                if new_spec:
                    sec_obj[dep_name] = new_spec
                    modified = True
                    deps_changed = True
                    changes.append(
                        ChangeRecord(
                            "node", rel, f"{section}.{dep_name}", cur_spec, new_spec, apply
                        )
                    )

        if modified and apply:
            indent = _detect_json_indent(raw)
            _write_text(p, json.dumps(data, indent=indent, ensure_ascii=False) + "\n")
            if deps_changed:
                pkg_updated_dirs.append(p.parent)

    if apply:
        for pkg_dir in pkg_updated_dirs:
            if (pkg_dir / "pnpm-lock.yaml").exists():
                pnpm_bin = shutil.which("pnpm")
                if pnpm_bin:
                    res = subprocess.run(
                        [pnpm_bin, "install", "--no-frozen-lockfile"],
                        cwd=str(pkg_dir),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    commands_run.append(f"pnpm install --no-frozen-lockfile (rc={res.returncode})")
                    if res.returncode != 0:
                        errors.append(f"pnpm lockfile regen failed in {pkg_dir}: {res.stderr.strip()}")
                else:
                    commands_run.append("skipped: pnpm not installed")
            elif (pkg_dir / "package-lock.json").exists():
                npm_bin = shutil.which("npm")
                if npm_bin:
                    res = subprocess.run(
                        [npm_bin, "install", "--package-lock-only"],
                        cwd=str(pkg_dir),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    commands_run.append(f"npm install --package-lock-only (rc={res.returncode})")
                    if res.returncode != 0:
                        errors.append(f"npm lockfile regen failed in {pkg_dir}: {res.stderr.strip()}")
                else:
                    commands_run.append("skipped: npm not installed")


_PY_REQ_RE = re.compile(
    r"^(\s*)([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]+\])?\s*"
    r"(==|>=|~=)\s*([A-Za-z0-9.*!+_-]+)"
    r"(\s*(?:;[^#]*)?)(\s*(?:#.*)?)$"
)


def _upgrade_python_req_spec(
    pkg: str,
    extras: str,
    op: str,
    cur_ver: str,
    markers: str,
    client: RegistryClient,
) -> tuple[str, str] | None:
    cur_parsed = parse_pep440_tuple(cur_ver)
    if cur_parsed is None:
        return None
    latest = client.latest_pypi_package(pkg)
    if not latest:
        return None
    lat_parsed = parse_pep440_tuple(latest)
    if lat_parsed is None or lat_parsed <= cur_parsed:
        return None
    new_req = f"{pkg}{extras}{op}{latest}{markers}"
    return (new_req, latest)


def update_python(
    repo_root: Path,
    client: RegistryClient,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
    commands_run: list[str],
    policy: VersionPolicy | None = None,
) -> None:
    pol = policy or VersionPolicy()
    py_latest: str | None = None

    def get_py() -> str:
        nonlocal py_latest
        if py_latest is None:
            max_py = pol.max_versions.get("python")
            py_latest = pol.cap_version("python", client.latest_python(max_version=max_py))
        return py_latest

    # .python-version
    for p in sorted(repo_root.rglob(".python-version")):
        if should_ignore_path(p, repo_root):
            continue
        cur = _read_text(p).strip()
        if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", cur):
            continue
        try:
            latest = get_py()
        except Exception as exc:
            errors.append(f"python lookup failed for {p}: {exc}")
            continue
        cmp = compare_versions(cur, latest)
        if cmp is not None and cmp < 0:
            if apply:
                _write_text(p, latest + "\n")
            changes.append(
                ChangeRecord(
                    "python",
                    str(p.relative_to(repo_root).as_posix()),
                    ".python-version",
                    cur,
                    latest,
                    apply,
                )
            )

    # requirements*.txt
    for p in sorted(repo_root.rglob("requirements*.txt")):
        if should_ignore_path(p, repo_root):
            continue
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        lines = raw.splitlines(keepends=True)
        new_lines: list[str] = []
        file_modified = False
        for line in lines:
            stripped = line.rstrip("\r\n")
            eol = line[len(stripped):]
            if not stripped.strip() or stripped.lstrip().startswith(("#", "-r", "-c", "-e", "--")):
                new_lines.append(line)
                continue
            m = _PY_REQ_RE.match(stripped)
            if not m:
                new_lines.append(line)
                continue
            indent, pkg, extras, op, cur_ver, markers, comment = m.groups()
            if pol.should_skip(pkg):
                new_lines.append(line)
                continue
            extras = extras or ""
            markers = markers or ""
            comment = comment or ""
            try:
                res = _upgrade_python_req_spec(pkg, extras, op, cur_ver, markers, client)
            except Exception as exc:
                errors.append(f"PyPI lookup failed for {pkg} in {rel}: {exc}")
                new_lines.append(line)
                continue
            if res is None:
                new_lines.append(line)
                continue
            new_req, latest = res
            new_lines.append(f"{indent}{new_req}{comment}{eol}")
            file_modified = True
            changes.append(
                ChangeRecord("python", rel, f"{pkg}{extras}", f"{op}{cur_ver}", f"{op}{latest}", apply)
            )
        if file_modified and apply:
            _write_text(p, "".join(new_lines))

    # pyproject.toml (line-preserving replacement of quoted PEP 508 strings)
    py_deps_changed = False
    quoted_req_re = re.compile(r'^(\s*)(["\'])([^"\']+)(["\'])(,?\s*(?:#.*)?)$')
    for p in sorted(repo_root.rglob("pyproject.toml")):
        if should_ignore_path(p, repo_root):
            continue
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        dep_strings: set[str] = set()
        if tomllib is not None:
            try:
                parsed = tomllib.loads(raw)
                proj = parsed.get("project") or {}
                for item in proj.get("dependencies") or []:
                    if isinstance(item, str):
                        dep_strings.add(item)
                for grp in (proj.get("optional-dependencies") or {}).values():
                    for item in grp or []:
                        if isinstance(item, str):
                            dep_strings.add(item)
                for grp in (parsed.get("dependency-groups") or {}).values():
                    for item in grp or []:
                        if isinstance(item, str):
                            dep_strings.add(item)
            except Exception as exc:
                errors.append(f"Invalid TOML in {rel}: {exc}")
                continue
        lines = raw.splitlines(keepends=True)
        new_lines = []
        file_modified = False
        for line in lines:
            stripped = line.rstrip("\r\n")
            eol = line[len(stripped):]
            mq = quoted_req_re.match(stripped)
            if not mq:
                new_lines.append(line)
                continue
            indent, q1, inner, q2, tail = mq.groups()
            if dep_strings and inner not in dep_strings:
                new_lines.append(line)
                continue
            mr = _PY_REQ_RE.match(inner.strip())
            if not mr:
                new_lines.append(line)
                continue
            _, pkg, extras, op, cur_ver, markers, _ = mr.groups()
            if pol.should_skip(pkg):
                new_lines.append(line)
                continue
            extras = extras or ""
            markers = markers or ""
            try:
                res = _upgrade_python_req_spec(pkg, extras, op, cur_ver, markers, client)
            except Exception as exc:
                errors.append(f"PyPI lookup failed for {pkg} in {rel}: {exc}")
                new_lines.append(line)
                continue
            if res is None:
                new_lines.append(line)
                continue
            new_req, latest = res
            new_lines.append(f"{indent}{q1}{new_req}{q2}{tail}{eol}")
            file_modified = True
            py_deps_changed = True
            changes.append(
                ChangeRecord("python", rel, f"{pkg}{extras}", f"{op}{cur_ver}", f"{op}{latest}", apply)
            )
        if file_modified and apply:
            _write_text(p, "".join(new_lines))

    # uv.lock regeneration
    if apply and (repo_root / "uv.lock").exists():
        uv_bin = shutil.which("uv")
        if uv_bin:
            res = subprocess.run(
                [uv_bin, "lock", "--upgrade"],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=False,
            )
            commands_run.append(f"uv lock --upgrade (rc={res.returncode})")
            if res.returncode != 0:
                errors.append(f"uv lock failed: {res.stderr.strip()}")
        else:
            commands_run.append("skipped: uv not installed")


def update_go(
    repo_root: Path,
    client: RegistryClient,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
    commands_run: list[str],
    policy: VersionPolicy | None = None,
) -> None:
    pol = policy or VersionPolicy()
    go_mods = [p for p in sorted(repo_root.rglob("go.mod")) if not should_ignore_path(p, repo_root)]
    if not go_mods:
        return
    try:
        latest_go = pol.cap_version("go", client.latest_go())
    except Exception as exc:
        errors.append(f"Go version lookup failed: {exc}")
        return

    for p in go_mods:
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        lines = raw.splitlines(keepends=True)
        new_lines: list[str] = []
        modified = False
        for line in lines:
            stripped = line.rstrip("\r\n")
            eol = line[len(stripped):]
            mg = re.match(r"^(go\s+)(\d+\.\d+(?:\.\d+)?)(\s*)$", stripped)
            if mg:
                cur = mg.group(2)
                cmp = compare_versions(cur, latest_go)
                if cmp is not None and cmp < 0:
                    new_lines.append(f"{mg.group(1)}{latest_go}{mg.group(3)}{eol}")
                    modified = True
                    changes.append(ChangeRecord("go", rel, "go", cur, latest_go, apply))
                    continue
            mt = re.match(r"^(toolchain\s+go)(\d+\.\d+(?:\.\d+)?)(\s*)$", stripped)
            if mt:
                cur = mt.group(2)
                cmp = compare_versions(cur, latest_go)
                if cmp is not None and cmp < 0:
                    new_lines.append(f"{mt.group(1)}{latest_go}{mt.group(3)}{eol}")
                    modified = True
                    changes.append(
                        ChangeRecord("go", rel, "toolchain", f"go{cur}", f"go{latest_go}", apply)
                    )
                    continue
            new_lines.append(line)
        if modified and apply:
            _write_text(p, "".join(new_lines))

        if apply:
            go_bin = shutil.which("go")
            if go_bin:
                r1 = subprocess.run(
                    [go_bin, "get", "-u", "./..."],
                    cwd=str(p.parent),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                r2 = subprocess.run(
                    [go_bin, "mod", "tidy"],
                    cwd=str(p.parent),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                commands_run.append(
                    f"go get -u ./... && go mod tidy (rc={r1.returncode},{r2.returncode})"
                )
                if r1.returncode != 0 or r2.returncode != 0:
                    errors.append(
                        f"go mod update failed in {p.parent}: {r1.stderr.strip()} {r2.stderr.strip()}".strip()
                    )
            else:
                commands_run.append("skipped: go not installed")


def update_rust(
    repo_root: Path,
    client: RegistryClient,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
    commands_run: list[str],
    policy: VersionPolicy | None = None,
) -> None:
    pol = policy or VersionPolicy()
    # rust-toolchain.toml / rust-toolchain
    toolchains = [
        p
        for name in ("rust-toolchain.toml", "rust-toolchain")
        for p in sorted(repo_root.rglob(name))
        if not should_ignore_path(p, repo_root)
    ]
    if toolchains:
        try:
            latest_rust = pol.cap_version("rust", client.latest_rust())
        except Exception as exc:
            errors.append(f"Rust version lookup failed: {exc}")
            latest_rust = None
        if latest_rust:
            for p in toolchains:
                rel = str(p.relative_to(repo_root).as_posix())
                raw = _read_text(p)
                lines = raw.splitlines(keepends=True)
                new_lines: list[str] = []
                modified = False
                for line in lines:
                    stripped = line.rstrip("\r\n")
                    eol = line[len(stripped):]
                    m = re.match(
                        r'^(\s*channel\s*=\s*["\'])(\d+\.\d+\.\d+)(["\']\s*(?:#.*)?)$',
                        stripped,
                    )
                    if m:
                        cur = m.group(2)
                        cmp = compare_versions(cur, latest_rust)
                        if cmp is not None and cmp < 0:
                            new_lines.append(f"{m.group(1)}{latest_rust}{m.group(3)}{eol}")
                            modified = True
                            changes.append(
                                ChangeRecord("rust", rel, "channel", cur, latest_rust, apply)
                            )
                            continue
                    new_lines.append(line)
                if modified and apply:
                    _write_text(p, "".join(new_lines))

    # Cargo.toml
    cargos = [p for p in sorted(repo_root.rglob("Cargo.toml")) if not should_ignore_path(p, repo_root)]
    for p in cargos:
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        lines = raw.splitlines(keepends=True)
        new_lines = []
        in_deps_section = False
        modified = False
        for line in lines:
            stripped = line.rstrip("\r\n")
            eol = line[len(stripped):]
            sec = re.match(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$", stripped)
            if sec:
                sec_name = sec.group(1).strip()
                in_deps_section = sec_name in (
                    "dependencies",
                    "dev-dependencies",
                    "build-dependencies",
                    "workspace.dependencies",
                ) or sec_name.endswith(".dependencies")
                new_lines.append(line)
                continue
            if in_deps_section and not stripped.lstrip().startswith("#"):
                m_simple = re.match(
                    r'^(\s*)([A-Za-z0-9_-]+)(\s*=\s*["\'])(\^|~|=)?(\d+\.\d+\.\d+)(["\']\s*(?:#.*)?)$',
                    stripped,
                )
                m_tbl = re.match(
                    r'^(\s*)([A-Za-z0-9_-]+)(\s*=\s*\{[^}]*\bversion\s*=\s*["\'])(\^|~|=)?(\d+\.\d+\.\d+)(["\'][^}]*\}\s*(?:#.*)?)$',
                    stripped,
                )
                m = m_simple or m_tbl
                if m:
                    prefix_ws, crate, mid, op, cur, suffix = m.groups()
                    if pol.should_skip(crate):
                        new_lines.append(line)
                        continue
                    op = op or ""
                    try:
                        latest_c = client.latest_crate(crate)
                    except Exception as exc:
                        errors.append(f"crates.io lookup failed for {crate}: {exc}")
                        new_lines.append(line)
                        continue
                    if latest_c:
                        cmp = compare_versions(cur, latest_c)
                        if cmp is not None and cmp < 0:
                            new_lines.append(
                                f"{prefix_ws}{crate}{mid}{op}{latest_c}{suffix}{eol}"
                            )
                            modified = True
                            changes.append(
                                ChangeRecord(
                                    "rust", rel, crate, f"{op}{cur}", f"{op}{latest_c}", apply
                                )
                            )
                            continue
            new_lines.append(line)
        if modified and apply:
            _write_text(p, "".join(new_lines))

        if apply:
            cargo_bin = shutil.which("cargo")
            if cargo_bin:
                res = subprocess.run(
                    [cargo_bin, "update"],
                    cwd=str(p.parent),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                commands_run.append(f"cargo update (rc={res.returncode})")
                if res.returncode != 0:
                    errors.append(f"cargo update failed in {p.parent}: {res.stderr.strip()}")
            else:
                commands_run.append("skipped: cargo not installed")


def update_gradle_kotlin(
    repo_root: Path,
    client: RegistryClient,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
    policy: VersionPolicy | None = None,
) -> None:
    pol = policy or VersionPolicy()
    # gradle-wrapper.properties
    wrappers = [
        p
        for p in sorted(repo_root.rglob("gradle-wrapper.properties"))
        if not should_ignore_path(p, repo_root)
    ]
    if wrappers:
        try:
            latest_gradle = pol.cap_version("gradle", client.latest_gradle())
        except Exception as exc:
            errors.append(f"Gradle lookup failed: {exc}")
            latest_gradle = None
        if latest_gradle:
            for p in wrappers:
                rel = str(p.relative_to(repo_root).as_posix())
                raw = _read_text(p)
                m = re.search(
                    r"(distributionUrl\s*=\s*[^\r\n]*?/gradle-)(\d+\.\d+(?:\.\d+)?)(-(?:bin|all)\.zip)",
                    raw,
                )
                if m:
                    cur = m.group(2)
                    cmp = compare_versions(cur, latest_gradle)
                    if cmp is not None and cmp < 0:
                        updated = raw[: m.start(2)] + latest_gradle + raw[m.end(2) :]
                        if apply:
                            _write_text(p, updated)
                        changes.append(
                            ChangeRecord("gradle", rel, "distributionUrl", cur, latest_gradle, apply)
                        )

    # build.gradle / build.gradle.kts
    gradle_files = [
        p
        for pat in ("build.gradle", "build.gradle.kts")
        for p in sorted(repo_root.rglob(pat))
        if not should_ignore_path(p, repo_root)
    ]
    kotlin_latest: str | None = None

    def get_kotlin() -> str:
        nonlocal kotlin_latest
        if kotlin_latest is None:
            kotlin_latest = pol.cap_version("kotlin", client.latest_kotlin())
        return kotlin_latest

    kotlin_plugin_re = re.compile(
        r"""((?:id\s*\(?\s*["']org\.jetbrains\.kotlin\.[^"']+["']\s*\)?|kotlin\s*\(\s*["'][^"']+["']\s*\))\s*version\s*["'])(\d+\.\d+\.\d+)(["'])"""
    )
    for p in gradle_files:
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        modified = False

        def repl_kotlin(m: re.Match[str]) -> str:
            nonlocal modified
            cur = m.group(2)
            try:
                lat = get_kotlin()
            except Exception as exc:
                errors.append(f"Kotlin lookup failed: {exc}")
                return m.group(0)
            cmp = compare_versions(cur, lat)
            if cmp is not None and cmp < 0:
                modified = True
                changes.append(
                    ChangeRecord("kotlin", rel, "kotlin-plugin", cur, lat, apply)
                )
                return f"{m.group(1)}{lat}{m.group(3)}"
            return m.group(0)

        new_raw = kotlin_plugin_re.sub(repl_kotlin, raw)
        if modified and apply:
            _write_text(p, new_raw)

    # libs.versions.toml
    catalogs = [
        p
        for p in sorted(repo_root.rglob("libs.versions.toml"))
        if not should_ignore_path(p, repo_root)
    ]
    for p in catalogs:
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        ref_to_coords: dict[str, tuple[str, str]] = {}
        if tomllib is not None:
            try:
                parsed = tomllib.loads(raw)
                for lib in (parsed.get("libraries") or {}).values():
                    if not isinstance(lib, dict):
                        continue
                    ver = lib.get("version")
                    vref = ver.get("ref") if isinstance(ver, dict) else None
                    if not vref:
                        continue
                    mod = lib.get("module")
                    if isinstance(mod, str) and ":" in mod:
                        g, a = mod.split(":", 1)
                        ref_to_coords[vref] = (g, a)
                    elif lib.get("group") and lib.get("name"):
                        ref_to_coords[vref] = (str(lib["group"]), str(lib["name"]))
            except Exception as exc:
                errors.append(f"Invalid TOML in {rel}: {exc}")
                continue

        lines = raw.splitlines(keepends=True)
        new_lines: list[str] = []
        in_versions = False
        modified = False
        for line in lines:
            stripped = line.rstrip("\r\n")
            eol = line[len(stripped):]
            sec = re.match(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$", stripped)
            if sec:
                in_versions = sec.group(1).strip() == "versions"
                new_lines.append(line)
                continue
            if in_versions:
                mv = re.match(r'^(\s*)([A-Za-z0-9_-]+)(\s*=\s*["\'])(\d+\.\d+\.\d+)(["\']\s*(?:#.*)?)$', stripped)
                if mv:
                    ws, key, eq, cur, tail = mv.groups()
                    if pol.should_skip(key):
                        new_lines.append(line)
                        continue
                    target_ver: str | None = None
                    if key.lower() == "kotlin":
                        try:
                            target_ver = get_kotlin()
                        except Exception as exc:
                            errors.append(f"Kotlin lookup failed: {exc}")
                    elif key in ref_to_coords:
                        g, a = ref_to_coords[key]
                        if pol.should_skip(f"{g}:{a}"):
                            new_lines.append(line)
                            continue
                        try:
                            target_ver = client.latest_maven_artifact(g, a)
                        except Exception as exc:
                            errors.append(f"Maven lookup failed for {g}:{a}: {exc}")
                    if target_ver:
                        cmp = compare_versions(cur, target_ver)
                        if cmp is not None and cmp < 0:
                            new_lines.append(f"{ws}{key}{eq}{target_ver}{tail}{eol}")
                            modified = True
                            changes.append(
                                ChangeRecord("gradle", rel, f"versions.{key}", cur, target_ver, apply)
                            )
                            continue
            new_lines.append(line)
        if modified and apply:
            _write_text(p, "".join(new_lines))


def _is_docker_file(p: Path) -> bool:
    name = p.name
    if name == "Dockerfile" or name.startswith("Dockerfile."):
        return True
    if (name.startswith("docker-compose") or name.startswith("compose")) and name.endswith(
        (".yml", ".yaml")
    ):
        return True
    return False


def update_docker(
    repo_root: Path,
    client: RegistryClient,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
    policy: VersionPolicy | None = None,
) -> None:
    pol = policy or VersionPolicy()
    docker_image_cap_map = {
        "python": "python",
        "node": "node",
        "golang": "go",
        "rust": "rust",
        "eclipse-temurin": "java",
    }
    docker_files = [
        p
        for p in sorted(repo_root.rglob("*"))
        if p.is_file() and _is_docker_file(p) and not should_ignore_path(p, repo_root)
    ]
    from_re = re.compile(
        r"^(\s*FROM\s+(?:--platform=\S+\s+)?)([A-Za-z0-9._/-]+):([A-Za-z0-9._-]+)"
        r"(@sha256:[0-9a-f]{64})?(.*)$",
        re.IGNORECASE,
    )
    compose_re = re.compile(
        r"^(\s*(?:-\s+)?image:\s*[\"']?)([A-Za-z0-9._/-]+):([A-Za-z0-9._-]+)"
        r"(@sha256:[0-9a-f]{64})?([\"']?\s*(?:#.*)?)$"
    )

    for p in docker_files:
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        lines = raw.splitlines(keepends=True)
        new_lines: list[str] = []
        modified = False
        for line in lines:
            stripped = line.rstrip("\r\n")
            eol = line[len(stripped):]
            m = from_re.match(stripped) if p.name.startswith("Dockerfile") else compose_re.match(stripped)
            if not m:
                new_lines.append(line)
                continue
            prefix, image, cur_tag, cur_digest, suffix = m.groups()
            cur_digest = cur_digest or ""
            if image == "scratch" or "${" in image or "${" in cur_tag or pol.should_skip(image):
                new_lines.append(line)
                continue
            if not is_stable_version(cur_tag):
                new_lines.append(line)
                continue
            cap_eco = docker_image_cap_map.get(image.removeprefix("library/"))
            max_img_ver = pol.max_versions.get(cap_eco) if cap_eco else None
            try:
                res = client.latest_docker_tag(image, cur_tag, max_version=max_img_ver)
            except Exception as exc:
                errors.append(f"Docker Hub lookup failed for {image}:{cur_tag}: {exc}")
                new_lines.append(line)
                continue
            if not res:
                new_lines.append(line)
                continue
            new_tag, new_digest = res
            cur_ver_base = cur_tag.split("-", 1)[0]
            new_ver_base = new_tag.split("-", 1)[0]
            cmp = compare_versions(cur_ver_base, new_ver_base)
            digest_changed = bool(cur_digest and new_digest and f"@{new_digest}" != cur_digest)
            if (cmp is not None and cmp < 0) or (cmp == 0 and digest_changed):
                final_digest = f"@{new_digest}" if (cur_digest and new_digest) else cur_digest
                new_lines.append(f"{prefix}{image}:{new_tag}{final_digest}{suffix}{eol}")
                modified = True
                changes.append(
                    ChangeRecord(
                        "docker",
                        rel,
                        image,
                        f"{cur_tag}{cur_digest}",
                        f"{new_tag}{final_digest}",
                        apply,
                    )
                )
            else:
                new_lines.append(line)
        if modified and apply:
            _write_text(p, "".join(new_lines))


def update_github_actions(
    repo_root: Path,
    client: RegistryClient,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
    policy: VersionPolicy | None = None,
) -> None:
    pol = policy or VersionPolicy()
    wf_dir = repo_root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return
    wf_files = sorted(
        p for p in wf_dir.iterdir() if p.is_file() and p.suffix in (".yml", ".yaml")
    )
    if not wf_files:
        return

    runtime_cache: dict[str, str] = {}

    def get_runtime(kind: str, current_val: str) -> str | None:
        if kind == "node-version":
            if "node" not in runtime_cache:
                runtime_cache["node"] = pol.cap_version("node", client.latest_node())
            return runtime_cache["node"]
        if kind == "python-version":
            if "python" not in runtime_cache:
                max_py = pol.max_versions.get("python")
                runtime_cache["python"] = pol.cap_version(
                    "python", client.latest_python(max_version=max_py)
                )
            return runtime_cache["python"]
        if kind == "go-version":
            if "go" not in runtime_cache:
                runtime_cache["go"] = pol.cap_version("go", client.latest_go())
            return runtime_cache["go"]
        if kind == "java-version":
            # Keep LTS track if current <= 25 (e.g. 17/21 -> 25), else latest feature
            if "java_lts" not in runtime_cache:
                runtime_cache["java_lts"] = pol.cap_version(
                    "java", client.latest_java_major(lts_only=True)
                )
                runtime_cache["java_latest"] = pol.cap_version(
                    "java", client.latest_java_major(lts_only=False)
                )
            cur_num = int(current_val.split(".")[0])
            return runtime_cache["java_lts"] if cur_num <= int(runtime_cache["java_lts"]) else runtime_cache["java_latest"]
        if kind == "uv-version":
            if "uv" not in runtime_cache:
                runtime_cache["uv"] = client.latest_pypi_package("uv") or ""
            return runtime_cache["uv"] or None
        if kind == "pnpm-version":
            if "pnpm" not in runtime_cache:
                runtime_cache["pnpm"] = client.latest_npm_package("pnpm") or ""
            return runtime_cache["pnpm"] or None
        return None

    uses_re = re.compile(
        r"^(\s*(?:-\s+)?uses:\s*)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)((?:/[A-Za-z0-9_./-]+)?)@([A-Za-z0-9_.-]+)(\s*(?:#.*)?)$"
    )
    runtime_re = re.compile(
        r"""^(\s*(?:node-version|python-version|go-version|java-version|uv-version|pnpm-version):\s*)(['"]?)(\d+(?:\.\d+){0,2})(['"]?)(\s*(?:#.*)?)$"""
    )
    runtime_key_re = re.compile(
        r"^\s*(node-version|python-version|go-version|java-version|uv-version|pnpm-version):"
    )

    for p in wf_files:
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        lines = raw.splitlines(keepends=True)
        new_lines: list[str] = []
        modified = False
        for line in lines:
            stripped = line.rstrip("\r\n")
            eol = line[len(stripped):]

            mu = uses_re.match(stripped)
            if mu:
                prefix, owner_repo, subpath, cur_ref, comment = mu.groups()
                if pol.should_skip(owner_repo) or pol.should_skip(f"{owner_repo}{subpath}"):
                    new_lines.append(line)
                    continue
                try:
                    resolved = client.latest_github_action(owner_repo)
                except Exception as exc:
                    errors.append(f"GitHub Actions lookup failed for {owner_repo}: {exc}")
                    new_lines.append(line)
                    continue
                if not resolved:
                    new_lines.append(line)
                    continue
                latest_tag, latest_sha = resolved
                cur_tag_comment = ""
                mc = re.search(r"#\s*(v?\d+(?:\.\d+)*\S*)", comment)
                if mc:
                    cur_tag_comment = mc.group(1)
                if cur_ref != latest_sha or (cur_tag_comment and cur_tag_comment != latest_tag):
                    new_line = f"{prefix}{owner_repo}{subpath}@{latest_sha} # {latest_tag}{eol}"
                    new_lines.append(new_line)
                    modified = True
                    changes.append(
                        ChangeRecord(
                            "github_actions",
                            rel,
                            f"{owner_repo}{subpath}",
                            f"{cur_ref}" + (f" ({cur_tag_comment})" if cur_tag_comment else ""),
                            f"{latest_sha} # {latest_tag}",
                            apply,
                        )
                    )
                    continue

            mr = runtime_re.match(stripped)
            mk = runtime_key_re.match(stripped)
            if mr and mk:
                prefix, q1, cur_val, q2, tail = mr.groups()
                key_name = mk.group(1)
                try:
                    latest_rt = get_runtime(key_name, cur_val)
                except Exception as exc:
                    errors.append(f"Runtime lookup failed for {key_name}: {exc}")
                    new_lines.append(line)
                    continue
                if latest_rt:
                    cmp = compare_versions(cur_val, latest_rt)
                    if cmp is not None and cmp < 0:
                        q_open = q1 or "'"
                        q_close = q2 or "'"
                        new_lines.append(f"{prefix}{q_open}{latest_rt}{q_close}{tail}{eol}")
                        modified = True
                        changes.append(
                            ChangeRecord("github_actions", rel, key_name, cur_val, latest_rt, apply)
                        )
                        continue

            new_lines.append(line)

        if modified and apply:
            _write_text(p, "".join(new_lines))


def update_gas(
    repo_root: Path,
    apply: bool,
    changes: list[ChangeRecord],
    errors: list[str],
) -> None:
    for p in sorted(repo_root.rglob("appsscript.json")):
        if should_ignore_path(p, repo_root):
            continue
        rel = str(p.relative_to(repo_root).as_posix())
        raw = _read_text(p)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {rel}: {exc}")
            continue
        if not isinstance(data, dict):
            continue
        cur_rt = data.get("runtimeVersion")
        if cur_rt != "V8":
            data["runtimeVersion"] = "V8"
            if apply:
                indent = _detect_json_indent(raw)
                _write_text(p, json.dumps(data, indent=indent, ensure_ascii=False) + "\n")
            changes.append(
                ChangeRecord(
                    "google_apps_script",
                    rel,
                    "runtimeVersion",
                    str(cur_rt or "<missing>"),
                    "V8",
                    apply,
                )
            )


def run_updater(
    repo_root: Path,
    apply: bool = False,
    client: RegistryClient | None = None,
) -> dict[str, Any]:
    """Run all ecosystem checks/updates on repo_root and return structured report."""
    repo_root = repo_root.resolve()
    cli = client or RegistryClient()
    changes: list[ChangeRecord] = []
    errors: list[str] = []
    commands_run: list[str] = []

    try:
        policy = VersionPolicy.load(repo_root)
    except Exception as exc:
        policy = VersionPolicy()
        errors.append(f"Failed to load .github/version-policy.json: {exc}")

    update_node(repo_root, cli, apply, changes, errors, commands_run, policy)
    update_python(repo_root, cli, apply, changes, errors, commands_run, policy)
    update_go(repo_root, cli, apply, changes, errors, commands_run, policy)
    update_rust(repo_root, cli, apply, changes, errors, commands_run, policy)
    update_gradle_kotlin(repo_root, cli, apply, changes, errors, policy)
    update_docker(repo_root, cli, apply, changes, errors, policy)
    update_github_actions(repo_root, cli, apply, changes, errors, policy)
    update_gas(repo_root, apply, changes, errors)

    return {
        "repo_root": str(repo_root),
        "mode": "apply" if apply else "check",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "policy_applied": bool(policy.max_versions or policy.skip_packages),
        "outdated_count": len(changes),
        "applied_count": sum(1 for c in changes if c.applied),
        "changes": [dataclasses.asdict(c) for c in changes],
        "commands_run": commands_run,
        "errors": errors,
    }


def _format_text_report(report: dict[str, Any]) -> str:
    lines = [
        f"Repo: {report['repo_root']} (mode={report['mode']})",
        f"Outdated items: {report['outdated_count']}, Applied: {report['applied_count']}, Errors: {len(report['errors'])}",
    ]
    if not report["changes"] and not report["errors"]:
        lines.append("Status: up-to-date (no changes required).")
    for c in report["changes"]:
        action = "updated" if c["applied"] else "outdated"
        lines.append(
            f"  [{c['ecosystem']}] {c['file']} :: {c['target']}: {c['current']} -> {c['latest']} ({action})"
        )
    for cmd in report["commands_run"]:
        lines.append(f"  [cmd] {cmd}")
    for err in report["errors"]:
        lines.append(f"  [error] {err}")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check and apply stable-only version updates across ecosystems."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="Check for outdated versions without modifying files (default).",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Apply stable-only updates and regenerate lockfiles where tools exist.",
    )
    parser.add_argument(
        "--fail-on-outdated",
        action="store_true",
        help="Exit with code 1 if any outdated versions are detected.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON report.",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Path to the repository root (default: current directory).",
    )
    return parser


def main(argv: list[str] | None = None, client: RegistryClient | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root)
    if not repo_root.is_dir():
        msg = f"Repository root does not exist: {repo_root}"
        if args.json:
            print(json.dumps({"error": msg}))
        else:
            print(msg, file=sys.stderr)
        return 2

    report = run_updater(repo_root, apply=args.apply, client=client)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(_format_text_report(report))

    if report["errors"]:
        return 2
    if args.fail_on_outdated and report["outdated_count"] > 0 and not args.apply:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
