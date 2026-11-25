#!/usr/bin/env python3
"""Plan, run (explicitly), or verify full-inventory offline Trivy evidence.

Local receipts are audit records, not cryptographic attestations. See
docs/OFFLINE_CONTAINER_VERIFICATION.md for preparation and trust boundaries.
No Docker operation occurs in planning or verification mode.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import uuid


TRIVY_VERSION = "0.76.0"
TRIVY_IMAGE = "aquasec/trivy:0.76.0@sha256:2416d1f74045b57274df1a340eee6b510cacd73c66a6ccb8da092b117eb7d222"
TRIVY_MANIFEST = "sha256:166061a4a15c64a94a3aab430659e2c166dc0815fbc54a222c6d56d64132f552"
TRIVY_CONFIG = "sha256:418db8abbcc7bf136e2899c5bde42a309f556077420726badc669727fb204b67"
SEVERITIES = {"UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
ISOLATION = {"network": "none", "read_only": True, "pull": "never",
             "docker_socket": False, "host_credentials": False,
             "cpus": "1", "memory": "1g", "pids_limit": 128}
MAX_JSON_BYTES = 256 * 1024 * 1024
MAX_METADATA_BYTES = 10 * 1024 * 1024


class EvidenceError(ValueError):
    """Missing, contradictory, stale, failed or incomplete evidence."""


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def parse_json(data):
    require(isinstance(data, (str, bytes, bytearray)) and 0 < len(data) <= MAX_JSON_BYTES,
            "Empty or oversized JSON input")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    try:
        return json.loads(data, object_pairs_hook=unique,
                          parse_constant=lambda value: (_ for _ in ()).throw(
                              EvidenceError(f"Nonfinite JSON value: {value}")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise EvidenceError(f"Invalid JSON: {exc}") from exc


def json_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def file_hash(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def timestamp(value):
    require(isinstance(value, str), "Missing timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        require(parsed.utcoffset() is not None, "Timestamp must have a timezone")
        return parsed.astimezone(timezone.utc)
    except ValueError as exc:
        raise EvidenceError(f"Invalid timestamp: {value}") from exc


def safe_file(base, relative):
    require(isinstance(relative, str) and relative and "\\" not in relative
            and ":" not in relative, "Invalid artifact path")
    parts = PurePosixPath(relative)
    require(not parts.is_absolute() and not any(p in ("..", ".") for p in parts.parts),
            "Artifact escapes evidence root")
    base = base.resolve(strict=True)
    candidate = base
    for part in parts.parts:
        candidate = candidate / part
        require(not candidate.is_symlink() and not candidate.is_junction(),
                "Symlink/reparse artifact rejected")
    require(candidate.resolve(strict=True).is_relative_to(base) and candidate.is_file(),
            "Artifact is not a regular file within evidence root")
    return candidate


def artifact(base, descriptor, *, read_json=False):
    require(isinstance(descriptor, dict) and set(descriptor) == {"path", "sha256"},
            "Artifact descriptor must contain only path and sha256")
    require(re.fullmatch(r"[0-9a-f]{64}", descriptor["sha256"] or ""), "Invalid SHA256")
    path = safe_file(base, descriptor["path"])
    require(file_hash(path) == descriptor["sha256"], f"Artifact hash mismatch: {descriptor['path']}")
    if read_json:
        require(0 < path.stat().st_size <= MAX_JSON_BYTES, "Empty or oversized JSON artifact")
        return parse_json(path.read_bytes())
    return path


def inventory_for(root, revision):
    """Reuse the canonical generator; bind its inputs to exact committed bytes."""
    require(re.fullmatch(r"[0-9a-f]{40}", revision or ""), "An exact 40-character Git SHA is required")
    root = Path(root).resolve(strict=True)
    generator = root / "scripts/generate_compliance_artifacts.py"
    committed = subprocess.run(["git", "-C", str(root), "show", f"{revision}:scripts/generate_compliance_artifacts.py"],
                               check=True, capture_output=True).stdout
    # Windows checkouts may use CRLF; the generated inventory deliberately binds
    # the committed LF bytes, not an unstaged or differently normalized source.
    require(generator.read_bytes().replace(b"\r\n", b"\n") == committed,
            "Inventory generator differs from requested revision")
    spec = importlib.util.spec_from_file_location("compliance_inventory", generator)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    inventory = module._container_image_inventory(root, revision=revision,
        created="1970-01-01T00:00:00Z", release_tag=revision, release_platform="linux/amd64")
    for name in inventory["input_hashes"]:
        data = subprocess.run(["git", "-C", str(root), "show", f"{revision}:{name}"],
                              check=True, capture_output=True).stdout
        require((root / name).read_bytes().replace(b"\r\n", b"\n") == data,
                f"Inventory input differs from requested revision: {name}")
        inventory["input_hashes"][name] = hashlib.sha256(data).hexdigest()
    built = [item["role"] for item in inventory["images"] if item["kind"] == "built"]
    sources = [item["role"] for item in inventory["images"] if item["kind"] == "source"]
    clamav_is_built = "clamav-runtime" in built
    toolchain_roles = {"frontend-node-toolchain", "playwright-node-toolchain"}
    built_toolchains = toolchain_roles.intersection(built)
    source_node_count = sum(role == "source-node" or role.startswith("source-node-") for role in sources)
    require((built_toolchains == toolchain_roles and source_node_count == 0)
            or (not built_toolchains and source_node_count == 2),
            "Inventory must cover both Node toolchains")
    postgres_is_built = "postgres-runtime" in built
    require(("source-postgres" in sources) != postgres_is_built,
            "Inventory must cover PostgreSQL as a built image or a pinned source")
    python_is_built = "backend-python-toolchain" in built
    require(("source-python" in sources) != python_is_built,
            "Inventory must cover Python as a built toolchain or a pinned source")
    caddy_is_built = "caddy-runtime" in built
    require(("source-caddy" in sources) != caddy_is_built,
            "Inventory must cover Caddy as a built image or a pinned source")
    redisinsight_is_built = "redisinsight-runtime" in built
    require(("source-redisinsight" in sources) != redisinsight_is_built,
            "Inventory must cover Redis Insight as a built image or a pinned source")
    local_runtime_count = sum((clamav_is_built, postgres_is_built, python_is_built,
                               caddy_is_built, redisinsight_is_built))
    built_count = 5 + local_runtime_count + len(built_toolchains)
    require(len(inventory["images"]) == 17 and len(built) == built_count
            and len(sources) == 17 - built_count and (("source-clamav" in sources) != clamav_is_built),
            "Inventory must cover 17 roles with ClamAV as a built image or a pinned source")
    return inventory


def committed_tree(root, revision):
    """Read local Git objects only; no fetch, working-tree mutation or archive export."""
    tree = subprocess.run(["git", "-C", str(root), "rev-parse", f"{revision}^{{tree}}"],
                          check=True, capture_output=True).stdout.decode().strip()
    raw = subprocess.run(["git", "-C", str(root), "ls-tree", "-rz", "--full-tree", revision],
                         check=True, capture_output=True).stdout
    entries = {}
    for item in raw.split(b"\0"):
        if not item:
            continue
        header, name = item.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        require(kind == "blob" and mode in {"100644", "100755"}, "Unsupported source symlink/submodule")
        entries[name.decode("utf-8")] = {"mode": mode, "git_blob": blob}
    require(entries and re.fullmatch(r"[0-9a-f]{40}", tree), "Missing committed tree")
    return tree, entries


def source_snapshot_evidence(root, base, snapshot, revision):
    require(isinstance(snapshot, dict) and set(snapshot) == {"archive", "manifest"},
            "Full verified source snapshot is required")
    archive_path = artifact(base, snapshot["archive"])
    manifest = artifact(base, snapshot["manifest"], read_json=True)
    tree, entries = committed_tree(root, revision)
    require(manifest.get("schema_version") == 1 and manifest.get("commit") == revision
            and manifest.get("tree") == tree and manifest.get("index_tree") == tree
            and manifest.get("source_sha256") == snapshot["archive"]["sha256"],
            "Snapshot commit/tree/archive binding mismatch")
    records = []
    seen = set()
    with tarfile.open(archive_path, mode="r:") as archive:
        require(archive.pax_headers.get("comment") == revision, "Source archive commit provenance mismatch")
        for info in archive:
            if info.isdir():
                continue
            require(info.isfile() and info.name in entries and info.name not in seen,
                    "Source archive has extra/duplicate/unsupported file")
            expected = entries[info.name]
            require(bool(info.mode & 0o111) == (expected["mode"] == "100755"), "Source mode mismatch")
            blob = hashlib.sha1(usedforsecurity=False)
            blob.update(f"blob {info.size}\0".encode())
            sha = hashlib.sha256()
            with archive.extractfile(info) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    blob.update(block)
                    sha.update(block)
            require(blob.hexdigest() == expected["git_blob"], "Source archive differs from committed blob")
            records.append({"path": info.name, **expected, "size": info.size, "sha256": sha.hexdigest()})
            seen.add(info.name)
    records.sort(key=lambda item: item["path"])
    require(seen == entries.keys() and manifest.get("files") == records
            and manifest.get("verified_regular_files") == len(records)
            and manifest.get("logical_source_sha256") == json_hash(records),
            "Source snapshot manifest is incomplete or does not match exact committed bytes")
    return {"tree": tree, "logical_source_sha256": json_hash(records),
            "snapshot_sha256": json_hash(snapshot)}


def trivy_args(stage):
    if stage == "raw":
        return ["image", "--input", "/input/image.tar", "--cache-dir", "/cache",
                "--scanners", "vuln", "--pkg-types", "os,library", "--severity",
                "UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL", "--list-all-pkgs", "--show-suppressed",
                "--ignore-unfixed=false", "--ignorefile=", "--config=", "--offline-scan",
                "--skip-db-update", "--skip-java-db-update", "--skip-check-update",
                "--skip-vex-repo-update", "--skip-version-check", "--disable-telemetry",
                "--parallel", "1", "--timeout", "20m", "--exit-code", "0",
                "--format", "json", "--output", "/output/raw.json"]
    require(stage in ("gate", "sbom"), "Unknown scanner stage")
    result = ["convert", "--config=", "--ignorefile=", "--show-suppressed"]
    if stage == "gate":
        result += ["--severity", "HIGH,CRITICAL", "--exit-code", "1", "--format", "json"]
    else:
        result += ["--format", "cyclonedx"]
    return result + ["--output", f"/output/{stage}.json", "/output/raw.json"]


def plan_commands(inventory):
    return [{"role": item["role"], "kind": item.get("kind"), "reference": item.get("reference"),
             "preparation_build_argv": item.get("build", {}).get("command"),
             "stages": {stage: trivy_args(stage) for stage in ("raw", "gate", "sbom")}}
            for item in inventory["images"]]


def version_argv(name):
    return ["docker", "run", "--name", name, "--platform", "linux/amd64", "--pull", "never", "--network", "none", "--read-only",
            "--no-healthcheck", "--restart", "no", "--cpus", "0.5", "--memory", "128m",
            "--memory-swap", "128m", "--pids-limit", "64", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--user", "65534:65534",
            TRIVY_IMAGE, "--version"]


def scanner_image_identity(inspection):
    """Docker classic Id=config; Docker29/containerd may expose index/manifest.

    The immutable index -> amd64 manifest -> config chain was resolved from the
    public Docker registry. These constants do not require network during QA.
    """
    index = TRIVY_IMAGE.rsplit("@", 1)[1]
    require(isinstance(inspection, list) and len(inspection) == 1, "Invalid scanner inspection")
    image = inspection[0]
    references = {f"{repository}@{digest}" for repository in
                  ("aquasec/trivy", "docker.io/aquasec/trivy", "index.docker.io/aquasec/trivy")
                  for digest in (index, TRIVY_MANIFEST)}
    require(image.get("Id") in {index, TRIVY_MANIFEST, TRIVY_CONFIG}
            and image.get("Os") == "linux" and image.get("Architecture") == "amd64"
            and bool(references.intersection(image.get("RepoDigests", []))),
            "Scanner inspection is not bound to pinned index/amd64 manifest/config")


def scanner_provenance(base, bundle, now):
    provenance = bundle.get("scanner_provenance", {})
    inspect = artifact(base, provenance["inspection"], read_json=True)
    scanner_image_identity(inspect)
    version = artifact(base, provenance["version_output"]).read_text(encoding="utf-8")
    require(f"Version: {TRIVY_VERSION}" in version.splitlines(), "Scanner version output mismatch")
    receipt = artifact(base, provenance["receipt"], read_json=True)
    name = receipt.get("container", "")
    require(re.fullmatch(r"cp-evidence-[0-9a-f]{12}", name), "Invalid scanner probe container")
    require(receipt.get("argv") == version_argv(name) and receipt.get("exit_code") == 0
            and receipt.get("output_sha256") == provenance["version_output"]["sha256"]
            and receipt.get("inspection_sha256") == provenance["inspection"]["sha256"],
            "Missing/failed or mismatched version probe receipt")
    require(timestamp(receipt.get("started_at")) <= timestamp(receipt.get("finished_at")) <= now
            and now - timestamp(receipt["started_at"]) <= timedelta(hours=24), "Stale scanner provenance")
    return json_hash(provenance)


def database_evidence(base, databases, now, max_age_hours):
    require(isinstance(databases, dict) and set(databases) == {"vuln", "java"},
            "Both vulnerability and Java database snapshots are required")
    require(0 < max_age_hours <= 24, "Database age bound must be at most 24 hours")
    for name, version in (("vuln", 2), ("java", 1)):
        snapshot = databases[name]
        require(set(snapshot) == {"database", "metadata"}, "Unexpected DB snapshot fields")
        path = artifact(base, snapshot["database"])
        require(path.stat().st_size > 0, "Empty database")
        metadata = artifact(base, snapshot["metadata"], read_json=True)
        require(metadata.get("Version") == version, f"Unsupported {name} DB schema")
        updated = timestamp(metadata.get("UpdatedAt"))
        downloaded = timestamp(metadata.get("DownloadedAt"))
        require(updated <= downloaded <= now and updated <= now < timestamp(metadata.get("NextUpdate"))
                and now - updated <= timedelta(hours=max_age_hours), "Stale/future database metadata")
    return json_hash(databases)


def image_metadata(base, entry, expected, inventory, source, now):
    metadata = artifact(base, entry["metadata"], read_json=True)
    require(metadata.get("revision") == inventory["revision"]
            and metadata.get("reference") == expected["reference"]
            and metadata.get("platform") == "linux/amd64", "Wrong image revision/reference/platform")
    index = artifact(base, metadata["index"], read_json=True)
    manifest = artifact(base, metadata["manifest"], read_json=True)
    index_id = "sha256:" + metadata["index"]["sha256"]
    manifest_id = "sha256:" + metadata["manifest"]["sha256"]
    require(metadata.get("index_digest") == index_id and metadata.get("manifest_digest") == manifest_id,
            "OCI index/manifest byte hash mismatch")
    require(index.get("schemaVersion") == 2 and manifest.get("schemaVersion") == 2,
            "Unsupported OCI schema")
    if "manifests" in index:
        matches = [d for d in index["manifests"] if d.get("platform", {}).get("os") == "linux"
                   and d.get("platform", {}).get("architecture") == "amd64"]
        require(len(matches) == 1 and matches[0].get("digest") == manifest_id,
                "Index does not select exactly one matching linux/amd64 manifest")
    else:
        # Some older published images pin a single platform manifest rather
        # than a multi-platform index. Its config still must prove amd64/Linux.
        require(index_id == manifest_id, "Direct platform manifest byte binding mismatch")
    config_id = metadata.get("config_digest")
    require(isinstance(config_id, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", config_id)
            and manifest.get("config", {}).get("digest") == config_id, "Wrong config digest")
    inspect = metadata.get("inspect", {})
    require(inspect.get("Id") in (index_id, manifest_id, config_id)
            and inspect.get("Os") == "linux" and inspect.get("Architecture") == "amd64",
            "Docker inspection not bound to OCI/platform/config chain")
    if expected["kind"] == "source":
        require(expected["reference"].rsplit("@", 1)[-1] == index_id,
                "Source index differs from pinned inventory")
    else:
        receipt = metadata.get("build_receipt", {})
        require(receipt.get("revision") == inventory["revision"] and receipt.get("exit_code") == 0
                and receipt.get("argv") == expected["build"]["command"]
                and receipt.get("input_hashes") == inventory["input_hashes"]
                and receipt.get("index_digest") == index_id
                and receipt.get("manifest_digest") == manifest_id and receipt.get("config_digest") == config_id
                and receipt.get("source_tree") == source["tree"]
                and receipt.get("source_snapshot_sha256") == source["snapshot_sha256"]
                and receipt.get("source_before_sha256") == source["logical_source_sha256"]
                and receipt.get("source_after_sha256") == source["logical_source_sha256"]
                and expected["reference"] in inspect.get("RepoTags", []),
                "Missing/mismatched exact-revision built-image receipt")
        require(timestamp(receipt.get("started_at")) <= timestamp(receipt.get("finished_at")) <= now,
                "Invalid/future build receipt timestamps")
    archive = artifact(base, entry["archive"])
    # Read metadata only, never extract untrusted archives to the filesystem.
    with tarfile.open(archive, mode="r:*") as saved:
        names = saved.getnames()
        require(len(names) == len(set(names)), "Duplicate archive members")
        def member(name):
            info = saved.getmember(name)
            require(info.isfile() and info.size <= MAX_METADATA_BYTES, "Invalid/oversized archive metadata")
            return saved.extractfile(info).read()
        configs = parse_json(member("manifest.json"))
        require(isinstance(configs, list) and len(configs) == 1, "Archive must contain exactly one image")
        config_bytes = member(configs[0]["Config"])
        require("sha256:" + hashlib.sha256(config_bytes).hexdigest() == config_id,
                "Archive config differs from selected OCI manifest")
        require(len(config_bytes) == manifest["config"].get("size"), "Config size mismatch")
        config = parse_json(config_bytes)
        require(config.get("os") == "linux" and config.get("architecture") == "amd64",
                "Archive config is not linux/amd64")
        require(expected["kind"] != "built" or expected["reference"] in configs[0].get("RepoTags", []),
                "Built archive missing exact revision tag")
        require(isinstance(config.get("rootfs", {}).get("diff_ids"), list), "Missing rootfs diff IDs")
        layers = manifest.get("layers")
        require(isinstance(layers, list) and len(layers) == len(config["rootfs"]["diff_ids"]),
                "OCI manifest/config layer count mismatch")
        require(configs[0].get("Layers") == ["blobs/sha256/" + layer["digest"][7:] for layer in layers],
                "Saved archive layers differ from selected OCI manifest")
        for layer in layers:
            require(re.fullmatch(r"sha256:[0-9a-f]{64}", layer.get("digest", "")), "Invalid layer digest")
            info = saved.getmember("blobs/sha256/" + layer["digest"][7:])
            require(info.isfile() and info.size == layer.get("size"), "Layer size/type mismatch")
            hasher = hashlib.sha256()
            with saved.extractfile(info) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    hasher.update(block)
            require("sha256:" + hasher.hexdigest() == layer["digest"], "Layer bytes do not match OCI digest")
    return config_id


def receipt_evidence(base, entry, stage, bundle, db_hash, now):
    receipt = artifact(base, entry["receipts"][stage], read_json=True)
    require(receipt.get("schema_version") == 1 and receipt.get("revision") == bundle["revision"]
            and receipt.get("role") == entry["role"] and receipt.get("stage") == stage,
            "Wrong execution receipt identity")
    require(receipt.get("scanner") == bundle["scanner"] and receipt.get("argv") == trivy_args(stage)
            and receipt.get("isolation") == ISOLATION and receipt.get("exit_code") == 0,
            "Scanner failure, untrusted options, or isolation mismatch")
    require(receipt.get("attempt_id") == bundle["execution"]["attempt_id"], "Mixed execution attempts")
    name = receipt.get("container", "")
    require(re.fullmatch(r"cp-evidence-[0-9a-f]{12}", name), "Invalid scanner container receipt")
    output = safe_file(base, entry["outputs"][stage]["path"]).parent
    require(receipt.get("docker_argv") == docker_argv(base, entry, bundle, output, stage, name),
            "Actual Docker execution argv is missing or differs from the trusted plan")
    require(receipt.get("scanner_provenance_sha256") == json_hash(bundle["scanner_provenance"]),
            "Execution is not bound to the shared scanner provenance")
    require(receipt.get("archive_sha256") == entry["archive"]["sha256"]
            and receipt.get("database_sha256") == db_hash
            and receipt.get("output_sha256") == entry["outputs"][stage]["sha256"]
            and receipt.get("raw_sha256") == entry["outputs"]["raw"]["sha256"],
            "Execution inputs/output hashes differ")
    start, end = timestamp(receipt.get("started_at")), timestamp(receipt.get("finished_at"))
    require(start <= end <= now and now - start <= timedelta(hours=24)
            and end - start <= timedelta(minutes=25), "Stale/future/overlong execution receipt")
    require(timestamp(bundle["execution"]["started_at"]) <= start <= end
            <= timestamp(bundle["execution"]["finished_at"]), "Receipt outside execution attempt")
    return start, end


def _versioned_caddy_root(result, packages, root, reference, built_version):
    """Recognize Trivy's Caddy executable row through its pinned Go module."""
    pin = re.fullmatch(r"caddy:([0-9]+\.[0-9]+\.[0-9]+)-alpine@sha256:[0-9a-f]{64}", reference or "")
    if (result["Type"], result["Class"], result["Target"]) != ("gobinary", "lang-pkgs", "usr/bin/caddy"):
        return False
    if built_version is not None and reference is None and re.fullmatch(r"v2\.\d+\.\d+", built_version):
        root_name, version = "local.changepreneurship/caddy", built_version
    elif built_version is None and pin:
        root_name, version = "caddy", f"v{pin[1]}"
    else:
        return False
    module = "github.com/caddyserver/caddy/v2"
    identity = f"{module}@{version}"
    links = root.get("DependsOn")
    layer = root.get("Layer")
    identifier = root.get("Identifier")
    if ("Version" in root or root.get("ID") != root_name or root["Name"] != root_name
            or root.get("Relationship") != "root" or root.get("AnalyzedBy") != "gobinary"
            or not isinstance(identifier, dict) or identifier.get("PURL") != f"pkg:golang/{root_name}"
            or not isinstance(links, list) or links.count(identity) != 1
            or not isinstance(layer, dict) or not layer.get("Digest") or not layer.get("DiffID")):
        return False
    return sum(
        row.get("ID") == identity and row["Name"] == module and row.get("Version") == version
        and row.get("AnalyzedBy") == "gobinary" and row.get("Layer") == layer
        and isinstance(row.get("Identifier"), dict) and row["Identifier"].get("PURL") == f"pkg:golang/{identity}"
        for row in packages
    ) == 1


