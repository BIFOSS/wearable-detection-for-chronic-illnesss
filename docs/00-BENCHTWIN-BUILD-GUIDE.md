# Swasya — Budget Early-Warning Wearable for Karnataka's Elderly

> Build4Karnataka · **PS2 Wearable-Based Early Warning System** · Partner: Nitte Pharma Innovation Centre

A phone-free wrist device. It:

- detects **falls** and sends an SOS (SMS + phone call) to family;
- protects **people with Alzheimer's / dementia** who wander: it SMSes a Google Maps link to the son or daughter the moment the person leaves home, then shares live location every 2 minutes;
- keeps estimating location **with no GPS** using step-and-compass dead reckoning, the way a train tracks itself in a tunnel;
- streams pulse, SpO2, temperature, steps and location to the **cloud**, where a personal-baseline engine finds the slow drift that comes before heart, lung and infection emergencies.

Prototype: **ESP32 (recommended) or Arduino Uno on a breadboard**, simulated in **[BenchTwin](https://benchtwin.com)** with 8 parts. Real prototype parts: **about ₹2,500**.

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
8. [Cloud: Swasya platform or ThingSpeak](#8-cloud-swasya-platform-or-thingspeak)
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

**Items, with results.** These are the 9 pathways from chronic illness to emergency that Swasya watches:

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
     Son / daughter / carer    Swasya platform (server)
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
| 1 | Arduino Uno R3 (CH340 clone) or ESP32 DevKit V1 | Brain | 450 | ✅ ESP32 DevKit |
| 2 | **GY-87 10-DOF** (MPU-6050 + HMC5883L + BMP180) | Fall, steps, compass heading | 450 | ✅ |
| 3 | **NEO-6M GPS** (GY-GPS6MV2) + antenna | Location | 350 | ✅ |
| 4 | **SIM800L** GSM + antenna | SMS, calls, GPRS upload | 300 | — real band only |
| 5 | **MAX30102** | Pulse + SpO2 | 200 | Two knobs stand in |
| 6 | DS18B20 module (3-pin, with pull-up) | Skin temperature | 80 | ✅ |
| 7 | 0.96" SSD1306 OLED I2C | Big-text display | 200 | — real band only |
| 8 | Active buzzer 5 V + coin vibration motor | Alarm for low-hearing users | 60 | ✅ buzzer only |
| 9 | BC547/2N2222 + 1N4148 + 1 k, 10 k, 20 k resistors | Motor driver, level divider | 20 | — real band only |
| 10 | Push button | SOS / "I am OK" | 5 | ✅ |
| 11 | 18650 cell + holder + TP4056 (with protection) | Power for SIM800L, charging | 220 | — real band only |
| 12 | 1000 µF electrolytic capacitor | SIM800L 2 A bursts | 10 | — real band only |
| 13 | 830-point breadboard + jumpers | Build | 150 | Optional |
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

The simulation uses **8 parts**: only what the PS 2 demo shows (fall, SOS, wandering, vitals, data to the app).
Parts that matter only on real hardware stay out of the simulation:
- the SIM800L, 18650 battery and 1000 µF capacitor;
- the resistor divider;
- the transistor, diode and vibration motor;
- the OLED.

The real band uses the full sketch ([section 7](#7-move-to-a-real-breadboard)).

### Fastest: open the live bench (no login)
[Open the Swasya band in BenchTwin](https://benchtwin.com/#view=ztX0LUxtH0-5fmfDVeS3FK3nvF3BIEcA2X7i9SCSOYx_XIi2gsm6RhDFJ_N9PP90ze9OKEFcdkjLS7EzP7Znup7tn7b-25ulitdza_v2vrbvRcGt7687ZsrZWD_OMPmfLuefS1y9b27a19Sf_uZit-Pd8MZtTu7-25rP7bIGGyyuqOpgNR9Obre3V4i77am2N06tsTA8Pe-ck6auV9-IWvSw7Nw-dOJJ-OoH01PGa-lqNxlJCPTgl8a9_IwHq6OSy3IVXdDHpTLNZOKl24QTrPZRknh6edcIT9fq8VxbqF0Ln1JYFPjrk-Yx-eXZJ8PndeJmpT9PZVVlwsFnwRrFxUBLbm5-5a1LD8jIPl0585dqdyWx4N84qXTQNvSz702iqVtlkXpYdFbKvVtMyTPymEU_SwWIGKExXhJey8LOeurpbrWbTsvS4NPLRpJMOVqPPWefq7s8_qXVlH4PHx_6TNPn6wdq6Hy0ywXrKGPz7l_19knXFsP_b-8VjAI9ngPP_ZIGXeNiV63H2BRP4lLfZzWtnJMjp-tYWifW7tu8m6Ji66Nhdx7HsbpJY9NH2qPcx9fM7FftSTKU-lXLlIO7GieV0Y6vjel0Uo27HibpRbDl217M6DnUDKcMN0oeN0udU-Ltt0X8fLG4VUi-etAqoyOnakRV0XY8aeA4VeF07seJuGEMMfQ-6PjWhkdE4ugFKYrR3_G7gWW7X9yHEhRQn6Mae5XUDiKEviWc5YdcNLb8bcq2kGzu6KOhGERXRXKkj1E2skFYARREEU1Hg0jBsF0OiEUfokcaQdB0PRQHPxMfauBDuyQK6_CfVRzuffjvUAkN3eZFQROsWdwNUSqIPH74CcRoMr08PCjDIlxwMbui5XrwOBqq2m9eugsGx3aAAg50U25WUwOCa7XJyLHi8TmtYoF3yBQt1KNRlD5tkryHBy5HgYLWoagAkoFEcYie6EbYgCLHNKPBRQH2HAW2pi_2LCGTYGM-l7fOAJ1ptbLHtUcs4EGxwScQoCkLBRkzNqLHLjVEU8y6F3STmB2jp0g653JRGSnJR5GOQVEQdui4BRQCTMPioB5fGjx48W5cRLPk5yjwW52O16DlD0gt5JC6e0HOeEyGJOmTUeNRdLEVBxKihktiroqZ3sFeg5sB1yqhxsjjOGlQItdnNa5dRQ2MMCdWFCvGaVUiYH3LPwMbncddhE3VDd5MC8ZoVSFX2GmziQoHwqQYqeaFtvfZATIxSm7aECkKGGtUDqD3GCDaeUE5bSSsvIPH40CcOgS3kIgIRQSYiheI7oj0SQIPUAoHPE-URRSiKHAwgECyEjKwQSi2ORHkEDor8gDAaJqI8PG7oWJFoKy_h0dFzKAePNYXH2A6hcTBPX6DCB4SGgt4CG7AgRIkeilAt8PmUugxn6hpTCULUy_WQLvKCTXqot39cRpRbRpTvpbYfNSBq_3g3r10zSqFT0kPGPjwBUQHtWbSGqJIeWoeU_y2QcuuI8rGhbN9crLMPOAFNLqOJF9aGtXRd0Tgx0BSiJMJxpS9kYqBlAkKThy3XyibC7tHGsnqjIQFg0CieNkd03mlqMdSL3_XZHMVsx2LAhybOYHF1EY0ZVk70CHRLjNMRimrxbYCZxMchocxj_ckWDFBk04ah0qEFqkI8oPPLBpf0bsJmElooELBgcgEgA3uHVbDZSvoMW1ssZ8h6WJQZoAf5IWlPv4CeI0XBBhPofQMf8h7lQ24QryszmzcgR15JDYVVG0g0xHoaF6pKHjZL3qTKbNkLQg8MW-yiQcQLT5tJZR1XVEAMKsR73PG0knJhZGOYng4hNtHGDSMnbHVCgRWpLiYzhJpOLFCg8-Q6QrM6pE0g3dUgIIRifqKXbEIh4IMyjVsyQWRdSanSwMDCIsGfAJvEgTo5UmbDHkRc5HvVjf73XMfbzHVosypcxxCPuo7xGqwWTSSpbfRmolMXPGwUvLbP0ZqC8bHRUDBMWujgWKwaHGGJbEVisU8x0xPSNQkdIx-UN2Jz5KND2lhiCd1QGEwIekq6y6gOV3R8AvvosX5hAxfhj1CUl5ug2xBgiOR4kr1ywKJt7LsfaTIT8EZGa9vYf1vs4sXbiqW49geuPVzfxf7b3bxy7bQ6TYZCHIW686L9hzL1qGxiACw-biS0hGGz4LVNTPLDGslh5T300IDPoo8jF2K1O44c3xhmXs4YKcVQOyrQqkQPOr4YFxDHBCMle0OjZq2JAxuxqk1wiJmi0InV6jfCKWaqQ3QD1AYjxjFm78iDNkYXGIctbenIhq4goUNDMA4L7XwESo2jzUeWvJPIY2jw0eZJ-MyTiqMtRWGw4WT736DC_UdVeOQZPlo9f64BBTYnyLfU1aAgMxb4sNG0-OxJ_oMWXxc-bBZeAUb1cGOtO8ajBedgtd1hp5BWH8cdW0Rbn7Ch9NFjiJ3sRCwoEKXA_gJtKKxujK6Ft2LvCBfkl8BmC5fEDpCr4bJSJmsQcFkCTNFp9-A7hSwNbJXoSNhlSssjJfjAZwkBDk_oY4eOP5qGGAghNOYydqxdWBO2T1yWgFhQWZBrlw6gEnEXLoiJw2VMQGgosGU-j45oHQmnEYcoYwenEwQ4E2B5YCtSLQH8abIhihKebOjiG02PGQz7_p0wEAcvhq5jx7ET8qFzQDz4jHUioStkzWLNaVDkgUnDQfejKoT_vXHyHzNOiecFBYRLpCBqhnCsIUxrh9jHGoQ32Kd12cNm2XUEMw2J2REXAHsW-7m2hg4jJ4LCc4QqkE4iZGEEjKVY0AoAwzpR48jAlR1e2lnSKQatPlNJ8rPNpjqxDtWw_WKXrePy4WBPPHfbO2K-4DclINyeFLLJQyFTbocLQZG5NTtViZSFHDeSSECs-wGMIxTCstq6H19UbQgHjI0oF4Y4BNRDCOjKwQ54DwLYDlczcTBHdMAaFweMT0sQMVEGFCxXA5AoNLQo1s_yHPH9AfDE0UD1XINwWlVGqgc3tQrVs8t-yVfz_DJU48z103QdqtRmN69d07ZJSdkWYIrLQF2LGAX2GkgdifQ1YbQqddgotY5QvwgVOWKOmdQUPn4HSxRjQV2hwaRjQ47EkaoElxcdCzwgGkhtRXsmvKkhtEOkVREcmADgEXMbyJlgpQbHnrfMjrWa9bjMZVzkwGXfHh5-LIECADfkbkgwLRI3JscuYr1FJ49tu9a-2H6MjhEl2hdjJuUYd0VDxxwY8MDpYexF9do8txw3kQG33wyc4BvMdLDZTBOw_ShZM9M6BlxXcZ1S5Lkw0wnv_FONtBYx3CB6g5HWQWfYaGDAYfbmaRvtM4OkAqbcHfbE2EUFofNLCIKnBUonshKweUf8JlejEX5ZZImHT-ozCLTuQ9jQw8kg6bJHCDyy-Q4Cpn-OBlHARpM0G-la5nUdV6KOHNemgYRimnGgXPZhOtp_73ge-IbLDjwALoVowTWxpDw_B9bFZcrBA-ZCji-57OqDFrL28tmbpDFGDvNCUeUB22KaDtl3npsY8hD6jCYA1st6VdtyWQ6sZaQLta7jyCvWQUgEmfOEIxIYgLHfZNAjPnjoy9UUvGLVUSrrVBh2LqvBvm7a3X-27UHJtjdFt8gU5sB3moHf4LQUxr0M_E2xrTXRww2i68APq8BnRAbYoo7OtxBmA7j92BpbQuYAJ0w5IOkYG4QAFIDrahUcc_AzwXhxeATMDqy7i3AFYK_Pgo-ars-OCx0qX8PeZ6NJG9gJxS0G7EmaywkaQrjwCvpqM5pDjl4Evjb6CZPZSCDuGNzzYQh58QQjwD3zVDdglHuewX6M7knPsvcTG_DzSBmQhun6vDagzz4j2vY0-jEBh0842EdkaKyLVQkDhjTH65BcC3ydXACmpW7oCDuyfYG0MfVxsgbpnAA0IbrGAIIyoG07HQycdUDnDCBoUOR2nOMZUU4gqcH42zXrX6C4CPnXIJxLGzZLq2O3FJfVVp_D6m5gmeViZyWB66O5q8etXOyVrdfZ57QEKU_fZAgQF4uxS8gZeMbXYq3loSgQ9upp04wicY4QvxUoc3aSz4qLyVMR7L3u0WXLApeMzU6sEUumAw6OSWOCpOJguJiQI6TAE7Dr5JjwEWQWJXScgNwY_DoMHqQrZE4-n1eHA3Y0D1-XeZyytOr2P_wG-x8-av-TqIBNzd9osv9xxf7D8LocXPhnAlCVPdwgu4Ylyf1g1xzt4yRwcgK27YIusmCcFmYrnoiKCyMOi0FvaRvuctIm4biMOCAIioB70oA7CM5qZmhj4T2OwUhcADbRMYEZR2tMGGSOj4u5Fb_JTcQVSiTAEhir7vKxwnA4naQBEyFFpDWLp7kg5w_BURztEME1RyH0JYFQRuQzS00Qju-w1tM-DY6Ui7JQDyjwxeGGToq1siSXJkEZdDXCxK7WaT6CSqQAAG9tvFmh8pnrIHgcaYtOFANtNc0VYy5xJi_S51tsOUeakOKoQfgbbHn4uC2Pw5L74zeD2F8HsdjyNRA_Ysz9ZhD7j4M4x7AONNEWs3fdcTSsmZkyx9PBelhMhG0TkEvBueNIOIqsficyvBQY9DgXYBv7HOe4dLqGlYpLBOtOYM2VXcyxSs-xZMoawl6iIwRAq1ANz3i3ni9wTTSGfaZx4KuuI7l-OC8J92YLZEUp-xwhStgWw3xrzzwBjCEUCdhQw9gPdGaEBqPdcA_941aHxYGuUAOZWnKkAYcsirRzHiGaS9oYCI2MGU5KCA1y07wJoAf_LVlmp2KZr6_igW2vw_Pgv7t55ZqGtd3kW8BJ9nkNmTzo_4_A5CBQWOhWH3Y67Ap_FFpF6sPiPAc89UADE5tDuIPP42vuyBoKSbBYAwO2gQfvsnIVxUOwsRkt7Ha44im7zGOhz0SQiXlGnMB1mM3lfrfcEQDYHJ2Bh7LyGcSJeB2eqxllzF3Bb4L1TrRFllQoTIqrr6d0fB-OHN8RYnUqCtGPWMWyqck5IrdPOAsApy40ejcxOlZ7aATXCMEKzgL6GqvkMXG0ikO134LV6G-nBNVKFCkc-gN_jUNSg11TtYZTxy5waudei1OO19tFqN3JsziuMLvQglHLsbrpAsma7OEG2TWs2q7xiER_2RKtdhisusTzObrMWjTRzJPDkKxGfe1IgX_5bPMF9K4EEiV96puToJkbq0btbzkSNXJYB0oH7PCjkCEl8X-XI__I3TN2xDXzOC7KkSTgRPSaXGWRvj2dku0wS0VGwQKF9M05xKjRmLihq00GX4YBg_AD3XXA2tth-Pix1tOBPotcRDynAh_331piarLRDjsuHe4cQrlKgo0rIBSsQ6gZQY_Y4Zrs4QbZdQjlTrUcU1JC2qd2cnrpBJoSeroSuyXkEHQkh6Z3l7O4HRMnlOsUYooc4yYgJ8jXRPxSmEUuqsXsU7MTLrbe44QR1AXCTK6OcKLMFj6nQ5zsekZMARBC9E1yyQTNgSIJMAkyoCgdxlFQMAaJZzGQQh0jDRN9HamAEroJy1iKdamfbABT_PfRi7PyBaSK4RzGzlW4Zji5zW5eu07rnNKtWNEPkb7cU78HqW8j6lsg4tqS_x5qMNkbLkBWZQ6bZdZTynw9wgvMLQC-KObJRQq2iB5wy3e3RPdD3cQcB3EEMLwrEnSBYvDMHRFEFTicKNc_5CZQyDugbZsjF18jxgpfZ5IrbwHfXpOgCOczHL50gJtFCdvLWF8s4NtGrsToQn23wJUrSB7rMPaXyLw5cgkpZr7GWtGztWJD7AcGMJHbkTHrSmZcjiQyPb49hGEZY0esMJS5OGzFWCn6EnMXOKIGBCKYIypalF0gt51svqvFuNV3NQOTqkDIBS6Rx4USb_E5slMB5zd4HfEjXgdc56TudTCSCnDaYQGk_IpSEUAs4fOfnQ4jetgsuonZoYpcTeUl5VCJviuG0AQnJwRB3HmkjWnACCUgJtyBJ_sSdvmadMgeNF9P5AyxwxfucIlBbvHakb6gC70kF3ltXBnDTTyOK8utGNGC7OqaC-UegyFh1ejqtDb0LBf6HvsIcms8xJZLMjmHHNDPha54q9J1omWCHkIJBvr-Hud4MBVfO7tI_4RGMfs6J0ijkIwS7IEPBMt58X19IxCOCUc73VBfOeZsQKgvZoleDzj8Huokpcu5HSSzSGaoE5JII4bANyi09oSQ-jGZIfjTPEz45jpGHvGlpQrCnxAawssM03SClyN69-nyIVVX6XSoWrHi13na1ORuNDwleDv8Sg4qvvhelepuq5-y6eC2fz-aquVocjdOV6MZffyUrQa3qsXv66iD7PPPo5X6xbGUkdx9P30_VUqdTccP6v42XanVbabOe8pVw2wyU9MsGy4tNZ2tbkfTG3U9W6hFlo47t-lieJ8uMsWvCykUp8PRbLnN0pSqdYgiCMZQny3V1SIdTXVNedfHsTsHZ6-U_Fyn4zF1v8oGmISllqtsToO4zVK8jKRaJ-eXtHOBrdLBIBtni9mE6i7Uc3XzsJi1tdzifR9lfsazQaolpteZ-nM2zVRrb_znbTaaZAsa1z0NL1tQH0aIq77Q0D7xezhLEbJcYWtombEWmNPJ3lvPdmxXzflFoOeK39xZZtMlVWjRyqFyvjvUCw0iHc_yPg56TvyTa6vSz9K8n5Mt0tXdItM153fLW_1qjamJl21at7PxkIa6bKsX6v3WkUon6uzn91uqNV9ky6Ua3mFKPFZe2cHsbroazu6nZgTyMo6Sl3FKW5BXtNCPVSyPSsfpYqKhc_g5WzzQKqmlor2e0_PVUmFpF3q_zEJpuKbzuWoxGBaz-yV1eLUYDW-kOkS0DYZOT13r5dVsttq1Xi6zP3YtXmBrOZ-5FlaoTwtkCTYI7taYNvaWoHAwWq6omBZuucOS5PO2stXsk6UcNbtbLUfDrACBRYvHE35OQKdxUA9T6kh5qniXyVI-4eeeN9d6Py1tVqDSq-lsMUnHaLrCjGWgKlS3o5vbtd3cUc9ptX6go7Mc8Sm9JgQT3tMhCRh8mk1JRJe76NMq0QrRAitqOF1iGQlitMIzGvBkRGc2JfzTerdoVWmXTnrqJl1l9-lDu0tnmpcd51X0CSPgjuYpaoG7aHW7L5a8MR_59cA2SVzOAF_aDMhDwwEtDjpfzO5oPryXRyexbR8b9dEjWKQAzGSSomELr3oB91xXHk5oYqvZor2t3pydHNL8SaUsi0Wgz9g9S707Oz1UL-lI02ru0pz6e_3LnllybvqStpswQRu-2yRmBTXGs4ZA1SqfPagDwgOWjEbXS6fq1SKdDkbLwWxH9oFGPCX46v4yBndZ-iKbzxarDHsFJUvnhjYjX2eZAi3gZPbZHDr0eUxDunpQz8k82B7EEFBoIzzPUZN2V3fWLw6JPhOyDWuTvh-tZBuy8ZAVF0_UDJ9PWJaS3l-RXsv1rp43dfb9i_fT_xlNB-M7OgUvfx0tsu7tbrmoP5o-0KjPx3fL2hNSvdC8H8cE7FXt2dk0a5B1QNhJl_0C_vz8_fTFC9Wp_Sinq3qH_f7R6eve2kP5IcnD7HpE2uXicO-AKn7sHe6fnR6Qkne0CiXBZe0jO3hKSzmYMTTz87CtQrtdCDw4fLV3edz_eEFyL3sfT5Rr20YgVEWH7QXM3N1SpXQUaEmx7jvqNh1_JkDQAOYT1aFjTwr4qNcvRPf6h-cffy7pDPgo1yL612w0vcoWN2zlOuNsekN7S0OFnVkVIl4d_nJ48bH389Hpx30W4RHj1yLuF6TyRM2IEnU7vtpXVxkU1mAG-9G83m5XnR-d9tb4QVutrzdV_Ng72BOz6EjHYruptFZt_1iquZVq-8fVaj9d9vtnp4oUq1TTlo2OExF71RrhxdIp7RVp03Hnbt6utiYt8evRxaFyAmltzOjBf-u9vHt3eEGD0fWqxk7enVXk7qoWETVCjiKKVuoKzT9ilPRzfPYri8CJ8jpzWm7dnM4zLTVt3udsrFaL0c1NtsgIX7SYS-CEmMXtSHcDZUUTIryQuHo_r5gCvTl6_aZ4Qgfx48VbwY0TyiQ0uem_VTezjI4_dadaomfddrVp3zSNpCkICV6cHVaX6fys__ENLZPnS7V5_lYz1aaju16bSI7y9KLmLyubyu-nbzRD1Nr_Zr6UTy23vVMcBGp7uXfRd7Hwr8-PzpzwBQ20orLH2C6QXjW4JfOohpgxZkH93fNegDqrYvYl7YVuiQRoraUm87sWVFSbyrS2gq7A71YJU3i8prbYgveY1bX-oxuhYvPJ8rpsuA43qDE5WgNi0QoE52j4e_yBZPGxV1y8d3x6efL7B7Jv77dsx_X8IIziZO-nfVJTr98c_e_PxyenZ-f_vej1L3_59e1v795vUfs7OjOe-5FQl_1xOqO2Ng-QSmmpbxcoIONE_Ek_uh7PwPhpYvu6hEYzpqrp8mhyR0XEikBkbmUlTEGlJ_Cv_owYrZaO7z3S_tmFVsBmFNIZNCaMIVfmL7TzUkWGKQr2hMrqCjkfMBns29kil6K_ajmKp0Aj3uPi0pil8ez6Om-Jz6ZZ-QcaX5woOqYw36tZmVDU7TEB2gaA04Jrmd7mZMDz7vhLZZgoeQOZ9VHOh4tT3Wi4OMw_gdtW9o4IZy4en0W6BcZyuFicFMuMlie6KQMMVXqLARU9O31WnX5lIV5TDVoCS53ThypJtRTGOIVZfMhW-Q7Lvh9kNxVMadb9DrWL2cqeZ19Gq304G3oi0Pz5dwZPNr2bqFd0JntE5jP1l3r18ejg-NCi368uDgkox8f4fHRyvrffx6de_0iK9s8uT_sHZ7-eqq8kqRDBhP8HLQeIni5HN1Pab9rRG37aN4gecZtFdeVvLrLrt1IDH38rPr6jj07p4GGTaUHIT9ITal7oJR7P6OAY3jzNvqwMjbGElw7GWcqquzpa0lSrPTgCJ8vffeiMv2go-v-va3MjU3Xm8hGVMV-lwzeL_Pta9ZWoAqq46mUD_al0uEnAanpAXqL-Qob1ckprpoX1VuwxDiZD1mWspwQRSwKgLImgYQMAsRSDu8UCVcWhTcdYlQdSFaMljZJIPPlpmzSx31VvDo_PDy96arMmli0d4oy05PM4dSylP86Kj6lblJKv9JcMMfvjjqzBgBjbDSmNBVWBoXypyOR8moDcS5MvNNUWtSOOSDLb6nsya8sWFF46XbZa1CV5oNQF_Hi3jeeO43gIxV3vFFIeWErKUlJHatmBn9daZPAV1fKPxar1hZ5-IaEP9PsB1uorlomXf7Q8BYcnntqieaDh6Fq1viOD2YXb0B0tf0nHo2GLxqElmjOr4ICqWwyjlVe_nd0tWhhMaCMQY4ono-ndKqMHz8nXsTEx4tzq_yjXL4_1Vu3-ALb499_08aUKKwNlD3dvTKjNhiCFamSpKkJv0vnJUjajghyoGm5Nil4cIqLIQzqPCzRB_1U54BM_KHKrx6Nlq71j1qR8ukYf1HeEa_Wf_3Dtjqo9fGkGs7ZmtYrQm_flNcDfsGPm_Xk2GvJBalUHOOFZlk-YGSyt72S5Qwi-GZEp_nUxWgmjEfZrGRpLlurrpoMSdI1PtfGk6JGt0k_GuufYma50nAWBjbLC-7H6dVu1ypbgR-VQkS2LvaYozQ4YU0W26vxZ23T0nNSs1BHu1-XYU-v9FgJH77dorpVyIVr10mfWs3rR8-dMnxprrvV2u3iCRFCuJ4rTTOtHzcpobehcW8p9Si916rWxy9Kafsf2X-9ibTBCLiwVPqFzIR-b6jYIN0SQjxMOvuaC_P1H6EmaAKmPVs5eLNKn-KEFaWNhjtmRYMvJIbIFqd-MyjtUTevdryqDG1PDh8XoWFv7xiUF0mql42nr2Y6e1Ca6WxxjNlKst-DDWKrg-N_THn9Zab2lgwyrBwQspqttCbFCSVgcBRJyyT1QWcNpgfSmw_D73vHhRf-DWjsQNA3unxuxsmEniw4ZK2LzxaPN8GjVacVjWx_UigKQkmL6Jf25UdeEXXVy1j86O92uBfct4WWFrrmbD4mtvalqGxL5xgSXTdALsf9SauAhvW93S0mR3Gs0xJ425l4dufu0rDeELsIPsgnLpaU7WEpUj2MX5IW-OdkP4tg7RoxznhIJIT_-DuxjhszJrB5qXQurcoyvQo075I12b7LV3vRmnL3T6yhxglap4kvSjuWGpPW80N5QeZcfVup3TP3ComLJ3yAynTOvdTrZozpCVrXPdZKCvhATSk9G05zh8h7NpqhtNqfwCJ8_31k_IFRYcJljBi4dCCSEWjpM9j2SSq0W99jh7sAr8F4CKUKk3K7b_Ju_JddGC1QCaUoCaUbZFe4gGe6S5nsNzSfOFq3rcY2RFavYpk7YEdO1ljTajbXYSUNFNrYqX7qd8tIVCmIyQ2i5Pxp8MisIYAjuNSr0FkCKAc1g8LZFy5A-VMp-47I_K2XvqkLoGVPDFNwwBTlMwQ7pj-doSZ_-lPpP4kap2uX5tc0s09Kjl3rz9LSLR9_lCKTtgAiki6-rpIoBuAvV0y4DVtMkkVMV85LEwDT81QBw1K7JfokAL5ueAu8_4LAZOO-UDwLYmnAn6VrcR-M_5vZTvELafOTPr2k1WwxiLiaB4ilWHj_ox7_px--qj__Uj98ZI2qW1u4GPNfcjzV-8E7uvMqYa6T4epGJ8yvi2D6anfT0-hW-MfvTGyVCTY5H822FdLAakWIcrDg5QRSv2tHXoqNi5cyI89Uz43Drc2seR20Gsr9ShSBlAzl1L3_DSER-ZRw1aQGklUbE8YWdanCgGFVjJ9yk0sd1erWkCXc0cHclL1AfdbNbrBNM6Q1pzm22bGl9W_8yeUrt3s4wSDn4Gqdy9jUq5fgL2MhRo4F9L6pCKheNpH7RTmCbN30O-NrOtUGszLWF7gHbyI5KR720gLvM79o4kQ3PsJ92u5iTKlYpD_FUAVLUrNEeIkWA3Qd9xwCRegkscKpMshBAMWktj9Pa15xPL-ajkbd5q_MR5QPe6Jkx0F4oxhf5xcS2TMphO08KwMQhQZJlc46lmLz8JrR6eq3qQBIu6lpEBrEA1KKU7-6qV6WUcjbsMmOUObI9qDKxx-hd1FW_HPX3jnuqxTcn2mqDJ_kZa7I0tk-pzWHInMlt68sYm-9htBy3czVaqb2Dfb7hcIs7DWS70nkrneLmBZhIq0h6tDlQ5ttJgD8t5YSa5upI-YaGZ265YYyGwo83LkvcVednvSPwXlwT2Xt1KMnu-qossxWCwnurPBa1KqJO0zzqVA6MIUidZ6mvMiKp2VIy48xJ5-N0kFmcy4c7VYn2mFsx5YiPBm0RvaYh7JTi1zSMnXLwOrfKTWcN4fIP6j4drcq3Qa5Hi6WM-3r0pThcEg3ZyVGXh-tpBDCF5QFTEax0HsWnUa1VyT2UIvHAcylSDzyXpuh0NSy9sx6WVpVMBIst5yJYcB6g58d5iJ6flZMU-QqayP9OHvnfqUT-S6H9YKcUxH_9bGct0L_uDMpeEMCQ0liPkYyf6O7Txo61t1-msgaBZTLLHgdxgSXYWDPeYA0qT9IbhAxfsh7LyR7LqJhPA0Dm8PVMSukUaRjnCZh2zh3K-7cOLTqkAr_qvq4DTFfcuKdP2NUcJ_mQSmjJe39s94t1yaGuI5U51pne5ha0OBHSeflQSNe5wfuXMNKSnwol3a2GU5NlzVe12UogTUWKZDxbrraZtEOn0Kaw86m-lD1C-qYdNk2U1tad2vFuvajF1VXDfkjdQ7ClPFRfcyJzue22mV1pD4UsMdfXcCjv6vmzQhHW4qCnz8CTHt_qdlmblnWDJDryXcrX3wT8ZKJltxFwrmQMfswTtS-IrtOst01B4eWVlGoOu7JOLYa0Sx38WHr2XMLCJUwXzxDjKKG4qrlLR05puuNY9ZG_3zo-fNWXa1V7fXV69PpNnwzHhMjwVVbcciQCRIOgytm1XIstbo02Vm4Cr5l12XQU0wYdjrH3PPuiTsP0i4e7CHvjHDTarHXzC4rxQV2lg0_ElvjiY2UuFZa3kbokXXV8tr93zKyl_5vqv7k47L05Oz4wuQJDXTiGWdb__xhGYANhbk7-sB4BCEFmL48Lpx-sjKDOv1-qhNeC8VYkNtvVJKd2W3lHqtnPIslTFBdhiKKM_A9XxsGxhnJKCsQvtuUhjhyDzgfHxn2hs7e_vT48Zdbj0rynOU5YrXE8ysydPqKEu-KI-IKm5wftfH5ForZdTdqW57eWzZWuSsX5_Eplj8zPaZpfgPnt_XR6dnFCoCAs4NKeOr887h1umqvObJB4SW0QjiuX2ur9kpviOmG94xAd44KUQjPVPzw5P7zY619eEI3WF4TQ_zWu_en-N4LasbtKX0IjOn54cURT2T87Odk71bDOM3FwCddIzVBy3tqzy30DkdiGCiYA5PPn2jTH73S2vF1Km6-F1b4ztfPKWpFUT9NtNh6Wk4AdU3-nnJPfWcu0l6gCJMDxZuOBLzosRl8fc2dV3bX8h8wj-7Cb3PAB2cgMV-K21T3uNywQXC973F8rVrC2NryoZob0eX01EFHSDrHOCxPikQVmrx_27x5wkTUlxxFXkWkppO9i7Uq2ZbO3_y3r8lVfojvr4XYxXLVlw2197R_xKfBwClBfw_ecTmDv8AAOPV7YwPDn-en7WqHoWPwep7UMmOvkTm5cf-CbaeqpeVSylW8umqjgot3kiMiNwfXqTZlSqg2N0VCbFQmpp-YuhP019JEnKBp6IorV0ESIV3M3fCdsvQlSfu3c1Df0NMGthPV2mkWt90Unppo5Jxlnl_3e0cGhJiravpe0Hm-5vpVf1l86c6TFp5_T0Ti9Gmcl15_viIGE6jpIPrbKMWhJoLx_P32GQ2e-LZ4ZazWYDLtCucWVc9t8B-j5D2qwg5wPmTw6TsYRQ-3VYjSBP8-fZ5dzOqH76TKr9oprRLhHBPJGM66mcziR_RS_5qncqfBzcMW2oEqlqDNGKzfrfx3RXGVk2NcmVwWJSzzG34oYwbhZUdQNEp8-kSTsE16lWs5JBbRz30suUCFxw33dXS25pBXQaNKu1hjwrCz1TD3jQr2UefwVtzOQxUi7I-KrX86uW1yzGh8ec24IlAsJ-LTUE98abdOmvELFFmffLVKXm-pTIVHYWoNKNFg3o-2jXokJdBLz5eUPSn-e8QPiHvobPdFfWlTP3BugB9-Js1M4_OMUoyvmt3YJoLy7d8tse-0Vi5rteWy_OYSn9xsLPWnYKFqJoykHqyBigomJyZ1gVhL2Li6-TnaqaroRdHIMRFdT77UW-akqLt09TvAdeffi8pz8ueOzs3PVHLClNb7LM73z0fRkNsxKrMdSR6fnl_2PRASPL89lGE-xgOZw_HE3orN2lRGFEzcFl-xNODOd4tjO71brfYtA0obU-ZN7LSnYq-xmNCUXPnDNFQd-k0WK9ZsPlnm3QSosSKXOJj0yt63JaLCYwZz-X7UhwqxevlQxnjfHkbWnjfcF-YKbsLYRX4VTo-fP2-aWOF8ck6vh0n_LC9sfjBuFGuGH_M5s6R43ssF6jrhLxOGBnZpi4gsUz1_w7ZkhrmTw25UoidVNicWTxDYLHKTjwdn1NUHCIK64Iq97o60tlVHNX9PR6tWMPNkpEa7laDZtse7VIdr8mnmp0U22Osg-jwYZe78tzpLVnYp2ucEi--OO1Hzp6r4ZXv4Ogh5dAgWsif_H-JSWRt61sPSLE-ZmQXqN6yGA49HJJV6GG10tzIukM6RQEHy6elgRRuewq3dzWf6axdevdi1Hk3-iVk00A1030CvZj8YW8I0ar_2YVStu_pQzF3zOx7PZ_MkevGYTxfJWCAXCpdkU14lKNYROSPMKP9FjKhwuLijniXaqWCzcWb6ojIukzPT1tWV2jctXLCoZ8RdIvKk3f-oaleT-dxVqzw5HfvFS97lbFNUvZtpPpP7FjQI9Cdyx5hCPcVj-1Q9NyKH5iPrX97WLXGjlyNSyw6u1Y4dq-z89HIExtOxqNhcZ2Q5Qk789str5twPtOG4EBiFvSnMGe7q852ia6epJxzq30dX0g35WjkhVo6l6wc3NNVr06nXbdv0Vw-95Vy6PGV7FhTeGWPVKnDa1W_wvGN5sbU_vxmNr6wo5TP47xGLLC_jvW9uiafO_YUgfP6cL_Ynmqj-l8_nW9hb-RZZusPX1_wE) (view-only link; the same link is in [`firmware/swasya_sim/benchtwin-view-link.txt`](../firmware/swasya_sim/benchtwin-view-link.txt)).

### Or import the ready-made bench (1 minute)
1. Go to **https://benchtwin.com** → **Start building**.
2. **File → Share or import a project → Import a project → Choose a file…** and pick [`firmware/swasya_sim/Swasya-band.benchtwin.json`](../firmware/swasya_sim/Swasya-band.benchtwin.json).

   You get all 8 parts, the 21 wires and the sketch in one step. Circuit checks show **No problems**.
3. Press **Simulate**.

Build it by hand only if you want to show the wiring step to the judges (Steps 1–3).

### Step 1. Add the 8 parts
Use the **Parts** search box and click the exact card.

| # | Search | Card | Job in the demo |
|---|---|---|---|
| 1 | `ESP32 DevKit` | **ESP32 DevKit V1** | The band's brain |
| 2 | `GY-87` | **GY-87 10DOF IMU module** (Motion and IMU) | Fall detection, steps, heading |
| 3 | `NEO-6M` | **NEO-6M GPS module (GY-GPS6MV2)** | Location, safe zone (Alzheimer's wandering) |
| 4 | `potentiometer` | **Potentiometer** (Simulated starter parts) | "Pulse" knob: stands in for the MAX30102 |
| 5 | `potentiometer` | **Potentiometer** (Simulated starter parts) | "SpO2" knob |
| 6 | `DS18B20` | **DS18B20 temperature sensor module (3-pin breakout)** | Skin temperature |
| 7 | `button` | **Tactile button** (Simulated starter parts) | SOS (hold 2 s) / "I am OK" |
| 8 | `active buzzer` | **Active buzzer module 5 V** | Fall countdown, SOS and wandering alarm |

Circuit checks call the DS18B20 module "wiring-only". The sketch still reads it in the simulation (`TEMP 1`, 22 °C by default).

### Step 2. Wire it (21 wires, no breadboard)
Click a pin, then another pin. ⚠️ The ESP32 is a **3.3 V** board: never put 5 V on a GPIO or ADC pin. The ESP32 has two ground pins, `GND` and `GND2`, and several wires may share one pin.

| Part pin | ESP32 pin |
|---|---|
| GY-87 **VCC**, **GND**, **SDA**, **SCL** | **3V3**, **GND**, **D21**, **D22** |
| NEO-6M **VCC**, **GND**, **TX** | **3V3**, **GND**, **RX2** (GPIO16). NEO-6M **RX** stays empty |
| Pulse knob **VCC**, **GND**, **OUT** | **3V3**, **GND**, **D34** |
| SpO2 knob **VCC**, **GND**, **OUT** | **3V3**, **GND2**, **D35** |
| DS18B20 **VCC**, **GND**, **DQ** | **3V3**, **GND2**, **D15** |
| Button leg **1**, leg **2** | **D4**, **GND2** (internal pull-up in code) |
| Buzzer **VCC**, **I/O**, **GND** | **3V3**, **D25**, **GND2**. The module is low-level triggered: it sounds while I/O is LOW, and the sketch keeps D25 HIGH when quiet. Use 3V3, not 5V: with 5V on VCC a HIGH pin (3.3 V) still counts as low and it beeps all the time |

Circuit checks (right panel) should say **No problems**, with "GY-87 IMU is ready" and both knobs "ready".

### Step 3. Code
1. Click **Code**. Delete the generated code and paste everything from [`firmware/swasya_sim/swasya_sim.ino`](../firmware/swasya_sim/swasya_sim.ino). There are no settings to edit.
2. Click **Check**. Expected: `Compiles.`
3. Click **Upload & simulate** (or **Simulate**). The Serial monitor shows:

```text
Swasya sim boot WTQ0UB IMU 1 TEMP 1
[HOME] set to 37.774930,-122.419416
NN2,WTQ0UB,1,75,96,22.00,0,37.774930,-122.419416,0,0;
```

- `IMU 1 TEMP 1` means the GY-87 and DS18B20 answered.
- BenchTwin's GPS always starts in San Francisco. The Swasya bridge fixes this by itself: each time the band starts it types `HOME <lat>,<lon>` with the elder's home from the app, and the band reports every position relative to that home (`[HOME] set to ...` in the Serial monitor). Moving the GPS **Lat** by +0.003 is still a 331 m walk from home. Without the bridge, type `HOME 12.9716,77.5946` (your own home) in the Serial input.
- After that, one `NN2` reading every 10 s of simulated time: `NN2,<boot>,<seq>,pulse,spo2,skinTemp,steps,lat,lon,homeDist,status;`.

The simulation sketch takes its heading from the gyro: BenchTwin does not simulate raw I2C register reads, so the GY-87's compass is used only on the real band. BenchTwin's simulated time can run slower than the clock: wait for the next `NN2` line.

---

## 6. Test it in BenchTwin

Status codes in the last field of each `NN2` line:
- `1` outside the safe zone;
- `2` fall with no response;
- `3` SOS button;
- `4` low SpO2;
- `5` abnormal resting pulse;
- `6` high skin temperature.

Add 10 when the position comes from dead reckoning. The Swasya app turns these into family alerts. All controls are in the left **Simulate** panel while the simulation runs.

| # | Test | How in BenchTwin | Expected on Serial | Checked |
|---|---|---|---|---|
| 1 | Boot | Simulate | `IMU 1 TEMP 1` | ✅ |
| 2 | Vitals | Move the two knob sliders (pulse 40–160, SpO2 80–100) | New values in the next `NN2` line | ✅ |
| 3 | Wandering | GPS **Lat** + 0.003 (≈ 330 m) | `[ALERT] Left the safe zone - may be wandering.`, buzzer, status `1`, distance `331` | ✅ |
| 4 | Back home | GPS **Lat** back to home | `[ZONE] back inside the safe zone`, status `0` | ✅ |
| 5 | Fall | GY-87 **Gravity felt** 0 g, then 3 g, then 1 g with **Tilt** 90° | `[FALL] detected: press the button within 30 s if OK`, beeping | ✅ |
| 6 | Cancel | During the countdown, click the button on the bench (a normal click, not a tap) | `[FALL] cancelled: wearer is OK` | ✅ |
| 7 | Fall SOS | Repeat 5 and wait 30 s | `[ALERT] FALL - no response. Family alerted.`, status `2` | ✅ |
| 8 | SOS button | Press and hold the button on the bench for 2 s | `[ALERT] SOS BUTTON PRESSED - needs help.`, status `3` | ✅ |
| 9 | Low oxygen | SpO2 slider below 50 % (SpO2 < 90) for 2 min | `[ALERT] LOW OXYGEN for 2 min.`, status `4` | ✅ |
| 10 | Commands | Type `STATUS`, `ZONE 300` or `HOME` in the Serial input | Status line; radius 300; `[HOME] set here` | ✅ |

All 10 tests were run in BenchTwin on 27 Nov 2026 with the imported project file.

Tips:
- **Speed:** the speed box under the bench (`1×`) goes up to `10×`, so the 2-minute and 30-second waits pass in seconds. Use `1×` for the button tests, so a click lasts long enough.
- **GPS:** change **Lat** and **Lng** one at a time and wait a second after each. The new position appears in the next `NN2` line.
- **Button:** the sketch ignores presses shorter than 50 ms (debounce), so a very quick tap shows only as a blip on the **Pins** tab (`D4`).

If a simulated part cannot be driven the way a test needs (BenchTwin is in beta), note it and show that step on the real breadboard.

### 6.1 Send BenchTwin data to the Swasya app

BenchTwin has no internet for the simulated board (real web requests are only in BenchTwin Pro). So the sketch prints one reading every 10 s to the Serial monitor:

```text
NN2,<boot>,<seq>,<pulse>,<spo2>,<skinTemp>,<steps>,<lat>,<lon>,<homeDist>,<status>;
```

A **bridge** that runs in the BenchTwin tab reads those lines and saves them in the app as one elder's readings. Events such as a fall or SOS go out at once.

1. Start the server (`python run.py` in `platform/`) and log in.
2. Add an elder for the prototype (for example "BenchTwin prototype"), then open **Family & device**. The **BenchTwin simulator** card is shown to the owner.
3. Drag the **Swasya bridge** button to your browser's bookmarks bar. If you can't use bookmarks, click **Copy code for the browser console** instead.
4. In BenchTwin, open the Swasya project and press **Upload & simulate**.
5. In the BenchTwin tab, click the bookmark, or press F12, open Console and paste the code. A panel appears at the bottom right.
6. Click **Connect through a window** once and keep the small "Swasya relay" window open. Allow pop-ups for benchtwin.com if asked.

   Why a window: BenchTwin's page may only connect to **https** addresses (its security policy). A server on `http://localhost` is therefore never reached directly. The relay window belongs to your server, so it can upload for the page. Use **Chrome or Edge on a computer**. Browsers that open pop-ups in the same tab (some built-in or in-app browsers) replace BenchTwin with the relay page, and the link stops.

   No window at all: run the server behind an **https** address (for example the Dockerfile on a cloud host, or an https tunnel). The bridge then sends directly.
7. Open the elder in the app: readings, the pulse chart, alerts and SOS update as BenchTwin runs.

| Panel message | Meaning |
|---|---|
| Connected. Readings go to … | Direct upload works (server on an https address) |
| BenchTwin only connects to https addresses … | Normal for a server on `http://localhost`. Click **Connect through a window** |
| The browser blocked the direct link … | An https server the browser could not reach (local network permission or certificate). Use the window |
| Connected through the relay window | Working through the relay window |
| Waiting for NNDATA lines | The simulation is not running, or the sketch does not print `NN2` lines |
| The server did not accept the device key | The key changed: copy a fresh bookmark from Family & device |

**No duplicates, no loss:** each line carries the band's boot id and a sequence number (`NN2,<boot>,<seq>,…`). The bridge sends batches to `/api/ingest`, removes a reading only after the server confirms it, and survives a page reload; the server stores each (boot, seq) once. The app's **Device link** panel shows readings, missing lines and duplicates ignored.

Settings: `HW_BRIDGE_SECONDS` in `platform/.env` sets the line interval (0 = off); `NN_BRIDGE_ORIGINS` lists the sites allowed to send readings from a browser. The full sketches print the same `NN2` line over a real board's USB cable.

---

## 7. Move to a real breadboard

The real band adds what the simulation leaves out: the MAX30102 pulse/SpO2 sensor, the SIM800L (SMS, calls, uploads) with its 18650 battery and capacitor, the vibration motor and the OLED. Use the full sketch: [`firmware/swasya_esp32/`](../firmware/swasya_esp32/swasya_esp32.ino) (ESP32, recommended) or [`firmware/swasya/`](../firmware/swasya/swasya.ino) (Uno). The steps below are for the Uno sketch; pins and parts for both are in [`hardware/README.md`](../hardware/README.md).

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

## 8. Cloud: Swasya platform or ThingSpeak

Two options. Both use the same firmware upload format; only `CLOUD_URL` and `TS_WRITE_KEY` change.

| | **A. Swasya platform (recommended)** | **B. ThingSpeak (fallback)** |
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
% Swasya cloud engine: personal baseline + drift + early-warning score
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
  webwrite('https://api.thingspeak.com/alerts/send', struct('subject', 'Swasya early warning', 'body', body), ...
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

1. **Hook (15 s):** "In Bengaluru, parents age alone while children work. A fall or a wrong turn at night can be fatal. Swasya costs under ₹3,000 and needs no smartphone."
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
