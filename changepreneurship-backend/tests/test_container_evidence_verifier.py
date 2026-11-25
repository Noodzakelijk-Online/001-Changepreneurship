"""Tiny synthetic evidence tests; these do not scan any real image."""
import copy
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path
import tarfile
from datetime import datetime, timezone

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/verify_container_evidence.py"
NOW = datetime(2026, 10, 20, 12, tzinfo=timezone.utc)
REVISION = "a" * 40


@pytest.fixture(scope="module")
def verifier():
    spec = importlib.util.spec_from_file_location("container_evidence", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture(scope="module")
def evidence_base(tmp_path_factory, verifier):
    """All 17 roles, tiny valid OCI metadata, no actual image/scanner claim."""
    tmp_path = tmp_path_factory.mktemp("evidence")
    def put(name, value, binary=False):
        data = value if binary else encoded(value)
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {"path": name, "sha256": digest(data)}

    config_bytes = encoded({"os": "linux", "architecture": "amd64",
                            "rootfs": {"type": "layers", "diff_ids": []}})
    config_id = "sha256:" + digest(config_bytes)
    manifest = {"schemaVersion": 2,
                "config": {"digest": config_id, "size": len(config_bytes)}, "layers": []}
    manifest_bytes = encoded(manifest)
    manifest_id = "sha256:" + digest(manifest_bytes)
    index = {"schemaVersion": 2, "manifests": [{"digest": manifest_id,
             "platform": {"os": "linux", "architecture": "amd64"}}]}
    index_bytes = encoded(index)
    index_id = "sha256:" + digest(index_bytes)
    inventory = {"schema_version": 1, "revision": REVISION,
                 "required_image_count": 17, "input_hashes": {"Dockerfile": "b" * 64},
                 "images": []}
    for n in range(17):
        entry = {"kind": "built" if n < 5 else "source", "role": f"role-{n}",
                 "reference": f"example/image-{n}:" + REVISION if n < 5
                 else f"example/image-{n}@{index_id}"}
        if n == 5:
            entry["reference"] = f"caddy:2.11.7-alpine@{index_id}"
        if n < 5:
            entry["build"] = {"command": ["docker", "build", "--platform", "linux/amd64",
                                           "--tag", entry["reference"], "."]}
        inventory["images"].append(entry)
    original_inventory = verifier.inventory_for
    verifier.inventory_for = lambda *_: inventory
    original_tree = verifier.committed_tree
    source_bytes = b"synthetic source\n"
    source_blob = hashlib.sha1(b"blob " + str(len(source_bytes)).encode() + b"\0" + source_bytes).hexdigest()
    source_records = [{"path": "app.py", "mode": "100644", "git_blob": source_blob,
                       "size": len(source_bytes), "sha256": digest(source_bytes)}]
    source_archive = io.BytesIO()
    with tarfile.open(fileobj=source_archive, mode="w", format=tarfile.PAX_FORMAT,
                      pax_headers={"comment": REVISION}) as archive:
        info = tarfile.TarInfo("app.py")
        info.mode, info.size = 0o644, len(source_bytes)
        archive.addfile(info, io.BytesIO(source_bytes))
    source_desc = put("source.tar", source_archive.getvalue(), True)
    source_manifest = put("source-manifest.json", {"schema_version": 1, "commit": REVISION,
        "tree": "d" * 40, "index_tree": "d" * 40, "source_sha256": source_desc["sha256"],
        "files": source_records, "verified_regular_files": 1,
        "logical_source_sha256": verifier.json_hash(source_records)})
    verifier.committed_tree = lambda *_: ("d" * 40, {"app.py": {"mode": "100644", "git_blob": source_blob}})
    tar_bytes = io.BytesIO()
    with tarfile.open(fileobj=tar_bytes, mode="w") as archive:
        for name, value in [("manifest.json", encoded([{
                "Config": "blobs/sha256/" + config_id[7:],
                "RepoTags": [e["reference"] for e in inventory["images"]], "Layers": []}])),
                ("blobs/sha256/" + config_id[7:], config_bytes)]:
            info = tarfile.TarInfo(name)
            info.size = len(value)
            archive.addfile(info, io.BytesIO(value))
    archive_desc = put("image.tar", tar_bytes.getvalue(), binary=True)
    dbs = {}
    for name, version in [("vuln", 2), ("java", 1)]:
        dbs[name] = {"database": put(f"{name}/trivy.db", b"tiny-db-" + name.encode(), True),
                     "metadata": put(f"{name}/metadata.json", {"Version": version,
                       "UpdatedAt": "2026-10-20T09:00:00Z", "DownloadedAt": "2026-10-20T09:05:00Z",
                       "NextUpdate": "2026-10-21T09:00:00Z"})}
    bundle = {"schema_version": 1, "revision": REVISION,
              "inventory_sha256": verifier.json_hash(inventory), "databases": dbs,
              "scanner": {"image": verifier.TRIVY_IMAGE, "version": "0.76.0"}, "images": []}
    bundle["source_snapshot"] = {"archive": source_desc, "manifest": source_manifest}
    bundle["execution"] = {"status": "complete", "attempt_id": "1" * 32,
                           "started_at": "2026-10-20T11:45:00Z", "finished_at": NOW.isoformat()}
    probe_name = "cp-evidence-" + "0" * 12
    inspection = put("scanner-inspection.json", [{"Id": verifier.TRIVY_CONFIG,
        "Os": "linux", "Architecture": "amd64", "RepoDigests": [verifier.TRIVY_IMAGE.split(":0.76.0")[0]
        + "@" + verifier.TRIVY_IMAGE.rsplit("@", 1)[1]]}])
    version_output = put("scanner-version.log", b"Version: 0.76.0\n", binary=True)
    probe = put("scanner-probe.json", {"container": probe_name, "argv": verifier.version_argv(probe_name),
       "exit_code": 0, "output_sha256": version_output["sha256"], "inspection_sha256": inspection["sha256"],
       "started_at": "2026-10-20T11:50:00Z", "finished_at": "2026-10-20T11:50:01Z"})
    bundle["scanner_provenance"] = {"inspection": inspection, "version_output": version_output, "receipt": probe}
    for item in inventory["images"]:
        role = item["role"]
        metadata = {"revision": REVISION, "reference": item["reference"],
                    "platform": "linux/amd64", "index_digest": index_id,
                    "manifest_digest": manifest_id, "config_digest": config_id,
                    "index": put(f"{role}/index.json", index),
                    "manifest": put(f"{role}/manifest.json", manifest),
                    "inspect": {"Id": index_id, "Os": "linux", "Architecture": "amd64",
                                "RepoTags": [item["reference"]]}}
        if item["kind"] == "built":
            metadata["build_receipt"] = {"revision": REVISION, "exit_code": 0,
              "argv": item["build"]["command"], "input_hashes": inventory["input_hashes"],
              "index_digest": index_id, "manifest_digest": manifest_id, "config_digest": config_id,
              "source_tree": "d" * 40, "source_snapshot_sha256": verifier.json_hash(bundle["source_snapshot"]),
              "source_before_sha256": verifier.json_hash(source_records),
              "source_after_sha256": verifier.json_hash(source_records),
              "started_at": "2026-10-20T11:00:00Z", "finished_at": "2026-10-20T11:05:00Z"}
        raw = {"SchemaVersion": 2, "Trivy": {"Version": "0.76.0"},
               "ReportID": "test-report-" + role, "CreatedAt": "2026-10-20T11:59:00Z",
               "ArtifactID": "sha256:" + "f" * 64, "ArtifactName": "/input/image.tar",
               "ArtifactType": "container_image", "Metadata": {"ImageID": config_id,
                 "ImageConfig": {"os": "linux", "architecture": "amd64"}},
               "Results": [{"Target": "synthetic-alpine", "Class": "os-pkgs", "Type": "alpine",
                            "Packages": [{"ID": "pkg@1", "Name": "pkg", "Version": "1"}]}]}
        sbom = {"bomFormat": "CycloneDX", "specVersion": "1.7", "version": 1,
                "serialNumber": "urn:uuid:5ab77e5e-cd68-4ced-9b23-8fbb84621b1c",
                "metadata": {"timestamp": "2026-10-20T11:59:05Z", "tools": {"components": [
                  {"type": "application", "group": "aquasecurity", "name": "trivy", "version": "0.76.0"}]},
                  "component": {"type": "container", "name": "/input/image.tar", "bom-ref": "root",
                    "properties": [{"name": "aquasecurity:trivy:ImageID", "value": config_id}]}},
                "components": [{"type": "library", "name": "pkg", "version": "1", "bom-ref": "pkg@1"}]}
        entry = {"role": role, "archive": archive_desc,
                 "metadata": put(f"{role}/metadata.json", metadata), "outputs": {}, "receipts": {}}
        for stage_index, (stage, output) in enumerate([("raw", raw), ("gate", raw), ("sbom", sbom)]):
            desc = put(f"{role}/{stage}.json", output)
            entry["outputs"][stage] = desc
            receipt = {"schema_version": 1, "revision": REVISION, "role": role,
                       "attempt_id": bundle["execution"]["attempt_id"],
                       "stage": stage, "scanner": bundle["scanner"],
                       "argv": verifier.trivy_args(stage), "isolation": verifier.ISOLATION,
                       "started_at": f"2026-10-20T11:59:0{stage_index * 2}Z",
                       "finished_at": f"2026-10-20T11:59:0{stage_index * 2 + 1}Z",
                       "exit_code": 0, "archive_sha256": archive_desc["sha256"],
                       "database_sha256": verifier.json_hash(dbs),
                       "output_sha256": desc["sha256"],
                       "raw_sha256": entry["outputs"]["raw"]["sha256"]}
            receipt["container"] = probe_name
            receipt["docker_argv"] = verifier.docker_argv(tmp_path, entry, bundle,
                tmp_path / role, stage, probe_name)
            receipt["scanner_provenance_sha256"] = verifier.json_hash(bundle["scanner_provenance"])
            entry["receipts"][stage] = put(f"{role}/{stage}-receipt.json", receipt)
        bundle["images"].append(entry)
    put("bundle.json", bundle)
    yield tmp_path, bundle, put
    verifier.inventory_for = original_inventory
    verifier.committed_tree = original_tree


@pytest.fixture
def evidence(evidence_base):
    folder, bundle, original_put = evidence_base
    previous = {}
    def put(name, value, binary=False):
        path = folder / name
        if name not in previous:
            previous[name] = path.read_bytes() if path.exists() else None
        return original_put(name, value, binary)
    yield folder, copy.deepcopy(bundle), put
    for name, value in previous.items():
        path = folder / name
        if value is not None:
            path.write_bytes(value)
        elif path.exists():
            path.unlink()


def verify(verifier, evidence):
    folder, bundle, put = evidence
    put("bundle.json", bundle)
    return verifier.verify_bundle(ROOT, folder / "bundle.json", REVISION, now=NOW)


def rewrite(evidence, entry, section, key, change):
    folder, _, put = evidence
    descriptor = entry[section][key] if key else entry[section]
    value = json.loads((folder / descriptor["path"]).read_text())
    change(value)
    new = put(descriptor["path"], value)
    if key:
        entry[section][key] = new
    else:
        entry[section] = new
    return new


def test_full_17_synthetic_bundle_passes(verifier, evidence):
    result = verify(verifier, evidence)
    assert result["verified_image_count"] == 17
    assert result["high_critical_count"] == 0


@pytest.mark.parametrize("role, module_version, linked, severity, error", [
    ("role-5", "v2.11.7", True, None, None),
    ("role-6", "v2.11.7", True, None, "Malformed package inventory"),
    ("role-5", "v2.11.6", True, None, "Malformed package inventory"),
    ("role-5", "v2.11.7", False, None, "Malformed package inventory"),
    ("role-5", "v2.11.7", True, "HIGH", "HIGH/CRITICAL"),
])
def test_caddy_root_is_bound_to_versioned_source_and_does_not_hide_findings(
    verifier, evidence, role, module_version, linked, severity, error,
):
    entry = next(item for item in evidence[1]["images"] if item["role"] == role)
    module = "github.com/caddyserver/caddy/v2"
    identity = f"{module}@{module_version}"
    layer = {"Digest": "sha256:" + "a" * 64, "DiffID": "sha256:" + "b" * 64}
    result = {"Type": "gobinary", "Class": "lang-pkgs", "Target": "usr/bin/caddy", "Packages": [
        {"ID": "caddy", "Name": "caddy", "AnalyzedBy": "gobinary", "Relationship": "root",
         "Identifier": {"PURL": "pkg:golang/caddy"}, "Layer": layer, "DependsOn": [identity] if linked else []},
        {"ID": identity, "Name": module, "Version": module_version, "AnalyzedBy": "gobinary",
         "Identifier": {"PURL": f"pkg:golang/{identity}"}, "Layer": layer},
    ]}
    if severity:
        result["Vulnerabilities"] = [{"VulnerabilityID": "CVE-2025-0001", "PkgName": module,
                                      "InstalledVersion": module_version, "Severity": severity}]
    for stage in ("raw", "gate"):
        rewrite(evidence, entry, "outputs", stage, lambda report: report["Results"].append(result))
    for stage in ("raw", "gate", "sbom"):
        rewrite(evidence, entry, "receipts", stage, lambda receipt: receipt.update(
            raw_sha256=entry["outputs"]["raw"]["sha256"], output_sha256=entry["outputs"][stage]["sha256"],
        ))
    if error:
        with pytest.raises(verifier.EvidenceError, match=error):
            verify(verifier, evidence)
    else:
        assert verify(verifier, evidence)["verified_image_count"] == 17


@pytest.mark.parametrize("pinned, same_layer, accepted", [
    ("v2.11.9", True, True),
    ("v2.11.8", True, False),
    ("v2.11.9", False, False),
    (None, True, False),
])
def test_built_caddy_root_requires_its_pinned_module_on_the_same_layer(verifier, pinned, same_layer, accepted):
    module = "github.com/caddyserver/caddy/v2"
    identity = f"{module}@v2.11.9"
    name = "local.changepreneurship/caddy"
    layer = {"Digest": "sha256:" + "a" * 64, "DiffID": "sha256:" + "b" * 64}
    root = {"ID": name, "Name": name, "AnalyzedBy": "gobinary", "Relationship": "root",
            "Identifier": {"PURL": f"pkg:golang/{name}"}, "Layer": layer, "DependsOn": [identity]}
    dependency = {"ID": identity, "Name": module, "Version": "v2.11.9", "AnalyzedBy": "gobinary",
                  "Identifier": {"PURL": f"pkg:golang/{identity}"},
                  "Layer": layer if same_layer else {**layer, "Digest": "sha256:" + "c" * 64}}
    result = {"Type": "gobinary", "Class": "lang-pkgs", "Target": "usr/bin/caddy"}
    assert verifier._versioned_caddy_root(result, [root, dependency], root, None, pinned) is accepted


@pytest.mark.parametrize("change", [
    lambda b: b["images"].pop(),
    lambda b: b["images"].append(copy.deepcopy(b["images"][0])),
    lambda b: b.update(revision="c" * 40),
    lambda b: b.update(inventory_sha256="0" * 64),
    lambda b: b["scanner"].update(version="0.69.0"),
    lambda b: b["images"][0]["archive"].update(sha256="0" * 64),
    lambda b: b["images"][0]["metadata"].update(path="../escape.json"),
])
def test_partial_duplicate_stale_or_unbound_bundle_fails(verifier, evidence, change):
    change(evidence[1])
    with pytest.raises(verifier.EvidenceError):
        verify(verifier, evidence)


@pytest.mark.parametrize("change", [
    lambda r: r.update(exit_code=1),
    lambda r: r.update(argv=r["argv"] + ["--ignore-unfixed"]),
    lambda r: r.update(database_sha256="0" * 64),
    lambda r: r.update(output_sha256="0" * 64),
    lambda r: r.update(finished_at="2026-10-21T00:00:00Z"),
    lambda r: r["isolation"].update(network="bridge"),
])
def test_receipt_cannot_hide_filter_or_scanner_failure(verifier, evidence, change):
    rewrite(evidence, evidence[1]["images"][0], "receipts", "raw", change)
    with pytest.raises(verifier.EvidenceError):
        verify(verifier, evidence)


@pytest.mark.parametrize("change", [
    lambda r: r.pop("Results"),
    lambda r: r.update(Results=[]),
    lambda r: r["Results"][0].pop("Packages"),
    lambda r: r["Results"][0].update(Vulnerabilities=None),
    lambda r: r.update(SchemaVersion=1),
    lambda r: r["Metadata"].update(ImageID="sha256:" + "0" * 64),
    lambda r: r["Results"][0].update(ExperimentalModifiedFindings=[{"Status": "suppressed"}]),
    lambda r: r["Results"][0].update(Vulnerabilities=[{"VulnerabilityID": "CVE-X", "PkgName": "pkg",
                                                   "InstalledVersion": "1", "Severity": "BOGUS"}]),
])
def test_incomplete_raw_never_counts_as_clean(verifier, evidence, change):
    entry = evidence[1]["images"][0]
    descriptor = rewrite(evidence, entry, "outputs", "raw", change)
    rewrite(evidence, entry, "receipts", "raw", lambda r: r.update(
        output_sha256=descriptor["sha256"], raw_sha256=descriptor["sha256"]))
    with pytest.raises(verifier.EvidenceError):
        verify(verifier, evidence)


@pytest.mark.parametrize("stage,change", [
    ("sbom", lambda s: s.update(components=[])),
    ("sbom", lambda s: s["metadata"]["component"]["properties"][0].update(value="sha256:" + "0" * 64)),
    ("sbom", lambda s: s["metadata"]["tools"]["components"][0].update(version="0.69.0")),
    ("gate", lambda s: s.update(Results=[])),
])
def test_gate_and_sbom_bound_to_real_raw(verifier, evidence, stage, change):
    entry = evidence[1]["images"][0]
    descriptor = rewrite(evidence, entry, "outputs", stage, change)
    rewrite(evidence, entry, "receipts", stage,
            lambda r: r.update(output_sha256=descriptor["sha256"]))
    with pytest.raises(verifier.EvidenceError):
        verify(verifier, evidence)


def test_real_inventory_plan_has_all_roles_and_no_execution(verifier, monkeypatch):
    monkeypatch.setattr(verifier.subprocess, "run", lambda *a, **k: pytest.fail("plan ran a subprocess"))
    inventory = {"images": [{"role": f"image-{n}"} for n in range(17)]}
    plan = verifier.plan_commands(inventory)
    assert len(plan) == 17
    assert all(item["stages"]["raw"][0:2] == ["image", "--input"] for item in plan)
    assert "--severity" in plan[0]["stages"]["raw"]
    assert "--ignorefile=" in plan[0]["stages"]["raw"]


def test_duplicate_json_keys_rejected(verifier):
    with pytest.raises(verifier.EvidenceError):
        verifier.parse_json(b'{"revision":"a","revision":"b"}')


@pytest.mark.parametrize("value", [b"", b"null", b"[]", b'{"images":null}', b'{"x":NaN}'])
def test_malformed_bundles_fail_closed(verifier, evidence, value):
    folder, _, put = evidence
    put("broken.json", value, binary=True)
    with pytest.raises(verifier.EvidenceError):
        verifier.verify_bundle(ROOT, folder / "broken.json", REVISION, now=NOW)


@pytest.mark.parametrize("field,value", [
    ("UpdatedAt", "2026-10-18T09:00:00Z"),
    ("DownloadedAt", "2026-10-21T09:00:00Z"),
    ("NextUpdate", "2026-10-20T10:00:00Z"),
    ("Version", 1),
])
def test_database_freshness_and_schema_required(verifier, evidence, field, value):
    folder, bundle, put = evidence
    descriptor = bundle["databases"]["vuln"]["metadata"]
    metadata = json.loads((folder / descriptor["path"]).read_bytes())
    metadata[field] = value
    bundle["databases"]["vuln"]["metadata"] = put(descriptor["path"], metadata)
    with pytest.raises(verifier.EvidenceError):
        verify(verifier, evidence)


@pytest.mark.parametrize("change", [
    lambda m: m.update(platform="linux/arm64"),
    lambda m: m.update(reference="example/not-this-image"),
    lambda m: m.update(config_digest="sha256:" + "0" * 64),
    lambda m: m["inspect"].update(Id="sha256:" + "0" * 64),
    lambda m: m["build_receipt"].update(argv=["docker", "build", "."]),
    lambda m: m["build_receipt"].update(exit_code=1),
    lambda m: m["build_receipt"].update(config_digest="sha256:" + "0" * 64),
    lambda m: m["build_receipt"].update(source_after_sha256="0" * 64),
    lambda m: m["build_receipt"].update(source_snapshot_sha256="0" * 64),
    lambda m: m["build_receipt"].update(finished_at="2026-10-21T00:00:00Z"),
])
def test_image_build_and_platform_binding(verifier, evidence, change):
    rewrite(evidence, evidence[1]["images"][0], "metadata", None, change)
    with pytest.raises(verifier.EvidenceError):
        verify(verifier, evidence)


@pytest.mark.parametrize("severity", ["HIGH", "CRITICAL"])
@pytest.mark.parametrize("gate_hides", [False, True])
def test_actual_high_findings_cannot_be_hidden_or_excepted(verifier, evidence, severity, gate_hides):
    entry = evidence[1]["images"][0]
    finding = {"VulnerabilityID": "CVE-2025-3887", "PkgName": "pkg",
               "InstalledVersion": "1", "Severity": severity}
    raw_desc = rewrite(evidence, entry, "outputs", "raw",
                       lambda r: r["Results"][0].update(Vulnerabilities=[finding]))
    for stage in ("raw", "gate", "sbom"):
        rewrite(evidence, entry, "receipts", stage,
                lambda r: r.update(raw_sha256=raw_desc["sha256"]))
    rewrite(evidence, entry, "receipts", "raw", lambda r: r.update(output_sha256=raw_desc["sha256"]))
    if not gate_hides:
        gate_desc = rewrite(evidence, entry, "outputs", "gate",
                            lambda r: r["Results"][0].update(Vulnerabilities=[finding]))
        rewrite(evidence, entry, "receipts", "gate", lambda r: r.update(output_sha256=gate_desc["sha256"]))
    with pytest.raises(verifier.EvidenceError, match="HIGH/CRITICAL"):
        verify(verifier, evidence)


def test_omitted_vulnerabilities_needs_valid_execution_not_just_zero_arrays(verifier, evidence):
    entry = evidence[1]["images"][0]
    entry["receipts"].pop("raw")
    with pytest.raises(verifier.EvidenceError, match="Incomplete stage"):
        verify(verifier, evidence)


@pytest.mark.parametrize("field", ["inspection", "version_output", "receipt"])
def test_scanner_provenance_required(verifier, evidence, field):
    evidence[1]["scanner_provenance"].pop(field)
    with pytest.raises(verifier.EvidenceError):
        verify(verifier, evidence)


def test_changed_outer_docker_argv_is_rejected(verifier, evidence):
    rewrite(evidence, evidence[1]["images"][0], "receipts", "raw",
            lambda r: r["docker_argv"].extend(["--env", "TRIVY_IGNORE_UNFIXED=true"]))
    with pytest.raises(verifier.EvidenceError, match="Docker execution argv"):
        verify(verifier, evidence)


def test_verify_does_not_invoke_docker(verifier, evidence, monkeypatch):
    monkeypatch.setattr(verifier.subprocess, "run", lambda *a, **k: pytest.fail("verification invoked a subprocess"))
    assert verify(verifier, evidence)["verified_image_count"] == 17


def test_mount_argv_is_network_none_and_socket_free(verifier, evidence):
    folder, bundle, _ = evidence
    argv = verifier.docker_argv(folder, bundle["images"][0], bundle, folder / "role-0", "raw", "cp-evidence-123456789abc")
    assert argv[argv.index("--network") + 1] == "none"
    assert argv[argv.index("--pull") + 1] == "never"
    assert "--read-only" in argv and "--no-healthcheck" in argv
    assert all("docker.sock" not in arg for arg in argv)
    assert all(".env" not in arg for arg in argv)
    assert "--mount" in argv


def test_execute_refuses_existing_directory_before_docker(verifier, evidence, monkeypatch):
    folder, bundle, put = evidence
    put("bundle.json", bundle)
    monkeypatch.setattr(verifier, "prepared_evidence", lambda *a: (folder, bundle, {}, "x", {}))
    monkeypatch.setattr(verifier.subprocess, "run", lambda *a, **k: pytest.fail("existing output started Docker"))
    with pytest.raises(verifier.EvidenceError, match="already exist"):
        verifier.execute_bundle(ROOT, folder / "bundle.json", REVISION, "role-0")


def test_execute_refuses_low_disk_before_docker(verifier, evidence, monkeypatch):
    folder, bundle, _ = evidence
    monkeypatch.setattr(verifier, "prepared_evidence", lambda *a: (folder, bundle, {}, "x", {}))
    monkeypatch.setattr(verifier.shutil, "disk_usage", lambda *a: type("Disk", (), {"free": 1})())
    monkeypatch.setattr(verifier.subprocess, "run", lambda *a, **k: pytest.fail("low disk started Docker"))
    with pytest.raises(verifier.EvidenceError, match="4 GiB"):
        verifier.execute_bundle(ROOT, folder / "bundle.json", REVISION, "fresh")


def test_default_cli_only_plans(verifier, monkeypatch, capsys):
    inventory = {"images": [{"role": f"role-{n}"} for n in range(17)]}
    monkeypatch.setattr(verifier, "inventory_for", lambda *a: inventory)
    monkeypatch.setattr(verifier, "execute_bundle", lambda *a: pytest.fail("default execution"))
    assert verifier.main(["--revision", REVISION]) == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "plan-only"


@pytest.mark.parametrize("stage", ["raw", "gate", "sbom"])
def test_renamed_output_rejected_even_with_matching_hash(verifier, evidence, stage):
    folder, bundle, put = evidence
    entry = bundle["images"][0]
    data = (folder / entry["outputs"][stage]["path"]).read_bytes()
    entry["outputs"][stage] = put(f"role-0/renamed-{stage}.json", data, True)
    with pytest.raises(verifier.EvidenceError, match="exact filename"):
        verify(verifier, evidence)


def test_cross_directory_raw_cannot_supply_a_different_conversion_input(verifier, evidence):
    folder, bundle, put = evidence
    entry = bundle["images"][0]
    data = (folder / entry["outputs"]["raw"]["path"]).read_bytes()
    entry["outputs"]["raw"] = put("other/role-0/raw.json", data, True)
    with pytest.raises(verifier.EvidenceError, match="same fresh role directory"):
        verify(verifier, evidence)


def test_snapshot_must_cover_all_committed_source(verifier, evidence):
    folder, bundle, put = evidence
    desc = bundle["source_snapshot"]["manifest"]
    manifest = json.loads((folder / desc["path"]).read_bytes())
    manifest["files"] = []
    bundle["source_snapshot"]["manifest"] = put(desc["path"], manifest)
    with pytest.raises(verifier.EvidenceError, match="manifest is incomplete"):
        verify(verifier, evidence)


def test_version_probe_has_explicit_bounded_hardening(verifier):
    argv = verifier.version_argv("cp-evidence-123456789abc")
    for flag, value in [("--network", "none"), ("--pull", "never"), ("--memory", "128m"),
                        ("--memory-swap", "128m"), ("--user", "65534:65534"), ("--cap-drop", "ALL")]:
        assert argv[argv.index(flag) + 1] == value
    assert "--read-only" in argv and "--pids-limit" in argv


def test_owned_bundle_replacement_detected(verifier, tmp_path):
    path = tmp_path / "owned.json"
    path.write_text("{}")
    identity = verifier.owned_identity(path)
    updated = verifier.update_owned_bundle(path, {"changed": True}, identity)
    assert json.loads(path.read_text()) == {"changed": True}
    assert updated == verifier.owned_identity(path)
    with pytest.raises(verifier.EvidenceError, match="identity changed"):
        verifier.update_owned_bundle(path, {}, (999, 999))


def test_execute_rejects_dangling_bundle_symlink_before_docker(verifier, evidence, monkeypatch):
    folder, bundle, _ = evidence
    monkeypatch.setattr(verifier, "prepared_evidence", lambda *a: (folder, bundle, {}, "x", {}))
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda p: True if p.name == "dangling.bundle.json" else original(p))
    monkeypatch.setattr(verifier.subprocess, "run", lambda *a, **k: pytest.fail("symlink started Docker"))
    with pytest.raises(verifier.EvidenceError, match="already exist"):
        verifier.execute_bundle(ROOT, folder / "bundle.json", REVISION, "dangling")


