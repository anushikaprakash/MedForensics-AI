"""Environment-only local agent configuration; tokens are never printed."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentConfig:
    endpoint: str
    token: str
    serial_port: str | None
    baud_rate: int
    timeout_seconds: float

    @classmethod
    def from_environment(cls):
        endpoint = os.environ.get("MF_EDGE_ENDPOINT", "http://127.0.0.1:5077/edge/v1/telemetry")
        if not endpoint.startswith(("http://127.0.0.1:", "http://localhost:")):
            raise ValueError("MF_EDGE_ENDPOINT must target the local development host.")
        token = os.environ.get("MF_EDGE_TOKEN", "")
        if not token:
            raise ValueError("MF_EDGE_TOKEN is required.")
        return cls(
            endpoint=endpoint,
            token=token,
            serial_port=os.environ.get("MF_EDGE_SERIAL_PORT") or None,
            baud_rate=int(os.environ.get("MF_EDGE_BAUD", "115200")),
            timeout_seconds=float(os.environ.get("MF_EDGE_TIMEOUT", "5")),
        )
