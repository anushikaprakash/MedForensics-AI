"""Capture independent MFAI v4.1 development and sealed Juice Shop sessions.

Only an explicitly loopback-bound OWASP Juice Shop instance is accepted.  The
workload is non-destructive and records client-observed request metadata; it
does not use challenge answers or retain response bodies.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from http.cookiejar import CookieJar
import json
from pathlib import Path
import random
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPCookieProcessor, Request, build_opener


NORMAL_PROFILES = (
    "browse",
    "search",
    "registered_login",
    "typo_then_login",
    "rapid_browse",
    "repeated_api",
)
SUSPICIOUS_PROFILES = (
    "repeated_failed_login",
    "account_enumeration",
    "unusual_api_access",
    "error_probe",
)


def _require_loopback(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Juice Shop capture is restricted to a local loopback HTTP target")


def _request(
    opener,
    base_url: str,
    session_id: str,
    expected: str,
    profile: str,
    ordinal: int,
    method: str,
    path: str,
    payload: dict | None = None,
) -> dict:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        base_url.rstrip("/") + path,
        data=body,
        method=method,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "MedForensics-V4.1-Authorized-Local-Test/1.0",
        },
    )
    started_at = datetime.now(timezone.utc)
    started = time.perf_counter()
    status = 0
    try:
        with opener.open(request, timeout=8) as response:
            status = int(response.status)
            response.read(512)
    except HTTPError as exc:
        status = int(exc.code)
        exc.read(512)
    except URLError:
        status = 599
    return {
        "timestamp": started_at.isoformat(),
        "session_id": session_id,
        "expected_behavior": expected,
        "behavior_profile": profile,
        "ordinal_in_session": ordinal,
        "method": method,
        "path": path,
        "status": status,
        "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
        "source": "127.0.0.1",
        "actor": session_id,
        "case_id": "JUICE-SHOP-V4-1-LOCAL",
    }


def _run_session(base_url: str, session_id: str, expected: str, profile: str, actions: list[tuple]) -> list[dict]:
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    rows = []
    for ordinal, (method, path, payload) in enumerate(actions, start=1):
        rows.append(_request(opener, base_url, session_id, expected, profile, ordinal, method, path, payload))
        time.sleep(0.004)
    return rows


def _normal_actions(index: int, profile: str) -> list[tuple]:
    product = 1 + index % 12
    query = ("apple", "juice", "lemon", "water")[index % 4]
    common = [("GET", "/", None), ("GET", f"/api/Products/{product}", None)]
    if profile == "browse":
        return common + [("GET", f"/api/Products/{1 + (product % 12)}", None), ("GET", "/rest/admin/application-version", None)]
    if profile == "search":
        return common + [("GET", "/rest/products/search?" + urlencode({"q": query}), None)] * 2
    if profile in {"registered_login", "typo_then_login"}:
        email = f"mfai-v41-normal-{index:03d}@example.test"
        password = f"LocalOnly-{index:03d}-Safe!"
        actions = common + [
            (
                "POST",
                "/api/Users",
                {
                    "email": email,
                    "password": password,
                    "passwordRepeat": password,
                    "securityQuestion": {"id": 1},
                    "securityAnswer": "local",
                },
            )
        ]
        if profile == "typo_then_login":
            actions.append(("POST", "/rest/user/login", {"email": email, "password": password + "-typo"}))
        actions.extend(
            [
                ("POST", "/rest/user/login", {"email": email, "password": password}),
                ("GET", "/rest/products/search?" + urlencode({"q": query}), None),
                ("GET", f"/api/Products/{1 + ((product + 2) % 12)}", None),
            ]
        )
        return actions
    if profile == "rapid_browse":
        return [("GET", "/", None)] + [("GET", f"/api/Products/{1 + ((product + offset) % 12)}", None) for offset in range(8)]
    if profile == "repeated_api":
        return [("GET", "/", None)] + [("GET", "/rest/products/search?" + urlencode({"q": query}), None) for _ in range(7)]
    raise ValueError(f"unsupported normal profile: {profile}")


def _suspicious_actions(index: int, profile: str) -> list[tuple]:
    if profile == "repeated_failed_login":
        return [("GET", "/", None)] + [
            (
                "POST",
                "/rest/user/login",
                {"email": f"unknown-{index:03d}@example.test", "password": f"wrong-{attempt}"},
            )
            for attempt in range(1, 9)
        ]
    if profile == "account_enumeration":
        return [("GET", "/", None)] + [("GET", "/api/Users", None) for _ in range(5)] + [("GET", "/api/Users/1", None)]
    if profile == "unusual_api_access":
        return [("GET", "/", None)] + [("GET", f"/api/Products/{product}", None) for product in range(1, 13)] + [
            ("GET", "/api/Users", None),
            ("GET", "/rest/admin/application-version", None),
        ]
    if profile == "error_probe":
        return [("GET", "/", None)] + [
            ("GET", "/rest/products/search?" + urlencode({"q": value}), None)
            for value in ("'", '"', "{{test}}", "../", "%00", "[]")
        ]
    raise ValueError(f"unsupported suspicious profile: {profile}")


def capture(base_url: str, *, normal_sessions: int, suspicious_sessions: int, seed: int) -> list[dict]:
    _require_loopback(base_url)
    rng = random.Random(seed)
    plan = []
    for index in range(normal_sessions):
        profile = NORMAL_PROFILES[index % len(NORMAL_PROFILES)]
        plan.append((f"JUICE-V41-NORMAL-{index + 1:03d}", "NORMAL", profile, _normal_actions(index, profile)))
    for index in range(suspicious_sessions):
        profile = SUSPICIOUS_PROFILES[index % len(SUSPICIOUS_PROFILES)]
        plan.append(
            (
                f"JUICE-V41-SUSPICIOUS-{index + 1:03d}",
                "SUSPICIOUS_SECURITY_TEST",
                profile,
                _suspicious_actions(index, profile),
            )
        )
    rng.shuffle(plan)
    rows = []
    for session_id, expected, profile, actions in plan:
        rows.extend(_run_session(base_url, session_id, expected, profile, actions))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:3000")
    parser.add_argument("--output", required=True)
    parser.add_argument("--normal-sessions", type=int, default=60)
    parser.add_argument("--suspicious-sessions", type=int, default=60)
    parser.add_argument("--seed", type=int, default=451001)
    args = parser.parse_args()
    if args.normal_sessions < 50 or args.suspicious_sessions < 50:
        raise ValueError("v4.1 capture requires at least 50 normal and 50 suspicious sessions")
    rows = capture(
        args.base_url,
        normal_sessions=args.normal_sessions,
        suspicious_sessions=args.suspicious_sessions,
        seed=args.seed,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8", newline="\n")
    digest = sha256(output.read_bytes()).hexdigest()
    print(
        json.dumps(
            {
                "output": str(output),
                "sha256": digest,
                "sessions": len({row["session_id"] for row in rows}),
                "normal_sessions": len({row["session_id"] for row in rows if row["expected_behavior"] == "NORMAL"}),
                "suspicious_sessions": len({row["session_id"] for row in rows if row["expected_behavior"] != "NORMAL"}),
                "events": len(rows),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
