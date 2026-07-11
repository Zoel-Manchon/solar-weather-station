"""Ports — the hexagon's edges.

Plain base classes with NotImplementedError instead of abc.ABC:
MicroPython does not ship the `abc` module. Same contract, zero deps.

Driving side (application calls these):   SensorPort, PowerMonitorPort, ClockPort
Driven side (application pushes through): CodecPort, TransportPort
"""


class SensorPort:
    """Anything that produces Measurements: BME280, BH1750, PMS5003, rain gauge...

    One adapter per physical (or simulated) sensor. `read()` may raise
    SensorError; the use case decides whether a partial frame is acceptable.
    """

    name = "sensor"

    def read(self) -> list:
        """Return a list of Measurement objects."""
        raise NotImplementedError

    def warmup_seconds(self) -> int:
        """Seconds the sensor needs after power-on before data is trustworthy.

        Matters for duty-cycled battery operation (PMS5003 needs ~30 s of fan).
        """
        return 0


class PowerMonitorPort:
    """Battery / solar telemetry (ADC divider on the 18650, INA219 later...)."""

    def battery_voltage(self) -> float:
        raise NotImplementedError


class ClockPort:
    """Time source. Real: RTC/NTP-synced. Sim: accelerated virtual clock."""

    def now(self) -> int:
        """Unix epoch seconds."""
        raise NotImplementedError

    def sleep(self, seconds: float) -> None:
        raise NotImplementedError


class CodecPort:
    """Frame -> bytes. JSON while simulating; compact binary/CBOR for LoRa
    (SX1276 P2P payload budget is ~255 bytes — JSON will not survive there)."""

    def encode(self, frame) -> bytes:
        raise NotImplementedError

    def decode(self, payload: bytes):
        """Inverse of encode. Used by the gateway and by round-trip tests."""
        raise NotImplementedError


class TransportPort:
    """Where encoded frames go: console, MQTT (sim phase), LoRa P2P (hardware)."""

    def send(self, payload: bytes) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class SensorError(Exception):
    """Raised by adapters when a physical read fails (I2C NAK, UART timeout...)."""

    def __init__(self, sensor_name: str, detail: str = ""):
        self.sensor_name = sensor_name
        self.detail = detail
        super().__init__("%s: %s" % (sensor_name, detail))
