# NammaNaadi — Final Product (what we expect to ship)

> A screenless, phone-free, cellular wrist band for elderly people in Karnataka. It is worn day and night, sends SOS and wandering alerts directly by SMS / call, and streams vitals to the NammaNaadi AI platform, which warns families about slow deterioration.

Related: [01-PROTOTYPE.md](01-PROTOTYPE.md) · [03-WATCH-DESIGN.md](03-WATCH-DESIGN.md) · [00-RESEARCH-DESIGN.md](00-RESEARCH-DESIGN.md) (research, formulas, evidence)

Chip names below are **target choices**. Confirm each against current datasheets, India-band support and supplier quotes before PCB design.

---

## 1. Product definition

| Item | Target |
|---|---|
| Users | Elderly people (60+) with or at risk of chronic illness, including Alzheimer's / dementia; their sons, daughters, carers, doctors, ASHA workers |
| Form factor | **Screenless band** (puck + soft strap), see [03-WATCH-DESIGN.md](03-WATCH-DESIGN.md) |
| Phone needed? | **No.** Own 4G + eSIM. Family uses any phone (SMS) or the app |
| Wear time | 24 × 7, including sleep and bathing (IP67) |
| Battery | ≈ 3–4 days per charge (estimate), slide-on charger so the band never comes off |
| Edge vs cloud | Wrist: deterministic safety logic only (fall, SOS, geofence, thresholds). Cloud: all AI |
| Languages | Kannada voice prompts and SMS first; English; later Hindi, Tamil, Telugu |
| Claims | Wellness + safety alerts at launch. Medical claims only after clinical validation and CDSCO approval |

### Two models (to stay affordable)

| | **NammaNaadi Lite** | **NammaNaadi Care** |
|---|---|---|
| For | Wandering, falls, basic vitals | Chronic illness monitoring (heart, lung, diabetes, BP) |
| Fall + SOS + two-way voice | ✅ | ✅ |
| GPS + NavIC + dead reckoning + geofence | ✅ | ✅ |
| Pulse, SpO2, skin temp, sleep, steps | ✅ (PPG-only chip) | ✅ |
| ECG (30 s, on demand), AF check | ❌ | ✅ |
| Cuffless BP trend (ECG + PPG timing) | ❌ | ✅ (calibrated with home cuff) |
| Floor level (barometer) | ❌ | ✅ |
| Target BOM at 10k units (estimate) | ≈ ₹2,800–3,300 | ≈ ₹3,800–4,500 |
| Target retail (estimate) | ≈ ₹4,999 | ≈ ₹6,999 |
| Service plan (data + SMS + platform) | ≈ ₹99/month | ≈ ₹149/month |

Ways to reach more families: CSR / government elder-care schemes, hospital discharge kits (rent, not buy), PHC / ASHA-led deployment in rural Karnataka.

---

## 2. Hardware: chip-level bill of materials (Care model)