def test_actual_checkout_cli_derives_all_17_without_docker():
    """Real read-only Git/generator path; not a mocked inventory acceptance."""
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                          check=True, capture_output=True, timeout=15).stdout.decode().strip()
    result = subprocess.run([sys.executable, str(SCRIPT), "--root", str(ROOT), "--revision", head],
                            capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode()
    plan = json.loads(result.stdout)
    assert plan["mode"] == "plan-only"
    assert plan["inventory"]["revision"] == head
    images = plan["inventory"]["images"]
    assert len(images) == 17
    assert sum(image["kind"] == "built" for image in images) == 12
    assert sum(image["kind"] == "source" for image in images) == 5
    assert next(image for image in images if image["role"] == "caddy-runtime")["caddy_module_version"] == "v2.11.9"
    assert next(image for image in images if image["role"] == "backend-python-toolchain")["kind"] == "built"
    assert next(image for image in images if image["role"] == "postgres-runtime")["kind"] == "built"
    assert next(image for image in images if image["role"] == "clamav-runtime")["kind"] == "built"
    assert next(image for image in images if image["role"] == "redisinsight-runtime")["kind"] == "built"
    e2e = next(image for image in images if image["role"] == "frontend-e2e")
    assert e2e["build"]["args"]["VITE_APP_MODE"] == "E2E"


def test_source_pin_digest_mismatch_rejected(verifier, evidence):
    entry = evidence[1]["images"][5]
    def change(metadata):
        metadata["index_digest"] = "sha256:" + "0" * 64
    rewrite(evidence, entry, "metadata", None, change)
    with pytest.raises(verifier.EvidenceError, match="index/manifest"):
        verify(verifier, evidence)


@pytest.fixture
def fake_runner(verifier, evidence, monkeypatch):
    """Exercise adapter control flow without calling Docker or scanning anything."""
    folder, bundle, put = evidence
    put("prepared.json", bundle)
    original_raw = json.loads((folder / bundle["images"][0]["outputs"]["raw"]["path"]).read_bytes())
    original_sbom = json.loads((folder / bundle["images"][0]["outputs"]["sbom"]["path"]).read_bytes())
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW
    monkeypatch.setattr(verifier, "datetime", FixedDatetime)
    monkeypatch.setattr(verifier.shutil, "disk_usage", lambda *a: type("Disk", (), {"free": 8 * 1024**3})())
    calls = []
    def run(argv, **kwargs):
        calls.append(argv)
        if argv[:3] == ["docker", "image", "inspect"]:
            return subprocess.CompletedProcess(argv, 0, encoded([{
                "Id": verifier.TRIVY_CONFIG, "Os": "linux", "Architecture": "amd64",
                "RepoDigests": ["aquasec/trivy@" + verifier.TRIVY_IMAGE.rsplit("@", 1)[1]],
                "Config": {"Env": ["PATH=/usr/bin"]}}]), b"")
        if argv[-1] == "--version":
            return subprocess.CompletedProcess(argv, 0, b"Version: 0.76.0\n", b"")
        assert argv[:2] == ["docker", "run"]
        output_mount = next(arg for arg in argv if arg.startswith("type=bind,source=") and arg.endswith(",target=/output"))
        output = Path(output_mount[len("type=bind,source="):-len(",target=/output")])
        stage = argv[argv.index("--output") + 1].split("/")[-1].split(".")[0]
        if stage == "raw":
            raw = copy.deepcopy(original_raw)
            raw["CreatedAt"] = NOW.isoformat()
            (output / "raw.json").write_bytes(encoded(raw))
        elif stage == "gate":
            (output / "gate.json").write_bytes((output / "raw.json").read_bytes())
        else:
            sbom = copy.deepcopy(original_sbom)
            sbom["metadata"]["timestamp"] = NOW.isoformat()
            (output / "sbom.json").write_bytes(encoded(sbom))
        return subprocess.CompletedProcess(argv, 0, b"synthetic adapter success; not a real scan", b"")
    monkeypatch.setattr(verifier.subprocess, "run", run)
    return folder, calls, run


def test_explicit_adapter_produces_all_17_bound_records_with_fake_transport(verifier, fake_runner):
    folder, calls, _ = fake_runner
    result = verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "fake-run")
    assert result["verified_image_count"] == 17
    assert len(calls) == 53  # inspect + version + 17 * 3 stages, all mocked
    assert (folder / "fake-run.bundle.json").is_file()
    execution = json.loads((folder / "fake-run.bundle.json").read_bytes())["execution"]
    assert execution["status"] == "complete"
    assert "error_type" not in execution
    assert all("none" in call for call in calls[1:])


