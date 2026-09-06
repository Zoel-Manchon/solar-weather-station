# ☀️ solar-weather-station

[![CI](https://github.com/Zoel-Manchon/solar-weather-station/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Zoel-Manchon/solar-weather-station/actions/workflows/ci.yml)
![ESP32](https://img.shields.io/badge/ESP32-E7352C?style=flat-square&logo=espressif&logoColor=white)
![LoRa P2P](https://img.shields.io/badge/LoRa-P2P-E8B339?style=flat-square)
![Node-RED](https://img.shields.io/badge/Node--RED-8F0000?style=flat-square&logo=nodered&logoColor=white)
![InfluxDB](https://img.shields.io/badge/InfluxDB-22ADF6?style=flat-square&logo=influxdb&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?style=flat-square&logo=grafana&logoColor=white)
![license MIT](https://img.shields.io/badge/license-MIT-2A3340?style=flat-square)

**Self-powered ESP32 weather station** — BME280 · BH1750 · PMS5003 · rain sensor,
reporting over LoRa P2P to a gateway, then **MQTT → Node-RED → InfluxDB → Grafana**.
Runs on an 18650 cell and a small solar panel.

<p align="center">
  <img src="docs/demo.gif" alt="Live Grafana dashboard: a simulated day with a scripted rain event, compressed into real minutes" width="850">
</p>

> **Sim-first.** The full pipeline runs today against a *coherent virtual weather
> world* — no hardware required. Diurnal temperature curves, sun-driven
> illuminance and solar charging, pressure fronts that trigger rain events
> which saturate humidity, kill the light and scrub particulates. Every
> channel tells the same story, because they all read the same world.
> When the sensors arrive, only the adapters change — the domain and use
> cases ship to the ESP32 **verbatim**.

## Architecture

```mermaid
flowchart LR

    subgraph STATION["Weather Station"]
        direction LR

        subgraph ADAPTERS["Input Adapters"]
            direction TB
            SIM["Simulated Sensors"]
            HW["Hardware Sensors"]
            POWER["Power System"]
            CLOCK["System Clock"]
        end

        subgraph PORTS["Inbound Ports"]
            direction TB
            SENSOR_PORT["SensorPort"]
            POWER_PORT["PowerPort"]
            CLOCK_PORT["ClockPort"]
        end

        subgraph APPLICATION["Application Core"]
            direction TB
            COLLECT["CollectTelemetry"]
            SCHEDULER["DutyCycleScheduler"]
        end

        subgraph OUTPUT["Outbound Ports"]
            direction TB
            CODEC["CodecPort"]
            TRANSPORT["TransportPort"]
        end

        SIM --> SENSOR_PORT
        HW --> SENSOR_PORT
        POWER --> POWER_PORT
        CLOCK --> CLOCK_PORT

        SENSOR_PORT --> COLLECT
        POWER_PORT --> COLLECT
        CLOCK_PORT --> SCHEDULER
        SCHEDULER --> COLLECT

        COLLECT --> CODEC
        CODEC --> TRANSPORT
    end

    subgraph TRANSPORTS["Transport Adapters"]
        direction TB
        CONSOLE["Console"]
        MQTT["MQTT"]
        LORA["LoRa"]
    end

    TRANSPORT --> CONSOLE
    TRANSPORT --> MQTT
    TRANSPORT --> LORA

    LORA --> GATEWAY["LoRa to MQTT Gateway"]

    subgraph TELEMETRY["Telemetry Pipeline"]
        direction LR
        MOSQUITTO["Mosquitto"]
        NODE_RED["Node-RED"]
        INFLUXDB["InfluxDB"]
        GRAFANA["Grafana"]
    end

    MQTT --> MOSQUITTO
    GATEWAY --> MOSQUITTO
    MOSQUITTO --> NODE_RED
    NODE_RED --> INFLUXDB
    INFLUXDB --> GRAFANA
```

The simulation phase uses the MQTT adapter directly, while the hardware phase sends telemetry over LoRa through the gateway.
The hexagon's rules are **enforced by tests**, not by convention:

- `domain/` and `application/` import zero adapters, zero third-party libs,
  and none of `typing / dataclasses / abc / enum / asyncio` — so they run
  **unmodified on MicroPython**.
- Adapters implement ports; `runner/run_sim.py` is the only composition root.
- `tests/test_architecture.py` walks the AST of every core module and fails
  CI if anyone breaks the hexagon.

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
tests/               43 tests, incl. architecture fitness functions
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,mqtt]"
pytest                                              # 43 passed

# smoke test → stdout, no infra needed
python -m runner.run_sim --cycles 5 --speed 10000
```

### Full stack

```bash
docker compose -f deploy/docker-compose.yml up -d
```

| Service  | URL              | Credentials |
|----------|------------------|-------------|
| Node-RED | `localhost:1880` | — |
| InfluxDB | `localhost:8086` | org `sws` · bucket `weather` · token `sws-local-dev-token` |
| Grafana  | `localhost:3000` | `admin` / `admin` |

One-time wiring:

1. **Node-RED** → Manage palette → install `node-red-contrib-influxdb` →
   Import `deploy/nodered/flows-weather.json` → set the token on the influxdb
   server node → Deploy.
2. **Grafana** → Add data source → InfluxDB → query language **Flux**,
   URL `http://influxdb:8086`, org/token/bucket as above → *Save & test*.
3. **Grafana** → Dashboards → Import → `deploy/grafana/dashboard-sws.json`
   → map the datasource.

### Run the demo

A full simulated day — sunrise, heat-colored temperature curve, solar
charging, and a scripted midday rain event — streamed live in ~12 minutes:

```bash
python -m runner.run_sim --mqtt localhost --speed 120 --interval 300 \
    --rain-at 4 --rain-mmh 8 --rain-duration 90
```

`--rain-at 4` fires the storm 4 virtual minutes in: watch humidity saturate,
illuminance collapse and PM get scrubbed — on every panel at once.

<details>
<summary>All simulator flags</summary>

| Flag | Default | Meaning |
|------|---------|---------|
| `--speed N` | 1 | time acceleration (120 = a day in 12 real minutes) |
| `--interval S` | 300 | virtual seconds between frames |
| `--cycles N` | 0 | stop after N frames (0 = forever) |
| `--mqtt HOST` | — | publish to broker instead of stdout |
| `--fail-rate P` | 0 | probability of a simulated sensor fault per read |
| `--rain-at MIN` | — | force a rain event after MIN virtual minutes |
| `--rain-mmh X` | 6.0 | forced rain intensity |
| `--rain-duration MIN` | 90 | forced rain duration |
| `--seed N` | — | deterministic world |

</details>

## Screenshots

| Grafana — live dashboard | Grafana — full day view |
|:---:|:---:|
| ![Grafana dashboard](docs/dashboard.png) | ![Grafana dashboard, full day](docs/dashboard_1.png) |

| Node-RED — MQTT → InfluxDB bridge | InfluxDB — Data Explorer |
|:---:|:---:|
| ![Node-RED flow](docs/node_red.png) | ![InfluxDB data explorer](docs/influxdb.png) |

## Hardware phase (checklist)

- [ ] Implement `station/adapters/hw/sensors.py` — drivers & pinout in [`WIRING.md`](station/adapters/hw/WIRING.md)
- [ ] `binary_codec.py` — struct-packed frame ≤ 64 B (LoRa payload budget; JSON won't fit)
- [ ] `lora_sx1276.py` transport (868 MHz EU, P2P)
- [ ] `gateway/` — SX1276 RX → decode → MQTT publish (reuses `JsonCodec` + `MqttTransport`)
- [ ] Deep-sleep duty cycle + PMS5003 SET-pin power gating (30 s fan warm-up)
- [ ] Battery telemetry calibration (ADC + 100k/100k divider)

## Stack

Python 3.10+ (CPython for sim, MicroPython on target) · paho-mqtt ·
Eclipse Mosquitto · Node-RED · InfluxDB 2 · Grafana · pytest · ruff ·
GitHub Actions.

## License

MIT
