"""Read-only adapters for installed tools. Missing/unsupported work never passes.

No package runner, configuration generation, source repair or provider call is
performed here. An adapter must execute successfully (and parse its structured
report, when required) before it can report PASSED.
"""
from __future__ import annotations

from contextvars import ContextVar
import json
import os
from pathlib import Path
import selectors
import signal
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone

from .layout import source_root
from .models import ScannerCategory as Category, ScannerResult, ScannerStatus as Status, SelfHealAction


def _repo_root() -> str | None:
    root = source_root()
    return str(root) if root else None


_RUN_DEADLINE = ContextVar("diagnostics_deadline", default=None)


def _run_cmd(cmd: list[str], cwd: str | None = None, timeout: int = 45) -> tuple[int, str, str]:
    """Supervise a POSIX process group with bounded time and pipe output.

    Windows execution stays unavailable until an equivalent job-object worker
    exists. Neither package downloads nor a shell are started by this runner.
    """
    if os.name != "posix":
        return -2, "", "Bounded process supervision is unavailable on this platform."
    deadline = min(time.monotonic() + timeout, _RUN_DEADLINE.get() or float("inf"))
    if time.monotonic() >= deadline:
        return -1, "", "Diagnostics run deadline reached."
    proc = None
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                shell=False, start_new_session=True)
        output = {"stdout": bytearray(), "stderr": bytearray()}
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ, "stdout")
            selector.register(proc.stderr, selectors.EVENT_READ, "stderr")
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(cmd, timeout)
                for key, _events in selector.select(min(remaining, .1)):
                    chunk = os.read(key.fileobj.fileno(), 8192)
                    if not chunk:
                        selector.unregister(key.fileobj)
                    elif len(output[key.data]) + len(chunk) > 65536:
                        return -3, "", "Tool exceeded the bounded output limit."
                    else:
                        output[key.data].extend(chunk)
        code = proc.wait(timeout=max(.001, deadline - time.monotonic()))
        return code, output["stdout"].decode("utf-8", "replace"), output["stderr"].decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -1, "", "Tool timed out."
    except (OSError, ValueError):
        return -2, "", "Tool could not be executed."
    finally:
        if proc is not None:
            # Tool children must not survive a timeout, output overflow, or
            # normal parent exit. This group contains only the launched tool.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=2)
            proc.stdout.close()
            proc.stderr.close()


def _unavailable(tool, category, reason, status=Status.UNAVAILABLE):
    return ScannerResult(tool, tool, category, status, 0, reason, issues_count=None)


def _executable(tool: str, cwd: Path, root: Path) -> str | None:
    suffix = ".cmd" if os.name == "nt" else ""
    binary_suffix = ".exe" if os.name == "nt" else ""
    for candidate in (cwd / "node_modules" / ".bin" / (tool + suffix),
                      root / "tools" / "bin" / (tool + binary_suffix)):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return shutil.which(tool)


def _count_report(tool: str, output: str) -> int | None:
    data = json.loads(output)
    if tool in {"hadolint", "gitleaks"}:
        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            raise ValueError("Expected findings list")
        return len(data)
    if not isinstance(data, dict) or data.get("error"):
        raise ValueError("Invalid report")
    if tool == "trivy":
        if (data.get("SchemaVersion") != 2
                or not isinstance(data.get("ArtifactName"), str) or not data["ArtifactName"].strip()
                or not isinstance(data.get("ArtifactType"), str) or not data["ArtifactType"].strip()
                or "Results" not in data):
            raise ValueError("Unsupported Trivy schema")
        results = data.get("Results")
        if results is None or results == []:
            return None  # No scanned target: not an applicable security pass.
        if not isinstance(results, list):
            raise ValueError("Invalid results")
        count = 0
        for result in results:
            if not isinstance(result, dict) or not isinstance(result.get("Target"), str) or not result["Target"].strip():
                raise ValueError("Invalid result")
            for field in ("Vulnerabilities", "Secrets"):
                findings = result.get(field)
                if findings is None:
                    findings = []
                if not isinstance(findings, list) or not all(isinstance(item, dict) for item in findings):
                    raise ValueError("Invalid findings")
                count += len(findings)
        return count
    if tool == "semgrep":
        if not isinstance(data.get("results"), list) or not isinstance(data.get("errors"), list):
            raise ValueError("Invalid Semgrep report")
        if data["errors"]:
            raise ValueError("Semgrep could not complete the scan")
        return len(data["results"])
    if tool == "npm-audit":
        counts = data["metadata"]["vulnerabilities"]
        if not isinstance(counts, dict):
            raise ValueError("Invalid vulnerability counts")
        if "total" in counts:
            values = [counts["total"]]
        else:
            values = [counts[key] for key in ("info", "low", "moderate", "high", "critical")]
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Invalid vulnerability counts")
        return sum(values)
    raise ValueError("No report parser")