def test_version_probe_timeout_stops_only_owned_name(verifier, fake_runner, monkeypatch):
    folder, calls, original = fake_runner
    def timeout(argv, **kwargs):
        if argv[-1] == "--version":
            calls.append(argv)
            raise subprocess.TimeoutExpired(argv, 30)
        if argv[:2] == ["docker", "stop"]:
            calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        if argv[:3] == ["docker", "inspect", "--type"]:
            calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, encoded({"Status": "exited", "Running": False,
                "Paused": False, "Restarting": False}), b"")
        return original(argv, **kwargs)
    monkeypatch.setattr(verifier.subprocess, "run", timeout)
    with pytest.raises(verifier.EvidenceError, match="version probe timed out"):
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "probe-timeout")
    name = calls[-3][calls[-3].index("--name") + 1]
    assert calls[-2] == ["docker", "stop", "--timeout", "15", name]
    assert calls[-1] == ["docker", "inspect", "--type", "container", "--format", "{{json .State}}", name]
    receipt = json.loads((folder / "probe-timeout/scanner-version-timeout.json").read_bytes())
    assert receipt["cleanup"]["status"] == "confirmed_stopped"


def test_scan_failure_preserves_nonpassing_partial_bundle(verifier, fake_runner, monkeypatch):
    folder, _, original = fake_runner
    def fail(argv, **kwargs):
        if "--input" in argv:
            return subprocess.CompletedProcess(argv, 137, b"", b"synthetic OOM")
        return original(argv, **kwargs)
    monkeypatch.setattr(verifier.subprocess, "run", fail)
    with pytest.raises(verifier.EvidenceError, match="exited 137"):
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "scan-failed")
    partial = folder / "scan-failed.bundle.json"
    assert partial.is_file()
    partial_data = json.loads(partial.read_bytes())
    assert partial_data["execution"]["status"] == "failed"
    assert partial_data["execution"]["error_type"] == "EvidenceError"
    assert partial_data["execution"]["finished_at"] == NOW.isoformat()
    assert all("outputs" not in entry for entry in partial_data["images"][1:])
    with pytest.raises(verifier.EvidenceError):
        verifier.verify_bundle(ROOT, partial, REVISION, now=NOW)


