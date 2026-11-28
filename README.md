# Swasya: wearable early warning for elders with chronic illness

> **Build4Karnataka, Mangaluru Ed. 02 · PS 2: Wearable-Based Early Warning System** · Partner: Nitte Pharma Innovation Centre

**Problem:** elderly people with chronic illness in Karnataka show small changes in pulse, oxygen, activity and movement days before an emergency. Families find out too late: after a fall, after a parent with dementia has wandered off at night, or at the hospital.

**Solution:**
- **The band:** a phone-free wrist band that sends an SOS and wandering alerts by itself.
- **The server:** an AI engine that learns each person's own normal pattern and warns the family about a lasting change, with the reason in plain words.
- **The family app:** works on any phone or laptop, in 8 Indian languages.

It is an early warning, not a diagnosis.

---

## PS 2 brief: how it is covered

| The brief asks for | Swasya |
|---|---|
| **Wearable data** | Pulse, SpO2, skin temperature, steps, **sleep** (estimated from stillness at night) and location |
| **Personal baseline** | Each elder's usual range by time of day, from their last 14 days |
| **Anomaly detection** | Lasting-change tests (CUSUM, ≥ 6 h) + per-person **Isolation Forest**, fine-tuned from a population model + optional **Gemini** second opinion |
| **Early alerts to users and caregivers** | Band: buzzer, vibration, SMS and calls. App: SOS / red / watch alerts that say why, to every family member |
| **Simple health dashboard** | Status in plain words, trends with the usual range, a "first noticed" timeline, a map, and alerts |
| **Stretch: week in plain words** | A "This week" summary for the caregiver: numbers from the readings, wording by the AI, every number checked |

## Features working end to end

1. **Personal baseline:** the usual range for each elder.
2. **Anomaly detection with few false alarms:** a change must last before it raises an alert.
3. **"First noticed" timeline:** shows the moment the system first spotted a change.
4. **Explained alerts:** every alert says what changed, by how much, and over what period.
5. **Fall detection and SOS:** SMS and calls to family, plus a live alert in the app.
6. **Alzheimer's wandering:** a safe zone that shrinks at night, a live map, and location without GPS.
7. **Reliable device link:** each reading is stored once, with no duplicates and no loss.
8. **Family accounts:** roles and invite codes, in 8 languages.

**How to use, test and understand everything (app, AI, data, BenchTwin, future): [docs/10-HOW-TO-USE-AND-TEST.md](docs/10-HOW-TO-USE-AND-TEST.md)**

**Live demo script (make a fall in BenchTwin, see the alert and the AI summary in Swasya): [docs/11-LIVE-DEMO-BENCHTWIN.md](docs/11-LIVE-DEMO-BENCHTWIN.md)**

**How it works (features, conditions, every formula with its threshold, CUSUM, APIs, BenchTwin controls):** [docs/13-HOW-SWASYA-WORKS.md](docs/13-HOW-SWASYA-WORKS.md), also as [PDF](docs/manual/Swasya_How_It_Works.pdf).

**Start everything for a demo (server, demo data, app, BenchTwin, phone QR):** `powershell -ExecutionPolicy Bypass -File .\start.ps1`. Printable steps: [docs/manual/Swasya_Run_Sheet.pdf](docs/manual/Swasya_Run_Sheet.pdf).

**Judges on their own phones (hotspot, same Wi-Fi or https link, with a QR code): [docs/12-OPEN-ON-PHONE.md](docs/12-OPEN-ON-PHONE.md)**

**User manual (PDF) for first-time users, the prototype and the next band:** [English](docs/manual/Swasya_Manual_EN.pdf), [ಕನ್ನಡ](docs/manual/Swasya_Manual_KN.pdf), [हिन्दी](docs/manual/Swasya_Manual_HI.pdf). Rebuild with `python docs/manual/build_manual.py`.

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

Open http://localhost:8000 and press **Try the demo** (no sign-up), or log in with the demo account `demo@example.com` / `demo-pass-2026`. It has synthetic data only.

