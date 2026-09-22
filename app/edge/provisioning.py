"""Administrator-controlled token provisioning for synthetic edge devices."""

import hashlib
import secrets
from datetime import datetime, timezone

from sqlalchemy import text

from app.extensions import db
from app.models import Case
from app.digital_twin.models import TwinMedicalDevice

from .constants import HARDWARE_TYPES, PROTOCOL_VERSION, TRANSPORTS
from .models import EdgeDevice


class ProvisioningError(ValueError):
    pass


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _reference(kind: str, prefix: str, now=None) -> str:
    year = (now or datetime.now(timezone.utc)).year
    number = db.session.execute(text(
        "INSERT INTO edge_sequences(kind,year,last_number) VALUES(:kind,:year,1) "
        "ON CONFLICT(kind,year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"kind": kind, "year": year}).scalar_one()
    return f"{prefix}-{year}-{number:04d}"


def generate_token(edge_reference: str) -> str:
    return f"{edge_reference}.{secrets.token_urlsafe(36)}"


def provision_device(data: dict, actor) -> tuple[EdgeDevice, str]:
    name = (data.get("display_name") or "").strip()
    if not 2 <= len(name) <= 160:
        raise ProvisioningError("Device name must contain 2 to 160 characters.")
    hardware_type = data.get("hardware_type")
    transport = data.get("transport")
    if hardware_type not in HARDWARE_TYPES or transport not in TRANSPORTS:
        raise ProvisioningError("Select a supported synthetic device and transport.")
    if (hardware_type == "Virtual Device") != (transport == "Virtual"):
        raise ProvisioningError("Virtual devices use Virtual transport; ESP32 devices use USB Serial.")
    try:
        case = db.session.get(Case, int(data.get("assigned_case_id", "")))
    except (TypeError, ValueError):
        case = None
    synthetic_demo = bool(
        case and "[MEDFORENSICS_SYNTHETIC_DEMO_V1]" in (case.description or "")
    )
    if case is None or not (case.is_research_case or synthetic_demo):
        raise ProvisioningError("Select an existing synthetic research or digital-twin case.")
    twin = None
    if data.get("digital_twin_device_id"):
        try:
            twin = db.session.get(TwinMedicalDevice, int(data["digital_twin_device_id"]))
        except (TypeError, ValueError):
            twin = None
        if twin is None:
            raise ProvisioningError("The selected synthetic twin device does not exist.")
    edge_reference = _reference("device", "EDGE")
    token = generate_token(edge_reference)
    device = EdgeDevice(
        edge_reference=edge_reference,
        display_name=name,
        device_type=(data.get("device_type") or "Synthetic IoMT Telemetry Generator").strip()[:80],
        hardware_type=hardware_type,
        transport=transport,
        protocol_version=PROTOCOL_VERSION,
        token_hash=token_digest(token),
        assigned_case_id=case.id,
        digital_twin_device_id=twin.id if twin else None,
        firmware_label=(data.get("firmware_label") or "").strip()[:80] or None,
        created_by_id=getattr(actor, "id", None),
        created_by=getattr(actor, "display_name", None) or getattr(actor, "username", None) or "Administrator",
    )
    db.session.add(device)
    db.session.commit()
    return device, token


def rotate_token(device: EdgeDevice) -> str:
    token = generate_token(device.edge_reference)
    device.token_hash = token_digest(token)
    device.is_enabled = True
    device.status = "Provisioned"
    device.last_sequence = 0
    db.session.commit()
    return token


def revoke_device(device: EdgeDevice) -> None:
    device.is_enabled = False
    device.status = "Revoked"
    db.session.commit()


def set_enabled(device: EdgeDevice, enabled: bool) -> None:
    if enabled and device.status == "Revoked":
        raise ProvisioningError("Rotate the token to re-provision a revoked device.")
    device.is_enabled = enabled
    device.status = "Provisioned" if enabled else "Offline"
    db.session.commit()