@pytest.mark.parametrize("identifier", ["index", "manifest", "config"])
def test_scanner_accepts_real_docker_id_semantics(verifier, identifier):
    digests = {"index": verifier.TRIVY_IMAGE.rsplit("@", 1)[1],
               "manifest": verifier.TRIVY_MANIFEST, "config": verifier.TRIVY_CONFIG}
    verifier.scanner_image_identity([{"Id": digests[identifier], "Os": "linux", "Architecture": "amd64",
        "RepoDigests": ["aquasec/trivy@" + digests["index"]]}])


@pytest.mark.parametrize("change", [lambda i: i.update(Id="sha256:" + "0" * 64),
    lambda i: i.update(Architecture="arm64"), lambda i: i.update(RepoDigests=[]),
    lambda i: i.update(RepoDigests=["other/repository@" + "0" * 64])])
def test_scanner_rejects_unbound_or_wrong_platform_image(verifier, change):
    inspection = {"Id": verifier.TRIVY_CONFIG, "Os": "linux", "Architecture": "amd64",
                  "RepoDigests": ["aquasec/trivy@" + verifier.TRIVY_IMAGE.rsplit("@", 1)[1]]}
    change(inspection)
    with pytest.raises(verifier.EvidenceError, match="Scanner inspection"):
        verifier.scanner_image_identity([inspection])