def report_evidence(report, config_id, start, end, *, gate=False, reference=None, caddy_module_version=None):
    require(isinstance(report, dict) and report.get("SchemaVersion") == 2
            and report.get("Trivy", {}).get("Version") == TRIVY_VERSION
            and report.get("ArtifactType") == "container_image"
            and report.get("ArtifactID") and report.get("ReportID")
            and report.get("ArtifactName") == "/input/image.tar", "Invalid Trivy image report identity/schema")
    created = timestamp(report.get("CreatedAt"))
    # Convert retains the raw report creation time; the caller checks raw time.
    require(gate or start <= created <= end, "Report creation is outside execution receipt")
    metadata = report.get("Metadata", {})
    require(metadata.get("ImageID") == config_id
            and metadata.get("ImageConfig", {}).get("os") == "linux"
            and metadata.get("ImageConfig", {}).get("architecture") == "amd64",
            "Report image/config/platform mismatch")
    results = report.get("Results")
    require(isinstance(results, list) and results, "Missing/empty Results is not scan completion")
    found = []
    package_count = 0
    for result in results:
        require(isinstance(result, dict) and result.get("Target") and result.get("Type")
                and result.get("Class") in ("os-pkgs", "lang-pkgs"), "Invalid package result")
        packages = result.get("Packages")
        require(isinstance(packages, list) and packages, "Missing/empty Packages is not a package scan")
        require(all(isinstance(p, dict) and p.get("Name") for p in packages), "Malformed package inventory")
        versionless = [package for package in packages if not package.get("Version")]
        require(not versionless or len(versionless) == 1
                and _versioned_caddy_root(result, packages, versionless[0], reference, caddy_module_version),
                "Malformed package inventory")
        package_count += len(packages) - len(versionless)
        require(not result.get("ExperimentalModifiedFindings"), "Suppressed/modified findings are not allowed")
        # Upstream 0.76 uses `omitempty`: omission is legitimate ONLY after the
        # validated execution envelope above. Null/malformed arrays are not.
        vulnerabilities = result.get("Vulnerabilities", [])
        require(isinstance(vulnerabilities, list), "Malformed Vulnerabilities array")
        for vuln in vulnerabilities:
            require(isinstance(vuln, dict) and vuln.get("Severity") in SEVERITIES
                    and vuln.get("VulnerabilityID") and vuln.get("PkgName")
                    and vuln.get("InstalledVersion"), "Malformed vulnerability finding")
            require(not gate or vuln["Severity"] in {"HIGH", "CRITICAL"}, "Gate is not HIGH/CRITICAL-only")
            found.append(vuln)
    require(package_count > 0, "No package inventory")
    return found


