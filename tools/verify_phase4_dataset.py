"""Verify Dataset v3 manifests and hashes without inspecting locked-test rows."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from self_ai.v3.builder import DEFAULT_OUTPUT, verify_release


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = verify_release(args.root, verify_locked_hash_only=True)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
