"""Shared, deliberately small forensic-tool vocabularies."""

TOOL_IDS = ("autopsy", "volatility3", "tshark", "wireshark", "yara", "exiftool")
RUN_STATUSES = (
    "Prepared", "Running", "Awaiting External Analysis", "Awaiting Import",
    "Completed", "Completed With Warnings", "Failed", "Unavailable",
)
FINAL_TOOL_STATUSES = (
    "FULLY INTEGRATED", "WORKING DESKTOP BRIDGE", "PARTIALLY INTEGRATED",
    "INSTALLED BUT NOT INTEGRATED", "NOT INSTALLED", "NOT PRESENT", "BROKEN",
)

EVIDENCE_COMPATIBILITY = {
    "autopsy": {".img", ".dd", ".raw", ".e01", ".001", ".vhd", ".vhdx", ".vmdk", ".zip", ".txt", ".log", ".csv", ".json"},
    "volatility3": {".raw", ".mem", ".vmem", ".dmp", ".lime"},
    "tshark": {".pcap", ".pcapng", ".cap"},
    "wireshark": {".pcap", ".pcapng", ".cap"},
    "yara": None,
    "exiftool": None,
}

DISPLAY_NAMES = {
    "autopsy": "Autopsy", "volatility3": "Volatility 3", "tshark": "TShark",
    "wireshark": "Wireshark", "yara": "YARA", "exiftool": "ExifTool",
}
