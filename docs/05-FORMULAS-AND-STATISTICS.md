# NammaNaadi — Formulas and Statistical Analysis

Every formula the system uses, where it runs, and the exact numbers in the code. Thresholds marked **demo** are settings we froze before testing; they are not clinically validated cut-offs.

Code: wrist = [`firmware/nammanaadi/nammanaadi.ino`](../firmware/nammanaadi/nammanaadi.ino) · server = [`platform/app/engine.py`](../platform/app/engine.py), [`features.py`](../platform/app/features.py), [`models.py`](../platform/app/models.py) · evaluation = [`platform/train.py`](../platform/train.py)

---

## Part A — On the wrist (deterministic, no AI)

### A1. Pulse (heart rate)
| | Formula |
|---|---|
| Beat-to-beat interval | `IBI_i = t_beat(i) − t_beat(i−1)` (ms), accepted only if 300 ≤ IBI ≤ 1500 ms (40–200 bpm) |
| Instant rate | `HR_i = 60000 / IBI_i` |
| Smoothed rate | `HR = 0.8·HR_prev + 0.2·HR_i` (exponential smoothing) |
| No skin contact | IR DC < 50 000 counts ⇒ HR = SpO2 = 0 (sent as "no data", never as "normal") |

### A2. Blood oxygen (SpO2)
| | Formula |
|---|---|
| DC (baseline light) | `DC = DC + 0.02·(x − DC)` for red and IR |
| AC (pulsatile part) | `AC = AC + 0.02·(|x − DC| − AC)` |
| Ratio of ratios | `R = (AC_red / DC_red) / (AC_ir / DC_ir)` |
| SpO2 | `SpO2 ≈ 110 − 25·R`, clipped to 70–100 % — **must be calibrated against a clinical oximeter** |

### A3. Steps and dead reckoning (GPS lost)
| | Formula |
|---|---|
| Acceleration magnitude | `a = √(ax² + ay² + az²)` (g) |
| Step | `a` rises above 1.15 g, then falls below 1.0 g; ≥ 300 ms after the last step |
| Step length (Weinberg) | `L = K · (a_max − a_min)^(1/4)`, a in m/s², K = 0.35 (per person; cloud can re-calibrate), L clipped 0.2–0.9 m |
| Tilt-compensated heading | `X_h = m_x cos θ + m_z sin θ`, `Y_h = m_x sin φ sin θ + m_y cos φ − m_z sin φ cos θ`, `ψ_mag = atan2(Y_h, X_h) + declination` (Bengaluru ≈ −1.5°) |
| Heading filter | `ψ = ψ + 0.02 · wrap(ψ_mag − ψ)` (complementary filter); gyro-only fallback |
| Position | `N += L cos ψ`, `E += L sin ψ`; `lat = lat₀ + N/110540`, `lon = lon₀ + E/(111320 cos lat₀)` |
| Error radius | `err = 5 m + 0.05 × distance walked since last GPS fix` |

### A4. Geofence (dementia wandering)
| | Formula |
|---|---|
| Distance from home | `x = Δlon · cos(mean lat) · 111320`, `y = Δlat · 110540`, `d = √(x² + y²)` (m; equirectangular, accurate < 50 km) |
| Effective radius | `r = R` by day; `r = R/2` from 22:00 to 06:00 IST (IST = UTC + 5:30) |
| Leave | `d > r` for 3 consecutive seconds |
| Return | `d < 0.8·r` for 10 consecutive seconds (hysteresis stops flapping at the boundary) |

### A5. Fall detection (state machine)
| State | Condition to move on |
|---|---|
| Idle | `a < 0.5 g` ⇒ free fall; or `a > 3.0 g` ⇒ impact (slip falls) |
| Free fall | `a > 2.5 g` within 1 s ⇒ impact; else back to idle |
| Impact | wait 1.5 s |
| Lying still | `|a − 1| ≤ 0.35 g` and posture changed: `cos α = (g_now · g_before) / (|g_now||g_before|) < 0.707` (> 45°) for 5 s, or still for 10 s |
| Countdown | 30 s buzzer + vibration; button press cancels; else SOS |

### A6. Instant safety thresholds (wrist, demo)
| Rule | Condition | Repeat limit |
|---|---|---|
| Low oxygen | SpO2 < 90 % for 2 min | once per 30 min |
| Abnormal resting pulse | resting (no step for 60 s) and HR > 120 or < 45 for 2 min | once per 30 min |
| High skin temperature | skin temp ≥ `FEVER_SKIN_C` (37.5 °C, tune per person) | once per 6 h |

---

## Part B — On the server (personal baseline + AI)

