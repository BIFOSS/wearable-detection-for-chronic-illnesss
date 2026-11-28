# How Swasya works: features, conditions, formulas, APIs and BenchTwin

Swasya watches an elder's pulse, oxygen, skin temperature, movement and location, and warns the family when something changes from that person's normal. Below are its features, the conditions it looks for, each formula with the exact threshold the code uses (as of 28 November 2026), the APIs, and the BenchTwin control that drives each rule. The thresholds are demo settings we fixed before testing; none is a clinically validated cut-off.

Code: band [`firmware/swasya_sim/swasya_sim.ino`](../firmware/swasya_sim/swasya_sim.ino), server [`platform/app/engine.py`](../platform/app/engine.py), [`features.py`](../platform/app/features.py), [`models.py`](../platform/app/models.py), [`ai_review.py`](../platform/app/ai_review.py), [`summary.py`](../platform/app/summary.py), [`main.py`](../platform/app/main.py).

## 1. The system in one picture

```
 Wrist band (ESP32)            Server (FastAPI)                         Family app (any phone)
 sensors + safety rules  ->    1 checks and stores each reading   ->    alerts, reasons, map,
 one reading every 10 s        2 engine: baseline, drift, model         trends, AI summary,
 status code for events        3 AI wording and second opinion          8 languages
          |                              |
          +--- SMS and call (real band)  +--- SMS webhook (optional)
```

Swasya decides in two places:

- On the band, in seconds and without the internet: a fall, the SOS button, leaving the safe zone, low oxygen, an abnormal resting pulse and a high skin temperature. The band sends these as a status code (1 to 6) with the next reading.
- On the server, over hours and days: slow changes against the person's own normal pattern, such as a resting pulse that creeps up over 4 days while activity falls. These need history, statistics and the anomaly model.

## 2. Features we have today

| # | Feature | What it does | Where |
|---|---|---|---|
| 1 | Fall detection | Free fall then impact, or a hard slip, then stillness; 30 s countdown to cancel | Band |
| 2 | SOS button | Hold 2 s; one alert per press | Band |
| 3 | Safe zone (geofence) | Alert after 3 readings outside the radius; radius halved 10 pm to 6 am | Band and server |
| 4 | Dead reckoning | Keeps the position from steps and heading when GPS is lost | Band |
| 5 | Low oxygen, abnormal pulse, high skin temperature | Threshold held for 2 minutes (temperature at once) | Band |
| 6 | Early-warning score | Simplified NEWS2 from pulse and SpO2 | Server |
| 7 | Personal baseline | Median and spread per 3-hour time-of-day bin over 14 days | Server |
| 8 | Drift detection | Robust z, EWMA and CUSUM on hourly values | Server |
| 9 | Anomaly model | Isolation Forest per person, started from a population model | Server |
| 10 | Condition patterns | Heart strain, breathing, infection, low activity, night wandering | Server |
| 11 | Sleep | Hours still at night compared with the person's usual nights | Server |
| 12 | Explained alerts | Every alert lists its reasons; a family message says what to do | Server + AI |
| 13 | AI second opinion | Structured review that can raise green to watch, never lower | Server + AI |
| 14 | Today so far / This week | Short AI summary with a table of numbers and a timeline | Server + AI |
| 15 | Family feedback | "Useful" or "false alarm" tunes this person's watch-level sensitivity | Server |
| 16 | Family sharing | Owner, guardian and viewer roles; invite codes | Server |
| 17 | 8 languages | English, Kannada, Hindi, Tamil, Telugu, Malayalam, Marathi, Urdu | App + AI |
| 18 | Data quality gate | Says "insufficient data" instead of false reassurance | Server |
| 19 | Clean data | Each reading stored once, impossible values rejected, rate limits | Server |
| 20 | Try the demo, phones | One-click guest copy; QR code for judges' phones | Server + app |
| 21 | Phone notifications | Web Push for SOS and red alerts, with vibration, even when the app is closed | Server + phone |
| 22 | Alarm on the screen | Siren and vibration for SOS, beeps for red; Stop alarm; sound and vibration can be turned off | App |
| 23 | Raised by mistake | A guardian cancels an alert; every family phone stops its alarm; kept in history as a mistake | Server + app |

