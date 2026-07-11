"""Use case: collect one telemetry frame from all sensors and publish it.

Depends ONLY on domain ports. No paho-mqtt, no machine.I2C, no json here.
"""

from station.domain.model import UNIT_VOLT, Measurement, TelemetryFrame
from station.domain.ports import SensorError


class CollectTelemetry:
    """Reads every sensor, appends power telemetry, builds a TelemetryFrame."""

    def __init__(self, device_id: str, sensors: list, clock, power=None):
        if not sensors:
            raise ValueError("at least one sensor is required")
        self._device_id = device_id
        self._sensors = list(sensors)
        self._clock = clock
        self._power = power
        self._sequence = 0

    def execute(self) -> TelemetryFrame:
        """Build a frame. Failing sensors are skipped (partial frames are
        better than no frame on a battery-powered field device); the list of
        failures is attached for the caller via `last_errors`."""
        measurements = []
        self.last_errors = []

        for sensor in self._sensors:
            try:
                measurements.extend(sensor.read())
            except SensorError as exc:
                self.last_errors.append(exc)

        if self._power is not None:
            measurements.append(
                Measurement("battery_voltage", self._power.battery_voltage(), UNIT_VOLT)
            )

        if not measurements:
            # Every sensor failed — that IS an error condition.
            raise SensorError("all", "no sensor produced data")

        frame = TelemetryFrame(
            device_id=self._device_id,
            timestamp=self._clock.now(),
            measurements=measurements,
            sequence=self._sequence,
        )
        self._sequence += 1
        return frame


class PublishTelemetry:
    """Collect -> encode -> transport. The full driving pipeline for one cycle."""

    def __init__(self, collector: CollectTelemetry, codec, transport):
        self._collector = collector
        self._codec = codec
        self._transport = transport

    def execute(self) -> TelemetryFrame:
        frame = self._collector.execute()
        payload = self._codec.encode(frame)
        self._transport.send(payload)
        return frame
