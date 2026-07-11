"""Composition root — the ONLY place where concrete adapters meet use cases.

    python -m runner.run_sim                          # console, real time
    python -m runner.run_sim --speed 60               # 1 sim-day / 24 min
    python -m runner.run_sim --mqtt localhost --speed 120 --interval 300
    python -m runner.run_sim --cycles 5               # smoke test and exit

When the hardware arrives: swap Sim* for Hw* imports here (and only here).
"""

import argparse
import sys

from station.adapters.codec.json_codec import JsonCodec
from station.adapters.sim.clock import SimClock, SystemClock
from station.adapters.sim.environment import WeatherWorld
from station.adapters.sim.sensors import (
    SimBH1750,
    SimBME280,
    SimPMS5003,
    SimPowerMonitor,
    SimRainSensor,
)
from station.adapters.transport.console import ConsoleTransport
from station.application.collect import CollectTelemetry, PublishTelemetry
from station.application.scheduler import DutyCycleScheduler


class _RainCue:
    """Wraps the publish use case: fires a scripted rain event once the
    virtual clock passes the cue point. Demo-only — lives in the composition
    root, the hexagon knows nothing about it."""

    def __init__(self, publish, world, clock, at_epoch, mm_h, duration_s):
        self._publish = publish
        self._world = world
        self._clock = clock
        self._at = at_epoch
        self._mm_h = mm_h
        self._duration_s = duration_s
        self._fired = False

    def execute(self):
        if not self._fired and self._clock.now() >= self._at:
            self._world.force_rain(self._mm_h, self._duration_s)
            self._fired = True
        return self._publish.execute()


def build_scheduler(args):
    clock = SimClock(speed=args.speed) if args.speed != 1.0 else SystemClock()
    world = WeatherWorld(clock, seed=args.seed)

    sensors = [
        SimBME280(world, fail_rate=args.fail_rate),
        SimBH1750(world, fail_rate=args.fail_rate),
        SimPMS5003(world, fail_rate=args.fail_rate),
        SimRainSensor(world, fail_rate=args.fail_rate),
    ]
    power = SimPowerMonitor(world)

    if args.mqtt:
        from station.adapters.transport.mqtt_direct import MqttTransport

        transport = MqttTransport(host=args.mqtt, port=args.mqtt_port)
    else:
        transport = ConsoleTransport()

    collector = CollectTelemetry(args.device_id, sensors, clock, power)
    publisher = PublishTelemetry(collector, JsonCodec(), transport)

    if args.rain_at is not None:
        publisher = _RainCue(
            publisher, world, clock,
            at_epoch=clock.now() + int(args.rain_at * 60),
            mm_h=args.rain_mmh,
            duration_s=int(args.rain_duration * 60),
        )

    return DutyCycleScheduler(publisher, clock, interval_seconds=args.interval), transport


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="run_sim", description="Simulated weather station")
    parser.add_argument("--device-id", default="sws-01")
    parser.add_argument("--interval", type=int, default=300,
                        help="seconds between frames (virtual seconds if --speed > 1)")
    parser.add_argument("--speed", type=float, default=1.0,
                        help="time acceleration factor (60 = a day in 24 min)")
    parser.add_argument("--cycles", type=int, default=0, help="0 = run forever")
    parser.add_argument("--mqtt", metavar="HOST", default=None,
                        help="publish to this MQTT broker instead of stdout")
    parser.add_argument("--mqtt-port", type=int, default=1883)
    parser.add_argument("--fail-rate", type=float, default=0.0,
                        help="probability [0-1] of a simulated sensor fault per read")
    parser.add_argument("--seed", type=int, default=None, help="deterministic world")
    parser.add_argument("--rain-at", type=float, default=None, metavar="MIN",
                        help="force a rain event after MIN virtual minutes (demo)")
    parser.add_argument("--rain-mmh", type=float, default=6.0,
                        help="intensity of the forced rain event in mm/h")
    parser.add_argument("--rain-duration", type=float, default=90.0, metavar="MIN",
                        help="duration of the forced rain event in virtual minutes")
    args = parser.parse_args(argv)

    scheduler, transport = build_scheduler(args)

    def on_frame(frame):
        batt = frame.get("battery_voltage")
        sys.stderr.write(
            "[frame %04d] %s @ %d (%d readings, batt=%s V)\n"
            % (frame.sequence, frame.device_id, frame.timestamp,
               len(frame.measurements), "%.2f" % batt.value if batt else "?")
        )

    def on_error(exc):
        sys.stderr.write("[error] %r\n" % exc)

    try:
        scheduler.run(cycles=args.cycles, on_frame=on_frame, on_error=on_error)
    except KeyboardInterrupt:
        pass
    finally:
        transport.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
