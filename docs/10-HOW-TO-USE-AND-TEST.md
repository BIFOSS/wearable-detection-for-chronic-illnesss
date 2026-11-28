# Swasya: how to use it, test it, and how it works

Swasya is a wrist band and family app for elders with chronic illness and dementia. The band watches pulse, oxygen, temperature, movement and location. The server learns each person's own normal and warns the family, with the reason, when something changes. It is an early warning, not a diagnosis.

This guide covers everything in one place:

1. [Run it](#1-run-it-5-minutes)
2. [Use the family app](#2-use-the-family-app)
3. [Test every feature](#3-test-every-feature)
4. [The BenchTwin simulation and its link to the app](#4-the-benchtwin-simulation)
5. [How the AI works, with real values](#5-how-the-ai-works)
6. [Data and the database](#6-data-and-the-database)
7. [The code](#7-the-code)
8. [What comes next](#8-what-comes-next)
9. [Troubleshooting](#9-troubleshooting)

---

Every formula and threshold in one place, with the APIs and the BenchTwin controls: [13-HOW-SWASYA-WORKS.md](13-HOW-SWASYA-WORKS.md).

## 1. Run it (5 minutes)

Windows PowerShell, from the repository folder. You need Python 3.11 or newer.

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

Open http://localhost:8000 and press **Try the demo**: one click makes a private guest account with the three demo elders (about 5 seconds), no sign-up. Or log in with `demo@example.com` / `demo-pass-2026`. A new account with no band gets an **Add demo elders** button on its empty dashboard.

- **`simulate.py seed`** creates three demo elders with 21 days of synthetic readings: Ramesh (stable), Lakshmi (heart failure, slowly getting worse) and Shankar (dementia, a fall and night-time wandering).
- **`train.py population`** trains the shared anomaly model that each elder's own model starts from.
- **Run `seed` again right before a demo.** The demo data ends at the moment you seed it. Hours later the app correctly reports "No data for N h", because a real band that stops sending is a warning sign.

### Turn on the AI review and AI-written messages (optional)

The app works without any AI service: the numeric engine raises every alert. To add the AI second opinion, put a key in `platform/.env` (never in code or git):

| Setting | Value |
|---|---|
| `NN_LLM` | `openrouter` (or `gemini`) |
| `OPENROUTER_API_KEY` | your key from openrouter.ai |
| `OPENROUTER_MODEL` | `anthropic/claude-haiku-5.5` (default; any model with structured outputs) |
| `NN_LLM_FALLBACK` | `gemini` to try Gemini when OpenRouter fails (needs `GEMINI_API_KEY` and `pip install -r requirements-gemini.txt`) |

Restart `run.py` after changing `.env`.

---

## 2. Use the family app

The app runs in any browser on a phone or laptop and can be installed like an app (browser menu, then "Install" or "Add to home screen").

| Screen | What you see and do |
|---|---|
| **Dashboard** | One card per elder: status in plain words (OK, Watch, Alert, SOS), the reason, and the time of the last reading. SOS and red alerts also pop up on every family member's screen within seconds |
| **Overview** (open an elder) | **This week** (or **Today so far** for a band that started today): a short AI note, a table of the numbers next to the usual, and for a new band the timeline of today's events. Then a big status banner with the reasons, today's pulse, oxygen, temperature, steps, distance from home and **sleep last night**, each with that person's usual range. Below: the AI engine panel (anomaly model, z-scores, drift), the AI review (second opinion), wandering numbers and the device link health |
| **Trends** | Charts for 24 hours, 7 days or 30 days. The dashed band is the person's usual range. Numbered markers show the moment the system first noticed each change |
| **Map** | Live position and the safe zone. A dashed path means the position was estimated from steps and heading because GPS was lost |
| **Alerts** | Every alert with what changed and by how much. Guardians can mark one handled, and tell the system **Useful** or **False alarm**. That feedback tunes this person's sensitivity |
| **Family & device** | Invite family (guardian or read-only viewer) with a one-time code, set home and safe-zone radius, list conditions, see the device key, and connect the BenchTwin simulator |
| **Add elder** (+) | Create a profile for a new elder. You become the owner |
| **Join with code** | Enter an invite code to see an elder another family member added |
| **Account** | Name, phone, language, password, and log out on all devices |

**Languages:** English, Kannada, Hindi, Tamil, Telugu, Malayalam, Marathi and Urdu, from the picker at the top. Every screen and alert says "not a diagnosis".

**Roles:** owner (everything), guardian (alerts, feedback, settings, can invite viewers), viewer (read only, for a family doctor or ASHA worker). Someone with no membership gets "Not found", not the data.

---

## 3. Test every feature

### 3.1 Automatic tests (2 minutes)

```powershell
.venv\Scripts\python -m pytest -q tests
```

Expected: `32 passed`. They cover statistics, alerts, accounts and roles, ingest (no duplicates, no overwrite, value checks, rate limit), sharding, the AI review rules, the AI providers and fallback, and the fixes from code review.

### 3.2 Detection quality on the demo personas

```powershell
.venv\Scripts\python train.py evaluate
```

Expected:
- Ramesh: 0 of 14 days with an alert.
- Lakshmi: change caught about 2 days after it began (her sleep, pulse and oxygen all shift).
- Shankar: wandering caught about half a day after it began.

These are synthetic people: this checks that the software reacts as designed, not clinical accuracy.

### 3.3 Feature by feature, in the app

| # | Feature | How to test | Expected |
|---|---|---|---|
| 1 | Personal baseline | Lakshmi, Overview | Each tile shows "usual X ± Y" for her, by time of day |
| 2 | Lasting-change detection | Lakshmi, Trends, 7 days | Resting pulse drifts up and steps drop; markers 1, 2, 3 show when each change was first noticed |
| 3 | Few false alarms | Ramesh | Green, 0 alerts in 14 days |
| 4 | Explained alerts | Lakshmi, Alerts | Each alert says what changed, by how much and over what period |
| 5 | Fall and SOS | Shankar, Overview; or the BenchTwin band (section 4) | SOS banner, red pop-up on the dashboard |
| 6 | Dementia wandering | Shankar, Map; Overview wandering panel | Night exits on 3 of 7 nights; dashed path where GPS was lost |
| 7 | Family accounts | Family & device, invite a viewer; log in as a second user and join with the code | The viewer sees the elder but cannot change settings or answer alerts |
| 8 | Languages | Language picker, choose ಕನ್ನಡ | The whole app switches; the choice is saved on the account |
| 9 | Feedback learning | Alerts, press False alarm | "Personal sensitivity" on Overview drops below 1.00; safety alerts are never relaxed |
| 10 | AI second opinion | Lakshmi, Overview, "AI review" card (needs a key, section 1) | Risk, confidence, pattern and reasons; every number in a reason matches the readings |
| 11 | Device link | BenchTwin prototype, Overview, "Device link" | Readings, missing lines and duplicates ignored |
| 12 | Sleep | Lakshmi, Overview, "Sleep last night" tile; Alerts | About 6 h vs her usual 7.5 h; a "Slept about 6.0 h last night" watch alert |
| 13 | Week in plain words | Lakshmi, Overview, "This week" card | Pulse, oxygen, steps, sleep and alerts vs usual, in 3 or 4 sentences plus a table; every number matches the readings |
| 13b | Today so far | A new elder fed by BenchTwin, after a fall or SOS ([11-LIVE-DEMO-BENCHTWIN.md](11-LIVE-DEMO-BENCHTWIN.md)) | Timeline of events with times, latest values and today's range, AI note that starts with what to do now |
| 14 | First-time user | Log out, press "Try the demo" | A guest account with three elders opens in about 5 seconds |
| 14b | Phone alerts | On the https link: Account, Alerts on this phone, Turn on; then `simulate.py event sos` | Notification with vibration on the phone, also with the app closed; **Raised by mistake** cancels it for the whole family |
| 15 | Friendly errors | Register with a 3-letter password or "98450-12345" as phone | "Password must be at least 8 characters"; the phone format is accepted |

### 3.4 Through the API (for developers)

```powershell
curl http://localhost:8000/api/health
```

Expected: `{"ok":true,...,"shards":4}`. Device uploads use `POST /api/ingest` with header `X-Device-Key` (see section 6.3).

---

## 4. The BenchTwin simulation

### 4.1 Open the live band

**[Open the Swasya band in BenchTwin](https://benchtwin.com/#view=ztX0LUxtH0-5fmfDVeS3FK3nvF3BIEcA2X7i9SCSOYx_XIi2gsm6RhDFJ_N9PP90ze9OKEFcdkjLS7EzP7Znup7tn7b-25ulitdza_v2vrbvRcGt7687ZsrZWD_OMPmfLuefS1y9b27a19Sf_uZit-Pd8MZtTu7-25rP7bIGGyyuqOpgNR9Obre3V4i77am2N06tsTA8Pe-ck6auV9-IWvSw7Nw-dOJJ-OoH01PGa-lqNxlJCPTgl8a9_IwHq6OSy3IVXdDHpTLNZOKl24QTrPZRknh6edcIT9fq8VxbqF0Ln1JYFPjrk-Yx-eXZJ8PndeJmpT9PZVVlwsFnwRrFxUBLbm5-5a1LD8jIPl0585dqdyWx4N84qXTQNvSz702iqVtlkXpYdFbKvVtMyTPymEU_SwWIGKExXhJey8LOeurpbrWbTsvS4NPLRpJMOVqPPWefq7s8_qXVlH4PHx_6TNPn6wdq6Hy0ywXrKGPz7l_19knXFsP_b-8VjAI9ngPP_ZIGXeNiV63H2BRP4lLfZzWtnJMjp-tYWifW7tu8m6Ji66Nhdx7HsbpJY9NH2qPcx9fM7FftSTKU-lXLlIO7GieV0Y6vjel0Uo27HibpRbDl217M6DnUDKcMN0oeN0udU-Ltt0X8fLG4VUi-etAqoyOnakRV0XY8aeA4VeF07seJuGEMMfQ-6PjWhkdE4ugFKYrR3_G7gWW7X9yHEhRQn6Mae5XUDiKEviWc5YdcNLb8bcq2kGzu6KOhGERXRXKkj1E2skFYARREEU1Hg0jBsF0OiEUfokcaQdB0PRQHPxMfauBDuyQK6_CfVRzuffjvUAkN3eZFQROsWdwNUSqIPH74CcRoMr08PCjDIlxwMbui5XrwOBqq2m9eugsGx3aAAg50U25WUwOCa7XJyLHi8TmtYoF3yBQt1KNRlD5tkryHBy5HgYLWoagAkoFEcYie6EbYgCLHNKPBRQH2HAW2pi_2LCGTYGM-l7fOAJ1ptbLHtUcs4EGxwScQoCkLBRkzNqLHLjVEU8y6F3STmB2jp0g653JRGSnJR5GOQVEQdui4BRQCTMPioB5fGjx48W5cRLPk5yjwW52O16DlD0gt5JC6e0HOeEyGJOmTUeNRdLEVBxKihktiroqZ3sFeg5sB1yqhxsjjOGlQItdnNa5dRQ2MMCdWFCvGaVUiYH3LPwMbncddhE3VDd5MC8ZoVSFX2GmziQoHwqQYqeaFtvfZATIxSm7aECkKGGtUDqD3GCDaeUE5bSSsvIPH40CcOgS3kIgIRQSYiheI7oj0SQIPUAoHPE-URRSiKHAwgECyEjKwQSi2ORHkEDor8gDAaJqI8PG7oWJFoKy_h0dFzKAePNYXH2A6hcTBPX6DCB4SGgt4CG7AgRIkeilAt8PmUugxn6hpTCULUy_WQLvKCTXqot39cRpRbRpTvpbYfNSBq_3g3r10zSqFT0kPGPjwBUQHtWbSGqJIeWoeU_y2QcuuI8rGhbN9crLMPOAFNLqOJF9aGtXRd0Tgx0BSiJMJxpS9kYqBlAkKThy3XyibC7tHGsnqjIQFg0CieNkd03mlqMdSL3_XZHMVsx2LAhybOYHF1EY0ZVk70CHRLjNMRimrxbYCZxMchocxj_ckWDFBk04ah0qEFqkI8oPPLBpf0bsJmElooELBgcgEgA3uHVbDZSvoMW1ssZ8h6WJQZoAf5IWlPv4CeI0XBBhPofQMf8h7lQ24QryszmzcgR15JDYVVG0g0xHoaF6pKHjZL3qTKbNkLQg8MW-yiQcQLT5tJZR1XVEAMKsR73PG0knJhZGOYng4hNtHGDSMnbHVCgRWpLiYzhJpOLFCg8-Q6QrM6pE0g3dUgIIRifqKXbEIh4IMyjVsyQWRdSanSwMDCIsGfAJvEgTo5UmbDHkRc5HvVjf73XMfbzHVosypcxxCPuo7xGqwWTSSpbfRmolMXPGwUvLbP0ZqC8bHRUDBMWujgWKwaHGGJbEVisU8x0xPSNQkdIx-UN2Jz5KND2lhiCd1QGEwIekq6y6gOV3R8AvvosX5hAxfhj1CUl5ug2xBgiOR4kr1ywKJt7LsfaTIT8EZGa9vYf1vs4sXbiqW49geuPVzfxf7b3bxy7bQ6TYZCHIW686L9hzL1qGxiACw-biS0hGGz4LVNTPLDGslh5T300IDPoo8jF2K1O44c3xhmXs4YKcVQOyrQqkQPOr4YFxDHBCMle0OjZq2JAxuxqk1wiJmi0InV6jfCKWaqQ3QD1AYjxjFm78iDNkYXGIctbenIhq4goUNDMA4L7XwESo2jzUeWvJPIY2jw0eZJ-MyTiqMtRWGw4WT736DC_UdVeOQZPlo9f64BBTYnyLfU1aAgMxb4sNG0-OxJ_oMWXxc-bBZeAUb1cGOtO8ajBedgtd1hp5BWH8cdW0Rbn7Ch9NFjiJ3sRCwoEKXA_gJtKKxujK6Ft2LvCBfkl8BmC5fEDpCr4bJSJmsQcFkCTNFp9-A7hSwNbJXoSNhlSssjJfjAZwkBDk_oY4eOP5qGGAghNOYydqxdWBO2T1yWgFhQWZBrlw6gEnEXLoiJw2VMQGgosGU-j45oHQmnEYcoYwenEwQ4E2B5YCtSLQH8abIhihKebOjiG02PGQz7_p0wEAcvhq5jx7ET8qFzQDz4jHUioStkzWLNaVDkgUnDQfejKoT_vXHyHzNOiecFBYRLpCBqhnCsIUxrh9jHGoQ32Kd12cNm2XUEMw2J2REXAHsW-7m2hg4jJ4LCc4QqkE4iZGEEjKVY0AoAwzpR48jAlR1e2lnSKQatPlNJ8rPNpjqxDtWw_WKXrePy4WBPPHfbO2K-4DclINyeFLLJQyFTbocLQZG5NTtViZSFHDeSSECs-wGMIxTCstq6H19UbQgHjI0oF4Y4BNRDCOjKwQ54DwLYDlczcTBHdMAaFweMT0sQMVEGFCxXA5AoNLQo1s_yHPH9AfDE0UD1XINwWlVGqgc3tQrVs8t-yVfz_DJU48z103QdqtRmN69d07ZJSdkWYIrLQF2LGAX2GkgdifQ1YbQqddgotY5QvwgVOWKOmdQUPn4HSxRjQV2hwaRjQ47EkaoElxcdCzwgGkhtRXsmvKkhtEOkVREcmADgEXMbyJlgpQbHnrfMjrWa9bjMZVzkwGXfHh5-LIECADfkbkgwLRI3JscuYr1FJ49tu9a-2H6MjhEl2hdjJuUYd0VDxxwY8MDpYexF9do8txw3kQG33wyc4BvMdLDZTBOw_ShZM9M6BlxXcZ1S5Lkw0wnv_FONtBYx3CB6g5HWQWfYaGDAYfbmaRvtM4OkAqbcHfbE2EUFofNLCIKnBUonshKweUf8JlejEX5ZZImHT-ozCLTuQ9jQw8kg6bJHCDyy-Q4Cpn-OBlHARpM0G-la5nUdV6KOHNemgYRimnGgXPZhOtp_73ge-IbLDjwALoVowTWxpDw_B9bFZcrBA-ZCji-57OqDFrL28tmbpDFGDvNCUeUB22KaDtl3npsY8hD6jCYA1st6VdtyWQ6sZaQLta7jyCvWQUgEmfOEIxIYgLHfZNAjPnjoy9UUvGLVUSrrVBh2LqvBvm7a3X-27UHJtjdFt8gU5sB3moHf4LQUxr0M_E2xrTXRww2i68APq8BnRAbYoo7OtxBmA7j92BpbQuYAJ0w5IOkYG4QAFIDrahUcc_AzwXhxeATMDqy7i3AFYK_Pgo-ars-OCx0qX8PeZ6NJG9gJxS0G7EmaywkaQrjwCvpqM5pDjl4Evjb6CZPZSCDuGNzzYQh58QQjwD3zVDdglHuewX6M7knPsvcTG_DzSBmQhun6vDagzz4j2vY0-jEBh0842EdkaKyLVQkDhjTH65BcC3ydXACmpW7oCDuyfYG0MfVxsgbpnAA0IbrGAIIyoG07HQycdUDnDCBoUOR2nOMZUU4gqcH42zXrX6C4CPnXIJxLGzZLq2O3FJfVVp_D6m5gmeViZyWB66O5q8etXOyVrdfZ57QEKU_fZAgQF4uxS8gZeMbXYq3loSgQ9upp04wicY4QvxUoc3aSz4qLyVMR7L3u0WXLApeMzU6sEUumAw6OSWOCpOJguJiQI6TAE7Dr5JjwEWQWJXScgNwY_DoMHqQrZE4-n1eHA3Y0D1-XeZyytOr2P_wG-x8-av-TqIBNzd9osv9xxf7D8LocXPhnAlCVPdwgu4Ylyf1g1xzt4yRwcgK27YIusmCcFmYrnoiKCyMOi0FvaRvuctIm4biMOCAIioB70oA7CM5qZmhj4T2OwUhcADbRMYEZR2tMGGSOj4u5Fb_JTcQVSiTAEhir7vKxwnA4naQBEyFFpDWLp7kg5w_BURztEME1RyH0JYFQRuQzS00Qju-w1tM-DY6Ui7JQDyjwxeGGToq1siSXJkEZdDXCxK7WaT6CSqQAAG9tvFmh8pnrIHgcaYtOFANtNc0VYy5xJi_S51tsOUeakOKoQfgbbHn4uC2Pw5L74zeD2F8HsdjyNRA_Ysz9ZhD7j4M4x7AONNEWs3fdcTSsmZkyx9PBelhMhG0TkEvBueNIOIqsficyvBQY9DgXYBv7HOe4dLqGlYpLBOtOYM2VXcyxSs-xZMoawl6iIwRAq1ANz3i3ni9wTTSGfaZx4KuuI7l-OC8J92YLZEUp-xwhStgWw3xrzzwBjCEUCdhQw9gPdGaEBqPdcA_941aHxYGuUAOZWnKkAYcsirRzHiGaS9oYCI2MGU5KCA1y07wJoAf_LVlmp2KZr6_igW2vw_Pgv7t55ZqGtd3kW8BJ9nkNmTzo_4_A5CBQWOhWH3Y67Ap_FFpF6sPiPAc89UADE5tDuIPP42vuyBoKSbBYAwO2gQfvsnIVxUOwsRkt7Ha44im7zGOhz0SQiXlGnMB1mM3lfrfcEQDYHJ2Bh7LyGcSJeB2eqxllzF3Bb4L1TrRFllQoTIqrr6d0fB-OHN8RYnUqCtGPWMWyqck5IrdPOAsApy40ejcxOlZ7aATXCMEKzgL6GqvkMXG0ikO134LV6G-nBNVKFCkc-gN_jUNSg11TtYZTxy5waudei1OO19tFqN3JsziuMLvQglHLsbrpAsma7OEG2TWs2q7xiER_2RKtdhisusTzObrMWjTRzJPDkKxGfe1IgX_5bPMF9K4EEiV96puToJkbq0btbzkSNXJYB0oH7PCjkCEl8X-XI__I3TN2xDXzOC7KkSTgRPSaXGWRvj2dku0wS0VGwQKF9M05xKjRmLihq00GX4YBg_AD3XXA2tth-Pix1tOBPotcRDynAh_331piarLRDjsuHe4cQrlKgo0rIBSsQ6gZQY_Y4Zrs4QbZdQjlTrUcU1JC2qd2cnrpBJoSeroSuyXkEHQkh6Z3l7O4HRMnlOsUYooc4yYgJ8jXRPxSmEUuqsXsU7MTLrbe44QR1AXCTK6OcKLMFj6nQ5zsekZMARBC9E1yyQTNgSIJMAkyoCgdxlFQMAaJZzGQQh0jDRN9HamAEroJy1iKdamfbABT_PfRi7PyBaSK4RzGzlW4Zji5zW5eu07rnNKtWNEPkb7cU78HqW8j6lsg4tqS_x5qMNkbLkBWZQ6bZdZTynw9wgvMLQC-KObJRQq2iB5wy3e3RPdD3cQcB3EEMLwrEnSBYvDMHRFEFTicKNc_5CZQyDugbZsjF18jxgpfZ5IrbwHfXpOgCOczHL50gJtFCdvLWF8s4NtGrsToQn23wJUrSB7rMPaXyLw5cgkpZr7GWtGztWJD7AcGMJHbkTHrSmZcjiQyPb49hGEZY0esMJS5OGzFWCn6EnMXOKIGBCKYIypalF0gt51svqvFuNV3NQOTqkDIBS6Rx4USb_E5slMB5zd4HfEjXgdc56TudTCSCnDaYQGk_IpSEUAs4fOfnQ4jetgsuonZoYpcTeUl5VCJviuG0AQnJwRB3HmkjWnACCUgJtyBJ_sSdvmadMgeNF9P5AyxwxfucIlBbvHakb6gC70kF3ltXBnDTTyOK8utGNGC7OqaC-UegyFh1ejqtDb0LBf6HvsIcms8xJZLMjmHHNDPha54q9J1omWCHkIJBvr-Hud4MBVfO7tI_4RGMfs6J0ijkIwS7IEPBMt58X19IxCOCUc73VBfOeZsQKgvZoleDzj8Huokpcu5HSSzSGaoE5JII4bANyi09oSQ-jGZIfjTPEz45jpGHvGlpQrCnxAawssM03SClyN69-nyIVVX6XSoWrHi13na1ORuNDwleDv8Sg4qvvhelepuq5-y6eC2fz-aquVocjdOV6MZffyUrQa3qsXv66iD7PPPo5X6xbGUkdx9P30_VUqdTccP6v42XanVbabOe8pVw2wyU9MsGy4tNZ2tbkfTG3U9W6hFlo47t-lieJ8uMsWvCykUp8PRbLnN0pSqdYgiCMZQny3V1SIdTXVNedfHsTsHZ6-U_Fyn4zF1v8oGmISllqtsToO4zVK8jKRaJ-eXtHOBrdLBIBtni9mE6i7Uc3XzsJi1tdzifR9lfsazQaolpteZ-nM2zVRrb_znbTaaZAsa1z0NL1tQH0aIq77Q0D7xezhLEbJcYWtombEWmNPJ3lvPdmxXzflFoOeK39xZZtMlVWjRyqFyvjvUCw0iHc_yPg56TvyTa6vSz9K8n5Mt0tXdItM153fLW_1qjamJl21at7PxkIa6bKsX6v3WkUon6uzn91uqNV9ky6Ua3mFKPFZe2cHsbroazu6nZgTyMo6Sl3FKW5BXtNCPVSyPSsfpYqKhc_g5WzzQKqmlor2e0_PVUmFpF3q_zEJpuKbzuWoxGBaz-yV1eLUYDW-kOkS0DYZOT13r5dVsttq1Xi6zP3YtXmBrOZ-5FlaoTwtkCTYI7taYNvaWoHAwWq6omBZuucOS5PO2stXsk6UcNbtbLUfDrACBRYvHE35OQKdxUA9T6kh5qniXyVI-4eeeN9d6Py1tVqDSq-lsMUnHaLrCjGWgKlS3o5vbtd3cUc9ptX6go7Mc8Sm9JgQT3tMhCRh8mk1JRJe76NMq0QrRAitqOF1iGQlitMIzGvBkRGc2JfzTerdoVWmXTnrqJl1l9-lDu0tnmpcd51X0CSPgjuYpaoG7aHW7L5a8MR_59cA2SVzOAF_aDMhDwwEtDjpfzO5oPryXRyexbR8b9dEjWKQAzGSSomELr3oB91xXHk5oYqvZor2t3pydHNL8SaUsi0Wgz9g9S707Oz1UL-lI02ru0pz6e_3LnllybvqStpswQRu-2yRmBTXGs4ZA1SqfPagDwgOWjEbXS6fq1SKdDkbLwWxH9oFGPCX46v4yBndZ-iKbzxarDHsFJUvnhjYjX2eZAi3gZPbZHDr0eUxDunpQz8k82B7EEFBoIzzPUZN2V3fWLw6JPhOyDWuTvh-tZBuy8ZAVF0_UDJ9PWJaS3l-RXsv1rp43dfb9i_fT_xlNB-M7OgUvfx0tsu7tbrmoP5o-0KjPx3fL2hNSvdC8H8cE7FXt2dk0a5B1QNhJl_0C_vz8_fTFC9Wp_Sinq3qH_f7R6eve2kP5IcnD7HpE2uXicO-AKn7sHe6fnR6Qkne0CiXBZe0jO3hKSzmYMTTz87CtQrtdCDw4fLV3edz_eEFyL3sfT5Rr20YgVEWH7QXM3N1SpXQUaEmx7jvqNh1_JkDQAOYT1aFjTwr4qNcvRPf6h-cffy7pDPgo1yL612w0vcoWN2zlOuNsekN7S0OFnVkVIl4d_nJ48bH389Hpx30W4RHj1yLuF6TyRM2IEnU7vtpXVxkU1mAG-9G83m5XnR-d9tb4QVutrzdV_Ng72BOz6EjHYruptFZt_1iquZVq-8fVaj9d9vtnp4oUq1TTlo2OExF71RrhxdIp7RVp03Hnbt6utiYt8evRxaFyAmltzOjBf-u9vHt3eEGD0fWqxk7enVXk7qoWETVCjiKKVuoKzT9ilPRzfPYri8CJ8jpzWm7dnM4zLTVt3udsrFaL0c1NtsgIX7SYS-CEmMXtSHcDZUUTIryQuHo_r5gCvTl6_aZ4Qgfx48VbwY0TyiQ0uem_VTezjI4_dadaomfddrVp3zSNpCkICV6cHVaX6fys__ENLZPnS7V5_lYz1aaju16bSI7y9KLmLyubyu-nbzRD1Nr_Zr6UTy23vVMcBGp7uXfRd7Hwr8-PzpzwBQ20orLH2C6QXjW4JfOohpgxZkH93fNegDqrYvYl7YVuiQRoraUm87sWVFSbyrS2gq7A71YJU3i8prbYgveY1bX-oxuhYvPJ8rpsuA43qDE5WgNi0QoE52j4e_yBZPGxV1y8d3x6efL7B7Jv77dsx_X8IIziZO-nfVJTr98c_e_PxyenZ-f_vej1L3_59e1v795vUfs7OjOe-5FQl_1xOqO2Ng-QSmmpbxcoIONE_Ek_uh7PwPhpYvu6hEYzpqrp8mhyR0XEikBkbmUlTEGlJ_Cv_owYrZaO7z3S_tmFVsBmFNIZNCaMIVfmL7TzUkWGKQr2hMrqCjkfMBns29kil6K_ajmKp0Aj3uPi0pil8ez6Om-Jz6ZZ-QcaX5woOqYw36tZmVDU7TEB2gaA04Jrmd7mZMDz7vhLZZgoeQOZ9VHOh4tT3Wi4OMw_gdtW9o4IZy4en0W6BcZyuFicFMuMlie6KQMMVXqLARU9O31WnX5lIV5TDVoCS53ThypJtRTGOIVZfMhW-Q7Lvh9kNxVMadb9DrWL2cqeZ19Gq304G3oi0Pz5dwZPNr2bqFd0JntE5jP1l3r18ejg-NCi368uDgkox8f4fHRyvrffx6de_0iK9s8uT_sHZ7-eqq8kqRDBhP8HLQeIni5HN1Pab9rRG37aN4gecZtFdeVvLrLrt1IDH38rPr6jj07p4GGTaUHIT9ITal7oJR7P6OAY3jzNvqwMjbGElw7GWcqquzpa0lSrPTgCJ8vffeiMv2go-v-va3MjU3Xm8hGVMV-lwzeL_Pta9ZWoAqq46mUD_al0uEnAanpAXqL-Qob1ckprpoX1VuwxDiZD1mWspwQRSwKgLImgYQMAsRSDu8UCVcWhTcdYlQdSFaMljZJIPPlpmzSx31VvDo_PDy96arMmli0d4oy05PM4dSylP86Kj6lblJKv9JcMMfvjjqzBgBjbDSmNBVWBoXypyOR8moDcS5MvNNUWtSOOSDLb6nsya8sWFF46XbZa1CV5oNQF_Hi3jeeO43gIxV3vFFIeWErKUlJHatmBn9daZPAV1fKPxar1hZ5-IaEP9PsB1uorlomXf7Q8BYcnntqieaDh6Fq1viOD2YXb0B0tf0nHo2GLxqElmjOr4ICqWwyjlVe_nd0tWhhMaCMQY4ono-ndKqMHz8nXsTEx4tzq_yjXL4_1Vu3-ALb499_08aUKKwNlD3dvTKjNhiCFamSpKkJv0vnJUjajghyoGm5Nil4cIqLIQzqPCzRB_1U54BM_KHKrx6Nlq71j1qR8ukYf1HeEa_Wf_3Dtjqo9fGkGs7ZmtYrQm_flNcDfsGPm_Xk2GvJBalUHOOFZlk-YGSyt72S5Qwi-GZEp_nUxWgmjEfZrGRpLlurrpoMSdI1PtfGk6JGt0k_GuufYma50nAWBjbLC-7H6dVu1ypbgR-VQkS2LvaYozQ4YU0W26vxZ23T0nNSs1BHu1-XYU-v9FgJH77dorpVyIVr10mfWs3rR8-dMnxprrvV2u3iCRFCuJ4rTTOtHzcpobehcW8p9Si916rWxy9Kafsf2X-9ibTBCLiwVPqFzIR-b6jYIN0SQjxMOvuaC_P1H6EmaAKmPVs5eLNKn-KEFaWNhjtmRYMvJIbIFqd-MyjtUTevdryqDG1PDh8XoWFv7xiUF0mql42nr2Y6e1Ca6WxxjNlKst-DDWKrg-N_THn9Zab2lgwyrBwQspqttCbFCSVgcBRJyyT1QWcNpgfSmw_D73vHhRf-DWjsQNA3unxuxsmEniw4ZK2LzxaPN8GjVacVjWx_UigKQkmL6Jf25UdeEXXVy1j86O92uBfct4WWFrrmbD4mtvalqGxL5xgSXTdALsf9SauAhvW93S0mR3Gs0xJ425l4dufu0rDeELsIPsgnLpaU7WEpUj2MX5IW-OdkP4tg7RoxznhIJIT_-DuxjhszJrB5qXQurcoyvQo075I12b7LV3vRmnL3T6yhxglap4kvSjuWGpPW80N5QeZcfVup3TP3ComLJ3yAynTOvdTrZozpCVrXPdZKCvhATSk9G05zh8h7NpqhtNqfwCJ8_31k_IFRYcJljBi4dCCSEWjpM9j2SSq0W99jh7sAr8F4CKUKk3K7b_Ju_JddGC1QCaUoCaUbZFe4gGe6S5nsNzSfOFq3rcY2RFavYpk7YEdO1ljTajbXYSUNFNrYqX7qd8tIVCmIyQ2i5Pxp8MisIYAjuNSr0FkCKAc1g8LZFy5A-VMp-47I_K2XvqkLoGVPDFNwwBTlMwQ7pj-doSZ_-lPpP4kap2uX5tc0s09Kjl3rz9LSLR9_lCKTtgAiki6-rpIoBuAvV0y4DVtMkkVMV85LEwDT81QBw1K7JfokAL5ueAu8_4LAZOO-UDwLYmnAn6VrcR-M_5vZTvELafOTPr2k1WwxiLiaB4ilWHj_ox7_px--qj__Uj98ZI2qW1u4GPNfcjzV-8E7uvMqYa6T4epGJ8yvi2D6anfT0-hW-MfvTGyVCTY5H822FdLAakWIcrDg5QRSv2tHXoqNi5cyI89Uz43Drc2seR20Gsr9ShSBlAzl1L3_DSER-ZRw1aQGklUbE8YWdanCgGFVjJ9yk0sd1erWkCXc0cHclL1AfdbNbrBNM6Q1pzm22bGl9W_8yeUrt3s4wSDn4Gqdy9jUq5fgL2MhRo4F9L6pCKheNpH7RTmCbN30O-NrOtUGszLWF7gHbyI5KR720gLvM79o4kQ3PsJ92u5iTKlYpD_FUAVLUrNEeIkWA3Qd9xwCRegkscKpMshBAMWktj9Pa15xPL-ajkbd5q_MR5QPe6Jkx0F4oxhf5xcS2TMphO08KwMQhQZJlc46lmLz8JrR6eq3qQBIu6lpEBrEA1KKU7-6qV6WUcjbsMmOUObI9qDKxx-hd1FW_HPX3jnuqxTcn2mqDJ_kZa7I0tk-pzWHInMlt68sYm-9htBy3czVaqb2Dfb7hcIs7DWS70nkrneLmBZhIq0h6tDlQ5ttJgD8t5YSa5upI-YaGZ265YYyGwo83LkvcVednvSPwXlwT2Xt1KMnu-qossxWCwnurPBa1KqJO0zzqVA6MIUidZ6mvMiKp2VIy48xJ5-N0kFmcy4c7VYn2mFsx5YiPBm0RvaYh7JTi1zSMnXLwOrfKTWcN4fIP6j4drcq3Qa5Hi6WM-3r0pThcEg3ZyVGXh-tpBDCF5QFTEax0HsWnUa1VyT2UIvHAcylSDzyXpuh0NSy9sx6WVpVMBIst5yJYcB6g58d5iJ6flZMU-QqayP9OHvnfqUT-S6H9YKcUxH_9bGct0L_uDMpeEMCQ0liPkYyf6O7Txo61t1-msgaBZTLLHgdxgSXYWDPeYA0qT9IbhAxfsh7LyR7LqJhPA0Dm8PVMSukUaRjnCZh2zh3K-7cOLTqkAr_qvq4DTFfcuKdP2NUcJ_mQSmjJe39s94t1yaGuI5U51pne5ha0OBHSeflQSNe5wfuXMNKSnwol3a2GU5NlzVe12UogTUWKZDxbrraZtEOn0Kaw86m-lD1C-qYdNk2U1tad2vFuvajF1VXDfkjdQ7ClPFRfcyJzue22mV1pD4UsMdfXcCjv6vmzQhHW4qCnz8CTHt_qdlmblnWDJDryXcrX3wT8ZKJltxFwrmQMfswTtS-IrtOst01B4eWVlGoOu7JOLYa0Sx38WHr2XMLCJUwXzxDjKKG4qrlLR05puuNY9ZG_3zo-fNWXa1V7fXV69PpNnwzHhMjwVVbcciQCRIOgytm1XIstbo02Vm4Cr5l12XQU0wYdjrH3PPuiTsP0i4e7CHvjHDTarHXzC4rxQV2lg0_ElvjiY2UuFZa3kbokXXV8tr93zKyl_5vqv7k47L05Oz4wuQJDXTiGWdb__xhGYANhbk7-sB4BCEFmL48Lpx-sjKDOv1-qhNeC8VYkNtvVJKd2W3lHqtnPIslTFBdhiKKM_A9XxsGxhnJKCsQvtuUhjhyDzgfHxn2hs7e_vT48Zdbj0rynOU5YrXE8ysydPqKEu-KI-IKm5wftfH5ForZdTdqW57eWzZWuSsX5_Eplj8zPaZpfgPnt_XR6dnFCoCAs4NKeOr887h1umqvObJB4SW0QjiuX2ur9kpviOmG94xAd44KUQjPVPzw5P7zY619eEI3WF4TQ_zWu_en-N4LasbtKX0IjOn54cURT2T87Odk71bDOM3FwCddIzVBy3tqzy30DkdiGCiYA5PPn2jTH73S2vF1Km6-F1b4ztfPKWpFUT9NtNh6Wk4AdU3-nnJPfWcu0l6gCJMDxZuOBLzosRl8fc2dV3bX8h8wj-7Cb3PAB2cgMV-K21T3uNywQXC973F8rVrC2NryoZob0eX01EFHSDrHOCxPikQVmrx_27x5wkTUlxxFXkWkppO9i7Uq2ZbO3_y3r8lVfojvr4XYxXLVlw2197R_xKfBwClBfw_ecTmDv8AAOPV7YwPDn-en7WqHoWPwep7UMmOvkTm5cf-CbaeqpeVSylW8umqjgot3kiMiNwfXqTZlSqg2N0VCbFQmpp-YuhP019JEnKBp6IorV0ESIV3M3fCdsvQlSfu3c1Df0NMGthPV2mkWt90Unppo5Jxlnl_3e0cGhJiravpe0Hm-5vpVf1l86c6TFp5_T0Ti9Gmcl15_viIGE6jpIPrbKMWhJoLx_P32GQ2e-LZ4ZazWYDLtCucWVc9t8B-j5D2qwg5wPmTw6TsYRQ-3VYjSBP8-fZ5dzOqH76TKr9oprRLhHBPJGM66mcziR_RS_5qncqfBzcMW2oEqlqDNGKzfrfx3RXGVk2NcmVwWJSzzG34oYwbhZUdQNEp8-kSTsE16lWs5JBbRz30suUCFxw33dXS25pBXQaNKu1hjwrCz1TD3jQr2UefwVtzOQxUi7I-KrX86uW1yzGh8ec24IlAsJ-LTUE98abdOmvELFFmffLVKXm-pTIVHYWoNKNFg3o-2jXokJdBLz5eUPSn-e8QPiHvobPdFfWlTP3BugB9-Js1M4_OMUoyvmt3YJoLy7d8tse-0Vi5rteWy_OYSn9xsLPWnYKFqJoykHqyBigomJyZ1gVhL2Li6-TnaqaroRdHIMRFdT77UW-akqLt09TvAdeffi8pz8ueOzs3PVHLClNb7LM73z0fRkNsxKrMdSR6fnl_2PRASPL89lGE-xgOZw_HE3orN2lRGFEzcFl-xNODOd4tjO71brfYtA0obU-ZN7LSnYq-xmNCUXPnDNFQd-k0WK9ZsPlnm3QSosSKXOJj0yt63JaLCYwZz-X7UhwqxevlQxnjfHkbWnjfcF-YKbsLYRX4VTo-fP2-aWOF8ck6vh0n_LC9sfjBuFGuGH_M5s6R43ssF6jrhLxOGBnZpi4gsUz1_w7ZkhrmTw25UoidVNicWTxDYLHKTjwdn1NUHCIK64Iq97o60tlVHNX9PR6tWMPNkpEa7laDZtse7VIdr8mnmp0U22Osg-jwYZe78tzpLVnYp2ucEi--OO1Hzp6r4ZXv4Ogh5dAgWsif_H-JSWRt61sPSLE-ZmQXqN6yGA49HJJV6GG10tzIukM6RQEHy6elgRRuewq3dzWf6axdevdi1Hk3-iVk00A1030CvZj8YW8I0ar_2YVStu_pQzF3zOx7PZ_MkevGYTxfJWCAXCpdkU14lKNYROSPMKP9FjKhwuLijniXaqWCzcWb6ojIukzPT1tWV2jctXLCoZ8RdIvKk3f-oaleT-dxVqzw5HfvFS97lbFNUvZtpPpP7FjQI9Cdyx5hCPcVj-1Q9NyKH5iPrX97WLXGjlyNSyw6u1Y4dq-z89HIExtOxqNhcZ2Q5Qk789str5twPtOG4EBiFvSnMGe7q852ia6epJxzq30dX0g35WjkhVo6l6wc3NNVr06nXbdv0Vw-95Vy6PGV7FhTeGWPVKnDa1W_wvGN5sbU_vxmNr6wo5TP47xGLLC_jvW9uiafO_YUgfP6cL_Ynmqj-l8_nW9hb-RZZusPX1_wE)** (view-only, no login; also saved in [`benchtwin-view-link.txt`](../firmware/swasya_sim/benchtwin-view-link.txt)). The link carries the whole project, so nothing is stored on a server. The same link is on the last slide of the pitch deck and in the [README](../README.md).

To build it yourself instead, import [`firmware/swasya_sim/Swasya-band.benchtwin.json`](../firmware/swasya_sim/Swasya-band.benchtwin.json) in BenchTwin (File, Share or import a project, Import). Step by step: [00-BENCHTWIN-BUILD-GUIDE.md](00-BENCHTWIN-BUILD-GUIDE.md).

### 4.2 What we built

8 parts on an ESP32, 21 wires, and the sketch [`swasya_sim.ino`](../firmware/swasya_sim/swasya_sim.ino):

| Part | Job in the simulation |
|---|---|
| ESP32 DevKit | Runs the band's code and safety rules |
| GY-87 motion sensor | Fall detection, steps, heading |
| NEO-6M GPS | Location and the safe zone |
| Two knobs | Stand in for pulse and SpO2 (BenchTwin has no pulse-oximeter part) |
| DS18B20 | Skin temperature |
| Push button | SOS (hold 2 s) and "I am OK" (press during a fall countdown) |
| Active buzzer | Fall countdown and alarms |

Every 10 seconds the band prints one reading: `NN2,<boot>,<seq>,pulse,spo2,skinTemp,steps,lat,lon,homeDist,status;`. The status code tells the server about events: 1 left the safe zone, 2 fall with no response, 3 SOS, 4 low oxygen, 5 abnormal pulse, 6 high temperature (plus 10 when the position came from dead reckoning).

### 4.3 Test the band (all 10 checked in BenchTwin)

| Test | How | Expected on the Serial monitor |
|---|---|---|
| Boot | Simulate | `Swasya sim boot ... IMU 1 TEMP 1` |
| Vitals | Move the two knob sliders | New pulse and SpO2 in the next `NN2` line |
| Wandering | GPS Lat + 0.003 | `[ALERT] Left the safe zone`, status 1, distance about 331 m |
| Back home | GPS Lat back | `[ZONE] back inside the safe zone` |
| Fall | GY-87 "Gravity felt" 0 g, then 3 g, then 1 g with Tilt 90° | `[FALL] detected: press the button within 30 s if OK` |
| Cancel | Click the button during the countdown | `[FALL] cancelled: wearer is OK` |
| Fall SOS | Repeat the fall and wait 30 s | `[ALERT] FALL - no response`, status 2 |
| SOS button | Hold the button 2 s | `[ALERT] SOS BUTTON PRESSED`, status 3 (once per press) |
| Low oxygen | SpO2 slider below 50 % for 2 min (use 10× speed) | `[ALERT] LOW OXYGEN for 2 min.`, status 4 |
| Commands | Type `STATUS`, `ZONE 300`, `HOME` in the Serial input | Status line, new radius, home moved |

Tips: the speed box under the bench goes to 10×. BenchTwin's GPS always starts in San Francisco. The Swasya bridge fixes this by itself: each time the band starts it types `HOME <lat>,<lon>` with the elder's home from the app, and the band reports every position relative to that home (`[HOME] set to ...` in the Serial monitor). Moving the GPS **Lat** by +0.003 is still a 331 m walk from home. Without the bridge, type `HOME 12.9716,77.5946` (your own home) in the Serial input.

### 4.4 Connect BenchTwin to the app

1. In the app, open the elder, then **Family & device**, then **BenchTwin simulator**. Copy the bridge code (or drag the bookmark button to the bookmarks bar).
2. In the BenchTwin tab with the band running: press F12, open Console, paste the code, press Enter. A small "Swasya bridge" panel appears.
3. Click **Connect through a window** once and keep the small relay window open. Allow pop-ups for benchtwin.com if Chrome asks.
4. Keep the BenchTwin tab in front: BenchTwin pauses the simulation while its tab is hidden, so no readings or alerts are made. Watch Swasya in the relay window, which shows the live status and alerts, and press **Turn on alarm sound** there once. Or open the app in a separate browser window side by side (Windows key + left or right arrow), not in another tab.

**Why the window:** BenchTwin's page may only connect to https addresses, so it can never reach `http://localhost` directly. The relay window belongs to your server and uploads for it. Use Chrome or Edge on a computer; browsers that open pop-ups in the same tab replace BenchTwin with the relay page. With the server on an https address (the Dockerfile on any cloud host), the bridge sends directly and no window is needed.

**Step-by-step demo script** (each event, what the Serial monitor and the app show, and the AI outputs): [11-LIVE-DEMO-BENCHTWIN.md](11-LIVE-DEMO-BENCHTWIN.md).

**Checked live:** leaving the safe zone, the SOS button, a fall with no response and low oxygen all reached the app (state SOS, alert on every family screen), with 100 % of readings stored and 0 missing.

---

## 5. How the AI works

Swasya uses several methods, each chosen for a reason. The numeric engine decides every alert. The language model only gives a second opinion and writes the family message.

| Step | Method | What it does |
|---|---|---|
| 1 | Data check | Coverage of the last 6 hours; below 40 % the status is "Not enough data" instead of a false "all clear" |
| 2 | Device safety events | Falls, SOS, wandering and danger thresholds from the band, at once |
| 3 | Early-warning score | Simplified NEWS2 on pulse and SpO2 (hospital standard) |
| 4 | Personal baseline | Median and spread (MAD) per 3-hour time-of-day slot over the last 14 days, so 3 am is never compared with 6 pm |
| 5 | Lasting change | Robust z-score, EWMA and CUSUM; a change must last 6 hours, and one spike cannot raise an alert |
| 6 | Anomaly model | Isolation Forest per person, fine-tuned from a population model (50 personal trees added); flags how much of the last 6 hours is unusual for this person |
| 7 | Patterns | Heart strain (pulse up, activity down), breathing (oxygen down, pulse up), infection (temperature and pulse up), mobility decline, night wandering, short sleep (hours of stillness at night vs the person's usual nights) |
| 8 | AI second opinion | A language model (Claude Haiku through OpenRouter, Gemini as backup) reads the de-identified numbers, returns a risk level, a pattern and reasons in a fixed JSON format |
| 9 | Grounding check | Every number in the AI's reasons must match a reading of the same kind ("oxygen 86 %" must match an SpO2 value). A reason with an invented number is dropped |
| 10 | Hybrid rule | The AI can raise "as usual" to "watch". It can never lower an alert, cancel an SOS or diagnose |
| 11b | Week in plain words | The week's numbers vs usual (or, for a new band, today's events and ranges), turned into a short caregiver summary by the AI. The reply is cleaned (no markdown, at most 5 sentences) and replaced by the template if any number does not match. Alert family messages get the same cleaning and number check |
| 11 | Family feedback | "Useful" or "False alarm" tunes each person's sensitivity, and past feedback goes into each AI request |

**Real output from the demo data (27 Nov 2026):**

| Elder | Engine | AI second opinion |
|---|---|---|
| Lakshmi | Red; pulse z +3.57, SpO2 z −2.83; anomaly model flags 29 % of the last 6 h | Red, heart strain, confidence 0.8: "Resting pulse is 11 bpm above normal (z 3.57), rising for 53 hours (CUSUM 92.12, limit 5)", "Steps are 41 % lower over 3 days: 3464 per day now vs usual 5906" |
| Shankar | SOS (fall with no response) | Red, fall risk, confidence 0.9: fall with no response; left home at night on 3 of the last 7 nights |
| Ramesh | Green; all z-scores near 0 | Green, confidence 0.9: "Pulse is close to usual (z 0.35) and SpO2 is close to usual (z 0.21)" |

All reasons passed the grounding check (0 dropped). On 35 held-out test cases the AI review picked the right risk level 30 times (86 %); its misses all erred cautious, and the engine itself had already raised those alerts. More detail: [05-FORMULAS-AND-STATISTICS.md](05-FORMULAS-AND-STATISTICS.md) and [07-MODELS-AND-TRAINING.md](07-MODELS-AND-TRAINING.md).

**Privacy:** the AI service never sees a name, phone or location. Age is sent as a 10-year band. Requests ask OpenRouter to use only providers that do not store or train on the data.

---

## 6. Data and the database

### 6.1 Layout (sharded SQLite)

| File | Holds |
|---|---|
| `global.db` | users, sessions (stored as hashes), login attempts, elders and which shard each lives on, memberships (roles), invites |
| `shard_00.db` … `shard_03.db` | readings, hourly rollups, alerts, assessments, model state (sensitivity, latest AI review), device link statistics |

Each elder's whole history lives on one shard, so every query for that elder touches one small file with its own write lock. The shard number is stored per elder, so elders can be moved later without rehashing everyone. Detail: [06-DATA-AND-SHARDING.md](06-DATA-AND-SHARDING.md).

### 6.2 Why the data stays clean

| Rule | How |
|---|---|
| No duplicates | Every reading carries the band's boot id and a sequence number; a unique index stores each pair once. A reading sent twice is acknowledged and ignored |
| No overwrite | Readings are only ever inserted, never updated |
| No loss | The band deletes a queued reading only after the server confirms it (`acked_through`) |
| No overflow | Batches of at most 500, a per-device rate limit, and a 429 reply that tells the band to keep the batch and retry |
| Valid values | Each value is range-checked (pulse 25 to 250, SpO2 50 to 100, temperature 20 to 45 °C); a bad value is dropped and counted, the rest of the reading is kept |
| True times | Readings keep the time they were measured, including from the BenchTwin bridge and relay |

**Checked on the demo database:** 6,166 readings, 0 duplicate (boot, seq) pairs, 0 out-of-range values, each elder on its own shard, and 100 % completeness on the BenchTwin link.

```powershell
.venv\Scripts\python train.py stats
```

prints readings and size per shard.

### 6.3 Main API routes

| Route | Use |
|---|---|
| `POST /api/auth/register`, `/login`, `/logout` | Accounts (password hashing with PBKDF2, HttpOnly session cookie) |
| `GET /api/elders`, `POST /api/elders`, `GET/PATCH/DELETE /api/elders/{id}` | Elder profiles (role checked on every call) |
| `GET /api/elders/{id}/readings`, `/alerts`, `/link` | Charts, alerts, device link health |
| `POST /api/elders/{id}/alerts/{aid}/ack`, `/feedback` | Handle an alert; Useful or False alarm |
| `POST /api/elders/{id}/invites`, `POST /api/invites/accept` | Family invites |
| `GET /api/feed` | New SOS and red alerts for all of a user's elders (phones poll this) |
| `POST /api/ingest` | Device batch upload (Wi-Fi, BenchTwin bridge), header `X-Device-Key` |
| `GET or POST /api/update` | Single reading (SIM800L), ThingSpeak-compatible |
| `GET /api/health` | Server check |

---

## 7. The code

| Folder | What is in it |
|---|---|
| [`platform/app/`](../platform/app/) | FastAPI server: `main.py` (routes), `ingest.py` (device uploads), `db.py` (shards), `engine.py` (the AI engine), `features.py`, `models.py` (Isolation Forest), `ai_review.py` (second opinion and grounding), `llm.py`, `openrouter.py`, `gemini.py`, `explain.py` (family messages), `auth.py`, `notify.py` (SMS webhook) |
| [`platform/app/static/`](../platform/app/static/) | The family app (HTML, CSS, JavaScript, 8 languages in `i18n.js`), the BenchTwin bridge (`bridge.js`) and relay page |
| [`platform/`](../platform/) | `simulate.py` (demo personas), `train.py` (population model, evaluation, Gemini tuning dataset), `tests/`, `Dockerfile` |
| [`firmware/`](../firmware/) | `swasya_sim` (BenchTwin, 8 parts), `swasya_esp32` (real band, recommended), `swasya` (Arduino Uno) |
| [`hardware/`](../hardware/) | Parts list, wiring, band drawings, the final band concept |
| [`docs/`](.) | Design, formulas, data, models, settings, submission, diagrams |
| [`pitch/`](../pitch/) | The pitch deck |

Stack: Python, FastAPI, SQLite in shards, NumPy, scikit-learn; HTML, CSS and JavaScript with Chart.js and Leaflet (OpenStreetMap); Arduino C++ on ESP32; BenchTwin for simulation; OpenRouter or Gemini for the optional AI review.

---

## 8. What comes next

| Area | Today | Next |
|---|---|---|
| Band | ESP32 prototype in BenchTwin, knobs for pulse and SpO2 | A real MAX30102 pulse and SpO2 sensor, then the final band below |
| Final band | Concept ([03-WATCH-DESIGN.md](03-WATCH-DESIGN.md)) | 4-layer enzyme sweat strip (glucose, lactate, sodium, potassium as trends), thumb ECG pad, thumb glucose pad (research stage, to validate with Nitte), PPG and temperature underneath, 4G eSIM, GPS and motion sensor inside, vibration alerts |
| Network | 2G SIM800L, Wi-Fi | 4G eSIM (2G networks are closing), [04-SIM-ESIM.md](04-SIM-ESIM.md) |
| Database | Sharded SQLite | PostgreSQL with Citus (same shard key) and TimescaleDB for time series |
| AI | Isolation Forest, statistics, language-model second opinion | Fine-tuning on Vertex AI from family feedback and clinician labels (`train.py gemini-dataset`, `gemini-tune`); models validated per condition |
| Clinical | Synthetic personas | A 100 to 200 elder pilot with Nitte, with ethics approval and doctor-labelled events; CDSCO approval before medical claims |

---

## 9. Troubleshooting

| You see | Do this |
|---|---|
| Every elder says "Not enough data" or "No data for N h" | The demo data is old. Run `simulate.py seed` again |
| The AI review card is missing | No AI key in `platform/.env`, or the server was not restarted after adding it. The app still works on the engine alone |
| `[openrouter] request failed: HTTP 404 No endpoints found` | The chosen model does not support the requested parameters. Use another `OPENROUTER_MODEL` with structured outputs |
| Gemini `403 ... free tier is not available for this project` | The key's Google project has no API access. Make a new key in a new AI Studio project, or set up billing |
| BenchTwin buzzer beeps all the time | The buzzer's VCC pin is wired. Leave it empty; only I/O (D25) and GND |
| The bridge says BenchTwin only connects to https | Normal for `http://localhost`. Click "Connect through a window" (section 4.4) |
| BenchTwin shows `GY-87 not found` or `TEMP 0` | Check the GY-87 SDA/SCL wires (D21/D22) and the DS18B20 DQ wire (D15) |
