"""Capture bounded, non-destructive telemetry from a local OWASP Juice Shop.

The script never targets a non-loopback host and does not use challenge answers.
It records client-observed request metadata only; response bodies are discarded.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar


def _require_loopback(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Juice Shop capture is restricted to a local loopback HTTP target")


def _request(opener, base_url: str, session_id: str, expected: str, ordinal: int, method: str, path: str, payload=None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        base_url.rstrip("/") + path,
        data=body,
        method=method,
        headers={"Content-Type": "application/json", "User-Agent": "MedForensics-V4-Authorized-Local-Test/1.0"},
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
        "ordinal_in_session": ordinal,
        "method": method,
        "path": path,
        "status": status,
        "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
        "source": "127.0.0.1",
        "actor": session_id,
        "case_id": "JUICE-SHOP-UNSEEN",
    }


def _session(base_url: str, session_id: str, expected: str, actions):
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    rows = []
    for ordinal, (method, path, payload) in enumerate(actions, start=1):
        rows.append(_request(opener, base_url, session_id, expected, ordinal, method, path, payload))
        time.sleep(0.03)
    return rows


def capture(base_url: str) -> list[dict]:
    _require_loopback(base_url)
    rows = []
    for index in range(1, 5):
        email = f"mfai-v4-normal-{index}@example.test"
        password = f"LocalOnly-{index}-Safe!"
        actions = [
            ("GET", "/", None),
            ("GET", "/api/Products/1", None),
            ("GET", "/rest/products/search?" + urlencode({"q": "apple"}), None),
            (
                "POST",
                "/api/Users",
                {"email": email, "password": password, "passwordRepeat": password, "securityQuestion": {"id": 1}, "securityAnswer": "local"},
            ),
            ("POST", "/rest/user/login", {"email": email, "password": password}),
            ("GET", "/api/Products/2", None),
            ("GET", "/rest/products/search?" + urlencode({"q": "juice"}), None),
        ]
        rows.extend(_session(base_url, f"JUICE-NORMAL-{index:02d}", "NORMAL", actions))

    for index in range(1, 4):
        actions = [("GET", "/", None)] + [
            ("POST", "/rest/user/login", {"email": f"unknown-{index}@example.test", "password": f"wrong-{attempt}"})
            for attempt in range(1, 7)
        ] + [("GET", "/api/Products/1", None)]
        rows.extend(_session(base_url, f"JUICE-AUTH-{index:02d}", "SUSPICIOUS_AUTHENTICATION", actions))

    for index in range(1, 4):
        actions = [("GET", "/", None)]
        for product in range(1, 10):
            actions.append(("GET", f"/api/Products/{product}", None))
        actions.extend(
            [
                ("GET", "/api/Users", None),
                ("GET", "/rest/admin/application-version", None),
                ("GET", "/rest/products/search?" + urlencode({"q": "'"}), None),
            ]
        )
        rows.extend(_session(base_url, f"JUICE-ACCESS-{index:02d}", "UNUSUAL_ACCESS_SEQUENCE", actions))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:3000")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    rows = capture(args.base_url)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8", newline="\n")
    print(json.dumps({"output": str(output), "sessions": len({row['session_id'] for row in rows}), "events": len(rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
