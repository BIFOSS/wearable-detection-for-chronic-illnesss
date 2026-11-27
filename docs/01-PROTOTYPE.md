# NammaNaadi — Prototype (what we build now)

> Hackathon build for Build4Karnataka PS2. Goal: show the **full loop working end to end**: sensors on a wrist → device → cellular → server AI → family phone. It is **not** wearable-sized and **not** a medical device.

Related: [02-FINAL-PRODUCT.md](02-FINAL-PRODUCT.md) (what we will ship) · [03-WATCH-DESIGN.md](03-WATCH-DESIGN.md) (band design) · [../README.md](00-BENCHTWIN-BUILD-GUIDE.md) (BenchTwin build steps, wiring) · [../platform/README.md](../platform/README.md) (server)

---

## 1. Prototype at a glance

| Layer | What we use | Status |
|---|---|---|
| Design + simulation | **BenchTwin** (browser 3D breadboard simulator) | Sketch passes BenchTwin's Check |
| Brain | **Arduino Uno R3** (ATmega328P, 16 MHz, 2 KB RAM, 32 KB flash) | Code written |
| Sensors | GY-87 (motion + compass + barometer), NEO-6M GPS, MAX30102 (pulse + SpO2), DS18B20 (temperature) | Parts chosen, wiring documented |
| Connectivity | **SIM800L** 2G GSM (SMS, calls, GPRS) + physical nano-SIM (Airtel / Vi / BSNL) | AT commands written |
| Feedback | 0.96" OLED, buzzer, vibration motor, SOS button | Wired in BenchTwin plan |
| Power | 18650 Li-ion + TP4056 charger; USB 5 V for the Uno | Documented |
| Server | **NammaNaadi platform**: FastAPI + SQLite + scikit-learn (Python 3.13) | **Built, 7/7 tests pass, browser-tested** |
| Family app | Responsive web app (PWA), English + ಕನ್ನಡ | **Built, tested on phone and laptop sizes** |
| Fallback cloud | ThingSpeak free tier + MATLAB script | Documented, not run |

---

## 2. Hardware list (current prototype)

| # | Part | Exact module | Job in the prototype | Interface / pins | ≈ ₹ |
|---|---|---|---|---|---|
| 1 | Microcontroller | Arduino Uno R3 (CH340 clone OK) | Reads sensors, runs fall / step / geofence logic, talks to modem | — | 450 |
| 2 | Motion, compass, pressure | **GY-87 10-DOF** = MPU-6050 (accel + gyro) + HMC5883L (compass) + BMP180 (barometer) | Fall detection, step count, heading for dead reckoning | I2C: A4 SDA, A5 SCL | 450 |
| 3 | GPS | **NEO-6M** (GY-GPS6MV2) + ceramic antenna | Location, time (IST), first fix = home | AltSoftSerial: GPS TX → D8 | 350 |
| 4 | Cellular | **SIM800L** + spring antenna | SOS SMS, guardian calls, SMS commands, GPRS upload to server | SoftwareSerial: D6 ← TXD, D7 → RXD (10 k / 20 k divider) | 300 |
| 5 | SIM card | Nano-SIM, **2G-capable** (Airtel / Vi / BSNL) — not Jio | Network access | in SIM800L slot | plan |
| 6 | Pulse + SpO2 | **MAX30102** module | Heart rate, SpO2 (real breadboard only) | I2C (shared) | 200 |
| 7 | Temperature | **DS18B20** 3-pin module with pull-up | Wrist skin temperature | 1-Wire: D3 | 80 |
| 8 | Display | 0.96" SSD1306 OLED I2C | Pulse, SpO2, temp, steps, distance from home, alerts | I2C (shared) | 200 |
| 9 | Alarm | Active buzzer 5 V | Fall countdown, SOS beep | D4 | 20 |
| 10 | Haptic | Coin vibration motor 3 V + BC547 / 2N2222 + 1N4148 + 1 kΩ | Silent alert for hearing-impaired users | D5 → 1 kΩ → base | 50 |
| 11 | Button | Momentary push button | Hold 2 s = SOS · short press = "I am OK" | D2 (internal pull-up) | 5 |
| 12 | Battery | 18650 Li-ion cell + holder | Powers SIM800L (needs 3.4–4.4 V, 2 A bursts) | direct to SIM800L VCC | 180 |
| 13 | Charger | TP4056 module **with DW01A protection** | Safe charging of the 18650 | — | 40 |
| 14 | Capacitor | 1000 µF electrolytic | Absorbs SIM800L transmit bursts | across SIM800L VCC/GND | 10 |
| 15 | Build | 830-point breadboard + jumper wires + resistors | Assembly | — | 160 |
| 16 | **BenchTwin only** | 2 × 10 kΩ potentiometers | Stand in for pulse and SpO2 (BenchTwin has no MAX30102) | A0, A1 | 0 |
| | | | | **Total** | **≈ ₹2,500** |

Prices: approximate Indian hobby-market prices, Nov 2026. Verify before buying.

---

## 3. Software list (current prototype)

### 3.1 Device firmware
File: [`firmware/nammanaadi/nammanaadi.ino`](../firmware/nammanaadi/nammanaadi.ino)