def test_mixed_attempt_receipt_rejected(verifier, evidence):
    rewrite(evidence, evidence[1]["images"][0], "receipts", "raw", lambda r: r.update(attempt_id="2" * 32))
    with pytest.raises(verifier.EvidenceError, match="Mixed execution attempts"):
        verify(verifier, evidence)


def test_version_failure_cannot_inherit_previous_green_bundle(verifier, fake_runner, monkeypatch):
    folder, _, original = fake_runner
    def fail(argv, **kwargs):
        if argv[-1] == "--version":
            return subprocess.CompletedProcess(argv, 1, b"", b"synthetic probe failure")
        return original(argv, **kwargs)
    monkeypatch.setattr(verifier.subprocess, "run", fail)
    with pytest.raises(verifier.EvidenceError):
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "probe-failed")
    partial = folder / "probe-failed.bundle.json"
    data = json.loads(partial.read_bytes())
    assert data["execution"]["status"] == "failed"
    assert data["execution"]["error_type"] == "EvidenceError"
    assert data["execution"]["finished_at"] == NOW.isoformat()
    assert "scanner_provenance" not in data
    assert all("outputs" not in entry and "receipts" not in entry for entry in data["images"])
    with pytest.raises(verifier.EvidenceError, match="completed full-inventory"):
        verifier.verify_bundle(ROOT, partial, REVISION, now=NOW)