## 3. Conditions we look for

| Condition | What the band measures | Signal Swasya raises | Level |
|---|---|---|---|
| Falls (all elders) | Acceleration, orientation | Fall detected, no response | SOS |
| Emergency of any kind | Button | SOS button pressed | SOS |
| Alzheimer's and dementia wandering | GPS, dead reckoning | Left the safe zone; outside now; left home at night on 2 or more of the last 7 nights | Red (1 night: watch) |
| Heart failure getting worse | Resting pulse, steps | Heart-strain pattern: resting pulse up (z above 2) and activity down (below 70 % of usual) | Red |
| COPD, asthma flare, pneumonia | SpO2, pulse | Breathing pattern: oxygen z below -2.5 with pulse z above 1.5; oxygen drifting down for 6 h | Red / watch |
| Infection, early sepsis | Skin temperature, pulse | Temperature z above 2.5 with pulse z above 2 | Red |
| Hypoxia | SpO2 | Below 90 % for 2 minutes (band); NEWS2 points | Red |
| Abnormal heart rate at rest | Pulse, steps | Above 120 or below 45 bpm at rest for 2 minutes (band); NEWS2; slow upward drift (CUSUM) | Red / watch |
| Frailty, illness, low mood | Steps | Activity below 60 % of usual over 3 days | Watch |
| Poor or broken sleep | Stillness at night | Last night much shorter than usual nights | Watch |
| Diabetes, hypertension | (no glucose or blood pressure sensor yet) | Used as context in the AI review; no glucose or BP claim | None |

## 4. How it works, step by step, with the formulas

### 4.1 On the band

| Rule | Formula or threshold |
|---|---|
| Acceleration magnitude | `a = sqrt(ax^2 + ay^2 + az^2)` in g |
| Step | `a` rises above 1.15 g, then falls below 1.0 g, at least 300 ms after the last step |
| Step length (Weinberg) | `L = K * ((a_max - a_min) * 9.81)^(1/4)`, `K = 0.35`, clipped to 0.2 to 0.9 m |
| Dead reckoning | `N += L * cos(heading)`, `E += L * sin(heading)`; error radius `5 m + 0.05 * distance walked since the last GPS fix` |
| Fall: free fall | `a < 0.5 g`, then `a > 2.5 g` within 1 s (impact) |
| Fall: hard slip | `a > 3.0 g` with no free fall |
| Fall: lying still | after 1.5 s, `abs(a - 1) <= 0.35 g`; confirmed after 5 s if tilted more than 45 degrees from upright (`cos < 0.707`), or 10 s at any angle; moving again cancels |
| Fall: countdown | 30 s of beeping; a short press means "I am OK"; otherwise status 2 |
| SOS | button held more than 2 s; once per press; replaces a fall countdown |
| Distance from home | `x = (lon2 - lon1) * cos(mean lat) * 111320`, `y = (lat2 - lat1) * 110540`, `d = sqrt(x^2 + y^2)` metres |
| Safe zone | radius `r` (default 200 m); at night (22:00 to 06:00 IST) `r / 2`; alert after 3 readings with `d > r`; back inside after 10 readings with `d < 0.8 r` |
| Low oxygen | SpO2 below 90 % for 2 minutes; then at most once per 30 minutes |
| Abnormal resting pulse | no step for 60 s and pulse above 120 or below 45 bpm for 2 minutes; at most once per 30 minutes |
| High skin temperature | at least 37.5 °C (wrist skin reads 2 to 4 °C below core); at most once per 6 hours |

