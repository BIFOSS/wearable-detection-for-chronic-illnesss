# NammaNaadi Platform — server, AI engine and family app

The server side of NammaNaadi. It covers all four parts of the PS2 brief:

| PS2 asks for | Platform answer |
|---|---|
| **Personal baseline** | 14-day lagged baseline per elder, robust median / MAD, **per time of day** (3-hour IST bins) so 3 am is never compared with 6 pm |
| **Anomaly detection** | Robust z-score + EWMA + robust CUSUM (slow drift) + **AI: Isolation Forest trained only on that person's own normal days** + simplified NEWS2 |
| **Early alerts to users and caregivers** | SOS / red / yellow alerts with the reason, live push to every family member's phone (in-app + browser notification + vibration), optional SMS/WhatsApp webhook |
| **Simple health dashboard** | One responsive web app for phone, tablet and laptop. Installable as an app (PWA). 8 languages: English, ಕನ್ನಡ, हिन्दी, தமிழ், తెలుగు, മലയാളം, मराठी, اردو |

Every family member has their **own account**. One elder can have many guardians (son, daughter, carer) and read-only viewers (family doctor, ASHA worker).

---

## 1. Run it (5 minutes)

```powershell
cd platform
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python simulate.py seed
.venv\Scripts\python train.py population
Copy-Item .env.example .env
.venv\Scripts\python run.py
```

Open http://localhost:8000. Log in with the demo account that `simulate.py seed` prints: `demo@example.com` / `demo-pass-2026` (local demo only).

The demo has 3 **synthetic** elders in Bengaluru:

| Elder | Story | What the platform shows |
|---|---|---|
| Ramesh, 72, hypertension | Normal 21 days | **OK** |
| Lakshmi, 78, heart failure + diabetes | Last 4 days: resting pulse up, steps down 43 %, SpO2 drifting down | **Alert**: heart-strain pattern, pulse and oxygen drift (CUSUM), activity down |
| Shankar, 81, Alzheimer's | Left home at night 3 times this week (part of it without GPS), fall 20 min ago | **SOS**: fall + night wandering, path on the map |

Live demo while the server runs (second terminal):

```powershell
.venv\Scripts\python simulate.py event fall --elder Ramesh
```

```powershell
.venv\Scripts\python simulate.py event wander --elder Lakshmi
```

```powershell
.venv\Scripts\python simulate.py live
```

Within a few seconds every logged-in phone shows the SOS card, a red toast and a notification.

Tests:

```powershell
.venv\Scripts\python -m pytest -q tests
```

---

## 2. Architecture

```text
 Wrist device (Arduino + SIM800L)                      Family phones / laptops
        │  HTTP GET every 15 min (ThingSpeak format)             ▲  HTTPS, cookie session
        ▼                                                         │  poll every 15 s
 ┌───────────────────────── FastAPI server ─────────────────────────────────────┐
 │ /api/update  ──► readings + rollups on the elder's SHARD ──► job queue ──►   │
 │                  AI ENGINE (rules + personal model + optional Claude wording) │
 │   (device key)                                     ▲                         │
 │                                  every 5 min ──────┘ (also catches silence)  │
 │ /api/auth/*  accounts, sessions      /api/elders/*  data, roles, invites     │
 │ /  static PWA (HTML + JS, Chart.js, Leaflet/OpenStreetMap)                   │
 └──────────────────────────────────────────────────────────────────────────────┘
                     optional NN_SMS_WEBHOOK ──► SMS / WhatsApp gateway
```