@pytest.mark.parametrize("error", [OSError("private synthetic host path"),
    subprocess.CalledProcessError(125, ["private synthetic command"], stderr=b"private synthetic token")])
def test_inspection_error_closes_attempt_without_recording_private_message(
    verifier, fake_runner, monkeypatch, error,
):
    folder, _, _ = fake_runner
    name = "inspect-failed-" + type(error).__name__
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(verifier.subprocess, "run", fail)
    with pytest.raises(type(error)) as caught:
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, name)
    assert caught.value is error
    partial = folder / (name + ".bundle.json")
    data = json.loads(partial.read_bytes())
    assert data["execution"]["status"] == "failed"
    assert data["execution"]["finished_at"] == NOW.isoformat()
    assert data["execution"]["error_type"] == type(error).__name__
    assert "private synthetic" not in partial.read_text()
    assert "scanner_provenance" not in data


@pytest.mark.parametrize("error", [KeyboardInterrupt("private synthetic interruption"), SystemExit(130)])
def test_interruption_is_recorded_and_reraised_not_swallowed(verifier, fake_runner, monkeypatch, error):
    folder, _, original = fake_runner
    name = "interrupted-" + type(error).__name__
    def interrupted(argv, **kwargs):
        if argv[-1] == "--version":
            raise error
        return original(argv, **kwargs)
    monkeypatch.setattr(verifier.subprocess, "run", interrupted)
    with pytest.raises(type(error)) as caught:
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, name)
    assert caught.value is error
    partial = folder / (name + ".bundle.json")
    data = json.loads(partial.read_bytes())
    assert data["execution"]["status"] == "interrupted"
    assert data["execution"]["error_type"] == type(error).__name__
    assert data["execution"]["finished_at"] == NOW.isoformat()
    assert "private synthetic" not in partial.read_text()