def sbom_evidence(sbom, config_id, start, end):
    require(isinstance(sbom, dict) and sbom.get("bomFormat") == "CycloneDX"
            and sbom.get("specVersion") == "1.7"
            and type(sbom.get("version")) is int and sbom["version"] > 0,
            "Invalid CycloneDX identity/version")
    try:
        require(sbom.get("serialNumber", "").startswith("urn:uuid:"), "Missing SBOM UUID")
        uuid.UUID(sbom["serialNumber"][9:])
    except ValueError as exc:
        raise EvidenceError("Invalid SBOM UUID") from exc
    metadata = sbom.get("metadata", {})
    require(start - timedelta(seconds=1) <= timestamp(metadata.get("timestamp")) <= end,
            "SBOM timestamp outside conversion receipt")
    tools = metadata.get("tools", {}).get("components", [])
    require(any(t.get("group") == "aquasecurity" and t.get("name") == "trivy"
                and t.get("version") == TRIVY_VERSION for t in tools), "SBOM lacks pinned Trivy provenance")
    root = metadata.get("component", {})
    require(root.get("type") == "container" and root.get("name") == "/input/image.tar"
            and root.get("bom-ref"), "SBOM missing root container")
    require(any(p.get("name") == "aquasecurity:trivy:ImageID" and p.get("value") == config_id
                for p in root.get("properties", [])), "SBOM image binding mismatch")
    components = sbom.get("components")
    require(isinstance(components, list) and components, "Empty CycloneDX component inventory")
    refs = [root["bom-ref"]]
    for component in components:
        require(isinstance(component, dict) and component.get("type") and component.get("name")
                and component.get("bom-ref"), "Invalid CycloneDX component")
        refs.append(component["bom-ref"])
    require(len(refs) == len(set(refs)), "Duplicate CycloneDX component refs")


