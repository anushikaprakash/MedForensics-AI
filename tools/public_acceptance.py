"""Run safe read-only acceptance checks against the deployed HTTPS service."""

from __future__ import annotations

import argparse
import getpass
import re
import ssl
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin, urlparse
from urllib.request import HTTPCookieProcessor, HTTPSHandler, Request, build_opener


CSRF = re.compile(rb'name="csrf_token"[^>]*value="([^"]+)"')
CASE = re.compile(rb'href="/cases/(\d+)"')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--username", required=True)
    args = parser.parse_args()
    base = args.base_url.rstrip("/") + "/"
    if urlparse(base).scheme != "https":
        parser.error("Public acceptance requires an HTTPS URL.")
    password = getpass.getpass("Password (not logged): ")
    opener = build_opener(HTTPSHandler(context=ssl.create_default_context()), HTTPCookieProcessor(CookieJar()))

    def get(path):
        response = opener.open(urljoin(base, path.lstrip("/")), timeout=30)
        body = response.read(2 * 1024 * 1024)
        print(f"PASS GET {path} -> {response.status}")
        return body

    login = get("/login")
    match = CSRF.search(login)
    if not match:
        raise RuntimeError("Login page did not contain a CSRF token.")
    data = urlencode({"username": args.username, "password": password, "csrf_token": match.group(1).decode()}).encode()
    request = Request(urljoin(base, "auth/login"), data=data, method="POST")
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    response = opener.open(request, timeout=30)
    authenticated = response.read(2 * 1024 * 1024)
    if b"Sign in to MedForensics AI" in authenticated or response.geturl().endswith("/login"):
        raise RuntimeError("Authentication failed.")
    print(f"PASS login/session -> {response.status}")

    health = get("/health")
    if b'"status":"ok"' not in health.replace(b" ", b""):
        raise RuntimeError("Production health endpoint is not healthy.")
    cases = get("/cases")
    for path in ("/", "/investigation", "/forensic-tools", "/audit", "/admin/readiness", "/system-health", "/auth/account"):
        get(path)
    case_match = CASE.search(cases)
    if case_match:
        case_id = case_match.group(1).decode()
        for suffix in ("", "/evidence", "/timeline", "/findings", "/mfai", "/mfai/status", "/tools", "/reports"):
            get(f"/cases/{case_id}{suffix}")
    else:
        print("INFO no case exists; case-scoped read surfaces were not exercised.")

    account = get("/auth/account")
    csrf = CSRF.search(account)
    if not csrf:
        raise RuntimeError("Authenticated page did not contain a logout CSRF token.")
    logout = Request(
        urljoin(base, "auth/logout"),
        data=urlencode({"csrf_token": csrf.group(1).decode()}).encode(), method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    response = opener.open(logout, timeout=30)
    if b"Sign in" not in response.read(2 * 1024 * 1024):
        raise RuntimeError("Logout did not return to an unauthenticated surface.")
    print("PASS logout/session invalidation")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except HTTPError as exc:
        print(f"FAIL HTTP {exc.code} at {exc.url}")
        raise SystemExit(1)
