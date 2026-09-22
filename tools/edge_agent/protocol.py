"""Dependency-free MF-EDGE/1.0 client-side framing checks."""

import json

PROTOCOL_VERSION = "MF-EDGE/1.0"


def parse_frame(line: str) -> dict:
    try:
        payload = json.loads(line)
    except json.JSONDecodeError as error:
        raise ValueError("Serial input did not contain valid JSON.") from error
    if not isinstance(payload, dict) or payload.get("protocol") != PROTOCOL_VERSION:
        raise ValueError("Serial input is not an MF-EDGE/1.0 object.")
    return payload
