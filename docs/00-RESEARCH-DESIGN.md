# NammaNaadi — Cellular Early-Warning Wearable for Karnataka's Elderly

> *Naadi* (ನಾಡಿ) = pulse. *Namma* = our. "Our pulse, watched over."
> Build4Karnataka · PS2 Wearable-Based Early Warning System · Partner: Nitte Pharma Innovation Centre

---

## 0. One-line pitch

A standalone (no phone needed) 4G + GNSS wrist device that streams **feature summaries** of 7 vital signals to the cloud, where a **two-layer engine** — a clinically validated absolute score (NEWS2-adapted) plus a learned personal baseline — detects the slow drift that precedes the **eight deterioration pathways behind most chronic-disease emergencies in elderly Indians**, and alerts family, caregivers and 108 in Kannada. It keeps tracking location **without GNSS or network**, using train-style dead reckoning.

---

## 1. Problem-statement fit (PS2 checklist)

| PS2 requirement | NammaNaadi answer |
|---|---|
| Personal baseline | Cloud-side 14-day lagged robust baseline (median/MAD), per time-of-day bin, activity-conditioned (HR-over-steps) |
| Anomaly detection | 4 stacked detectors: NEWS2 absolute → robust z → EWMA/CUSUM drift → LSTM autoencoder (multivariate) |
| Early alerts to users & caregivers | 4 tiers (Green/Yellow/Red/SOS): watch haptic → caregiver SMS/WhatsApp/IVR call in Kannada → 108 with live location |
| Simple health dashboard | Caregiver web dashboard: traffic-light card per elder, trend charts vs baseline band, "why this alert" explanation, map |
| Elderly + chronic illness | Disease-pathway modules (Section 3), screenless band with LED ring + Kannada voice ([docs/03-WATCH-DESIGN.md](03-WATCH-DESIGN.md)), one SOS button, no phone pairing, no charging every night |

---

## 2. Core design principles

1. **Edge = physics, cloud = intelligence.** The wrist only does deterministic signal processing (peak detection, step counting, fall threshold). **All AI/learning runs in the cloud.** No edge AI.
2. **Send features, not raw waveforms.** ~100 bytes every 15 min instead of continuous streams → tiny data plan, long battery.
3. **Never silent.** Three-layer connectivity (LTE data → SMS → local FRAM store-and-forward) and three-layer location (GNSS → cell tower → dead reckoning).
4. **Abstain when unsure.** Signal Quality Index (SQI) gate: bad data says "insufficient data", never "healthy".
5. **Early warning, not diagnosis.** Outputs are "sustained change detected — see a doctor", never a disease label.

---

## 3. What it detects — 8 pathways to critical illness

India: non-communicable diseases cause ~62–65% of deaths (ICMR India State-Level Disease Burden). Elderly Indians mostly have multiple conditions at once. Rather than "detect every disease", NammaNaadi watches the **8 physiological pathways** that turn chronic illness into emergencies.

| # | Pathway (chronic condition) | Critical endpoint it prevents | Signals used | Cloud detection logic |
|---|---|---|---|---|
| 1 | **Hypertension** (silent killer) | Stroke, MI, heart failure | PTT-derived BP trend (ECG + PPG), night-time dipping | Rising weekly BP trend; **non-dipping** night pattern (<10% fall) |
| 2 | **Atrial fibrillation** | Cardioembolic stroke (~5× risk) | PPG beat-interval irregularity → 30 s ECG confirm | Irregularity flag on PPG, confirmed by on-demand single-lead ECG strip |
| 3 | **Heart failure** decompensation | Acute HF admission | Resting HR ↑, HRV (RMSSD) ↓, night respiratory rate ↑, activity ↓, SpO2 ↓ | Multi-signal sustained drift over 3–7 days (CUSUM) |
| 4 | **COPD / asthma** exacerbation | Respiratory failure | SpO2 ↓, resp rate ↑, HR ↑, activity ↓, temp | SpO2 baseline shift + RR rise persisting > 48 h |
| 5 | **Sleep apnoea** (OSA, under-diagnosed in India) | Resistant HTN, AF, stroke | Night SpO2 | **ODI** ≥ 15 events/h (moderate) flagged for sleep study |
| 6 | **Diabetes** complications | Silent MI, foot infection, sepsis, hypoglycaemic collapse | HRV decline (cardiac autonomic neuropathy), temp + HR (infection), night tachycardia | Long-term RMSSD slope; infection signature. *No glucose claim without a glucometer* |
| 7 | **Infection / sepsis** (pneumonia, UTI — top killer of elderly) | Septic shock | Temp ↑, HR ↑, RR ↑, SpO2 ↓, activity ↓ | **Home-NEWS2** score ≥ 5 → Red |
| 8 | **Frailty / Parkinsonian decline / falls** | Hip fracture, head injury, lying-on-floor | Gait cadence, step count slope, gait variability, fall event | Fall = immediate SOS; weekly mobility decline = Yellow |

