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
[Open the Swasya band in BenchTwin](https://benchtwin.com/#view=ztX0LU9zGtvVf6cypa88EjVC33mBIEcA23-F1GIiTGK5LzAhQeUaaSMIYJ_7vX629W695OD6putSpBHq6d79W7732Y3L-7M2jvCx6W-__7D0mk95W71H2jF75PI97W724mNuqZ_Q-97Yso_eF_plnJf17nmfzorf1Z2-ePcU5Bha3PaM3ziZJet_bKvPH-KvRm0a38bS31Tscnduq99WoZ1HNLMXw_nkY-DzP0OWZhvaqucpkyi33vS3ZEv_mt2Hgi6OTq_YUdjPFbJjGmTfrTiHd5RlaMk8Pz4beiXhzPmoLdRqh86xkgd9c8jwrelu21RJ8_jgtYvExzW7bgt31gteKDdyW2NH8TC1J9drHPClkcKus4SybPE7jzhSrlt6W_TFJRRnP5m3ZfiP7tkzbMHFWrXgWjfMMUEjLOO-1hZ-NxO1jWWZpW3rQWnkyG0bjMvkUD28fv3yJ8-49ut9e-8885OuN0XtK8pixHhEG__plf79n9G4J9n_Zv9gE4GkGOP8rdu3Qxq3cTePP2MDHesxu3TuOelvSdIxe0dtyTMtRISbubb0fWqaUhmWGoTG0TMu-MXrT297We8uUDjdbpuXcGD3q7AZmEBrSDIyhsk00o-9Q-qYfGNIybWMopelAymSN9MlK6fPe1vv3lmEZ1o1BozxDmjaPcm-M99K0fMM1lW1Ypi1vjPe2aYVGYHoBxNwY713T8QwpzSAwpOmiJcB46ZiubSjTcSBEQYp0zcA2bNOFGOmaoW1Iz1Se4Zge9QrNQOom1_T9G-O9sjER-oaGZwaQrnwIlq7pKiMwLYUlSdP2MWMQGKEpbTS5tBMHZ6Mg3OYDVPRPadoY50jTlkZIS1d0SGiS0ghMF51C_-bmKxCnwfDm9KABA_9Rg0F5trKDZTC8OT3YrXt3wSAt5TZgsMLmusIWGFR1XbLGgk3ntIQF11QOY2ERCouyJ6tkLyHBrpEgcVqWGbpAAgYFHm7C9HEFrodrRoODBilNzzUcU-H-fNNycDG2MjzTBp5CM8AVW7YRmIHL2KAWn1DkeoyNwDGkb1qKBqMpoFvyzDCgDzBSSTNUNNQ2gB00OVik9DChUqZrM2BCAp_vGco1FWawLd1m-QZ9jjabxDk4LdtiSNoerUThE9vmPdkBJiTU2I4ZBtzk-oQa2zEDu4ua0cFeg5oDJduokXEQxCtUyOhgb7fu3UaNbYaedFoqxF6tQrz6kdsVbBxa9yJsfNNT6xSIvVqBdGUvwSZoFAi9aqCSDtrSZw_EBGi1TB8NHkFNmgqgtgkjuHjbDFwDV8wgsenRh9JQpkdNnml5hvQN23Qka48Q0HAVwGez8vB9NPkSC3AZCx4hy4NSC3xWHq5Ek-ManumFrDxsGigNn7WVHdLqPNODcrBJU9iEbQ8aB_t0GCr0QEIzxGyuBVhIx2Q95KOb69ArVQRnabrYiuuhX62HdJPtrtNDo_3jNqJUG1GOHVmOvwJR-8e7de8Fo-TJlh6q7MN3IMqVpvKXENXSQ8uQcv4JpNQiohxcKNk3hXN2ACegSRGa6GAtWEulWOMEQJOHFh_PVdowMdAyrqFMG1eulY2P27NNi9SbZYYAGDSKrc2RY4aOIQOoF8d0yBwFZMcCwMc1FYFF6SY7NGDlWI9AtwR4HR6rFscCmKVvBp7hmzbpT7JggCKZNizVCQhVHj4ITJ8MrjL9kMwktJDLYMHmXEAG9g6nYJGVdAi2FltOj_QwKzNAD_I9z_SdBnqSm9w1JtD-B3zI_iYfUm6wrMwsuoAaeS015HVtYGB6xvdxoa7kyWrJ61SZxXchTR-GLVAY4NPBGx7ahopVQAAqRHc8tLWSUjCyAUzP0DVlqI0bVh56xtBjWMmQyUxoG8OAoaBs3BzRrGFohpCuNAiUov2xXrJMJwR80KZxazuwrp4pXWMIFuYz_hjYgQGewGPJCkvTpybH7l70f8917PVcxzaDDtepiMeijrFXWC3PlOHCRa8nOouCJysFL92zv6RgHFw0FAyRFse0DVINklkiWZGA7VNA9ESaKjRC0wHl9ckcOZgwNN3AsE2PGYwHeurIWnUo1vEh7KNN-oUMnI9_eKy8VIhpPYDB5-dpS2yHWLhvOr4mMy5dpL90jZe_Nrd48WvHUtw5Y2VNlm_x8tfduvPCa5WrDAU7CovOi_Yf2tSjc4kusPhtI6ElTFYLXrrEsH6sPj9WukMbA-gtOnhyHk57KPn5BjDz_MaUGXraUYFW9Xxj6LBxAXEMsVIp8YZJa-LB-qRqQzxioijKrtSvj1dMVEf5RG2wYjxj8o5saGNMgXVYPNZ2wMICXpuqHRalDB-UGk-bnqwjcY4eqwCHN-EQT2qeNjd57pqX7fwDFe58U4X7dsVHu-9PVaDA5bj1lSoNCleZrgMbbQwVeZJ_o8WXhU9WC-8Ao_u4cdbDyqMF5yC1PSSnMDAhgcjA0CETqWCHLdPDTQ59EuSyUiB_YRiS1Q0wNfNW3J3rG0qSzWYuiRsIfUORUlamdKktBKaUa9rwnTySBrbqGsozidLSSpVPPosHcNhMH4e2pKEeFuKYKqA2cqwVrAnZJ2oLQSyUh0PW2mUIqPg0hQIxkdRGBES5JmyZQ6tzJYQrByDy2MEZui7eBFge2Ap3CwF_JU0PTSFt1lP4S4bMYMj3H3ouO3gBdB05jkOPHp0E8aA3NvSZrlimE2hOgyYbTBoOuuN3IfzfGyfnW8YptG23gXCLFPirIRxoCDs-xT6WILzGPi3LXoHgYAWCiYYE5IgzgG2D_FxLQ4eQ40PhSaYKQw_IwgoISwGjFQCGdTIc06_gSg6v50OnVGh1iEqGQX2pMtChGrJf5LINFT0O8sRrt33I5gt-UwjCbXMjmTw0EuWW1AiKTKPJqQq5zaO4EUcCAj0PYOyjEZbV0vM4rGo9OGBkRKnRwyOQrukBuvywXboDF7ZDaSYO5ogJSOPigdFrcX0iyoCCoTQAPYu0KM7PsCX7_gB4KDVQbVUhXJk-IdWGm9qF6tnVZctXs502VINYOVG0DNWzq8vduveCtg1byrYBU9AG6lLEyLWWQCo50rcKo12pk5VSFxHqNKEiyeaYSE3j4w9xRAEOVDENHjqkPUlVgsuzjgUeEA00XK09Q7pUD9rB16oIDowL8LC5dflNkFKDY09XZgVazdrUpggXNXDJt4eHH3CgAMD1aJrQBcposArIEHl4eWTbtfbF9WN1hCjWvlizb6jAZA0dUGDABqeHsWfVa9Heatz4Fbid1cBx_4GZdtebadsMHT9cMtM6Bryo4oatyHNjpkO6-e810lrEooYbrgo7N0ZaB51ho4EBSezN1jbaIQY5tJhyD8kTIxcVhM5pIQieFigdywrB5iX7TUqjEX6Zb7CHP7RN19W6D2FDGy9j6Og7QuCRzLfrEv2TGkQuGU1Hgv8RrxsqjjpSXHvomx6bZjwoRT7MUPvvQ9sG31DkwAPg3IgR1BNHSvuTsC6KKActmBopvqTI1QctJO3lkDepHOh28EJW5S7ZYmXDvtPe2JB70GdKEeslvaptOR8HztLXjVrXUeQV58AkwnMpBuKZWEBlv70AJkjyXEpT8I5VRyufU2PYqW0B9oumXf29bXdbtn1VdMv2GuDL1cBf4bQ0xr0N_HWxrSXRkzWiF4HvdYFPiHRxRUOdbxkq-JABXY3FIXOAE6YckJSVDUIACsBVWgUHFPwMsV48HgazhHVXCFcA9votOOipHHJcHDNwNOwdMpquDYRbjoa9cgi4HhDOvEJ5cEVBUil64Tra6IdEZn2GuKxwT4_Bo8NjjAD3xFOVSyi37Qr7Aab3QvZ-ggr8tFICZMV0HTob0GeHEG3ZGv3YgKQXDvbhVzRW4VQ8lyBN8Tok11xHJxeAae7rSWZHlsOQrkx9EC5BuiYAqxC9wADcNqAtKxqP5TKgawbgrlDkVlDjGVFOIGmF8bcWrH-D4ibkvwDhWtqy0bdWWf1WXFZbfQqrK9eojouclRCuj-auNo1SuCtLn7NDaQnPtJ0qQ4C4WIBbQs7Arnwt0lo2mlxmr7Y2zWhi5wjxW4YyZSfprShsXjlk7_WMiiwLXDIyO4FGrCXJwanSmCCpeBgKG5JMCmwGu06OMR9BZpFDxyHITYVfSeBBuoL35NB7lRSwU6bt6DabUpbGov33_oH9975p_0O_gc2Cv7HK_gcd-w_Dqyi48PcEoCt7FQFY4eNw7ge3JrWPE8LJccm2M7pc06a0MFnxkFWc51NYDHpL23BFSZuQ4jLsgCAoAu7pB9BPsmKGFg7ephgMxwVgE2UVmJFaY8IgU3yczS37TSpkVyjkAItbWXVFzwrLoXSSBoyPFJHWLLbmgpQ_BEeR2iGCa45G6Etl6xU5xFJDhOOHpPW0T4MnpdDm6QW5Djvc0EmBVpaujyBGQLoaYWKldZqDoJKnDMBbG29SqPTmhgge-9qi266BsZrmsjHnOJPt6_fNtpwiTUhxLED4H9hy79u2PPBa7o-zGsTOMojZli-B-BvG3FkNYufbIK4xrANNQWiQdz2UGtbETInj6WA9LCbCtiHIJeNcSg5HuYEx9CteCgzalAuwKvsc1LiUZsVK2SWCdZd2o-wCilXa0uAtawjboY4QAK1MNezKu7UdhmuoMewQjQNfVZJz_XBeQprNYsiyUnYoQhSSLYb51p55CBhDKBKwnoax4-rMiAorN9zG_KjqMCjQ5Wkg245BkQY8Mt_XzrmPaK4VEkL9ygyHLYS6tWleB9CD_7Qss-xY5rvbYGxZy_A8-M9u3XlBw1oq_CfgdK1lZNKi_w-BSUEgr9GtDuy0ZzJ_ZFrlm0gwQBkiEKiBicsJHPJ5HM0dSUMhCRZoYMA20OIVKVdWPEpSpMhit0Oxp6yIx0KfsaAbHfP0KYEric3VfjfXCABsUmfgoawcAnHIXoetNKMMaCr4TbDeobbInAqFSVG6PGXoOHDkqEaI1CkrRMcnFUumpuaIND6kLACcOq_Su2GlY7WH5vpQ4j5nAR2N1dAxKFpFodp_glX_L9mCaieK5E2csbPEIf2_5G7VdQGn0mpwatVei2zH660m1C7rLI5iZucZMGo1VtcVkCzJnqyRvYBVS1UeEesvi6PVksCqW2yHosukRUPNPCkMSWrU0Y4U-JdDNp9BrziQyOlTp3oJmrmRatT-luSokSQdyBOQw49GghTH_xVF_pG7J-ywa2ZTXJQiScAJ6zUuZeG5bZ2SHRJLRUbBAIV0qneIVWOwo9i5d4lJ2sQgHFdP7ZL2lgQfJ9B62tVvkZpk0IWP-m8tsf-XWmuHpbJVA6FaJcHGNRBylyG0GkHfsMMLsidrZC9CqHaq-ZlapqN9alnTS-lqSmjrTuSWWD4FeZrbpSzusIoTcjkFmyJZuQnICVKZiNMKs3ChWkA-NTnhbOttShhBXSDMpNizoY4W8zkd4iTX0ycKgBCio6mtWwXNgSIOMDEyoCgl4aiOZFEtEnSwU3kgkstEqBypgRKm8dpYCnSrE64BU_DX0eZZuwCpYzgngbz1lgwnjdmtey_SOtmqimX94OvinsU6SF2NqKtA2LV1AxANApO1pgCyK3OyWuZiSpnKI2y3qgKgQjGbCynIItrALdVuse6HugkoDiIZMHQrHHSBYrCrGhFEFSicyOUfXAnk0Q1o2ya58NUnrFA5E5e8uVS9xkERymdIKjpAZVFI9jLQhQVUbaQ4Rufp2gLFJUg26TDyl1QAg4YipID4GmlF29KKDbEfGMCQqyMD0pXEuCQnMm2qHsKyKmNnh9Cb2IskK0ZK0eGYO8MRPSAQwRxW0azsXK52sqhWi3CrazXdKlWBkAtcIpsaOd7iUGSnA85_4HUE3_A64DqHi14HIakBp-U1QKpLlJoAYguff-90VKInq0WvYnbowqWpdKQUKtG1YghNUHKCEUST-9qYuoRQy4V7SgCle_FMKpP2yIOm8kTKEEsquEMRA1fxWr4u0IVe4kJeCyVjqMSjuDJXxbAWJFe3Kii3CQwhqUal09rQs9To2OQjcNW4hyvnZHINOaCfGhV7qzx1qGWCHkIJurp-j3I82IqjnV2kf7xKMTs6J6hsnVGCPXCAYH4vjqMrAuGYULRTebrkmLIBni7MYr3uUvjd00lKRbkdJLMCAx42JSSRRvSAb1Bo7Qkh9VNlhuBP0zLhm-sYuU9FSzdf8fWENJrh6w6jp6h4jsRtlE5EPxD0BZ1Bz8AXI057W7akL9mg4-aPotV3S_wcp-OHy6ckFUUye5xGZZKlovgYl-MH0adv4IiD-NO_k1L8Ig1RSTav0-tUCHGWTp_F00NUivIhFucjocQknmUijeNJYYg0Kx-S9F7cZbnI42g6fIjyyVOUx4K-ACTQHE2SrNgiaUIsTIgmCMZSXxbiNo-SVPfkb-9Ia3hw9lrwz100nYpJXMZjbMIQRRnPC0M8xBG-XiT6J-dXQ89yLRGNx_E0zrNZXMa52BD3z3k20HKbb_CI6meajSMtMbqLxZcsjUV_b_rlIU5mcf6yEE9ROonzJL2vhCjxWUjrI32zpmAhRYmrSVI6C-zpZO9X25KWEnP6as-GoO_iFHFaZLnop1mJzvXtvCzEOCqjaVbPcTCSwc_KEq2fovrGTZxH5WMe657zx-JBf1mm6omvz_QfsulEKFEMxKa47h2JaCbO_n3dE_15HheFmDxiS7RWOtlx9piWk-wprVbAX68R_PWa1hXUHQ3MYzTHI6JplM80dA4_xfmzkJYoRFKKeZ6kZSFwtLm-r-qgNFyj-Vz0CQx59lTEubjNk8k9d4eIQYWh01NlvLrNsnLXeFXEf-wadMBGMc-UgRO6jGdzg7ExjUpjmqXGQzaLD5KiNIoyKh-LbZLEv28JS2QfDSFF9lgWySRuQGAIxRveEGkm8riYZ2kRG8IWzbeTDOGIafZEl2tcp63LckV0m2b5LJpiaIkd80KFJx6S-4el29wWG9ISO2KeFQm90rs8m4lJHE1EHo8_ZmmS3ps0xeVDLIo4_xTnonzM0wLHWMQiSctM3EWzZPosommcl4XoR_O5IUYnI3EflfFT9DwwxVlKx473yvqEEPA4nWq1QFP0TXOzoIv5QF_4G4hoWmSA76QgeRg4jqZTTJ5nj_cPfJdHJ4FlHVfqYxTnSQTAzGYRBvbx5S3gnvryh7MsTcosH2yJt2cnh2JHlA9J0RxCUgjcniF-Pzs9FK9mcZnHxa4hRpd7l1ej6_THzev0X0k6nj5OYvHqXZLH5sNuu-kySZ_fnI_Op4_Fwicn51dQFx-myf1DufDZWRqvkHUQTadRcdncGX1-nW5uiuHCj5CmGB1eXh6dvhktfcg_1-m_JvFdksbi4nDv4Oj0zYfR4f7Z6cFI4NnQz-Zm58nE9KZORRGPMzrP-hK3hGcNGoEHh6_3ro4vP1zsHRxdjT6cCGVZlUDge0hKDrr5sRBRnj2mEzrmbfEQTT_FEyxgPhND4UFrHI0uG9Gjy8PzD_9uAR1U-Y5Fv4uT9DbO70k1D6dxel8-iHGWQjmWjYjXh78cXnwY_fvo9MM-ibB9sxLxlCdFyW-DX74aOmJf3MZ4ZeMMSm_1eStTnB-djpaM2kAsn_f50emH0cEe63LJE7PBGR3sLXTbP-ZuqtNt_7jb7eery8uzUyEcfchaHZeZeHN6IPoJvt-YRlOogOnwcT7ojj47PXx3dHEopMujK91_8J_FWX7__fBCCKX7dTX0RtP5zfnow8WvfD_S487a8l3-Ku6zuBAPcR6LPj9CNegOvayG-jwU1grfk5x0l3N-dvnh7YUQtsPd5vWXWMVTMo_z5d5nSghbL77-bmrV-Tp9q-mDVg3384J_66vBdgO4zU1xtXdxqUSWijfnR2fS25S-6Ldt6RTHAkYkxg_x-KOYYMfYxcc0eyLtA14lmt23tASm3b5OtXYQs_ljH6pgsH2daq2AN4l_91t3h4-X1AOp9xGZ_P4LPQgdVyPYNkmrHa5RFwzh8UOUC1i_o8n74Gb7OqXnJah57_j06uT9jdgR1z1LKttxPT8I937ePzh8_ebt0f_79_HJ6dn5fy5Gl1e_vPv1t9-ve9vX6WOSlrb6UIoi_uM0EzvCogUmaSmEeMjRYAgYV_3R3TQDHYxn833dcptlUyEeouJo9ih2YDJh5R74JKqGzkwwzpdZGU21dPw9StJxfKEVXbUKngya6TgquTP9kaW6Cy-TFdmJ2FlSfPWCo3T8kOW1FP2nliNoCw9RsUfNrTXz4PkkP-Vx80l-WP8GStE5lbgo6xnwO4s3YM0O8_yk2QBGnuihdHXoMsrHYke8PH3ZwnrnB-pH7OCFGuJc7CxwA0NgjSkU-3Nc1mfHJ3oQ33duS5Od39G72S2fZvw5KffB8fRGoLvqv-la4vRxJl5H0-mojMpY_Clefzg6OD40xOsPry8OD1_vHR_j96OT8739S_w2ujzipv2zq9PLg7N3p-Lr9nXaiCCetaPlACtpkdyn8URMM1DFaDq9rLCS0Ji8e_L3F_Hdr9wDv_7W_Pq72BGyBel5nOJADj_FekOrD7rAx1k6rulKGn8uK0NsoCUV42kckVLsrnYaFeUe-NdJ8d7Ba_zTMoT-39elvU2zpzNF4Oc130aTt3n991L3kh-ZZYhyFI_1b61nY4jbMj3InjTyYBqu0jKZamGjkoj6eDYhLUEagBFRZMWIj4TRsAaAOIrxY56jK_sR0RSn8izyKCniiYhS0ON1Os4xxdvD4_PDi3WkCDqOr3SCN9Ln36eRNIT-NWt-jVTTqgbiT15i_MdjksfjMkrvH6dRbggyQa-Ea4mPM_BSHvJZ7Ij-NFNiCJkD8aMYZ0UfqiRKi35_GkmxgSngPqkBPpdS2ohp3G03Up5JSkRSIsm9LNepe-UxKLoo_sjL_mfxo_gsNsSz-FE8ww58xTHR8SfFKVjo0eiyPxB_YmByJ_o_3M8Ls0xmsZkUv0TTZNIfDCqJ1ZsV4P3iAcvo190fsse8j8V4FvzfqnmWpI9l3B-IDWHbFjbmWQPxP0I57bU-iN0d8J2__hIP4pXwOgslx2JvOs2e4glojUgM0UXofTQ_KfgyOsiBqqHRIrsTcTR-EB-TdCLmcY4hmL8rB5Z6R8yS6TQp-oPt6kzaryu5ET_sCEu8eEG9h2Lhw1fVYpbObKEj9OZT-wzwnyqp9v0pSyb0kPrdBc5ol-0XVi1WbIhZsS0myX1SRtN3eVIyV2D-Zoi3R2_eDrbF13WvxDUrl2DtM9HLKqOPldGsgZOW2reFM9nWdj91_9wS_bYZ-ElIsSUsPuklLVkdf2WndsTL85eDaqKNHSG5D1Mqk_z9_nUPzvp1b7DdbWf-stj60ni52LSxQaxkZc-l2R7y75AIJvOd4jSB-UmTnS2BR22I1cMXZllkNGunbJ3pD2T89S0uLIaZhSG875icmce6viuEV_yK3hJevaZY9PdPUJLp_WCWpP2auhjCtfBjWncDHMwx8XMymxSWyKP0Pt4S1tC1KqX7VcTwDhbwYRA6ls5-5ZECaQut07T_cltvah2LbN4wWShSWnANDNFQ5x9FGX8utdLSPnL5DH87Lbc4rAUNYVAARES1Q55mTyteC6Svegzv944PLy5vxNKDmKZ9mp8GkaYh32VnR5AWrv6wxU_CtixLbInA0g-1owC4pdl-S3mu1TWeKU7OLo_OTrcWAqoGk7JG1zzOJ1EZv-1qm81N8bYK6CFeBX6AeGsrHPscPQ3MViC6dsZ0RBqBiCdxpPZFHt8nBWK2iOAWhaEnKDISS673y0K8Pdl3g8A-RlxpHhUFYkSPoB4ZotXZYnhrKZRFQbQOLx7O5o_mfVzupffT-Hd9jk8PyTQW_VbHV8IatAdu7Ajbs9Z03qUPO_2HVf_GnOLI3yIaWNOuZS45KuM5M1XtypxE4C7SENFJktb0lu4oS9G7upzG0drY2F5-IBsbLSJzTMBNixJB-L6O8vyIQH6_TzMOaTqQClR33xkCiYu7Af2b_grvKi3QiQMJjgNVyq7xsl68EC3N9waajz2tjR1xvEDHmlMcDLbZC9O9iiRd34s8NHQkYyvqo9tuH12jIGYZYo6XyfhjdYIABuNeo0JfAaRUoBmPf-0PDBE9d9p-o7Yvnbbfu0LEDvPCCMQwAjOMQA2jZ_z2Bb994f7fRYwisUv7G1S7jFofvdKXp7fdfPRDjcAXLwREIOl212VUBMBdqJ5BG7CaI7GcrphXQpJp-HMFwNF7QfYrxCfJ9DR438Fjq-C83X4IoGrMnXhq9h0r57G2n-wSbuzAbLt34kfRJxBT82Bbu4mdj5_1x7_pj3_vfvxFf_x7ZUSro7VMl_ZaO7GVE7xde6685gVGfJfH7PmyOLKP1U3a-vwax5ic6bUSoSanyXxLIAUnktk8GiNmVz5kj2V3oq_NRM3JVSuuT69ah1rc2-p1LOyA75e77AppATmLLv6albD8zjoWpLmQ1loRBRe2u5GBZlUrJ6EhnTnuotuiH4mhBu4uh7UXV73aJ55lnyj7dR8l6RZZtmjxWv-sckPat82wSH74Gqf89jUq-fkz2MQmbuJHVhXcuRnE_ZtxDNt66Abga8m7CrG81z6mB2x9y2899dYB7hK_G-BFrvgM92kNmj2J5pTq-E4XIE3PBdpz3XsP2N3ovG482dJRBcoEchAdKE5SYVMq8Y5ymM1-NPLWX3W9onrBa90yAtqmIHz9j1DiJ3LUxJY4PnvXBKAR3Y_jOYVRqkzoOqza-qQWYcRMVBniuofti2E7w2iK160kXjwxiS_yDskadHnYt8idb4pfji73jkeiT7nqwVIXbfk-4USKyvKtiv1Ue6953JZOf6_PfPelGt4mpdg72Kec8gOyyDtiFs37UYpcN3hIv8kkDChG5lihi38aQnqa5Orw85qBZ6o9MMBAZsdrjyUwxfnZ6AisF4n5vdeHnF5cPJUqC9lmBETb7vK4gElDZKUqH2hiNHhSnU-iewRdXhEcaotJMmpQtuPTnbHTqIT9awesu58TBjrB69owizpyvV1Hrrc7kesmZF0vYLsJXdeTbrdC2O52K1j95mXLFtZxeh2TqUP1ZMtrddGE83ny7VZMn6euX_eiA4UU8Y0o4hKZteW4gpb8XW7ylN3ZylNerUbqU139KBCQPx-JaVaUW8RQxF0CGkdMW3xu01_xufIEtFVYOnexwbe1uRBBFCvug_sewjTUQckFxlzLHQyq3bXukC0DERsNh_atnvOtfl0R9Dl9CaPw7auu4m0kpJ3u4JBufUv1-VfRDd5omyMDzp3Y6E91smdTKOx6q2poKG0rqlXDrp3UaJa0K3LxU-uzDY6BtTDdfAaHroXibgal9eSE1u7SWFz5de_48PUl1znsXYrTozdvL8VQzKJncRs3ZTTmdU9soXN8x3VXTVnSys6rwFvtup27abYN2x_g7mn3TZ8V228-3EWMD-9gVe5ohV2HRr0Rt9H4o0hSqqzp7KVj1NZq6tAUx2f7e8ekpC9_E5dvLw5Hb8-OD6rAqNbUHLBp6-m_9ZlIkVelOTvL7o4H23113Hg4MEIvXrAxeiVCOgvCW5PCGXTTOZqj04108zxNOLtpbnyupm1XSMXrIMeqHXyHnQss_hBPjkDngFIcn70TZ7_-9ubwlGyyErMkrXFCao2c72rvL15QC01F4b9cvBKOO6j316SkBt30VHt_S3krnqrVXO-v1faN_clV-3Oxv72fT88uTvaOxcXhCAU24vzqeHS4bq86jPvihY7j7u50C1AW51WGUNJbnNjDxEQHMUxcHp6cH17sXV5dHIqhLjLA_Hco0dHzrwW1tEyhC0Y2xOjw4mjvWOyfnZzsnWpY1zkH8N8l8jHh7J6msTUVYokDqODjs3f1_qn3ixfiB50XHLQShEsxhB-q3nVnrUi6r-khnk7a6Y5h1X-7nX3cXsoptqgCJMDLIOOBP3QM4MUL8S3uLhaZ9Foyz5x9nbsxjtJxPJ3C33hCEjdHELHtWXztGMCFY6HzrDb34sWKg4DnrKm_Tn6NY0p1kXcD0_cEpPBxJiWVucXTCc_dHFvLrKz3av7LI_mqy2_ORiKP59NoHBcrikB5Usa-Deyjvwbt-cXhaHR4AK8FdcBY-bx-c1_bATU69xFF7isIL1I6LuS7oZqWFZRudarouifeXqwigPmKZMJ1j2uNlruvSgZd90hPrOhN6sMQcvUUzPlWzFHHYFfMNM9WDWG6tXoaGPEVQ5DVGNQGfsVMM2Rdl8dp7rQ81zRdSA5e98TZ1eXo6OBQ0xNt1Vu6jq5cF3u2tZYOjmvx0acomUa30xjJbP2sqQYG1FP3QX6l3w6zcYz4-jp9ifdW_ZW_rGzUeDYxmWizo6UGVOOwsSPG2whrl0n6GNdxKvQu82QGx4l-z67m8zjfj4q4OyvKJFAnAcp23VuIWFOu7nu8me9lTI13g-K8hiC1AmtYbYEwTPEuKR_61z3yW697bKzTUswQxkenx9uCaj367sAss6OUvEiImMECsuKdiVc7OtLTlFDNtrvPduUi-Fh0EW5vsDCiPuWmyOTbNE9ytezVudgUx2dn54s9KpYXl491cmOepCfZJG7ZPkMcnZ5fXX44vzo-vjrXiexOL9aDZ1eX51eXHczfxvdJ2pfSVVVijcp_uVmXixpVQSh3yKN0ks1GcTzpz5JxnkHD_a9YE9kQr16JAJ-vjl9olwffDKCaCjafCVVfiGRjY1CV_FGtAtf58fx92xvcVHwWPbybukyrVZSHHITeIzLY5Kd1opmbm5y229iknO0EiUD6HgVaAnHfolNHs8cBCRxH0_HZ3V0Rl9WlN_WOerbBdrutiMt3UVK-zvL9LP0U50WSpX16Djy8qRlsDbqPy4P4UzKOyQ3pU2x2kd0N2gPy-I_HuChbdZjV8uqCUr260LMsQzOwD8GpNHThrKGrYKt8VnSHpCSM5NHJFcrek9u8-spIhtAdogC3z2VciDlU3eOcj39BCetvOhTJ7O-s3SrNj6lXWDy-j5UjQFJXJpurU2vyze2IGT21aZbNv9uV0gq-Od6Ojke4Kk6RxG71YA3PwzsmQ6-pYb7U0I5Pbnex2PgVVBuH2iXiXbpSjnyUdmKvk4fZRLhXvP2ie3RSSj90iBbRv7rWR8-52zQt1gJZf0_EmhSWXj8q-sjNrpjjf_WzuSmkePuFla-uDmyC753XspCOKJdeHLrt__x8lE7iz32rmz5ACmAIwNRVwOW6itW1Cx1K5SP9yV-HopRJWjxRRKOa6rtedJ0A6IZq9WftqEA3oqUPvCqV2N0R3eKuweJXMn6kW7k6JmQ1FRaErm4NhjZ0Pfo_HrrvbaWP06nRu0XYnP7TH4Fhu_SfSemlWUn_10M3Ru9TlOvf8vgP_Vs0n_e2evgPqZtu7-v_Bw) (view-only link; the same link is in [`firmware/swasya_sim/benchtwin-view-link.txt`](../firmware/swasya_sim/benchtwin-view-link.txt)).

### Or import the ready-made bench (1 minute)
1. Go to **https://benchtwin.com** → **Start building**.
2. **File → Share or import a project → Import a project → Choose a file…** and pick [`firmware/swasya_sim/Swasya-band.benchtwin.json`](../firmware/swasya_sim/Swasya-band.benchtwin.json).

   You get all 8 parts, the 20 wires and the sketch in one step. Circuit checks show **No problems**.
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

### Step 2. Wire it (20 wires, no breadboard)
Click a pin, then another pin. ⚠️ The ESP32 is a **3.3 V** board: never put 5 V on a GPIO or ADC pin. The ESP32 has two ground pins, `GND` and `GND2`, and several wires may share one pin.

| Part pin | ESP32 pin |
|---|---|
| GY-87 **VCC**, **GND**, **SDA**, **SCL** | **3V3**, **GND**, **D21**, **D22** |
| NEO-6M **VCC**, **GND**, **TX** | **3V3**, **GND**, **RX2** (GPIO16). NEO-6M **RX** stays empty |
| Pulse knob **VCC**, **GND**, **OUT** | **3V3**, **GND**, **D34** |
| SpO2 knob **VCC**, **GND**, **OUT** | **3V3**, **GND2**, **D35** |
| DS18B20 **VCC**, **GND**, **DQ** | **3V3**, **GND2**, **D15** |
| Button leg **1**, leg **2** | **D4**, **GND2** (internal pull-up in code) |
| Buzzer **I/O**, **GND** | **D25**, **GND2**. Leave buzzer **VCC** empty: this module beeps whenever VCC is powered |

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