def prepared_evidence(root, bundle_path, revision, now, max_age_hours):
    base = bundle_path.resolve(strict=True).parent
    bundle = parse_json(bundle_path.read_bytes())
    inventory = inventory_for(root, revision)
    require(bundle.get("schema_version") == 1 and bundle.get("revision") == revision
            and bundle.get("inventory_sha256") == json_hash(inventory), "Bundle/inventory revision mismatch")
    require(bundle.get("scanner") == {"image": TRIVY_IMAGE, "version": TRIVY_VERSION},
            "Scanner must be the pinned Trivy 0.76.0 image")
    db_hash = database_evidence(base, bundle.get("databases"), now, max_age_hours)
    entries = bundle.get("images")
    require(isinstance(entries, list) and len(entries) == 17, "Evidence must cover all 17 image roles")
    by_role = {entry["role"]: entry for entry in entries}
    expected = {entry["role"]: entry for entry in inventory["images"]}
    require(len(by_role) == 17 and set(by_role) == set(expected), "Missing/duplicate/extra image role")
    source = source_snapshot_evidence(root, base, bundle.get("source_snapshot"), revision)
    configs = {role: image_metadata(base, entry, expected[role], inventory, source, now)
               for role, entry in by_role.items()}
    return base, bundle, inventory, db_hash, configs


