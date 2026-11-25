#!/usr/bin/env python3
"""Inspect or restore a Changepreneurship volume archive.

The helper supports legacy Windows DPAPI archives and portable AES-256-GCM
archives. Portable archives require both XOR key-share files. Restore always
targets a new Docker volume; an existing volume is never overwritten.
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

try:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:  # Legacy DPAPI archives need only the standard library.
    InvalidTag = None  # type: ignore[assignment,misc]
    AESGCM = None  # type: ignore[assignment,misc]


MAGIC = b"CP-DPAPI-VOLUME-ARCHIVE\x00\x01"
PORTABLE_MAGIC = b"CP-AESGCM-VOLUME-ARCHIVE\x00\x01"
PORTABLE_AAD = b"Changepreneurship/local-volume-archive/aes-gcm/v1"
AES_GCM_NONCE_SIZE = 12
AES_GCM_TAG_SIZE = 16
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


def _parse_plaintext(plain: bytes) -> tuple[dict[str, Any], bytes, list[tarfile.TarInfo]]:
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


def _read_key_share(value: str) -> bytes:
    normalized = value.strip()
    if not re.fullmatch(r"[0-9a-fA-F]{64}", normalized):
        raise ValueError("Each portable key-share file must contain exactly 64 hexadecimal characters.")
    return bytes.fromhex(normalized)


def _reconstruct_key(share_a: str, share_b: str) -> bytes:
    first = _read_key_share(share_a)
    second = _read_key_share(share_b)
    return bytes(left ^ right for left, right in zip(first, second, strict=True))


def _decrypt_portable_payload(encrypted: bytes, share_a: str, share_b: str) -> bytes:
    if AESGCM is None:
        raise RuntimeError(
            "Portable AES-GCM restore requires cryptography; install "
            "scripts/requirements-local-volume-archive.txt."
        )
    minimum_length = len(PORTABLE_MAGIC) + AES_GCM_NONCE_SIZE + AES_GCM_TAG_SIZE
    if not encrypted.startswith(PORTABLE_MAGIC) or len(encrypted) < minimum_length:
        raise ValueError("The portable archive header is invalid or truncated.")

    key = _reconstruct_key(share_a, share_b)
    nonce_start = len(PORTABLE_MAGIC)
    nonce_end = nonce_start + AES_GCM_NONCE_SIZE
    try:
        return AESGCM(key).decrypt(nonce=encrypted[nonce_start:nonce_end], data=encrypted[nonce_end:], associated_data=PORTABLE_AAD)
    except InvalidTag as exc:
        raise ValueError("The key shares do not match this archive or its authentication check failed.") from exc


def _open_archive_bytes(
    encrypted: bytes,
    share_a: str | None = None,
    share_b: str | None = None,
) -> tuple[dict[str, Any], bytes, list[tarfile.TarInfo]]:
    if encrypted.startswith(PORTABLE_MAGIC):
        if share_a is None or share_b is None:
            raise ValueError("Portable AES-GCM archives require both --key-share-a and --key-share-b.")
        plain = _decrypt_portable_payload(encrypted, share_a, share_b)
    else:
        if share_a is not None or share_b is not None:
            raise ValueError("Key-share files apply only to portable AES-GCM archives.")
        plain = _dpapi_unprotect(encrypted)
    return _parse_plaintext(plain)


def _open_archive(
    path: Path,
    share_a: str | None = None,
    share_b: str | None = None,
) -> tuple[dict[str, Any], bytes, list[tarfile.TarInfo]]:
    return _open_archive_bytes(path.read_bytes(), share_a, share_b)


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


def _redis_uses_appendonly(members: list[tarfile.TarInfo]) -> bool:
    files = {PurePosixPath(member.name) for member in members if member.isfile()}
    manifest = PurePosixPath("appendonlydir/appendonly.aof.manifest")
    if manifest in files:
        return True
    if any(path.parent == manifest.parent and path.name.startswith("appendonly.aof.") for path in files):
        raise ValueError("The Redis archive contains AOF files without their manifest.")
    return PurePosixPath("appendonly.aof") in files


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
        appendonly = "yes" if _redis_uses_appendonly(members) else "no"
        command.extend(
            [
                image, "redis-server", "--bind", "127.0.0.1", "--protected-mode", "yes", "--port", "6379",
                "--appendonly", appendonly,
            ]
        )
        if appendonly == "yes":
            command.extend(["--aof-load-truncated", "no"])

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
            ["docker", "rm", "--volumes", service],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )

    if not ready:
        raise RuntimeError(f"The isolated {metadata['kind']} restore did not become ready.")


def _restore(
    path: Path,
    volume: str,
    timeout: int,
    share_a: str | None = None,
    share_b: str | None = None,
) -> tuple[dict[str, Any], list[tarfile.TarInfo]]:
    if not VOLUME_NAME_RE.fullmatch(volume):
        raise ValueError("The target Docker volume name is invalid.")
    if _volume_exists(volume):
        raise ValueError("The target Docker volume already exists; refusing to overwrite it.")

    metadata, archive, members = _open_archive(path, share_a, share_b)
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
    parser.add_argument("archive", type=Path, help="DPAPI-protected or portable AES-GCM archive")
    parser.add_argument("--volume", help="new target Docker volume name for restore mode")
    parser.add_argument("--timeout", type=int, default=180, help="Docker command timeout in seconds")
    parser.add_argument("--key-share-a", type=Path, help="local file containing portable recovery key share A")
    parser.add_argument("--key-share-b", type=Path, help="local file containing portable recovery key share B")
    args = parser.parse_args()

    try:
        if bool(args.key_share_a) != bool(args.key_share_b):
            parser.error("portable restore requires both --key-share-a and --key-share-b")
        share_a = args.key_share_a.read_text(encoding="ascii") if args.key_share_a else None
        share_b = args.key_share_b.read_text(encoding="ascii") if args.key_share_b else None

        if args.mode == "inspect":
            metadata, encrypted_archive, members = _open_archive(args.archive, share_a, share_b)
            print(
                json.dumps(
                    {
                        "metadata": metadata,
                        "format": "aes-256-gcm" if args.archive.read_bytes().startswith(PORTABLE_MAGIC) else "windows-dpapi",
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
                metadata, members = _restore(args.archive, volume, args.timeout, share_a, share_b)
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
        metadata, _ = _restore(args.archive, args.volume, args.timeout, share_a, share_b)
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
