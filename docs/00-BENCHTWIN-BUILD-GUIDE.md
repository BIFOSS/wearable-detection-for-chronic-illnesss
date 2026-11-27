# NammaNaadi — Budget Early-Warning Wearable for Karnataka's Elderly

> *Naadi* (ನಾಡಿ) = pulse · *Namma* = our
> Build4Karnataka · **PS2 Wearable-Based Early Warning System** · Partner: Nitte Pharma Innovation Centre

A phone-free wrist device. It:

- detects **falls** and sends an SOS (SMS + phone call) to family;
- protects **people with Alzheimer's / dementia** who wander: it SMSes a Google Maps link to the son or daughter the moment the person leaves home, then shares live location every 2 minutes;
- keeps estimating location **with no GPS** using step-and-compass dead reckoning, the way a train tracks itself in a tunnel;
- streams pulse, SpO2, temperature, steps and location to the **cloud**, where a personal-baseline engine finds the slow drift that comes before heart, lung and infection emergencies.

Prototype: **ESP32 (recommended) or Arduino Uno on a breadboard**, designed and simulated in **[BenchTwin](https://benchtwin.com)**. Prototype parts: **about ₹2,500**.

Project overview and folder map: [../README.md](../README.md). This guide covers the idea, MVP flow, budget, and how to build and test the band in BenchTwin.

---

## Contents

1. [The idea in 60 seconds](#1-the-idea-in-60-seconds)
2. [Research structure (Deep-Research method)](#2-research-structure-deep-research-method)
3. [MVP flow](#3-mvp-flow)
4. [Budget bill of materials](#4-budget-bill-of-materials)
5. [Build it in BenchTwin, step by step](#5-build-it-in-benchtwin-step-by-step)
6. [Test it in BenchTwin](#6-test-it-in-benchtwin)
7. [Move to a real breadboard](#7-move-to-a-real-breadboard)
8. [Cloud: NammaNaadi platform or ThingSpeak](#8-cloud-nammanaadi-platform-or-thingspeak)
9. [Guardian SMS commands](#9-guardian-sms-commands)
10. [Judge demo script (3 minutes)](#10-judge-demo-script-3-minutes)
11. [Why it is innovative](#11-why-it-is-innovative)
12. [Limits (say these out loud)](#12-limits-say-these-out-loud)

---

## 1. The idea in 60 seconds

**Problem (PS2):** elderly people with chronic illness show small changes in heart rate, activity, sleep and vital signs before a serious event. Families in Bengaluru often work long hours away from aged parents. Two dangers are sudden: **falls** and, for people with dementia, **wandering and getting lost**.

**Answer:** one cheap device with two brains:

| Where | What it does | Why there |
|---|---|---|
| **On the wrist (Arduino)** | Fall detection, SOS button, safe-zone (geofence) check, dead reckoning, danger thresholds (SpO2 < 90 %, abnormal resting pulse) | Must work **instantly and with no internet**. Deterministic rules only, **no edge AI** |
| **In the cloud** | Personal baseline, drift detection (robust z-score, EWMA, CUSUM), early-warning score, dementia behaviour trends, dashboard | Learning needs history and compute; the Uno has 2 KB RAM |

**Who it serves:** elderly people in Karnataka. Bengaluru first: dense apartments, Metro underground stations, families on basic phones. Everything works over **plain SMS**, so a guardian with a ₹1,500 feature phone gets the same alerts as one with a smartphone.

---

## 2. Research structure (Deep-Research method)

This project uses the structure from [Weizhena/Deep-Research-skills](https://github.com/Weizhena/Deep-Research-skills): **outline (items + fields) → deep research per item → report**.

**Topic:** wearable early warning for elderly people with chronic illness in Karnataka.

**Fields studied for every item:** critical endpoint · wearable signal · MVP detection (wrist) · cloud detection · alert · evidence · `[uncertain]` gaps.

**Items, with results.** These are the 9 pathways from chronic illness to emergency that NammaNaadi watches:

| # | Item (pathway) | Critical endpoint | Signal (MVP) | Wrist rule (instant) | Cloud logic (trend) | Evidence / note |
|---|---|---|---|---|---|---|
| 1 | **Falls / frailty** | Hip fracture, head injury, "long lie" | Accelerometer, gyro | Free-fall → impact → lying still → 30 s cancel → SOS | Weekly step and cadence decline | Fall is the top injury cause in the elderly |
| 2 | **Alzheimer's / dementia wandering** | Lost person, road accident, exposure | GPS + dead reckoning | Leaves safe zone (half radius at night) → SMS with map | Night exits, daily max distance from home, activity at odd hours (sundowning) | Wandering is common in dementia `[uncertain: Indian prevalence]` |
| 3 | **Heart failure** worsening | Acute HF admission | Pulse, SpO2, steps | — | Resting pulse ↑ + SpO2 ↓ + activity ↓ for days (CUSUM) | Multi-signal drift precedes decompensation (design doc §3) |
| 4 | **COPD / asthma** flare-up | Respiratory failure | SpO2, pulse | SpO2 < 90 % for 2 min | SpO2 baseline shift > 48 h | Wrist SpO2 used in COPD telemonitoring (Jafleh 2024) |
| 5 | **Infection / sepsis** (pneumonia, UTI) | Septic shock | Skin temperature, pulse | High skin temperature | Temperature z-score ↑ with pulse ↑ | Simplified NEWS2 (early-warning score) in cloud |
| 6 | **Hypertension** | Stroke, heart attack | (v2: ECG + PPG timing) | — | v2: cuffless BP trend | Production module, not in the MVP |
| 7 | **Atrial fibrillation** | Stroke | Pulse irregularity (v2) | — | v2: irregular pulse, then ECG confirm | Apple Watch AF alerts 84 % concordant (Jafleh 2024) |
| 8 | **Sleep apnoea** | High BP, AF, stroke | Night SpO2 | — | Oxygen desaturation index | Needs real MAX30102 data |
| 9 | **Diabetes complications** | Silent heart attack, foot infection | Pulse, temperature | — | Infection signature; risk modifier | No glucose claim without a glucometer |

**Report verdict:** the MVP covers items 1–5 end to end (wrist + cloud). Items 6–9 need the real optical sensor or the v2 ECG and are shown as roadmap. Full sources: [`00-RESEARCH-DESIGN.md` §11](00-RESEARCH-DESIGN.md).

---

## 3. MVP flow

### 3.1 System flow

```text
 ┌──────────────── WRIST (Arduino Uno) ────────────────┐
 │ GY-87 (accel+gyro+compass) ─► steps, heading, FALL  │
 │ NEO-6M GPS ─────────────────► position              │
 │   no GPS? ─► dead reckoning (steps × heading)       │
 │ Pulse/SpO2 (MAX30102; knobs in BenchTwin)           │
 │ DS18B20 ─► skin temperature                         │
 │ SOS button · buzzer · vibration · OLED              │
 └──────────────┬──────────────────────┬───────────────┘
                │ SMS / call (instant) │ GPRS every 15 min
                ▼                      ▼
     Son / daughter / carer    NammaNaadi platform (server)
     (any phone, Google        ├─ AI engine after every upload:
      Maps link)               │   time-of-day personal baseline,
                               │   z-score, EWMA/CUSUM, NEWS2,
                               │   Isolation Forest, dementia trends
                               ├─ accounts for every guardian
                               └─ app on phone + laptop: live SOS,
                                  trends, map, explained alerts
     No network? Readings wait in EEPROM (48 records ≈ 12 h) and upload later with their real time.
```

### 3.2 Alert flows

| Event | Flow |
|---|---|
| **Fall** | free fall < 0.5 g → impact > 2.5 g (or > 3 g slip) → 1.5 s → lying still and tilted > 45° for 5 s → **30 s buzzer + vibration** ("press if OK") → no press → **SMS both guardians with map link** → **call guardian 1, then guardian 2** (25 s each) → live location every 2 min |
| **SOS button** | Hold 2 s → same as fall, immediately |
| **Wandering** | Distance from home > radius for 3 s in a row (radius halved 10 pm–6 am IST) → SMS "left the safe zone" + map → live location every 2 min → back inside 80 % of radius for 10 s → "back home" SMS |
| **GPS lost** (Metro, basement, building) | Last GPS fix + steps × step length × compass heading → SMS says "Estimated (no GPS) ±N m" |
| **Low oxygen / abnormal pulse** | SpO2 < 90 % for 2 min, or resting pulse > 120 or < 45 bpm for 2 min → SMS (once per 30 min) |
| **Slow drift** (cloud) | e.g. resting pulse rising and steps falling over 3 days → email/SMS: "sustained change, consider a doctor visit" |

---

## 4. Budget bill of materials

Prices are approximate Indian hobby-market prices (₹, Nov 2026). Verify before buying.

| # | Part | Job | ₹ | In BenchTwin? |
|---|---|---|---|---|
| 1 | Arduino Uno R3 (CH340 clone) | Brain | 450 | ✅ simulated |
| 2 | **GY-87 10-DOF** (MPU-6050 + HMC5883L + BMP180) | Fall, steps, compass heading | 450 | ✅ simulated |
| 3 | **NEO-6M GPS** (GY-GPS6MV2) + antenna | Location | 350 | ✅ simulated |
| 4 | **SIM800L** GSM + antenna | SMS, calls, GPRS upload | 300 | ✅ simulated |
| 5 | **MAX30102** | Pulse + SpO2 | 200 | ❌ not in catalog: two knobs stand in |
| 6 | DS18B20 module (3-pin, with pull-up) | Skin temperature | 80 | ✅ simulated |
| 7 | 0.96" SSD1306 OLED I2C | Big-text display | 200 | ✅ simulated |
| 8 | Active buzzer 5 V + coin vibration motor | Alarm for low-hearing users | 60 | ✅ simulated |
| 9 | BC547/2N2222 + 1N4148 + 1 k, 10 k, 20 k resistors | Motor driver, level divider | 20 | ✅ |
| 10 | Push button | SOS / "I am OK" | 5 | ✅ |
| 11 | 18650 cell + holder + TP4056 (with protection) | Power for SIM800L, charging | 220 | ✅ |
| 12 | 1000 µF electrolytic capacitor | SIM800L 2 A bursts | 10 | ✅ |
| 13 | 830-point breadboard + jumpers | Build | 150 | ✅ |
| 14 | 2 × 10 k potentiometers | **BenchTwin only:** fake pulse and SpO2 | 0 | ✅ |
| | **Total (real prototype)** | | **≈ ₹2,500** | |

**Cheapest choices made on purpose:**
- **SIM800L (₹300)** instead of a 4G module (₹1,500+). It works on **Airtel, Vi and BSNL 2G**. ⚠️ Jio is 4G-only and **will not work**. Production uses a 4G Cat-1 module with VoLTE (see design doc).
- **GY-87** gives accelerometer, gyro, compass and barometer on one ₹450 board.
- **EEPROM inside the Uno** is the offline store: ₹0 instead of an SD card or FRAM.
- **ThingSpeak free tier** is the cloud: ₹0, no server to run.
- **SMS commands** replace an app: works with the guardian's feature phone.
- **Physical SIM** for the prototype. Production uses a soldered **eSIM**: waterproof, nothing to lose, remote switch between operators (design doc §6).

**Production target (estimates; get supplier quotes):** Lite model ≈ ₹2,800–3,300 hardware cost at 10k units (retail ≈ ₹4,999); Care model with ECG ≈ ₹3,800–4,500 (retail ≈ ₹6,999); service plan ₹99–149/month. Details: [`docs/02-FINAL-PRODUCT.md`](02-FINAL-PRODUCT.md).

---

## 5. Build it in BenchTwin, step by step

### Step 0. Open the bench
1. Go to **https://benchtwin.com** → **Start building** → **Experienced**.
2. Start a new project and name it `NammaNaadi`. Log in if you want it saved to your account.

### Step 1. Add the parts
Use the **Parts** search box (left). Search the text in the middle column and click the exact card.

| Search | Pick this card | Qty |
|---|---|---|
| `Arduino Uno` | **Arduino Uno R3** | 1 |
| `breadboard` | any **830-point breadboard** | 1 |
| `GY-87` | **GY-87 10DOF IMU module** | 1 |
| `NEO-6M` | **NEO-6M GPS module (GY-GPS6MV2)** | 1 |
| `SIM800L` | **SIM800L GSM GPRS module** | 1 |
| `DS18B20` | **DS18B20 temperature sensor module (3-pin breakout)** | 1 |
| `SSD1306` | **0.96 inch SSD1306 OLED I2C module** | 1 |
| `buzzer` | **Active buzzer module 5 V** | 1 |
| `vibration` | **Vibration motor coin 10x2.7 mm 3 V** | 1 |
| `2N2222` or `BC547` | NPN transistor | 1 |
| `1N4148` | diode | 1 |
| `push button` | any momentary push button | 1 |
| `potentiometer` | **10 kΩ potentiometer** | 2 |
| `resistor` | 1 kΩ ×1, 10 kΩ ×1, 20 kΩ ×1 | 3 |
| `18650` | **18650 Li-ion cell 3.7 V 2000 mAh** + an 18650 holder | 1 |
| `capacitor` | **1000 µF electrolytic** | 1 |

### Step 2. Wire it
Click a pin, then another pin. Do the **ground and power rails first**.

**Power rails**

| From | To | Note |
|---|---|---|
| Uno **5V** | breadboard **+ rail (5 V)** | |
| Uno **GND** | breadboard **− rail** | **All grounds meet here**, including the 18650 |
| 18650 **+** | SIM800L **VCC** | SIM800L needs 3.4–4.4 V. **Never 5 V** |
| 18650 **−** | **− rail** | Common ground with the Uno |
| 1000 µF **+** / **−** | SIM800L **VCC** / **GND** | Absorbs 2 A transmit bursts |

**I2C bus (shared by 2 devices)**

| Device pin | Uno pin |
|---|---|
| GY-87 **VCC_IN** / OLED **VCC** | 5V rail |
| GY-87 **GND** / OLED **GND** | GND rail |
| GY-87 **SDA** / OLED **SDA** | **A4** |
| GY-87 **SCL** / OLED **SCL** | **A5** |

**Serial devices**

| Device pin | Uno pin | Note |
|---|---|---|
| NEO-6M **VCC** / **GND** | 5V / GND | |
| NEO-6M **TX** | **D8** | AltSoftSerial RX (fixed pin) |
| NEO-6M **RX** | leave empty | Not needed |
| SIM800L **TXD** | **D6** | Uno receives |
| Uno **D7** → **10 kΩ** → SIM800L **RXD** → **20 kΩ** → GND | divider | Turns 5 V into ~3.3 V for the SIM800L |
| SIM800L **GND** | GND rail | |

**Inputs and outputs**

| Part | Wiring |
|---|---|
| DS18B20 module | VCC → 5V, GND → GND, **DQ/S → D3** |
| Push button | one leg → **D2**, other leg → GND (code uses the internal pull-up) |
| Active buzzer | **S/+ → D4**, − → GND |
| Vibration motor | motor + → 5V rail; motor − → NPN **collector**; NPN **emitter** → GND; **D5 → 1 kΩ → NPN base**; 1N4148 across the motor (stripe/cathode to +) |
| Pot 1 "pulse" | ends → 5V and GND, **wiper → A0** |
| Pot 2 "SpO2" | ends → 5V and GND, **wiper → A1** |

Open **Circuit checks** (right panel). Fix anything it reports before coding.

### Step 3. Code
1. Click **3 Code**.
2. Delete the generated code. Paste everything from [`firmware/nammanaadi/nammanaadi.ino`](../firmware/nammanaadi/nammanaadi.ino).
3. Edit the settings block at the top:

   | Setting | Set to |
   |---|---|
   | `SIM_BENCH` | `1` in BenchTwin (knobs = pulse and SpO2) |
   | `UPLOAD_MIN` | `1` for a demo (cloud upload every minute), `15` for normal use |
   | `DEVICE_NAME` | how family addresses the elder, e.g. `"Appa"`, `"Amma"`, `"Ajji"` |
   | `PAIR_PIN` | your own 4-digit PIN |
   | `APN` | `airtelgprs.com` (Airtel) · `bsnlnet` (BSNL) · `www` (Vi) |
   | `CLOUD_URL` | `http://<your-server>/api/update` (NammaNaadi platform) or keep the ThingSpeak URL |
   | `TS_WRITE_KEY` | device key from the NammaNaadi app, or the ThingSpeak Write API key (section 8) |
   | `DEFAULT_RADIUS_M` | safe zone in metres (200 for a house, 500 for a campus) |

4. Click **Check**. Expected: `Compiles.` with a note that `MAX30105.h` / `heartRate.h` are unknown. That note is expected: they are only used when `SIM_BENCH` is `0`.
5. Click **Upload & simulate**.

### Step 4. Layout (optional, for judges)
Arrange like a watch: OLED and button on top; GY-87 and DS18B20 on the "wrist side"; GPS and SIM800L antennas at the edge. BenchTwin can export a parts list and a project report (PDF): attach both to the submission.

---

## 6. Test it in BenchTwin

Open the **Serial monitor at 9600 baud**. Every second it prints:

```text
HR 78 SpO2 97 T 33.4 steps 12 hdg 41 pos G 12.971600,77.594600 home 0m
```

| # | Test | How in BenchTwin | Expected |
|---|---|---|---|
| 1 | Boot | Start simulation | `IMU 1 MAG 1 TEMP 1 guardian1 (none: SMS PAIR <pin>)`, OLED shows vitals |
| 2 | Pair guardian | Send SMS `PAIR 4321` to the SIM800L from the part's panel (select the SIM800L, look for its test-SMS control) | Guardian 1 saved, "paired" SMS |
| 3 | Vitals | Turn knob A0 / A1 | HR 40–160, SpO2 80–100 on OLED and serial |
| 4 | Low oxygen | Put the A1 knob below 90 % for 2 min | `[SMS] ... LOW OXYGEN for 2 min.` |
| 5 | GPS fix | Select the NEO-6M; set a position (e.g. 12.9716, 77.5946, Bengaluru) if the panel allows | `pos G`, first fix becomes **home** |
| 6 | Wandering | Move the GPS position > 200 m away | `left the safe zone - may be wandering.` + map link, then live location every 2 min |
| 7 | GPS lost | Remove the GPS fix / disconnect GPS TX, then shake/move the GY-87 like steps | `pos P`, location keeps moving, SMS says "Estimated (no GPS) ±N m" |
| 8 | Fall | Select the GY-87: drop acceleration to ~0 g, then spike > 3 g, then leave it lying flat | `[FALL] detected, 30 s to cancel`, buzzer + vibration |
| 9 | Cancel | Press the button during the 30 s | `[FALL] cancelled` |
| 10 | Fall SOS | Repeat 8, don't press | SMS to guardians + `[CALL]` guardian 1 then 2 |
| 11 | SOS button | Hold the button 2 s | `SOS BUTTON PRESSED` SMS + calls |
| 12 | Commands | SMS `WHERE`, `STATUS`, `ZONE 300`, `TRACK ON`, `OK` | Replies as in section 9 |

If a simulated part cannot be driven the way a test needs (BenchTwin is in beta), note it and show that step on the real breadboard.

### 6.1 Send BenchTwin data to the NammaNaadi app

BenchTwin's simulated SIM800L has no internet: real web requests are only in BenchTwin Pro. So the firmware also prints one reading every 10 s to the Serial monitor:

```text
NNDATA,<seq>,<pulse>,<spo2>,<skinTemp>,<steps>,<lat>,<lon>,<homeDist>,<status>;
```

A **bridge** that runs in the BenchTwin tab reads those lines and saves them in the app as one elder's readings. Events such as a fall or SOS go out at once.

1. Start the server (`python run.py` in `platform/`) and log in.
2. Add an elder for the prototype (for example "BenchTwin prototype"), then open **Family & device**. The **BenchTwin simulator** card is shown to the owner.
3. Drag the **NammaNaadi bridge** button to your browser's bookmarks bar. If you can't use bookmarks, click **Copy code for the browser console** instead.
4. In BenchTwin, open the NammaNaadi project and press **Upload & simulate**.
5. In the BenchTwin tab, click the bookmark, or press F12, open Console and paste the code. A panel appears at the bottom right and counts each reading it sends.
6. If the panel says the browser blocks the direct link, click **Connect through a window** once. Keep the small "NammaNaadi relay" window open. Allow pop-ups for benchtwin.com if asked.
7. Open the elder in the app: readings, the pulse chart, alerts and SOS update as BenchTwin runs.

| Panel message | Meaning |
|---|---|
| Connected. Each reading goes to … | Direct upload works (server on a public HTTPS address, or your browser allowed local network access) |
| This browser blocks benchtwin.com from reaching your server directly | Normal for a server on `localhost`. Use **Connect through a window** |
| Connected through the relay window | Working through the relay window |
| Waiting for NNDATA lines | The simulation is not running, or the sketch is an old version without `bridgeLine()` |
| The server did not accept the device key | The key changed: copy a fresh bookmark from Family & device |

**No duplicates, no loss:** each line carries the band's boot id and a sequence number (`NN2,<boot>,<seq>,…`). The bridge sends batches to `/api/ingest`, removes a reading only after the server confirms it, and survives a page reload; the server stores each (boot, seq) once. The app's **Device link** panel shows readings, missing lines and duplicates ignored. The ESP32 build is recommended: same lines, plus Wi-Fi uploads on a real board.

Settings: `HW_BRIDGE_SECONDS` in `platform/.env` sets the line interval (0 = off); `NN_BRIDGE_ORIGINS` lists the sites allowed to send readings from a browser. The same `NNDATA` line also comes out of a real Uno's USB cable.

---

## 7. Move to a real breadboard

1. In the sketch set **`SIM_BENCH 0`**.
2. Arduino IDE → **Tools → Manage Libraries** → install: `MPU6050_light`, `TinyGPSPlus`, `AltSoftSerial`, `OneWire`, `DallasTemperature`, `U8g2`, **`SparkFun MAX3010x Pulse and Proximity Sensor Library`**.
3. Replace the two knobs with a **MAX30102**: VIN → 5V, GND → GND, SDA → A4, SCL → A5 (third device on the I2C bus).
4. Battery monitor (optional): 18650 + → 100 kΩ → **A2** → 100 kΩ → GND.
5. Insert a **2G-capable nano SIM (Airtel / Vi / BSNL)**. Disable the SIM PIN lock first, in a phone.
6. Power the SIM800L **only** from the 18650. If it keeps rebooting (LED blinks fast, then stops), the supply is too weak: use short thick wires and keep the 1000 µF capacitor close.
7. Strap the MAX30102 + DS18B20 under a wrist band, touching skin. Keep the GPS antenna facing the sky.
8. Upload. The first GPS fix outdoors can take 1–5 minutes.

> ⚠️ Safety: the 18650 must be a protected cell or go through the TP4056 module with protection (DW01A). Never short it. Never let the SIM800L see 5 V.

---

## 8. Cloud: NammaNaadi platform or ThingSpeak

Two options. Both use the same firmware upload format; only `CLOUD_URL` and `TS_WRITE_KEY` change.

| | **A. NammaNaadi platform (recommended)** | **B. ThingSpeak (fallback)** |
|---|---|---|
| Accounts for son / daughter / carer | ✅ each family member logs in, roles + invite codes | ❌ one owner account |
| AI engine | ✅ personal Isolation Forest + time-of-day baseline + CUSUM + NEWS2 + dementia analytics | MATLAB script below (z-score, EWMA) |
| App on phone + laptop | ✅ installable, English / ಕನ್ನಡ, live SOS push | Channel charts only |
| Setup | Run the server ([`platform/README.md`](../platform/README.md)) | Free account, no server |

For option A, follow [`platform/README.md`](../platform/README.md) and skip the rest of this section. Option B:

### 8.1 Channel (5 minutes)
1. Make a free account at thingspeak.mathworks.com → **New Channel** → keep it **Private**.
2. Fields: `1 HeartRate`, `2 SpO2`, `3 SkinTemp`, `4 Steps15min`, `5 Lat`, `6 Lon`, `7 HomeDist_m`, `8 Status`.
3. Copy the **Write API Key** into `TS_WRITE_KEY` in the sketch (keep `CLOUD_URL` as `http://api.thingspeak.com/update`).
4. Add widgets: line charts for fields 1–4, a **Map** of 5/6, a **Lamp** for field 8 > 0.

**Status codes (field 8):** `0` ok · `1` outside safe zone · `2` fall SOS · `3` SOS button · `4` low SpO2 · `5` abnormal pulse · `6` high skin temperature. **+10** means the position came from dead reckoning (no GPS).

### 8.2 Baseline engine (MATLAB Analysis, runs in the cloud)
**Apps → MATLAB Analysis → New**. Paste this. Then **Apps → TimeControl**: run it every 10 minutes.

```matlab
% NammaNaadi cloud engine: personal baseline + drift + early-warning score
chID = 0000000;  readKey = 'YOUR_READ_KEY';  alertKey = 'YOUR_ALERTS_API_KEY';

[d, t] = thingSpeakRead(chID, 'Fields', [1 2 3 4 7 8], 'NumDays', 14, 'ReadKey', readKey);
if numel(t) < 50, disp('Warm-up: not enough data yet'); return; end
hr = d(:,1); o2 = d(:,2); tmp = d(:,3); st = d(:,4); home = d(:,5); status = d(:,6);

base   = t <  t(end) - hours(24);          % lagged baseline: everything older than 24 h
recent = t >= t(end) - hours(6);           % what is happening now

% 1) Robust z-score vs this person's own baseline: z = (x - median) / (1.4826 * MAD)
rz = @(x) (median(x(recent),'omitnan') - median(x(base),'omitnan')) ./ ...
          (1.4826*median(abs(x(base) - median(x(base),'omitnan')),'omitnan') + eps);
zHR = rz(hr); zO2 = rz(o2); zT = rz(tmp);

% 2) EWMA of hourly resting pulse (lambda 0.2) to catch slow drift
rest = hr(st < 5);  rt = t(st < 5);
if numel(rest) > 24
  h = retime(timetable(rt, rest), 'hourly', 'median'); x = fillmissing(h.rest, 'previous');
  b = x(1:end-24); mu = median(b); sd = 1.4826*median(abs(b - mu)) + eps; S = 0;
  for k = 1:numel(x), S = 0.2*(x(k)-mu)/sd + 0.8*S; end
else, S = 0; end

% 3) Simplified NEWS2 on pulse + SpO2 (skin temp is NOT core temp, so it is excluded)
p = @(v,edges,pts) pts(discretize(v, edges));
news = p(median(hr(recent)), [0 40.5 50.5 90.5 110.5 130.5 300], [3 1 0 1 2 3]) + ...
       p(median(o2(recent)), [0 91.5 93.5 95.5 101],            [3 2 1 0]);

% 4) Dementia / frailty trends
night  = hour(t + hours(5.5)) >= 22 | hour(t + hours(5.5)) < 6;     % IST
nightExits7d = sum(mod(status, 10) == 1 & night & t > t(end) - days(7));
stepsNow  = sum(st(t > t(end) - days(3)), 'omitnan') / 3;
stepsBase = sum(st(base), 'omitnan') / max(1, days(t(find(base, 1, 'last')) - t(1)));

% 5) Rules -> message (non-diagnostic wording)
msg = "";
if zHR > 3 && zO2 < -3, msg = msg + "Heart/lung pattern: pulse up and oxygen down vs normal. "; end
if S > 1.5,             msg = msg + "Resting pulse slowly rising for hours (possible worsening heart failure / infection). "; end
if zT > 3 && zHR > 2,   msg = msg + "Temperature and pulse up together (possible infection). "; end
if news >= 5,           msg = msg + "Early-warning score " + news + " (high). "; end
if nightExits7d >= 2,   msg = msg + nightExits7d + " night-time exits from home this week (wandering pattern). "; end
if stepsNow < 0.6*stepsBase, msg = msg + "Daily steps down " + round(100*(1-stepsNow/stepsBase)) + "% (mobility decline). "; end

fprintf('zHR %.1f zO2 %.1f zT %.1f EWMA %.2f NEWS2-lite %d\n', zHR, zO2, zT, S, news);
if strlength(msg) > 0
  body = msg + "This is a sustained change from this person's own normal, not a diagnosis. Please review with a doctor.";
  webwrite('https://api.thingspeak.com/alerts/send', struct('subject', 'NammaNaadi early warning', 'body', body), ...
           weboptions('HeaderFields', {'ThingSpeak-Alerts-API-Key', alertKey}, 'MediaType', 'application/json'));
end
```

The alert goes to the account e-mail. For SMS, point a **ThingHTTP** at an Indian SMS gateway (e.g. Fast2SMS) and trigger it with **React**.

> Prototype data only. Use a fake name in `DEVICE_NAME` and a private channel. Real patient data needs consent and Indian hosting under the DPDP Act (design doc §8–9).

---

## 9. Guardian SMS commands

Send these from a guardian's phone to the SIM in the device. **Only guardian numbers are obeyed**; others are ignored.

| SMS | Who | Effect |
|---|---|---|
| `PAIR 4321` | anyone, once | First sender with the right PIN becomes **guardian 1** |
| `G2 +9198XXXXXXXX` | guardian 1 | Adds guardian 2 |
| `WHERE` | guardian | Replies with Google Maps link + vitals |
| `STATUS` | guardian | Replies with vitals + distance from home |
| `HOME` | guardian | Sets **current position** as home (do it standing at home) |
| `ZONE 300` | guardian | Safe-zone radius in metres (50–5000) |
| `TRACK ON` / `TRACK OFF` | guardian | Live location every 2 min |
| `OK` | guardian | Stops an alarm / calls ("I'm with Appa") |
| `K 0.38` | guardian 1 | Step-length constant from cloud calibration |

---

## 10. Judge demo script (3 minutes)

1. **Hook (15 s):** "In Bengaluru, parents age alone while children work. A fall or a wrong turn at night can be fatal. NammaNaadi costs under ₹3,000 and needs no smartphone."
2. **Live vitals (20 s):** turn the knobs; OLED + ThingSpeak chart move.
3. **Fall (40 s):** trigger a fall on the GY-87 → buzzer → don't cancel → SOS SMS with map → call.
4. **Wandering (40 s):** move GPS outside 200 m → "left the safe zone" SMS → map link opens on a phone.
5. **No GPS (30 s):** cut GPS → walk → position keeps updating "±12 m (no GPS)". "Like a train in a tunnel."
6. **Cloud brain (25 s):** show the MATLAB output: z-scores, EWMA, early-warning score and a drift alert e-mail.
7. **Close (10 s):** "Instant safety on the wrist, early warning in the cloud, SMS for every family. Next step: clinical pilot with Nitte."

---

## 11. Why it is innovative

1. **Dementia and chronic-illness care in one device.** Most budget devices do one or the other.
2. **Phone-free and SMS-first.** Works for families with feature phones. No app, no Bluetooth pairing.
3. **Never loses the elder.** GPS → dead reckoning (step × compass) with an honest error radius → corrected on the next fix.
4. **Two-layer intelligence.** Instant deterministic safety on the wrist plus learned personal baselines in the cloud. No edge AI on a 2 KB-RAM chip.
5. **Never silent.** SMS when data fails; EEPROM queue when everything fails; uploads keep their real GPS time.
6. **Night-aware wandering.** Safe zone shrinks automatically 10 pm–6 am IST (sundowning).
7. **Budget by design.** ~₹2,500 prototype, free cloud, every part chosen for cost.

---

## 12. Limits (say these out loud)

- **Not a medical device.** No diagnosis claims. Alerts say "sustained change, consult a doctor".
- **BenchTwin has no MAX30102.** In simulation, pulse and SpO2 come from knobs. Real readings need the real sensor and calibration against a clinical oximeter.
- **Code check:** the sketch passes **BenchTwin's Check**. It has **not yet been compiled in the Arduino IDE or run on a real Uno**. Do that before the event; watch for RAM use (the Uno has 2 KB).
- **SIM800L is 2G.** It does not work on Jio. India's 2G networks may shrink; production uses 4G Cat-1.
- **Wrist skin temperature is 2–4 °C below body temperature.** The wrist uses `FEVER_SKIN_C`; the cloud uses the person's own baseline.
- **Dead reckoning drifts** ≈ 2–5 % of distance walked; the error radius is always reported.
- Thresholds (`0.5 g`, `2.5 g`, `200 m`, z > 3, …) are **demo settings**, not clinically validated cut-offs.
