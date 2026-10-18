#!/usr/bin/env python3
"""Convert verified local DPAPI archives to portable AES-256-GCM archives.

The script decrypts each source archive only in memory, encrypts it immediately,
and writes no plaintext volume data. It stores key share A locally and emits
share B to stdout only when explicitly requested so it can be placed in a
separate private recovery location.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import sys
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from local_volume_archive_restore import (
    AES_GCM_NONCE_SIZE,
    MAGIC,
    PORTABLE_AAD,
    PORTABLE_MAGIC,
    _decrypt_portable_payload,
    _dpapi_unprotect,
    _parse_plaintext,
)


SOURCE_ARCHIVES = (
    "changepreneurship_pgdata.tar.gz.dpapi",
    "changepreneurship-ux-20260912-7bdc86_e2e_postgres_data.tar.gz.dpapi",
    "changepreneurship-ux-20260912-7bdc86_e2e_redis_data.tar.gz.dpapi",
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_new(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(content)


def _source_manifest(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("schema_version") != 1 or value.get("target_branch") != "inspection":
        raise ValueError("The source manifest is not the expected inspection-branch archive manifest.")
    if value.get("encryption", "").find("DPAPI") < 0:
        raise ValueError("The source manifest does not describe Windows DPAPI archives.")
    return value


def create_portable_archives(input_dir: Path, output_dir: Path) -> tuple[dict[str, Any], str]:
    if not input_dir.is_dir():
        raise ValueError("The source archive directory does not exist.")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("The output directory must be new or empty.")
    output_dir.mkdir(parents=True, exist_ok=True)

    source_manifest = _source_manifest(input_dir / "manifest.json")
    expected_by_volume = {
        item["volume"]: item
        for item in source_manifest.get("assets", [])
        if isinstance(item, dict) and item.get("volume")
    }
    if len(expected_by_volume) != len(SOURCE_ARCHIVES):
        raise ValueError("The source manifest does not contain exactly the three expected volumes.")

    prepared: list[tuple[str, bytes, dict[str, Any], bytes, list[Any]]] = []
    for filename in SOURCE_ARCHIVES:
        source_bytes = (input_dir / filename).read_bytes()
        source_hash = _sha256(source_bytes)
        plain = _dpapi_unprotect(source_bytes)
        if not plain.startswith(MAGIC):
            raise ValueError(f"The source archive header is invalid: {filename}")
        metadata, tar_bytes, members = _parse_plaintext(plain)
        expected = expected_by_volume.get(metadata["volume"])
        if not expected or expected.get("sha256") != source_hash:
            raise ValueError(f"The source archive hash does not match its manifest entry: {filename}")
        prepared.append((filename, plain, metadata, tar_bytes, members))

    key = secrets.token_bytes(32)
    share_a = secrets.token_bytes(32)
    share_b = bytes(left ^ right for left, right in zip(key, share_a, strict=True))
    share_a_text = share_a.hex() + "\n"
    share_b_text = share_b.hex()
    _write_new(output_dir / "key-share-a.txt", share_a_text.encode("ascii"))

    aes = AESGCM(key)
    assets: list[dict[str, Any]] = []
    for filename, plain, metadata, tar_bytes, members in prepared:
        nonce = secrets.token_bytes(AES_GCM_NONCE_SIZE)
        portable = PORTABLE_MAGIC + nonce + aes.encrypt(nonce, plain, PORTABLE_AAD)
        output_name = filename.removesuffix(".dpapi") + ".aesgcm"
        _write_new(output_dir / output_name, portable)

        # Authenticate through the same decoder used by the restore helper and
        # verify the original metadata and tar digest before the key leaves RAM.
        restored_plain = _decrypt_portable_payload(portable, share_a_text, share_b_text)
        if restored_plain != plain:
            raise ValueError(f"The portable archive did not round-trip exactly: {filename}")
        restored_metadata, restored_tar, restored_members = _parse_plaintext(restored_plain)
        if restored_metadata != metadata or restored_tar != tar_bytes or len(restored_members) != len(members):
            raise ValueError(f"The portable archive content verification failed: {filename}")

        assets.append(
            {
                "name": output_name,
                "source_volume": metadata["volume"],
                "service": metadata["kind"],
                "container_image": metadata["image"],
                "bytes": len(portable),
                "sha256": _sha256(portable),
                "decrypted_tar_sha256": _sha256(tar_bytes),
                "tar_entries": len(members),
            }
        )

    portable_manifest = {
        "schema_version": 1,
        "repository": "Noodzakelijk-Online/001-Changepreneurship",
        "target_branch": "inspection",
        "source_release_tag": "local-data-archive-20261018",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "encryption": "AES-256-GCM with unique 96-bit nonce per archive and fixed domain-separation AAD",
        "key_recovery": "XOR 2-of-2 split of a random 256-bit key; share A is this release asset, share B is in a private Google Drive document",
        "restore_requirement": "Python 3.10+ with cryptography; Docker for volume restore; both key shares are required",
        "plaintext_files_written": False,
        "assets": assets,
    }
    _write_new(
        output_dir / "portable-manifest.json",
        (json.dumps(portable_manifest, indent=2) + "\n").encode("utf-8"),
    )
    return portable_manifest, share_b_text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--emit-share-b",
        action="store_true",
        help="emit the second key share to stdout for transfer to a separate private vault",
    )
    args = parser.parse_args()

    try:
        if not args.emit_share_b:
            parser.error("--emit-share-b is required; otherwise the portable archives cannot be recovered")
        manifest, share_b = create_portable_archives(args.input_dir, args.output_dir)
        print(json.dumps({"assets": len(manifest["assets"]), "verified": True}), file=sys.stderr)
        print(share_b)
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

