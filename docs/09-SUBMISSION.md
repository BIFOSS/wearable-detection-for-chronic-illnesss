# NammaNaadi — Build4Karnataka Submission (PS 2)

**Problem (one sentence):** Elderly people with chronic illness in Karnataka show small changes in pulse, oxygen, activity and movement days before an emergency, and their families need a warning they can trust, with the reason, before it becomes a fall, a lost parent or a hospital admission.

**PS 2 brief:** Wearable-based early warning system: personal baseline · anomaly detection · early alerts to users and caregivers · simple health dashboard. Partner: Nitte Pharma Innovation Centre.

Deadline: **12:00 PM, Sat 28 Nov 2026** · build4karnataka.comedkares.com

---

## 1. How we score against the rubric

| Points | Criterion | Our evidence |
|---|---|---|
| **30** | Working prototype, ≥ 5 features end to end, live | 8 features below, each shown live in the demo (BenchTwin band → server → family app) |
| **25** | Problem fit | Every PS 2 box covered: per-person baseline, anomaly detection, alerts with reasons to elder (band) and caregivers (SMS + app), dashboard |
| **20** | Smart use of AI | Personal baseline → robust z / CUSUM drift → per-person **Isolation Forest** fine-tuned from a population model; family feedback tunes sensitivity; **Gemini** gives a grounded second opinion (can raise green to watch, never lowers), writes the family message, and is fine-tunable on Vertex AI. Section 4 explains why each method |
| **15** | Pitch and viability | Phone-free band for elders; Lite ≈ ₹4,999 + ₹99/month; buyers: families, CSR, hospitals' discharge kits ([02](02-FINAL-PRODUCT.md)) |
| **10** | User experience | Big status banner in plain words, 8 Indian languages, works on any phone, one invite code to add family |

---

## 2. Features working end to end (demo these)

| # | Feature | Where to show it |
|---|---|---|
| 1 | **Personal baseline** per elder, by time of day, from the last 14 days | Trends: dashed "usual range" lines; Overview: "Usual 68 ± 9" |
| 2 | **Anomaly detection** without false-alarm floods: change must last (CUSUM ≥ 6 h), plus AI model | Lakshmi: heart-strain + oxygen drift; Ramesh: zero alerts in 14 days |
| 3 | **"First noticed" timeline**: numbered markers at the moment each change was first flagged | Trends (7 days) for Lakshmi: drift flagged ~2 days after her decline began, red alert a day later |
| 4 | **Explained alerts** to caregivers: what changed, by how much, over what window; "not a diagnosis" on every screen | Overview banner + Alerts tab; SMS from the band |
| 5 | **Fall detection + SOS**: SMS and calls to family; SOS on every family phone | BenchTwin: tilt the GY-87 / hold the button; app turns red within seconds |
| 6 | **Alzheimer's wandering**: safe zone (half at night), live location, dead reckoning without GPS | Shankar: night exits, Map tab path (dashed = no GPS) |
| 7 | **Device link with no duplicates or loss**: boot id + sequence number per reading, confirmed delivery | BenchTwin bridge panel + Overview "Device link" (duplicates ignored, missing lines) |
| 8 | **Family accounts + 8 languages**: owner / guardian / viewer, invite codes, Kannada, Hindi, Tamil, Telugu, Malayalam, Marathi, Urdu, English | Header language picker; Family & device tab |

---

## 3. Demo script (under 5 minutes)

| Time | Do | Say |
|---|---|---|
| 0:00 | Show the home screen (3 elders: SOS, Alert, OK) | "Three elders in Bengaluru. One fell, one is slowly getting worse, one is fine. Families see this on any phone." |
| 0:30 | Open **Lakshmi → Trends → 7 days** | "We learn each person's own normal. Her decline started about 4 days ago. Marker 1 is the moment we first noticed her resting pulse creeping up; marker 3 is when it became a heart-strain pattern." |
| 1:30 | **Overview**: banner reasons + AI panel | "Every alert says why. The AI is a per-person Isolation Forest; a change has to last before we alert. It is an early warning, not a diagnosis." |
| 2:15 | Switch to **BenchTwin**: ESP32 band running, bridge panel counting readings | "This is our band in a simulator. Each reading carries a boot id and a sequence number. Sent twice, stored once." |
| 3:00 | In BenchTwin, **hold the SOS button 2 s** (or tilt the GY-87 for a fall) | — |
| 3:15 | Back to the app: red toast, elder turns **SOS**, Alerts shows it | "The family's phone shows it within seconds. The band also SMSes and calls them directly." |
| 3:45 | **Shankar → Map** | "Shankar has dementia. He left home at night 3 times this week. Dashed = position estimated without GPS." |
| 4:15 | Switch language to **ಕನ್ನಡ**, then **Family & device** invite code | "Any family member joins with a code, in their own language." |
| 4:45 | Close | "₹4,999 band, no smartphone needed for the elder. Next: a clinical pilot with Nitte." |

