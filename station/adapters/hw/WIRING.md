# Hardware plan — fill-in checklist for when the sensors arrive

Target: ESP32 DevKit (MicroPython) · 18650 + TP4056 (protected) + 6 V solar panel · LoRa SX1276.

## Bus map (proposed)

| Peripheral | Bus  | Pins (ESP32)             | Notes |
|-----------|------|--------------------------|-------|
| BME280    | I2C0 | SDA=21, SCL=22, addr 0x76 | 3.3 V only |
| BH1750    | I2C0 | SDA=21, SCL=22, addr 0x23 | shares bus with BME280 |
| PMS5003   | UART2| RX=16, TX=17, SET=25, 9600 8N1 | **5 V VCC**, 3.3 V logic OK |
| Rain FC-37| ADC  | AO=34 (input-only), DO=35, VCC via GPIO 26 | power only while sampling |
| Battery   | ADC  | 33 via 100k/100k divider | 11 dB attenuation |
| SX1276    | SPI  | SCK=18, MISO=19, MOSI=23, CS=5, RST=14, DIO0=26→pick another if using 26 for rain VCC | 868 MHz (EU) |

## Duty cycle (battery budget)

1. Wake from deepsleep (RTC timer, e.g. every 5 min).
2. GPIO-power rain board + wake PMS5003 (SET high) → wait 30 s warm-up.
3. Read all sensors → build `TelemetryFrame` (same use case as the sim).
4. Encode with the **binary codec** (to be written; JSON won't fit LoRa's ~255 B budget comfortably) → SX1276 P2P send.
5. Sleep PMS5003 (SET low), cut rain VCC, `machine.deepsleep(interval)`.

## MicroPython drivers to vendor

- BME280 → `robert-hh/BME280` (`bme280_float.py`)
- BH1750 → tiny one-shot driver (~30 lines, write 0x20, read 2 bytes, /1.2)
- PMS5003 → frame parser: header `0x42 0x4D`, length 28, checksum = sum of first 30 bytes
- SX1276 → `lemariva/uPyLoRaWAN` raw-LoRa mode or `martynwheeler/u-lora`

## Porting note

`station/domain` and `station/application` are already MicroPython-safe
(no typing/dataclasses/abc/enum imports). Copy them verbatim to the board;
only the adapters and the composition root differ between desktop and ESP32.
