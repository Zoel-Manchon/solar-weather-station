import pytest

from station.adapters.codec.json_codec import JsonCodec
from station.adapters.sim.clock import ManualClock
from station.adapters.sim.sensors import StaticSensor
from station.adapters.transport.console import MemoryTransport
from station.application.collect import CollectTelemetry, PublishTelemetry
from station.application.scheduler import DutyCycleScheduler
from station.domain.model import UNIT_CELSIUS, UNIT_LUX, Measurement
from station.domain.ports import SensorError, SensorPort


class BrokenSensor(SensorPort):
    name = "broken"

    def read(self):
        raise SensorError(self.name, "boom")


class FakePower:
    def battery_voltage(self):
        return 3.87


def make_collector(sensors=None, power=None):
    sensors = sensors or [
        StaticSensor("bme280", [Measurement("temperature", 20.0, UNIT_CELSIUS)]),
        StaticSensor("bh1750", [Measurement("illuminance", 12000.0, UNIT_LUX)]),
    ]
    return CollectTelemetry("sws-test", sensors, ManualClock(1000), power)


class TestCollectTelemetry:
    def test_requires_sensors(self):
        with pytest.raises(ValueError):
            CollectTelemetry("x", [], ManualClock())

    def test_collects_all_measurements(self):
        frame = make_collector().execute()
        assert frame.device_id == "sws-test"
        assert frame.timestamp == 1000
        assert {m.name for m in frame.measurements} == {"temperature", "illuminance"}

    def test_appends_battery_when_power_present(self):
        frame = make_collector(power=FakePower()).execute()
        assert frame.get("battery_voltage").value == 3.87

    def test_sequence_increments(self):
        c = make_collector()
        assert c.execute().sequence == 0
        assert c.execute().sequence == 1

    def test_partial_frame_on_sensor_failure(self):
        c = make_collector(
            sensors=[
                BrokenSensor(),
                StaticSensor("bme280", [Measurement("temperature", 20.0, UNIT_CELSIUS)]),
            ]
        )
        frame = c.execute()
        assert frame.get("temperature") is not None
        assert len(c.last_errors) == 1
        assert c.last_errors[0].sensor_name == "broken"

    def test_all_sensors_failing_raises(self):
        c = make_collector(sensors=[BrokenSensor()])
        with pytest.raises(SensorError):
            c.execute()


class TestPublishTelemetry:
    def test_encodes_and_sends(self):
        transport = MemoryTransport()
        publisher = PublishTelemetry(make_collector(), JsonCodec(), transport)
        frame = publisher.execute()
        assert len(transport.payloads) == 1
        assert JsonCodec().decode(transport.payloads[0]).device_id == frame.device_id


class TestDutyCycleScheduler:
    def _scheduler(self, clock, interval=300):
        publisher = PublishTelemetry(make_collector(), JsonCodec(), MemoryTransport())
        return DutyCycleScheduler(publisher, clock, interval_seconds=interval)

    def test_rejects_bad_interval(self):
        with pytest.raises(ValueError):
            self._scheduler(ManualClock(), interval=0)

    def test_runs_n_cycles_and_sleeps_between(self):
        clock = ManualClock(0)
        frames = []
        done = self._scheduler(clock, interval=60).run(cycles=3, on_frame=frames.append)
        assert done == 3
        assert len(frames) == 3
        assert clock.sleep_calls == [60, 60]  # no sleep after the last cycle

    def test_errors_reach_hook_without_killing_loop(self):
        clock = ManualClock(0)
        publisher = PublishTelemetry(
            CollectTelemetry("x", [BrokenSensor()], clock), JsonCodec(), MemoryTransport()
        )
        errors = []
        done = DutyCycleScheduler(publisher, clock, 10).run(cycles=2, on_error=errors.append)
        assert done == 2
        assert len(errors) == 2
