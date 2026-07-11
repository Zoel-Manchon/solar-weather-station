"""Domain model — pure business objects.

MicroPython-compatible on purpose:
- no `typing`, `dataclasses` or `enum` imports (not available on the ESP32)
- annotations use builtins only (parsed and ignored by MicroPython)

This module must NEVER import from adapters or application layers.
"""

# --- Units (plain constants: MicroPython has no enum) -----------------------
UNIT_CELSIUS = "degC"
UNIT_HPA = "hPa"
UNIT_PERCENT = "%"
UNIT_LUX = "lx"
UNIT_UG_M3 = "ug/m3"
UNIT_BOOL = "bool"
UNIT_MM_H = "mm/h"
UNIT_VOLT = "V"

VALID_UNITS = (
    UNIT_CELSIUS,
    UNIT_HPA,
    UNIT_PERCENT,
    UNIT_LUX,
    UNIT_UG_M3,
    UNIT_BOOL,
    UNIT_MM_H,
    UNIT_VOLT,
)


class Measurement:
    """A single physical quantity read from a sensor."""

    __slots__ = ("name", "value", "unit")

    def __init__(self, name: str, value: float, unit: str):
        if not name:
            raise ValueError("measurement name must not be empty")
        if unit not in VALID_UNITS:
            raise ValueError("unknown unit: %s" % unit)
        self.name = name
        self.value = float(value)
        self.unit = unit

    def __repr__(self):
        return "Measurement(%s=%.3f %s)" % (self.name, self.value, self.unit)

    def __eq__(self, other):
        return (
            isinstance(other, Measurement)
            and self.name == other.name
            and self.value == other.value
            and self.unit == other.unit
        )


class TelemetryFrame:
    """One complete station report: everything sent in a single LoRa packet."""

    __slots__ = ("device_id", "timestamp", "measurements", "sequence")

    def __init__(self, device_id: str, timestamp: int, measurements: list, sequence: int = 0):
        if not device_id:
            raise ValueError("device_id must not be empty")
        if timestamp < 0:
            raise ValueError("timestamp must be a positive epoch value")
        if sequence < 0:
            raise ValueError("sequence must be >= 0")
        self.device_id = device_id
        self.timestamp = int(timestamp)
        self.measurements = list(measurements)
        self.sequence = int(sequence)

    def get(self, name: str):
        """Return the first measurement with this name, or None."""
        for m in self.measurements:
            if m.name == name:
                return m
        return None

    def to_dict(self) -> dict:
        """Serialization-friendly view. Codecs live in adapters; this is just shape."""
        return {
            "device_id": self.device_id,
            "ts": self.timestamp,
            "seq": self.sequence,
            "readings": {m.name: {"v": m.value, "u": m.unit} for m in self.measurements},
        }

    def __repr__(self):
        return "TelemetryFrame(%s seq=%d n=%d)" % (
            self.device_id,
            self.sequence,
            len(self.measurements),
        )
