"""Unit tests for the portable archive envelope and two-share recovery."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import tarfile
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from local_volume_archive_restore import (
    AES_GCM_NONCE_SIZE,
    MAGIC,
    PORTABLE_AAD,
    PORTABLE_MAGIC,
    _open_archive_bytes,
    _redis_uses_appendonly,
    _verify_service,
)


def _fixture_plaintext() -> bytes:
    tar_buffer = io.BytesIO()
    with tarfile.open(fileobj=tar_buffer, mode="w:gz") as archive:
        version = b"16\n"
        item = tarfile.TarInfo("PG_VERSION")
        item.size = len(version)
        archive.addfile(item, io.BytesIO(version))
    tar_bytes = tar_buffer.getvalue()
    metadata = {
        "schema_version": 1,
        "volume": "fixture-postgres",
        "kind": "postgres",
        "image": "postgres@sha256:" + "a" * 64,
        "archive_sha256": hashlib.sha256(tar_bytes).hexdigest(),
    }
    metadata_bytes = json.dumps(metadata, separators=(",", ":")).encode("utf-8")
    return MAGIC + len(metadata_bytes).to_bytes(4, "big") + metadata_bytes + tar_bytes


def _encrypted_fixture(plain: bytes) -> tuple[bytes, str, str]:
    key = bytes(range(32))
    share_a = bytes(range(32, 64))
    share_b = bytes(first ^ second for first, second in zip(key, share_a, strict=True))
    nonce = b"n" * AES_GCM_NONCE_SIZE
    encrypted = PORTABLE_MAGIC + nonce + AESGCM(key).encrypt(nonce, plain, PORTABLE_AAD)
    return encrypted, share_a.hex(), share_b.hex()


class PortableArchiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.plaintext = _fixture_plaintext()
        self.encrypted, self.share_a, self.share_b = _encrypted_fixture(self.plaintext)

    def test_two_shares_open_and_validate_archive(self) -> None:
        metadata, tar_bytes, members = _open_archive_bytes(self.encrypted, self.share_a, self.share_b)
        self.assertEqual(metadata["volume"], "fixture-postgres")
        self.assertEqual(hashlib.sha256(tar_bytes).hexdigest(), metadata["archive_sha256"])
        self.assertEqual([member.name for member in members], ["PG_VERSION"])

    def test_a_single_share_is_not_enough(self) -> None:
        with self.assertRaisesRegex(ValueError, "require both"):
            _open_archive_bytes(self.encrypted, self.share_a, None)

    def test_wrong_share_fails_authentication(self) -> None:
        wrong_share = (bytes([int(self.share_a[i : i + 2], 16) ^ 1 for i in range(0, 64, 2)])).hex()
        with self.assertRaisesRegex(ValueError, "do not match"):
            _open_archive_bytes(self.encrypted, wrong_share, self.share_b)

    def test_tampering_fails_authentication(self) -> None:
        tampered = self.encrypted[:-1] + bytes([self.encrypted[-1] ^ 1])
        with self.assertRaisesRegex(ValueError, "do not match"):
            _open_archive_bytes(tampered, self.share_a, self.share_b)

    def test_malformed_share_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "64 hexadecimal"):
            _open_archive_bytes(self.encrypted, "not-a-key", self.share_b)


class VolumeVerificationCleanupTests(unittest.TestCase):
    def test_verification_removes_the_container_and_its_anonymous_volumes(self) -> None:
        metadata = {"kind": "postgres", "image": "postgres@sha256:" + "a" * 64}
        member = tarfile.TarInfo("18/docker/PG_VERSION")
        result = subprocess.CompletedProcess([], 0, stdout=b"")
        with patch("local_volume_archive_restore._run") as start:
            with patch("local_volume_archive_restore.subprocess.run", return_value=result) as docker:
                _verify_service(metadata, [member], "fixture-restored-volume", 30)

        command = start.call_args.args[0]
        service = command[command.index("--name") + 1]
        self.assertIn("type=volume,source=fixture-restored-volume,target=/var/lib/postgresql/data", command)
        self.assertEqual(docker.call_args_list[-1].args[0], ["docker", "rm", "--volumes", service])


class RedisArchivePersistenceTests(unittest.TestCase):
    def test_archive_formats_select_their_persistence_mode(self) -> None:
        cases = (
            ("./dump.rdb", False),
            ("./appendonly.aof", True),
            ("./appendonlydir/appendonly.aof.manifest", True),
        )
        for name, appendonly in cases:
            with self.subTest(name=name):
                self.assertIs(_redis_uses_appendonly([tarfile.TarInfo(name)]), appendonly)

    def test_archive_with_multipart_aof_requires_its_manifest(self) -> None:
        member = tarfile.TarInfo("appendonlydir/appendonly.aof.1.incr.aof")
        with self.assertRaisesRegex(ValueError, "without their manifest"):
            _redis_uses_appendonly([member])

    def test_verification_disables_truncated_aof_repair(self) -> None:
        metadata = {"kind": "redis", "image": "redis@sha256:" + "a" * 64}
        member = tarfile.TarInfo("appendonlydir/appendonly.aof.manifest")
        ready = subprocess.CompletedProcess([], 0, stdout=b"PONG\n")
        with patch("local_volume_archive_restore._run") as start:
            with patch("local_volume_archive_restore.subprocess.run", return_value=ready):
                _verify_service(metadata, [member], "fixture-restored-volume", 30)

        command = start.call_args.args[0]
        self.assertEqual(command[command.index("--aof-load-truncated") + 1], "no")


if __name__ == "__main__":
    unittest.main()