| File | Job |
|---|---|
| `app/main.py` | API routes, device ingest, background worker + 5-minute ticker, serves the app |
| `app/engine.py` | The AI engine (below) |
| `app/auth.py` | PBKDF2 password hashes, HttpOnly session cookies, role checks on every elder route |
| `app/db.py` | **Sharded storage**: `global.db` + `shard_XX.db` by elder, per-shard write locks, rollups ([docs/06](../docs/06-DATA-AND-SHARDING.md)) |
| `app/features.py` | Person-normalised features shared by engine, models and training |
| `app/models.py` | Pluggable anomaly model: built-in Isolation Forest (fine-tuned from a population model) or any model API ([docs/07](../docs/07-MODELS-AND-TRAINING.md)) |
| `app/explain.py` | Family message: template, Gemini (`NN_LLM=gemini`) or Claude (`NN_LLM=claude`) |
| `app/gemini.py` | Gemini client (API key or Vertex AI); every failure falls back |
| `app/ai_review.py` | Gemini second opinion: de-identified input, JSON schema, grounding check, hybrid rule |
| `app/notify.py` | Alert delivery: log + optional SMS/WhatsApp webhook |
| `app/static/` | The family app: `index.html`, `app.js`, `style.css`, `sw.js`, manifest |
| `simulate.py` | Synthetic personas, live stream, single events |
| `train.py` | `population` (train), `export` (dataset), `evaluate` (replay metrics), `stats` (rows per shard) |
| `tests/test_platform.py` | 13 tests: statistics, shards, rollups, fine-tuning, API fallback, access control, accounts, login limit, Claude path (mocked) |

Formulas and statistics: [docs/05-FORMULAS-AND-STATISTICS.md](../docs/05-FORMULAS-AND-STATISTICS.md).

### Accounts
Every person (son, daughter, carer, doctor) registers with their own email and password and gets their own dashboard of only the elders they were invited to. **My account** (👤): name, mobile, language, change password (signs out other devices), sign out on all devices. Login is locked for 15 minutes after 5 failed attempts per email or IP.

### Device ingest
`GET or POST /api/update?api_key=<device key>&field1=..&field8=..[&created_at=ISO]` — the same format as ThingSpeak, so the firmware only changes two lines:

```c
#define CLOUD_URL     "http://<your-server>/api/update"
#define TS_WRITE_KEY  "<device key shown in the app>"
```

Fields: 1 pulse, 2 SpO2, 3 skin temp, 4 steps in the period, 5 lat, 6 lon, 7 distance from home, 8 status (`1` outside safe zone, `2` fall, `3` SOS, `4` low SpO2, `5` abnormal pulse, `6` high skin temp, `+10` position from dead reckoning). Queued offline readings keep their real time through `created_at`.

---

## 3. The AI engine (`app/engine.py`)

Runs after every upload (debounced) and every 5 minutes for every elder.

| Step | Method | Why |
|---|---|---|
| 1. Quality gate | Coverage of expected readings in the last 6 h; no data for 2 h | Says **"insufficient data"**, never a false "all clear" |
| 2. Device events | Status codes from the wrist in the last 30 min | Fall / SOS / wandering show instantly |
| 3. Early-warning score | NEWS2 points for pulse + SpO2 (Royal College of Physicians 2017) | Absolute danger, works from day 1 |
| 4. Personal baseline | Median and 1.4826 × MAD per 3-hour time-of-day bin, last 14 days, excluding the last 24 h; resting pulse only (steps < 20) | "Normal **for this person, at this time of day**" |
| 5. Deviation | `z = median(recent − usual_at_that_hour) / MAD` for pulse, SpO2, skin temp | Robust to outliers |
| 6. Slow drift | EWMA (λ 0.2) and one-sided CUSUM (k 0.5, h 5) on hourly z, each hour capped at ±3σ | Catches days-long creep; one spike cannot fake a drift (tested) |
| 7. **AI model** | **Isolation Forest** (150 trees) per elder, retrained daily on that elder's baseline only. Features: pulse, SpO2, skin temp, log steps, log distance from home, time of day (sin/cos). Output: % of last 6 h / 24 h the model finds unusual + top contributing signals | Multivariate patterns no single threshold sees; no labelled disease data needed |
| 8. Pathway signatures | Heart strain (resting pulse z > 2 and steps < 70 % of usual), breathing (SpO2 z < −2.5 and pulse z > 1.5), infection (temp z > 2.5 and pulse z > 2), mobility decline (steps < 60 %), **dementia**: outside safe zone now, night exits (10 pm–6 am IST) on ≥ 2 of the last 7 nights | Each alert names the pattern and the numbers behind it |
| 9. State + alerts | Worst signal wins: SOS > red > yellow > green; alerts de-duplicated (SOS 30 min, red 6 h, yellow 24 h) | No alert storms |

Learning phase: personal analytics start after ~2 days of data (200 readings). Safety alerts work from the first reading.

All wording is non-diagnostic: *"sustained change from this person's own normal — talk to a doctor"*.

---

## 4. The family app