def verify_bundle(root, bundle_path, revision, *, now=None, max_age_hours=24):
    """Read-only, fail-closed validation, with uniform errors for malformed input."""
    try:
        return _verify_bundle(root, bundle_path, revision, now=now, max_age_hours=max_age_hours)
    except EvidenceError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, tarfile.TarError) as exc:
        raise EvidenceError(f"Malformed/inaccessible evidence: {exc}") from exc


def _verify_bundle(root, bundle_path, revision, *, now=None, max_age_hours=24):
    now = now or datetime.now(timezone.utc)
    base, bundle, inventory, db_hash, configs = prepared_evidence(root, Path(bundle_path), revision, now, max_age_hours)
    references = {image["role"]: image["reference"] for image in inventory["images"] if image["kind"] == "source"}
    caddy_versions = {image["role"]: image["caddy_module_version"] for image in inventory["images"]
                      if image["role"] == "caddy-runtime"}
    execution = bundle.get("execution", {})
    require(execution.get("status") == "complete" and re.fullmatch(r"[0-9a-f]{32}", execution.get("attempt_id", "")),
            "No completed full-inventory execution attempt")
    require(timestamp(execution.get("started_at")) <= timestamp(execution.get("finished_at")) <= now,
            "Invalid execution attempt window")
    scanner_provenance(base, bundle, now)
    for entry in bundle["images"]:
        require(set(entry.get("outputs", {})) == {"raw", "gate", "sbom"}
                and set(entry.get("receipts", {})) == {"raw", "gate", "sbom"}, "Incomplete stage evidence")
        parents = set()
        for stage in ("raw", "gate", "sbom"):
            path = safe_file(base, entry["outputs"][stage]["path"])
            require(path.name == f"{stage}.json" and path.parent.name == entry["role"],
                    "Stage output must use exact filename in its role directory")
            parents.add(path.parent)
        require(len(parents) == 1, "Raw/gate/SBOM must share the same fresh role directory")
        reports, times = {}, {}
        for stage in ("raw", "gate", "sbom"):
            times[stage] = receipt_evidence(base, entry, stage, bundle, db_hash, now)
            reports[stage] = artifact(base, entry["outputs"][stage], read_json=True)
        require(times["raw"][1] <= times["gate"][0] and times["gate"][1] <= times["sbom"][0],
                "Execution stages are not ordered raw -> gate -> SBOM")
        config = configs[entry["role"]]
        reference = references.get(entry["role"])
        caddy_version = caddy_versions.get(entry["role"])
        raw = report_evidence(reports["raw"], config, *times["raw"], reference=reference, caddy_module_version=caddy_version)
        gated = report_evidence(reports["gate"], config, *times["gate"], gate=True, reference=reference, caddy_module_version=caddy_version)
        for key in ("ReportID", "CreatedAt", "ArtifactID", "ArtifactName", "Metadata"):
            require(reports["raw"][key] == reports["gate"][key], "Gate report differs from raw identity")
        high = [v for v in raw if v["Severity"] in {"HIGH", "CRITICAL"}]
        require(sorted(map(json_hash, high)) == sorted(map(json_hash, gated)), "Gate omitted/changed raw HIGH/CRITICAL findings")
        require(not high, "HIGH/CRITICAL findings block acceptance; no CVE exceptions are applied")
        sbom_evidence(reports["sbom"], config, *times["sbom"])
    return {"revision": revision, "verified_image_count": 17, "high_critical_count": 0,
            "database_sha256": db_hash, "scope": "local evidence consistency; not independent attestation"}