> Diabetes and CKD cannot be *measured* by a wrist sensor. They enter as **risk modifiers** (caregiver profile) that lower alert thresholds, and through their measurable consequences (autonomic neuropathy, infection, fluid overload).

---

## 4. Hardware

### 4.1 Hackathon prototype (Arduino Uno)

**Minimum set. Every part earns its place.**

| Part | Role | Bus / Pins | Why this part |
|---|---|---|---|
| Arduino Uno R3 (ATmega328P) | Sensor hub, DSP, packetiser | — | Event requirement |
| **SIM7600EI** 4G breakout (India bands, nano-SIM slot) | LTE Cat-4 data, SMS, VoLTE call, **built-in GNSS** | SoftwareSerial D7/D8, PWRKEY D4 | One module = cellular **and** GPS → saves a UART and a module. Modem does TLS, not the Uno. India variant covers Jio/Airtel bands (B1/B3/B5/B8/B40/B41) |
| **MAX30102** | PPG: HR, SpO2, HRV, respiratory rate | I2C 0x57 | Red + IR LEDs, 18-bit ADC, built for wrists |
| **AD8232** + 2 electrodes | Single-lead ECG (on-demand 30 s): AF confirm, R-peak for PTT | A0, LO+ D10, LO− D11 | ECG timing + PPG timing = cuffless BP trend |
| **GY-87** 10-DOF (MPU-6050 + HMC5883L/QMC5883L + BMP180) | Accel, gyro, magnetometer, barometer | I2C 0x68 / 0x1E or 0x0D / 0x77, INT D3 | **One board** gives fall detection, steps, heading and floor level for dead reckoning |
| **MAX30205** | Skin temperature ±0.1 °C | I2C 0x48 | Clinical-thermometer-grade accuracy; fever/infection |
| **MB85RC256V** 32 KB FRAM | Offline store-and-forward buffer | I2C 0x50 | No 512 B RAM buffer (SD card would eat 25% of Uno RAM), ~10¹² write cycles, low power |
| 0.96" SSD1306 OLED | Large-digit status | I2C 0x3C | Driven with **U8x8 text mode** (no frame buffer) to save 1 KB RAM |
| SOS push button | Manual emergency | D2 (INT0) | Hardware interrupt, wakes MCU |
| Vibration motor + NPN + buzzer | Alerts | D5 / D6 | Haptic for hearing-impaired elderly |
| Power | 1× 18650 Li-ion → SIM7600 VBAT (2 A peaks, 1000 µF cap) · USB/5 V → Uno · common GND | — | Modem must not share the Uno 5 V regulator |
| BSS138 I2C level shifter | 5 V Uno ↔ 3.3 V sensors | A4/A5 | ATmega reads ≥3.0 V as HIGH; 3.3 V pull-ups are marginal |

**I2C bus: 6 devices, zero address conflicts.** Note: enable MPU-6050 I2C bypass so the Uno sees the magnetometer.

**Uno budget check (2 KB SRAM / 32 KB flash):** SoftwareSerial 64 B + Wire ~160 B + 128 B packet + PDR/state ~150 B + stack ≈ 0.9–1.2 KB. PPG processed as a **streaming** peak detector (no 100-sample arrays). Set modem to `AT+IPR=9600` (SoftwareSerial is unreliable at 115200).

### 4.2 Production watch (chip-level efficiency)

