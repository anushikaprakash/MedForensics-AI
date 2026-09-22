"""Create a pre-cleanup inventory, SHA-256 duplicate map, and source archive."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


SKIP_INVENTORY_PARTS = {".venv", ".git", "backups"}
SKIP_ARCHIVE_PARTS = SKIP_INVENTORY_PARTS | {
    "__pycache__", ".pytest_cache", ".pytest_temp", "tmp", "tmp-m", "tmp-u",
    "tmp-test-upload", "uploads", "instance", "generated_reports", "forensic_workspaces",
    "investigation_packages", "research_data", "tools/forensic_runtime",
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def skipped(relative: Path, exclusions: set[str]) -> bool:
    normalized = relative.as_posix()
    return any(part in exclusions for part in relative.parts) or any(
        "/" in prefix and normalized.startswith(prefix.rstrip("/") + "/") for prefix in exclusions
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    records = []
    by_hash: dict[str, list[str]] = defaultdict(list)
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if skipped(relative, SKIP_INVENTORY_PARTS) or path.suffix.lower() == ".log":
            continue
        try:
            sha256 = digest(path)
            size = path.stat().st_size
        except (OSError, PermissionError) as exc:
            records.append({"path": relative.as_posix(), "error": type(exc).__name__})
            continue
        records.append({"path": relative.as_posix(), "size_bytes": size, "sha256": sha256})
        by_hash[sha256].append(relative.as_posix())
    duplicates = [
        {"sha256": sha256, "size_bytes": next(item["size_bytes"] for item in records if item.get("sha256") == sha256), "paths": paths}
        for sha256, paths in sorted(by_hash.items()) if len(paths) > 1
    ]
    payload = {
        "schema": "medforensics-repository-inventory/1.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "root_name": root.name,
        "excluded_from_inventory": sorted(SKIP_INVENTORY_PARTS | {"*.log"}),
        "file_count": len(records),
        "total_bytes": sum(item.get("size_bytes", 0) for item in records),
        "exact_duplicate_group_count": len(duplicates),
        "duplicates": duplicates,
        "files": records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    archive_summary = {}
    if args.archive:
        args.archive.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for item in records:
                if "error" in item:
                    continue
                relative = Path(item["path"])
                if skipped(relative, SKIP_ARCHIVE_PARTS) or relative.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".zip"}:
                    continue
                archive.write(root / relative, relative.as_posix())
            archive.write(args.output, "PRE_CLEANUP_INVENTORY.json")
        archive_summary = {"archive": str(args.archive), "archive_sha256": digest(args.archive), "archive_bytes": args.archive.stat().st_size}
    print(json.dumps({
        "inventory": str(args.output),
        "files": payload["file_count"], "bytes": payload["total_bytes"],
        "duplicate_groups": payload["exact_duplicate_group_count"],
        **archive_summary,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
