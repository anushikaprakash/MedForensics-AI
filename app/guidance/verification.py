"""Bind dated closure receipts to application/test source, not to stale claims."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def source_fingerprint():
    digest = hashlib.sha256()
    for folder in ('app', 'tests', 'tools'):
        for path in sorted((ROOT/folder).rglob('*')):
            if path.is_file() and path.suffix in ('.py', '.html', '.css', '.js', '.cjs'):
                digest.update(path.relative_to(ROOT).as_posix().encode())
                digest.update(b'\0')
                digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()