def docker_argv(base, entry, bundle, output, stage, name):
    # Hashes have already been checked by prepared_evidence. Constructing a
    # command must not reread multi-gigabyte archives/database files per stage.
    paths = [safe_file(base, entry["archive"]["path"]), output,
             *[safe_file(base, bundle["databases"][kind][field]["path"])
               for kind in ("vuln", "java") for field in ("metadata", "database")]]
    require(all("," not in str(path) for path in paths), "Docker mount paths containing commas are unsupported")
    command = ["docker", "run", "--name", name, "--platform", "linux/amd64", "--restart", "no", "--pull", "never",
               "--network", "none", "--no-healthcheck", "--read-only", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges", "--cpus", "1", "--memory", "1g",
               "--pids-limit", "128", "--workdir", "/tmp",
               "--tmpfs", "/tmp:rw,noexec,nosuid,size=512m",
               "--tmpfs", "/cache:rw,noexec,nosuid,size=512m",
               "--mount", f"type=bind,source={paths[0]},target=/input/image.tar,readonly",
               "--mount", f"type=bind,source={output},target=/output"]
    for kind, target in (("vuln", "db"), ("java", "java-db")):
        for field, filename in (("metadata", "metadata.json"), ("database", "trivy.db" if kind == "vuln" else "trivy-java.db")):
            path = safe_file(base, bundle["databases"][kind][field]["path"])
            command += ["--mount", f"type=bind,source={path},target=/cache/{target}/{filename},readonly"]
    return command + [TRIVY_IMAGE] + trivy_args(stage)


def owned_identity(path):
    require(not path.is_symlink() and not path.is_junction() and path.is_file(),
            "Owned bundle path was replaced by a reparse/nonfile target")
    stat = path.stat()
    return stat.st_dev, stat.st_ino