### B1. Data quality gate
| | Formula |
|---|---|
| Expected readings in 6 h | `n_exp = 6·3600 / median(Δt)` (Δt = time between recent readings) |
| Coverage | `coverage = n_valid_pulse / n_exp`, capped at 1 |
| Insufficient data | `coverage < 0.4` (unless an SOS / red finding exists), or no data for 2 h |

### B2. Robust personal baseline
Baseline window = readings from **15 days ago to 1 day ago** (the last 24 h is never part of "normal").

| | Formula |
|---|---|
| Robust centre | `median(x)` |
| Robust spread | `σ̂ = 1.4826 · median(|x − median(x)|)` (equals the SD for normal data, ignores outliers) |
| Spread floor | `σ̂ = max(σ̂, floor)`: pulse 2 bpm, SpO2 0.7 %, skin temp 0.15 °C, steps 5, distance 20 m |
| Time-of-day baseline | usual value `u_k = median` of baseline readings in IST bin `k = ⌊hour/3⌋` (8 bins); bins with < 10 readings use the overall median |
| Residual | `e = x − u_{bin(x)}` |
| Resting pulse | only readings with < 20 steps in that 15-min interval |

### B3. Deviation score (z)
`z = median(e_recent − median(e_baseline)) / σ̂_e`, recent = last 6 h.

### B4. Slow drift
Hourly series `z_h` = median residual in hour h ÷ σ̂_e, over the last 72 h.

| | Formula | Setting |
|---|---|---|
| EWMA | `S_t = λ·z_t + (1 − λ)·S_{t−1}` | λ = 0.2 |
| Robust CUSUM (rise) | `C⁺_t = max(0, C⁺_{t−1} + clip(z_t, −3, 3) − k)` | k = 0.5, alarm h = 5 |
| Robust CUSUM (fall, SpO2) | `C⁻_t = max(0, C⁻_{t−1} − clip(z_t, −3, 3) − k)` | same |
| Drift finding | `C > h` for ≥ 6 consecutive hours | demo |

The ±3 cap means a single spike can add at most 2.5 to C, so it can never reach h = 5 alone (tested).

### B5. Early-warning score (simplified NEWS2, Royal College of Physicians 2017)
On the median of the last 30 minutes. Only the two parameters a wrist measures reliably:

| Points | 3 | 2 | 1 | 0 | 1 | 2 | 3 |
|---|---|---|---|---|---|---|---|
| Pulse (bpm) | ≤ 40 | — | 41–50 | 51–90 | 91–110 | 111–130 | ≥ 131 |
| SpO2 (%) | ≤ 91 | 92–93 | 94–95 | ≥ 96 | | | |

Score ≥ 5 ⇒ red; 3–4 ⇒ yellow. (Full NEWS2 also uses breathing rate, BP, temperature and consciousness; the final band adds breathing rate.)

### B6. AI anomaly model
**Features** (all person-normalised, so a model learned on many people works for a new person):

| Feature | Formula |
|---|---|
| `hr_dev_z`, `spo2_dev_z`, `temp_dev_z` | time-of-day residual ÷ σ̂, clipped to ±8 |
| `log_steps` | `ln(1 + steps)` |
| `log_dist_over_radius` | `ln(1 + distance_from_home / safe_radius)` |
| `hour_sin`, `hour_cos` | `sin(2π·h/24)`, `cos(2π·h/24)`, h = IST hour |

**Isolation Forest** (Liu, Ting & Zhou 2008): anomaly score `s(x) = 2^(−E[h(x)] / c(n))`, where `h(x)` is the path length to isolate x in a random tree and `c(n) = 2H(n−1) − 2(n−1)/n` (H = harmonic number). Short paths = unusual. The code uses scikit-learn's `decision_function(x) = −s(x) − offset`, where `offset` is set so that 3 % of the person's own baseline is flagged (contamination 0.03).

| | Formula |
|---|---|
| Flag a reading | `decision(x) < m`, `m = 0.05 · (sensitivity − 1)` |
| Reported score (0–1) | `clip(0.5 − decision(x), 0, 1)` |
| AI finding | fraction of last-6-h readings flagged ≥ 0.5 ⇒ yellow |

### B7. Pathway signatures (demo thresholds)
| Finding | Level | Rule |
|---|---|---|
| Heart strain | red | `z_hr > 2` **and** steps ratio < 0.7 |
| Breathing | red | `z_spo2 < −2.5` **and** `z_hr > 1.5` |
| Oxygen low | yellow | `z_spo2 < −2.5 / sensitivity` |
| Possible infection | red | `z_temp > 2.5` **and** `z_hr > 2` |
| Skin temp up | yellow | `z_temp > 3 / sensitivity` |
| Pulse / oxygen drift | yellow | CUSUM above 5 for ≥ 6 h |
| Mobility decline | yellow | steps ratio < 0.6 |
| Outside safe zone now | red | latest distance > radius |
| Night wandering | red / yellow | outside at 22:00–06:00 on ≥ 2 / 1 of the last 7 nights |
| Device events | SOS / red / yellow | fall, SOS button = SOS; left zone, low SpO2, abnormal pulse = red; skin temp = yellow |

