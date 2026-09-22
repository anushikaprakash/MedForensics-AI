"""MF-EDGE/1.0 framing helpers shared by the local gateway."""

import json

from .constants import PROTOCOL_VERSION


def decode_line(line: str) -> dict:
    """Decode exactly one newline-delimited JSON object."""

    if not isinstance(line, str) or not line.strip():
        raise ValueError("An MF-EDGE frame must be a non-empty JSON line.")
    if "\n" in line.strip("\r\n") or "\r" in line.strip("\r\n"):
        raise ValueError("Only one MF-EDGE frame may be decoded at a time.")
    try:
        value = json.loads(line)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("The MF-EDGE frame is not valid JSON.") from error
    if not isinstance(value, dict):
        raise ValueError("The MF-EDGE frame must contain a JSON object.")
    return value


def encode_line(payload: dict) -> str:
    """Serialize a protocol object as one compact NDJSON frame."""

    if payload.get("protocol") != PROTOCOL_VERSION:
        raise ValueError("The payload does not use the supported MF-EDGE protocol.")
    return json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n"