def update_owned_bundle(path, bundle, identity):
    require(owned_identity(path) == identity, "Owned bundle file identity changed")
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(bundle, stream, indent=2)
        stream.write("\n")
    require(owned_identity(path) == identity, "Owned bundle file changed before atomic update")
    os.replace(temporary, path)
    return owned_identity(path)


def record_timeout_cleanup(path, name, argv, started, error):
    """Retain the primary timeout before bounded cleanup of this exact name.

    The Docker CLI timing out does not establish that its container stopped.
    Never let cleanup failure replace the original timeout or imply success.
    """
    require(re.fullmatch(r"cp-evidence-[0-9a-f]{12}", name), "Invalid owned timeout container")
    stop_argv = ["docker", "stop", "--timeout", "15", name]
    inspect_argv = ["docker", "inspect", "--type", "container", "--format", "{{json .State}}", name]
    cleanup = {"status": "not_confirmed", "stop": {"argv": stop_argv},
               "inspection": {"argv": inspect_argv}}
    receipt = {"container": name, "argv": argv, "started_at": started, "error": error,
               "timed_out_at": datetime.now(timezone.utc).isoformat(), "cleanup": cleanup}
    # Exclusive creation; preserve even if the daemon or cleanup subprocess fails.
    with path.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    identity = owned_identity(path)
    for stage, command in (("stop", stop_argv), ("inspection", inspect_argv)):
        try:
            result = subprocess.run(command, capture_output=True, timeout=30)
            cleanup[stage]["exit_code"] = result.returncode
            if stage == "inspection" and result.returncode == 0:
                state = parse_json(result.stdout)
                require(isinstance(state, dict), "Malformed container state")
                # Do not retain arbitrary daemon Error strings or stderr/paths.
                fields = {key: state.get(key) for key in ("Status", "Running", "Paused", "Restarting")}
                require(isinstance(fields["Status"], str)
                        and all(type(fields[key]) is bool for key in ("Running", "Paused", "Restarting")),
                        "Malformed container state fields")
                cleanup[stage]["state"] = fields
        except (OSError, subprocess.SubprocessError, EvidenceError) as exc:
            cleanup[stage]["error_type"] = type(exc).__name__
        identity = update_owned_bundle(path, receipt, identity)
    state = cleanup["inspection"].get("state", {})
    if (cleanup["stop"].get("exit_code") == 0 and cleanup["inspection"].get("exit_code") == 0
            and state.get("Status") in ("exited", "dead") and state.get("Running") is False
            and state.get("Paused") is False and state.get("Restarting") is False):
        cleanup["status"] = "confirmed_stopped"
    cleanup["finished_at"] = datetime.now(timezone.utc).isoformat()
    update_owned_bundle(path, receipt, identity)
    return ("stop confirmed" if cleanup["status"] == "confirmed_stopped"
            else "stop not confirmed; operator inspection required")


