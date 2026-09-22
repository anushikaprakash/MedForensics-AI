"""Create small, inert Phase 3 fixtures without patient data, credentials, or malware."""

import binascii
import json
import struct
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "sample_data" / "phase3_forensic_tools"


def packet_capture(path: Path):
    payload = b"MEDFORENSICS SAFE PCAP DEMO"
    ethernet = bytes.fromhex("00112233445566778899aabb0800")
    total = 20 + 8 + len(payload)
    ip = bytes.fromhex("4500") + struct.pack("!H", total) + bytes.fromhex("0001400040110000c0000201c6336402")
    udp = struct.pack("!HHHH", 40404, 50505, 8 + len(payload), 0)
    frame = ethernet + ip + udp + payload
    path.write_bytes(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1) + struct.pack("<IIII", 1_725_000_000, 123456, len(frame), len(frame)) + frame)


def png_chunk(kind: bytes, data: bytes):
    return struct.pack("!I", len(data)) + kind + data + struct.pack("!I", binascii.crc32(kind + data) & 0xFFFFFFFF)


def metadata_png(path: Path):
    raw = b"\x00\xff\xff\xff\xff"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", struct.pack("!IIBBBBB", 1, 1, 8, 6, 0, 0, 0)) + png_chunk(b"tEXt", b"Author\x00MedForensics Synthetic Lab") + png_chunk(b"tEXt", b"Description\x00Safe metadata integration fixture") + png_chunk(b"IDAT", zlib.compress(raw)) + png_chunk(b"IEND", b""))


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "yara_marker.txt").write_text("Inert test content: MEDFORENSICS_SAFE_YARA_DEMO_2026\n", encoding="utf-8")
    (ROOT / "yara_clean.txt").write_text("Inert clean-control content with no managed marker.\n", encoding="utf-8")
    (ROOT / "autopsy_file_system").mkdir(exist_ok=True)
    (ROOT / "autopsy_file_system" / "incident_note.txt").write_text("Synthetic Autopsy fixture. No patient data.\n", encoding="utf-8")
    (ROOT / "autopsy_file_system" / "access.log").write_text("2026-09-14T10:00:00Z synthetic_user viewed synthetic_record\n", encoding="utf-8")
    packet_capture(ROOT / "synthetic_network.pcap")
    metadata_png(ROOT / "synthetic_metadata.png")
    (ROOT / "README.json").write_text(json.dumps({
        "classification": "safe synthetic forensic fixtures", "contains_patient_data": False,
        "contains_credentials": False, "contains_malware": False,
        "memory_fixture": "not bundled; a real supported capture is required for successful Volatility analysis",
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
