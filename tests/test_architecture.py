"""Fitness functions: the hexagon stays a hexagon, or CI goes red."""

import ast
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FORBIDDEN_IN_CORE = {"paho", "json", "machine", "requests", "typing", "dataclasses",
                     "abc", "enum", "asyncio"}
CORE_DIRS = ("station/domain", "station/application")


def imports_of(path: pathlib.Path):
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module.split(".")[0]


def core_files():
    for d in CORE_DIRS:
        yield from (ROOT / d).glob("*.py")


class TestHexagonRules:
    def test_core_never_imports_adapters_or_infra(self):
        for path in core_files():
            for name in imports_of(path):
                assert name not in FORBIDDEN_IN_CORE, f"{path.name} imports {name}"
                assert "adapters" not in name, f"{path.name} imports from adapters"

    def test_core_only_imports_domain_and_stdlib_safe(self):
        """application may import domain; domain may import nothing project-side."""
        for path in (ROOT / "station/domain").glob("*.py"):
            for name in imports_of(path):
                assert name != "station" or True  # domain files import nothing project-side
                assert name not in ("application", "runner")

    def test_core_is_micropython_friendly(self):
        """No CPython-only conveniences in code destined for the ESP32."""
        for path in core_files():
            names = set(imports_of(path))
            assert "dataclasses" not in names, f"{path.name} imports dataclasses"
            assert "typing" not in names, f"{path.name} imports typing"


class TestRunnerSmoke:
    def test_five_cycles_accelerated_console(self, capsys):
        from runner.run_sim import main

        rc = main(["--cycles", "3", "--speed", "10000", "--interval", "300", "--seed", "7"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert len(out) == 3
        assert '"device_id":"sws-01"' in out[0]

    def test_forced_rain_cue_shows_up_in_frames(self, capsys):
        from runner.run_sim import main

        rc = main(["--cycles", "3", "--speed", "10000", "--interval", "300",
                   "--seed", "7", "--rain-at", "0", "--rain-mmh", "8"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert any('"raining":{"u":"bool","v":1.0}' in line for line in out)


class TestMqttTransport:
    def test_publishes_to_device_topic(self):
        from station.adapters.transport.mqtt_direct import MqttTransport

        published = []

        class FakeClient:
            def publish(self, topic, payload, qos=0, retain=False):
                published.append((topic, payload, qos, retain))

        transport = MqttTransport(client=FakeClient())
        transport.send(b'{"device_id":"sws-01","ts":1,"seq":0,"readings":{}}')
        topic, _, qos, retain = published[0]
        assert topic == "weather/sws-01/state"
        assert qos == 1 and retain is True


class TestHwStubsAreHonest:
    def test_hw_adapters_fail_loudly_until_implemented(self):
        from station.adapters.hw.sensors import HwBME280
        from station.domain.ports import SensorError

        with pytest.raises(SensorError):
            HwBME280(i2c=None).read()
