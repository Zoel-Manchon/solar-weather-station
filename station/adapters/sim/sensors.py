"""Simulated sensor adapters.

Each class implements SensorPort with the SAME name + measurement names the
real hardware adapters will use — swapping sim -> hw is a one-line change in
the composition root (runner), nothing else moves.
"""

import random

from station.domain.model import (
    UNIT_BOOL,
    UNIT_CELSIUS,
    UNIT_HPA,
    UNIT_LUX,
    UNIT_MM_H,
    UNIT_PERCENT,
    UNIT_UG_M3,
    UNIT_VOLT,
    Measurement,
)
from station.domain.ports import PowerMonitorPort, SensorError, SensorPort


class SimBME280(SensorPort):
    """Temperature / humidity / pressure."""

    name = "bme280"

    def __init__(self, world, fail_rate: float = 0.0, seed: int = None):
        self._world = world
        self._fail_rate = fail_rate
        self._rng = random.Random(seed)

    def read(self) -> list:
        if self._rng.random() < self._fail_rate:
            raise SensorError(self.name, "simulated I2C NAK")
        return [
            Measurement("temperature", self._world.temperature_c(), UNIT_CELSIUS),
            Measurement("humidity", self._world.humidity_pct(), UNIT_PERCENT),
            Measurement("pressure", self._world.pressure_hpa(), UNIT_HPA),
        ]


class SimBH1750(SensorPort):
    """Ambient light."""

    name = "bh1750"

    def __init__(self, world, fail_rate: float = 0.0, seed: int = None):
        self._world = world
        self._fail_rate = fail_rate
        self._rng = random.Random(seed)

    def read(self) -> list:
        if self._rng.random() < self._fail_rate:
            raise SensorError(self.name, "simulated I2C NAK")
        return [Measurement("illuminance", self._world.illuminance_lux(), UNIT_LUX)]


class SimPMS5003(SensorPort):
    """Particulate matter. Real unit needs ~30 s of fan spin-up after power-on."""

    name = "pms5003"

    def __init__(self, world, fail_rate: float = 0.0, seed: int = None):
        self._world = world
        self._fail_rate = fail_rate
        self._rng = random.Random(seed)

    def warmup_seconds(self) -> int:
        return 30

    def read(self) -> list:
        if self._rng.random() < self._fail_rate:
            raise SensorError(self.name, "simulated UART timeout")
        pm1, pm25, pm10 = self._world.pm_ug_m3()
        return [
            Measurement("pm1_0", pm1, UNIT_UG_M3),
            Measurement("pm2_5", pm25, UNIT_UG_M3),
            Measurement("pm10", pm10, UNIT_UG_M3),
        ]


class SimRainSensor(SensorPort):
    """Rain detection + estimated intensity."""

    name = "rain"

    def __init__(self, world, fail_rate: float = 0.0, seed: int = None):
        self._world = world
        self._fail_rate = fail_rate
        self._rng = random.Random(seed)

    def read(self) -> list:
        if self._rng.random() < self._fail_rate:
            raise SensorError(self.name, "simulated ADC fault")
        return [
            Measurement("raining", 1.0 if self._world.is_raining() else 0.0, UNIT_BOOL),
            Measurement("rain_rate", self._world.rain_mm_h(), UNIT_MM_H),
        ]


class SimPowerMonitor(PowerMonitorPort):
    """18650 + solar model: discharges at night, charges with sun elevation.

    Voltage clamped to a protected-cell window [3.30, 4.20] V.
    """

    V_MIN, V_MAX = 3.30, 4.20

    def __init__(self, world, start_voltage: float = 3.95,
                 drain_per_hour: float = 0.004, charge_per_hour: float = 0.02):
        self._world = world
        self._voltage = start_voltage
        self._drain = drain_per_hour
        self._charge = charge_per_hour
        self._last_ts = None

    def battery_voltage(self) -> float:
        ts = self._world._clock.now()
        if self._last_ts is not None:
            hours = max(0.0, (ts - self._last_ts) / 3600.0)
            delta = (self._charge * self._world.sun_elevation() - self._drain) * hours
            self._voltage = min(self.V_MAX, max(self.V_MIN, self._voltage + delta))
        self._last_ts = ts
        return round(self._voltage, 3)


class StaticSensor(SensorPort):
    """Test double: always returns the measurements it was given."""

    def __init__(self, name: str, measurements: list):
        self.name = name
        self._measurements = measurements

    def read(self) -> list:
        return list(self._measurements)


UNIT_VOLT_EXPORT = UNIT_VOLT  # re-export convenience for tests
