"""Build and freeze MedForensics AI Dataset v3 without training a model."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from self_ai.v3.builder import DEFAULT_OUTPUT, generate_release


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=421337)
    args = parser.parse_args()
    manifest = generate_release(args.output, master_seed=args.seed)
    print(json.dumps({
        "status": manifest["status"],
        "dataset_version": manifest["dataset_version"],
        "total_samples": manifest["total_samples"],
        "partition_counts": manifest["partition_counts"],
        "output": str(args.output.resolve()),
        "training_performed": manifest["training_performed"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