**Backup:** record this run on Friday (screen recorder, 1080p). If the internet or BenchTwin fails, play the video.

---

## 4. Why these AI methods (jury question "why that model")

| Choice | Why | Guide tip it follows |
|---|---|---|
| Rolling **median / MAD baseline per person, per time of day** | Robust to outliers; 3 am is never compared with 6 pm | "Start simple: a rolling average and standard deviation per person" |
| **CUSUM** with each hour capped at ±3σ; alert only after ≥ 6 h | One spike can't raise an alert; a real drift can't hide | "Keep false alarms low, by needing a change to last" |
| **Isolation Forest**, per person, fine-tuned from a population model | No labelled disease data needed; trains in < 1 s on a CPU; looks at 7 signals together | "Then try Isolation Forest as a step up" |
| **Simplified NEWS2** (pulse + SpO2) | Hospital early-warning score: absolute danger from day one, before a baseline exists | — |
| **Family feedback** (Useful / False alarm) | Each person's sensitivity learns from their family; safety alerts are never relaxed | Too many alerts |
| **Gemini** AI review (optional) | Second opinion on the engine's de-identified numbers. JSON schema output, every number checked against the input, can only raise green to watch. A language model alone can invent findings, so it never decides SOS or red | Stretch: "a language model … plain-language summary" |
| Gemini **per-person tuning** + Vertex AI fine-tuning | Family feedback on past alerts goes into each request (works with an API key); `train.py gemini-dataset` / `gemini-tune` for real weight tuning | "Learns the person's normal" |

Results on synthetic personas (`python train.py evaluate`): stable elder 0 alert-days out of 14 (Wilson 95 % CI 0–22 %); Lakshmi's change caught ≈ 2 days after onset; Shankar's wandering caught the first night. Synthetic only: this shows the software works as designed, not clinical accuracy.

---

## 5. What is real and what is mocked (say this to the jury)

| Real, working live | Mocked or simulated |
|---|---|
| Server, AI engine, database, alerts, family app, accounts, languages | Elder histories are **synthetic** personas (labelled DEMO in the app) |
| 8-part ESP32 simulation sketch running in BenchTwin; NN2 readings reach the app | BenchTwin has no pulse-oximeter part: two knobs stand in for pulse and SpO2 |
| Bridge with duplicate-free, confirmed delivery | BenchTwin's free tier has no internet, so the bridge carries readings instead of Wi-Fi/SIM |
| Fall, SOS, wandering logic in firmware | SMS/calls are not in the simulation (the server alerts the family); the real band's sketch sends them through the SIM800L |
| Isolation Forest, CUSUM, NEWS2 on real computations | Gemini / Claude are off by default (no API key in the demo); with `GEMINI_API_KEY` the review runs live. Tests use a mocked Gemini; the demo dataset for tuning is synthetic |

No real patient data is used anywhere.

---

## 6. Diagrams

One page each, in [`docs/diagrams/`](diagrams/) (Mermaid, renders on GitHub):

- [System architecture](diagrams/architecture.md)
- [Data flow](diagrams/data-flow.md)
- [User workflow](diagrams/user-workflow.md)

### Schematics
Wiring tables and pin maps: [guide §5](00-BENCHTWIN-BUILD-GUIDE.md#5-build-it-in-benchtwin-step-by-step) (8-part simulation bench) and the ESP32 pin block at the top of [`nammanaadi_esp32.ino`](../firmware/nammanaadi_esp32/nammanaadi_esp32.ino). For the deck, export the schematic from BenchTwin (it exports a KiCad netlist, a parts list and a project report PDF) and the band drawing [watch-design.svg](../hardware/watch-design.svg).

---

## 7. Submission checklist

| Item | Status |
|---|---|
| Working prototype, ≥ 5 features end to end | ✅ 8 features (section 2) |
| System architecture diagram | ✅ [diagrams/architecture.md](diagrams/architecture.md) |
| Data flow diagram | ✅ [diagrams/data-flow.md](diagrams/data-flow.md) |
| Schematics and user workflow | ✅ [../hardware/README.md](../hardware/README.md) + [diagrams/user-workflow.md](diagrams/user-workflow.md) (export the BenchTwin schematic for the deck) |
| Pitch deck from the template | ⬜ team: use sections 1, 3, 4, 5 and [02-FINAL-PRODUCT.md](02-FINAL-PRODUCT.md) for numbers |
| Backup demo video | ⬜ team: record section 3 |
| LMS steps 1–3 for every member | ⬜ team |
| Code on GitHub | ✅ this repository |
| Credits in the deck | Open-source: FastAPI, scikit-learn, NumPy, Chart.js, Leaflet + OpenStreetMap, TinyGPSPlus, MPU6050_light, DallasTemperature, U8g2; BenchTwin simulator; research papers in [05 §C5](05-FORMULAS-AND-STATISTICS.md) |
