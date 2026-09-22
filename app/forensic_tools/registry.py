"""Single source of truth for external tool adapters and truthful availability."""

from functools import lru_cache

from .adapters import AutopsyAdapter, ExifToolAdapter, TSharkAdapter, VolatilityAdapter, WiresharkAdapter, YaraAdapter


ADAPTER_TYPES = (AutopsyAdapter, VolatilityAdapter, TSharkAdapter, WiresharkAdapter, YaraAdapter, ExifToolAdapter)


class ToolRegistry:
    def __init__(self):
        self._adapters = {adapter.tool_id: adapter() for adapter in ADAPTER_TYPES}

    def get(self, tool_id):
        try: return self._adapters[tool_id]
        except KeyError as exc: raise ValueError("Unknown forensic tool.") from exc

    def availability(self):
        return {tool_id: adapter.detect() for tool_id, adapter in self._adapters.items()}


def registry(): return ToolRegistry()