| Screen | What it shows |
|---|---|
| **Your elders** | One card per elder, sorted SOS → Alert → Watch → OK; pulse, SpO2, skin temp, distance from home, last data time, open alerts |
| **Overview** | Big status banner with every reason; vitals vs "usual" range; AI panel (model, % unusual, z-scores, CUSUM, NEWS2, concern score); wandering panel (night exits, time outside, furthest distance) |
| **Trends** | Pulse, SpO2, skin temp with the usual-range band; steps per hour; 24 h / 3 / 7 / 14 days |
| **Map** | Home, safe-zone circle, path (solid = GPS, dashed = estimated without GPS), last position with a Google Maps link |
| **Alerts** | Timeline with reasons; "I've seen it" records who acknowledged it |
| **Family & device** | Members and roles, invite codes, home / safe zone / conditions (with "use my current location"), device key + firmware lines, rotate key, delete all data |

Roles: **owner** (created the profile: everything), **guardian** (alerts, settings, acknowledge, invite viewers), **viewer** (read-only, never sees phone numbers or the device key).

Works on any screen: mobile-first layout, large touch targets, light and dark themes, **installable** ("Add to Home screen") with an offline app shell. Language picker with 8 languages (English, Kannada, Hindi, Tamil, Telugu, Malayalam, Marathi, Urdu with right-to-left layout), saved per person. Strings live in `app/static/i18n.js`; add a language by adding one block there and its code to `MePatch.lang` in `main.py`. Non-English strings are first drafts: get a native speaker to review each language before release. Alert details and the family message from the engine are still English; `app/explain.py` already accepts all 8 language codes for Claude-written messages, but the engine does not yet generate one per viewer language.

---

## 5. Deploy

**Docker (any VM, e.g. AWS ap-south-2 Hyderabad / Mumbai for data residency):**

```powershell
docker build -t nammanaadi platform
```

```powershell
docker run -d -p 8000:8000 -v nammanaadi-data:/data -e NN_SECURE_COOKIE=1 nammanaadi
```

Put HTTPS in front (Caddy, nginx or the cloud load balancer). The family app must be served over HTTPS for install and notifications to work on phones.

**Device traffic:** the SIM800L cannot do modern HTTPS, so the `/api/update` route must also be reachable over plain HTTP. Protect it with the per-device key (rotate from the app) and keep only that path on HTTP.

| Setting (env var) | Default | Use |
|---|---|---|
| `NN_HOST` / `NN_PORT` / `NN_RELOAD` | `127.0.0.1` / `8000` / `0` | Server address for `run.py` |
| `NN_DATA_DIR` | `platform/data` | Folder for `global.db` and `shard_XX.db` |
| `NN_SHARDS` | `4` | Number of shards for new elders |
| `NN_MODEL` | `builtin` | `http` to use an external model (`NN_MODEL_URL`, `NN_MODEL_KEY`, `NN_MODEL_TIMEOUT`) |
| `NN_MODEL_DIR` | `platform/models` | Where `population.joblib` is saved |
| `NN_LLM` | `off` | `claude` for Claude-written family messages (install `requirements-claude.txt`; `NN_LLM_MODEL`, default `claude-opus-5-5`) |
| `NN_SECURE_COOKIE` | `0` | Set `1` behind HTTPS |
| `NN_ENGINE_PERIOD` | `300` | Seconds between full engine runs |
| `NN_SMS_WEBHOOK` | empty | HTTPS endpoint receiving `{"to","message"}` for SOS/red alerts |

---

## 6. Limits

- **Synthetic data.** The personas show that the software reacts correctly. They do not show clinical accuracy. Real validation needs a clinical study (e.g. with Nitte).
- Thresholds (z > 2, CUSUM 5, 200 readings, NEWS2 bands on two parameters) are **demo settings**, frozen before testing, not validated cut-offs.
- Skin temperature is not body temperature; only its change from the person's own normal is used.
- Sharded SQLite on one server is fine for a pilot (hundreds to a few thousand devices). Beyond that: PostgreSQL + Citus with the same `elder_id` shard key, a message queue for ingest and a separate engine worker pool ([docs/06](../docs/06-DATA-AND-SHARDING.md)).
- Before any real patient data: consent flow, DPDP Act review, Indian hosting, audit logs, backups.
