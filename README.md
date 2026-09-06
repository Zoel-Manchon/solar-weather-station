# solar-weather-station

[![CI](https://github.com/Zoel-Manchon/solar-weather-station/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Zoel-Manchon/solar-weather-station/actions/workflows/ci.yml)
![ESP32](https://img.shields.io/badge/ESP32-E7352C?style=flat-square&logo=espressif&logoColor=white)
![LoRa P2P](https://img.shields.io/badge/LoRa-P2P-E8B339?style=flat-square)
![Node-RED](https://img.shields.io/badge/Node--RED-8F0000?style=flat-square&logo=nodered&logoColor=white)
![InfluxDB](https://img.shields.io/badge/InfluxDB-22ADF6?style=flat-square&logo=influxdb&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?style=flat-square&logo=grafana&logoColor=white)
![license MIT](https://img.shields.io/badge/license-MIT-2A3340?style=flat-square)

**A self-powered ESP32 weather station whose core is written so it will run on the
microcontroller unchanged — and a test that walks the AST to keep it that way.**

<p align="center">
  <img src="docs/demo.gif" alt="Live Grafana dashboard: a simulated day with a scripted rain event, compressed into real minutes" width="850">
</p>

---

## At a glance

|  |  |
| --- | --- |
| **What it is** | BME280, BH1750, PMS5003 and a rain sensor on an ESP32, reporting over LoRa P2P to a gateway, then MQTT → Node-RED → InfluxDB → Grafana. It runs on an 18650 cell and a small solar panel. |
| **The one idea** | `domain/` and `application/` import no adapters, no third-party libraries, and none of `typing`, `dataclasses`, `abc`, `enum` or `asyncio` — so the same files run **unmodified on MicroPython**. `tests/test_architecture.py` walks the AST of every core module and fails CI if anyone breaks that. |
| **Sim-first** | The whole pipeline runs today with no hardware, against a **coherent virtual weather world**. Not four random generators: one world that every channel reads. |
| **Built with** | Python 3.10+ (CPython to simulate, MicroPython on target) · paho-mqtt · Mosquitto · Node-RED · InfluxDB 2 · Grafana |
| **Size** | **43 tests**, architecture fitness functions included |
| **Try it** | `python -m runner.run_sim --cycles 5 --speed 10000` — stdout, no infrastructure |

**Contents** — [Topology](#topology) · [Architecture](#architecture) ·
[The simulated world](#the-simulated-world) · [Quick start](#quick-start) ·
[Run the demo](#run-the-demo) · [Screenshots](#screenshots) · [Status](#status)

---

## Topology

Two phases over the same core. Today the MQTT adapter publishes straight to the broker;
when the radio arrives, LoRa and the gateway slot in ahead of it and **nothing above
changes**.

```mermaid
flowchart LR
    subgraph FIELD["Station · ESP32"]
        S["BME280 · BH1750<br/>PMS5003 · rain"]
        C["<b>Core</b><br/>CollectTelemetry<br/>DutyCycleScheduler"]
        S --> C
    end

    C -->|"sim phase · MQTT direct"| B
    C -.->|"hw phase · LoRa P2P 868 MHz"| GW["LoRa → MQTT gateway"]
    GW -.-> B

    subgraph PIPE["Telemetry pipeline"]
        B["Mosquitto"] --> NR["Node-RED"] --> DB[("InfluxDB 2")] --> G["Grafana"]
    end

    PWR["18650 + solar panel"] -.->|"battery telemetry"| C

    classDef core fill:#12261f,stroke:#3f9d70,color:#e9f6ef
    class C core
```

---

## Architecture

A hexagon, with the rules **enforced by tests** rather than by convention.

```mermaid
flowchart TB
    subgraph IN["inbound adapters"]
        SIM["Simulated sensors"]
        HW["Hardware sensors"]
        POW["Power system"]
        CLK["System clock"]
    end

    subgraph PORTS["inbound ports"]
        SP["SensorPort"]
        PP["PowerPort"]
        CP["ClockPort"]
    end

    subgraph CORE["application core · MicroPython-safe"]
        COL["CollectTelemetry"]
        SCH["DutyCycleScheduler"]
    end

    subgraph OUTP["outbound ports"]
        CO["CodecPort"]
        TR["TransportPort"]
    end

    subgraph OUT["transport adapters"]
        CON["Console"]
        MQ["MQTT"]
        LO["LoRa"]
    end

    SIM --> SP
    HW --> SP
    POW --> PP
    CLK --> CP
    SP --> COL
    PP --> COL
    CP --> SCH
    SCH --> COL
    COL --> CO --> TR
    TR --> CON
    TR --> MQ
    TR --> LO

    classDef core fill:#12261f,stroke:#3f9d70,color:#e9f6ef
    class CORE core
```

- `domain/` and `application/` import zero adapters and zero third-party libraries, and
  avoid `typing`, `dataclasses`, `abc`, `enum` and `asyncio` — the modules MicroPython
  either lacks or makes expensive.
- Adapters implement ports; `runner/run_sim.py` is the only composition root.
- `tests/test_architecture.py` walks the AST of every core module and **fails CI** if
  anyone breaks the hexagon. It is not a style guide, it is a build gate.

When the sensors arrive, only the adapters change. The domain and the use cases ship to
the ESP32 verbatim.

---

## The simulated world

The point of the simulator is that it is not four independent random generators. It is
one world, and every channel reads it — which is why the panels agree with each other.

```mermaid
flowchart TD
    SUN["Sun position<br/><i>time of day</i>"] --> T["Temperature<br/>diurnal curve"]
    SUN --> L["Illuminance"]
    SUN --> PV["Solar charging"]
    FRONT["Pressure front"] --> RAIN{"Rain event"}
    RAIN -->|yes| H["Humidity saturates"]
    RAIN -->|yes| LD["Illuminance collapses"]
    RAIN -->|yes| PM["Particulates scrubbed"]
    RAIN -->|yes| TD["Temperature drops"]
    PV --> BAT["Battery state<br/>18650"]

    classDef ev fill:#2b2010,stroke:#b8860b,color:#f7f0e0
    class RAIN ev
```

A storm is visible on every panel at once, because it is the same event reaching them
all — not a coincidence arranged for the screenshot.

---

## Layout

```
station/
├── domain/          model.py · ports.py        ← pure, MicroPython-safe
├── application/     collect.py · scheduler.py  ← use cases, ports only
└── adapters/
    ├── sim/         WeatherWorld + 4 sensor sims + solar power model + SimClock
    ├── hw/          skeletons + WIRING.md      ← fill in when sensors arrive
    ├── codec/       json (now) · binary (for LoRa, later)
    └── transport/   console · mqtt · lora (later)
runner/run_sim.py    composition root + demo director (scripted rain cues)
gateway/             LoRa→MQTT bridge (hw phase)
deploy/              docker-compose stack + Node-RED flow + Grafana dashboard
tests/               43 tests, architecture fitness functions included
```

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,mqtt]"
pytest                                              # 43 passed

# smoke test → stdout, no infrastructure needed
python -m runner.run_sim --cycles 5 --speed 10000
```

### Full stack

```bash
docker compose -f deploy/docker-compose.yml up -d
```

| Service | URL | Credentials |
|---|---|---|
| Node-RED | `localhost:1880` | — |
| InfluxDB | `localhost:8086` | org `sws` · bucket `weather` · token `sws-local-dev-token` |
| Grafana | `localhost:3000` | `admin` / `admin` |

One-time wiring:

1. **Node-RED** → Manage palette → install `node-red-contrib-influxdb` → import
   `deploy/nodered/flows-weather.json` → set the token on the influxdb server node →
   Deploy.
2. **Grafana** → Add data source → InfluxDB → query language **Flux**, URL
   `http://influxdb:8086`, org/token/bucket as above → *Save & test*.
3. **Grafana** → Dashboards → Import → `deploy/grafana/dashboard-sws.json` → map the
   datasource.

---

## Run the demo

A full simulated day — sunrise, a heat-coloured temperature curve, solar charging and a
scripted midday storm — streamed live in about twelve minutes:

```bash
python -m runner.run_sim --mqtt localhost --speed 120 --interval 300 \
    --rain-at 4 --rain-mmh 8 --rain-duration 90
```

`--rain-at 4` fires the storm four virtual minutes in: watch humidity saturate,
illuminance collapse and particulates get scrubbed — on every panel at once.

<details>
<summary>All simulator flags</summary>

| Flag | Default | Meaning |
|---|---|---|
| `--speed N` | 1 | time acceleration (120 = a day in 12 real minutes) |
| `--interval S` | 300 | virtual seconds between frames |
| `--cycles N` | 0 | stop after N frames (0 = forever) |
| `--mqtt HOST` | — | publish to a broker instead of stdout |
| `--fail-rate P` | 0 | probability of a simulated sensor fault per read |
| `--rain-at MIN` | — | force a rain event after MIN virtual minutes |
| `--rain-mmh X` | 6.0 | forced rain intensity |
| `--rain-duration MIN` | 90 | forced rain duration |
| `--seed N` | — | deterministic world |

</details>

---

## Screenshots

| Grafana — live dashboard | Grafana — full day |
|:---:|:---:|
| ![Grafana dashboard](docs/dashboard.png) | ![Grafana dashboard, full day](docs/dashboard_1.png) |

| Node-RED — MQTT → InfluxDB bridge | InfluxDB — Data Explorer |
|:---:|:---:|
| ![Node-RED flow](docs/node_red.png) | ![InfluxDB data explorer](docs/influxdb.png) |

---

## Status

The simulation phase is complete and runs end to end: 43 tests green, architecture
fitness functions enforcing the hexagon, and the full Docker stack provisioned.

What the hardware phase still needs:

- [ ] `station/adapters/hw/sensors.py` — drivers and pinout in
      [`WIRING.md`](station/adapters/hw/WIRING.md)
- [ ] `binary_codec.py` — struct-packed frame of 64 bytes or less. This is the LoRa
      payload budget, and JSON does not fit inside it.
- [ ] `lora_sx1276.py` transport (868 MHz EU, P2P)
- [ ] `gateway/` — SX1276 receive → decode → MQTT publish, reusing `JsonCodec` and
      `MqttTransport`
- [ ] Deep-sleep duty cycle plus PMS5003 SET-pin power gating (the fan needs 30 seconds
      to warm up)
- [ ] Battery telemetry calibration (ADC and a 100k/100k divider)

---

## License

MIT — see [LICENSE](LICENSE).
