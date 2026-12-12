"""Meridian-owned portable evidence package creation."""
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import hashlib
import json
from app.interoperability.meridian_package import MANIFEST_NAME, SOURCE_ENVIRONMENT, manifest_digest, validate_manifest
from .evidence_generation import load_artifact_manifest, run_artifact_directory, verify_evidence_artifacts

def _demo_forensic_fixtures():
    """Return small, safe, checksum-verifiable fixtures for tool routing demos."""
    root = Path(__file__).resolve().parents[2] / "sample_data" / "phase3_forensic_tools"
    fixture_specs = (
        ("ART-DEMO-PCAP", "synthetic_network.pcap", "PCAP", "firewall_network"),
        ("ART-DEMO-METADATA", "synthetic_metadata.png", "PNG", "file_activity"),
        ("ART-DEMO-YARA", "yara_marker.txt", "TXT", "file_activity"),
    )
    fixtures = []
    for artifact_id, filename, format_name, category in fixture_specs:
        content = (root / filename).read_bytes()
        fixtures.append(({"artifact_id": artifact_id, "filename": filename,
                          "format": format_name, "source_category": category,
                          "record_count": 1, "sha256": hashlib.sha256(content).hexdigest()}, content))
    logical = BytesIO()
    files = sorted((root / "autopsy_file_system").rglob("*"))
    with ZipFile(logical, "w", ZIP_DEFLATED) as archive:
        for path in files:
            if path.is_file():
                info = ZipInfo(path.relative_to(root / "autopsy_file_system").as_posix(), (2026, 1, 1, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                archive.writestr(info, path.read_bytes())
    content = logical.getvalue()
    fixtures.append(({"artifact_id": "ART-DEMO-AUTOPSY", "filename": "autopsy_logical_files.zip",
                      "format": "ZIP", "source_category": "file_activity",
                      "record_count": sum(path.is_file() for path in files),
                      "sha256": hashlib.sha256(content).hexdigest()}, content))
    return fixtures


def build_evidence_package(run, actor=None, *, include_demo_fixtures=False):
    verification=verify_evidence_artifacts(run.session_reference,actor)
    if not verification["verified"]: raise ValueError("Evidence artifact integrity verification failed.")
    source=load_artifact_manifest(run.session_reference)
    artifacts = [
              {"artifact_id":row["artifact_id"],"filename":row["filename"],"format":row["format"],
               "source_category":row["source_category"],"record_count":row["record_count"],
               "sha256":row["content_sha256"]} for row in source["artifacts"]]
    fixture_rows = _demo_forensic_fixtures() if include_demo_fixtures else []
    artifacts.extend(descriptor for descriptor, _content in fixture_rows)
    manifest={"package_schema_version":"1.0","package_id":f"MERIDIAN-PKG-{run.session_reference}",
              "source_environment":SOURCE_ENVIRONMENT,"source_environment_version":run.domain_version or "2.0",
              "source_run_reference":run.session_reference,"synthetic":True,
              "generator_version":source["generation_version"],"artifacts":artifacts}
    manifest["manifest_sha256"]=manifest_digest(manifest);validate_manifest(manifest)
    output=BytesIO();directory=run_artifact_directory(run.session_reference)
    with ZipFile(output,"w",ZIP_DEFLATED) as archive:
        for row in manifest["artifacts"]:
            info=ZipInfo(row["filename"],(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
            fixture = next((content for descriptor, content in fixture_rows if descriptor["filename"] == row["filename"]), None)
            archive.writestr(info, fixture if fixture is not None else (directory/row["filename"]).read_bytes())
        info=ZipInfo(MANIFEST_NAME,(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
        archive.writestr(info,json.dumps(manifest,sort_keys=True,indent=2).encode()+b"\n")
    return output.getvalue(),manifest