def _scan(tool, category, executable, args, location="", structured=False, report_file=False):
    root_value = _repo_root()
    if not root_value:
        return _unavailable(tool, category, "A complete diagnostics source checkout is not configured.")
    root = Path(root_value)
    cwd = root / location
    if not cwd.is_dir():
        return _unavailable(tool, category, "Required source directory is unavailable.")
    binary = _executable(executable, cwd, root)
    if not binary:
        return _unavailable(tool, category, "Tool is not installed; no download was attempted.")
    started = time.perf_counter()
    # Gitleaks reports go into an isolated scratch directory, never source.
    with tempfile.TemporaryDirectory(prefix="diagnostics-tool-") as scratch:
        command = [binary, *args]
        if report_file:
            path = Path(scratch) / "report.json"
            command.extend(["--report-path", str(path)])
        code, output, _error = _run_cmd(command, cwd=str(cwd))
        if report_file:
            try:
                with path.open("r", encoding="utf-8") as handle:
                    output = handle.read(65537)
                if len(output) > 65536:
                    output = ""  # Truncation must never become zero findings.
            except OSError:
                output = ""
    result = ScannerResult(
        tool, tool, category, Status.UNAVAILABLE if code < 0 else Status.FAILED,
        int((time.perf_counter() - started) * 1000),
        "Tool unavailable or timed out." if code < 0 else f"Tool exited with code {code}.",
        issues_count=None, executed_at=datetime.now(timezone.utc).isoformat(), exit_code=code,
    )
    if code < 0:
        return result
    if structured:
        try:
            count = _count_report(tool, output)
        except (ValueError, TypeError, KeyError):
            result.summary = "Tool returned an incomplete or invalid structured report."
            return result
        result.issues_count = count
        if count is None and code == 0:
            result.status = Status.NOT_APPLICABLE
            result.summary = "Tool found no applicable targets; no security pass is established."
        else:
            result.status = Status.PASSED if code == 0 and count == 0 else Status.FAILED
            result.summary = f"Tool exited with code {code}; {count} findings in its report."
    elif code == 0:
        result.status = Status.PASSED
        result.issues_count = 0
        result.summary = "Installed tool completed its read-only check with exit code 0."
    # Raw tool output may contain source credentials or personal data. Store no
    # unredacted tool stdout/stderr in API/history; counts and exit status suffice.
    return result


def _go(tool, category):
    root = _repo_root()
    if not root:
        return _unavailable(tool, category, "Source checkout is unavailable.")
    has_go = False
    for directory, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs if name not in {
            ".git", "node_modules", ".venv", "vendor", "recovery", "dist", "build",
        }]
        if any(name.endswith(".go") for name in files):
            has_go = True
            break
    return _unavailable(tool, category,
        "Go adapter has no configured execution contract." if has_go else "No applicable Go source files.",
        Status.UNAVAILABLE if has_go else Status.NOT_APPLICABLE)


def _review(result, requested):
    return result, (SelfHealAction(
        tool=result.id, target="source", action_type="review",
        description="No source changes applied. Repairs require a separately reviewed operator workflow.",
        status="requires_review",
    ) if requested else None)


def scan_golangci_lint(auto_heal=False):
    return _go("golangci-lint", Category.CODE_QUALITY)


def scan_deadcode():
    return _go("deadcode", Category.CODE_QUALITY)


def scan_gofumpt(auto_heal=False):
    return _review(_go("gofumpt", Category.CODE_QUALITY), auto_heal)


def scan_eslint(auto_heal=False):
    return _review(_scan("eslint", Category.CODE_QUALITY, "eslint", [".", "--no-cache"],
                         "changepreneurship-enhanced"), auto_heal)


def scan_prettier(auto_heal=False):
    return _review(_scan("prettier", Category.CODE_QUALITY, "prettier", ["--check", "src"],
                         "changepreneurship-enhanced"), auto_heal)


