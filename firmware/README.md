# Firmware

| Folder | Board | Use |
|---|---|---|
| [`nammanaadi_sim/`](nammanaadi_sim/nammanaadi_sim.ino) | ESP32 DevKit V1 | **BenchTwin simulation**: 8 parts, fall, SOS, wandering, vitals, `NN2` data lines. No SMS, Wi-Fi or OLED code. Ready-made bench to import: [`NammaNaadi-band.benchtwin.json`](nammanaadi_sim/NammaNaadi-band.benchtwin.json) |
| [`nammanaadi_esp32/`](nammanaadi_esp32/nammanaadi_esp32.ino) | ESP32 DevKit V1 (**recommended**) | Real band: adds MAX30102, SIM800L SMS and calls, Wi-Fi batch upload, OLED |
| [`nammanaadi/`](nammanaadi/nammanaadi.ino) | Arduino Uno R3 | Real band on a Uno (same features, SIM800L upload) |

The Arduino IDE needs each sketch inside a folder with the same name, so keep these folder names.

## What runs on the band
Only fixed safety rules and signal processing, no AI:
- **Fall detection:** free fall → impact → lying still → 30 s "are you OK" → SOS.
- **SOS button:** hold for 2 s.
- **Safe zone:** wandering alert, with the radius halved at night (IST).
- **Dead reckoning** when GPS is lost.
- **Danger thresholds:** low SpO2, abnormal resting pulse, high skin temperature.
- **SMS commands** from family: `WHERE`, `HOME`, `ZONE`, `TRACK`, `OK`.

All learning happens on the server ([`../platform/`](../platform/README.md)).

## Data out
Every reading is printed on Serial and, on a real board, uploaded:

```text
NN2,<boot>,<seq>,<pulse>,<spo2>,<skinTemp>,<steps>,<lat>,<lon>,<homeDist>,<status>;
```

- **No duplicates:** `boot` is random at power-on and `seq` counts readings, so the server stores each pair once.
- **Uploads:**
  - ESP32: Wi-Fi batches to `/api/ingest`. A reading is removed from the queue only after the server confirms it.
  - Both boards: SIM800L to `/api/update` as a fallback.
- **In BenchTwin:** the browser bridge reads these lines from the Serial monitor ([steps](../docs/00-BENCHTWIN-BUILD-GUIDE.md#61-send-benchtwin-data-to-the-nammanaadi-app)).

## Libraries
`MPU6050_light`, `TinyGPSPlus`, `OneWire`, `DallasTemperature`, `U8g2`, plus `Preferences`, `WiFi` and `HTTPClient` (ESP32) or `AltSoftSerial` and `EEPROM` (Uno). For the real MAX30102, add the SparkFun `MAX3010x` library and set `SIM_BENCH 0`.

## Settings
Edit section 2 of the sketch, or set `HW_*` values in `platform/.env` and run:

```powershell
python tools/apply_env_to_firmware.py
```

(The tool currently writes the Uno sketch; edit the ESP32 settings block by hand.)
