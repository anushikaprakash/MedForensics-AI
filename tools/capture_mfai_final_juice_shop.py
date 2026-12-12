"""Capture the predeclared post-freeze Juice Shop sessions 085-108."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random

from capture_mfai_v4_1_juice_shop import (
    NORMAL_PROFILES,
    SUSPICIOUS_PROFILES,
    _normal_actions,
    _require_loopback,
    _run_session,
    _suspicious_actions,
)


def capture(base_url: str, seed: int) -> list[dict]:
    _require_loopback(base_url)
    plan = []
    for offset in range(12):
        number = 85 + offset
        profile = NORMAL_PROFILES[(offset + 1) % len(NORMAL_PROFILES)]
        plan.append(
            (
                f"JUICE-FINAL-NORMAL-{number:03d}",
                "NORMAL",
                profile,
                _normal_actions(number + 200, profile),
            )
        )
    for offset in range(12):
        number = 97 + offset
        profile = SUSPICIOUS_PROFILES[(offset + 2) % len(SUSPICIOUS_PROFILES)]
        plan.append(
            (
                f"JUICE-FINAL-SUSPICIOUS-{number:03d}",
                "SUSPICIOUS_SECURITY_TEST",
                profile,
                _suspicious_actions(number + 200, profile),
            )
        )
    random.Random(seed).shuffle(plan)
    rows: list[dict] = []
    for session_id, expected, profile, actions in plan:
        session = _run_session(base_url, session_id, expected, profile, actions)
        for row in session:
            row["case_id"] = "JUICE-SHOP-FINAL-POST-FREEZE"
            row["capture_generation"] = "FINAL-CORRECTION-1"
        rows.extend(session)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:3000")
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=5_101_919)
    args = parser.parse_args()
    rows = capture(args.base_url, args.seed)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            {
                "output": str(output),
                "sha256": sha256(output.read_bytes()).hexdigest(),
                "events": len(rows),
                "sessions": len({row["session_id"] for row in rows}),
                "normal_sessions": len(
                    {row["session_id"] for row in rows if row["expected_behavior"] == "NORMAL"}
                ),
                "suspicious_sessions": len(
                    {row["session_id"] for row in rows if row["expected_behavior"] != "NORMAL"}
                ),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