def scan_typescript_strict():
    return _scan("typescript-strict", Category.CODE_QUALITY, "tsc",
                 ["--noEmit", "--incremental", "false", "-p", "jsconfig.json"], "changepreneurship-enhanced")


def scan_knip(auto_heal=False):
    return _review(_scan("knip", Category.ARCHITECTURE, "knip", ["--no-progress"],
                         "changepreneurship-enhanced"), auto_heal)


def scan_ruff(auto_heal=False):
    return _review(_scan("ruff", Category.CODE_QUALITY, "ruff", ["check", "--no-cache", "--select", "E,F", "src"],
                         "changepreneurship-backend"), auto_heal)


def scan_mypy():
    return _scan("mypy", Category.CODE_QUALITY, "mypy",
                 ["src", "--ignore-missing-imports", "--no-error-summary", "--cache-dir", os.devnull],
                 "changepreneurship-backend")


def scan_jscpd():
    return _scan("jscpd", Category.CODE_QUALITY, "jscpd", ["src/", "--threshold", "5", "--reporters", "console"],
                 "changepreneurship-enhanced")


def scan_squawk():
    return _unavailable("squawk", Category.ARCHITECTURE, "SQL generation/validation adapter is not configured.")


def scan_dependency_cruiser():
    return _scan("dependency-cruiser", Category.ARCHITECTURE, "depcruise", ["--no-config", "src/"],
                 "changepreneurship-enhanced")


def scan_hadolint(auto_heal=False):
    return _review(_scan("hadolint", Category.INFRASTRUCTURE, "hadolint",
                         ["--format", "json", "changepreneurship-backend/Dockerfile"], structured=True), auto_heal)


def scan_actionlint():
    return _scan("actionlint", Category.INFRASTRUCTURE, "actionlint", [])


def scan_govulncheck():
    return _go("govulncheck", Category.SECURITY)


def scan_trivy():
    return _scan("trivy", Category.SECURITY, "trivy",
                 ["fs", "--scanners", "vuln,secret", "--skip-db-update", "--skip-java-db-update", "--offline-scan",
                  "--severity", "HIGH,CRITICAL", "--skip-dirs", "node_modules,.venv,.git", "--format", "json", "."],
                 structured=True)


def scan_gosec():
    return _go("gosec", Category.SECURITY)


def scan_semgrep():
    root = _repo_root()
    if not root or not (Path(root) / ".semgrep.yml").is_file():
        return _unavailable("semgrep", Category.SECURITY, "Reviewed local Semgrep rules are not configured.")
    return _scan("semgrep", Category.SECURITY, "semgrep",
                 ["scan", "--config", ".semgrep.yml", "--metrics", "off", "--json", "."], structured=True)


def scan_gitleaks(auto_heal=False):
    return _review(_scan("gitleaks", Category.SECURITY, "gitleaks",
                         ["detect", "--source", ".", "--no-git", "--redact", "--report-format", "json", "--exit-code", "1"],
                         structured=True, report_file=True), auto_heal)


def scan_osv_scanner():
    return _unavailable("osv-scanner", Category.SECURITY, "Offline database and scan contract are not configured.")


def scan_npm_audit():
    # Audit is an explicit network operation. It is unavailable in the bounded,
    # read-only diagnostics worker until a separately approved runner exists.
    return _unavailable("npm-audit", Category.SECURITY, "Network audit requires a separately approved runner.")


def scan_go_licenses():
    return _go("go-licenses", Category.ARCHITECTURE)


def run_all_code_scanners(auto_heal=False):
    results, actions = [], []
    token = _RUN_DEADLINE.set(time.monotonic() + 90)
    try:
        for function in (scan_golangci_lint, scan_deadcode, scan_gofumpt, scan_eslint,
                         scan_prettier, scan_typescript_strict, scan_knip, scan_ruff, scan_mypy,
                         scan_jscpd, scan_squawk, scan_dependency_cruiser, scan_hadolint,
                         scan_actionlint, scan_govulncheck, scan_trivy, scan_gosec, scan_semgrep,
                         scan_gitleaks, scan_osv_scanner, scan_npm_audit, scan_go_licenses):
            # Repairs are intentionally not passed to tools; they cannot mutate source.
            value = function()
            result = value[0] if isinstance(value, tuple) else value
            results.append(result)
            if auto_heal:
                actions.append(_review(result, True)[1])
    finally:
        _RUN_DEADLINE.reset(token)
    return results, actions
