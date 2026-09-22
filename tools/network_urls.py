"""Print private LAN URLs without querying an external IP service."""
from __future__ import annotations
import argparse
import ipaddress
import socket

def lan_ipv4() -> str:
    candidates: list[str] = []
    try:
        candidates.extend(item[4][0] for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
    except socket.gaierror:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))  # RFC 5737 TEST-NET; no packet is sent.
            candidates.insert(0, probe.getsockname()[0])
    except OSError:
        pass
    for value in candidates:
        address=ipaddress.ip_address(value)
        if address.is_private and not address.is_loopback and not address.is_link_local:
            return value
    raise RuntimeError("No private LAN IPv4 address was found. Connect to the trusted network and retry.")

def main() -> None:
    parser=argparse.ArgumentParser(description="Show MedForensics and Meridian LAN URLs")
    parser.add_argument("--medforensics-port",type=int,default=5077)
    parser.add_argument("--meridian-port",type=int,default=5088)
    args=parser.parse_args(); address=lan_ipv4()
    print(f"Laptop LAN IPv4: {address}")
    print(f"MedForensics AI: http://{address}:{args.medforensics_port}")
    print(f"Meridian Hospital: http://{address}:{args.meridian_port}")

if __name__ == "__main__": main()