Steps ratio = `(steps in last 3 days / 3) ÷ (baseline steps / baseline days)`.

### B8. Overall state and concern score
| | Formula |
|---|---|
| State | highest level among findings: SOS > red > yellow > green; "insufficient" if B1 applies |
| Concern score (0–100) | `min(100, 12·NEWS2 + 25·(#red + #SOS) + 8·#yellow + 30·AI_fraction_6h)` |
| Alert de-duplication | same finding not repeated within 30 min (SOS), 6 h (red), 24 h (yellow) |

### B9. Learning from family feedback
| | Formula |
|---|---|
| Sensitivity | `s = clip((useful + 2) / (false_alarms + 2), 0.5, 2)` (Beta-style smoothing, prior 2 : 2) |
| Effect | yellow z-thresholds ÷ s; AI flag margin `0.05·(s − 1)` |
| Never affected | SOS and red rules — feedback cannot silence safety alerts |

---

## Part C — Statistical evaluation

### C1. What we measure
| Metric | Formula | Why |
|---|---|---|
| Event sensitivity (recall) | `TP_events / all_events` | Share of real deteriorations caught |
| Positive predictive value | `TP_alerts / all_alerts` | Share of alerts that were real |
| False alerts per person-week | `false_alerts / (person-days / 7)` | What families feel; drives alert fatigue |
| Lead time | `t_event − t_first_alert` (days) | How early the warning came |
| Detection delay | `t_first_alert − t_change_onset` | For injected / known changes |
| Coverage | `valid readings / expected readings` | Abstention is reported, not hidden |
| Calibration (once probabilities exist) | reliability curve, Brier score `mean((p − y)²)` | Do "70 %" risks happen 70 % of the time? |
| Ranking | PR-AUC (preferred over ROC-AUC for rare events) | Events are rare |

### C2. Confidence intervals
| | Formula |
|---|---|
| Proportion (sensitivity, PPV, false-alert-day rate) | **Wilson 95 % interval**: `(p + z²/2n ± z·√(p(1−p)/n + z²/4n²)) / (1 + z²/n)`, z = 1.96 |
| Rates and lead times | Person-level bootstrap: resample people (not readings) 2,000 times, take the 2.5th–97.5th percentiles |

### C3. Rules that keep results honest
1. **Split by person and by time**, never randomly by reading (neighbouring readings are almost identical).
2. **Freeze thresholds before scoring** the test set; report them with the results.
3. **Always report denominators** (events, people, person-weeks).
4. Report **per subgroup**: age band, sex, skin tone (affects optical sensors), device, site, urban/rural.
5. **Synthetic results show the software reacts; they never show clinical accuracy.**

### C4. Current replay result (synthetic personas, `python train.py evaluate`)
| Persona | Story | Result |
|---|---|---|
| Ramesh | Stable 21 days | 0 / 14 days with any alert (Wilson 95 % CI 0–22 %) |
| Lakshmi | Pulse up, steps and SpO2 down from day −4 | First matching alert at day −2 ⇒ detection delay ≈ 2 days; no red before onset |
| Shankar | Night wandering from day −5.5, fall today | First alert day −5 ⇒ delay ≈ 0.5 day; SOS today |

Synthetic only — it checks that the code reacts as designed.

### C5. Evidence used for design choices
| Source | Number we rely on | How we use it |
|---|---|---|
| Arpaia et al. 2022, *Sensors* 22:536 | LSTM autoencoder on HR/SpO2/BP: accuracy 0.93, TPR 0.94, AUC 0.81 (5 people, 30 days) | Personal unsupervised anomaly detection works with small data; ours uses Isolation Forest (needs no GPU, trains in < 1 s) |
| Jafleh et al. 2024, *Cureus* | Wrist AF alerts 84 % concordant; ECG patch PPV 98.2 % (≥ 65 y: 97.0 %); SpO2 telemonitoring adherence 78.7 % | AF needs ECG confirmation (Care model); adherence matters, hence screenless 24 × 7 band |
| Yu et al. 2022, *MIS Quarterly* | Multi-source multi-task model, AUC 0.881 (Parkinson's case study) | Separate pathway "heads" on one shared feature set |
| AnomalyDetect (Bogu & Snyder) | Resting HR = HR with < 2 steps in 12 min; 744-h baseline; red if anomalies > 5 h / 24 h | Resting-pulse filter, lagged baseline, persistence before alerting |
| Royal College of Physicians 2017 | NEWS2 bands | B5 |