def execute_bundle(root, bundle_path, revision, output_name):
    """Explicit serial runner. Prerequisites are already local; never fetches/builds."""
    now = datetime.now(timezone.utc)
    base, bundle, _, db_hash, _ = prepared_evidence(root, bundle_path, revision, now, 24)
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,70}", output_name or ""), "Use a simple fresh output directory name")
    output_root = base / output_name
    bundle_output = base / (output_name + ".bundle.json")
    require(not any(p.exists() or p.is_symlink() or p.is_junction() for p in (output_root, bundle_output)),
            "Output paths already exist; no overwrite permitted")
    require(shutil.disk_usage(base).free >= 4 * 1024**3, "Less than 4 GiB free; do not start scans")
    # A prepared bundle may have been copied from a previous successful run.
    # Never allow a new failed attempt to inherit any old green output/probe.
    bundle.pop("scanner_provenance", None)
    for entry in bundle["images"]:
        entry.pop("outputs", None)
        entry.pop("receipts", None)
    bundle["execution"] = {"status": "running", "attempt_id": uuid.uuid4().hex,
                           "started_at": now.isoformat()}
    # Exclusive creation precedes every Docker operation, including inspection.
    with bundle_output.open("x", encoding="utf-8") as stream:
        json.dump(bundle, stream, indent=2)
        stream.write("\n")
    bundle_identity = owned_identity(bundle_output)
    try:
        output_root.mkdir()
        inspected = subprocess.run(["docker", "image", "inspect", TRIVY_IMAGE], check=True, capture_output=True, timeout=30)
        scanner_info = parse_json(inspected.stdout)
        scanner_image_identity(scanner_info)
        # Reject credential-bearing or behavior-overriding image environment. The
        # pinned image should have only ordinary OS PATH/SSL defaults.
        env = scanner_info[0].get("Config", {}).get("Env", [])
        require(not any(e.split("=", 1)[0].startswith(("TRIVY_", "AWS_", "AZURE_", "GOOGLE_", "GITHUB_")) for e in env),
                "Scanner image has unexpected credential/config environment")
        (output_root / "scanner-inspect.json").write_bytes(inspected.stdout)
        def descriptor(path):
            return {"path": path.relative_to(base).as_posix(), "sha256": file_hash(path)}
        probe_name = "cp-evidence-" + uuid.uuid4().hex[:12]
        probe_start = datetime.now(timezone.utc).isoformat()
        try:
            version = subprocess.run(version_argv(probe_name), capture_output=True, timeout=30)
        except subprocess.TimeoutExpired as exc:
            cleanup = record_timeout_cleanup(output_root / "scanner-version-timeout.json", probe_name,
                                             version_argv(probe_name), probe_start, "30-second timeout")
            raise EvidenceError(f"Scanner version probe timed out; {cleanup}; preserved {probe_name}") from exc
        version_file = output_root / "scanner-version.log"
        version_file.write_bytes(version.stdout + version.stderr)
        probe_receipt = output_root / "scanner-probe-receipt.json"
        probe_receipt.write_text(json.dumps({"container": probe_name, "argv": version_argv(probe_name),
            "started_at": probe_start, "finished_at": datetime.now(timezone.utc).isoformat(),
            "exit_code": version.returncode, "output_sha256": file_hash(version_file),
            "inspection_sha256": file_hash(output_root / "scanner-inspect.json")}, indent=2), encoding="utf-8")
        provenance = {"inspection": descriptor(output_root / "scanner-inspect.json"),
            "version_output": descriptor(version_file), "receipt": descriptor(probe_receipt)}
        scanner_provenance(base, {**bundle, "scanner_provenance": provenance}, datetime.now(timezone.utc))
        bundle["scanner_provenance"] = provenance
        for entry in bundle["images"]:
            require(shutil.disk_usage(base).free >= 4 * 1024**3, "Free disk fell below 4 GiB")
            output = output_root / entry["role"]
            output.mkdir()
            entry["outputs"], entry["receipts"] = {}, {}
            for stage in ("raw", "gate", "sbom"):
                name = "cp-evidence-" + uuid.uuid4().hex[:12]
                argv = docker_argv(base, entry, bundle, output, stage, name)
                started = datetime.now(timezone.utc).isoformat()
                try:
                    result = subprocess.run(argv, capture_output=True, timeout=1260)
                except subprocess.TimeoutExpired as exc:
                    # Stop only this runner's exact named scanner, retain it and all
                    # files for diagnosis; never prune/remove unrelated resources.
                    cleanup = record_timeout_cleanup(output / (stage + ".timeout.json"), name,
                                                     argv, started, "1260-second timeout")
                    raise EvidenceError(f"Scanner timed out; {cleanup}; preserved {name}") from exc
                finished = datetime.now(timezone.utc).isoformat()
                (output / (stage + ".log")).write_bytes(result.stdout + result.stderr)
                output_file = output / (stage + ".json")
                if output_file.is_file():
                    entry["outputs"][stage] = descriptor(output_file)
                receipt = {"schema_version": 1, "revision": revision, "role": entry["role"], "stage": stage,
                           "attempt_id": bundle["execution"]["attempt_id"],
                           "scanner": bundle["scanner"], "argv": trivy_args(stage), "docker_argv": argv,
                           "scanner_provenance_sha256": json_hash(bundle["scanner_provenance"]),
                           "container": name, "isolation": ISOLATION, "started_at": started, "finished_at": finished,
                           "exit_code": result.returncode, "archive_sha256": entry["archive"]["sha256"],
                           "database_sha256": db_hash, "output_sha256": entry["outputs"].get(stage, {}).get("sha256"),
                           "raw_sha256": entry["outputs"].get("raw", {}).get("sha256")}
                receipt_file = output / (stage + "-receipt.json")
                receipt_file.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
                entry["receipts"][stage] = descriptor(receipt_file)
                # Persist partial evidence, never print it as a passing bundle.
                bundle_identity = update_owned_bundle(bundle_output, bundle, bundle_identity)
                require(result.returncode == 0, f"{entry['role']} {stage} exited {result.returncode}; evidence preserved")
                require(output_file.is_file(), "Scanner succeeded without expected output")
            database_evidence(base, bundle["databases"], datetime.now(timezone.utc), 24)
        bundle["execution"].update(status="complete", finished_at=datetime.now(timezone.utc).isoformat())
        bundle_identity = update_owned_bundle(bundle_output, bundle, bundle_identity)
        return verify_bundle(root, bundle_output, revision)
    except BaseException as exc:
        # This terminates the adapter attempt, not necessarily its container.
        # Timeout cleanup has its own independently inspected state receipt.
        bundle["execution"].update(
            status="failed" if isinstance(exc, Exception) else "interrupted",
            finished_at=datetime.now(timezone.utc).isoformat(),
            error_type=type(exc).__name__,
        )
        try:
            update_owned_bundle(bundle_output, bundle, bundle_identity)
        except Exception as recording_error:
            # Do not replace the primary failure or overwrite a replaced file.
            # Messages/stderr may contain secrets and are intentionally absent.
            note = f"Execution status could not be saved: {type(recording_error).__name__}"
            exc.add_note(note)
            try:
                print(note, file=sys.stderr)
            except (OSError, ValueError):
                # Closed/broken diagnostic streams cannot mask the real failure.
                pass
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--revision", required=True, help="Exact final 40-character Git SHA")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path, metavar="BUNDLE")
    mode.add_argument("--execute", type=Path, metavar="PREPARED_BUNDLE", help="Explicitly run local offline scanners")
    parser.add_argument("--output-name", help="Fresh child directory name, required only for --execute")
    args = parser.parse_args(argv)
    try:
        if args.verify:
            result = verify_bundle(args.root, args.verify, args.revision)
        elif args.execute:
            result = execute_bundle(args.root, args.execute, args.revision, args.output_name)
        else:
            inventory = inventory_for(args.root, args.revision)
            result = {"mode": "plan-only", "inventory": inventory, "inventory_sha256": json_hash(inventory),
                      "scanner": {"image": TRIVY_IMAGE, "version": TRIVY_VERSION},
                      "isolation": ISOLATION, "images": plan_commands(inventory),
                      "warning": "No scans performed. Stage archives, OCI/build metadata and fresh DB snapshots first."}
        print(json.dumps(result, indent=2))
        return 0
    except (EvidenceError, OSError, ValueError, KeyError, TypeError, AttributeError,
            tarfile.TarError, subprocess.SubprocessError) as exc:
        print(f"Container evidence NOT accepted: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