| Item | Detail |
|---|---|
| Language / tool | Arduino C++; Arduino IDE 2 or BenchTwin |
| Libraries | `MPU6050_light`, `TinyGPSPlus`, `AltSoftSerial`, `SoftwareSerial`, `OneWire`, `DallasTemperature`, `U8g2` (U8x8 text mode, no frame buffer), `Wire`, `EEPROM`; real hardware adds SparkFun `MAX3010x` |
| Build switch | `SIM_BENCH 1` = BenchTwin (knobs for pulse/SpO2) · `0` = real breadboard |
| Runs on the wrist | Fall state machine, SOS button, step detection, compass heading, dead reckoning, geofence (half radius at night), low-SpO2 / abnormal-pulse / high-skin-temp thresholds, SMS commands, 15-min upload, offline queue |
| Offline store | Uno EEPROM: 48 records ≈ 12 h, uploaded later with real GPS time |
| **No AI on the device** | Only deterministic rules; all learning is on the server |

### 3.2 Server + AI engine
Folder: [`platform/`](../platform/README.md)

| Item | Detail |
|---|---|
| Language | Python 3.13 |
| Web framework | FastAPI 0.165 + Uvicorn |
| Database | SQLite (one file) |
| AI / maths | NumPy, scikit-learn 1.9 (Isolation Forest) |
| Engine | Time-of-day personal baseline, robust z-score, EWMA, robust CUSUM, simplified NEWS2, per-person Isolation Forest, heart / breathing / infection / mobility / dementia-wandering patterns |
| Accounts | Owner / guardian / viewer roles, invite codes, PBKDF2 passwords, HttpOnly session cookies |
| Device ingest | `/api/update` — ThingSpeak-compatible, per-device key |
| Demo data | `simulate.py` — 3 synthetic Bengaluru personas, live stream, one-off events |
| Tests | `pytest` — 7 tests: engine, API, access control, deletion |
| Deploy | `Dockerfile`; run anywhere with Docker |

### 3.3 Family app
| Item | Detail |
|---|---|
| Type | Progressive Web App (installable from the browser, no app store) |
| Screens | Elder list, Overview, Trends, Map, Alerts, Family & device |
| Libraries | Chart.js 4.4.1, Leaflet 1.9.4 + OpenStreetMap |
| Alerts | Live SOS / red toast + vibration + browser notification (polls every 15 s) |
| Languages | English, ಕನ್ನಡ (needs native-speaker review) |

### 3.4 Tools and accounts
| Tool | Use |
|---|---|
| BenchTwin (free, beta) | 3D breadboard, wiring checks, code check, simulation |
| Arduino IDE 2 | Upload to the real Uno |
| Python 3.13 + venv | Run the server |
| Prepaid 2G SIM | SMS / calls / GPRS for the SIM800L |
| (Optional) ThingSpeak free account | Fallback cloud |

---

## 4. What the prototype can and cannot do

| Feature | Prototype | How |
|---|---|---|
| Fall detection → SOS SMS + calls | ✅ | MPU-6050 state machine, 30 s cancel window |
| SOS button | ✅ | Hold 2 s |
| Alzheimer's wandering alert with Google Maps link | ✅ | GPS geofence, night radius halved |
| Location without GPS | ✅ (approximate) | Steps × step length × compass heading |
| Guardian SMS commands (WHERE, HOME, ZONE, TRACK, OK) | ✅ | SIM800L text mode |
| Pulse, SpO2 | ✅ real breadboard · knobs in BenchTwin | MAX30102 |
| Skin temperature | ✅ | DS18B20 (not body temperature) |
| Cloud AI early warning + family accounts + app | ✅ | NammaNaadi platform |
| ECG, AF check, cuffless BP trend | ❌ | Final product (needs ECG + PPG chip) |
| Two-way voice on SOS | ❌ | Final product (mic + speaker) |
| 4G / Jio / VoLTE | ❌ (2G only) | Final product |
| Waterproof, wrist-sized, days of battery | ❌ | Final product |
| Clinical accuracy | ❌ not claimed | Needs a clinical study |

---

## 5. Prototype → final product mapping

| Function | Prototype part | Final-product part |
|---|---|---|
| Processor | Arduino Uno (ATmega328P) | Ultra-low-power Cortex-M4F / M33 SoC |
| Motion | MPU-6050 | Bosch BMI270 (hardware step counter, fall interrupts) |
| Compass | HMC5883L | Bosch BMM350 |
| Pressure / floor | BMP180 (not used yet) | Bosch BMP585 |
| Pulse / SpO2 | MAX30102 | MAX86176 (PPG + ECG in one chip) |
| Temperature | DS18B20 | MAX30208 (±0.1 °C) |
| Location | NEO-6M (GPS only) | Dual-band L1 + L5 GNSS with NavIC |
| Cellular | SIM800L 2G | LTE Cat-1 bis with VoLTE |
| SIM | Physical nano-SIM | Soldered eSIM (MFF2 eUICC) |
| Storage | 1 KB EEPROM | 8 MB low-power NOR flash |
| Feedback | OLED, buzzer, coin motor | Screenless: LED ring, LRA haptic, speaker (Kannada voice) |
| Power | 18650 + TP4056 + USB | 400 mAh curved Li-po + PMIC + slide-on charger |
| Cloud | NammaNaadi platform (SQLite, one server) | Same platform on managed Indian cloud (PostgreSQL / TimescaleDB) |

---

## 6. Demo checklist (event day)

1. Server running, demo data seeded (`python simulate.py seed`), app open on a phone and a laptop.
2. BenchTwin project open, simulation running, Serial monitor at 9600.
3. Real breadboard (if built) powered from the 18650; SIM registered (LED blinks every 3 s).
4. Show: live vitals → fall → SOS SMS + app SOS → wandering + map → GPS lost → AI drift alert (Lakshmi) → family invite.
5. Say the limits: synthetic history, not a medical device, 2G modem in the prototype.