Run the band in the simulator: **[open the Swasya band live in BenchTwin](https://benchtwin.com/#view=ztX0LUxtH0-5fmfDVeS3FK3nvF3BIEcA2X7i9SCSOYx_XIi2gsm6RhDFJ_N9PP90ze9OKEFcdkjLS7EzP7Znup7tn7b-25ulitdza_v2vrbvRcGt7687ZsrZWD_OMPmfLuefS1y9b27a19Sf_uZit-Pd8MZtTu7-25rP7bIGGyyuqOpgNR9Obre3V4i77am2N06tsTA8Pe-ck6auV9-IWvSw7Nw-dOJJ-OoH01PGa-lqNxlJCPTgl8a9_IwHq6OSy3IVXdDHpTLNZOKl24QTrPZRknh6edcIT9fq8VxbqF0Ln1JYFPjrk-Yx-eXZJ8PndeJmpT9PZVVlwsFnwRrFxUBLbm5-5a1LD8jIPl0585dqdyWx4N84qXTQNvSz702iqVtlkXpYdFbKvVtMyTPymEU_SwWIGKExXhJey8LOeurpbrWbTsvS4NPLRpJMOVqPPWefq7s8_qXVlH4PHx_6TNPn6wdq6Hy0ywXrKGPz7l_19knXFsP_b-8VjAI9ngPP_ZIGXeNiV63H2BRP4lLfZzWtnJMjp-tYWifW7tu8m6Ji66Nhdx7HsbpJY9NH2qPcx9fM7FftSTKU-lXLlIO7GieV0Y6vjel0Uo27HibpRbDl217M6DnUDKcMN0oeN0udU-Ltt0X8fLG4VUi-etAqoyOnakRV0XY8aeA4VeF07seJuGEMMfQ-6PjWhkdE4ugFKYrR3_G7gWW7X9yHEhRQn6Mae5XUDiKEviWc5YdcNLb8bcq2kGzu6KOhGERXRXKkj1E2skFYARREEU1Hg0jBsF0OiEUfokcaQdB0PRQHPxMfauBDuyQK6_CfVRzuffjvUAkN3eZFQROsWdwNUSqIPH74CcRoMr08PCjDIlxwMbui5XrwOBqq2m9eugsGx3aAAg50U25WUwOCa7XJyLHi8TmtYoF3yBQt1KNRlD5tkryHBy5HgYLWoagAkoFEcYie6EbYgCLHNKPBRQH2HAW2pi_2LCGTYGM-l7fOAJ1ptbLHtUcs4EGxwScQoCkLBRkzNqLHLjVEU8y6F3STmB2jp0g653JRGSnJR5GOQVEQdui4BRQCTMPioB5fGjx48W5cRLPk5yjwW52O16DlD0gt5JC6e0HOeEyGJOmTUeNRdLEVBxKihktiroqZ3sFeg5sB1yqhxsjjOGlQItdnNa5dRQ2MMCdWFCvGaVUiYH3LPwMbncddhE3VDd5MC8ZoVSFX2GmziQoHwqQYqeaFtvfZATIxSm7aECkKGGtUDqD3GCDaeUE5bSSsvIPH40CcOgS3kIgIRQSYiheI7oj0SQIPUAoHPE-URRSiKHAwgECyEjKwQSi2ORHkEDor8gDAaJqI8PG7oWJFoKy_h0dFzKAePNYXH2A6hcTBPX6DCB4SGgt4CG7AgRIkeilAt8PmUugxn6hpTCULUy_WQLvKCTXqot39cRpRbRpTvpbYfNSBq_3g3r10zSqFT0kPGPjwBUQHtWbSGqJIeWoeU_y2QcuuI8rGhbN9crLMPOAFNLqOJF9aGtXRd0Tgx0BSiJMJxpS9kYqBlAkKThy3XyibC7tHGsnqjIQFg0CieNkd03mlqMdSL3_XZHMVsx2LAhybOYHF1EY0ZVk70CHRLjNMRimrxbYCZxMchocxj_ckWDFBk04ah0qEFqkI8oPPLBpf0bsJmElooELBgcgEgA3uHVbDZSvoMW1ssZ8h6WJQZoAf5IWlPv4CeI0XBBhPofQMf8h7lQ24QryszmzcgR15JDYVVG0g0xHoaF6pKHjZL3qTKbNkLQg8MW-yiQcQLT5tJZR1XVEAMKsR73PG0knJhZGOYng4hNtHGDSMnbHVCgRWpLiYzhJpOLFCg8-Q6QrM6pE0g3dUgIIRifqKXbEIh4IMyjVsyQWRdSanSwMDCIsGfAJvEgTo5UmbDHkRc5HvVjf73XMfbzHVosypcxxCPuo7xGqwWTSSpbfRmolMXPGwUvLbP0ZqC8bHRUDBMWujgWKwaHGGJbEVisU8x0xPSNQkdIx-UN2Jz5KND2lhiCd1QGEwIekq6y6gOV3R8AvvosX5hAxfhj1CUl5ug2xBgiOR4kr1ywKJt7LsfaTIT8EZGa9vYf1vs4sXbiqW49geuPVzfxf7b3bxy7bQ6TYZCHIW686L9hzL1qGxiACw-biS0hGGz4LVNTPLDGslh5T300IDPoo8jF2K1O44c3xhmXs4YKcVQOyrQqkQPOr4YFxDHBCMle0OjZq2JAxuxqk1wiJmi0InV6jfCKWaqQ3QD1AYjxjFm78iDNkYXGIctbenIhq4goUNDMA4L7XwESo2jzUeWvJPIY2jw0eZJ-MyTiqMtRWGw4WT736DC_UdVeOQZPlo9f64BBTYnyLfU1aAgMxb4sNG0-OxJ_oMWXxc-bBZeAUb1cGOtO8ajBedgtd1hp5BWH8cdW0Rbn7Ch9NFjiJ3sRCwoEKXA_gJtKKxujK6Ft2LvCBfkl8BmC5fEDpCr4bJSJmsQcFkCTNFp9-A7hSwNbJXoSNhlSssjJfjAZwkBDk_oY4eOP5qGGAghNOYydqxdWBO2T1yWgFhQWZBrlw6gEnEXLoiJw2VMQGgosGU-j45oHQmnEYcoYwenEwQ4E2B5YCtSLQH8abIhihKebOjiG02PGQz7_p0wEAcvhq5jx7ET8qFzQDz4jHUioStkzWLNaVDkgUnDQfejKoT_vXHyHzNOiecFBYRLpCBqhnCsIUxrh9jHGoQ32Kd12cNm2XUEMw2J2REXAHsW-7m2hg4jJ4LCc4QqkE4iZGEEjKVY0AoAwzpR48jAlR1e2lnSKQatPlNJ8rPNpjqxDtWw_WKXrePy4WBPPHfbO2K-4DclINyeFLLJQyFTbocLQZG5NTtViZSFHDeSSECs-wGMIxTCstq6H19UbQgHjI0oF4Y4BNRDCOjKwQ54DwLYDlczcTBHdMAaFweMT0sQMVEGFCxXA5AoNLQo1s_yHPH9AfDE0UD1XINwWlVGqgc3tQrVs8t-yVfz_DJU48z103QdqtRmN69d07ZJSdkWYIrLQF2LGAX2GkgdifQ1YbQqddgotY5QvwgVOWKOmdQUPn4HSxRjQV2hwaRjQ47EkaoElxcdCzwgGkhtRXsmvKkhtEOkVREcmADgEXMbyJlgpQbHnrfMjrWa9bjMZVzkwGXfHh5-LIECADfkbkgwLRI3JscuYr1FJ49tu9a-2H6MjhEl2hdjJuUYd0VDxxwY8MDpYexF9do8txw3kQG33wyc4BvMdLDZTBOw_ShZM9M6BlxXcZ1S5Lkw0wnv_FONtBYx3CB6g5HWQWfYaGDAYfbmaRvtM4OkAqbcHfbE2EUFofNLCIKnBUonshKweUf8JlejEX5ZZImHT-ozCLTuQ9jQw8kg6bJHCDyy-Q4Cpn-OBlHARpM0G-la5nUdV6KOHNemgYRimnGgXPZhOtp_73ge-IbLDjwALoVowTWxpDw_B9bFZcrBA-ZCji-57OqDFrL28tmbpDFGDvNCUeUB22KaDtl3npsY8hD6jCYA1st6VdtyWQ6sZaQLta7jyCvWQUgEmfOEIxIYgLHfZNAjPnjoy9UUvGLVUSrrVBh2LqvBvm7a3X-27UHJtjdFt8gU5sB3moHf4LQUxr0M_E2xrTXRww2i68APq8BnRAbYoo7OtxBmA7j92BpbQuYAJ0w5IOkYG4QAFIDrahUcc_AzwXhxeATMDqy7i3AFYK_Pgo-ars-OCx0qX8PeZ6NJG9gJxS0G7EmaywkaQrjwCvpqM5pDjl4Evjb6CZPZSCDuGNzzYQh58QQjwD3zVDdglHuewX6M7knPsvcTG_DzSBmQhun6vDagzz4j2vY0-jEBh0842EdkaKyLVQkDhjTH65BcC3ydXACmpW7oCDuyfYG0MfVxsgbpnAA0IbrGAIIyoG07HQycdUDnDCBoUOR2nOMZUU4gqcH42zXrX6C4CPnXIJxLGzZLq2O3FJfVVp_D6m5gmeViZyWB66O5q8etXOyVrdfZ57QEKU_fZAgQF4uxS8gZeMbXYq3loSgQ9upp04wicY4QvxUoc3aSz4qLyVMR7L3u0WXLApeMzU6sEUumAw6OSWOCpOJguJiQI6TAE7Dr5JjwEWQWJXScgNwY_DoMHqQrZE4-n1eHA3Y0D1-XeZyytOr2P_wG-x8-av-TqIBNzd9osv9xxf7D8LocXPhnAlCVPdwgu4Ylyf1g1xzt4yRwcgK27YIusmCcFmYrnoiKCyMOi0FvaRvuctIm4biMOCAIioB70oA7CM5qZmhj4T2OwUhcADbRMYEZR2tMGGSOj4u5Fb_JTcQVSiTAEhir7vKxwnA4naQBEyFFpDWLp7kg5w_BURztEME1RyH0JYFQRuQzS00Qju-w1tM-DY6Ui7JQDyjwxeGGToq1siSXJkEZdDXCxK7WaT6CSqQAAG9tvFmh8pnrIHgcaYtOFANtNc0VYy5xJi_S51tsOUeakOKoQfgbbHn4uC2Pw5L74zeD2F8HsdjyNRA_Ysz9ZhD7j4M4x7AONNEWs3fdcTSsmZkyx9PBelhMhG0TkEvBueNIOIqsficyvBQY9DgXYBv7HOe4dLqGlYpLBOtOYM2VXcyxSs-xZMoawl6iIwRAq1ANz3i3ni9wTTSGfaZx4KuuI7l-OC8J92YLZEUp-xwhStgWw3xrzzwBjCEUCdhQw9gPdGaEBqPdcA_941aHxYGuUAOZWnKkAYcsirRzHiGaS9oYCI2MGU5KCA1y07wJoAf_LVlmp2KZr6_igW2vw_Pgv7t55ZqGtd3kW8BJ9nkNmTzo_4_A5CBQWOhWH3Y67Ap_FFpF6sPiPAc89UADE5tDuIPP42vuyBoKSbBYAwO2gQfvsnIVxUOwsRkt7Ha44im7zGOhz0SQiXlGnMB1mM3lfrfcEQDYHJ2Bh7LyGcSJeB2eqxllzF3Bb4L1TrRFllQoTIqrr6d0fB-OHN8RYnUqCtGPWMWyqck5IrdPOAsApy40ejcxOlZ7aATXCMEKzgL6GqvkMXG0ikO134LV6G-nBNVKFCkc-gN_jUNSg11TtYZTxy5waudei1OO19tFqN3JsziuMLvQglHLsbrpAsma7OEG2TWs2q7xiER_2RKtdhisusTzObrMWjTRzJPDkKxGfe1IgX_5bPMF9K4EEiV96puToJkbq0btbzkSNXJYB0oH7PCjkCEl8X-XI__I3TN2xDXzOC7KkSTgRPSaXGWRvj2dku0wS0VGwQKF9M05xKjRmLihq00GX4YBg_AD3XXA2tth-Pix1tOBPotcRDynAh_331piarLRDjsuHe4cQrlKgo0rIBSsQ6gZQY_Y4Zrs4QbZdQjlTrUcU1JC2qd2cnrpBJoSeroSuyXkEHQkh6Z3l7O4HRMnlOsUYooc4yYgJ8jXRPxSmEUuqsXsU7MTLrbe44QR1AXCTK6OcKLMFj6nQ5zsekZMARBC9E1yyQTNgSIJMAkyoCgdxlFQMAaJZzGQQh0jDRN9HamAEroJy1iKdamfbABT_PfRi7PyBaSK4RzGzlW4Zji5zW5eu07rnNKtWNEPkb7cU78HqW8j6lsg4tqS_x5qMNkbLkBWZQ6bZdZTynw9wgvMLQC-KObJRQq2iB5wy3e3RPdD3cQcB3EEMLwrEnSBYvDMHRFEFTicKNc_5CZQyDugbZsjF18jxgpfZ5IrbwHfXpOgCOczHL50gJtFCdvLWF8s4NtGrsToQn23wJUrSB7rMPaXyLw5cgkpZr7GWtGztWJD7AcGMJHbkTHrSmZcjiQyPb49hGEZY0esMJS5OGzFWCn6EnMXOKIGBCKYIypalF0gt51svqvFuNV3NQOTqkDIBS6Rx4USb_E5slMB5zd4HfEjXgdc56TudTCSCnDaYQGk_IpSEUAs4fOfnQ4jetgsuonZoYpcTeUl5VCJviuG0AQnJwRB3HmkjWnACCUgJtyBJ_sSdvmadMgeNF9P5AyxwxfucIlBbvHakb6gC70kF3ltXBnDTTyOK8utGNGC7OqaC-UegyFh1ejqtDb0LBf6HvsIcms8xJZLMjmHHNDPha54q9J1omWCHkIJBvr-Hud4MBVfO7tI_4RGMfs6J0ijkIwS7IEPBMt58X19IxCOCUc73VBfOeZsQKgvZoleDzj8Huokpcu5HSSzSGaoE5JII4bANyi09oSQ-jGZIfjTPEz45jpGHvGlpQrCnxAawssM03SClyN69-nyIVVX6XSoWrHi13na1ORuNDwleDv8Sg4qvvhelepuq5-y6eC2fz-aquVocjdOV6MZffyUrQa3qsXv66iD7PPPo5X6xbGUkdx9P30_VUqdTccP6v42XanVbabOe8pVw2wyU9MsGy4tNZ2tbkfTG3U9W6hFlo47t-lieJ8uMsWvCykUp8PRbLnN0pSqdYgiCMZQny3V1SIdTXVNedfHsTsHZ6-U_Fyn4zF1v8oGmISllqtsToO4zVK8jKRaJ-eXtHOBrdLBIBtni9mE6i7Uc3XzsJi1tdzifR9lfsazQaolpteZ-nM2zVRrb_znbTaaZAsa1z0NL1tQH0aIq77Q0D7xezhLEbJcYWtombEWmNPJ3lvPdmxXzflFoOeK39xZZtMlVWjRyqFyvjvUCw0iHc_yPg56TvyTa6vSz9K8n5Mt0tXdItM153fLW_1qjamJl21at7PxkIa6bKsX6v3WkUon6uzn91uqNV9ky6Ua3mFKPFZe2cHsbroazu6nZgTyMo6Sl3FKW5BXtNCPVSyPSsfpYqKhc_g5WzzQKqmlor2e0_PVUmFpF3q_zEJpuKbzuWoxGBaz-yV1eLUYDW-kOkS0DYZOT13r5dVsttq1Xi6zP3YtXmBrOZ-5FlaoTwtkCTYI7taYNvaWoHAwWq6omBZuucOS5PO2stXsk6UcNbtbLUfDrACBRYvHE35OQKdxUA9T6kh5qniXyVI-4eeeN9d6Py1tVqDSq-lsMUnHaLrCjGWgKlS3o5vbtd3cUc9ptX6go7Mc8Sm9JgQT3tMhCRh8mk1JRJe76NMq0QrRAitqOF1iGQlitMIzGvBkRGc2JfzTerdoVWmXTnrqJl1l9-lDu0tnmpcd51X0CSPgjuYpaoG7aHW7L5a8MR_59cA2SVzOAF_aDMhDwwEtDjpfzO5oPryXRyexbR8b9dEjWKQAzGSSomELr3oB91xXHk5oYqvZor2t3pydHNL8SaUsi0Wgz9g9S707Oz1UL-lI02ru0pz6e_3LnllybvqStpswQRu-2yRmBTXGs4ZA1SqfPagDwgOWjEbXS6fq1SKdDkbLwWxH9oFGPCX46v4yBndZ-iKbzxarDHsFJUvnhjYjX2eZAi3gZPbZHDr0eUxDunpQz8k82B7EEFBoIzzPUZN2V3fWLw6JPhOyDWuTvh-tZBuy8ZAVF0_UDJ9PWJaS3l-RXsv1rp43dfb9i_fT_xlNB-M7OgUvfx0tsu7tbrmoP5o-0KjPx3fL2hNSvdC8H8cE7FXt2dk0a5B1QNhJl_0C_vz8_fTFC9Wp_Sinq3qH_f7R6eve2kP5IcnD7HpE2uXicO-AKn7sHe6fnR6Qkne0CiXBZe0jO3hKSzmYMTTz87CtQrtdCDw4fLV3edz_eEFyL3sfT5Rr20YgVEWH7QXM3N1SpXQUaEmx7jvqNh1_JkDQAOYT1aFjTwr4qNcvRPf6h-cffy7pDPgo1yL612w0vcoWN2zlOuNsekN7S0OFnVkVIl4d_nJ48bH389Hpx30W4RHj1yLuF6TyRM2IEnU7vtpXVxkU1mAG-9G83m5XnR-d9tb4QVutrzdV_Ng72BOz6EjHYruptFZt_1iquZVq-8fVaj9d9vtnp4oUq1TTlo2OExF71RrhxdIp7RVp03Hnbt6utiYt8evRxaFyAmltzOjBf-u9vHt3eEGD0fWqxk7enVXk7qoWETVCjiKKVuoKzT9ilPRzfPYri8CJ8jpzWm7dnM4zLTVt3udsrFaL0c1NtsgIX7SYS-CEmMXtSHcDZUUTIryQuHo_r5gCvTl6_aZ4Qgfx48VbwY0TyiQ0uem_VTezjI4_dadaomfddrVp3zSNpCkICV6cHVaX6fys__ENLZPnS7V5_lYz1aaju16bSI7y9KLmLyubyu-nbzRD1Nr_Zr6UTy23vVMcBGp7uXfRd7Hwr8-PzpzwBQ20orLH2C6QXjW4JfOohpgxZkH93fNegDqrYvYl7YVuiQRoraUm87sWVFSbyrS2gq7A71YJU3i8prbYgveY1bX-oxuhYvPJ8rpsuA43qDE5WgNi0QoE52j4e_yBZPGxV1y8d3x6efL7B7Jv77dsx_X8IIziZO-nfVJTr98c_e_PxyenZ-f_vej1L3_59e1v795vUfs7OjOe-5FQl_1xOqO2Ng-QSmmpbxcoIONE_Ek_uh7PwPhpYvu6hEYzpqrp8mhyR0XEikBkbmUlTEGlJ_Cv_owYrZaO7z3S_tmFVsBmFNIZNCaMIVfmL7TzUkWGKQr2hMrqCjkfMBns29kil6K_ajmKp0Aj3uPi0pil8ez6Om-Jz6ZZ-QcaX5woOqYw36tZmVDU7TEB2gaA04Jrmd7mZMDz7vhLZZgoeQOZ9VHOh4tT3Wi4OMw_gdtW9o4IZy4en0W6BcZyuFicFMuMlie6KQMMVXqLARU9O31WnX5lIV5TDVoCS53ThypJtRTGOIVZfMhW-Q7Lvh9kNxVMadb9DrWL2cqeZ19Gq304G3oi0Pz5dwZPNr2bqFd0JntE5jP1l3r18ejg-NCi368uDgkox8f4fHRyvrffx6de_0iK9s8uT_sHZ7-eqq8kqRDBhP8HLQeIni5HN1Pab9rRG37aN4gecZtFdeVvLrLrt1IDH38rPr6jj07p4GGTaUHIT9ITal7oJR7P6OAY3jzNvqwMjbGElw7GWcqquzpa0lSrPTgCJ8vffeiMv2go-v-va3MjU3Xm8hGVMV-lwzeL_Pta9ZWoAqq46mUD_al0uEnAanpAXqL-Qob1ckprpoX1VuwxDiZD1mWspwQRSwKgLImgYQMAsRSDu8UCVcWhTcdYlQdSFaMljZJIPPlpmzSx31VvDo_PDy96arMmli0d4oy05PM4dSylP86Kj6lblJKv9JcMMfvjjqzBgBjbDSmNBVWBoXypyOR8moDcS5MvNNUWtSOOSDLb6nsya8sWFF46XbZa1CV5oNQF_Hi3jeeO43gIxV3vFFIeWErKUlJHatmBn9daZPAV1fKPxar1hZ5-IaEP9PsB1uorlomXf7Q8BYcnntqieaDh6Fq1viOD2YXb0B0tf0nHo2GLxqElmjOr4ICqWwyjlVe_nd0tWhhMaCMQY4ono-ndKqMHz8nXsTEx4tzq_yjXL4_1Vu3-ALb499_08aUKKwNlD3dvTKjNhiCFamSpKkJv0vnJUjajghyoGm5Nil4cIqLIQzqPCzRB_1U54BM_KHKrx6Nlq71j1qR8ukYf1HeEa_Wf_3Dtjqo9fGkGs7ZmtYrQm_flNcDfsGPm_Xk2GvJBalUHOOFZlk-YGSyt72S5Qwi-GZEp_nUxWgmjEfZrGRpLlurrpoMSdI1PtfGk6JGt0k_GuufYma50nAWBjbLC-7H6dVu1ypbgR-VQkS2LvaYozQ4YU0W26vxZ23T0nNSs1BHu1-XYU-v9FgJH77dorpVyIVr10mfWs3rR8-dMnxprrvV2u3iCRFCuJ4rTTOtHzcpobehcW8p9Si916rWxy9Kafsf2X-9ibTBCLiwVPqFzIR-b6jYIN0SQjxMOvuaC_P1H6EmaAKmPVs5eLNKn-KEFaWNhjtmRYMvJIbIFqd-MyjtUTevdryqDG1PDh8XoWFv7xiUF0mql42nr2Y6e1Ca6WxxjNlKst-DDWKrg-N_THn9Zab2lgwyrBwQspqttCbFCSVgcBRJyyT1QWcNpgfSmw_D73vHhRf-DWjsQNA3unxuxsmEniw4ZK2LzxaPN8GjVacVjWx_UigKQkmL6Jf25UdeEXXVy1j86O92uBfct4WWFrrmbD4mtvalqGxL5xgSXTdALsf9SauAhvW93S0mR3Gs0xJ425l4dufu0rDeELsIPsgnLpaU7WEpUj2MX5IW-OdkP4tg7RoxznhIJIT_-DuxjhszJrB5qXQurcoyvQo075I12b7LV3vRmnL3T6yhxglap4kvSjuWGpPW80N5QeZcfVup3TP3ComLJ3yAynTOvdTrZozpCVrXPdZKCvhATSk9G05zh8h7NpqhtNqfwCJ8_31k_IFRYcJljBi4dCCSEWjpM9j2SSq0W99jh7sAr8F4CKUKk3K7b_Ju_JddGC1QCaUoCaUbZFe4gGe6S5nsNzSfOFq3rcY2RFavYpk7YEdO1ljTajbXYSUNFNrYqX7qd8tIVCmIyQ2i5Pxp8MisIYAjuNSr0FkCKAc1g8LZFy5A-VMp-47I_K2XvqkLoGVPDFNwwBTlMwQ7pj-doSZ_-lPpP4kap2uX5tc0s09Kjl3rz9LSLR9_lCKTtgAiki6-rpIoBuAvV0y4DVtMkkVMV85LEwDT81QBw1K7JfokAL5ueAu8_4LAZOO-UDwLYmnAn6VrcR-M_5vZTvELafOTPr2k1WwxiLiaB4ilWHj_ox7_px--qj__Uj98ZI2qW1u4GPNfcjzV-8E7uvMqYa6T4epGJ8yvi2D6anfT0-hW-MfvTGyVCTY5H822FdLAakWIcrDg5QRSv2tHXoqNi5cyI89Uz43Drc2seR20Gsr9ShSBlAzl1L3_DSER-ZRw1aQGklUbE8YWdanCgGFVjJ9yk0sd1erWkCXc0cHclL1AfdbNbrBNM6Q1pzm22bGl9W_8yeUrt3s4wSDn4Gqdy9jUq5fgL2MhRo4F9L6pCKheNpH7RTmCbN30O-NrOtUGszLWF7gHbyI5KR720gLvM79o4kQ3PsJ92u5iTKlYpD_FUAVLUrNEeIkWA3Qd9xwCRegkscKpMshBAMWktj9Pa15xPL-ajkbd5q_MR5QPe6Jkx0F4oxhf5xcS2TMphO08KwMQhQZJlc46lmLz8JrR6eq3qQBIu6lpEBrEA1KKU7-6qV6WUcjbsMmOUObI9qDKxx-hd1FW_HPX3jnuqxTcn2mqDJ_kZa7I0tk-pzWHInMlt68sYm-9htBy3czVaqb2Dfb7hcIs7DWS70nkrneLmBZhIq0h6tDlQ5ttJgD8t5YSa5upI-YaGZ265YYyGwo83LkvcVednvSPwXlwT2Xt1KMnu-qossxWCwnurPBa1KqJO0zzqVA6MIUidZ6mvMiKp2VIy48xJ5-N0kFmcy4c7VYn2mFsx5YiPBm0RvaYh7JTi1zSMnXLwOrfKTWcN4fIP6j4drcq3Qa5Hi6WM-3r0pThcEg3ZyVGXh-tpBDCF5QFTEax0HsWnUa1VyT2UIvHAcylSDzyXpuh0NSy9sx6WVpVMBIst5yJYcB6g58d5iJ6flZMU-QqayP9OHvnfqUT-S6H9YKcUxH_9bGct0L_uDMpeEMCQ0liPkYyf6O7Txo61t1-msgaBZTLLHgdxgSXYWDPeYA0qT9IbhAxfsh7LyR7LqJhPA0Dm8PVMSukUaRjnCZh2zh3K-7cOLTqkAr_qvq4DTFfcuKdP2NUcJ_mQSmjJe39s94t1yaGuI5U51pne5ha0OBHSeflQSNe5wfuXMNKSnwol3a2GU5NlzVe12UogTUWKZDxbrraZtEOn0Kaw86m-lD1C-qYdNk2U1tad2vFuvajF1VXDfkjdQ7ClPFRfcyJzue22mV1pD4UsMdfXcCjv6vmzQhHW4qCnz8CTHt_qdlmblnWDJDryXcrX3wT8ZKJltxFwrmQMfswTtS-IrtOst01B4eWVlGoOu7JOLYa0Sx38WHr2XMLCJUwXzxDjKKG4qrlLR05puuNY9ZG_3zo-fNWXa1V7fXV69PpNnwzHhMjwVVbcciQCRIOgytm1XIstbo02Vm4Cr5l12XQU0wYdjrH3PPuiTsP0i4e7CHvjHDTarHXzC4rxQV2lg0_ElvjiY2UuFZa3kbokXXV8tr93zKyl_5vqv7k47L05Oz4wuQJDXTiGWdb__xhGYANhbk7-sB4BCEFmL48Lpx-sjKDOv1-qhNeC8VYkNtvVJKd2W3lHqtnPIslTFBdhiKKM_A9XxsGxhnJKCsQvtuUhjhyDzgfHxn2hs7e_vT48Zdbj0rynOU5YrXE8ysydPqKEu-KI-IKm5wftfH5ForZdTdqW57eWzZWuSsX5_Eplj8zPaZpfgPnt_XR6dnFCoCAs4NKeOr887h1umqvObJB4SW0QjiuX2ur9kpviOmG94xAd44KUQjPVPzw5P7zY619eEI3WF4TQ_zWu_en-N4LasbtKX0IjOn54cURT2T87Odk71bDOM3FwCddIzVBy3tqzy30DkdiGCiYA5PPn2jTH73S2vF1Km6-F1b4ztfPKWpFUT9NtNh6Wk4AdU3-nnJPfWcu0l6gCJMDxZuOBLzosRl8fc2dV3bX8h8wj-7Cb3PAB2cgMV-K21T3uNywQXC973F8rVrC2NryoZob0eX01EFHSDrHOCxPikQVmrx_27x5wkTUlxxFXkWkppO9i7Uq2ZbO3_y3r8lVfojvr4XYxXLVlw2197R_xKfBwClBfw_ecTmDv8AAOPV7YwPDn-en7WqHoWPwep7UMmOvkTm5cf-CbaeqpeVSylW8umqjgot3kiMiNwfXqTZlSqg2N0VCbFQmpp-YuhP019JEnKBp6IorV0ESIV3M3fCdsvQlSfu3c1Df0NMGthPV2mkWt90Unppo5Jxlnl_3e0cGhJiravpe0Hm-5vpVf1l86c6TFp5_T0Ti9Gmcl15_viIGE6jpIPrbKMWhJoLx_P32GQ2e-LZ4ZazWYDLtCucWVc9t8B-j5D2qwg5wPmTw6TsYRQ-3VYjSBP8-fZ5dzOqH76TKr9oprRLhHBPJGM66mcziR_RS_5qncqfBzcMW2oEqlqDNGKzfrfx3RXGVk2NcmVwWJSzzG34oYwbhZUdQNEp8-kSTsE16lWs5JBbRz30suUCFxw33dXS25pBXQaNKu1hjwrCz1TD3jQr2UefwVtzOQxUi7I-KrX86uW1yzGh8ec24IlAsJ-LTUE98abdOmvELFFmffLVKXm-pTIVHYWoNKNFg3o-2jXokJdBLz5eUPSn-e8QPiHvobPdFfWlTP3BugB9-Js1M4_OMUoyvmt3YJoLy7d8tse-0Vi5rteWy_OYSn9xsLPWnYKFqJoykHqyBigomJyZ1gVhL2Li6-TnaqaroRdHIMRFdT77UW-akqLt09TvAdeffi8pz8ueOzs3PVHLClNb7LM73z0fRkNsxKrMdSR6fnl_2PRASPL89lGE-xgOZw_HE3orN2lRGFEzcFl-xNODOd4tjO71brfYtA0obU-ZN7LSnYq-xmNCUXPnDNFQd-k0WK9ZsPlnm3QSosSKXOJj0yt63JaLCYwZz-X7UhwqxevlQxnjfHkbWnjfcF-YKbsLYRX4VTo-fP2-aWOF8ck6vh0n_LC9sfjBuFGuGH_M5s6R43ssF6jrhLxOGBnZpi4gsUz1_w7ZkhrmTw25UoidVNicWTxDYLHKTjwdn1NUHCIK64Iq97o60tlVHNX9PR6tWMPNkpEa7laDZtse7VIdr8mnmp0U22Osg-jwYZe78tzpLVnYp2ucEi--OO1Hzp6r4ZXv4Ogh5dAgWsif_H-JSWRt61sPSLE-ZmQXqN6yGA49HJJV6GG10tzIukM6RQEHy6elgRRuewq3dzWf6axdevdi1Hk3-iVk00A1030CvZj8YW8I0ar_2YVStu_pQzF3zOx7PZ_MkevGYTxfJWCAXCpdkU14lKNYROSPMKP9FjKhwuLijniXaqWCzcWb6ojIukzPT1tWV2jctXLCoZ8RdIvKk3f-oaleT-dxVqzw5HfvFS97lbFNUvZtpPpP7FjQI9Cdyx5hCPcVj-1Q9NyKH5iPrX97WLXGjlyNSyw6u1Y4dq-z89HIExtOxqNhcZ2Q5Qk789str5twPtOG4EBiFvSnMGe7q852ia6epJxzq30dX0g35WjkhVo6l6wc3NNVr06nXbdv0Vw-95Vy6PGV7FhTeGWPVKnDa1W_wvGN5sbU_vxmNr6wo5TP47xGLLC_jvW9uiafO_YUgfP6cL_Ynmqj-l8_nW9hb-RZZusPX1_wE)** (view-only, no login; the link holds the whole project). Build steps: [docs/00-BENCHTWIN-BUILD-GUIDE.md](docs/00-BENCHTWIN-BUILD-GUIDE.md) (§5 wiring, §6.1 sending BenchTwin data to the app).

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
│   ├── 10-HOW-TO-USE-AND-TEST.md     use the app, test every feature, AI, data, BenchTwin, future
│   ├── 11-LIVE-DEMO-BENCHTWIN.md     demo script: fall, SOS, wandering, low oxygen, AI summary
│   └── diagrams/                     architecture, data flow, user workflow
├── hardware/                  parts, wiring, schematic exports, band drawing
├── firmware/
│   ├── swasya_sim/        BenchTwin simulation sketch (8 parts)
│   ├── swasya_esp32/      ESP32 sketch for the real band (recommended)
│   └── swasya/            Arduino Uno sketch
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
