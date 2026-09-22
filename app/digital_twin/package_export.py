"""Meridian-owned portable evidence package creation."""
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import json
from app.interoperability.meridian_package import MANIFEST_NAME, SOURCE_ENVIRONMENT, manifest_digest, validate_manifest
from .evidence_generation import load_artifact_manifest, run_artifact_directory, verify_evidence_artifacts

def build_evidence_package(run, actor=None):
    verification=verify_evidence_artifacts(run.session_reference,actor)
    if not verification["verified"]: raise ValueError("Evidence artifact integrity verification failed.")
    source=load_artifact_manifest(run.session_reference)
    manifest={"package_schema_version":"1.0","package_id":f"MERIDIAN-PKG-{run.session_reference}",
              "source_environment":SOURCE_ENVIRONMENT,"source_environment_version":run.domain_version or "2.0",
              "source_run_reference":run.session_reference,"synthetic":True,
              "generator_version":source["generation_version"],"artifacts":[
              {"artifact_id":row["artifact_id"],"filename":row["filename"],"format":row["format"],
               "source_category":row["source_category"],"record_count":row["record_count"],
               "sha256":row["content_sha256"]} for row in source["artifacts"]]}
    manifest["manifest_sha256"]=manifest_digest(manifest);validate_manifest(manifest)
    output=BytesIO();directory=run_artifact_directory(run.session_reference)
    with ZipFile(output,"w",ZIP_DEFLATED) as archive:
        for row in manifest["artifacts"]:
            info=ZipInfo(row["filename"],(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
            archive.writestr(info,(directory/row["filename"]).read_bytes())
        info=ZipInfo(MANIFEST_NAME,(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
        archive.writestr(info,json.dumps(manifest,sort_keys=True,indent=2).encode()+b"\n")
    return output.getvalue(),manifest
