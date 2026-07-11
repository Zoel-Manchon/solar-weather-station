"""Simulated world shared by every sensor sim.

One coherent physical state instead of four independent random generators:
- diurnal temperature curve (sine, min at ~05:00, max at ~15:00)
- sun elevation drives lux AND solar charging
- rain events depress lux and particulates and raise humidity
- pressure follows a bounded random walk (weather fronts)

All sensor sims read from the same WeatherWorld, so a rainy sample looks
rainy on every channel — exactly what you want on a Grafana demo dashboard.
"""

import math
import random

SECONDS_PER_DAY = 86400


class WeatherWorld:
    def __init__(self, clock, seed: int = None, base_temp_c: float = 16.0,
                 temp_amplitude_c: float = 7.0):
        self._clock = clock
        self._rng = random.Random(seed)
        self.base_temp_c = base_temp_c
        self.temp_amplitude_c = temp_amplitude_c

        self._pressure_hpa = 1013.0 + self._rng.uniform(-8, 8)
        self._rain_intensity = 0.0       # mm/h
        self._rain_until = 0             # epoch when current event ends
        self._last_step = None

    # -- internal ------------------------------------------------------------

    def _seconds_of_day(self, ts: int) -> int:
        return ts % SECONDS_PER_DAY

    def _step(self):
        """Advance stochastic state at most once per world-second."""
        ts = self._clock.now()
        if self._last_step == ts:
            return
        self._last_step = ts

        # Pressure: bounded random walk, ~±10 hPa around 1013.
        self._pressure_hpa += self._rng.uniform(-0.05, 0.05)
        self._pressure_hpa = min(1035.0, max(985.0, self._pressure_hpa))

        # Rain: low pressure raises the odds of an event starting.
        if ts >= self._rain_until:
            self._rain_intensity = 0.0
            storm_bias = max(0.0, (1010.0 - self._pressure_hpa) / 1000.0)
            if self._rng.random() < 0.0005 + storm_bias:
                self._rain_intensity = self._rng.uniform(0.5, 12.0)
                self._rain_until = ts + self._rng.randint(600, 7200)

    # -- public state --------------------------------------------------------

    def sun_elevation(self) -> float:
        """0.0 (night) .. 1.0 (solar noon). Sunrise ~06:00, sunset ~20:00."""
        s = self._seconds_of_day(self._clock.now())
        sunrise, sunset = 6 * 3600, 20 * 3600
        if s <= sunrise or s >= sunset:
            return 0.0
        return math.sin(math.pi * (s - sunrise) / (sunset - sunrise))

    def temperature_c(self) -> float:
        self._step()
        s = self._seconds_of_day(self._clock.now())
        # Minimum around 05:00, maximum around 15:00.
        phase = 2 * math.pi * (s - 5 * 3600) / SECONDS_PER_DAY
        diurnal = -math.cos(phase) * self.temp_amplitude_c
        rain_cooling = -2.0 if self.is_raining() else 0.0
        return self.base_temp_c + diurnal + rain_cooling + self._rng.gauss(0, 0.15)

    def humidity_pct(self) -> float:
        self._step()
        # Inverse of temperature swing; saturates while raining.
        t = self.temperature_c()
        base = 85.0 - (t - self.base_temp_c) * 2.5
        if self.is_raining():
            base = max(base, 92.0)
        return min(100.0, max(15.0, base + self._rng.gauss(0, 1.5)))

    def pressure_hpa(self) -> float:
        self._step()
        return self._pressure_hpa + self._rng.gauss(0, 0.05)

    def illuminance_lux(self) -> float:
        self._step()
        clear_sky = 100_000.0 * self.sun_elevation()
        if self.is_raining():
            clear_sky *= 0.15
        # Never fully zero: moonlight/street glow floor.
        return max(0.5, clear_sky * self._rng.uniform(0.9, 1.0))

    def pm_ug_m3(self) -> tuple:
        """(pm1_0, pm2_5, pm10). Rain scrubs particulates."""
        self._step()
        base = 8.0 + 6.0 * (1.0 - self.sun_elevation())  # worse at night (inversion)
        if self.is_raining():
            base *= 0.4
        pm25 = max(0.5, base + self._rng.gauss(0, 1.2))
        return (pm25 * 0.7, pm25, pm25 * 1.6)

    def rain_mm_h(self) -> float:
        self._step()
        if self._rain_intensity <= 0:
            return 0.0
        return max(0.0, self._rain_intensity + self._rng.gauss(0, 0.3))

    def is_raining(self) -> bool:
        return self._rain_intensity > 0.0

    # -- test / demo helpers -------------------------------------------------

    def force_rain(self, mm_h: float, duration_s: int = 3600):
        self._rain_intensity = mm_h
        self._rain_until = self._clock.now() + duration_s
