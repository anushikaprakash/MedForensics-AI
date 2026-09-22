# ESP32 MedForensics Synthetic Edge Firmware

This optional Arduino sketch turns an ESP32 development board into a harmless USB-serial generator of `MF-EDGE/1.0` newline-delimited JSON. It requires no sensor, Wi-Fi, internet, hospital connection, or real medical device. An optional development-board button emits only `demo_marker`.

## Upload

1. Open `esp32_medforensics_edge.ino` in Arduino IDE.
2. Select the exact ESP32 board and explicit USB COM port.
3. Upload the sketch.
4. Open serial at 115200 baud or run the local Edge Agent with `MF_EDGE_SERIAL_PORT` set explicitly.

The fixed `FORENSIC_DEMO_MODE` label may be changed to `NORMAL`, `AUTH_DEMO`, `CONFIG_DEMO`, or `WARNING_DEMO`; it is metadata only. No attack/exploit/malware mode exists.

The sketch produces only startup, heartbeat, authentication, configuration-access, warning, and optional marker events. It cannot control therapy, medication, ventilation, pumps, clinical equipment, firmware, or remote systems.

**Hardware integration implemented but physical-board validation remains pending.**

**Physical Hardware Validation: PENDING**