def test_final_verification_failure_cannot_leave_a_complete_execution(verifier, fake_runner, monkeypatch):
    folder, _, _ = fake_runner
    failure = verifier.EvidenceError("private synthetic final verification detail")
    def fail(*args, **kwargs):
        assert json.loads((folder / "verify-failed.bundle.json").read_bytes())["execution"]["status"] == "complete"
        raise failure
    monkeypatch.setattr(verifier, "verify_bundle", fail)
    with pytest.raises(verifier.EvidenceError) as caught:
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "verify-failed")
    assert caught.value is failure
    partial = folder / "verify-failed.bundle.json"
    data = json.loads(partial.read_bytes())
    assert data["execution"]["status"] == "failed"
    assert data["execution"]["error_type"] == "EvidenceError"
    assert "private synthetic" not in partial.read_text()
    assert all(len(entry["receipts"]) == 3 for entry in data["images"])


def test_status_write_error_preserves_primary_failure_and_reports_only_safe_type(
    verifier, fake_runner, monkeypatch, capsys,
):
    folder, _, _ = fake_runner
    failure = OSError("private synthetic primary path")
    def fail(*args, **kwargs):
        raise failure
    def write_failed(*args, **kwargs):
        raise PermissionError("private synthetic record path")
    monkeypatch.setattr(verifier.subprocess, "run", fail)
    monkeypatch.setattr(verifier, "update_owned_bundle", write_failed)
    with pytest.raises(OSError) as caught:
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "write-failed")
    assert caught.value is failure
    assert failure.__notes__ == ["Execution status could not be saved: PermissionError"]
    error_output = capsys.readouterr().err
    assert "Execution status could not be saved: PermissionError" in error_output
    assert "private synthetic" not in error_output
    # A storage failure cannot truthfully be reported as a saved terminal status.
    assert json.loads((folder / "write-failed.bundle.json").read_bytes())["execution"]["status"] == "running"


def test_closed_stderr_during_status_failure_does_not_mask_original_error(verifier, fake_runner, monkeypatch):
    folder, _, _ = fake_runner
    failure = OSError("private synthetic primary failure")
    def fail(*args, **kwargs):
        raise failure
    def write_failed(*args, **kwargs):
        raise PermissionError("private synthetic record failure")
    monkeypatch.setattr(verifier.subprocess, "run", fail)
    monkeypatch.setattr(verifier, "update_owned_bundle", write_failed)
    closed = io.StringIO()
    closed.close()
    with monkeypatch.context() as local:
        local.setattr(verifier.sys, "stderr", closed)
        with pytest.raises(OSError) as caught:
            verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "closed-stderr")
    assert caught.value is failure
    assert failure.__notes__ == ["Execution status could not be saved: PermissionError"]


