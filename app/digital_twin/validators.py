"""Input and telemetry validation for the bounded local digital twin."""

import ipaddress

from .constants import (
    ASSET_STATUSES, BATCH_SIZES, CRITICALITIES, DEVICE_TYPES, NETWORK_ZONES,
    SEVERITIES, SIMULATION_SPEEDS, SYSTEM_TYPES, TELEMETRY_CATEGORIES,
)
from .registry import scenario_for


class DigitalTwinValidationError(ValueError):
    """Raised for user-correctable digital-twin validation failures."""


def bounded_text(value, name: str, maximum: int, *, required: bool = True) -> str | None:
    result = " ".join(str(value or "").split())
    if required and not result:
        raise DigitalTwinValidationError(f"{name} is required.")
    if len(result) > maximum:
        raise DigitalTwinValidationError(f"{name} must be {maximum} characters or fewer.")
    return result or None


def validate_private_ip(value: str | None, *, required: bool = True) -> str | None:
    result = bounded_text(value, "IP address", 45, required=required)
    if result is None:
        return None
    try:
        address = ipaddress.ip_address(result)
    except ValueError as error:
        raise DigitalTwinValidationError("Use a valid synthetic IPv4 address.") from error
    allowed = (
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
    )
    if address.version != 4 or not any(address in network for network in allowed):
        raise DigitalTwinValidationError("Digital-twin addresses must remain inside RFC1918 private networks.")
    return str(address)


def validate_session_options(data: dict) -> dict:
    code = bounded_text(data.get("scenario_code"), "Scenario", 30)
    scenario_for(code)
    speed = bounded_text(data.get("speed_multiplier", "Instant"), "Simulation speed", 10)
    if speed not in SIMULATION_SPEEDS:
        raise DigitalTwinValidationError("Select a supported simulation speed.")
    try:
        seed = int(data.get("random_seed", 42))
        batch_size = int(data.get("batch_size", 10))
    except (TypeError, ValueError) as error:
        raise DigitalTwinValidationError("Seed and batch size must be whole numbers.") from error
    if not 0 <= seed <= 2_147_483_647:
        raise DigitalTwinValidationError("Seed must be between 0 and 2147483647.")
    if batch_size not in BATCH_SIZES:
        raise DigitalTwinValidationError("Batch size must be 10, 25, or 50.")
    return {
        "scenario_code": code,
        "speed_multiplier": speed,
        "random_seed": seed,
        "batch_size": batch_size,
        "auto_ingest": bool(data.get("auto_ingest")),
        "auto_parse": bool(data.get("auto_parse")),
        "auto_timeline": bool(data.get("auto_timeline")),
        "auto_detection": bool(data.get("auto_detection")),
    }


def validate_asset(data: dict, asset_kind: str) -> dict:
    allowed_types = SYSTEM_TYPES if asset_kind == "System" else DEVICE_TYPES
    type_key = "system_type" if asset_kind == "System" else "device_type"
    result = {
        type_key: bounded_text(data.get(type_key), f"{asset_kind} type", 50),
        "ip_address": validate_private_ip(data.get("ip_address")),
        "network_zone": bounded_text(data.get("network_zone"), "Network zone", 50),
        "criticality": bounded_text(data.get("criticality", "High"), "Criticality", 20),
        "status": bounded_text(data.get("status", "Online"), "Status", 20),
    }
    if result[type_key] not in allowed_types:
        raise DigitalTwinValidationError(f"Select a supported {asset_kind.lower()} type.")
    if result["network_zone"] not in NETWORK_ZONES:
        raise DigitalTwinValidationError("Select a configured private network zone.")
    if result["criticality"] not in CRITICALITIES or result["status"] not in ASSET_STATUSES:
        raise DigitalTwinValidationError("Select supported asset status and criticality values.")
    return result


def validate_telemetry(record: dict, valid_sources: set[str]) -> dict:
    source = bounded_text(record.get("source_reference"), "Telemetry source", 30)
    if source not in valid_sources:
        raise DigitalTwinValidationError("Telemetry source is not registered to this hospital.")
    category = bounded_text(record.get("event_category"), "Event category", 40)
    severity = bounded_text(record.get("severity"), "Severity", 20)
    if category not in TELEMETRY_CATEGORIES or severity not in SEVERITIES:
        raise DigitalTwinValidationError("Telemetry category or severity is unsupported.")
    record["source_reference"] = source
    record["event_category"] = category
    record["severity"] = severity
    record["event_action"] = bounded_text(record.get("event_action"), "Event action", 150)
    record["message"] = bounded_text(record.get("message"), "Message", 4000)
    record["ip_address"] = validate_private_ip(record.get("ip_address"), required=False)
    return record

