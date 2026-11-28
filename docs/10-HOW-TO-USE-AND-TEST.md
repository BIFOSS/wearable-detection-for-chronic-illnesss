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

**[Open the Swasya band in BenchTwin](https://benchtwin.com/#view=ztX0LVxvH0u1f6fCteyzFI3neD3DIIoBtvvA6SMSOg6_XIA2gZb2ikYxx4v9-a1f1PDUixGtdzlkg9XRXv3ZV7arucf7amseLZbq1_cdfW6vRcGt7a2VtGVvLh3lCn5N07tj09cvWtmlsfeXfi9mS_84Xszm1-2trPrtPFmiYXlPVwWw4mt5ubS8Xq-SbsTWOr5MxPTzsnZOkb0bei130knZuHzphIP10POmp4zT1tRyNpYR6sEriX_9OAtTRyWW5C6foYtKZJjN_Uu3C8tZ7KMk8PTzr-Cfq9XmvLNQthM6pLQt8dMjzGf1xzJLg89U4TdSn6ey6LNjbLHij2NArie3Nz-w1qX55mYepFV7bZmcyG67GSaWLpqGXZX8aTdUymczLsoNC9vVyWoaJ2zTiSTxYzACF6ZLwUhZ-1lPXq-VyNi1LD0sjH0068WA5-px0rldfv1Lryj56j4_9F2ny7YOxdT9aJIL1mDH492_7-yTrmmH_t_ObwwAezwDn_0k8J3KwKzfj5Asm8Clvs5vXTkiQ1XWNLRLrdk3XjtAxddExu5ZlmN0oMuij6VDvY-rnDyp2pZhKXSrlyl7YDSPD6oZGx3a6KEbdjhV0g9CwzK5jdCzqBlKGG6QPG6XPqfAP06D_fTC4lU-9ONLKoyKrawaG17UdauBYVOB0zcgIu34IMfTd67rUhEZG4-h6KAnR3nK7nmPYXdeFEBtSLK8bOobT9SCGvkSOYfld2zfcrs-1om5o6SKvGwRURHOljlA3MnxaARQFEExFnk3DMG0MiUYcoEcaQ9S1HBR5PBMXa2NDuCMLaPNvqo92Lv21qAWGbvMioYjWLex6qBQFHz58A-I0GF6fHhRgkC85GGzfsZ1wHQxUbTevXQWDZdpeAQYzKrYrKoHBzrbLyrHg8DqtYYF2yRUs1KFQlz1skr2GBCdHgoXVoqoekIBGoY-d6AbYAs_HNqPARQH17Xu0pTb2LyCQYWMcm7bPAZ5otbHFpkMtQ0-wwSUBo8jzBRshNaPGNjdGUci75HejkB-gpU07ZHNTGinJRZGLQVIRdWjbBBQBTMTgox5sGj96cExdRrDk5yhzWJyL1aLnDEnH55HYeELPeU6EJOqQUeNQd6EUeQGjhkpCp4qa3sFegZoD2yqjxkrCMGkwIdRmN69dRg2N0SdUFybEaTYhfq7kTgYbl8ddh03Q9e1NBsRpNiBV2WuwCQsDwloNVPJCm3rtgZgQpSZtCRX4DDWqB1A7jBFsPKGctpJWXkDisNJHFoHN5yICEUEmIIPiWmI9IkCDzAKBzxHjEQQoCiwMwBMs-IwsH0YtDMR4eBaKXI8w6kdiPBxuaBmBWCsn4tHRcxgHhy2Fw9j2YXEwT1egwgpCQ0FvnglYEKLEDgWo5rmspTbDmbrGVDwf9XI7pIscb5Md6u0flxFllxHlOrHpBg2I2j_ezWvXnJJvlexQ5h-egCiP9ixYQ1TJDq1Dyv0eSNl1RLnYUPZvNtbZBZyAJpvRxAtrwlvatlicEGjyURJAXekLuRhYGY_Q5GDLtbEJsHu0sWzeaEgAGCyKo90R6TtNLYR5cbsuu6OQ_VgI-NDEGSy2LqIxw8uJHYFtCaEdvpgW1wSYSXzoE8octp_swQBFdm0YKiktUOXjAekvO1yyuxG7SVghT8CCyXmADPwdVsFkL-kybE3xnD7bYTFmgB7k-2Q93QJ6lhR5G1yg8x18yHmUD9leuG7MTN6AHHklM-RXfSDREONpXKgqedgseZMpM2UvCD1wbKGNBgEvPG0mlXVsMQEhqBDvccfRRsqGkw3hejqE2Eg7N4ycsNXxBVZkupjMEGo6oUCB9Mm2hGZ1yJpAuq1BQAjF_MQumYRCwAdlGrfkgsi7klGlgYGFBYI_ATaJA3WypMyEPwi4yHWqG_3vuY6zmevQZlW4TkY86jbGafBaNJGottGbiU5d8LBR8No-B2sGxsVGw8AwaSHFMdg0WMIS2YuE4p9CpidkayJSIxeUN2B35KJD2lhiCV1fGIwPekq2KzMdttj4CP7RYfvCDi7AL1-Mlx2hWx9gCEQ9yV9ZYNEm9t0NNJnxeCODtW3svyt28eJdxVPcuAPbHK7vYv_dbl65pq1Wk6OQQKEevOj4oUw9KpvoAYuPOwktYdgseG0To1xZA1FW3kMHDVgXXaicj9XuWKK-Idy86BgZRV8HKrCqRA86rjgXEMcIIyV_Q6NmqwmFDdjURlBipiiksdr8BtBipjpEN0BtMGKoMUdHDqwxusA4TGlLKuvbgoQODSELWGjnA1BqqDarLEUngcPQYNXmSbjMkwrVliLf26DZ7neYcPdREx44GR-t6p-dgQKb4-VbamtQkBvzXPhoWnyOJP_Biq8LHzYLrwCjqtxY604W0YJzsNnucFBIqw91xxbR1kfsKF306GMnOwEL8sQocLxAGwqvG6Jr4a3YO8IFxSXw2cIlsQMUathslMkbeFwWAVOk7Q5iJ5-lga0SHfG7TGl5pAQfxCw-wOEIfeyQ-qOpj4EQQkMu48Dahjdh_8RlEYgFlXm5dekAKgF3YYOYWFzGBISGAl_m8uiI1pFwGrGPMg5wOp4HnQDLA1uRahHgT5P1URTxZH0b32h6zGA49u_4ngR4IWwdB44dn5XOAvFgHesEQlfIm4Wa06DIAZNGgO4GVQj_e-fkPuacIsfxCgiXSEHQDOFQQ5jWDrmPNQhv8E_rsofNsusIZhoSciAuAHYMjnNNDR1GTgCDZwlVIJtEyMIIGEuhoBUAhneixkEGVw54aWfJpmRodZlKUpydbaoV6lQN-y8O2To2KwdH4nnY3hH3hbgpAuF2pJBdHgqZcltcCIrMrTmoiqTM57yRZAJC3Q9gHKAQntXU_bhian0EYOxEudCHElAPPqAriu3xHnjwHbZm4mCO6IAtLhSMtcULmCgDCoatAUgUGlYU62c4lsT-AHhkaaA6doZwWlVGqoMwtQrVs8t-KVZz3DJUw8R243gdqtRmN69ds7ZRydgWYArLQF3LGHnmGkgtyfQ1YbQqddgotY5Qt0gVWeKOmdQUMX4HSxRiQW2hwWRjfc7EkakElxcbCzwgG0htxXpGvKk-rEOgTRECGA_gEXfriU6wUUNgz1tmhtrMOlxmMy5y4HJsjwg_lEQBgOtzNySYFokbU2AXsN0izWPfrq0vth-jY0SJ9cWYyTiGXbHQIScGHHB6OHsxvSbPLcdNkIHbbQaO9x1u2tvspgnYbhCtuWmdA66buE4p81y46Yh3_qlOWosYbhC9wUnrpDN8NDBgMXtztI92mUFSAVPuDkdiHKKC0LklBCHSAqUTWRHYvCVxk63RiLgsMCTCJ_Ppedr2IW3oQDNIuuwREo_svj2P6Z-lQeSx0yTLRraWeV3Hlqwj57VpIL64ZiiUzTFMR8fvHccB37A5gAfApRAtuCaWlOdnwbvYTDl4wFzI-SWbQ33QQrZeLkeTNMbAYl4optxjX0zTIf_OcxNH7sOe0QTAetmual8uy4G1DHShtnWcecU6CIkgdx5xRgIDyPw3OfSAFQ992ZqCV7w6SmWdCsfOZTXY1127_c--3Sv59qbsFrnCHPhWM_AbgpbCuZeBvym3tSZ6uEF0Hfh-FfiMSA9b1NHnLYRZD2E_tsaUlDnACVcOSFqZD0ICCsC1tQkOOfkZYbxQHgGzBe9uI10B2GtdcFHTdjlwIaVyNexddpq0gR1fwmLAnqTZfEBDCBdeQV9NRrPP2QvP1U4_YjIbCMStDPesDD4vnmAEuGeeanuMcsfJsB-ie7KzHP2EGfh5pAzIjOm6vDagzy4j2nQ0-jEBizUc7CPIaKyNVfE9hjTn63C45rn6cAGYlrq-JezIdAXSmasPozVI5wSgCdE1BuCVAW2a8WBgrQM6ZwBegyE3wxzPyHICSQ3O36x5_wLFRcq_BuFc2rBZWh27pbys9vqcVrc9I1suDlYihD6auzrcysZemXqdXT6WIOPpZicEyIuF2CWcGThZrMVWy0GRJ-zV0a4ZRRIcIX8rUObTSdYVG5OnIvh73aPNngUhGbudUCOWXAcCnOwYEyQVimFjQpaQAkfArg_HhI_gZFFSxxHITYZfi8GD4wqZk8v6anHCjubh6jKHjyyNuv_3v8P_-4_6_ygoYFOLN5r8f1jx_3C8NicX_pkAVGUPN8iuYUnOfrBrlo5xIgQ5Hvt2QRd5MD4WZi8eiYnzA06LwW5pH27zoU3EeRkJQJAUAfekAXeQnNXM0MTCO5yDkbwAfKKVJWYsbTHhkDk_Lu5W4iY7klAokgSLl3l1m9UKw-HjJA2YAEdE2rI4mgvy-SE4iqUDIoTmKIS9JBDKiFxmqRHS8R22ejqmgUrZKPP1gDxXAm7YpFAbSwppIpTBViNNbGub5iKpRAYA8NbOmw0q61wHyeNAe3SiGGiraa44c8kzOYHWb_HlnGnCEUcNwt_hy_3HfXnol8IftxnE7jqIxZevgfgRZ-42g9h9HMQ5hnWiibaYo-uOpWHNzJQ5nk7Ww2MibRuBXArOLUvSUeT1O0HGS4FBh88CzMw_hzkurW7GSiUkgncnsObGLuRcpWMZMmUNYSfSGQKgVaiGk0W3jitwjTSGXaZx4Ku2JWf9CF4i7s0UyIpRdjlDFLEvhvvWkXkEGEMoDmB9DWPX0ycjNBgdhjvoH7c6DE50-RrI1JIzDVCyINDBeYBsLlljIDTI3HBUQqiXu-ZNAD34b8kzWxXPfHMdDkxzHZ4H_93NK9csrGlH3wNO8s9ryORB_38EJieB_MK2uvDTflf4o9AqMh8Gn3MgUvc0MLE5hDvEPK7mjmyhcAgWamDAN_DgbTauYngINiajhcMOWyJlm3ks7JkIynKeAR_gWszm8rhb7ggAbJY-gYexchnEkUQdjq0ZZchdIW6C9460R5ajULgUW19P6bguAjm-I8TmVAyiG7CJZVeTc0RuH_EpAII6P7O7UWZjdYRGcA2QrOBTQFdjlSImzlZxqvZ7sBr8bZWgWski-UN34K5xSGqwm1Wt4dQyC5yaedRilfP1ZpFqt_JTHFuYnW_AqeVY3XSBZE32cIPsGlZNO4uIxH6Zkq22GKy6xHE5u8xWNNLMk9OQbEZdHUiBf7ns8wX0tiQS5fjUzTRBMzc2jTresiRrZLENlA444EchQ0ry_zZn_nF2z9iR0MzhvChnkoATsWtylUX6dvSRbIdZKk4UDFBIN9NDjBqNiRva2mXwZRgwCNfTXXtsvS2GjxtqO-1pXeQi4jkV-Nj_1hNTk41-2LJJuXMI5SYJPq6AkLcOoWYEPeKHa7KHG2TXIZQH1aKmZIR0TG3l9NLyNCV0dCUOSygg6MgZmt5dPsXtZHlCuU4hrsjKwgScCfI1EbeUZpGLaiHH1ByEi693-MAI5gJpJltnOFFmCp_TKU4OPQOmAEghutnhUpY0B4okwSTIgKG0GEdewRgkn8VA8nWO1I_0daQCSujGL2Mp1KVutAFM4d9HL87KF5AqjnMYWtf-muPkNrt57Tqts0q3YsU-BPpyT_0epL6NqG-BSGhL8buvwWRuuABZlTlsllk_UubrEY6X3QLgi2KOXKRgj-gAt3x3S2w_zE3IeRBLAMO7IkkXGAYnuyOCrAKnE-X6h9wE8nkHtG-z5OJrwFjh60xy5c3j22uSFOHzDIsvHeBmUcT-MtQXC_i2kS05Ol_fLbDlCpLDNozjJXJvllxCCpmvsVV0TG3YkPuBA4zkdmTItpIZlyUHmQ7fHsKwMmdHrNCXuVjsxdgoupJzFziiBgQimSMmWoydJ7edTL6rxbjVdzW97KgCKReERA4XSr7F5cxOBZzfEXWEj0QdCJ2jetTBSCrAafoFkPIrSkUCsYTPfw46MtHDZtFNzA5V5GoqLymnSvRdMaQm-HBCEMSdB9qZeoxQAmLEHTiyL36Xr0n7HEHz9UQ-Ibb4wh0uMcgtXjPQF3Rhl-Qir4krY7iJx3lluRUjVpBD3exCucNgiNg02vpYG3aWC12HYwS5Ne5jy-UwOYcc0M-FtkSr0nWkZYIewgh6-v4en_FgKq4OdnH842eG2dVngjQKOVGCP3CBYNEX19U3AhGYcLbT9vWVYz4N8PXFLLHrHqfffX1IafPZDg6zSKavDyRxjOgD36DQOhLC0U92MoR4moeJ2FznyAO-tFRB-BNSQ3iZYRpP8HJE7z5OH2J1HU-HqhUqfp2nTU1Wo-EpwdviV3JQ8cWPqlR3W_2STAd3_fvRVKWjyWocL0cz-vgpWQ7uVIvf11EHyedfR0v1m2WoTHL3ano1VUqdTccP6v4uXqrlXaLOe8pWw2QyU9MkGaaGms6Wd6PprbqZLdQiicedu3gxvI8XieLXhRSK4-Folm6zNKVqHaIIgjHUZ6m6XsSjqa4p7_pYZufg7JWSn5t4PKbul8kAkzBUukzmNIi7JMbLSKp1cn5JO-eZKh4MknGymE2o7kI9V7cPi1lbyy3e91HZz3g2iLXE-CZRX2fTRLX2xl_vktEkWdC47ml4yYL6yITY6gsN7RO_h5OKkHSJraFlxlpgTid77xzTMm015xeBnit-cydNpilVaNHKoXK-O9QLDSIez_I-DnpW-IttqtJPmr2fkyzi5WqR6JrzVXqnX63JauJlm9bdbDykoaZt9UJdbR2peKLOfr3aUq35IklTNVxhSjxWXtnBbDVdDmf302wE8jKOkpdxSluQVzTQj1Esj4rH8WKioXP4OVk80CqpVNFez-n5MlVY2oXer2yhNFzj-Vy1GAyL2X1KHV4vRsNbqQ4R7QxDp6e28fJ6NlvuGi_T5M9dgxfYSOcz28AK9WmBDMEGwd0Y08beERQORumSimnh0h2WJJ-3lalmnwxlqdlqmY6GSQECgxaPJ_ycgE7joB6m1JFyVPEuk6Fcws89b65xNS1tlqfi6-lsMYnHaLrEjGWgyld3o9u7td3cUc9ptX4i1UlHrKU3hGDCezwkAYNPsymJ6HIXfVolWiFaYEUNpymWkSBGKzyjAU9GpLMx4Z_Wu0WrSrt00lO38TK5jx_aXdJpXnboq9gTRsCK5ilmgbtodbsvUt6Yj_x6YJskpjPAlzYD8tBwQIuDzhezFc2H9_LoJDTN48x89AgWMQAzmcRo2MKrXsA915WHE5rYcrZob6s3ZyeHNH8yKWmxCPQZu2eo92enh-olqTSt5i7Nqb_Xv-xdTX98cTX9n9F0MF7R1r18O1ok3bvdclF_NH0gbT8fr9LaE7IXMBcfx7Qby9qzs2nSIOuAJhyn_WLP-PnV9MUL1an9KKureof9_tHp697aQ_khycPkZkQqcXG4d0AVP_YO989OD8gyWVrvSXBZZRLWqVPahsGM1zPfxG3lm-1C4MHhq73L4_7HC5J72ft4omzTzAQC3x02crDNq1TFtH-0m1jmHXUXjz8nQwxgPlEdwipZjaNevxDd6x-ef_y1BHQQ6xsR_TYZTa-TxS2b5s44md4u72j3pzCOy0LEq8PfDi8-9n49Ov24zyIcoqlaxP2C9FR0QzTf7rhqX10n0LLBDEaveb3trjo_Ou2tObW2Wl9vqvixd7AnttySjsXhUGmt2v6xVLMr1faPq9V-uez3z04VWQOpps0xKSSxUdUa4W3IKe0VmYBxZzVvV1sTtN8eXRwqy5PWme0_-G-9l_fvDy9oMLpe1ULLC5-KYjTVInZByFHEK0pdoflHjJJ-js_esghootOZ03Lr5qRwtNS0eZ-TsVouRre3ySIhfNFipsAJucO7ke4GikoTIryQuHo_r9hvvzl6_aZ4Qor48eKd4MbyZRLaI_ffqdtZQtpO3amWGAe7XW3az5oG0hReFG97DqvLdH7W__iGlslxpdo8fxWXapPqrtcmz6wcvaj5G7ZZ5avpG01rtMm6nafyqWW3dwpFoLaXexd9Gwv_-vzozPJf0EBbZR8_xnaBqanBHdl0NcSMMQvq7573AnxPFbMvWS90S55LWy01ma9aMFFtKtPWCrYCf1slTOHxmtlit9NjKtL6j26Eis2a5XTZ2h5uMGOiWgOifgpe-Wj4R_iBZLHaKy7eOz69PPnjA9n2qy3Tsh3X84Mw2vtln8zU6zdH__vr8cnp2fl_L3r9y9_evvv9_dUWtV-Rzjj2R0Jd8ufpjNqaPEAqpaW-W6CACBs5ff3oZjwDTaWJ7esSGs2Yqsbp0WRFReTK4X3vZCWygkpPIA39GdEwLR3fe2T9kwttgLNRSGewmMf0lyvzF9p5qSLDFAN7QmV1g5wPOKaVmy1yKfqrlqN4CjTiPS4ujVkaz4eLU2lHnw7zT6A6lVUh_pH3gM8i3oCXPVwsTooJoOWJbspbhyq9xYCKnp0-21HNPzCLVINwaqhz-lDlLIbCGKdwOA_JMl87WdGD5LayW5qEvUftYraymsmX0XIf3FNPBDY1_87bkkxXE_WK0N4jbpeov9Srj0cHx4cG_X11cUhbcHyMz0cn53v7fXzq9Y-kaP_s8rR_cPb2VH0jSYUI5n8_aTnAyjQd3U7J4BGtvOWn_QwrI26zqK787UVy805q4OPvxcf39NEqQXpO1IoWhGiznlDzQqd4PCNIZjRqmnxZZgTBQMlUDcZJzEaxOlqyAcs98MKT9A8X2vgXDUX__9va3MgJnNkMfhnzdTx8s8i_r1VfipJRxWUvGehPJbUhAcvpAQUN-gu5rMsprZkW1ltyADGYDNlKsAUQRKQEQFkSQcMGAGIpBqvFAlUlvonHWJUHUsJRSqOMp6Dtm2yc21VvDo_PDy96arONky0dQkda8nkcU9CsP86Kj7FdlBJ1_kuGmPy5Ijs7IC50S4H4gqrABb1UZMw_TcCXpckXmmqL2hH7Iplt9SM5jLQFUxJP01aLuqSAhLpAWGe38dyyLAeZmZudQsoDS4lZSmxJLdNz81qLBKGDSv9cLFtf6OkXEvpAfx_gB75hmXj5R-kp2DExwBbNAw1HN6r1A7mi7pKi4-4o_S0ej4YtGoeWmOmsQjyi7jCMVl79brZatDAY30RcnhVPRtPVMqEHz5XjmJgYsVn1f5Ttlsd6p3Z_Ag_7-2_6-FL5lYFywLM3JtQmQ9AtNTJUFaG38fwklc2oIAemhlur2Y1K4sGdIvI5JH1coAn6r8qBp_5JUZQ1HqWt9k62JmXtGn1QPxCu1X_-w7U7qvbwZTaYtTWrVYTdvC-vAf7BlWzen2ejIStSqzrACc-yrGHZYGl9J-kOIfh2RE7u7WK0FK4gvNLICCKRmm-bFMXrZtHKRk3RI1vGnzK_mWNnutRhN-LcssH7ufp1W7XKnuBnCs8pUJfFXjOU2Q5krop81fmzdtbRczKzUkdYVZdTEa2rLeQRrrZorpVyoTD10mfGs3rR8-dMTBprrvV2t3iCRJCZJ4rTHOZnzXdobUivDWU_pZc6qdnYZWlNf2D_r3exNhghF4byn9C5kI9NdRuEZxSL1QmKr1kWf_8ZdpImQOajlbMXg-wpfmhB2liYY6bo7Dk5Y7Ig85tQeYeqabv7TSUIEGr4MBgda2vfuKRAWq10PG0929GT2kQkCzVmJ8V2C9GBoQr2_CPt8Zeltls6fF8-IBUwXW5Lxg1GwuDcjIrzXAGVNWgLpDcpwx97x4cX_Q9qTSFoGtw_N2Jjw-ELKRkb4uyLQ5vh0KrTioemVtSKAZCSYvol-7nR1vhddXLWPzo73a7leg3hZYWtWc2HxNbeVK0NiXyT5RqRSgNFQCq4lCl-iO_b3VKOPI_HdLIcOZJ7dWTv07LeEroIP0gup6mhO0hnLJazAhTfvTnZ98LQOUbKax4TCaEIeQX2MUMifVbPvK1l2Ti_V6HGHYrzurfJcm96O07e63WUCLxVqviSrGO5IVk9xzc3VN7lh5X6nax-4VGx5G-QqMyZ1zqd7FEdIas6mjmJQV-ICcUno2nOcHmPZlPUzjaniLWeP99ZVxAqLLjMMQOXFALnAy2dgPoRZwytFvfY4e7AK3BNnQwhTmBu2vyXv0U3mRWopKiUpKgyY1cEWuS4S5bvNSyfBFu0rsc1RlasYps64UBM10pptBtrcZCGiuxsVb50O-WlKwzEZIZ0aH80-JStIIAhuNeo0FsAKRloBoN3LVqG-KFS9juXfa2Uva8KoWdMDWNwwxjkMAY7pF_P0ZI-fZX6T-JGsdrl-bWzWcalRy_15ulpF49-yBFI2wEROD28qZIqBuAuTE-7DFhNk0ROVcxLEgPX8FcDwFG7JvslUqfsegq8_wRly-C8U1YEsDXhTtK1hI9Z_Jj7T4kKafNxnHpDq9liEHMxCZRIsfL4QT_-XT9-X338VT9-nznRbGnNrsdzzePYLA7eyYNXGXONFN8sEgl-RRz7x2wnHb1-RWzM8fRGiTCT49F8W-F0UI3IMA6QtltSMLCsdvSt6KhYuWzE-epl47Drc2seR20Gsr9ShSBlAjn1KH_DSER-ZRw1aR6klUbE-YWdanKgGFVjJ9yk0sdNfJ3ShDsauLuSca-Pujksnsw-88HcLVnObfZscX1b_8qOrXR4O8MgRfE1TkX3NSpF_QVsFKjRwH4UUyGVi0ZSv2gnsM2bPgd8TesmQ6zMtYXuAdvADEqqXlrAXeZ3bWhkwzPsp9ku5qSKVcpTPFWAFDVrtIdIEWD3QR85IwcuiQU-pJT8PlBMVsvhU84bPl4t5qORt3mr8xHlA94YmTHQXijGF8XFxLayZP52nm6Hi8PRQ5LMOZeSHdNuQquj16oOJOGitkFkEAtALUrHn131qnTCmAy7zBhljuwPqkzsMXoXdNVvR_29455q8UF6W22IJD9jTdLM9ym1OQ2ZM7ltfTa_-Vi-Zdmd69FS7R3s84H3HY64yXfF81Y8xUE8mEirOE5oc6LMNSMPvw1l-Zrm6hz0hoZndrlhiIbCjzcuS9hV52e9I_Be3BrYe3UoZ5_1VcmOSMucgIkbmdQUTg3plexuQ5GogVJVnsS3yLy8ZDjkPpNl5LAsJ6krbYkiwwOWs9bV54yBSgY7d80qT1_v5OnrnUr6ushb5wPYKfLXeac7pTy2t1PKWL9-VvKGebJeJ2byfD1789xgFDl96XynlNiXrnP9rodQOL_-QGHYEsd-65kFLflJgfJYAtosVm42JPmqNisFsvLnPeJlKcWJ4CjqZgQix1xbfSkTYPqm-an2C2vrTu14t17U0oiqYT-k7iGcQ56ZrHHmXG67nc2utIfiG5jaaDiUd_VcdvVbQ9rn9BncwuNbnSXdWEj5zEPyuvku5euf5TdkomWWDDhXEqQ_5yc-L4id0Ky3s4KC1JbyWjnsyicbxZB2qYOfS8-eSxashOniGUK6EoqrxygllVPaulOEVhv51dbx4au-XMLY66vTo9dv-mT6J-T7r5Pijg_ZexoEVU5u5FJYcWeqsXITeLNZlw9wimnD-4fYe559Uadh-sXDXWT5oAdNB0gNnh0W9QMF4YNP5Bz42k9lLhWnttFSR111fLa_d8xGuv-76r-5OOy9OTs-yFKj2lJLyqZsp_8xamJDnt0b-mk94PHhuy-PixgHToigzn9fqojXgvFWnOO0q2c6mqXzjlQPe4qcdlFcRF1FGdEtW8bBoVU5Aw8_F5ryECrHoHNBKXDx4Ozd768PT9kn2zTvaY4TNmscfmdzp48o4a44Abig6bleO59fcS7Vrp5Rlee3dnglXZWK8_mVyh6Zn9U0Pw_z2_vl9OzihEBBWMDtH3V-edw73DRXncgl8ZLJJRxXbsfU-yVWZlt-vWMfHeOmhUIz1T88OT-82OtfXhBr0DcN0P8N7g_p_jeC2jK7St9mIfZxeHFEU9k_OznZO9Wwzg8ewIDXyMdQjvg0kc2pkEhswwQTAPL5c22a4w_6cLBdOiVcyyL8kNXOK2tDUtWmu2Q8LJ95dLL6O-UjyJ21g8USVYAExBnsPPBFZwHo62PsXdWZ9D8ctDBl3xR1DMhHJrhbs63ucZy7QC6xHGB8q3jB2trwomYzpM_rq4EAWvN_fQxGiMehFwc58H_3gIusKfFkXMSjpZC-i7Ur-ZbNwc33rMs3fRvnrEe2YD6OB0nacFdVehYtcKAFqK_he04a2Ds8QPyC68oY_jzXvm_l5Bovfo-z-BmY6-RO7ht-4Csu6qnHRuQr31w0UcFFuykJL1eP1qs3HQxRbViMhtpsSMg8NXch7K-hjzwf29ATUayGJkK8mruBO29oghOOdu7qG3qa4BB2vZ1mUet9kcZUDwpJxtllv3d0cKiJivbvJavHW67vpJbtl06Ua_Hx53g0jq_HCc62tYLzlRiQUF0HZy2tcspN8sVXV9NnULrs2-JZ5q0Gk2FXKLeEXHabrzw8_0kNdpDiJpdH6pRlDlB7uRhNEELx59nlnDR0P06Taq-4NYFrEyBvNONq9prP7Z4S1zyVOxVxDu7qFVSplGTDaFOkZNK3I5rr1RZHsFSVF4IMxwQpfVRaXad89aPltWl-R1OOJyFiAl8oJniiXv6ksz7FjarJTlVtGwchy6LvCm-1ay3yVS7unDxO-Cy51Ht5Tvz--OzsXDXnK2hpVvlBx3w0PZkNk5IXNNTR6fll_yMRg-PLcxnGUyxiFtX9uRrR2l8n5NKFtuL25nVCiCYTGU-xjfPVcr1vEUjaQZ0_udeSwl0nt6MphXSenZ3w8RVpKdZXao3s0qxUWJCKzSY9Mr-tyWiwmMG8_l-1IcGiXr5UIZ43p1F05IW3J_h-h3jxEd8EUaPnz9vZ9UO-NyF3DqX_luO3P2S0GjX8D_mVsdIFQRyG6DniKJ3DxZ1aRM3nh89f8OHxECeS_K4JSkJ1W2J1JLHNAgfxeHB2c0OQyBBX3L3UvdHWlsqo5tt4tHw1o8hmSg44Hc2mLdZFaV7cXyw1uk2WB8nn0SDhaKjFSeI6yWyXGyySP1ek9qU7odnw8sutenQRsU1DE8GP4SktjVziNfSN3OxgLb7B6SjgeHRyiVcDRteL7LWaGTKISEZcPywJo3PY2dVclr_mAfTbIOlo8k-utsntoOsGdyv70dgCXLnx1DtbteLgu5y4Yz0fz2bzJ0d02rsUy1txMMiaJVOcppdqiHuR5hV_pcdUEHAuKKdJd6pYLMIbvqeHe1TM_PStPQ6VyieMlQOhF8g7qzdfdY3K2dYPFarHBDS_d6T73C2K6veSzCdSweJATU8CVww55M8I7L_6oQlZNB8x__q6YnEUUFGZ2uHIck3tUG3_l4ej6TD50jKrhxk4kOgANfm15OXOvx1ox7IDHMbKe2N8gDNN7zm7knX1JLXOjyOqaWP9rJyhqGbX9IJnFzdo0au3zdr1d1d-5F25PGZ4Ffc9GGLVGyHa1W7xf8_pdmt7uhqPja1rpPD5X1QJDcfjf31mi6bN_0Un-vg5XuhPNFf9KZ7Pt7a38O_Td72tb_8P)** (view-only, no login; also saved in [`benchtwin-view-link.txt`](../firmware/swasya_sim/benchtwin-view-link.txt)). The link carries the whole project, so nothing is stored on a server. The same link is on the last slide of the pitch deck and in the [README](../README.md).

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

Tips: the speed box under the bench goes to 10×. BenchTwin's GPS starts at San Francisco; set Lat 12.9716 and Lng 77.5946 (Bengaluru), one at a time, then type `HOME`.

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
