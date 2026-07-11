"""JSON codec — the simulation-phase wire format.

Compact separators, sorted keys, values rounded to 3 decimals: deterministic
payloads that MQTT/Node-RED/Telegraf parse natively.

When LoRa hardware arrives, add `binary_codec.py` implementing the same
CodecPort (struct-packed, ~30 bytes/frame vs ~300 of JSON) and swap it in the
composition root. Nothing else changes — that is the point of the port.
"""

import json

from station.domain.model import Measurement, TelemetryFrame
from station.domain.ports import CodecPort


class JsonCodec(CodecPort):
    def encode(self, frame: TelemetryFrame) -> bytes:
        doc = frame.to_dict()
        for reading in doc["readings"].values():
            reading["v"] = round(reading["v"], 3)
        return json.dumps(doc, separators=(",", ":"), sort_keys=True).encode("utf-8")

    def decode(self, payload: bytes) -> TelemetryFrame:
        doc = json.loads(payload.decode("utf-8"))
        measurements = [
            Measurement(name, r["v"], r["u"]) for name, r in sorted(doc["readings"].items())
        ]
        return TelemetryFrame(
            device_id=doc["device_id"],
            timestamp=doc["ts"],
            measurements=measurements,
            sequence=doc.get("seq", 0),
        )
