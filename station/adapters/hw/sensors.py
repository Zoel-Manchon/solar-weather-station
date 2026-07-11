"""Hardware adapters — SKELETONS, ready to fill in when the sensors arrive.

Contract: identical `name` + measurement names as the sim adapters, so the
swap in runner/run_sim.py is mechanical.

Target runtime: MicroPython on ESP32. Driver plan per sensor is documented
in station/adapters/hw/WIRING.md.
"""

from station.domain.model import Measurement  # noqa: F401 — used when implemented
from station.domain.ports import PowerMonitorPort, SensorError, SensorPort


class HwBME280(SensorPort):
    """I2C @ 0x76/0x77. Driver: robert-hh/BME280 (bme280_float.py)."""

    name = "bme280"

    def __init__(self, i2c, address: int = 0x76):
        self._i2c = i2c
        self._address = address
        # TODO(hw): self._dev = bme280_float.BME280(i2c=i2c, address=address)

    def read(self) -> list:
        raise SensorError(self.name, "hardware adapter not implemented yet")
        # TODO(hw):
        # t, p, h = self._dev.read_compensated_data()
        # return [
        #     Measurement("temperature", t, UNIT_CELSIUS),
        #     Measurement("humidity", h, UNIT_PERCENT),
        #     Measurement("pressure", p / 100.0, UNIT_HPA),
        # ]


class HwBH1750(SensorPort):
    """I2C @ 0x23/0x5C. One-shot H-resolution mode (0x20), ~180 ms conversion."""

    name = "bh1750"

    def __init__(self, i2c, address: int = 0x23):
        self._i2c = i2c
        self._address = address

    def read(self) -> list:
        raise SensorError(self.name, "hardware adapter not implemented yet")


class HwPMS5003(SensorPort):
    """UART 9600 8N1, 32-byte frames 0x42 0x4D. Duty-cycle the SET pin:
    fan needs ~30 s before readings stabilise; sleep it between cycles to
    protect both the 18650 budget and the laser's lifetime."""

    name = "pms5003"

    def __init__(self, uart, set_pin=None):
        self._uart = uart
        self._set_pin = set_pin

    def warmup_seconds(self) -> int:
        return 30

    def read(self) -> list:
        raise SensorError(self.name, "hardware adapter not implemented yet")


class HwRainSensor(SensorPort):
    """FC-37/YL-83 style: digital pin (threshold) + ADC (intensity estimate).
    Power the board from a GPIO only while sampling — permanent bias corrodes
    the traces in weeks."""

    name = "rain"

    def __init__(self, adc, digital_pin=None, power_pin=None):
        self._adc = adc
        self._digital = digital_pin
        self._power = power_pin

    def read(self) -> list:
        raise SensorError(self.name, "hardware adapter not implemented yet")


class HwPowerMonitor(PowerMonitorPort):
    """18650 voltage via ADC + 100k/100k divider (cell 4.2 V max -> 2.1 V,
    safe under the ESP32 3.3 V ADC ceiling with 11 dB attenuation)."""

    def __init__(self, adc, divider_ratio: float = 2.0):
        self._adc = adc
        self._ratio = divider_ratio

    def battery_voltage(self) -> float:
        raise NotImplementedError("hardware adapter not implemented yet")