| Block | Target part | Why this part | Lite model |
|---|---|---|---|
| Application processor | **Ambiq Apollo4 Blue Plus** (Cortex-M4F + BLE 5) — alternative **Nordic nRF54L15** | Very low µA/MHz; BLE for setup and future accessories (BP cuff, glucometer) | same |
| Cellular | **LTE Cat-1 bis module with VoLTE**, India bands B1/B3/B5/B8/B40/B41 (e.g. Quectel EG800Q / SIMCom A7672S class) | One antenna, much lower power than Cat-4; **VoLTE needed for SOS voice and for Jio (4G-only)**; NB-IoT cannot carry voice | same |
| SIM | **MFF2 eSIM (eUICC)**, GSMA SGP.32 IoT, Indian M2M profiles, two operator profiles ([04-SIM-ESIM.md](04-SIM-ESIM.md)) | Sealed (IP67), thinner puck, nothing for the elder to lose, remote operator switch | same |
| GNSS | **Airoha AG3335-class**, dual-band L1 + L5, **GPS + NavIC** + Galileo + BeiDou | L5 rejects multipath between Bengaluru high-rises; NavIC = India's own constellation | same |
| Optical + ECG front end | **Analog Devices MAX86176** (PPG + ECG on one chip, one clock) | Same timebase for ECG R-peak and PPG pulse → pulse transit time → BP trend | **MAX86141** (PPG only) |
| Optics | 2 × green, 1 × red, 1 × IR LED; 4 photodiodes in a ring | Green for pulse in motion; red + IR for SpO2 | 1 green, 1 red, 1 IR, 2 PD |
| Motion | **Bosch BMI270** | Hardware step counter, any-motion and free-fall interrupts → processor sleeps | same |
| Compass | **Bosch BMM350** | Heading for dead reckoning | same |
| Pressure | **Bosch BMP585** | Floor change (apartments, Metro), fall height cue | ❌ |
| Skin temperature | **Analog Devices MAX30208** (±0.1 °C) | Trend vs personal baseline (infection) | same |
| Storage | **Macronix MX25R6435F** 8 MB NOR | ≈ 10 days of offline readings + ECG strips | 4 MB |
| Power management | **Nordic nPM1300** (charger + 2 bucks + fuel gauge) | One chip for all rails, accurate battery % | same |
| Battery | 400 mAh curved Li-polymer (Care) / 350 mAh (Lite) | Fits the puck curve | 350 mAh |
| Haptics | LRA motor + **TI DRV2605L** driver | Strong, distinct patterns (SOS, reminder, "are you OK?") | same |
| Audio | PDM MEMS microphone + 11 × 9 mm micro-speaker + I2S class-D amp (e.g. MAX98357A) | **Two-way SOS voice** and Kannada voice prompts (screenless) | same |
| Lights | 6-LED RGB status ring on top | Battery, network, alert state at a glance | 3 LEDs |
| Buttons | 1 large side **SOS button** (textured) | Hold 2 s = SOS; tap = "I am OK" / repeat last message | same |
| ECG electrodes | Stainless-steel bottom ring + top bezel ring | Touch the top ring with a finger of the other hand for a 30 s ECG | ❌ |
| Antennas | LTE: LDS antenna on housing + flex in strap lug; GNSS: L1/L5 LDS or ceramic | Needs RF design + operator certification | same |
| Charging | 4 pogo pins on the bottom; **slide-on battery pack** with its own 300 mAh cell | Charge without taking the band off (important for dementia) | magnetic pogo cable |

---

## 3. Firmware (final)

| Item | Choice |
|---|---|
| OS | **Zephyr RTOS** (supports Nordic, Ambiq; mature Bluetooth, cellular modem drivers, MCUboot) |
| Bootloader | MCUboot, signed images |
| Updates | **FOTA over LTE**, A/B slots, automatic rollback |
| Security | Secure boot, device key in secure element / eUICC applet, TLS 1.3 to the cloud (the 4G module supports it, unlike SIM800L) |
| Safety logic (on wrist) | Same rules as the prototype: fall state machine, SOS, geofence + night radius, dead reckoning, SpO2 / pulse thresholds, "are you OK?" voice check |
| New on the wrist | ECG capture (30 s), pulse irregularity flag, sleep detection, wear detection (optical), low-battery escalation to family |
| Uploads | Feature summary every 15 min (~100 B); ECG strip on demand (~15 KB); MQTT over TLS, batch when moving, eDRX / PSM when still |
| Offline | 8 MB queue; SMS fallback for alerts; voice call for SOS |
| Location policy | GNSS only when moving (motion interrupt) or on request; cell-tower location as a coarse fallback; dead reckoning between fixes |

---

## 4. Cloud platform (final)

Same NammaNaadi platform as the prototype ([`platform/`](../platform/README.md)), scaled.

| Area | Prototype | Final |
|---|---|---|
| Hosting | One server, SQLite | Managed Indian region (e.g. AWS ap-south-1 Mumbai / ap-south-2 Hyderabad); PostgreSQL + TimescaleDB |
| Device link | HTTP GET (SIM800L limit) | MQTT over TLS with per-device certificates; fleet management |
| AI engine | Baseline, z, EWMA, CUSUM, NEWS2, per-person Isolation Forest | + condition modules validated with clinicians: heart failure, COPD, AF (ECG review), BP trend, sleep apnoea (oxygen desaturation index), dementia behaviour |
| Model governance | — | Model cards, versioning, drift monitoring, human review of new models, kill switch |
| Alerts | In-app, browser notification, optional SMS webhook | + Kannada IVR voice call to family, WhatsApp, escalation ladder (guardian 1 → guardian 2 → 108), ASHA / PHC worklist |
| Apps | PWA | PWA + Android app (push via FCM) + clinician console for Nitte / partner hospitals |
| Health records | — | ABHA (Ayushman Bharat Health Account) linking with consent |
| Privacy | Demo data | DPDP Act 2023 / Rules 2025: consent manager, purpose limits, data stays in India, deletion on request, audit logs, breach response |

