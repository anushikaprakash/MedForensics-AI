"""In-memory transport used by virtual demos and CI."""


class VirtualTransport:
    def __init__(self, frames):
        self._frames = iter(frames)

    def read_lines(self):
        yield from self._frames


class FakeSerialTransport(VirtualTransport):
    """Serial-compatible fake without COM-port or pyserial access."""
