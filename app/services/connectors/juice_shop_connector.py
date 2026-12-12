"""Authorized local OWASP Juice Shop activity collection.

The connector is deliberately restricted to the loopback demo service.  It
records genuine HTTP request/response transactions made by its two controlled
workflows and returns canonical JSON artifacts suitable for the existing
evidence pipeline.  Source identity and scenario names are provenance only;
they are never model labels or force-anomaly inputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from http.cookiejar import CookieJar
import json
import secrets
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4


JUICE_SHOP_URL = "http://127.0.0.1:3000"
SOURCE_NAME = "OWASP Juice Shop"
SOURCE_DESCRIPTION = "Authorized external validation application"
COLLECTOR_NAME = "MedForensics Local Instrumented HTTP Collector v1"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
REDACTED_KEYS = {"password", "passwordrepeat", "token", "authorization", "cardnum", "cvv"}


class JuiceShopConnectorError(RuntimeError):
    def __init__(self, message: str, *, state: str = "ERROR"):
        super().__init__(message)
        self.state = state


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): ("[REDACTED]" if str(key).lower() in REDACTED_KEYS else _redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value[:50]]
    if isinstance(value, str) and len(value) > 500:
        return value[:500] + "…"
    return value


def _safe_response_preview(raw: bytes, content_type: str) -> Any:
    if not raw:
        return None
    if "json" in content_type.lower():
        try:
            return _redact(json.loads(raw.decode("utf-8", errors="strict")))
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
    if content_type.lower().startswith("text/"):
        return raw[:500].decode("utf-8", errors="replace")
    return {"binary_content": True, "captured_preview": False}


@dataclass
class CollectionSession:
    reference: str
    scenario: str
    started_at: str
    events: list[dict[str, Any]] = field(default_factory=list)
    completed_at: str | None = None


class JuiceShopConnector:
    provider_id = "owasp_juice_shop_local"
    display_name = SOURCE_NAME

    def __init__(self, base_url: str = JUICE_SHOP_URL, timeout: int = 8):
        normalized = (base_url or "").strip().rstrip("/")
        parsed = urlsplit(normalized)
        if normalized != JUICE_SHOP_URL or parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.port != 3000:
            raise JuiceShopConnectorError(
                "The Juice Shop connector is restricted to the authorized local service at http://127.0.0.1:3000.",
                state="LIMITED",
            )
        self.base_url = normalized
        self.timeout = max(1, min(int(timeout), 30))
        self._opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self._active: CollectionSession | None = None

    def _raw_request(self, path: str, *, method: str = "GET", payload: dict | None = None):
        if not path.startswith("/") or path.startswith("//"):
            raise JuiceShopConnectorError("Collector paths must be local absolute paths.")
        body = _canonical_json(payload) if payload is not None else None
        headers = {"Accept": "application/json, text/plain, */*", "User-Agent": "MedForensics-Authorized-Collector/1.0"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        started = time.perf_counter()
        requested_at = _utc_now()
        try:
            with self._opener.open(request, timeout=self.timeout) as response:  # noqa: S310 - exact loopback allowlist above
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise JuiceShopConnectorError("Juice Shop response exceeded the bounded collector limit.")
                status = int(response.status)
                content_type = response.headers.get("Content-Type") or "application/octet-stream"
        except HTTPError as error:
            raw = error.read(MAX_RESPONSE_BYTES + 1)
            status = int(error.code)
            content_type = error.headers.get("Content-Type") or "application/octet-stream"
        except (URLError, TimeoutError, OSError) as error:
            raise JuiceShopConnectorError(
                f"Local Juice Shop is offline ({type(error).__name__}).",
                state="OFFLINE",
            ) from error
        response_at = _utc_now()
        return {
            "request_id": str(uuid4()),
            "timestamp": requested_at,
            "response_timestamp": response_at,
            "method": method,
            "path": path,
            "status_code": status,
            "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            "content_type": content_type.split(";", 1)[0].strip().lower(),
            "request_size": len(body or b""),
            "request_body_sha256": sha256(body).hexdigest() if body is not None else None,
            "request_body": _redact(payload) if payload is not None else None,
            "response_size": len(raw),
            "response_body_sha256": sha256(raw).hexdigest(),
            "response_preview": _safe_response_preview(raw, content_type),
            "raw_response": raw,
        }

    def health_check(self) -> dict[str, Any]:
        checked_at = _utc_now()
        try:
            transaction = self._raw_request("/")
        except JuiceShopConnectorError as error:
            return {
                "status": error.state,
                "service": "OFFLINE" if error.state == "OFFLINE" else "ERROR",
                "authentication": "NOT REQUIRED",
                "base_url": self.base_url,
                "last_checked": checked_at,
                "message": str(error),
            }
        healthy = 200 <= transaction["status_code"] < 400
        return {
            "status": "CONNECTED" if healthy else "ERROR",
            "service": "ONLINE" if healthy else "ERROR",
            "authentication": "LOCAL AUTHORIZED SOURCE",
            "base_url": self.base_url,
            "last_checked": checked_at,
            "message": (
                "Authorized local Juice Shop responded successfully."
                if healthy else f"Juice Shop returned HTTP {transaction['status_code']}."
            ),
            "http_status": transaction["status_code"],
        }

    def identify_source(self) -> dict[str, Any]:
        version = "unreported"
        try:
            transaction = self._raw_request("/rest/admin/application-version")
            preview = transaction.get("response_preview")
            if transaction["status_code"] == 200 and isinstance(preview, dict):
                version = str(preview.get("version") or preview.get("data", {}).get("version") or version)
        except JuiceShopConnectorError:
            pass
        return {
            "provider": self.provider_id,
            "application": SOURCE_NAME,
            "description": SOURCE_DESCRIPTION,
            "base_url": self.base_url,
            "version": version,
            "authorized_scope": "127.0.0.1:3000 only",
        }

    def start_collection(self, scenario: str) -> CollectionSession:
        if self._active is not None:
            raise JuiceShopConnectorError("A collection session is already active.")
        if scenario not in {"normal_control", "suspicious_control"}:
            raise JuiceShopConnectorError("Unsupported controlled collection scenario.")
        self._active = CollectionSession(
            reference=f"JS-{scenario.upper().replace('_', '-')}-{uuid4().hex[:12].upper()}",
            scenario=scenario,
            started_at=_utc_now(),
        )
        return self._active

    def stop_collection(self) -> CollectionSession:
        if self._active is None:
            raise JuiceShopConnectorError("No collection session is active.")
        self._active.completed_at = _utc_now()
        completed = self._active
        self._active = None
        return completed

    def _record(self, path: str, *, method: str = "GET", payload: dict | None = None, username: str | None = None) -> dict:
        if self._active is None:
            raise JuiceShopConnectorError("Start collection before generating activity.")
        transaction = self._raw_request(path, method=method, payload=payload)
        status = transaction["status_code"]
        is_login = path == "/rest/user/login"
        action = (
            "Login Success" if is_login and 200 <= status < 300 else
            "Login Failed" if is_login else
            f"HTTP {method} {path.split('?', 1)[0]}"
        )
        category = "Authentication" if is_login else "Network"
        severity = "Medium" if is_login and status >= 400 else "High" if status >= 500 else "Informational"
        event = {
            key: value for key, value in transaction.items() if key != "raw_response"
        }
        event.update({
            "event_category": category,
            "event_action": action,
            "actor": username or "authorized-demo-operator",
            "username": username,
            "ip_address": "127.0.0.1",
            "hostname": "127.0.0.1",
            "severity": severity,
            "source_system": f"{SOURCE_NAME} ({SOURCE_DESCRIPTION})",
            "description": (
                f"Observed actual local Juice Shop {method} {path.split('?', 1)[0]} response "
                f"HTTP {status} in {transaction['duration_ms']:.3f} ms during "
                f"{self._active.scenario.replace('_', ' ')}."
            ),
            "scenario": self._active.scenario,
            "session_reference": self._active.reference,
        })
        self._active.events.append(event)
        return event

    def _register_demo_account(self, email: str, password: str) -> int:
        question_id = 1
        question = self._raw_request("/api/SecurityQuestions")
        preview = question.get("response_preview")
        if question["status_code"] == 200 and isinstance(preview, dict):
            rows = preview.get("data")
            if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                question_id = int(rows[0].get("id") or 1)
        event = self._record(
            "/api/Users", method="POST", username=email,
            payload={
                "email": email,
                "password": password,
                "passwordRepeat": password,
                "securityQuestion": {"id": question_id},
                "securityAnswer": "authorized-local-demo",
            },
        )
        return int(event["status_code"])

    def collect_activity(self) -> list[CollectionSession]:
        health = self.health_check()
        if health["status"] != "CONNECTED":
            raise JuiceShopConnectorError(health["message"], state=health["status"])

        suffix = f"{int(time.time())}-{secrets.token_hex(3)}"
        email = f"medforensics.demo.{suffix}@example.invalid"
        password = f"Mf!{secrets.token_urlsafe(15)}"
        sessions: list[CollectionSession] = []

        self.start_collection("normal_control")
        try:
            self._record("/")
            self._record("/api/Products")
            self._record("/rest/products/search?q=apple")
            registration_status = self._register_demo_account(email, password)
            if not 200 <= registration_status < 300:
                raise JuiceShopConnectorError(
                    f"Juice Shop demo-account registration returned HTTP {registration_status}."
                )
            login = self._record(
                "/rest/user/login", method="POST", username=email,
                payload={"email": email, "password": password},
            )
            if not 200 <= login["status_code"] < 300:
                raise JuiceShopConnectorError(
                    f"Juice Shop demo-account login returned HTTP {login['status_code']}."
                )
            self._record("/api/Products/1", username=email)
            self._record("/rest/products/search?q=juice", username=email)
        finally:
            sessions.append(self.stop_collection())

        self.start_collection("suspicious_control")
        try:
            for attempt in range(3):
                self._record(
                    "/rest/user/login", method="POST", username=email,
                    payload={"email": email, "password": f"incorrect-{attempt}-{secrets.token_hex(2)}"},
                )
            success = self._record(
                "/rest/user/login", method="POST", username=email,
                payload={"email": email, "password": password},
            )
            if not 200 <= success["status_code"] < 300:
                raise JuiceShopConnectorError(
                    f"Controlled correct login returned HTTP {success['status_code']}."
                )
            for index in range(12):
                self._record(f"/rest/products/search?q={quote(f'rapid-{index}')}", username=email)
        finally:
            sessions.append(self.stop_collection())
        return sessions

    def normalize_activity(self, session: CollectionSession) -> list[dict[str, Any]]:
        return list(session.events)

    def build_provenance(self, session: CollectionSession) -> dict[str, Any]:
        return {
            "source": self.identify_source(),
            "collector": COLLECTOR_NAME,
            "collection_method": "Local instrumented HTTP request/response collection",
            "session_reference": session.reference,
            "scenario": session.scenario,
            "started_at": session.started_at,
            "completed_at": session.completed_at,
            "event_count": len(session.events),
            "authorization_scope": "User-authorized local OWASP Juice Shop at 127.0.0.1:3000",
            "fabricated_events": False,
        }

    def collect_artifacts(self, sessions: list[CollectionSession]) -> list[dict[str, Any]]:
        artifacts = []
        for session in sessions:
            payload = {
                "schema": "medforensics.juice-shop-http-activity.v1",
                "provenance": self.build_provenance(session),
                "events": self.normalize_activity(session),
            }
            content = _canonical_json(payload)
            artifacts.append({
                "filename": f"{session.reference.lower()}.json",
                "content": content,
                "sha256": sha256(content).hexdigest(),
                "session": session,
                "provenance": payload["provenance"],
            })
        return artifacts