def test_replaced_bundle_is_not_overwritten_to_record_failure(verifier, fake_runner, monkeypatch, capsys):
    folder, _, _ = fake_runner
    failure = OSError("private synthetic inspection failure")
    replacement = b"preserved unrelated replacement"
    def fail(*args, **kwargs):
        path = folder / "replaced.bundle.json"
        path.rename(folder / "original.bundle.json")
        path.write_bytes(replacement)
        raise failure
    monkeypatch.setattr(verifier.subprocess, "run", fail)
    with pytest.raises(OSError) as caught:
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, "replaced")
    assert caught.value is failure
    assert (folder / "replaced.bundle.json").read_bytes() == replacement
    assert json.loads((folder / "original.bundle.json").read_bytes())["execution"]["status"] == "running"
    assert failure.__notes__ == ["Execution status could not be saved: EvidenceError"]
    assert "private synthetic" not in capsys.readouterr().err


@pytest.mark.parametrize("stage", ["probe", "raw"])
@pytest.mark.parametrize("cleanup_failure", ["nonzero", "timeout", "oserror", "still_running",
    "inspect_nonzero", "inspect_timeout", "inspect_oserror", "inspect_json", "inspect_fields", "restarting"])
def test_timeout_preserves_primary_failure_and_reports_unconfirmed_stop(
    verifier, fake_runner, monkeypatch, stage, cleanup_failure,
):
    folder, calls, original = fake_runner
    def failed_cleanup(argv, **kwargs):
        is_target = argv[-1] == "--version" if stage == "probe" else "--input" in argv
        if is_target:
            calls.append(argv)
            raise subprocess.TimeoutExpired(argv, 30 if stage == "probe" else 1260)
        if argv[:2] == ["docker", "stop"]:
            calls.append(argv)
            if cleanup_failure == "timeout":
                raise subprocess.TimeoutExpired(argv, 30, stderr=b"private synthetic stderr")
            if cleanup_failure == "oserror":
                raise OSError("private synthetic daemon path")
            return subprocess.CompletedProcess(argv, 1 if cleanup_failure == "nonzero" else 0, b"", b"")
        if argv[:3] == ["docker", "inspect", "--type"]:
            calls.append(argv)
            if cleanup_failure == "inspect_timeout":
                raise subprocess.TimeoutExpired(argv, 30)
            if cleanup_failure == "inspect_oserror":
                raise OSError("private synthetic inspection path")
            if cleanup_failure == "inspect_nonzero":
                return subprocess.CompletedProcess(argv, 1, b"private synthetic output", b"")
            if cleanup_failure in ("inspect_json", "inspect_fields"):
                return subprocess.CompletedProcess(argv, 0, b"{" if cleanup_failure == "inspect_json" else b'{}', b"")
            state = {"Status": "running", "Running": True, "Paused": False, "Restarting": False}
            if cleanup_failure == "restarting":
                state.update(Status="exited", Running=False, Restarting=True)
            return subprocess.CompletedProcess(argv, 0, encoded(state), b"")
        return original(argv, **kwargs)
    monkeypatch.setattr(verifier.subprocess, "run", failed_cleanup)
    name = f"timeout-{stage}-{cleanup_failure}"
    with pytest.raises(verifier.EvidenceError, match="stop not confirmed"):
        verifier.execute_bundle(ROOT, folder / "prepared.json", REVISION, name)
    receipt = folder / name / ("scanner-version-timeout.json" if stage == "probe" else "role-0/raw.timeout.json")
    data = json.loads(receipt.read_bytes())
    assert data["error"] == ("30-second timeout" if stage == "probe" else "1260-second timeout")
    assert data["cleanup"]["status"] == "not_confirmed"
    assert data["cleanup"]["stop"]["argv"] == ["docker", "stop", "--timeout", "15", data["container"]]
    assert "private synthetic" not in receipt.read_text()
    assert all(call[:2] not in (["docker", "rm"], ["docker", "kill"], ["docker", "system"]) for call in calls)
    partial = json.loads((folder / (name + ".bundle.json")).read_bytes())
    assert partial["execution"]["status"] == "failed"
    assert partial["execution"]["error_type"] == "EvidenceError"


@pytest.mark.parametrize("status", ["exited", "dead"])
def test_timeout_cleanup_confirmed_requires_stop_and_terminal_inspection(verifier, tmp_path, monkeypatch, status):
    calls = []
    path = tmp_path / "timeout.json"
    name = "cp-evidence-123456789abc"
    def run(argv, **kwargs):
        # Original timeout must already be durable before any cleanup command.
        before = json.loads(path.read_bytes())
        assert before["error"] == "1260-second timeout"
        assert before["cleanup"]["status"] == "not_confirmed"
        assert kwargs == {"capture_output": True, "timeout": 30}
        calls.append(argv)
        state = {"Status": status, "Running": False, "Paused": False, "Restarting": False}
        return subprocess.CompletedProcess(argv, 0, encoded(state), b"private synthetic stderr")
    monkeypatch.setattr(verifier.subprocess, "run", run)
    result = verifier.record_timeout_cleanup(path, name, ["docker", "run", "--name", name],
                                             NOW.isoformat(), "1260-second timeout")
    assert result == "stop confirmed"
    receipt = json.loads(path.read_bytes())
    assert receipt["cleanup"]["status"] == "confirmed_stopped"
    assert receipt["cleanup"]["inspection"]["state"]["Status"] == status
    assert len(calls) == 2 and all(call[-1] == name for call in calls)
    assert "private synthetic" not in path.read_text()


def test_timeout_cleanup_refuses_unowned_name_without_side_effect(verifier, tmp_path, monkeypatch):
    monkeypatch.setattr(verifier.subprocess, "run", lambda *a, **k: pytest.fail("unowned Docker operation"))
    path = tmp_path / "timeout.json"
    with pytest.raises(verifier.EvidenceError, match="Invalid owned"):
        verifier.record_timeout_cleanup(path, "production", [], NOW.isoformat(), "timeout")
    assert not path.exists()


def test_timeout_cleanup_never_overwrites_existing_receipt(verifier, tmp_path, monkeypatch):
    monkeypatch.setattr(verifier.subprocess, "run", lambda *a, **k: pytest.fail("existing receipt started cleanup"))
    path = tmp_path / "timeout.json"
    path.write_bytes(b"preserved existing evidence")
    with pytest.raises(FileExistsError):
        verifier.record_timeout_cleanup(path, "cp-evidence-123456789abc", [], NOW.isoformat(), "timeout")
    assert path.read_bytes() == b"preserved existing evidence"