Status codes sent with the reading: 0 ok, 1 outside the safe zone, 2 fall with no response, 3 SOS, 4 low oxygen, 5 abnormal resting pulse, 6 high skin temperature. Adding 10 means the position came from dead reckoning (code 11 = 1 with no GPS).

### 4.2 When a reading reaches the server

| Check | Value |
|---|---|
| Stored once | unique key `(elder, boot id, reading number)`; a re-sent batch is counted as duplicates |
| Allowed ranges | pulse 25 to 250, SpO2 50 to 100, temperature 20 to 45 °C, steps 0 to 5000 per reading; others are rejected and counted |
| Batch size | at most 500 readings |
| Rate limit per device | token bucket, 600 burst, 5 readings per second sustained; extra gets HTTP 429 with Retry-After 10 |
| Device key | unknown key gets HTTP 401 |

### 4.3 Data quality gate

- No reading for more than 2 hours: "No data for N h. Check the device battery and mobile network." Safety events already received still show.
- Coverage = readings received in the last 6 hours divided by readings expected at the device's own rate (counting only the current run, so a newly started band is not penalised). Below 40 % with no red or SOS finding, the state is "insufficient" instead of green.

### 4.4 Early-warning score (simplified NEWS2)

Computed on the median of the last 30 minutes. Two of the NEWS2 parameters can be measured at the wrist:

| Points | 3 | 1 | 0 | 1 | 2 | 3 |
|---|---|---|---|---|---|---|
| Pulse (bpm) | 40 or less | 41 to 50 | 51 to 90 | 91 to 110 | 111 to 130 | above 130 |

| Points | 3 | 2 | 1 | 0 |
|---|---|---|---|---|
| SpO2 (%) | 91 or less | 92 to 93 | 94 to 95 | 96 or more |

Total 5 or more: red. 3 or 4: watch (yellow).

### 4.5 Personal baseline

Each person is compared only with their own history.

- Window: the 14 days that end 1 day ago. The baseline is active after 200 readings (about 2 days at one reading every 15 minutes); before that the app shows "learning" with a percentage.
- Time of day: 8 bins of 3 hours in IST, so 3 am is never compared with 6 pm. A bin with fewer than 10 readings uses the overall median.
- Resting pulse only: pulse readings with fewer than 20 steps.
- Robust centre and spread: `median` and `MAD = 1.4826 * median(|x - median|)`. The factor 1.4826 makes MAD match the standard deviation for normal data. Floors stop tiny spreads from inflating z: pulse 2.0 bpm, SpO2 0.7 %, temperature 0.15 °C, steps 5, distance 20 m.

### 4.6 Robust z (how unusual is now)

```
residual = x - usual(time-of-day bin of x) - median(baseline residuals)
z        = median(residuals in the last 6 h) / MAD(baseline residuals)
```

z = 2 means "two usual spreads above this person's normal for this time of day".

### 4.7 EWMA (smoothed trend)

On the hourly z values of the last 72 hours:

```
S_t = 0.2 * z_t + 0.8 * S_(t-1),   S_0 = 0
```

The AI engine panel shows it, so the family can see which way a value is moving.

### 4.8 CUSUM (slow drift)

CUSUM adds up small deviations that each look harmless, so a pulse that rises a little every day stands out after enough hours. Swasya runs a one-sided CUSUM on the hourly z values of the last 72 hours: upward for resting pulse, downward for SpO2.

```
C_t = max(0, C_(t-1) + clip(d * z_t, -3, 3) - k),   C_0 = 0
k = 0.5   (drift smaller than half a spread is ignored)
h = 5     (decision limit)
d = +1 for pulse (rising), -1 for SpO2 (falling)
```

Each hour is capped at 3 so one spike cannot fake a slow drift. The alert fires when `C_t` stays above `h = 5` for 6 consecutive hours or more: "Resting pulse creeping up for N h" or "Oxygen drifting down for N h" (watch level). In the demo, Lakshmi's pulse drift is caught this way about 2 days before her heart-strain pattern turns red.

### 4.9 Activity

