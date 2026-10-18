#!/usr/bin/env python3
"""Inspect or restore a Changepreneurship Windows DPAPI volume archive.

The encrypted archive contains a gzip-compressed tar of a Docker volume. It is
protected with Windows DPAPI CurrentUser scope and is decryptable only under the
Windows user profile that created it. Restore always targets a new Docker volume;
an existing volume is never overwritten.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wintypes
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import subprocess
import sys
import tarfile
import time
from typing import Any


MAGIC = b"CP-DPAPI-VOLUME-ARCHIVE\x00\x01"
OPTIONAL_ENTROPY = b"Changepreneurship/local-volume-archive/v1"
DPAPI_UI_FORBIDDEN = 0x1
VOLUME_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
IMAGE_DIGEST_RE = re.compile(r"^.+@sha256:[0-9a-f]{64}$")


class DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


def _input_blob(data: bytes) -> tuple[DataBlob, Any]:
    buffer = (ctypes.c_byte * len(data)).from_buffer_copy(data)
    blob = DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
    return blob, buffer


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    if os.name != "nt":
        raise RuntimeError("DPAPI restore is available only on Windows.")

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DataBlob),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DataBlob),
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    source, source_buffer = _input_blob(ciphertext)
    entropy, entropy_buffer = _input_blob(OPTIONAL_ENTROPY)
    result = DataBlob()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(source),
        None,
        ctypes.byref(entropy),
        None,
        None,
        DPAPI_UI_FORBIDDEN,
        ctypes.byref(result),
    )
    if not ok:
        raise OSError(ctypes.get_last_error(), "Windows DPAPI could not decrypt this archive.")
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        kernel32.LocalFree(result.pbData)


def _safe_archive_members(archive: bytes) -> list[tarfile.TarInfo]:
    if not archive.startswith(b"\x1f\x8b"):
        raise ValueError("The decrypted payload is not a gzip archive.")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        members = tar.getmembers()
    if not members:
        raise ValueError("The decrypted volume archive is empty.")

    for member in members:
        path = PurePosixPath(member.name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("The archive contains an unsafe path.")
        if member.issym() or member.islnk():
            target = PurePosixPath(member.linkname)
            if target.is_absolute() or ".." in target.parts:
                raise ValueError("The archive contains an unsafe link target.")
    return members


def _open_archive(path: Path) -> tuple[dict[str, Any], bytes, list[tarfile.TarInfo]]:
    encrypted = path.read_bytes()
    plain = _dpapi_unprotect(encrypted)
    if not plain.startswith(MAGIC) or len(plain) < len(MAGIC) + 4:
        raise ValueError("The archive header is invalid.")

    offset = len(MAGIC)
    metadata_size = int.from_bytes(plain[offset : offset + 4], "big")
    metadata_start = offset + 4
    metadata_end = metadata_start + metadata_size
    if metadata_size <= 0 or metadata_end > len(plain):
        raise ValueError("The archive metadata length is invalid.")

    metadata = json.loads(plain[metadata_start:metadata_end].decode("utf-8"))
    if metadata.get("schema_version") != 1:
        raise ValueError("This archive schema version is unsupported.")
    if metadata.get("kind") not in {"postgres", "redis"}:
        raise ValueError("The archive service kind is unsupported.")
    image = metadata.get("image", "")
    if not IMAGE_DIGEST_RE.fullmatch(image):
        raise ValueError("The archive does not pin its container image digest.")

    archive = plain[metadata_end:]
    if hashlib.sha256(archive).hexdigest() != metadata.get("archive_sha256"):
        raise ValueError("The decrypted archive checksum does not match.")
    members = _safe_archive_members(archive)
    return metadata, archive, members


def _run(args: list[str], *, timeout: int = 120, data: bytes | None = None) -> bytes:
    try:
        result = subprocess.run(
            args,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Command failed or timed out: {Path(args[0]).name}.") from exc
    if result.returncode != 0:
        raise RuntimeError(f"Command failed: {Path(args[0]).name} (exit {result.returncode}).")
    return result.stdout


def _volume_exists(name: str) -> bool:
    result = subprocess.run(
        ["docker", "volume", "inspect", name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=30,
        check=False,
    )
    return result.returncode == 0


def _postgres_data_path(members: list[tarfile.TarInfo]) -> str:
    candidates: list[PurePosixPath] = []
    for member in members:
        path = PurePosixPath(member.name)
        if path.name == "PG_VERSION" and member.isfile():
            candidates.append(path.parent)
    if not candidates:
        raise ValueError("The PostgreSQL volume has no PG_VERSION file.")

    # PostgreSQL system catalogs also contain PG_VERSION files under base/*;
    # the cluster root is the shallowest matching path.
    root = min(candidates, key=lambda candidate: len(candidate.parts))
    relative = "" if str(root) in {".", ""} else str(root)
    return "/var/lib/postgresql/data" + (f"/{relative}" if relative else "")


def _verify_service(metadata: dict[str, Any], members: list[tarfile.TarInfo], volume: str, timeout: int) -> None:
    image = metadata["image"]
    service = "cp-archive-restore-check-" + secrets.token_hex(5)
    mount_path = "/var/lib/postgresql/data" if metadata["kind"] == "postgres" else "/data"
    command = [
        "docker",
        "run",
        "--detach",
        "--network",
        "none",
        "--name",
        service,
        "--mount",
        f"type=volume,source={volume},target={mount_path}",
    ]

    if metadata["kind"] == "postgres":
        command.extend(["--env", f"PGDATA={_postgres_data_path(members)}", image, "postgres"])
    else:
        command.extend(
            [image, "redis-server", "--bind", "127.0.0.1", "--protected-mode", "yes", "--port", "6379"]
        )

    _run(command, timeout=timeout)
    deadline = time.monotonic() + min(timeout, 120)
    ready = False
    try:
        while time.monotonic() < deadline:
            if metadata["kind"] == "postgres":
                probe = ["docker", "exec", service, "pg_isready", "-q", "-h", "/var/run/postgresql"]
            else:
                probe = ["docker", "exec", service, "redis-cli", "-h", "127.0.0.1", "-p", "6379", "ping"]
            result = subprocess.run(probe, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, check=False)
            if result.returncode == 0 and (metadata["kind"] != "redis" or result.stdout.strip() == b"PONG"):
                ready = True
                break
            time.sleep(1)
    finally:
        subprocess.run(
            ["docker", "stop", "--timeout", "10", service],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
        subprocess.run(
            ["docker", "rm", service],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )

    if not ready:
        raise RuntimeError(f"The isolated {metadata['kind']} restore did not become ready.")


def _restore(path: Path, volume: str, timeout: int) -> tuple[dict[str, Any], list[tarfile.TarInfo]]:
    if not VOLUME_NAME_RE.fullmatch(volume):
        raise ValueError("The target Docker volume name is invalid.")
    if _volume_exists(volume):
        raise ValueError("The target Docker volume already exists; refusing to overwrite it.")

    metadata, archive, members = _open_archive(path)
    created_volume = _run(["docker", "volume", "create", volume], timeout=timeout).decode().strip()
    if created_volume != volume:
        raise RuntimeError("Docker did not create the exact requested target volume.")
    extract = [
        "docker",
        "run",
        "--rm",
        "--interactive",
        "--network",
        "none",
        "--user",
        "0:0",
        "--mount",
        f"type=volume,source={volume},target=/data",
        "--entrypoint",
        "tar",
        metadata["image"],
        "-xzp",
        "-f",
        "-",
        "-C",
        "/data",
    ]
    try:
        _run(extract, timeout=timeout, data=archive)
        _verify_service(metadata, members, volume, timeout)
    except Exception as exc:
        raise RuntimeError(
            f"Restore verification failed; the new volume {volume!r} was retained for diagnosis."
        ) from exc
    return metadata, members


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("inspect", "restore", "verify"))
    parser.add_argument("archive", type=Path, help="DPAPI-protected .tar.gz.dpapi archive")
    parser.add_argument("--volume", help="new target Docker volume name for restore mode")
    parser.add_argument("--timeout", type=int, default=180, help="Docker command timeout in seconds")
    args = parser.parse_args()

    try:
        if args.mode == "inspect":
            metadata, encrypted_archive, members = _open_archive(args.archive)
            print(
                json.dumps(
                    {
                        "metadata": metadata,
                        "encrypted_file_bytes": args.archive.stat().st_size,
                        "encrypted_file_sha256": hashlib.sha256(args.archive.read_bytes()).hexdigest(),
                        "tar_entries": len(members),
                    },
                    indent=2,
                )
            )
            return 0

        if args.mode == "verify":
            volume = "cp-archive-verify-" + secrets.token_hex(6)
            created = False
            try:
                metadata, members = _restore(args.archive, volume, args.timeout)
                created = True
                consumers = subprocess.run(
                    ["docker", "ps", "-a", "--filter", f"volume={volume}", "--format", "{{.Names}}"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
                if consumers.returncode != 0 or consumers.stdout.strip():
                    raise RuntimeError("A container still references the verification volume.")
                _run(["docker", "volume", "rm", volume], timeout=args.timeout)
                created = False
                print(json.dumps({"volume": metadata["volume"], "service": metadata["kind"], "restore": "PASS", "temporary_volume_removed": True}))
                return 0
            except Exception:
                if created or _volume_exists(volume):
                    print(f"Temporary volume retained for inspection: {volume}", file=sys.stderr)
                raise

        if not args.volume:
            parser.error("restore mode requires --volume with a new target name")
        metadata, _ = _restore(args.archive, args.volume, args.timeout)
        print(
            json.dumps(
                {
                    "restored_source_volume": metadata["volume"],
                    "target_volume": args.volume,
                    "service_check": "PASS",
                    "image": metadata["image"],
                }
            )
        )
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
