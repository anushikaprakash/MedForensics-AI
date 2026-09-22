"""Authorized MedForensics workstation agent with no generic command surface.

The agent polls one allowlisted job, verifies the downloaded source hash, and
calls only an application-owned adapter. Autopsy is never automated: its job is
saved as a human-operated handoff and must be submitted explicitly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import ssl
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CLI_TOOLS = frozenset({"volatility3", "tshark", "yara", "exiftool"})
CHUNK = 1024 * 1024


class WorkerError(RuntimeError):
    pass


class Client:
    def __init__(self, base_url: str, token: str, max_download: int):
        self.base_url = base_url.rstrip("/") + "/"
        parsed = urlparse(self.base_url)
        if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise WorkerError("The worker requires HTTPS except for loopback development.")
        self.token = token
        self.max_download = max_download
        self.context = ssl.create_default_context()

    def _open(self, request: Request, timeout=120):
        request.add_header("Authorization", f"Bearer {self.token}")
        try:
            return urlopen(request, timeout=timeout, context=self.context)
        except HTTPError as exc:
            detail = exc.read(2048).decode("utf-8", "replace")
            raise WorkerError(f"Server rejected the worker request ({exc.code}): {detail}") from exc
        except URLError as exc:
            raise WorkerError(f"Worker could not reach the server: {exc.reason}") from exc

    def post_json(self, path: str, payload: dict | None = None) -> dict:
        data = json.dumps(payload or {}).encode("utf-8")
        request = Request(urljoin(self.base_url, path.lstrip("/")), data=data, method="POST")
        request.add_header("Content-Type", "application/json")
        with self._open(request) as response:
            return json.loads(response.read(1024 * 1024))

    def claim(self) -> dict | None:
        return self.post_json("worker/v1/claim").get("job")

    def download(self, job: dict, destination: Path) -> str:
        url = job["download_url"]
        if urlparse(url).netloc != urlparse(self.base_url).netloc:
            raise WorkerError("The server returned a cross-origin evidence URL.")
        request = Request(url, method="GET")
        digest = hashlib.sha256()
        total = 0
        with self._open(request) as response, destination.open("wb") as output:
            while True:
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                total += len(chunk)
                if total > self.max_download:
                    raise WorkerError("Evidence download exceeded the configured local limit.")
                digest.update(chunk)
                output.write(chunk)
        actual = digest.hexdigest()
        if total != int(job["size_bytes"]) or actual != job["source_sha256"]:
            destination.unlink(missing_ok=True)
            raise WorkerError("Downloaded evidence size or SHA-256 did not match the job manifest.")
        return actual

    def upload_result(self, reference: str, metadata: dict, artifact: bytes, filename: str) -> dict:
        boundary = f"----medforensics-{uuid.uuid4().hex}"
        body = bytearray()
        body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\n\r\n".encode())
        body.extend(json.dumps(metadata, separators=(",", ":")).encode())
        media = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        body.extend(f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"artifact\"; filename=\"result\"\r\nContent-Type: {media}\r\n\r\n".encode())
        body.extend(artifact)
        body.extend(f"\r\n--{boundary}--\r\n".encode())
        request = Request(urljoin(self.base_url, f"worker/v1/jobs/{reference}/result"), data=bytes(body), method="POST")
        request.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        with self._open(request) as response:
            return json.loads(response.read(1024 * 1024))

    def report_failure(self, reference: str, message: str) -> None:
        self.post_json(f"worker/v1/jobs/{reference}/failure", {"message": message[:500]})


def run_once(client: Client, handoff_root: Path) -> int:
    job = client.claim()
    if job is None:
        print("No compatible forensic job is queued.")
        return 0
    handoff_root.mkdir(parents=True, exist_ok=True)
    suffix = Path(job.get("evidence_filename") or "evidence.bin").suffix
    destination = handoff_root / f"{job['reference']}-evidence{suffix}"
    try:
        source_hash = client.download(job, destination)
        if job["tool_id"] == "autopsy":
            manifest = handoff_root / f"{job['reference']}-autopsy-handoff.json"
            manifest.write_text(json.dumps({
                "job": job, "local_evidence": str(destination),
                "instructions": [
                    "Open Autopsy manually and create/open the matching investigation.",
                    "Add this verified evidence as a data source and run the selected ingest modules.",
                    "Export CSV, JSON, TXT, HTML, or XML.",
                    "Submit that genuine export with this worker's --submit-autopsy command.",
                ],
            }, indent=2), encoding="utf-8")
            print(f"Autopsy remains human-operated. Handoff written to {manifest}")
            return 0
        if job["tool_id"] not in CLI_TOOLS:
            raise WorkerError("The claimed tool is not in the worker execution allowlist.")
        from app import create_app
        from app.forensic_tools.registry import registry
        app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        with app.app_context(), tempfile.TemporaryDirectory(prefix="mf-worker-") as workspace:
            adapter = registry().get(job["tool_id"])
            availability = adapter.detect()
            if not availability.detected:
                raise WorkerError(availability.detail)
            result = adapter.execute(destination, Path(workspace), job.get("operation"))
            post_hash = hashlib.sha256(destination.read_bytes()).hexdigest()
            if post_hash != source_hash:
                raise WorkerError("Source evidence changed during worker execution.")
            metadata = {
                "source_sha256": source_hash, "post_source_sha256": post_hash,
                "tool_version": availability.version, "summary": result.summary,
                "records": result.records[:200], "warning": bool(result.warning),
                "human_operated": False,
            }
            client.upload_result(job["reference"], metadata, result.stdout, f"{job['tool_id']}-result.json")
        destination.unlink(missing_ok=True)
        print(f"Completed and uploaded {job['reference']} with verified source SHA-256 {source_hash}.")
        return 0
    except Exception as exc:
        try:
            client.report_failure(job["reference"], f"{type(exc).__name__}: {exc}")
        except Exception:
            pass
        raise


def submit_autopsy(client: Client, reference: str, export: Path, source_sha256: str, version: str) -> int:
    if export.suffix.lower() not in {".csv", ".json", ".txt", ".html", ".xml"}:
        raise WorkerError("Submit a genuine Autopsy CSV, JSON, TXT, HTML, or XML export.")
    artifact = export.read_bytes()
    metadata = {
        "source_sha256": source_sha256, "post_source_sha256": source_sha256,
        "tool_version": version, "summary": "Human-operated Autopsy export returned by the authorized worker.",
        "records": [], "warning": False, "human_operated": True,
    }
    client.upload_result(reference, metadata, artifact, export.name)
    print(f"Uploaded investigator-attested Autopsy export for {reference}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.environ.get("MEDFORENSICS_URL", ""))
    parser.add_argument("--token", default=os.environ.get("MEDFORENSICS_WORKER_TOKEN", ""))
    parser.add_argument("--handoff-root", type=Path, default=ROOT / "forensic_worker_handoffs")
    parser.add_argument("--max-download-bytes", type=int, default=512 * 1024 * 1024)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--submit-autopsy", nargs=2, metavar=("JOB_REFERENCE", "EXPORT"))
    parser.add_argument("--source-sha256")
    parser.add_argument("--autopsy-version", default="4.23.1")
    args = parser.parse_args()
    if not args.base_url or not args.token:
        parser.error("Set --base-url/--token or MEDFORENSICS_URL/MEDFORENSICS_WORKER_TOKEN.")
    client = Client(args.base_url, args.token, args.max_download_bytes)
    if args.submit_autopsy:
        if not args.source_sha256 or len(args.source_sha256) != 64:
            parser.error("--submit-autopsy requires the 64-character --source-sha256 from the handoff.")
        return submit_autopsy(client, args.submit_autopsy[0], Path(args.submit_autopsy[1]), args.source_sha256, args.autopsy_version)
    return run_once(client, args.handoff_root)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except WorkerError as exc:
        print(f"Worker error: {exc}", file=sys.stderr)
        raise SystemExit(1)
