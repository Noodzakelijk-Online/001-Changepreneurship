"""Diagnostics source and writable reports have separate explicit boundaries."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import stat


def source_root() -> Path | None:
    configured = os.getenv("DIAGNOSTICS_SOURCE_ROOT")
    candidate = Path(configured) if configured else Path(__file__).resolve().parents[4]
    if not candidate.is_absolute():
        return None
    candidate = candidate.resolve()
    # A runtime-only Docker image is not a source checkout. Never scan `/`.
    if candidate == Path(candidate.anchor):
        return None
    if all((candidate / directory / "src").is_dir() for directory in (
        "changepreneurship-backend", "changepreneurship-enhanced",
    )):
        return candidate
    return None


def report_directory() -> Path:
    configured = os.getenv("DIAGNOSTICS_REPORT_DIR")
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            raise ValueError("DIAGNOSTICS_REPORT_DIR must be absolute")
    else:
        identity = os.getuid() if hasattr(os, "getuid") else "operator"
        path = Path(tempfile.gettempdir()) / f"changepreneurship-diagnostics-{identity}"
    if path.is_symlink():
        raise PermissionError("Diagnostics report directory must not be a symlink")
    root = source_root()
    path = path.resolve()
    if root is not None and (path == root or root in path.parents):
        raise ValueError("Diagnostics reports must be outside the source checkout")
    if path.exists():
        info = path.stat()
        if not stat.S_ISDIR(info.st_mode):
            raise PermissionError("Diagnostics report path must be a directory")
        if os.name == "posix" and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077):
            raise PermissionError("Diagnostics reports require a private operator-owned directory (0700)")
    return path