```
ratio = (steps per day over the last 3 days) / (steps per day in the baseline)
```

Below 0.6: "Activity down N %" (watch). Below 0.7 together with resting-pulse z above 2: heart-strain pattern (red).

### 4.10 Sleep

- Night window 21:00 to 09:00 IST. A reading counts as asleep when it has 2 steps or fewer.
- Hours asleep = still readings times the reading interval. A night counts only if at least 60 % of its readings arrived.
- Usual = median of up to 14 earlier nights (needs 3); spread = 1.4826 * MAD of those nights.
- Watch alert when at least 5 nights are known and `usual - last night >= max(1.5 h, 2 * spread)`.

### 4.11 Night wandering

A night exit is any reading outside the safe zone (or with status 1) between 22:00 and 06:00 IST. Swasya counts the nights with an exit, so a long walk on one night counts once. 2 or more nights in the last 7: red ("Left home at night on N of the last 7 nights", with last week's count for comparison). 1 night: watch.

### 4.12 The anomaly model (Isolation Forest)

Isolation Forest finds readings that are easy to separate from the rest with random splits. Unusual points need fewer splits.

| Item | Value |
|---|---|
| Features (7) | pulse z, SpO2 z, temperature z (all against the person's time-of-day baseline, clipped to -8 to 8), `log(1 + steps)`, `log(1 + distance / radius)`, `sin` and `cos` of the hour |
| Population model | `train.py population`: 200 trees, contamination 0.03, trained on many people's person-normalised features |
| Fine-tuning per person | 50 more trees grown on that person's own baseline; threshold refitted; rebuilt daily |
| Without a population model | a personal forest of 150 trees, contamination 0.03 |
| Flag | `decision(x) < margin`, `margin = 0.05 * (sensitivity - 1)` |
| Alert | 50 % or more of the last 6 hours flagged: "AI: N % of the last 6 h is unusual for this person" (watch), naming the 2 most different measures |
| Pluggable | `NN_MODEL=http` sends the same features to any model API; if it fails, the built-in forest answers |

### 4.13 Overall state, score and repeat alerts

- State = the highest level among all findings: SOS, then red, then watch (yellow), then green.
- Score (0 to 100) for sorting the family's list: `min(100, 12 * NEWS2 + 25 per red or SOS finding + 8 per watch finding + 30 * AI fraction of the last 6 h)`.
- The same finding is not alerted again within 30 minutes (SOS), 6 hours (red) or 24 hours (watch). A rise in level is always a new alert.

### 4.14 Family feedback tunes sensitivity

```
sensitivity = clip((useful + 2) / (false alarms + 2), 0.5, 2.0)
```

The prior of 2 and 2 stops one answer from swinging it. Sensitivity scales the watch-level limits for low oxygen, high skin temperature and short sleep (each limit is multiplied by `1 / sensitivity`) and the model margin. SOS and red rules never change with feedback.

## 5. The AI layer

| Part | What it does | Guard rails |
|---|---|---|
| Provider chain | OpenRouter (model `anthropic/claude-haiku-5.5`) first, Google Gemini as fallback (`NN_LLM`, `NN_LLM_FALLBACK`) | Keys only in `platform/.env`; provider asked not to keep data; failures fall back to templates |
| AI review | A second opinion as strict JSON: risk, confidence, pathway, up to 4 reasons, family message, checks for next | Each reason must be grounded (every number matches an input number of the same kind); confidence at least 0.7; may raise green to watch only; ignored after 12 h; refreshed every 6 h or when the picture changes, at most every 30 min (sooner when the level rises) |
| Family message | 2 to 4 sentences on what happened and what to do | Cleaned (no markdown, at most 4 sentences); dropped if it contains a number the engine did not produce |
| Today so far / This week | Short summary next to a table of numbers and a timeline | Same cleaning and number check; template text when the AI is off or fails |
| De-identification | The review sees an age band, sex, conditions and measured values | No name, no GPS coordinates |

## 6. APIs

### 6.1 Swasya's own API (all JSON unless noted)

| Group | Route | Use |
|---|---|---|
| Account | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `POST /api/auth/logout-all` | Sign up and sessions (cookie, 30 days) |
| Me | `GET /api/me`, `PATCH /api/me`, `POST /api/me/password` | Profile, language, password |
| Elders | `GET /api/elders`, `POST /api/elders`, `GET/PATCH/DELETE /api/elders/{id}` | List, add, view (with assessment), edit, delete |
| Device | `POST /api/elders/{id}/device/rotate-key`, `GET /api/elders/{id}/link` | New device key; link health and BenchTwin bridge code |
| Data | `GET /api/elders/{id}/readings`, `GET /api/elders/{id}/alerts` | Trends and alert history |
| Alerts | `POST /api/elders/{id}/alerts/{aid}/ack`, `POST .../feedback`, `POST .../cancel` | "I've seen it"; useful or false alarm; raised by mistake |
| Summary | `GET /api/elders/{id}/summary` | Today so far / This week: text, source, rows, events |
| Live | `GET /api/feed`, `GET /api/feed/handled` | New alerts for the pop-ups (polled every 5 s); alerts someone saw or cancelled, so other phones stop their alarm |
| Push | `GET /api/push/key`, `POST /api/push/subscribe`, `POST /api/push/unsubscribe`, `POST /api/push/test` | Phone notifications: the server's public key, register or remove this phone, send a test |
| Family | `POST /api/elders/{id}/invites`, `POST /api/invites/accept`, `DELETE /api/elders/{id}/members/{uid}` | Share with family, doctor or ASHA worker |
| Demo | `POST /api/demo`, `POST /api/demo/guest` | Add demo elders; one-click guest copy |
| Device upload | `POST /api/ingest` (batch, `X-Device-Key`) | Wi-Fi band and the BenchTwin bridge; reply says which readings to delete from the queue |
| Device upload | `GET/POST /api/update?api_key=...&field1..field8` | One reading per request (2G modem, ThingSpeak style) |
| Health | `GET /api/health` | Server check |

### 6.2 Outside services

| Service | Status | Setting |
|---|---|---|
| OpenRouter (Claude Haiku) | In use: messages, review, summaries | `NN_LLM=openrouter`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` |
| Google Gemini | Fallback | `NN_LLM_FALLBACK=gemini`, `GEMINI_API_KEY` |
| SMS or WhatsApp gateway (for example Fast2SMS, Twilio, WhatsApp Business) | Ready, needs a gateway account | `NN_SMS_WEBHOOK`: the server posts each new red or SOS alert to every owner and guardian with a phone number |
| External anomaly model | Optional | `NN_MODEL=http`, `NN_MODEL_URL`, `NN_MODEL_KEY` |
| Cloudflare tunnel | Optional, for https and judges on mobile data | `start.ps1 -Tunnel`, `NN_TRUST_PROXY=1` |
| Next band: 4G eSIM with SMS and voice | Planned | Band sends SMS and calls itself when the server is unreachable |

### 6.3 Security in short

Passwords are stored with PBKDF2-SHA256, 200,000 rounds and a salt. A session is a random token in an http-only cookie; the server keeps only its SHA-256 hash. After 5 failed logins for one email or address within 15 minutes, login waits 15 minutes. Each elder's data is visible only to their family members; strangers get "not found". Every device has its own key that can be rotated. Data lives in sharded SQLite: one global database for accounts and 4 shards for readings, alerts and assessments.

## 7. How BenchTwin simulates the band

BenchTwin is a free online circuit simulator. Our project has an ESP32, a GY-87 motion sensor, a NEO-6M GPS, two knobs standing in for the pulse and SpO2 sensor, a DS18B20 temperature sensor, a push button and a buzzer: 8 parts and 21 wires. The sketch runs the same safety rules as the band.

1. Every 10 seconds the sketch prints `NN2,boot,seq,pulse,spo2,temp,steps,lat,lon,homeDist,status;` on the Serial monitor.
2. The bridge code (pasted into the BenchTwin page console) reads these lines and uploads them in batches to `POST /api/ingest`.
3. BenchTwin pages may only connect to https addresses, so a small relay window from our server does the upload when the server is on `http://localhost`. On an https address the bridge uploads directly.
4. The server runs the engine about 1 second after each upload. The relay window shows the status, the latest alerts and an alarm sound within 3 seconds; the app's pop-up and alarm follow within 5 seconds.

BenchTwin runs the simulation only while its tab is visible. In a background tab the band stops making readings, so keep BenchTwin in front and watch the relay window (or the app in a separate window). The bridge panel warns when no reading has come for 25 seconds.

The buzzer module is low-level triggered: VCC on 3V3, I/O on D25, and the sketch pulls D25 LOW to beep.

### Which control to move, and what it tests

| BenchTwin control | Simulates | Range or rule | Tests |
|---|---|---|---|
| Pulse knob (GPIO34) | Pulse sensor | `pulse = 40 + 1.2 * knob %` (40 to 160 bpm); 30 % = 76 bpm | Abnormal resting pulse (75 % = 130 bpm for 2 min, code 5); NEWS2 pulse points |
| SpO2 knob (GPIO35) | Oxygen sensor | `SpO2 = 80 + 0.2 * knob %` (80 to 100 %); 85 % = 97 % | Low oxygen (25 % = 85 % for 2 min, code 4); NEWS2 oxygen points |
| GY-87 "Gravity felt" | Total acceleration | 1 g at rest; below 0.5 g free fall; above 2.5 g impact; above 3 g slip | Fall detection; steps |
| GY-87 "Tilt" | Wrist angle | 90 degrees = lying down | Fall confirmation (5 s if tilted, else 10 s) |
| NEO-6M Lat and Lng | Location | `+0.001` Lat is about 110 m | Safe zone (Lat 12.9746 from home 12.9716 is about 331 m, code 1); night radius |
| Push button | SOS and "I am OK" | hold 2 s; short press in a countdown | SOS (code 3); fall cancel |
| DS18B20 | Skin temperature | fixed at 22 °C in BenchTwin | Use `simulate.py event fever` for code 6 |
| Speed box | Simulation clock | 0.1x to 10x | 10x turns the 2-minute rules into about 12 s |
| Serial input | Commands | `HOME`, `HOME <lat>,<lon>`, `ZONE <metres>` (50 to 5000), `STATUS` | Set home (here, or at a real place: the bridge sends the app's home at each start), change radius, print state |

To test the early-warning score, hold pulse knob 63 % (about 115 bpm, 2 points) and SpO2 knob 70 % (94 %, 1 point) for about 15 minutes: the median of the last 30 minutes then scores 3, which is watch. Pulse knob 79 % (about 134 bpm, 3 points) with SpO2 knob 55 % (91 %, 3 points) scores 6, which is red; at that pulse the band also raises its own resting-pulse alert after 2 minutes.

The slow-change rules (baseline, CUSUM, heart strain, sleep, the anomaly model) need at least 2 days of readings, so a BenchTwin session cannot show them. Open the demo elders for those: Lakshmi shows pulse drift, heart strain and broken sleep, and Shankar shows night wandering and a fall.

The full test table, with what the Serial monitor and the app show for each step, is on page 8 of the user manual ([docs/manual](manual)) and in [11-LIVE-DEMO-BENCHTWIN.md](11-LIVE-DEMO-BENCHTWIN.md).

## 8. Limits

- Thresholds are demo settings. Clinical use needs validation on real patients and CDSCO approval.
- The knobs stand in for a real optical sensor; real SpO2 from a wrist needs calibration against a clinical oximeter.
- There is no glucose or blood pressure measurement in the prototype.
- The AI wording depends on an outside service; when it fails, template text is shown and every alert still works.