| Function | Chip | Efficiency gain |
|---|---|---|
| Application MCU | **Ambiq Apollo4 Blue Plus** (Cortex-M4F, BLE 5, subthreshold) | µA-per-MHz class, built-in display controller |
| Cellular | **LTE Cat-1 bis** module, India bands, VoLTE (Quectel EG800Q / SIMCom A7672S class) | Single antenna, ~half Cat-4 power, still carries **voice for SOS** (NB-IoT cannot) and works on Jio's LTE-only network |
| GNSS | **Airoha AG3335-class** dual-band L1+L5 with **NavIC** | NavIC = India's own constellation; L5 rejects multipath in Bangalore high-rise canyons |
| Optical + ECG AFE | **MAX86176** (PPG + ECG in one chip) | Same clock for ECG and PPG → precise PTT for BP; one chip instead of two |
| Motion | **Bosch BMI270** + **BMM350** magnetometer | Hardware step counter and any-motion/fall interrupts → MCU sleeps |
| Pressure | **Bosch BMP585** | Floor-level detection (±0.5 m) |
| Temperature | **MAX30208** | ±0.1 °C, wearable variant of MAX30205 |
| SIM | **MFF2 eUICC (eSIM)**, multi-profile | Soldered; see Section 6 |
| Storage | **MX25R6435F** 8 MB ultra-low-power NOR | ~10 days of offline features |
| Power | **nPM1300** PMIC (charger + bucks + fuel gauge) | One chip for all rails |
| Display | **None (screenless band)**: 6-LED status ring + speaker for Kannada voice prompts. *Superseded the earlier memory-in-pixel LCD idea; see [docs/03-WATCH-DESIGN.md](03-WATCH-DESIGN.md)* | Nothing for the elder to read; longer battery; comfortable in sleep |
| UI | 1 SOS button + LRA haptic + speaker (Kannada voice prompts) | Elderly-first |

**Battery estimate (400 mAh, assumptions stated):** modem idle eDRX ~1.5 mA (36 mAh/day) + 96 uplinks × 10 s × 150 mA (40 mAh) + GNSS only when moving, ~2 h × 10 mA (20 mAh) + PPG duty-cycled (7 mAh) + MCU/IMU/LCD (5 mAh) ≈ **110 mAh/day → ~3.5 days**. Charge twice a week. Estimate only; measure on hardware.

---

## 5. Data flow

```text
WRIST (deterministic DSP only)                         CLOUD (all AI)
─────────────────────────────                          ───────────────────────────────────
PPG ─► beat detect ─► HR, RR-intervals, SpO2(R), RR      Ingest (MQTT/TLS) ─► validate, SQI gate
ECG ─► R-peak (on demand) ─► PTT, 30 s strip             ─► time-series DB (per-elder)
IMU ─► steps, cadence, fall FSM, heading                 ─► L1 Home-NEWS2  (absolute danger)
Baro ─► altitude/floor   Temp ─► skin °C                 ─► L2 robust z vs personal baseline
GNSS / cell ID / PDR ─► position                         ─► L3 EWMA + CUSUM (slow drift)
          │                                              ─► L4 LSTM autoencoder (multivariate)
  15-min feature packet (~100 B) + SQI                   ─► L5 pathway signatures (Section 3)
          │                                              ─► L6 explain + tier + route alert
  LTE ─► (fail) SMS ─► (fail) FRAM queue, retry          ─► Dashboard · SMS/WhatsApp/IVR · 108
```

**Immediate on-wrist (no network needed):** fall FSM, SOS button, SpO2 < 88% sustained → local alarm + SMS. These are thresholds, not AI.

### 5.1 Packet (every 15 min, binary, ~100 B)

`device_id, t_start, HR_med, HR_min, HR_max, RMSSD, SpO2_mean, SpO2_min, ODI_count, RR_resp, temp, steps, cadence, PTT_med, posture, lat, lon, pos_src{GNSS|CELL|PDR}, pos_err_m, floor, SQI_ppg, SQI_ecg, battery, flags{fall,sos,irregular}`

**Data use:** 96 packets/day + 2 ECG strips (~15 KB each) ≈ 40 KB/day ≈ **~1.2 MB/month**. Cheapest IoT/M2M plan is enough.

### 5.2 Cloud stack

| Layer | Hackathon | Production (data stays in India — DPDP) |
|---|---|---|
| Broker | HiveMQ Cloud free / Mosquitto | AWS IoT Core, **ap-south-2 Hyderabad** (or Mumbai) |
| Store | TimescaleDB / Supabase Postgres | Amazon Timestream / TimescaleDB |
| Engine | Python FastAPI worker (pandas, scikit-learn, PyTorch) | Containerised workers (ECS/Lambda) |
| Alerts | Twilio / Fast2SMS SMS, WhatsApp Business API | + Kannada IVR call, 108 integration, ABHA-linked record |
| Dashboard | Streamlit or Next.js + Leaflet map | Caregiver app + clinician (Nitte) console |

