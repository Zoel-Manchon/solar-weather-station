import pytest

from station.domain.model import (
    UNIT_CELSIUS,
    UNIT_PERCENT,
    Measurement,
    TelemetryFrame,
)


class TestMeasurement:
    def test_valid(self):
        m = Measurement("temperature", 21.5, UNIT_CELSIUS)
        assert m.value == 21.5
        assert m.unit == UNIT_CELSIUS

    def test_rejects_empty_name(self):
        with pytest.raises(ValueError):
            Measurement("", 1.0, UNIT_CELSIUS)

    def test_rejects_unknown_unit(self):
        with pytest.raises(ValueError):
            Measurement("temperature", 1.0, "kelvin")

    def test_equality(self):
        a = Measurement("humidity", 50.0, UNIT_PERCENT)
        b = Measurement("humidity", 50.0, UNIT_PERCENT)
        assert a == b


class TestTelemetryFrame:
    def _frame(self, **kw):
        defaults = dict(
            device_id="sws-01",
            timestamp=1_750_000_000,
            measurements=[Measurement("temperature", 20.0, UNIT_CELSIUS)],
        )
        defaults.update(kw)
        return TelemetryFrame(**defaults)

    def test_rejects_empty_device_id(self):
        with pytest.raises(ValueError):
            self._frame(device_id="")

    def test_rejects_negative_timestamp(self):
        with pytest.raises(ValueError):
            self._frame(timestamp=-1)

    def test_get_by_name(self):
        f = self._frame()
        assert f.get("temperature").value == 20.0
        assert f.get("missing") is None

    def test_to_dict_shape(self):
        d = self._frame(sequence=7).to_dict()
        assert d["device_id"] == "sws-01"
        assert d["seq"] == 7
        assert d["readings"]["temperature"] == {"v": 20.0, "u": UNIT_CELSIUS}
