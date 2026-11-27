# NammaNaadi — Software and Hardware, Complete Reference

One document for the whole system: what each part is, how the parts talk, every setting in [`platform/.env`](../platform/.env.example), and how to run, configure and fix it.

| If you want… | Read |
|---|---|
| Build the breadboard in BenchTwin | [README.md](00-BENCHTWIN-BUILD-GUIDE.md) |
| Current prototype parts | [01-PROTOTYPE.md](01-PROTOTYPE.md) |
| Final product and chips | [02-FINAL-PRODUCT.md](02-FINAL-PRODUCT.md) |
| Band design | [03-WATCH-DESIGN.md](03-WATCH-DESIGN.md) |
| eSIM vs SIM | [04-SIM-ESIM.md](04-SIM-ESIM.md) |
| Every formula | [05-FORMULAS-AND-STATISTICS.md](05-FORMULAS-AND-STATISTICS.md) |
| Database sharding | [06-DATA-AND-SHARDING.md](06-DATA-AND-SHARDING.md) |
| Models and training | [07-MODELS-AND-TRAINING.md](07-MODELS-AND-TRAINING.md) |

---

## 1. What NammaNaadi is

A screenless wrist band for elderly people in Karnataka, plus a server and a family app.

- **The band** reads pulse, blood oxygen (SpO2), skin temperature, movement and location. On its own, with no internet, it detects falls, an SOS press, wandering outside a safe zone (Alzheimer's / dementia) and dangerous readings, and SMSes and calls the family.
- **The server** receives a reading every 15 minutes. It learns each person's normal pattern, then uses statistics and an AI model to find slow changes that come before heart, lung and infection emergencies.
- **The family app** works on phone and laptop in 8 languages. Each son, daughter, carer or doctor has their own login.

The band never runs AI. It only runs fixed safety rules; all learning happens on the server.

---

## 2. System map

```text
┌──────────────────────────── WRIST BAND (hardware) ─────────────────────────────┐
│ sensors: pulse/SpO2 · skin temp · motion + compass + pressure · GPS             │
│ firmware rules: fall · SOS button · safe zone · dead reckoning · thresholds     │
│ outputs: buzzer · vibration · display (prototype) / LEDs + voice (final)        │
└───────┬───────────────────────────────────────────────┬─────────────────────────┘
        │ SMS + phone call (instant, no server needed)  │ HTTP upload every 15 min
        ▼                                               ▼  (SIM800L 2G now, 4G later)
  family phones                     ┌──────────── SERVER (software) ────────────────┐
  (any phone)                       │ /api/update ─► readings on the elder's shard  │
                                    │   ─► AI engine: baseline · drift · NEWS2 ·    │
                                    │      Isolation Forest · pathways · dementia   │
                                    │   ─► alerts (+ optional SMS / WhatsApp)       │
                                    │ accounts · roles · invites · family app (PWA) │
                                    └────────────────────┬──────────────────────────┘
                                                         ▼
                                     family app on phone / laptop, 8 languages
```

---

## 3. Hardware

### 3.1 Prototype (current, Arduino Uno on a breadboard, ≈ ₹2,500)

| Part | Job | Connection |
|---|---|---|
| Arduino Uno R3 | Runs the firmware | USB 5 V |
| GY-87 10-DOF (MPU-6050 + HMC5883L + BMP180) | Fall detection, steps, compass heading | I2C: A4 SDA, A5 SCL |
| NEO-6M GPS | Location and IST time | GPS TX to D8 (AltSoftSerial) |
| SIM800L GSM + 2G SIM | SMS, calls, uploads | D6 ← TXD, D7 → RXD via 10 k / 20 k divider |
| MAX30102 (real build) / 2 knobs (BenchTwin) | Pulse and SpO2 | I2C / A0, A1 |
| DS18B20 | Skin temperature | 1-Wire: D3 |
| 0.96" SSD1306 OLED | Readings on the band | I2C |
| Active buzzer, coin vibration motor | Alarm for fall countdown and SOS | D4, D5 (NPN + 1 k) |
| Push button | Hold 2 s = SOS, tap = "I am OK" | D2 to GND |
| 18650 cell + TP4056 (with protection) + 1000 µF | Power for SIM800L | SIM800L VCC (3.4–4.4 V; never 5 V) |

**Pin map**

| Pin | Use | Pin | Use |
|---|---|---|---|
| D2 | SOS button | A0 | Pulse knob (BenchTwin) |
| D3 | DS18B20 | A1 | SpO2 knob (BenchTwin) |
| D4 | Buzzer | A2 | Battery voltage (real build) |
| D5 | Vibration motor | A4 | I2C SDA |
| D6 | SIM800L TXD in | A5 | I2C SCL |
| D7 | SIM800L RXD out | D13 | Status LED |
| D8 | GPS TX in | D9 | AltSoftSerial TX (unused) |

Wiring steps: [README.md §5](00-BENCHTWIN-BUILD-GUIDE.md#5-build-it-in-benchtwin-step-by-step).

### 3.2 Firmware

File: [`firmware/nammanaadi/nammanaadi.ino`](../firmware/nammanaadi/nammanaadi.ino). Passes BenchTwin's Check.

| Item | Detail |
|---|---|
| Libraries | `MPU6050_light`, `TinyGPSPlus`, `AltSoftSerial`, `SoftwareSerial`, `OneWire`, `DallasTemperature`, `U8g2`, `Wire`, `EEPROM`; real build adds SparkFun `MAX3010x` |
| Motion loop | 50 Hz: steps, compass heading, fall state machine |
| Housekeeping | 1 Hz: temperature, position + safe zone, safety thresholds, display, serial log |
| Upload | Every `UPLOAD_MIN` minutes: HTTP GET to `CLOUD_URL` with fields 1–8 |
| Offline queue | 48 readings (≈ 12 h) in EEPROM; sent later with their GPS time |
| Live tracking | Location SMS every 2 min after SOS, fall or leaving the safe zone |
| Bridge line | `NNDATA,seq,pulse,spo2,temp,steps,lat,lon,dist,status;` every `BRIDGE_SECONDS` and at once on events; the BenchTwin bridge uploads it ([README §6.1](00-BENCHTWIN-BUILD-GUIDE.md#61-send-benchtwin-data-to-the-nammanaadi-app)) |

**SMS commands** (only from guardian numbers): `PAIR <pin>`, `G2 <number>`, `WHERE`, `STATUS`, `HOME`, `ZONE <m>`, `TRACK ON`, `TRACK OFF`, `OK`, `K <value>`.

**Upload fields** (same format as ThingSpeak):

| Field | Value |
|---|---|
| 1 | Pulse (bpm) |
| 2 | SpO2 (%) |
| 3 | Skin temperature (°C) |
| 4 | Steps since last upload |
| 5, 6 | Latitude, longitude |
| 7 | Distance from home (m) |
| 8 | Status: 0 ok, 1 outside safe zone, 2 fall, 3 SOS, 4 low SpO2, 5 abnormal pulse, 6 high skin temp; +10 = position estimated without GPS |

### 3.2b ESP32 build (recommended prototype)

File: [`firmware/nammanaadi_esp32/nammanaadi_esp32.ino`](../firmware/nammanaadi_esp32/nammanaadi_esp32.ino). Compiles and runs in BenchTwin (ESP32 DevKit V1).

| | Uno | ESP32 |
|---|---|---|
| CPU / RAM | 16 MHz / 2 KB | 240 MHz / 520 KB |
| Serial ports | 1 (+ software serial) | 3 hardware (GPS on Serial2, modem on Serial1) |
| Offline queue | 48 readings (EEPROM), oldest overwritten | 2,000 readings, removed only after the server confirms |
| Upload | SIM800L, one reading per request | Wi-Fi batches of 100 (`/api/ingest`), SIM800L fallback, backoff 5 s to 5 min |
| Duplicate safety | boot id + seq | boot id + seq (same reading on every path) |

ESP32 pins: SDA 21, SCL 22, button 4, DS18B20 15, buzzer 25, vibration 33, LED 2, GPS RX 16 / TX 17, SIM800L RX 26 / TX 27, pulse knob 34, SpO2 knob 35, battery 36.

### 3.3 Final band (target)

| Area | Choice |
|---|---|
| Form | Screenless puck 44 × 32 × 12.5 mm on a soft strap; SOS button, 6-LED ring, speaker + mic for Kannada voice, LRA haptics, slide-on charger ([03](03-WATCH-DESIGN.md)) |
| Processor | Ambiq Apollo4 Blue Plus or Nordic nRF54L15 |
| Network | LTE Cat-1 bis with VoLTE; soldered MFF2 eSIM, GSMA SGP.32, two operator profiles ([04](04-SIM-ESIM.md)) |
| Location | Dual-band L1 + L5 GNSS with NavIC; dead reckoning between fixes |
| Sensors | MAX86176 (PPG + ECG), BMI270, BMM350, BMP585, MAX30208 |
| Power | nPM1300 PMIC, 400 mAh cell, ≈ 3.5 days (estimate) |
| Firmware | Zephyr RTOS, MCUboot, signed over-the-air updates, TLS 1.3 |

Models and costs: Lite ≈ ₹4,999, Care ≈ ₹6,999 (estimates, [02](02-FINAL-PRODUCT.md)).

---

## 4. Software

### 4.1 Parts

| Path | What it is |
|---|---|
| `platform/app/main.py` | Web API, device upload, background workers, serves the app |
| `platform/app/engine.py` | AI engine: quality gate, baseline, drift, NEWS2, pathways, dementia, alerts |
| `platform/app/features.py` | Person-normalised features shared by engine, models and training |
| `platform/app/models.py` | Built-in Isolation Forest (population + personal fine-tune) or any external model API |
| `platform/app/explain.py` | Family message: template, or Claude when enabled |
| `platform/app/db.py` | Sharded SQLite storage: `global.db` + `shard_XX.db` |
| `platform/app/auth.py` | Passwords, sessions, roles |
| `platform/app/notify.py` | Alert delivery hook (SMS / WhatsApp webhook) |
| `platform/app/static/` | Family app: `index.html`, `app.js`, `i18n.js` (8 languages), `style.css`, service worker |
| `platform/run.py` | Starts the server with `.env` settings |
| `platform/simulate.py` | Demo personas, live stream, one-off events |
| `platform/train.py` | Train population model, export dataset, replay evaluation, shard stats |
| `platform/tests/` | 13 automated tests |
| `tools/apply_env_to_firmware.py` | Copies `HW_` settings from `.env` into the firmware |
| `platform/app/static/bridge.js` | BenchTwin bridge: reads `NNDATA` lines from the BenchTwin Serial monitor and uploads them |
| `platform/app/static/bridge-relay.html` | Relay window used when the browser blocks direct uploads from benchtwin.com |

### 4.2 What happens to one reading

1. The band calls `GET /api/update?api_key=<device key>&field1=…&field8=…`.
2. The server finds the elder by device key and writes the reading plus an hourly rollup on that elder's shard. It replies at once.
3. A background worker runs the engine for that elder:
   - quality gate, then device events (fall, SOS, wandering);
   - NEWS2 on pulse and SpO2;
   - personal baseline by time of day, z-scores, EWMA and CUSUM;
   - the AI model's share of unusual readings;
   - pathway and dementia findings.
4. The worker stores the result and creates alerts (no duplicates).
5. Family phones poll every 15 s, show a red toast and a notification for SOS / red, and refresh the dashboard.

Formulas: [05](05-FORMULAS-AND-STATISTICS.md). Models: [07](07-MODELS-AND-TRAINING.md). Database: [06](06-DATA-AND-SHARDING.md).

### 4.3 Family app

| Feature | Detail |
|---|---|
| Accounts | Each person registers with email + password; My account page; lockout after 5 wrong passwords in 15 min |
| Roles | Owner (everything), guardian (alerts, settings, invites viewers), viewer (read only, e.g. doctor, ASHA worker) |
| Screens | Elder list · Overview (vitals, AI panel, wandering panel, pulse chart) · Trends · Map · Alerts (seen + useful / false alarm) · Family & device |
| Languages | English, ಕನ್ನಡ, हिन्दी, தமிழ், తెలుగు, മലയാളം, मराठी, اردو (right-to-left); saved per person |
| Look | Violet / lavender palette, white cards, square corners, works on phone (bottom tab bar) and laptop |
| Install | "Add to Home screen" (PWA); needs HTTPS on a public server |

### 4.4 Main API

| Method + path | Use |
|---|---|
| `POST /api/auth/register`, `/login`, `/logout`, `/logout-all` | Accounts |
| `GET/PATCH /api/me`, `POST /api/me/password` | My account |
| `GET/POST /api/elders` | List / add elders |
| `GET/PATCH/DELETE /api/elders/{id}` | One elder (delete = erase all data) |
| `GET /api/elders/{id}/readings?hours=&raw=` | Time series (hourly rollups beyond 72 h) |
| `GET /api/elders/{id}/alerts` | Alert list |
| `POST /api/elders/{id}/alerts/{aid}/ack` · `/feedback` | Mark seen · useful / false alarm |
| `POST /api/elders/{id}/invites`, `POST /api/invites/accept` | Family invites |
| `POST /api/elders/{id}/device/rotate-key` | New device key |
| `GET /api/feed` | New SOS / red alerts for this person |
| `GET/POST /api/update` | Band upload (device key) |
| `POST /api/ingest` | Batch upload (ESP32 Wi-Fi, bridge): `X-Device-Key`, `boot`, up to 500 readings with `seq`; replies `accepted`, `duplicates`, `rejected`, `acked_through`; 429 = retry later |
| `GET /api/elders/{id}/link` | Device link health: readings, completeness, missing sequence numbers, duplicates ignored, bad values |
| `GET /api/health` | Health check |

---

## 5. Settings (`platform/.env`)

Copy [`platform/.env.example`](../platform/.env.example) to `platform/.env`. The real `.env` holds secrets and is never committed. Real environment variables override the file.

### 5.1 Software settings (read by the server)

| Variable | Default | What it does | Change it when |
|---|---|---|---|
| `NN_HOST` | `127.0.0.1` | Address the server listens on | `0.0.0.0` so a band or phone on your network can reach it |
| `NN_PORT` | `8000` | Port | Port already in use |
| `NN_RELOAD` | `0` | Auto-restart on code change | `1` while developing |
| `NN_SECURE_COOKIE` | `0` | Cookies only over HTTPS | `1` on any public server |
| `NN_ENGINE_PERIOD` | `300` | Seconds between full engine runs | Lower for demos, higher to save CPU |
| `NN_DATA_DIR` | `platform/data` | Folder for `global.db` and shards | Put data on a backed-up disk |
| `NN_SHARDS` | `4` | Shards for new elders | More elders, more CPU cores |
| `NN_MODEL` | `builtin` | `builtin` or `http` | Plugging in your own model |
| `NN_MODEL_URL` | empty | External model endpoint | With `NN_MODEL=http` |
| `NN_MODEL_KEY` | empty | Bearer key for the external model | With `NN_MODEL=http` |
| `NN_MODEL_TIMEOUT` | `3` | Seconds before the built-in model answers | Slow external model |
| `NN_MODEL_DIR` | `platform/models` | Where `population.joblib` lives | Shared model storage |
| `NN_EXPORT_SALT` | `change-me` | Salt for de-identified exports | **Always** before exporting |
| `NN_LLM` | `off` | `openrouter` = AI review + family messages through OpenRouter (no extra package); `gemini` = the same through Google Gemini (`pip install -r requirements-gemini.txt`); `claude` = Claude family messages (`requirements-claude.txt`) | You have a Gemini or Anthropic key |
| `OPENROUTER_API_KEY` | empty | OpenRouter key (billed per request). Only in `platform/.env` | With `NN_LLM=openrouter` |
| `OPENROUTER_MODEL` | `anthropic/claude-haiku-5.5` | Any OpenRouter model with structured outputs | Another model |
| `NN_LLM_FALLBACK` | empty | Backup provider (`gemini` or `openrouter`) used when the main one fails | Keep the AI review up during quota or network trouble |
| `NN_LLM_REVIEW` | `1` | `0` = messages only, no second-opinion review | Cost |
| `GEMINI_API_KEY` | empty | Gemini key from Google AI Studio (billed). Only in `platform/.env` | With `NN_LLM=gemini` |
| `NN_GEMINI_MODEL` | `gemini-3.8-flash` | Gemini model | Rarely |
| `NN_GEMINI_THINKING` | `low` | `minimal` / `low` / `medium` / `high` | Deeper reviews |
| `NN_GEMINI_REVIEW` | `1` | `0` = messages only, no second opinion | Cost |
| `NN_GEMINI_MIN_CONFIDENCE` | `0.7` | Confidence needed before Gemini can raise green to watch | Fewer or more AI-raised alerts |
| `NN_GEMINI_MIN_INTERVAL_S` / `NN_GEMINI_REFRESH_S` | `1800` / `21600` | Fewest seconds between reviews / re-review when nothing changed | Cost |
| `NN_GEMINI_TIMEOUT_S` | `30` | Request timeout | Slow network |
| `NN_GEMINI_VERTEX`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` | `0`, empty, `us-central1` | Use Vertex AI (needed for fine-tuning) | Fine-tuning |
| `NN_GEMINI_TUNED_MODEL` | empty | Tuned model from `train.py gemini-tune` | After tuning |
| `NN_GEMINI_TUNE_BASE` | `gemini-2.5-flash` | Base model to tune | Check Google's tunable list |
| `NN_LLM_MODEL` | `claude-opus-5-5` | Claude model | Rarely |
| `ANTHROPIC_API_KEY` | empty | Anthropic credential (billed) | With `NN_LLM=claude` |
| `NN_SMS_WEBHOOK` | empty | Your SMS / WhatsApp gateway adapter URL | Server-side SMS for cloud alerts |
| `NN_BRIDGE_ORIGINS` | `https://benchtwin.com` | Sites allowed to send readings to `/api/update` from a browser (no cookies) | Another simulator site |
| `NN_ENV_FILE` | `platform/.env` | Which settings file to read; `none` skips it | Several setups on one machine; tests |

### 5.2 Hardware settings (written into the firmware)

The server ignores these. Run the tool, then compile again:

```powershell
python tools/apply_env_to_firmware.py --check
```

```powershell
python tools/apply_env_to_firmware.py
```

| Variable | Firmware `#define` | Default | Meaning |
|---|---|---|---|
| `HW_SIM_BENCH` | `SIM_BENCH` | `1` | 1 = BenchTwin (knobs for pulse/SpO2), 0 = real MAX30102 |
| `HW_UPLOAD_MIN` | `UPLOAD_MIN` | `15` | Minutes between uploads (1 for a demo) |
| `HW_BRIDGE_SECONDS` | `BRIDGE_SECONDS` | `10` | Seconds between `NNDATA` Serial lines for the BenchTwin bridge (0 = off) |
| `HW_DEVICE_NAME` | `DEVICE_NAME` | `Appa` | Name used in SMS to family |
| `HW_PAIR_PIN` | `PAIR_PIN` | `4321` | PIN a guardian texts once: `PAIR 4321` |
| `HW_RADIUS_M` | `DEFAULT_RADIUS_M` | `200` | Safe-zone radius, metres (half at night) |
| `HW_APN` | `APN` | `airtelgprs.com` | Mobile data APN (BSNL `bsnlnet`, Vi `www`) |
| `HW_CLOUD_URL` | `CLOUD_URL` | ThingSpeak | `http://<server>:8000/api/update` for the NammaNaadi server |
| `HW_DEVICE_KEY` | `TS_WRITE_KEY` | placeholder | Device key from the app (Family & device) |
| `HW_STEP_K` | `STEP_K` | `0.35` | Step-length constant for dead reckoning |
| `HW_MAG_DECL_DEG` | `MAG_DECL_DEG` | `-1.5` | Compass declination for Bengaluru |
| `HW_FEVER_SKIN_C` | `FEVER_SKIN_C` | `37.5` | Skin temperature that triggers "check for fever" |

Pins are wiring, so they stay in the sketch; the `.env` lists them as a reminder.

---

## 6. Run it

**First time**

```powershell
cd platform
```

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

```powershell
Copy-Item .env.example .env
```

**Demo data, model, server**

```powershell
.venv\Scripts\python simulate.py seed
```

```powershell
.venv\Scripts\python train.py population
```

```powershell
.venv\Scripts\python run.py
```

Open http://localhost:8000 and log in with `demo@example.com` / `demo-pass-2026` (local demo only).

**Live demo events** (second terminal, server running)

```powershell
.venv\Scripts\python simulate.py event fall --elder Ramesh
```

```powershell
.venv\Scripts\python simulate.py live
```

**Checks**

```powershell
.venv\Scripts\python -m pytest -q tests
```

```powershell
.venv\Scripts\python train.py evaluate
```

**Connect a real band to your server**
1. Set `NN_HOST=0.0.0.0` in `.env`, start the server, and find your computer's address on the network (for example `192.168.1.20`). For a band on mobile data, the server must be on a public address.
2. In the app, add the elder, then copy the device key from **Family & device**.
3. In `.env`, set `HW_CLOUD_URL=http://<address>:8000/api/update` and `HW_DEVICE_KEY=<key>`.
4. Run `python tools/apply_env_to_firmware.py`, set `HW_SIM_BENCH=0` for the real sensor, compile and upload in the Arduino IDE.

**Public server:** Docker image in [`platform/Dockerfile`](../platform/Dockerfile). Put HTTPS in front, set `NN_SECURE_COOKIE=1`, and keep only `/api/update` reachable over plain HTTP for the SIM800L.

---

## 7. Security and privacy

| Area | What is in place |
|---|---|
| Passwords | PBKDF2-SHA256, 200,000 rounds, per-user salt |
| Sessions | Random tokens in HttpOnly cookies; sign out on all devices; password change signs out other devices |
| Login abuse | 5 failed attempts per email or IP in 15 min, then blocked |
| Access | Every elder route checks the person's role; strangers get "not found" |
| Devices | Per-device secret key; can be rotated from the app |
| Data | Shards hold no names or phone numbers; delete removes everything; exports and external models get only de-identified features |
| Secrets | Only in `platform/.env` (ignored by git) |
| Not yet | HTTPS for the band (needs the 4G module), audit log, consent flow, DPDP review, encryption at rest |

---

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| App looks old after an update | Hard refresh (Ctrl + Shift + R) |
| `Wrong email or password` on the demo | Use `demo@example.com` / `demo-pass-2026`. If it still fails, stop the server, delete `platform/data`, run `simulate.py seed` |
| `Too many failed attempts` | Wait 15 minutes |
| Band uploads get `0` / 401 | Device key in the firmware does not match the app; rotate and re-flash |
| SIM800L keeps restarting | Power it from the 18650 with short wires and the 1000 µF capacitor; never from the Uno 5 V |
| SIM800L has no network | Use an Airtel, Vi or BSNL 2G SIM; Jio has no 2G |
| No GPS fix | Go outdoors; first fix takes 1–5 minutes |
| Elder stuck on "No data" | No upload for 2 h or coverage under 40 %: check battery, strap, network |
| AI panel says "Learning" | Needs about 2 days of readings before personal analytics start; safety alerts already work |
| Server ignores `.env` | File must be `platform/.env`; real environment variables override it |
| Firmware tool says `#define … not found` | The sketch's section 2 was edited by hand; restore the `#define` line |