---

## 6. eSIM vs physical SIM — verdict

> Detailed, customised SIM design (comfort, size, waterproofing, SGP.32 for a screenless band, India setup, life cycle, iSIM path): [docs/04-SIM-ESIM.md](04-SIM-ESIM.md).

| Factor | Physical nano-SIM | eSIM (MFF2 eUICC) |
|---|---|---|
| Waterproofing (IP67/68) | Tray = leak point | Sealed, soldered |
| Elderly usability | Fiddly, can be lost/removed | Nothing to insert |
| Size in a watch | Tray + holder ~ large | ~5×6 mm chip |
| Vibration/fall robustness | Contact can lose seating | Soldered |
| Operator switch (Jio ↔ Airtel) | Field visit | Remote profile swap; dual profile for failover |
| Fleet deployment (NGO / hospital, 1000s units) | Manual per device | Over-the-air provisioning |
| Hackathon availability | Buy today, works with any breakout | Needs eUICC hardware + M2M provisioning partner |
| India regulation | Standard | Allowed (DoT M2M eSIM guidelines) with Indian TSP profiles; M2M connections use 13-digit M2M numbering |

**Verdict:**
- **Product: eSIM wins** — on 6 of 8 factors, including every factor that matters to an elderly user (sealed, nothing to lose, remote operator failover).
- **Hackathon prototype: physical nano-SIM** in the SIM7600EI slot (Jio or Airtel data SIM). Say this openly: "prototype uses a SIM slot; production uses a soldered multi-profile eSIM."
- Operator note: Jio is LTE-only (VoLTE) → module **must** support LTE + VoLTE; 2G modules (SIM800L) are a dead end in India.

---

## 7. Location without network — "train-in-the-forest" mode

A train in a forest knows where it is from **wheel odometry** (distance), **gyro** (heading), **track geometry** (it can only be on the rails) and **balises** (fixed trackside beacons that reset error). NammaNaadi copies each piece:

| Train | NammaNaadi |
|---|---|
| Wheel tachometer (distance) | Step detection × personalised step length |
| Gyro / heading | Gyro + tilt-compensated magnetometer fusion |
| Track constraint | Cloud **map-matching** to OpenStreetMap roads/footpaths |
| Balise (position reset) | GNSS fix returns · cell-tower fix · home geofence anchor |
| Altimeter on mountain lines | Barometer → floor number (Bangalore apartments, Metro stations) |

### 7.1 Position hierarchy (auto-switch)

1. **GNSS** (GPS + NavIC when available) — ~3–5 m outdoors.
2. **Cell-tower LBS** — modem reports serving + neighbour cell IDs; resolved in cloud (or via modem LBS) — ~100–1000 m in cities. Works even when data is weak because the phone network still registers.
3. **Pedestrian Dead Reckoning (PDR)** from last good fix — always on, needs nothing external.

### 7.2 PDR equations (run on the Uno — deterministic, not AI)

- **Step detection:** peak in |a| = √(ax² + ay² + az²) above threshold, ≥ 300 ms apart.
- **Step length (Weinberg):** `L = K · (a_max − a_min)^(1/4)`. K is **calibrated per elder in the cloud** from walks with good GNSS, then pushed to the device.
- **Heading (complementary filter):** `ψ_k = α·(ψ_{k−1} + ω_z·Δt) + (1 − α)·ψ_mag`, α ≈ 0.98, ψ_mag tilt-compensated. Averaged over each full step to cancel arm swing.
- **Position update:** `N_k = N_{k−1} + L·cos ψ_k`, `E_k = E_{k−1} + L·sin ψ_k`
- **Altitude / floor:** `h = 44330 · (1 − (P/P₀)^(1/5.255))`, floor ≈ Δh / 3 m.
- **Error radius:** grows ≈ 2–5% of distance walked; reported in every packet (`pos_err_m`) and shown as a circle on the map.

### 7.3 When the network returns

Cloud runs a **Kalman smoother (Rauch–Tung–Striebel)** over the whole offline segment, anchored at both ends by real fixes, then **snaps it to the map**. The caregiver sees the corrected true path, not a drifting guess.

