"""Provider contract and authenticated Meridian implementation."""

import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class CollectorError(RuntimeError):
    pass


class MeridianCollector:
    provider_id = "meridian"
    display_name = "Meridian Collector"

    def __init__(self, base_url: str, token: str, timeout: int = 5):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _request(self, path: str, query: dict | None = None, method: str = "GET") -> dict:
        if not self.base_url or len(self.token) < 24:
            raise CollectorError("Meridian collector is not configured.")
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urlencode(query)
        request = Request(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"}, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:  # noqa: S310 - configured provider URL
                if "application/json" not in (response.headers.get("Content-Type") or ""):
                    raise CollectorError("Meridian returned a non-JSON response.")
                return json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))
        except Exception as error:
            raise CollectorError(f"Meridian feed unavailable ({type(error).__name__}).") from error

    def health(self) -> dict:
        return self._request("/monitoring/v1/health")

    def fetch(self, cursor: int, limit: int) -> dict:
        return self._request("/monitoring/v1/events", {"after": cursor, "limit": limit})

    def trigger_demo(self, mode: str = "incident") -> dict:
        if mode not in {"incident", "normal"}:
            raise CollectorError("Demo mode must be incident or normal.")
        return self._request("/monitoring/v1/demo", {"mode": mode}, method="POST")


FUTURE_CONNECTORS = (
    ("EHR Connector", "NOT CONFIGURED"),
    ("SIEM Connector", "NOT CONFIGURED"),
    ("Active Directory Connector", "NOT CONFIGURED"),
    ("Medical Device Gateway", "NOT CONFIGURED"),
)
