"""Explicit, offline-friendly copy of a legacy SQLite DB to a NEW destination.

Never run automatically. Preserves legacy accounts/data without reusing the
same live database. Existing destination or manifest always causes refusal.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3


def copy_database(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    manifest_path = destination.with_suffix(destination.suffix + ".manifest.json")
    if not source.is_file() or source == destination or destination.exists() or manifest_path.exists():
        raise ValueError("Source must exist; destination and its manifest must be new and distinct.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise ValueError("Copied database failed quick_check.")
                if dst.execute("PRAGMA foreign_key_check").fetchall():
                    raise ValueError("Copied database has foreign-key violations.")
        with destination.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        manifest = {"database_filename":destination.name, "size_bytes":destination.stat().st_size,
                    "sha256":digest, "source_type":"SQLite online backup API",
                    "quick_check":"ok", "foreign_key_violations":0,
                    "note":"Explicit new-location copy; source is unchanged. Contains legacy accounts/data; keep private."}
        with manifest_path.open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, indent=2, sort_keys=True)
        return manifest
    except Exception:
        # Only the new file exclusively created by THIS call may be removed.
        destination.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args=parser.parse_args()
    print(json.dumps(copy_database(args.source,args.destination), indent=2))