---

## 5. What the final product detects

| Pathway | Signals | Where decided |
|---|---|---|
| Falls / long lie | Motion, pressure, "are you OK?" voice check | Wrist (instant) |
| Alzheimer's / dementia wandering | GNSS + NavIC, dead reckoning, safe zones, night rules, routine changes | Wrist (instant) + cloud (trends) |
| Heart-failure worsening | Resting pulse, HRV, night breathing rate, SpO2, activity | Cloud |
| COPD / asthma flare | SpO2, breathing rate, pulse, activity | Cloud |
| Infection / sepsis risk | Skin temp change, pulse, breathing rate | Cloud |
| Atrial fibrillation | PPG irregularity → 30 s ECG → doctor review | Wrist flag + cloud + clinician |
| Hypertension trend | ECG–PPG pulse transit time, calibrated weekly with a home cuff | Cloud (trend only) |
| Sleep apnoea | Night SpO2 dips (oxygen desaturation index) | Cloud |
| Diabetes complications | HRV decline, infection pattern; BLE glucometer link | Cloud |

All outputs: "sustained change from this person's normal — consult a doctor". Never a diagnosis without regulatory clearance.

---

## 6. Battery budget (estimate, Care model, 400 mAh)

| Consumer | Assumption | mAh / day |
|---|---|---|
| LTE idle (eDRX) | ~1.5 mA average | 36 |
| LTE uploads | 96 × 10 s × 150 mA | 40 |
| GNSS | ~2 h moving × 10 mA | 20 |
| PPG (duty-cycled) | | 7 |
| Processor, motion, compass, temp, LEDs | | 5 |
| Audio + haptics (alerts, prompts) | | 2 |
| **Total** | | **≈ 110 → ≈ 3.5 days** |

Measure on real hardware. A wandering episode with live tracking every 2 min uses far more; the band warns family at 20 % battery.

---

## 7. Certifications and approvals (India; verify current rules)

| Area | Requirement |
|---|---|
| Radio | WPC Equipment Type Approval (ETA) |
| Telecom | TEC **MTCTE** certification for the cellular device |
| Electrical safety | BIS Compulsory Registration where applicable (IS 13252) |
| SAR | DoT SAR limits for limb-worn devices |
| Operators | Device approval / IoT onboarding with Jio, Airtel |
| eSIM | DoT M2M rules: Indian operator profiles, M2M numbering |
| Medical (for medical claims) | CDSCO under Medical Device Rules 2017; ISO 13485 QMS, ISO 14971 risk management, IEC 62304 software, IEC 60601-1 / -1-11 (home use), clinical investigation |
| Ingress | IEC 60529 IP67 |
| Biocompatibility | ISO 10993 for skin-contact materials |
| Data | DPDP Act 2023 + Rules 2025 |

---

## 8. Roadmap

| Phase | Output |
|---|---|
| 0. Hackathon (now) | Breadboard prototype + BenchTwin + working AI platform with synthetic data |
| 1. Engineering prototype (3–4 months) | Dev-kit build: nRF / Ambiq board + Cat-1 bis module + sensor breakouts in a 3D-printed puck; real data from team volunteers |
| 2. Alpha band (6–9 months) | Custom rigid-flex PCB, LDS antennas, IP67 housing, slide-on charger; 20 home users |
| 3. Pilot with Nitte (9–15 months) | 100–200 elders; ethics approval; clinician-labelled events; validate each condition module |
| 4. Launch Lite (safety) | Wellness + safety claims; certifications done; CSR / government partners |
| 5. Launch Care (medical) | After CDSCO approval for the validated modules |