**Bangalore cases covered:** underground Namma Metro stations, basements, dense high-rises (GNSS multipath), temple/market crowds, rural Karnataka coverage gaps.

---

## 8. Cloud algorithms (formulas)

**Signal quality gate** — packet usable only if `SQI_ppg ≥ 0.8` (perfusion index, motion energy, template correlation). Else → "Insufficient data".

**L1 — Home-NEWS2 (absolute danger).** NEWS2 (Royal College of Physicians) scores RR, SpO2, systolic BP, HR, temperature and consciousness. NammaNaadi measures 5 of 6; consciousness replaced by "unresponsive after alert / no movement". Score ≥ 5 → Red, ≥ 7 → SOS-level escalation.

**L2 — Personal baseline (robust z):**
`z = (x − median_baseline) / (1.4826 · MAD_baseline + ε)`
Baseline = lagged 14-day window, split into time-of-day bins, using only low-activity, high-SQI data. Never updated during an active alert.

**Activity-conditioned HR (from AnomalyDetect):** resting HR = HR when steps in preceding 12 min < 2; **HROS = HR / steps** compared to own history.

**L3 — Slow drift (the chronic part):**
- EWMA: `S_t = λ·z_t + (1 − λ)·S_{t−1}`, λ = 0.2
- CUSUM: `C⁺_t = max(0, C⁺_{t−1} + z_t − k)`, alarm if `C⁺_t > h` (k = 0.5, h = 5; tuned on simulation and frozen)

**L4 — Multivariate anomaly:** LSTM autoencoder per elder on the 24-feature vector; anomaly when reconstruction error > personal threshold. Arpaia et al. 2022 (Sensors) used this approach on HR, SpO2 and BP with a cloud database: 93% binary accuracy, 0.94 true-positive rate, AUC 0.81 (5 volunteers, 30 days — small study). EllipticEnvelope (AnomalyDetect) as comparator.

**L5 — Pathway formulas:**
- **HRV:** `RMSSD = √( mean( (RR_{i+1} − RR_i)² ) )`
- **SpO2:** `R = (AC_red/DC_red) / (AC_ir/DC_ir)`, `SpO2 ≈ 110 − 25·R` (empirical; calibrate against a clinical oximeter)
- **Respiratory rate:** dominant 0.1–0.5 Hz frequency of PPG amplitude/baseline/frequency modulation
- **ODI (sleep apnoea):** count of SpO2 drops ≥ 3% from running baseline per hour of sleep
- **Cuffless BP trend:** `PTT = t(PPG foot) − t(ECG R-peak)`, `SBP = a·ln(PTT) + b`, a and b calibrated **weekly** against the family's home BP cuff (entered in the app). Trend, not absolute value.
- **AF screen:** PPG beat-interval coefficient of variation + Shannon entropy → if irregular, prompt elder to touch the electrode for a 30 s ECG; cloud reviews strip; cardiologist confirms.
- **Fall FSM (on wrist):** free fall |a| < 0.5 g → impact |a| > 2.5 g within 1 s → orientation change + low motion 10 s → 30 s cancel window (vibrate + beep) → SOS with location.

