"""Forward validated local frames to the authenticated edge gateway."""

import json
import time
import urllib.error
import urllib.request

from .config import AgentConfig
from .protocol import parse_frame


class EdgeAgent:
    def __init__(self, config: AgentConfig, opener=None, retries: int = 3):
        self.config = config
        self.opener = opener or urllib.request.urlopen
        self.retries = retries

    def forward_event(self, payload: dict) -> dict:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = urllib.request.Request(
            self.config.endpoint,
            data=body,
            headers={
                "Authorization": f"Bearer {self.config.token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        for attempt in range(self.retries):
            try:
                with self.opener(request, timeout=self.config.timeout_seconds) as response:
                    return json.loads(response.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError):
                if attempt + 1 == self.retries:
                    raise RuntimeError("The local MedForensics edge gateway is unavailable.")
                time.sleep(min(0.25 * (2**attempt), 1.0))
        raise RuntimeError("The local MedForensics edge gateway is unavailable.")

    def run_transport(self, transport, *, limit=None):
        results = []
        for index, line in enumerate(transport.read_lines(), 1):
            results.append(self.forward_event(parse_frame(line)))
            if limit is not None and index >= limit:
                break
        return results


def main():
    import argparse
    from .serial_transport import SerialTransport

    parser = argparse.ArgumentParser(description="Local-only MedForensics MF-EDGE agent")
    parser.add_argument("--mode", choices=("serial",), default="serial")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    config = AgentConfig.from_environment()
    if not config.serial_port:
        raise SystemExit("Set MF_EDGE_SERIAL_PORT explicitly. Automatic COM-port scanning is disabled.")
    results = EdgeAgent(config).run_transport(
        SerialTransport(config.serial_port, config.baud_rate, config.timeout_seconds), limit=args.limit
    )
    print(f"Forwarded {len(results)} synthetic edge events.")


if __name__ == "__main__":
    main()
