"""Explicit-port USB serial transport for an optional ESP32 demo board."""


class SerialTransport:
    def __init__(self, port: str, baud_rate: int = 115200, timeout_seconds: float = 1.0):
        if not port or not port.strip():
            raise ValueError("An explicit serial port is required; automatic scanning is disabled.")
        self.port = port.strip()
        self.baud_rate = int(baud_rate)
        self.timeout_seconds = float(timeout_seconds)

    def read_lines(self):
        try:
            import serial
        except ImportError as error:
            raise RuntimeError("Serial mode requires the optional pyserial dependency.") from error
        with serial.Serial(self.port, self.baud_rate, timeout=self.timeout_seconds) as connection:
            while True:
                raw = connection.readline()
                if not raw:
                    continue
                try:
                    yield raw.decode("utf-8", errors="strict").strip()
                except UnicodeDecodeError:
                    continue
