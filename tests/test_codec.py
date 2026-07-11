import json

from station.adapters.codec.json_codec import JsonCodec
from station.domain.model import UNIT_CELSIUS, UNIT_HPA, Measurement, TelemetryFrame


def sample_frame():
    return TelemetryFrame(
        device_id="sws-01",
        timestamp=1_750_000_123,
        measurements=[
            Measurement("temperature", 21.4567, UNIT_CELSIUS),
            Measurement("pressure", 1013.2599, UNIT_HPA),
        ],
        sequence=42,
    )


class TestJsonCodec:
    def test_roundtrip(self):
        codec = JsonCodec()
        decoded = codec.decode(codec.encode(sample_frame()))
        assert decoded.device_id == "sws-01"
        assert decoded.timestamp == 1_750_000_123
        assert decoded.sequence == 42
        assert decoded.get("pressure").unit == UNIT_HPA

    def test_values_rounded_to_3_decimals(self):
        doc = json.loads(JsonCodec().encode(sample_frame()))
        assert doc["readings"]["temperature"]["v"] == 21.457

    def test_deterministic_output(self):
        codec = JsonCodec()
        assert codec.encode(sample_frame()) == codec.encode(sample_frame())

    def test_payload_is_compact(self):
        raw = JsonCodec().encode(sample_frame()).decode()
        assert ": " not in raw and ", " not in raw
