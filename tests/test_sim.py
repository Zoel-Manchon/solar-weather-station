import pytest

from station.adapters.sim.clock import ManualClock, SimClock
from station.adapters.sim.environment import WeatherWorld
from station.adapters.sim.sensors import (
    SimBH1750,
    SimBME280,
    SimPMS5003,
    SimPowerMonitor,
    SimRainSensor,
)
from station.domain.ports import SensorError

NOON = 12 * 3600
MIDNIGHT = 0


def make_world(seconds_of_day=NOON, seed=1):
    clock = ManualClock(seconds_of_day)
    return WeatherWorld(clock, seed=seed), clock


class TestWeatherWorld:
    def test_sun_is_up_at_noon_and_down_at_midnight(self):
        world, clock = make_world(NOON)
        assert world.sun_elevation() > 0.9
        clock._now = MIDNIGHT
        assert world.sun_elevation() == 0.0

    def test_temperature_warmer_at_15h_than_at_05h(self):
        world, clock = make_world(15 * 3600)
        t_afternoon = world.temperature_c()
        clock._now = 5 * 3600
        t_dawn = world.temperature_c()
        assert t_afternoon > t_dawn

    def test_pressure_stays_in_physical_band(self):
        world, clock = make_world()
        for _ in range(500):
            clock.advance(60)
            assert 980.0 <= world.pressure_hpa() <= 1040.0

    def test_rain_saturates_humidity_and_cuts_lux(self):
        world, _ = make_world(NOON)
        lux_dry = world.illuminance_lux()
        world.force_rain(5.0)
        assert world.humidity_pct() >= 90.0
        assert world.illuminance_lux() < lux_dry * 0.3
        assert world.rain_mm_h() > 0

    def test_rain_scrubs_particulates(self):
        world, _ = make_world(NOON)
        _, pm25_dry, _ = world.pm_ug_m3()
        world.force_rain(8.0)
        _, pm25_wet, _ = world.pm_ug_m3()
        assert pm25_wet < pm25_dry


class TestSimSensors:
    def test_bme280_ranges(self):
        world, _ = make_world()
        by_name = {m.name: m for m in SimBME280(world).read()}
        assert -20 < by_name["temperature"].value < 50
        assert 0 <= by_name["humidity"].value <= 100
        assert 980 <= by_name["pressure"].value <= 1040

    def test_bh1750_positive(self):
        world, _ = make_world()
        (lux,) = SimBH1750(world).read()
        assert lux.value > 0

    def test_pms5003_ordering_and_warmup(self):
        world, _ = make_world()
        sensor = SimPMS5003(world)
        assert sensor.warmup_seconds() == 30
        by_name = {m.name: m.value for m in sensor.read()}
        assert by_name["pm1_0"] < by_name["pm2_5"] < by_name["pm10"]

    def test_rain_sensor_flags_rain(self):
        world, _ = make_world()
        world.force_rain(3.0)
        by_name = {m.name: m.value for m in SimRainSensor(world).read()}
        assert by_name["raining"] == 1.0
        assert by_name["rain_rate"] > 0

    def test_fail_rate_one_always_raises(self):
        world, _ = make_world()
        with pytest.raises(SensorError):
            SimBME280(world, fail_rate=1.0).read()


class TestSimPowerMonitor:
    def test_charges_by_day_discharges_by_night(self):
        world, clock = make_world(NOON)
        power = SimPowerMonitor(world, start_voltage=3.80)
        power.battery_voltage()
        clock.advance(4 * 3600)          # 4 sunny hours
        v_after_sun = power.battery_voltage()
        assert v_after_sun > 3.80

        clock._now = 22 * 3600           # night
        power.battery_voltage()
        clock.advance(6 * 3600)          # 6 dark hours
        assert power.battery_voltage() < v_after_sun

    def test_voltage_clamped(self):
        world, clock = make_world(NOON)
        power = SimPowerMonitor(world, start_voltage=4.19, charge_per_hour=1.0)
        power.battery_voltage()
        clock.advance(10 * 3600)
        assert power.battery_voltage() <= SimPowerMonitor.V_MAX


class TestSimClock:
    def test_acceleration(self):
        clock = SimClock(start_epoch=0, speed=1000.0)
        clock.sleep(100)  # 0.1 s real
        assert clock.now() >= 100

    def test_rejects_zero_speed(self):
        with pytest.raises(ValueError):
            SimClock(speed=0)
