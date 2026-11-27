# NammaNaadi — Wearable Early Warning for Elders with Chronic Illness

> *Namma Naadi* (ನಮ್ಮ ನಾಡಿ) = "our pulse".
> **Build4Karnataka, Mangaluru Ed. 02 · PS 2: Wearable-Based Early Warning System** · Partner: Nitte Pharma Innovation Centre

**Problem:** elderly people with chronic illness in Karnataka show small changes in pulse, oxygen, activity and movement days before an emergency. Families find out too late: after a fall, after a parent with dementia has wandered off at night, or at the hospital.

**Solution:**
- **The band:** a phone-free wrist band that sends an SOS and wandering alerts by itself.
- **The server:** an AI engine that learns each person's own normal pattern and warns the family about a lasting change, with the reason in plain words.
- **The family app:** works on any phone or laptop, in 8 Indian languages.

It is an early warning, not a diagnosis.

---

## PS 2 brief: how it is covered

| The brief asks for | NammaNaadi |
|---|---|
| **Personal baseline** | Each elder's usual range by time of day, from their last 14 days |
| **Anomaly detection** | Lasting-change tests (CUSUM, ≥ 6 h) + per-person **Isolation Forest**, fine-tuned from a population model + optional **Gemini** second opinion |
| **Early alerts to users and caregivers** | Band: buzzer, vibration, SMS and calls. App: SOS / red / watch alerts that say why, to every family member |
| **Simple health dashboard** | Status in plain words, trends with the usual range, a "first noticed" timeline, a map, and alerts |

## Features working end to end

1. **Personal baseline:** the usual range for each elder.
2. **Anomaly detection with few false alarms:** a change must last before it raises an alert.
3. **"First noticed" timeline:** shows the moment the system first spotted a change.
4. **Explained alerts:** every alert says what changed, by how much, and over what period.
5. **Fall detection and SOS:** SMS and calls to family, plus a live alert in the app.
6. **Alzheimer's wandering:** a safe zone that shrinks at night, a live map, and location without GPS.
7. **Reliable device link:** each reading is stored once, with no duplicates and no loss.
8. **Family accounts:** roles and invite codes, in 8 languages.

5-minute demo script, judging criteria map and what is simulated: **[docs/09-SUBMISSION.md](docs/09-SUBMISSION.md)**.

## Diagrams
[System architecture](docs/diagrams/architecture.md) · [Data flow](docs/diagrams/data-flow.md) · [User workflow](docs/diagrams/user-workflow.md) · [Schematics and wiring](hardware/README.md)

---

## Quick start (Windows PowerShell)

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

```powershell
.venv\Scripts\python simulate.py seed
```

```powershell
.venv\Scripts\python train.py population
```

```powershell
.venv\Scripts\python run.py
```

Optional, Gemini AI review: `.venv\Scripts\python -m pip install -r requirements-gemini.txt`, then set `NN_LLM=gemini` and `GEMINI_API_KEY=` in `platform/.env` ([how it works](docs/07-MODELS-AND-TRAINING.md#5-google-gemini-ai-review-family-messages-and-fine-tuning)).

Open http://localhost:8000 and log in with the demo account `demo@example.com` / `demo-pass-2026`. It has synthetic data only.

Run the band in the simulator: [docs/00-BENCHTWIN-BUILD-GUIDE.md](docs/00-BENCHTWIN-BUILD-GUIDE.md) (§5 wiring, §6.1 sending BenchTwin data to the app).

Tests:

```powershell
.venv\Scripts\python -m pytest -q tests
```

---

## Repository structure

```text
├── README.md                  this page
├── docs/
│   ├── 00-BENCHTWIN-BUILD-GUIDE.md   build and test the band in BenchTwin
│   ├── 00-RESEARCH-DESIGN.md         research-based system design
│   ├── 01-PROTOTYPE.md               what the current prototype uses
│   ├── 02-FINAL-PRODUCT.md           final band: chips, models, cost, roadmap
│   ├── 03-WATCH-DESIGN.md            screenless band design
│   ├── 04-SIM-ESIM.md                eSIM vs physical SIM
│   ├── 05-FORMULAS-AND-STATISTICS.md every formula, thresholds, evaluation
│   ├── 06-DATA-AND-SHARDING.md       database sharding and low latency
│   ├── 07-MODELS-AND-TRAINING.md     models, fine-tuning, plugging in any model
│   ├── 08-SOFTWARE-AND-HARDWARE.md   complete reference, every setting
│   ├── 09-SUBMISSION.md              judging criteria map, demo script, checklist
│   └── diagrams/                     architecture, data flow, user workflow
├── hardware/                  parts, wiring, schematic exports, band drawing
├── firmware/
│   ├── nammanaadi_sim/        BenchTwin simulation sketch (8 parts)
│   ├── nammanaadi_esp32/      ESP32 sketch for the real band (recommended)
│   └── nammanaadi/            Arduino Uno sketch
├── platform/                  server, AI engine, family app, tests, Dockerfile
│   ├── app/                   FastAPI app, engine, ingest, models, static web app
│   ├── simulate.py            synthetic personas and live events
│   ├── train.py               population model, dataset export, evaluation
│   └── .env.example           every software and hardware setting, explained
├── tools/                     apply_env_to_firmware.py
├── pitch/                     pitch deck and demo video (team adds the final files)
└── research/                  papers, reference projects and credits (links only)
```

## Tech stack

| Layer | Tools |
|---|---|
| Band | ESP32 / Arduino Uno, MPU-6050, HMC5883L, NEO-6M GPS, SIM800L, MAX30102, DS18B20, OLED; simulated in BenchTwin |
| Server | Python, FastAPI, SQLite in shards (PostgreSQL + Citus in production) |
| AI | NumPy, scikit-learn Isolation Forest, CUSUM, EWMA, NEWS2; **Google Gemini** AI review + family messages (fine-tunable on Vertex AI); optional Claude |
| App | HTML, CSS and JavaScript (installable web app), Chart.js, Leaflet + OpenStreetMap |

## What is real and what is simulated
- **Real and working:** the server, AI engine, alerts, accounts and app; the firmware running in BenchTwin; the duplicate-free data link.
- **Simulated:**
  - elder histories are synthetic personas;
  - knobs stand in for the pulse sensor in BenchTwin;
  - SMS and calls are simulated there;
  - Gemini and Claude are off by default (the demo runs without any API key).

No real patient data is used. Details: [docs/09-SUBMISSION.md §5](docs/09-SUBMISSION.md#5-what-is-real-and-what-is-mocked-say-this-to-the-jury).

## Team
| Role (from the build guide) | Name |
|---|---|
| Product lead: problem, feature list, demo script | _add name_ |
| AI and backend: models, APIs, database | _add name_ |
| Frontend: the screens users see | _add name_ |
| Pitch and docs: deck, diagrams, backup video | _add name_ |

## Credits
Papers, reference projects and open-source software: [research/README.md](research/README.md).