**L6 — Alert tiers (adapted from AnomalyDetect's green/yellow/red):**

| Tier | Trigger | Action |
|---|---|---|
| Green | No sustained change | Dashboard only |
| Yellow | One signal drifting > 24 h, or weekly mobility decline | Daily digest to caregiver (Kannada/English) |
| Red | Multi-signal pathway signature, or NEWS2 ≥ 5, or AF/ODI flag | Immediate SMS + WhatsApp + IVR call to caregiver; suggest doctor visit |
| SOS | Fall, SOS button, SpO2 < 88% sustained, NEWS2 ≥ 7 | Call caregiver → if unanswered in 2 min, 108 with live location |

Every alert carries **"why"**: which signals, by how much vs baseline, over what window, and data coverage.

---

## 9. Karnataka / Bangalore localisation

- **Language:** Kannada-first SMS, IVR voice calls and on-device voice prompts; English toggle. Low-literacy friendly.
- **Emergency routing:** 108 ambulance; Elderline 14567 (national elder helpline); Bengaluru elders helpline (verify current numbers before demo).
- **Care network:** nearest Namma Clinic / PHC and ASHA worker for Yellow-tier follow-up in rural Karnataka; Nitte (Mangaluru) as clinical validation partner.
- **Health records:** link to **ABHA** (Ayushman Bharat Health Account) so alerts and ECG strips reach the doctor.
- **Data residency:** cloud in an Indian region; consent + delete flow per DPDP Act 2023 / Rules 2025.
- **Navigation reality:** NavIC + L5 GNSS for high-rises; dead reckoning for Metro/basements; floor detection for apartments.

---

## 10. Why it is innovative (honest differentiators)

1. **Standalone cellular elder wearable** — no smartphone, no Bluetooth pairing, no app literacy needed.
2. **Two-layer intelligence:** clinically validated absolute score (Home-NEWS2) **plus** personal baseline drift — catches both "dangerous now" and "slowly worsening".
3. **Pathway modules, not one fake "disease probability"** — 8 explainable signatures.
4. **ECG + PPG on one timebase → cuffless BP trend** for hypertension, India's biggest silent risk.
5. **Train-style navigation:** GNSS → cell → PDR with cloud smoothing and map-matching; never loses the elder.
6. **Never-silent connectivity:** LTE → SMS → FRAM store-and-forward.
7. **Chip-level frugality:** one module for 4G + GPS on the prototype; one AFE for ECG + PPG and a fused PMIC on the product; ~1 MB/month data.
8. **Abstains when unsure** — signal quality is visible, false reassurance is avoided.

**Do not claim:** "first", "diagnoses disease", "clinically validated accuracy". Commercial watches already do HR/SpO2/ECG/AF; our edge is the **elder-specific, phone-free, cloud early-warning system** around them.

---

## 11. Evidence used (from the project research folder)

| Source | What we took |
|---|---|
| Arpaia et al. 2022, *Sensors* 22:536 | Cloud DB + LSTM autoencoder personalised anomaly detection on HR/SpO2/BP: accuracy 93%, TPR 0.94, AUC 0.81, precision 0.99 (5 people, 30 days) |
| Jafleh et al. 2024, *Cureus* | Apple Watch AF notifications: AF confirmed in 34%, 84% concordant; ECG patch irregular-rhythm PPV 98.2% (age ≥ 65: 97.0%); wrist SpO2 in COPD telemonitoring, 78.7% daily wear adherence; wrist seizure detection sensitivity 91% |
| Yu et al. 2022, *MIS Quarterly* | Multi-source, multi-task attention learning across sensors (Parkinson's severity; AUC 0.881 in case study 2) → justify separate pathway heads sharing one feature pipeline |
| Xianyong et al. 2025, *Biosensors & Bioelectronics: X* | Roadmap: sweat/glucose biosensors as future diabetes/CKD module |
| Khan et al., *IJFMR* | Reported AF ~92%, glucose ~88% accuracy, ~20% fewer hospitalisations — **low-tier journal, cite with caution** |
| AnomalyDetect (GitHub, MIT) | RHR definition (steps < 2 in 12 min), HROS, 744 h baseline + 1 h sliding window, green/yellow/red alert tiers |
| H-Watch (ETH, GPL-3.0) | Multi-sensor wrist architecture (MAX30101, IMU, barometer, magnetometer), cellular-to-cloud, memory LCD, 5.9 mW average power |

---

## 12. Hackathon build plan

| Hour block | Deliverable |
|---|---|
| 1 | Wire I2C bus (MAX30102, GY-87, MAX30205, FRAM, OLED) → serial print all sensors |
| 2 | SIM7600EI: register network, `AT+CGPS` GNSS fix, HTTP/MQTT POST, SMS send |
| 3 | On-Uno DSP: HR/SpO2 streaming, step + fall FSM, PDR heading/position, 15-min packet, FRAM queue |
| 4 | Cloud: ingest → DB → L1–L3 engine → alert tiers → SMS |
| 5 | Dashboard: elder card, trend vs baseline band, alert reason, map with GNSS/cell/PDR path |
| 6 | Demo scenarios (simulated replay on top of live device): HF-drift week, COPD SpO2 drop, fall, SOS, "walk into basement" PDR |

**Live demo script (3 min):** wear device → live vitals on dashboard → press SOS → caregiver phone rings with Kannada SMS + map → cover the GPS antenna, walk across the room, show PDR path continuing → replay 14-day simulated HF drift → Red alert with "why" → show abstention when the sensor is removed.

**Honesty slide:** long-term trends in the demo are simulated replays; live parts are real. Clinical validation with Nitte is the next step.
