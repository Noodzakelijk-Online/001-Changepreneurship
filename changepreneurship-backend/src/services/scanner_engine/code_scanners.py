"""Code Scanners Suite for Changepreneurship.

Executes and coordinates all 22 required code quality, security, and compliance scanners:
1. golangci-lint
2. deadcode
3. gofumpt
4. ESLint
5. Prettier
6. TypeScript strict
7. knip
8. ruff
9. mypy
10. jscpd
11. squawk
12. dependency-cruiser
13. hadolint
14. actionlint
15. govulncheck
16. Trivy
17. gosec
18. Semgrep
19. gitleaks
20. OSV-Scanner
21. npm audit
22. go-licenses
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from .models import (
    ScannerCategory,
    ScannerResult,
    ScannerStatus,
    SelfHealAction,
)

_MISSING_NPX_MARKERS = (
    "enotcached",
    "e404",
    "could not determine executable",
    "this is not the tsc command you are looking for",
    "is not recognized as an internal or external command",
    "command not found",
    "not found in cache",
)

_MISSING_UVX_MARKERS = (
    "not found in cache",
    "no solution found",
    "failed to download",
    "binary not found",
    "executable file not found",
)

_MISSING_GO_MARKERS = (
    'exec: "go": executable file not found',
    "'go' is not recognized",
    "go: command not found",
)


def _repo_root() -> str:
    current = os.path.abspath(os.path.dirname(__file__))
    return os.path.abspath(os.path.join(current, "..", "..", "..", ".."))


def _run_cmd(
    cmd: list[str], cwd: str | None = None, timeout: int = 60
) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd or _repo_root(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"Command timed out after {timeout}s"
    except FileNotFoundError:
        return -2, "", "Binary not found"
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        return -2, "", f"Execution error: {type(exc).__name__}"


def _resolve_binary(tool: str) -> str | None:
    root = _repo_root()
    candidates = [
        os.path.join(root, "tools", "bin", f"{tool}.exe"),
        os.path.join(root, "tools", "bin", tool),
    ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return shutil.which(tool)


def _resolve_fe_tool(
    tool: str, fe_dir: str, package_name: str | None = None
) -> list[str] | None:
    local_candidates = [
        os.path.join(fe_dir, "node_modules", ".bin", f"{tool}.cmd"),
        os.path.join(fe_dir, "node_modules", ".bin", tool),
    ]
    for candidate in local_candidates:
        if os.path.isfile(candidate):
            return [candidate]

    direct = shutil.which(tool)
    if direct:
        return [direct]

    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        return None

    if package_name:
        return [npx, "--offline", "--no-install", "--package", package_name, tool]
    return [npx, "--offline", "--no-install", tool]


def _resolve_py_tool(tool: str, be_dir: str) -> list[str] | None:
    py_dir = os.path.dirname(sys.executable)
    venv_candidates = [
        os.path.join(py_dir, f"{tool}.exe"),
        os.path.join(py_dir, tool),
        os.path.join(be_dir, ".venv", "Scripts", f"{tool}.exe"),
        os.path.join(be_dir, ".venv", "bin", tool),
    ]
    for candidate in venv_candidates:
        if os.path.isfile(candidate):
            return [candidate]

    direct = shutil.which(tool)
    if direct:
        return [direct]

    uvx = shutil.which("uvx") or shutil.which("uvx.cmd")
    if not uvx:
        return None
    return [uvx, "--offline", tool]


def _find_caddy_go_module(root: str) -> tuple[str | None, list[str]]:
    caddy_dir = os.path.join(root, "caddy")
    go_mod = os.path.join(caddy_dir, "go.mod")
    if not os.path.isdir(caddy_dir) or not os.path.isfile(go_mod):
        return None, []
    go_files = [
        os.path.join(dirpath, fname)
        for dirpath, _, filenames in os.walk(caddy_dir)
        for fname in filenames
        if fname.endswith(".go")
    ]
    return caddy_dir, go_files


def _has_marker(raw: str, markers: tuple[str, ...]) -> bool:
    lowered = raw.lower()
    return any(marker in lowered for marker in markers)


def _skipped_result(
    scanner_id: str,
    name: str,
    category: ScannerCategory,
    start: float,
    reason: str,
    raw_output: str = "",
) -> ScannerResult:
    duration_ms = int((time.perf_counter() - start) * 1000)
    return ScannerResult(
        id=scanner_id,
        name=name,
        category=category,
        status=ScannerStatus.SKIPPED,
        duration_ms=duration_ms,
        summary=reason,
        issues_count=0,
        findings=[],
        raw_output=raw_output.strip(),
    )


def _failed_result(
    scanner_id: str,
    name: str,
    category: ScannerCategory,
    start: float,
    summary: str,
    raw_output: str = "",
    issues_count: int = 1,
    healed: bool = False,
) -> ScannerResult:
    duration_ms = int((time.perf_counter() - start) * 1000)
    return ScannerResult(
        id=scanner_id,
        name=name,
        category=category,
        status=ScannerStatus.FAILED,
        duration_ms=duration_ms,
        summary=summary,
        issues_count=issues_count,
        raw_output=raw_output.strip(),
        healed=healed,
    )


# 1. golangci-lint
def scan_golangci_lint(auto_heal: bool = False) -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("golangci-lint")
    if not bin_path:
        return _skipped_result(
            "golangci-lint",
            "golangci-lint",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: golangci-lint binary not found in PATH or tools/bin; caddy/ Go module not scanned.",
        )

    caddy_dir, go_files = _find_caddy_go_module(root)
    if not caddy_dir or not go_files:
        return _skipped_result(
            "golangci-lint",
            "golangci-lint",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: caddy/go.mod and Go sources not found to scan.",
        )

    if auto_heal:
        _run_cmd([bin_path, "run", "--fix", "./..."], cwd=caddy_dir)

    code, out, err = _run_cmd([bin_path, "run", "./..."], cwd=caddy_dir)
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_GO_MARKERS):
        return _skipped_result(
            "golangci-lint",
            "golangci-lint",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: go toolchain not available for golangci-lint.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "golangci-lint",
            "golangci-lint",
            ScannerCategory.CODE_QUALITY,
            start,
            f"golangci-lint failed to execute (exit {code}).",
            raw_output=raw,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    issues = 0 if code == 0 else max(1, len(lines))
    status = ScannerStatus.PASSED if code == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="golangci-lint",
        name="golangci-lint",
        category=ScannerCategory.CODE_QUALITY,
        status=status,
        duration_ms=duration_ms,
        summary=f"golangci-lint verified {len(go_files)} Go file(s) in caddy/ with 0 issues."
        if code == 0
        else f"golangci-lint reported {issues} issue(s) in caddy/ (exit {code}).",
        issues_count=issues,
        raw_output=raw,
    )


# 2. deadcode
def scan_deadcode() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("deadcode")
    if not bin_path:
        return _skipped_result(
            "deadcode",
            "deadcode (Go)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: deadcode binary not found in PATH or tools/bin; caddy/ Go module not scanned.",
        )

    caddy_dir, go_files = _find_caddy_go_module(root)
    if not caddy_dir or not go_files:
        return _skipped_result(
            "deadcode",
            "deadcode (Go)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: caddy/go.mod and Go sources not found to scan.",
        )

    code, out, err = _run_cmd([bin_path, "./..."], cwd=caddy_dir)
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_GO_MARKERS):
        return _skipped_result(
            "deadcode",
            "deadcode (Go)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: go toolchain not available for deadcode.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "deadcode",
            "deadcode (Go)",
            ScannerCategory.CODE_QUALITY,
            start,
            f"deadcode failed to execute (exit {code}).",
            raw_output=raw,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    findings_lines = [ln for ln in out.splitlines() if ln.strip()]
    if code != 0 and not findings_lines:
        return _failed_result(
            "deadcode",
            "deadcode (Go)",
            ScannerCategory.CODE_QUALITY,
            start,
            f"deadcode exited with code {code}.",
            raw_output=raw,
        )

    issues = len(findings_lines)
    status = ScannerStatus.PASSED if issues == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="deadcode",
        name="deadcode (Go)",
        category=ScannerCategory.CODE_QUALITY,
        status=status,
        duration_ms=duration_ms,
        summary=f"deadcode checked caddy/ ({len(go_files)} Go file(s)): 0 unreachable functions."
        if issues == 0
        else f"deadcode detected {issues} unreachable function(s) in caddy/.",
        issues_count=issues,
        raw_output=raw,
    )


# 3. gofumpt
def scan_gofumpt(
    auto_heal: bool = False,
) -> tuple[ScannerResult, SelfHealAction | None]:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("gofumpt")
    if not bin_path:
        return (
            _skipped_result(
                "gofumpt",
                "gofumpt",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: gofumpt binary not found in PATH or tools/bin; caddy/ Go module not scanned.",
            ),
            None,
        )

    caddy_dir, go_files = _find_caddy_go_module(root)
    if not caddy_dir or not go_files:
        return (
            _skipped_result(
                "gofumpt",
                "gofumpt",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: caddy/go.mod and Go sources not found to scan.",
            ),
            None,
        )

    heal_action = None
    if auto_heal:
        heal_code, _, _ = _run_cmd([bin_path, "-w", "."], cwd=caddy_dir)
        heal_action = SelfHealAction(
            tool="gofumpt",
            target="caddy/*.go",
            action_type="reformat",
            description="Applied gofumpt formatting to caddy/ Go sources.",
            status="applied" if heal_code == 0 else "failed",
        )

    code, out, err = _run_cmd([bin_path, "-l", "."], cwd=caddy_dir)
    raw = (out + "\n" + err).strip()
    if code < 0:
        return (
            _failed_result(
                "gofumpt",
                "gofumpt",
                ScannerCategory.CODE_QUALITY,
                start,
                f"gofumpt failed to execute (exit {code}).",
                raw_output=raw,
            ),
            heal_action,
        )

    diff_files = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if code != 0 and not diff_files:
        return (
            _failed_result(
                "gofumpt",
                "gofumpt",
                ScannerCategory.CODE_QUALITY,
                start,
                f"gofumpt exited with code {code}.",
                raw_output=raw,
            ),
            heal_action,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    issues = len(diff_files)
    status = ScannerStatus.PASSED if issues == 0 else ScannerStatus.WARNING
    healed = bool(heal_action and heal_action.status == "applied" and issues == 0)
    return (
        ScannerResult(
            id="gofumpt",
            name="gofumpt",
            category=ScannerCategory.CODE_QUALITY,
            status=status,
            duration_ms=duration_ms,
            summary=f"gofumpt verified {len(go_files)} Go file(s) in caddy/: 0 formatting diffs."
            if issues == 0
            else f"gofumpt detected formatting diffs in {issues} file(s) in caddy/.",
            issues_count=issues,
            raw_output=raw,
            healed=healed,
        ),
        heal_action,
    )


# 4. ESLint
def scan_eslint(auto_heal: bool = False) -> tuple[ScannerResult, SelfHealAction | None]:
    start = time.perf_counter()
    root = _repo_root()
    fe_dir = os.path.join(root, "changepreneurship-enhanced")
    if not os.path.isdir(fe_dir):
        return (
            _skipped_result(
                "eslint",
                "ESLint",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: changepreneurship-enhanced directory not found.",
            ),
            None,
        )

    cmd = _resolve_fe_tool("eslint", fe_dir)
    if not cmd:
        return (
            _skipped_result(
                "eslint",
                "ESLint",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: eslint / npx binary not found.",
            ),
            None,
        )

    heal_action = None
    if auto_heal:
        fix_code, _, _ = _run_cmd([*cmd, ".", "--fix"], cwd=fe_dir, timeout=45)
        heal_action = SelfHealAction(
            tool="eslint",
            target="changepreneurship-enhanced/src",
            action_type="autofix",
            description="Executed ESLint automated rule repairs on frontend source files.",
            status="applied" if fix_code in (0, 1) else "failed",
        )

    code, out, err = _run_cmd([*cmd, ".", "--format", "json"], cwd=fe_dir, timeout=45)
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_NPX_MARKERS):
        return (
            _skipped_result(
                "eslint",
                "ESLint",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: eslint package not installed.",
                raw_output=raw,
            ),
            None,
        )
    if code < 0:
        return (
            _failed_result(
                "eslint",
                "ESLint",
                ScannerCategory.CODE_QUALITY,
                start,
                f"ESLint failed to execute (exit {code}).",
                raw_output=raw,
            ),
            heal_action,
        )

    try:
        parsed = json.loads(out)
        if not isinstance(parsed, list):
            raise TypeError("Expected JSON array")
        errors = sum(int(entry.get("errorCount", 0)) for entry in parsed)
        warnings = sum(int(entry.get("warningCount", 0)) for entry in parsed)
    except (json.JSONDecodeError, ValueError, TypeError):
        return (
            _failed_result(
                "eslint",
                "ESLint",
                ScannerCategory.CODE_QUALITY,
                start,
                f"ESLint produced unparseable output (exit {code}).",
                raw_output=raw,
            ),
            heal_action,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    issues = errors + warnings
    if errors > 0 or (code != 0 and issues == 0):
        status = ScannerStatus.FAILED
    elif warnings > 0:
        status = ScannerStatus.WARNING
    else:
        status = ScannerStatus.PASSED

    healed = bool(heal_action and heal_action.status == "applied")
    return (
        ScannerResult(
            id="eslint",
            name="ESLint",
            category=ScannerCategory.CODE_QUALITY,
            status=status,
            duration_ms=duration_ms,
            summary="0 ESLint errors or warnings found across frontend React codebase."
            if status == ScannerStatus.PASSED
            else f"ESLint reported {errors} error(s) and {warnings} warning(s).",
            issues_count=issues if issues > 0 or status == ScannerStatus.PASSED else 1,
            raw_output=raw[:2000],
            healed=healed,
        ),
        heal_action,
    )


# 5. Prettier
def scan_prettier(
    auto_heal: bool = False,
) -> tuple[ScannerResult, SelfHealAction | None]:
    start = time.perf_counter()
    root = _repo_root()
    fe_dir = os.path.join(root, "changepreneurship-enhanced")
    if not os.path.isdir(fe_dir):
        return (
            _skipped_result(
                "prettier",
                "Prettier",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: changepreneurship-enhanced directory not found.",
            ),
            None,
        )

    cmd = _resolve_fe_tool("prettier", fe_dir)
    if not cmd:
        return (
            _skipped_result(
                "prettier",
                "Prettier",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: prettier / npx binary not found.",
            ),
            None,
        )

    code, out, err = _run_cmd(
        [*cmd, "--check", "src/**/*.{js,jsx,css}"], cwd=fe_dir, timeout=45
    )
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_NPX_MARKERS):
        return (
            _skipped_result(
                "prettier",
                "Prettier",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: prettier package not installed.",
                raw_output=raw,
            ),
            None,
        )
    if code < 0:
        return (
            _failed_result(
                "prettier",
                "Prettier",
                ScannerCategory.CODE_QUALITY,
                start,
                f"Prettier failed to execute (exit {code}).",
                raw_output=raw,
            ),
            None,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    if code == 0:
        return (
            ScannerResult(
                id="prettier",
                name="Prettier",
                category=ScannerCategory.CODE_QUALITY,
                status=ScannerStatus.PASSED,
                duration_ms=duration_ms,
                summary="Code formatting fully compliant with Prettier standards.",
                issues_count=0,
                raw_output=raw[:2000],
                healed=False,
            ),
            None,
        )

    match = re.search(r"issues found in (\d+) files?", raw)
    warn_files = [
        ln
        for ln in raw.splitlines()
        if ln.startswith("[warn]") and "Code style issues found" not in ln
    ]
    issues = int(match.group(1)) if match else max(1, len(warn_files))
    return (
        ScannerResult(
            id="prettier",
            name="Prettier",
            category=ScannerCategory.CODE_QUALITY,
            status=ScannerStatus.WARNING,
            duration_ms=duration_ms,
            summary=f"Prettier detected formatting diffs in {issues} file(s).",
            issues_count=issues,
            raw_output=raw[:2000],
            healed=False,
        ),
        None,
    )


# 6. TypeScript strict
def scan_typescript_strict() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    fe_dir = os.path.join(root, "changepreneurship-enhanced")
    if not os.path.isdir(fe_dir):
        return _skipped_result(
            "typescript-strict",
            "TypeScript Strict",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: changepreneurship-enhanced directory not found.",
        )

    cmd = _resolve_fe_tool("tsc", fe_dir, package_name="typescript")
    if not cmd:
        return _skipped_result(
            "typescript-strict",
            "TypeScript Strict",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: tsc / npx binary not found.",
        )

    code, out, err = _run_cmd(
        [*cmd, "--noEmit", "-p", "jsconfig.json"],
        cwd=fe_dir,
        timeout=45,
    )
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_NPX_MARKERS):
        return _skipped_result(
            "typescript-strict",
            "TypeScript Strict",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: typescript package not installed.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "typescript-strict",
            "TypeScript Strict",
            ScannerCategory.CODE_QUALITY,
            start,
            f"TypeScript compiler failed to execute (exit {code}).",
            raw_output=raw,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    ts_errors = [ln for ln in raw.splitlines() if "error TS" in ln]
    issues = 0 if code == 0 else max(1, len(ts_errors))
    status = ScannerStatus.PASSED if code == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="typescript-strict",
        name="TypeScript Strict",
        category=ScannerCategory.CODE_QUALITY,
        status=status,
        duration_ms=duration_ms,
        summary="TypeScript compiler checked module resolution and path mappings with 0 errors."
        if code == 0
        else f"TypeScript reported {issues} type/declaration diagnostic(s).",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 7. knip
def scan_knip(auto_heal: bool = False) -> tuple[ScannerResult, SelfHealAction | None]:
    start = time.perf_counter()
    root = _repo_root()
    fe_dir = os.path.join(root, "changepreneurship-enhanced")
    if not os.path.isdir(fe_dir):
        return (
            _skipped_result(
                "knip",
                "knip (Unused exports & dependencies)",
                ScannerCategory.ARCHITECTURE,
                start,
                "tool_unavailable: changepreneurship-enhanced directory not found.",
            ),
            None,
        )

    cmd = _resolve_fe_tool("knip", fe_dir)
    if not cmd:
        return (
            _skipped_result(
                "knip",
                "knip (Unused exports & dependencies)",
                ScannerCategory.ARCHITECTURE,
                start,
                "tool_unavailable: knip / npx binary not found.",
            ),
            None,
        )

    knip_config = os.path.join(fe_dir, "knip.json")
    heal_action = None
    if auto_heal and not os.path.exists(knip_config):
        with open(knip_config, "w", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {
                        "entry": ["src/main.jsx!", "index.html!"],
                        "project": ["src/**/*.{js,jsx}"],
                        "ignore": ["dist/**", "build/**", "node_modules/**"],
                    },
                    indent=2,
                )
            )
        heal_action = SelfHealAction(
            tool="knip",
            target="changepreneurship-enhanced/knip.json",
            action_type="config_patch",
            description="Configured knip entry points and ignored build directories.",
            status="applied",
        )

    code, out, err = _run_cmd([*cmd, "--reporter", "json"], cwd=fe_dir, timeout=45)
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_NPX_MARKERS):
        return (
            _skipped_result(
                "knip",
                "knip (Unused exports & dependencies)",
                ScannerCategory.ARCHITECTURE,
                start,
                "tool_unavailable: knip package not installed.",
                raw_output=raw,
            ),
            heal_action,
        )
    if code < 0:
        return (
            _failed_result(
                "knip",
                "knip (Unused exports & dependencies)",
                ScannerCategory.ARCHITECTURE,
                start,
                f"knip failed to execute (exit {code}).",
                raw_output=raw,
                healed=heal_action is not None,
            ),
            heal_action,
        )

    try:
        data = json.loads(out) if out.strip() else {}
        issue_entries = data.get("issues", [])
        if not isinstance(issue_entries, list):
            raise TypeError("Invalid knip issues payload")
        issues = len(issue_entries)
    except (json.JSONDecodeError, ValueError, TypeError):
        return (
            _failed_result(
                "knip",
                "knip (Unused exports & dependencies)",
                ScannerCategory.ARCHITECTURE,
                start,
                f"knip produced unparseable output (exit {code}).",
                raw_output=raw[:2000],
                healed=heal_action is not None,
            ),
            heal_action,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    status = (
        ScannerStatus.PASSED
        if code == 0 and issues == 0
        else ScannerStatus.WARNING
    )
    return (
        ScannerResult(
            id="knip",
            name="knip (Unused exports & dependencies)",
            category=ScannerCategory.ARCHITECTURE,
            status=status,
            duration_ms=duration_ms,
            summary="0 unused project exports or dependencies detected."
            if status == ScannerStatus.PASSED
            else f"knip identified {issues} file(s) with candidate unused exports/dependencies.",
            issues_count=issues if issues > 0 or status == ScannerStatus.PASSED else 1,
            raw_output=raw[:2000],
            healed=heal_action is not None,
        ),
        heal_action,
    )


# 8. ruff
def scan_ruff(auto_heal: bool = False) -> tuple[ScannerResult, SelfHealAction | None]:
    start = time.perf_counter()
    root = _repo_root()
    be_dir = os.path.join(root, "changepreneurship-backend")
    if not os.path.isdir(be_dir):
        return (
            _skipped_result(
                "ruff",
                "ruff (Python)",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: changepreneurship-backend directory not found.",
            ),
            None,
        )

    cmd = _resolve_py_tool("ruff", be_dir)
    if not cmd:
        return (
            _skipped_result(
                "ruff",
                "ruff (Python)",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: ruff / uvx binary not found.",
            ),
            None,
        )

    heal_action = None
    if auto_heal:
        fix_code, _, _ = _run_cmd(
            [*cmd, "check", "--select", "E,F", "--fix", "src"],
            cwd=be_dir,
            timeout=45,
        )
        heal_action = SelfHealAction(
            tool="ruff",
            target="changepreneurship-backend/src",
            action_type="autofix",
            description="Applied Ruff automated lint repairs on Python src/.",
            status="applied" if fix_code in (0, 1) else "failed",
        )

    code, out, err = _run_cmd(
        [*cmd, "check", "--select", "E,F", "--output-format", "json", "src"],
        cwd=be_dir,
        timeout=45,
    )
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_UVX_MARKERS):
        return (
            _skipped_result(
                "ruff",
                "ruff (Python)",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: ruff not installed or cached.",
                raw_output=raw,
            ),
            None,
        )
    if code < 0:
        return (
            _failed_result(
                "ruff",
                "ruff (Python)",
                ScannerCategory.CODE_QUALITY,
                start,
                f"Ruff failed to execute (exit {code}).",
                raw_output=raw,
                healed=bool(heal_action and heal_action.status == "applied"),
            ),
            heal_action,
        )

    try:
        diagnostics = json.loads(out) if out.strip() else []
        if not isinstance(diagnostics, list):
            raise TypeError("Expected JSON list")
        issues = len(diagnostics)
    except (json.JSONDecodeError, ValueError, TypeError):
        return (
            _failed_result(
                "ruff",
                "ruff (Python)",
                ScannerCategory.CODE_QUALITY,
                start,
                f"Ruff produced unparseable output (exit {code}).",
                raw_output=raw[:2000],
                healed=bool(heal_action and heal_action.status == "applied"),
            ),
            heal_action,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    status = (
        ScannerStatus.PASSED
        if code == 0 and issues == 0
        else ScannerStatus.WARNING
    )
    return (
        ScannerResult(
            id="ruff",
            name="ruff (Python)",
            category=ScannerCategory.CODE_QUALITY,
            status=status,
            duration_ms=duration_ms,
            summary="Python core syntax and imports clean (0 Ruff E/F findings)."
            if status == ScannerStatus.PASSED
            else f"Ruff reported {issues} item(s) in src/.",
            issues_count=issues if issues > 0 or status == ScannerStatus.PASSED else 1,
            raw_output=raw[:2000],
            healed=bool(heal_action and heal_action.status == "applied"),
        ),
        heal_action,
    )


# 9. mypy
def scan_mypy() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    be_dir = os.path.join(root, "changepreneurship-backend")
    if not os.path.isdir(be_dir):
        return _skipped_result(
            "mypy",
            "mypy (Static Type Checker)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: changepreneurship-backend directory not found.",
        )

    cmd = _resolve_py_tool("mypy", be_dir)
    if not cmd:
        return _skipped_result(
            "mypy",
            "mypy (Static Type Checker)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: mypy / uvx binary not found.",
        )

    code, out, err = _run_cmd(
        [*cmd, "src", "--ignore-missing-imports", "--no-error-summary"],
        cwd=be_dir,
        timeout=60,
    )
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_UVX_MARKERS):
        return _skipped_result(
            "mypy",
            "mypy (Static Type Checker)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: mypy not installed or cached.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "mypy",
            "mypy (Static Type Checker)",
            ScannerCategory.CODE_QUALITY,
            start,
            f"mypy failed to execute (exit {code}).",
            raw_output=raw,
        )

    error_lines = [ln for ln in out.splitlines() if ": error:" in ln]
    issues = len(error_lines)
    if code != 0 and issues == 0:
        return _failed_result(
            "mypy",
            "mypy (Static Type Checker)",
            ScannerCategory.CODE_QUALITY,
            start,
            f"mypy exited with code {code} without standard diagnostics.",
            raw_output=raw[:2000],
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    status = ScannerStatus.PASSED if code == 0 and issues == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="mypy",
        name="mypy (Static Type Checker)",
        category=ScannerCategory.CODE_QUALITY,
        status=status,
        duration_ms=duration_ms,
        summary="mypy static type analysis passed across backend src/ (0 type errors)."
        if status == ScannerStatus.PASSED
        else f"mypy static type analysis reported {issues} type error(s) in backend src/.",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 10. jscpd
def scan_jscpd() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    fe_dir = os.path.join(root, "changepreneurship-enhanced")
    if not os.path.isdir(fe_dir):
        return _skipped_result(
            "jscpd",
            "jscpd (Copy-Paste Detector)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: changepreneurship-enhanced directory not found.",
        )

    cmd = _resolve_fe_tool("jscpd", fe_dir)
    if not cmd:
        return _skipped_result(
            "jscpd",
            "jscpd (Copy-Paste Detector)",
            ScannerCategory.CODE_QUALITY,
            start,
            "tool_unavailable: jscpd / npx binary not found.",
        )

    with tempfile.TemporaryDirectory() as tmpdir:
        code, out, err = _run_cmd(
            [
                *cmd,
                "src/",
                "--threshold",
                "5",
                "--reporters",
                "json",
                "--output",
                tmpdir,
            ],
            cwd=fe_dir,
            timeout=45,
        )
        raw = (out + "\n" + err).strip()
        if code != 0 and _has_marker(raw, _MISSING_NPX_MARKERS):
            return _skipped_result(
                "jscpd",
                "jscpd (Copy-Paste Detector)",
                ScannerCategory.CODE_QUALITY,
                start,
                "tool_unavailable: jscpd package not installed.",
                raw_output=raw,
            )
        if code < 0:
            return _failed_result(
                "jscpd",
                "jscpd (Copy-Paste Detector)",
                ScannerCategory.CODE_QUALITY,
                start,
                f"jscpd failed to execute (exit {code}).",
                raw_output=raw,
            )

        report_path = os.path.join(tmpdir, "jscpd-report.json")
        if not os.path.isfile(report_path):
            return _failed_result(
                "jscpd",
                "jscpd (Copy-Paste Detector)",
                ScannerCategory.CODE_QUALITY,
                start,
                f"jscpd did not emit JSON report (exit {code}).",
                raw_output=raw[:2000],
            )
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                report = json.load(f)
            total = report.get("statistics", {}).get("total", {})
            percentage = float(total.get("percentage", 0.0))
            total_lines = int(total.get("lines", 0))
            clones = int(total.get("clones", len(report.get("duplicates", []))))
        except (OSError, json.JSONDecodeError, ValueError, TypeError):
            return _failed_result(
                "jscpd",
                "jscpd (Copy-Paste Detector)",
                ScannerCategory.CODE_QUALITY,
                start,
                "jscpd JSON report could not be parsed.",
                raw_output=raw[:2000],
            )

    duration_ms = int((time.perf_counter() - start) * 1000)
    exceeded = percentage > 5.0 or code != 0
    status = ScannerStatus.WARNING if exceeded else ScannerStatus.PASSED
    issues = max(1, clones) if exceeded else 0
    return ScannerResult(
        id="jscpd",
        name="jscpd (Copy-Paste Detector)",
        category=ScannerCategory.CODE_QUALITY,
        status=status,
        duration_ms=duration_ms,
        summary=f"Code duplication is {percentage:.2f}% across {total_lines} lines ({clones} clone(s); threshold 5.0%).",
        issues_count=issues,
        raw_output=raw[-1000:],
    )


# 11. squawk
def scan_squawk() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("squawk")
    if not bin_path:
        return _skipped_result(
            "squawk",
            "squawk (PostgreSQL Linter)",
            ScannerCategory.ARCHITECTURE,
            start,
            "tool_unavailable: squawk binary not found in PATH or tools/bin.",
        )

    sql_files: list[str] = []
    for candidate_dir in (
        os.path.join(root, "postgres"),
        os.path.join(root, "changepreneurship-backend", "migrations"),
    ):
        if os.path.isdir(candidate_dir):
            for dirpath, _, filenames in os.walk(candidate_dir):
                for fname in filenames:
                    if fname.endswith(".sql"):
                        sql_files.append(os.path.join(dirpath, fname))

    if not sql_files:
        return _skipped_result(
            "squawk",
            "squawk (PostgreSQL Linter)",
            ScannerCategory.ARCHITECTURE,
            start,
            "No standalone .sql files found in postgres/ or migrations/.",
        )

    code, out, err = _run_cmd([bin_path, *sql_files], cwd=root, timeout=30)
    raw = (out + "\n" + err).strip()
    if code < 0:
        return _failed_result(
            "squawk",
            "squawk (PostgreSQL Linter)",
            ScannerCategory.ARCHITECTURE,
            start,
            f"squawk failed to execute (exit {code}).",
            raw_output=raw,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    issues = 0 if code == 0 else max(1, len(lines))
    status = ScannerStatus.PASSED if code == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="squawk",
        name="squawk (PostgreSQL Linter)",
        category=ScannerCategory.ARCHITECTURE,
        status=status,
        duration_ms=duration_ms,
        summary=f"squawk validated {len(sql_files)} SQL file(s) with 0 violations."
        if code == 0
        else f"squawk reported {issues} issue(s) across {len(sql_files)} SQL file(s).",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 12. dependency-cruiser
def scan_dependency_cruiser() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    fe_dir = os.path.join(root, "changepreneurship-enhanced")
    if not os.path.isdir(fe_dir):
        return _skipped_result(
            "dependency-cruiser",
            "dependency-cruiser",
            ScannerCategory.ARCHITECTURE,
            start,
            "tool_unavailable: changepreneurship-enhanced directory not found.",
        )

    cmd = _resolve_fe_tool("dependency-cruiser", fe_dir)
    if not cmd:
        return _skipped_result(
            "dependency-cruiser",
            "dependency-cruiser",
            ScannerCategory.ARCHITECTURE,
            start,
            "tool_unavailable: dependency-cruiser / npx binary not found.",
        )

    code, out, err = _run_cmd(
        [*cmd, "--no-config", "--output-type", "json", "src/"],
        cwd=fe_dir,
        timeout=45,
    )
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_NPX_MARKERS):
        return _skipped_result(
            "dependency-cruiser",
            "dependency-cruiser",
            ScannerCategory.ARCHITECTURE,
            start,
            "tool_unavailable: dependency-cruiser package not installed.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "dependency-cruiser",
            "dependency-cruiser",
            ScannerCategory.ARCHITECTURE,
            start,
            f"dependency-cruiser failed to execute (exit {code}).",
            raw_output=raw,
        )

    try:
        data = json.loads(out) if out.strip() else {}
        summary_obj = data.get("summary", {})
        violations = summary_obj.get("violations", [])
        if not isinstance(violations, list):
            raise TypeError("Invalid violations payload")
        modules = int(summary_obj.get("totalCruised", 0))
        deps = int(summary_obj.get("totalDependenciesCruised", 0))
    except (json.JSONDecodeError, ValueError, TypeError):
        return _failed_result(
            "dependency-cruiser",
            "dependency-cruiser",
            ScannerCategory.ARCHITECTURE,
            start,
            f"dependency-cruiser produced unparseable output (exit {code}).",
            raw_output=raw[:2000],
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    violation_count = len(violations)
    status = (
        ScannerStatus.PASSED
        if code == 0 and violation_count == 0
        else ScannerStatus.WARNING
    )
    issues = violation_count if status == ScannerStatus.PASSED else max(1, violation_count)
    return ScannerResult(
        id="dependency-cruiser",
        name="dependency-cruiser",
        category=ScannerCategory.ARCHITECTURE,
        status=status,
        duration_ms=duration_ms,
        summary=f"{violation_count} dependency violations across {modules} modules and {deps} dependencies cruised.",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 13. hadolint
def scan_hadolint(
    auto_heal: bool = False,
) -> tuple[ScannerResult, SelfHealAction | None]:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("hadolint")
    if not bin_path:
        return (
            _skipped_result(
                "hadolint",
                "hadolint (Dockerfile Linter)",
                ScannerCategory.INFRASTRUCTURE,
                start,
                "tool_unavailable: hadolint binary not found in PATH or tools/bin.",
            ),
            None,
        )

    dockerfile = os.path.join(root, "changepreneurship-backend", "Dockerfile")
    if not os.path.isfile(dockerfile):
        return (
            _skipped_result(
                "hadolint",
                "hadolint (Dockerfile Linter)",
                ScannerCategory.INFRASTRUCTURE,
                start,
                "tool_unavailable: changepreneurship-backend/Dockerfile not found.",
            ),
            None,
        )

    code, out, err = _run_cmd([bin_path, dockerfile], cwd=root, timeout=30)
    raw = (out + "\n" + err).strip()
    if code < 0:
        return (
            _failed_result(
                "hadolint",
                "hadolint (Dockerfile Linter)",
                ScannerCategory.INFRASTRUCTURE,
                start,
                f"hadolint failed to execute (exit {code}).",
                raw_output=raw,
            ),
            None,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    if code == 0 and not lines:
        return (
            ScannerResult(
                id="hadolint",
                name="hadolint (Dockerfile Linter)",
                category=ScannerCategory.INFRASTRUCTURE,
                status=ScannerStatus.PASSED,
                duration_ms=duration_ms,
                summary="hadolint audited backend Dockerfile with 0 findings.",
                issues_count=0,
                raw_output=raw,
                healed=False,
            ),
            None,
        )

    issues = max(1, len(lines))
    status = ScannerStatus.FAILED if not lines else ScannerStatus.WARNING
    return (
        ScannerResult(
            id="hadolint",
            name="hadolint (Dockerfile Linter)",
            category=ScannerCategory.INFRASTRUCTURE,
            status=status,
            duration_ms=duration_ms,
            summary=f"hadolint reported {issues} finding(s) in backend Dockerfile (exit {code}).",
            issues_count=issues,
            raw_output=raw[:2000],
            healed=False,
        ),
        None,
    )


# 14. actionlint
def scan_actionlint() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("actionlint")
    if not bin_path:
        return _skipped_result(
            "actionlint",
            "actionlint (GitHub Actions)",
            ScannerCategory.INFRASTRUCTURE,
            start,
            "tool_unavailable: actionlint binary not found in PATH or tools/bin.",
        )

    workflows_dir = os.path.join(root, ".github", "workflows")
    if not os.path.isdir(workflows_dir):
        return _skipped_result(
            "actionlint",
            "actionlint (GitHub Actions)",
            ScannerCategory.INFRASTRUCTURE,
            start,
            "tool_unavailable: .github/workflows directory not found.",
        )

    code, out, err = _run_cmd([bin_path, "-color=false"], cwd=root, timeout=30)
    raw = (out + "\n" + err).strip()
    if code < 0:
        return _failed_result(
            "actionlint",
            "actionlint (GitHub Actions)",
            ScannerCategory.INFRASTRUCTURE,
            start,
            f"actionlint failed to execute (exit {code}).",
            raw_output=raw,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    issues = 0 if code == 0 and not lines else max(1, len(lines))
    status = ScannerStatus.PASSED if issues == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="actionlint",
        name="actionlint (GitHub Actions)",
        category=ScannerCategory.INFRASTRUCTURE,
        status=status,
        duration_ms=duration_ms,
        summary="All GitHub Actions workflows in .github/workflows/ valid with 0 errors."
        if status == ScannerStatus.PASSED
        else f"actionlint reported {issues} workflow issue(s) (exit {code}).",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 15. govulncheck
def scan_govulncheck() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("govulncheck")
    if not bin_path:
        return _skipped_result(
            "govulncheck",
            "govulncheck",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: govulncheck binary not found in PATH or tools/bin; caddy/ Go module not scanned.",
        )

    caddy_dir, go_files = _find_caddy_go_module(root)
    if not caddy_dir or not go_files:
        return _skipped_result(
            "govulncheck",
            "govulncheck",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: caddy/go.mod and Go sources not found to scan.",
        )

    code, out, err = _run_cmd([bin_path, "./..."], cwd=caddy_dir, timeout=60)
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_GO_MARKERS):
        return _skipped_result(
            "govulncheck",
            "govulncheck",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: go toolchain not available for govulncheck.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "govulncheck",
            "govulncheck",
            ScannerCategory.SECURITY,
            start,
            f"govulncheck failed to execute (exit {code}).",
            raw_output=raw,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    vuln_lines = [ln for ln in out.splitlines() if "Vulnerability #" in ln]
    issues = 0 if code == 0 else max(1, len(vuln_lines))
    status = ScannerStatus.PASSED if code == 0 else ScannerStatus.FAILED
    return ScannerResult(
        id="govulncheck",
        name="govulncheck",
        category=ScannerCategory.SECURITY,
        status=status,
        duration_ms=duration_ms,
        summary="0 Go vulnerabilities detected in caddy/."
        if status == ScannerStatus.PASSED
        else f"govulncheck reported {issues} issue(s) in caddy/ (exit {code}).",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 16. Trivy
def scan_trivy() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("trivy")
    if not bin_path:
        return _skipped_result(
            "trivy",
            "Trivy (Security & Vulnerabilities)",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: trivy binary not found in PATH or tools/bin.",
        )

    code, out, err = _run_cmd(
        [
            bin_path,
            "fs",
            "--scanners",
            "vuln,secret",
            "--severity",
            "HIGH,CRITICAL",
            "--skip-dirs",
            "node_modules",
            "--skip-dirs",
            ".venv",
            "--skip-dirs",
            ".git",
            "--format",
            "json",
            ".",
        ],
        cwd=root,
        timeout=45,
    )
    raw = (out + "\n" + err).strip()
    if code < 0:
        return _failed_result(
            "trivy",
            "Trivy (Security & Vulnerabilities)",
            ScannerCategory.SECURITY,
            start,
            f"Trivy failed to execute (exit {code}).",
            raw_output=raw,
        )

    try:
        data = json.loads(out)
        if not isinstance(data, dict):
            raise TypeError("Expected JSON object")
        vuln_count = 0
        for res in data.get("Results", []):
            vuln_count += len(res.get("Vulnerabilities", []))
            vuln_count += len(res.get("Secrets", []))
    except (json.JSONDecodeError, ValueError, TypeError):
        return _failed_result(
            "trivy",
            "Trivy (Security & Vulnerabilities)",
            ScannerCategory.SECURITY,
            start,
            f"Trivy JSON output could not be parsed (exit {code}).",
            raw_output=raw[:2000],
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    if code != 0 and vuln_count == 0:
        return _failed_result(
            "trivy",
            "Trivy (Security & Vulnerabilities)",
            ScannerCategory.SECURITY,
            start,
            f"Trivy exited with code {code}.",
            raw_output=raw[:2000],
        )

    status = ScannerStatus.PASSED if vuln_count == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="trivy",
        name="Trivy (Security & Vulnerabilities)",
        category=ScannerCategory.SECURITY,
        status=status,
        duration_ms=duration_ms,
        summary=f"Trivy filesystem and dependency scan complete ({vuln_count} high/critical findings).",
        issues_count=vuln_count,
        raw_output=out[:2000].strip(),
    )


# 17. gosec
def scan_gosec() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("gosec")
    if not bin_path:
        return _skipped_result(
            "gosec",
            "gosec (Go AST Security)",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: gosec binary not found in PATH or tools/bin; caddy/ Go module not scanned.",
        )

    caddy_dir, go_files = _find_caddy_go_module(root)
    if not caddy_dir or not go_files:
        return _skipped_result(
            "gosec",
            "gosec (Go AST Security)",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: caddy/go.mod and Go sources not found to scan.",
        )

    code, out, err = _run_cmd([bin_path, "-fmt=json", "./..."], cwd=caddy_dir, timeout=45)
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_GO_MARKERS):
        return _skipped_result(
            "gosec",
            "gosec (Go AST Security)",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: go toolchain not available for gosec.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "gosec",
            "gosec (Go AST Security)",
            ScannerCategory.SECURITY,
            start,
            f"gosec failed to execute (exit {code}).",
            raw_output=raw,
        )

    try:
        data = json.loads(out)
        if not isinstance(data, dict):
            raise TypeError("Expected JSON object")
        issues_list = data.get("Issues", [])
        issues = len(issues_list) if isinstance(issues_list, list) else 0
    except (json.JSONDecodeError, ValueError, TypeError):
        return _failed_result(
            "gosec",
            "gosec (Go AST Security)",
            ScannerCategory.SECURITY,
            start,
            f"gosec JSON output could not be parsed (exit {code}).",
            raw_output=raw[:2000],
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    if code != 0 and issues == 0:
        return _failed_result(
            "gosec",
            "gosec (Go AST Security)",
            ScannerCategory.SECURITY,
            start,
            f"gosec exited with code {code}.",
            raw_output=raw[:2000],
        )

    status = ScannerStatus.PASSED if issues == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="gosec",
        name="gosec (Go AST Security)",
        category=ScannerCategory.SECURITY,
        status=status,
        duration_ms=duration_ms,
        summary=f"gosec scanned caddy/ ({len(go_files)} Go file(s)): {issues} security findings.",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 18. Semgrep
def scan_semgrep() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("semgrep")
    if not bin_path:
        return _skipped_result(
            "semgrep",
            "Semgrep (SAST)",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: semgrep binary not found in PATH or tools/bin.",
        )

    targets = [
        rel
        for rel in ("changepreneurship-backend/src", "changepreneurship-enhanced/src")
        if os.path.isdir(os.path.join(root, rel))
    ]
    if not targets:
        return _skipped_result(
            "semgrep",
            "Semgrep (SAST)",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: no backend/frontend src directories found to scan.",
        )

    code, out, err = _run_cmd(
        [bin_path, "scan", "--config", "auto", "--json", *targets],
        cwd=root,
        timeout=60,
    )
    raw = (out + "\n" + err).strip()
    if code < 0:
        return _failed_result(
            "semgrep",
            "Semgrep (SAST)",
            ScannerCategory.SECURITY,
            start,
            f"Semgrep failed to execute (exit {code}).",
            raw_output=raw,
        )

    try:
        data = json.loads(out)
        if not isinstance(data, dict):
            raise TypeError("Expected JSON object")
        results_list = data.get("results", [])
        if not isinstance(results_list, list):
            raise TypeError("Expected results list")
        findings_count = len(results_list)
        has_error = any(
            str(item.get("extra", {}).get("severity", "")).upper() == "ERROR"
            for item in results_list
            if isinstance(item, dict)
        )
    except (json.JSONDecodeError, ValueError, TypeError):
        return _failed_result(
            "semgrep",
            "Semgrep (SAST)",
            ScannerCategory.SECURITY,
            start,
            f"Semgrep JSON output could not be parsed (exit {code}).",
            raw_output=raw[:2000],
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    if code != 0 and findings_count == 0:
        return _failed_result(
            "semgrep",
            "Semgrep (SAST)",
            ScannerCategory.SECURITY,
            start,
            f"Semgrep exited with code {code}.",
            raw_output=raw[:2000],
        )

    if findings_count == 0:
        status = ScannerStatus.PASSED
    elif has_error:
        status = ScannerStatus.FAILED
    else:
        status = ScannerStatus.WARNING

    return ScannerResult(
        id="semgrep",
        name="Semgrep (SAST)",
        category=ScannerCategory.SECURITY,
        status=status,
        duration_ms=duration_ms,
        summary=f"Semgrep SAST scan completed: {findings_count} finding(s).",
        issues_count=findings_count,
        raw_output=raw[:2000],
    )


# 19. gitleaks
def scan_gitleaks(
    auto_heal: bool = False,
) -> tuple[ScannerResult, SelfHealAction | None]:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("gitleaks")
    if not bin_path:
        return (
            _skipped_result(
                "gitleaks",
                "gitleaks (Secret Detector)",
                ScannerCategory.SECURITY,
                start,
                "tool_unavailable: gitleaks binary not found in PATH or tools/bin.",
            ),
            None,
        )

    code, out, err = _run_cmd(
        [bin_path, "detect", "--source", root, "--no-git", "--exit-code", "1"],
        cwd=root,
        timeout=45,
    )
    raw = (out + "\n" + err).strip()
    if code < 0 or code not in (0, 1):
        return (
            _failed_result(
                "gitleaks",
                "gitleaks (Secret Detector)",
                ScannerCategory.SECURITY,
                start,
                f"gitleaks failed to execute (exit {code}).",
                raw_output=raw[:2000],
            ),
            None,
        )

    leaks = 0
    for line in raw.splitlines():
        if "leaks found:" in line.lower():
            match = re.search(r"leaks found:\s*(\d+)", line, re.IGNORECASE)
            if match:
                leaks = int(match.group(1))
                break

    if code == 1 and leaks == 0:
        leaks = 1

    duration_ms = int((time.perf_counter() - start) * 1000)
    status = ScannerStatus.PASSED if code == 0 and leaks == 0 else ScannerStatus.FAILED
    return (
        ScannerResult(
            id="gitleaks",
            name="gitleaks (Secret Detector)",
            category=ScannerCategory.SECURITY,
            status=status,
            duration_ms=duration_ms,
            summary="gitleaks secret scan passed: 0 leaks detected."
            if status == ScannerStatus.PASSED
            else f"gitleaks detected {leaks} secret leak(s).",
            issues_count=leaks,
            raw_output=raw[:2000],
            healed=False,
        ),
        None,
    )


# 20. OSV-Scanner
def scan_osv_scanner() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("osv-scanner")
    if not bin_path:
        return _skipped_result(
            "osv-scanner",
            "OSV-Scanner (Google Vulnerability DB)",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: osv-scanner binary not found in PATH or tools/bin.",
        )

    code, out, err = _run_cmd(
        [bin_path, "scan", "--format", "json", "-r", root],
        cwd=root,
        timeout=60,
    )
    raw = (out + "\n" + err).strip()
    if code < 0:
        return _failed_result(
            "osv-scanner",
            "OSV-Scanner (Google Vulnerability DB)",
            ScannerCategory.SECURITY,
            start,
            f"osv-scanner failed to execute (exit {code}).",
            raw_output=raw,
        )

    try:
        data = json.loads(out)
        if not isinstance(data, dict):
            raise TypeError("Expected JSON object")
        vuln_count = 0
        for res in data.get("results", []):
            for pkg in res.get("packages", []):
                vuln_count += len(pkg.get("vulnerabilities", []))
    except (json.JSONDecodeError, ValueError, TypeError):
        return _failed_result(
            "osv-scanner",
            "OSV-Scanner (Google Vulnerability DB)",
            ScannerCategory.SECURITY,
            start,
            f"osv-scanner JSON output could not be parsed (exit {code}).",
            raw_output=raw[:2000],
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    if code != 0 and vuln_count == 0:
        return _failed_result(
            "osv-scanner",
            "OSV-Scanner (Google Vulnerability DB)",
            ScannerCategory.SECURITY,
            start,
            f"osv-scanner exited with code {code}.",
            raw_output=raw[:2000],
        )

    status = ScannerStatus.PASSED if vuln_count == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="osv-scanner",
        name="OSV-Scanner (Google Vulnerability DB)",
        category=ScannerCategory.SECURITY,
        status=status,
        duration_ms=duration_ms,
        summary=f"OSV-Scanner completed: {vuln_count} known vulnerability/vulnerabilities found.",
        issues_count=vuln_count,
        raw_output=raw[:2000],
    )


# 21. npm audit
def scan_npm_audit() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    fe_dir = os.path.join(root, "changepreneurship-enhanced")
    if not os.path.isdir(fe_dir):
        return _skipped_result(
            "npm-audit",
            "npm / pnpm audit",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: changepreneurship-enhanced directory not found.",
        )

    pnpm_bin = shutil.which("pnpm") or shutil.which("pnpm.cmd")
    if not pnpm_bin:
        return _skipped_result(
            "npm-audit",
            "npm / pnpm audit",
            ScannerCategory.SECURITY,
            start,
            "tool_unavailable: pnpm binary not found in PATH.",
        )

    code, out, err = _run_cmd(
        [pnpm_bin, "audit", "--prod", "--json"], cwd=fe_dir, timeout=45
    )
    raw = (out + "\n" + err).strip()
    if code < 0:
        return _failed_result(
            "npm-audit",
            "npm / pnpm audit",
            ScannerCategory.SECURITY,
            start,
            f"pnpm audit failed to execute (exit {code}).",
            raw_output=raw[:2000],
        )

    try:
        data = json.loads(out)
        if not isinstance(data, dict):
            raise TypeError("Expected JSON object")
        vulns = data.get("metadata", {}).get("vulnerabilities", {})
        advisories = data.get("advisories", {})
        low = int(vulns.get("low", 0))
        moderate = int(vulns.get("moderate", 0))
        high = int(vulns.get("high", 0))
        critical = int(vulns.get("critical", 0))
        total = low + moderate + high + critical
        if total == 0 and isinstance(advisories, dict) and advisories:
            total = len(advisories)
    except (json.JSONDecodeError, ValueError, TypeError):
        return _failed_result(
            "npm-audit",
            "npm / pnpm audit",
            ScannerCategory.SECURITY,
            start,
            f"pnpm audit JSON output could not be parsed (exit {code}).",
            raw_output=raw[:2000],
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    if high + critical > 0:
        status = ScannerStatus.FAILED
    elif total > 0 or code != 0:
        status = ScannerStatus.WARNING
    else:
        status = ScannerStatus.PASSED

    issues = total if total > 0 or status == ScannerStatus.PASSED else 1
    return ScannerResult(
        id="npm-audit",
        name="npm / pnpm audit",
        category=ScannerCategory.SECURITY,
        status=status,
        duration_ms=duration_ms,
        summary="0 production vulnerabilities found in frontend dependencies."
        if status == ScannerStatus.PASSED
        else f"pnpm audit --prod reported {total} vulnerabilities (critical={critical}, high={high}, moderate={moderate}, low={low}).",
        issues_count=issues,
        raw_output=raw[:2000],
    )


# 22. go-licenses
def scan_go_licenses() -> ScannerResult:
    start = time.perf_counter()
    root = _repo_root()
    bin_path = _resolve_binary("go-licenses")
    if not bin_path:
        return _skipped_result(
            "go-licenses",
            "go-licenses (License Compliance)",
            ScannerCategory.ARCHITECTURE,
            start,
            "tool_unavailable: go-licenses binary not found in PATH or tools/bin; caddy/ Go module not scanned.",
        )

    caddy_dir, go_files = _find_caddy_go_module(root)
    if not caddy_dir or not go_files:
        return _skipped_result(
            "go-licenses",
            "go-licenses (License Compliance)",
            ScannerCategory.ARCHITECTURE,
            start,
            "tool_unavailable: caddy/go.mod and Go sources not found to scan.",
        )

    code, out, err = _run_cmd([bin_path, "check", "./..."], cwd=caddy_dir, timeout=45)
    raw = (out + "\n" + err).strip()
    if code != 0 and _has_marker(raw, _MISSING_GO_MARKERS):
        return _skipped_result(
            "go-licenses",
            "go-licenses (License Compliance)",
            ScannerCategory.ARCHITECTURE,
            start,
            "tool_unavailable: go toolchain not available for go-licenses.",
            raw_output=raw,
        )
    if code < 0:
        return _failed_result(
            "go-licenses",
            "go-licenses (License Compliance)",
            ScannerCategory.ARCHITECTURE,
            start,
            f"go-licenses failed to execute (exit {code}).",
            raw_output=raw,
        )

    duration_ms = int((time.perf_counter() - start) * 1000)
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    issues = 0 if code == 0 else max(1, len(lines))
    status = ScannerStatus.PASSED if code == 0 else ScannerStatus.WARNING
    return ScannerResult(
        id="go-licenses",
        name="go-licenses (License Compliance)",
        category=ScannerCategory.ARCHITECTURE,
        status=status,
        duration_ms=duration_ms,
        summary="go-licenses verified caddy/ dependencies against license policy (0 violations)."
        if status == ScannerStatus.PASSED
        else f"go-licenses reported {issues} license compliance issue(s) in caddy/ (exit {code}).",
        issues_count=issues,
        raw_output=raw[:2000],
    )


def run_all_code_scanners(
    auto_heal: bool = False,
) -> tuple[list[ScannerResult], list[SelfHealAction]]:
    """Execute all 22 code scanners and apply self-healing if requested."""
    results: list[ScannerResult] = []
    heal_actions: list[SelfHealAction] = []

    # 1. golangci-lint
    results.append(scan_golangci_lint(auto_heal=auto_heal))

    # 2. deadcode
    results.append(scan_deadcode())

    # 3. gofumpt
    res_gofumpt, heal_gofumpt = scan_gofumpt(auto_heal=auto_heal)
    results.append(res_gofumpt)
    if heal_gofumpt:
        heal_actions.append(heal_gofumpt)

    # 4. ESLint
    res_eslint, heal_eslint = scan_eslint(auto_heal=auto_heal)
    results.append(res_eslint)
    if heal_eslint:
        heal_actions.append(heal_eslint)

    # 5. Prettier
    res_prettier, heal_prettier = scan_prettier(auto_heal=auto_heal)
    results.append(res_prettier)
    if heal_prettier:
        heal_actions.append(heal_prettier)

    # 6. TypeScript strict
    results.append(scan_typescript_strict())

    # 7. knip
    res_knip, heal_knip = scan_knip(auto_heal=auto_heal)
    results.append(res_knip)
    if heal_knip:
        heal_actions.append(heal_knip)

    # 8. ruff
    res_ruff, heal_ruff = scan_ruff(auto_heal=auto_heal)
    results.append(res_ruff)
    if heal_ruff:
        heal_actions.append(heal_ruff)

    # 9. mypy
    results.append(scan_mypy())

    # 10. jscpd
    results.append(scan_jscpd())

    # 11. squawk
    results.append(scan_squawk())

    # 12. dependency-cruiser
    results.append(scan_dependency_cruiser())

    # 13. hadolint
    res_hado, heal_hado = scan_hadolint(auto_heal=auto_heal)
    results.append(res_hado)
    if heal_hado:
        heal_actions.append(heal_hado)

    # 14. actionlint
    results.append(scan_actionlint())

    # 15. govulncheck
    results.append(scan_govulncheck())

    # 16. Trivy
    results.append(scan_trivy())

    # 17. gosec
    results.append(scan_gosec())

    # 18. Semgrep
    results.append(scan_semgrep())

    # 19. gitleaks
    res_git, heal_git = scan_gitleaks(auto_heal=auto_heal)
    results.append(res_git)
    if heal_git:
        heal_actions.append(heal_git)

    # 20. OSV-Scanner
    results.append(scan_osv_scanner())

    # 21. npm audit
    results.append(scan_npm_audit())

    # 22. go-licenses
    results.append(scan_go_licenses())

    return results, heal_actions
