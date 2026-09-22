# Trusted LAN Demonstration

This mode exposes two separate HTTP services to devices on the same trusted network. It is for synthetic classroom demonstrations, not public Internet exposure and not real patient data.

## Start

From the repository root, use two PowerShell windows:

```powershell
.\.venv\Scripts\python.exe run.py --lan
```

```powershell
.\.venv\Scripts\python.exe run_meridian.py --lan
```

Both commands force debug mode off. MedForensics listens on port 5077; Meridian listens on 5088. They remain separate Flask applications.

Find the laptop address and exact URLs without an Internet service:

```powershell
.\.venv\Scripts\python.exe -m tools.network_urls
```

On another device connected to the same trusted Wi-Fi, type the printed URLs. A client/device isolation option on guest Wi-Fi can prevent LAN devices from reaching one another.

## Windows Firewall

Do not disable Windows Firewall. If Windows prompts when each Python process first listens, select **Allow access**, enable **Private networks** only, and leave **Public networks** unchecked. If no prompt appears, an administrator can open **Windows Defender Firewall with Advanced Security → Inbound Rules → New Rule → Port → TCP**, create separate rules for local ports `5077` and `5088`, allow the connection only on the **Private** profile, and scope **Remote IP addresses** to the local subnet where practical. Remove or disable those rules after the demonstration if they are no longer needed.

## Safety

- Use a strong persistent `SECRET_KEY` in `.env`; do not share it.
- Use temporary demonstration accounts and strong passwords.
- Keep `AI_ENABLED=false` unless provider/data handling has been approved.
- Keep the edge gateway loopback-only unless its separate authenticated deployment boundary is reviewed.
- Do not use port forwarding, router exposure, tunnels, or a public IP.
- HTTP LAN traffic is not encrypted. Use only synthetic demonstration data on a trusted network.
