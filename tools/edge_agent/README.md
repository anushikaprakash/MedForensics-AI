# Local MF-EDGE Agent

This optional agent reads synthetic `MF-EDGE/1.0` NDJSON from a virtual transport or an explicitly selected USB serial port, then forwards one bounded JSON event at a time to the local MedForensics gateway. It cannot scan ports, fetch URLs, control a device, write configuration, update firmware, or process patient/clinical data.

Set `MF_EDGE_TOKEN` from the one-time provisioning screen. The default endpoint is `http://127.0.0.1:5077/edge/v1/telemetry`. Serial mode additionally requires an explicit `MF_EDGE_SERIAL_PORT`; the default baud is 115200.

```powershell
$env:MF_EDGE_TOKEN = '<one-time-token>'
python tools/virtual_edge_device.py --scenario normal --forward

$env:MF_EDGE_SERIAL_PORT = 'COM4'
python -m tools.edge_agent.agent --mode serial
```

Never commit or log the token. **Physical Hardware Validation: PENDING.**
