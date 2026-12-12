"""Provider contract and authenticated Meridian implementation."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class CollectorError(RuntimeError):
    def __init__(self, message: str, *, kind: str = "OFFLINE"):
        super().__init__(message)
        self.kind = kind


class MeridianCollector:
    provider_id = "meridian"
    display_name = "Meridian Collector"

    def __init__(self, base_url: str, token: str, timeout: int = 5):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _request(self, path: str, query: dict | None = None, method: str = "GET") -> dict:
        if not self.base_url or len(self.token) < 24:
            raise CollectorError("Meridian collector is not configured.", kind="CONFIG_REQUIRED")
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urlencode(query)
        request = Request(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"}, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:  # noqa: S310 - configured provider URL
                if "application/json" not in (response.headers.get("Content-Type") or ""):
                    raise CollectorError("Meridian returned a non-JSON response.", kind="INVALID_RESPONSE")
                return json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))
        except CollectorError:
            raise
        except HTTPError as error:
            if error.code in {401, 403}:
                raise CollectorError("Meridian rejected the connector credential.", kind="AUTH_FAILED") from error
            raise CollectorError(f"Meridian returned HTTP {error.code}.", kind="OFFLINE") from error
        except (URLError, TimeoutError, OSError) as error:
            raise CollectorError(f"Meridian feed unavailable ({type(error).__name__}).") from error
        except (ValueError, TypeError) as error:
            raise CollectorError("Meridian returned invalid JSON.", kind="INVALID_RESPONSE") from error

    def health(self) -> dict:
        return self._request("/monitoring/v1/health")

    def fetch(self, cursor: int, limit: int) -> dict:
        return self._request("/monitoring/v1/events", {"after": cursor, "limit": limit})

    def trigger_demo(self, mode: str = "incident") -> dict:
        if mode not in {"incident", "normal"}:
            raise CollectorError("Demo mode must be incident or normal.")
        return self._request("/monitoring/v1/demo", {"mode": mode}, method="POST")

    def evidence_package(self) -> tuple[bytes, str, str]:
        """Retrieve the latest connector-owned package without database sharing."""
        if not self.base_url or len(self.token) < 24:
            raise CollectorError("Meridian collector is not configured.", kind="CONFIG_REQUIRED")
        url = f"{self.base_url}/api/medforensics/evidence-package"
        request = Request(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/zip"})
        try:
            with urlopen(request, timeout=max(self.timeout, 15)) as response:  # noqa: S310 - allowlisted connector URL
                if "application/zip" not in (response.headers.get("Content-Type") or ""):
                    raise CollectorError("Meridian returned a non-package response.")
                content = response.read(25 * 1024 * 1024 + 1)
                if len(content) > 25 * 1024 * 1024:
                    raise CollectorError("Meridian package exceeds the accepted size.")
                filename = response.headers.get("X-Evidence-Filename") or "meridian-evidence-package.zip"
                source_run = response.headers.get("X-Meridian-Run") or ""
                return content, filename, source_run
        except CollectorError:
            raise
        except Exception as error:
            raise CollectorError(f"Meridian evidence package unavailable ({type(error).__name__}).") from error


FUTURE_CONNECTORS = (
    ("EHR Connector", "NOT CONFIGURED"),
    ("SIEM Connector", "NOT CONFIGURED"),
    ("Active Directory Connector", "NOT CONFIGURED"),
    ("Medical Device Gateway", "NOT CONFIGURED"),
)
