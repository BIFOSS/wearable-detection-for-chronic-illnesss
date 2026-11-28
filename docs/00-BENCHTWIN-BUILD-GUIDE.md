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
[Open the Swasya band in BenchTwin](https://benchtwin.com/#view=ztX0LVxvH0u1f6fCteyzFI3neD3DIIoBtvvA6SMSOg6_XIA2gZb2ikYxx4v9-a1f1PDUixGtdzlkg9XRXv3ZV7arucf7amseLZbq1_cdfW6vRcGt7a2VtGVvLh3lCn5N07tj09cvWtmlsfeXfi9mS_84Xszm1-2trPrtPFmiYXlPVwWw4mt5ubS8Xq-SbsTWOr5MxPTzsnZOkb0bei130knZuHzphIP10POmp4zT1tRyNpYR6sEriX_9OAtTRyWW5C6foYtKZJjN_Uu3C8tZ7KMk8PTzr-Cfq9XmvLNQthM6pLQt8dMjzGf1xzJLg89U4TdSn6ey6LNjbLHij2NArie3Nz-w1qX55mYepFV7bZmcyG67GSaWLpqGXZX8aTdUymczLsoNC9vVyWoaJ2zTiSTxYzACF6ZLwUhZ-1lPXq-VyNi1LD0sjH0068WA5-px0rldfv1Lryj56j4_9F2ny7YOxdT9aJIL1mDH492_7-yTrmmH_t_ObwwAezwDn_0k8J3KwKzfj5Asm8Clvs5vXTkiQ1XWNLRLrdk3XjtAxddExu5ZlmN0oMuij6VDvY-rnDyp2pZhKXSrlyl7YDSPD6oZGx3a6KEbdjhV0g9CwzK5jdCzqBlKGG6QPG6XPqfAP06D_fTC4lU-9ONLKoyKrawaG17UdauBYVOB0zcgIu34IMfTd67rUhEZG4-h6KAnR3nK7nmPYXdeFEBtSLK8bOobT9SCGvkSOYfld2zfcrs-1om5o6SKvGwRURHOljlA3MnxaARQFEExFnk3DMG0MiUYcoEcaQ9S1HBR5PBMXa2NDuCMLaPNvqo92Lv21qAWGbvMioYjWLex6qBQFHz58A-I0GF6fHhRgkC85GGzfsZ1wHQxUbTevXQWDZdpeAQYzKrYrKoHBzrbLyrHg8DqtYYF2yRUs1KFQlz1skr2GBCdHgoXVoqoekIBGoY-d6AbYAs_HNqPARQH17Xu0pTb2LyCQYWMcm7bPAZ5otbHFpkMtQ0-wwSUBo8jzBRshNaPGNjdGUci75HejkB-gpU07ZHNTGinJRZGLQVIRdWjbBBQBTMTgox5sGj96cExdRrDk5yhzWJyL1aLnDEnH55HYeELPeU6EJOqQUeNQd6EUeQGjhkpCp4qa3sFegZoD2yqjxkrCMGkwIdRmN69dRg2N0SdUFybEaTYhfq7kTgYbl8ddh03Q9e1NBsRpNiBV2WuwCQsDwloNVPJCm3rtgZgQpSZtCRX4DDWqB1A7jBFsPKGctpJWXkDisNJHFoHN5yICEUEmIIPiWmI9IkCDzAKBzxHjEQQoCiwMwBMs-IwsH0YtDMR4eBaKXI8w6kdiPBxuaBmBWCsn4tHRcxgHhy2Fw9j2YXEwT1egwgpCQ0FvnglYEKLEDgWo5rmspTbDmbrGVDwf9XI7pIscb5Md6u0flxFllxHlOrHpBg2I2j_ezWvXnJJvlexQ5h-egCiP9ixYQ1TJDq1Dyv0eSNl1RLnYUPZvNtbZBZyAJpvRxAtrwlvatlicEGjyURJAXekLuRhYGY_Q5GDLtbEJsHu0sWzeaEgAGCyKo90R6TtNLYR5cbsuu6OQ_VgI-NDEGSy2LqIxw8uJHYFtCaEdvpgW1wSYSXzoE8octp_swQBFdm0YKiktUOXjAekvO1yyuxG7SVghT8CCyXmADPwdVsFkL-kybE3xnD7bYTFmgB7k-2Q93QJ6lhR5G1yg8x18yHmUD9leuG7MTN6AHHklM-RXfSDREONpXKgqedgseZMpM2UvCD1wbKGNBgEvPG0mlXVsMQEhqBDvccfRRsqGkw3hejqE2Eg7N4ycsNXxBVZkupjMEGo6oUCB9Mm2hGZ1yJpAuq1BQAjF_MQumYRCwAdlGrfkgsi7klGlgYGFBYI_ATaJA3WypMyEPwi4yHWqG_3vuY6zmevQZlW4TkY86jbGafBaNJGottGbiU5d8LBR8No-B2sGxsVGw8AwaSHFMdg0WMIS2YuE4p9CpidkayJSIxeUN2B35KJD2lhiCV1fGIwPekq2KzMdttj4CP7RYfvCDi7AL1-Mlx2hWx9gCEQ9yV9ZYNEm9t0NNJnxeCODtW3svyt28eJdxVPcuAPbHK7vYv_dbl65pq1Wk6OQQKEevOj4oUw9KpvoAYuPOwktYdgseG0To1xZA1FW3kMHDVgXXaicj9XuWKK-Idy86BgZRV8HKrCqRA86rjgXEMcIIyV_Q6NmqwmFDdjURlBipiiksdr8BtBipjpEN0BtMGKoMUdHDqwxusA4TGlLKuvbgoQODSELWGjnA1BqqDarLEUngcPQYNXmSbjMkwrVliLf26DZ7neYcPdREx44GR-t6p-dgQKb4-VbamtQkBvzXPhoWnyOJP_Biq8LHzYLrwCjqtxY604W0YJzsNnucFBIqw91xxbR1kfsKF306GMnOwEL8sQocLxAGwqvG6Jr4a3YO8IFxSXw2cIlsQMUathslMkbeFwWAVOk7Q5iJ5-lga0SHfG7TGl5pAQfxCw-wOEIfeyQ-qOpj4EQQkMu48Dahjdh_8RlEYgFlXm5dekAKgF3YYOYWFzGBISGAl_m8uiI1pFwGrGPMg5wOp4HnQDLA1uRahHgT5P1URTxZH0b32h6zGA49u_4ngR4IWwdB44dn5XOAvFgHesEQlfIm4Wa06DIAZNGgO4GVQj_e-fkPuacIsfxCgiXSEHQDOFQQ5jWDrmPNQhv8E_rsofNsusIZhoSciAuAHYMjnNNDR1GTgCDZwlVIJtEyMIIGEuhoBUAhneixkEGVw54aWfJpmRodZlKUpydbaoV6lQN-y8O2To2KwdH4nnY3hH3hbgpAuF2pJBdHgqZcltcCIrMrTmoiqTM57yRZAJC3Q9gHKAQntXU_bhian0EYOxEudCHElAPPqAriu3xHnjwHbZm4mCO6IAtLhSMtcULmCgDCoatAUgUGlYU62c4lsT-AHhkaaA6doZwWlVGqoMwtQrVs8t-KVZz3DJUw8R243gdqtRmN69ds7ZRydgWYArLQF3LGHnmGkgtyfQ1YbQqddgotY5Qt0gVWeKOmdQUMX4HSxRiQW2hwWRjfc7EkakElxcbCzwgG0htxXpGvKk-rEOgTRECGA_gEXfriU6wUUNgz1tmhtrMOlxmMy5y4HJsjwg_lEQBgOtzNySYFokbU2AXsN0izWPfrq0vth-jY0SJ9cWYyTiGXbHQIScGHHB6OHsxvSbPLcdNkIHbbQaO9x1u2tvspgnYbhCtuWmdA66buE4p81y46Yh3_qlOWosYbhC9wUnrpDN8NDBgMXtztI92mUFSAVPuDkdiHKKC0LklBCHSAqUTWRHYvCVxk63RiLgsMCTCJ_Ppedr2IW3oQDNIuuwREo_svj2P6Z-lQeSx0yTLRraWeV3Hlqwj57VpIL64ZiiUzTFMR8fvHccB37A5gAfApRAtuCaWlOdnwbvYTDl4wFzI-SWbQ33QQrZeLkeTNMbAYl4optxjX0zTIf_OcxNH7sOe0QTAetmual8uy4G1DHShtnWcecU6CIkgdx5xRgIDyPw3OfSAFQ992ZqCV7w6SmWdCsfOZTXY1127_c--3Sv59qbsFrnCHPhWM_AbgpbCuZeBvym3tSZ6uEF0Hfh-FfiMSA9b1NHnLYRZD2E_tsaUlDnACVcOSFqZD0ICCsC1tQkOOfkZYbxQHgGzBe9uI10B2GtdcFHTdjlwIaVyNexddpq0gR1fwmLAnqTZfEBDCBdeQV9NRrPP2QvP1U4_YjIbCMStDPesDD4vnmAEuGeeanuMcsfJsB-ie7KzHP2EGfh5pAzIjOm6vDagzy4j2nQ0-jEBizUc7CPIaKyNVfE9hjTn63C45rn6cAGYlrq-JezIdAXSmasPozVI5wSgCdE1BuCVAW2a8WBgrQM6ZwBegyE3wxzPyHICSQ3O36x5_wLFRcq_BuFc2rBZWh27pbys9vqcVrc9I1suDlYihD6auzrcysZemXqdXT6WIOPpZicEyIuF2CWcGThZrMVWy0GRJ-zV0a4ZRRIcIX8rUObTSdYVG5OnIvh73aPNngUhGbudUCOWXAcCnOwYEyQVimFjQpaQAkfArg_HhI_gZFFSxxHITYZfi8GD4wqZk8v6anHCjubh6jKHjyyNuv_3v8P_-4_6_ygoYFOLN5r8f1jx_3C8NicX_pkAVGUPN8iuYUnOfrBrlo5xIgQ5Hvt2QRd5MD4WZi8eiYnzA06LwW5pH27zoU3EeRkJQJAUAfekAXeQnNXM0MTCO5yDkbwAfKKVJWYsbTHhkDk_Lu5W4iY7klAokgSLl3l1m9UKw-HjJA2YAEdE2rI4mgvy-SE4iqUDIoTmKIS9JBDKiFxmqRHS8R22ejqmgUrZKPP1gDxXAm7YpFAbSwppIpTBViNNbGub5iKpRAYA8NbOmw0q61wHyeNAe3SiGGiraa44c8kzOYHWb_HlnGnCEUcNwt_hy_3HfXnol8IftxnE7jqIxZevgfgRZ-42g9h9HMQ5hnWiibaYo-uOpWHNzJQ5nk7Ww2MibRuBXArOLUvSUeT1O0HGS4FBh88CzMw_hzkurW7GSiUkgncnsObGLuRcpWMZMmUNYSfSGQKgVaiGk0W3jitwjTSGXaZx4Ku2JWf9CF4i7s0UyIpRdjlDFLEvhvvWkXkEGEMoDmB9DWPX0ycjNBgdhjvoH7c6DE50-RrI1JIzDVCyINDBeYBsLlljIDTI3HBUQqiXu-ZNAD34b8kzWxXPfHMdDkxzHZ4H_93NK9csrGlH3wNO8s9ryORB_38EJieB_MK2uvDTflf4o9AqMh8Gn3MgUvc0MLE5hDvEPK7mjmyhcAgWamDAN_DgbTauYngINiajhcMOWyJlm3ks7JkIynKeAR_gWszm8rhb7ggAbJY-gYexchnEkUQdjq0ZZchdIW6C9460R5ajULgUW19P6bguAjm-I8TmVAyiG7CJZVeTc0RuH_EpAII6P7O7UWZjdYRGcA2QrOBTQFdjlSImzlZxqvZ7sBr8bZWgWski-UN34K5xSGqwm1Wt4dQyC5yaedRilfP1ZpFqt_JTHFuYnW_AqeVY3XSBZE32cIPsGlZNO4uIxH6Zkq22GKy6xHE5u8xWNNLMk9OQbEZdHUiBf7ns8wX0tiQS5fjUzTRBMzc2jTresiRrZLENlA444EchQ0ry_zZn_nF2z9iR0MzhvChnkoATsWtylUX6dvSRbIdZKk4UDFBIN9NDjBqNiRva2mXwZRgwCNfTXXtsvS2GjxtqO-1pXeQi4jkV-Nj_1hNTk41-2LJJuXMI5SYJPq6AkLcOoWYEPeKHa7KHG2TXIZQH1aKmZIR0TG3l9NLyNCV0dCUOSygg6MgZmt5dPsXtZHlCuU4hrsjKwgScCfI1EbeUZpGLaiHH1ByEi693-MAI5gJpJltnOFFmCp_TKU4OPQOmAEghutnhUpY0B4okwSTIgKG0GEdewRgkn8VA8nWO1I_0daQCSujGL2Mp1KVutAFM4d9HL87KF5AqjnMYWtf-muPkNrt57Tqts0q3YsU-BPpyT_0epL6NqG-BSGhL8buvwWRuuABZlTlsllk_UubrEY6X3QLgi2KOXKRgj-gAt3x3S2w_zE3IeRBLAMO7IkkXGAYnuyOCrAKnE-X6h9wE8nkHtG-z5OJrwFjh60xy5c3j22uSFOHzDIsvHeBmUcT-MtQXC_i2kS05Ol_fLbDlCpLDNozjJXJvllxCCpmvsVV0TG3YkPuBA4zkdmTItpIZlyUHmQ7fHsKwMmdHrNCXuVjsxdgoupJzFziiBgQimSMmWoydJ7edTL6rxbjVdzW97KgCKReERA4XSr7F5cxOBZzfEXWEj0QdCJ2jetTBSCrAafoFkPIrSkUCsYTPfw46MtHDZtFNzA5V5GoqLymnSvRdMaQm-HBCEMSdB9qZeoxQAmLEHTiyL36Xr0n7HEHz9UQ-Ibb4wh0uMcgtXjPQF3Rhl-Qir4krY7iJx3lluRUjVpBD3exCucNgiNg02vpYG3aWC12HYwS5Ne5jy-UwOYcc0M-FtkSr0nWkZYIewgh6-v4en_FgKq4OdnH842eG2dVngjQKOVGCP3CBYNEX19U3AhGYcLbT9vWVYz4N8PXFLLHrHqfffX1IafPZDg6zSKavDyRxjOgD36DQOhLC0U92MoR4moeJ2FznyAO-tFRB-BNSQ3iZYRpP8HJE7z5OH2J1HU-HqhUqfp2nTU1Wo-EpwdviV3JQ8cWPqlR3W_2STAd3_fvRVKWjyWocL0cz-vgpWQ7uVIvf11EHyedfR0v1m2WoTHL3ano1VUqdTccP6v4uXqrlXaLOe8pWw2QyU9MkGaaGms6Wd6PprbqZLdQiicedu3gxvI8XieLXhRSK4-Folm6zNKVqHaIIgjHUZ6m6XsSjqa4p7_pYZufg7JWSn5t4PKbul8kAkzBUukzmNIi7JMbLSKp1cn5JO-eZKh4MknGymE2o7kI9V7cPi1lbyy3e91HZz3g2iLXE-CZRX2fTRLX2xl_vktEkWdC47ml4yYL6yITY6gsN7RO_h5OKkHSJraFlxlpgTid77xzTMm015xeBnit-cydNpilVaNHKoXK-O9QLDSIez_I-DnpW-IttqtJPmr2fkyzi5WqR6JrzVXqnX63JauJlm9bdbDykoaZt9UJdbR2peKLOfr3aUq35IklTNVxhSjxWXtnBbDVdDmf302wE8jKOkpdxSluQVzTQj1Esj4rH8WKioXP4OVk80CqpVNFez-n5MlVY2oXer2yhNFzj-Vy1GAyL2X1KHV4vRsNbqQ4R7QxDp6e28fJ6NlvuGi_T5M9dgxfYSOcz28AK9WmBDMEGwd0Y08beERQORumSimnh0h2WJJ-3lalmnwxlqdlqmY6GSQECgxaPJ_ycgE7joB6m1JFyVPEuk6Fcws89b65xNS1tlqfi6-lsMYnHaLrEjGWgyld3o9u7td3cUc9ptX4i1UlHrKU3hGDCezwkAYNPsymJ6HIXfVolWiFaYEUNpymWkSBGKzyjAU9GpLMx4Z_Wu0WrSrt00lO38TK5jx_aXdJpXnboq9gTRsCK5ilmgbtodbsvUt6Yj_x6YJskpjPAlzYD8tBwQIuDzhezFc2H9_LoJDTN48x89AgWMQAzmcRo2MKrXsA915WHE5rYcrZob6s3ZyeHNH8yKWmxCPQZu2eo92enh-olqTSt5i7Nqb_Xv-xdTX98cTX9n9F0MF7R1r18O1ok3bvdclF_NH0gbT8fr9LaE7IXMBcfx7Qby9qzs2nSIOuAJhyn_WLP-PnV9MUL1an9KKureof9_tHp697aQ_khycPkZkQqcXG4d0AVP_YO989OD8gyWVrvSXBZZRLWqVPahsGM1zPfxG3lm-1C4MHhq73L4_7HC5J72ft4omzTzAQC3x02crDNq1TFtH-0m1jmHXUXjz8nQwxgPlEdwipZjaNevxDd6x-ef_y1BHQQ6xsR_TYZTa-TxS2b5s44md4u72j3pzCOy0LEq8PfDi8-9n49Ov24zyIcoqlaxP2C9FR0QzTf7rhqX10n0LLBDEaveb3trjo_Ou2tObW2Wl9vqvixd7AnttySjsXhUGmt2v6xVLMr1faPq9V-uez3z04VWQOpps0xKSSxUdUa4W3IKe0VmYBxZzVvV1sTtN8eXRwqy5PWme0_-G-9l_fvDy9oMLpe1ULLC5-KYjTVInZByFHEK0pdoflHjJJ-js_esghootOZ03Lr5qRwtNS0eZ-TsVouRre3ySIhfNFipsAJucO7ke4GikoTIryQuHo_r9hvvzl6_aZ4Qor48eKd4MbyZRLaI_ffqdtZQtpO3amWGAe7XW3az5oG0hReFG97DqvLdH7W__iGlslxpdo8fxWXapPqrtcmz6wcvaj5G7ZZ5avpG01rtMm6nafyqWW3dwpFoLaXexd9Gwv_-vzozPJf0EBbZR8_xnaBqanBHdl0NcSMMQvq7573AnxPFbMvWS90S55LWy01ma9aMFFtKtPWCrYCf1slTOHxmtlit9NjKtL6j26Eis2a5XTZ2h5uMGOiWgOifgpe-Wj4R_iBZLHaKy7eOz69PPnjA9n2qy3Tsh3X84Mw2vtln8zU6zdH__vr8cnp2fl_L3r9y9_evvv9_dUWtV-Rzjj2R0Jd8ufpjNqaPEAqpaW-W6CACBs5ff3oZjwDTaWJ7esSGs2Yqsbp0WRFReTK4X3vZCWygkpPIA39GdEwLR3fe2T9kwttgLNRSGewmMf0lyvzF9p5qSLDFAN7QmV1g5wPOKaVmy1yKfqrlqN4CjTiPS4ujVkaz4eLU2lHnw7zT6A6lVUh_pH3gM8i3oCXPVwsTooJoOWJbspbhyq9xYCKnp0-21HNPzCLVINwaqhz-lDlLIbCGKdwOA_JMl87WdGD5LayW5qEvUftYraymsmX0XIf3FNPBDY1_87bkkxXE_WK0N4jbpeov9Srj0cHx4cG_X11cUhbcHyMz0cn53v7fXzq9Y-kaP_s8rR_cPb2VH0jSYUI5n8_aTnAyjQd3U7J4BGtvOWn_QwrI26zqK787UVy805q4OPvxcf39NEqQXpO1IoWhGiznlDzQqd4PCNIZjRqmnxZZgTBQMlUDcZJzEaxOlqyAcs98MKT9A8X2vgXDUX__9va3MgJnNkMfhnzdTx8s8i_r1VfipJRxWUvGehPJbUhAcvpAQUN-gu5rMsprZkW1ltyADGYDNlKsAUQRKQEQFkSQcMGAGIpBqvFAlUlvonHWJUHUsJRSqOMp6Dtm2yc21VvDo_PDy96arONky0dQkda8nkcU9CsP86Kj7FdlBJ1_kuGmPy5Ijs7IC50S4H4gqrABb1UZMw_TcCXpckXmmqL2hH7Iplt9SM5jLQFUxJP01aLuqSAhLpAWGe38dyyLAeZmZudQsoDS4lZSmxJLdNz81qLBKGDSv9cLFtf6OkXEvpAfx_gB75hmXj5R-kp2DExwBbNAw1HN6r1A7mi7pKi4-4o_S0ej4YtGoeWmOmsQjyi7jCMVl79brZatDAY30RcnhVPRtPVMqEHz5XjmJgYsVn1f5Ttlsd6p3Z_Ag_7-2_6-FL5lYFywLM3JtQmQ9AtNTJUFaG38fwklc2oIAemhlur2Y1K4sGdIvI5JH1coAn6r8qBp_5JUZQ1HqWt9k62JmXtGn1QPxCu1X_-w7U7qvbwZTaYtTWrVYTdvC-vAf7BlWzen2ejIStSqzrACc-yrGHZYGl9J-kOIfh2RE7u7WK0FK4gvNLICCKRmm-bFMXrZtHKRk3RI1vGnzK_mWNnutRhN-LcssH7ufp1W7XKnuBnCs8pUJfFXjOU2Q5krop81fmzdtbRczKzUkdYVZdTEa2rLeQRrrZorpVyoTD10mfGs3rR8-dMTBprrvV2t3iCRJCZJ4rTHOZnzXdobUivDWU_pZc6qdnYZWlNf2D_r3exNhghF4byn9C5kI9NdRuEZxSL1QmKr1kWf_8ZdpImQOajlbMXg-wpfmhB2liYY6bo7Dk5Y7Ig85tQeYeqabv7TSUIEGr4MBgda2vfuKRAWq10PG0929GT2kQkCzVmJ8V2C9GBoQr2_CPt8Zeltls6fF8-IBUwXW5Lxg1GwuDcjIrzXAGVNWgLpDcpwx97x4cX_Q9qTSFoGtw_N2Jjw-ELKRkb4uyLQ5vh0KrTioemVtSKAZCSYvol-7nR1vhddXLWPzo73a7leg3hZYWtWc2HxNbeVK0NiXyT5RqRSgNFQCq4lCl-iO_b3VKOPI_HdLIcOZJ7dWTv07LeEroIP0gup6mhO0hnLJazAhTfvTnZ98LQOUbKax4TCaEIeQX2MUMifVbPvK1l2Ti_V6HGHYrzurfJcm96O07e63WUCLxVqviSrGO5IVk9xzc3VN7lh5X6nax-4VGx5G-QqMyZ1zqd7FEdIas6mjmJQV-ICcUno2nOcHmPZlPUzjaniLWeP99ZVxAqLLjMMQOXFALnAy2dgPoRZwytFvfY4e7AK3BNnQwhTmBu2vyXv0U3mRWopKiUpKgyY1cEWuS4S5bvNSyfBFu0rsc1RlasYps64UBM10pptBtrcZCGiuxsVb50O-WlKwzEZIZ0aH80-JStIIAhuNeo0FsAKRloBoN3LVqG-KFS9juXfa2Uva8KoWdMDWNwwxjkMAY7pF_P0ZI-fZX6T-JGsdrl-bWzWcalRy_15ulpF49-yBFI2wEROD28qZIqBuAuTE-7DFhNk0ROVcxLEgPX8FcDwFG7JvslUqfsegq8_wRly-C8U1YEsDXhTtK1hI9Z_Jj7T4kKafNxnHpDq9liEHMxCZRIsfL4QT_-XT9-X338VT9-nznRbGnNrsdzzePYLA7eyYNXGXONFN8sEgl-RRz7x2wnHb1-RWzM8fRGiTCT49F8W-F0UI3IMA6QtltSMLCsdvSt6KhYuWzE-epl47Drc2seR20Gsr9ShSBlAjn1KH_DSER-ZRw1aR6klUbE-YWdanKgGFVjJ9yk0sdNfJ3ShDsauLuSca-Pujksnsw-88HcLVnObfZscX1b_8qOrXR4O8MgRfE1TkX3NSpF_QVsFKjRwH4UUyGVi0ZSv2gnsM2bPgd8TesmQ6zMtYXuAdvADEqqXlrAXeZ3bWhkwzPsp9ku5qSKVcpTPFWAFDVrtIdIEWD3QR85IwcuiQU-pJT8PlBMVsvhU84bPl4t5qORt3mr8xHlA94YmTHQXijGF8XFxLayZP52nm6Hi8PRQ5LMOZeSHdNuQquj16oOJOGitkFkEAtALUrHn131qnTCmAy7zBhljuwPqkzsMXoXdNVvR_29455q8UF6W22IJD9jTdLM9ym1OQ2ZM7ltfTa_-Vi-Zdmd69FS7R3s84H3HY64yXfF81Y8xUE8mEirOE5oc6LMNSMPvw1l-Zrm6hz0hoZndrlhiIbCjzcuS9hV52e9I_Be3BrYe3UoZ5_1VcmOSMucgIkbmdQUTg3plexuQ5GogVJVnsS3yLy8ZDjkPpNl5LAsJ6krbYkiwwOWs9bV54yBSgY7d80qT1_v5OnrnUr6ushb5wPYKfLXeac7pTy2t1PKWL9-VvKGebJeJ2byfD1789xgFDl96XynlNiXrnP9rodQOL_-QGHYEsd-65kFLflJgfJYAtosVm42JPmqNisFsvLnPeJlKcWJ4CjqZgQix1xbfSkTYPqm-an2C2vrTu14t17U0oiqYT-k7iGcQ56ZrHHmXG67nc2utIfiG5jaaDiUd_VcdvVbQ9rn9BncwuNbnSXdWEj5zEPyuvku5euf5TdkomWWDDhXEqQ_5yc-L4id0Ky3s4KC1JbyWjnsyicbxZB2qYOfS8-eSxashOniGUK6EoqrxygllVPaulOEVhv51dbx4au-XMLY66vTo9dv-mT6J-T7r5Pijg_ZexoEVU5u5FJYcWeqsXITeLNZlw9wimnD-4fYe559Uadh-sXDXWT5oAdNB0gNnh0W9QMF4YNP5Bz42k9lLhWnttFSR111fLa_d8xGuv-76r-5OOy9OTs-yFKj2lJLyqZsp_8xamJDnt0b-mk94PHhuy-PixgHToigzn9fqojXgvFWnOO0q2c6mqXzjlQPe4qcdlFcRF1FGdEtW8bBoVU5Aw8_F5ryECrHoHNBKXDx4Ozd768PT9kn2zTvaY4TNmscfmdzp48o4a44Abig6bleO59fcS7Vrp5Rlee3dnglXZWK8_mVyh6Zn9U0Pw_z2_vl9OzihEBBWMDtH3V-edw73DRXncgl8ZLJJRxXbsfU-yVWZlt-vWMfHeOmhUIz1T88OT-82OtfXhBr0DcN0P8N7g_p_jeC2jK7St9mIfZxeHFEU9k_OznZO9Wwzg8ewIDXyMdQjvg0kc2pkEhswwQTAPL5c22a4w_6cLBdOiVcyyL8kNXOK2tDUtWmu2Q8LJ95dLL6O-UjyJ21g8USVYAExBnsPPBFZwHo62PsXdWZ9D8ctDBl3xR1DMhHJrhbs63ucZy7QC6xHGB8q3jB2trwomYzpM_rq4EAWvN_fQxGiMehFwc58H_3gIusKfFkXMSjpZC-i7Ur-ZbNwc33rMs3fRvnrEe2YD6OB0nacFdVehYtcKAFqK_he04a2Ds8QPyC68oY_jzXvm_l5Bovfo-z-BmY6-RO7ht-4Csu6qnHRuQr31w0UcFFuykJL1eP1qs3HQxRbViMhtpsSMg8NXch7K-hjzwf29ATUayGJkK8mruBO29oghOOdu7qG3qa4BB2vZ1mUet9kcZUDwpJxtllv3d0cKiJivbvJavHW67vpJbtl06Ua_Hx53g0jq_HCc62tYLzlRiQUF0HZy2tcspN8sVXV9NnULrs2-JZ5q0Gk2FXKLeEXHabrzw8_0kNdpDiJpdH6pRlDlB7uRhNEELx59nlnDR0P06Taq-4NYFrEyBvNONq9prP7Z4S1zyVOxVxDu7qFVSplGTDaFOkZNK3I5rr1RZHsFSVF4IMxwQpfVRaXad89aPltWl-R1OOJyFiAl8oJniiXv6ksz7FjarJTlVtGwchy6LvCm-1ay3yVS7unDxO-Cy51Ht5Tvz--OzsXDXnK2hpVvlBx3w0PZkNk5IXNNTR6fll_yMRg-PLcxnGUyxiFtX9uRrR2l8n5NKFtuL25nVCiCYTGU-xjfPVcr1vEUjaQZ0_udeSwl0nt6MphXSenZ3w8RVpKdZXao3s0qxUWJCKzSY9Mr-tyWiwmMG8_l-1IcGiXr5UIZ43p1F05IW3J_h-h3jxEd8EUaPnz9vZ9UO-NyF3DqX_luO3P2S0GjX8D_mVsdIFQRyG6DniKJ3DxZ1aRM3nh89f8OHxECeS_K4JSkJ1W2J1JLHNAgfxeHB2c0OQyBBX3L3UvdHWlsqo5tt4tHw1o8hmSg44Hc2mLdZFaV7cXyw1uk2WB8nn0SDhaKjFSeI6yWyXGyySP1ek9qU7odnw8sutenQRsU1DE8GP4SktjVziNfSN3OxgLb7B6SjgeHRyiVcDRteL7LWaGTKISEZcPywJo3PY2dVclr_mAfTbIOlo8k-utsntoOsGdyv70dgCXLnx1DtbteLgu5y4Yz0fz2bzJ0d02rsUy1txMMiaJVOcppdqiHuR5hV_pcdUEHAuKKdJd6pYLMIbvqeHe1TM_PStPQ6VyieMlQOhF8g7qzdfdY3K2dYPFarHBDS_d6T73C2K6veSzCdSweJATU8CVww55M8I7L_6oQlZNB8x__q6YnEUUFGZ2uHIck3tUG3_l4ej6TD50jKrhxk4kOgANfm15OXOvx1ox7IDHMbKe2N8gDNN7zm7knX1JLXOjyOqaWP9rJyhqGbX9IJnFzdo0au3zdr1d1d-5F25PGZ4Ffc9GGLVGyHa1W7xf8_pdmt7uhqPja1rpPD5X1QJDcfjf31mi6bN_0Un-vg5XuhPNFf9KZ7Pt7a38O_Td72tb_8P) (view-only link; the same link is in [`firmware/swasya_sim/benchtwin-view-link.txt`](../firmware/swasya_sim/benchtwin-view-link.txt)).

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
- The first GPS fix becomes **home**. BenchTwin's GPS starts at San Francisco. For Bengaluru, set the GPS **Lat / Lng** (e.g. 12.9716 / 77.5946) in the simulation panel, then type `HOME` in the Serial input.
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
