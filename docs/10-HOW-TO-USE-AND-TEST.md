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
| 15 | Friendly errors | Register with a 3-letter password or "98450-12345" as phone | "Password must be at least 8 characters"; the phone format is accepted |

### 3.4 Through the API (for developers)

```powershell
curl http://localhost:8000/api/health
```

Expected: `{"ok":true,...,"shards":4}`. Device uploads use `POST /api/ingest` with header `X-Device-Key` (see section 6.3).

---

## 4. The BenchTwin simulation

### 4.1 Open the live band

**[Open the Swasya band in BenchTwin](https://benchtwin.com/#view=ztX0LU9zGtvVf6cypa88EjVC33mBIEcA23-F1GIiTGK5LzAhQeUaaSMIYJ_7vX629W695OD6putSpBHq6d79W7732Y3L-7M2jvCx6W-__7D0mk95W71H2jF75PI97W724mNuqZ_Q-97Yso_eF_plnJf17nmfzorf1Z2-ePcU5Bha3PaM3ziZJet_bKvPH-KvRm0a38bS31Tscnduq99WoZ1HNLMXw_nkY-DzP0OWZhvaqucpkyi33vS3ZEv_mt2Hgi6OTq_YUdjPFbJjGmTfrTiHd5RlaMk8Pz4beiXhzPmoLdRqh86xkgd9c8jwrelu21RJ8_jgtYvExzW7bgt31gteKDdyW2NH8TC1J9drHPClkcKus4SybPE7jzhSrlt6W_TFJRRnP5m3ZfiP7tkzbMHFWrXgWjfMMUEjLOO-1hZ-NxO1jWWZpW3rQWnkyG0bjMvkUD28fv3yJ8-49ut9e-8885OuN0XtK8pixHhEG__plf79n9G4J9n_Zv9gE4GkGOP8rdu3Qxq3cTePP2MDHesxu3TuOelvSdIxe0dtyTMtRISbubb0fWqaUhmWGoTG0TMu-MXrT297We8uUDjdbpuXcGD3q7AZmEBrSDIyhsk00o-9Q-qYfGNIybWMopelAymSN9MlK6fPe1vv3lmEZ1o1BozxDmjaPcm-M99K0fMM1lW1Ypi1vjPe2aYVGYHoBxNwY713T8QwpzSAwpOmiJcB46ZiubSjTcSBEQYp0zcA2bNOFGOmaoW1Iz1Se4Zge9QrNQOom1_T9G-O9sjER-oaGZwaQrnwIlq7pKiMwLYUlSdP2MWMQGKEpbTS5tBMHZ6Mg3OYDVPRPadoY50jTlkZIS1d0SGiS0ghMF51C_-bmKxCnwfDm9KABA_9Rg0F5trKDZTC8OT3YrXt3wSAt5TZgsMLmusIWGFR1XbLGgk3ntIQF11QOY2ERCouyJ6tkLyHBrpEgcVqWGbpAAgYFHm7C9HEFrodrRoODBilNzzUcU-H-fNNycDG2MjzTBp5CM8AVW7YRmIHL2KAWn1DkeoyNwDGkb1qKBqMpoFvyzDCgDzBSSTNUNNQ2gB00OVik9DChUqZrM2BCAp_vGco1FWawLd1m-QZ9jjabxDk4LdtiSNoerUThE9vmPdkBJiTU2I4ZBtzk-oQa2zEDu4ua0cFeg5oDJduokXEQxCtUyOhgb7fu3UaNbYaedFoqxF6tQrz6kdsVbBxa9yJsfNNT6xSIvVqBdGUvwSZoFAi9aqCSDtrSZw_EBGi1TB8NHkFNmgqgtgkjuHjbDFwDV8wgsenRh9JQpkdNnml5hvQN23Qka48Q0HAVwGez8vB9NPkSC3AZCx4hy4NSC3xWHq5Ek-ManumFrDxsGigNn7WVHdLqPNODcrBJU9iEbQ8aB_t0GCr0QEIzxGyuBVhIx2Q95KOb69ArVQRnabrYiuuhX62HdJPtrtNDo_3jNqJUG1GOHVmOvwJR-8e7de8Fo-TJlh6q7MN3IMqVpvKXENXSQ8uQcv4JpNQiohxcKNk3hXN2ACegSRGa6GAtWEulWOMEQJOHFh_PVdowMdAyrqFMG1eulY2P27NNi9SbZYYAGDSKrc2RY4aOIQOoF8d0yBwFZMcCwMc1FYFF6SY7NGDlWI9AtwR4HR6rFscCmKVvBp7hmzbpT7JggCKZNizVCQhVHj4ITJ8MrjL9kMwktJDLYMHmXEAG9g6nYJGVdAi2FltOj_QwKzNAD_I9z_SdBnqSm9w1JtD-B3zI_iYfUm6wrMwsuoAaeS015HVtYGB6xvdxoa7kyWrJ61SZxXchTR-GLVAY4NPBGx7ahopVQAAqRHc8tLWSUjCyAUzP0DVlqI0bVh56xtBjWMmQyUxoG8OAoaBs3BzRrGFohpCuNAiUov2xXrJMJwR80KZxazuwrp4pXWMIFuYz_hjYgQGewGPJCkvTpybH7l70f8917PVcxzaDDtepiMeijrFXWC3PlOHCRa8nOouCJysFL92zv6RgHFw0FAyRFse0DVINklkiWZGA7VNA9ESaKjRC0wHl9ckcOZgwNN3AsE2PGYwHeurIWnUo1vEh7KNN-oUMnI9_eKy8VIhpPYDB5-dpS2yHWLhvOr4mMy5dpL90jZe_Nrd48WvHUtw5Y2VNlm_x8tfduvPCa5WrDAU7CovOi_Yf2tSjc4kusPhtI6ElTFYLXrrEsH6sPj9WukMbA-gtOnhyHk57KPn5BjDz_MaUGXraUYFW9Xxj6LBxAXEMsVIp8YZJa-LB-qRqQzxioijKrtSvj1dMVEf5RG2wYjxj8o5saGNMgXVYPNZ2wMICXpuqHRalDB-UGk-bnqwjcY4eqwCHN-EQT2qeNjd57pqX7fwDFe58U4X7dsVHu-9PVaDA5bj1lSoNCleZrgMbbQwVeZJ_o8WXhU9WC-8Ao_u4cdbDyqMF5yC1PSSnMDAhgcjA0CETqWCHLdPDTQ59EuSyUiB_YRiS1Q0wNfNW3J3rG0qSzWYuiRsIfUORUlamdKktBKaUa9rwnTySBrbqGsozidLSSpVPPosHcNhMH4e2pKEeFuKYKqA2cqwVrAnZJ2oLQSyUh0PW2mUIqPg0hQIxkdRGBES5JmyZQ6tzJYQrByDy2MEZui7eBFge2Ap3CwF_JU0PTSFt1lP4S4bMYMj3H3ouO3gBdB05jkOPHp0E8aA3NvSZrlimE2hOgyYbTBoOuuN3IfzfGyfnW8YptG23gXCLFPirIRxoCDs-xT6WILzGPi3LXoHgYAWCiYYE5IgzgG2D_FxLQ4eQ40PhSaYKQw_IwgoISwGjFQCGdTIc06_gSg6v50OnVGh1iEqGQX2pMtChGrJf5LINFT0O8sRrt33I5gt-UwjCbXMjmTw0EuWW1AiKTKPJqQq5zaO4EUcCAj0PYOyjEZbV0vM4rGo9OGBkRKnRwyOQrukBuvywXboDF7ZDaSYO5ogJSOPigdFrcX0iyoCCoTQAPYu0KM7PsCX7_gB4KDVQbVUhXJk-IdWGm9qF6tnVZctXs502VINYOVG0DNWzq8vduveCtg1byrYBU9AG6lLEyLWWQCo50rcKo12pk5VSFxHqNKEiyeaYSE3j4w9xRAEOVDENHjqkPUlVgsuzjgUeEA00XK09Q7pUD9rB16oIDowL8LC5dflNkFKDY09XZgVazdrUpggXNXDJt4eHH3CgAMD1aJrQBcposArIEHl4eWTbtfbF9WN1hCjWvlizb6jAZA0dUGDABqeHsWfVa9Heatz4Fbid1cBx_4GZdtebadsMHT9cMtM6Bryo4oatyHNjpkO6-e810lrEooYbrgo7N0ZaB51ho4EBSezN1jbaIQY5tJhyD8kTIxcVhM5pIQieFigdywrB5iX7TUqjEX6Zb7CHP7RN19W6D2FDGy9j6Og7QuCRzLfrEv2TGkQuGU1Hgv8RrxsqjjpSXHvomx6bZjwoRT7MUPvvQ9sG31DkwAPg3IgR1BNHSvuTsC6KKActmBopvqTI1QctJO3lkDepHOh28EJW5S7ZYmXDvtPe2JB70GdKEeslvaptOR8HztLXjVrXUeQV58AkwnMpBuKZWEBlv70AJkjyXEpT8I5VRyufU2PYqW0B9oumXf29bXdbtn1VdMv2GuDL1cBf4bQ0xr0N_HWxrSXRkzWiF4HvdYFPiHRxRUOdbxkq-JABXY3FIXOAE6YckJSVDUIACsBVWgUHFPwMsV48HgazhHVXCFcA9votOOipHHJcHDNwNOwdMpquDYRbjoa9cgi4HhDOvEJ5cEVBUil64Tra6IdEZn2GuKxwT4_Bo8NjjAD3xFOVSyi37Qr7Aab3QvZ-ggr8tFICZMV0HTob0GeHEG3ZGv3YgKQXDvbhVzRW4VQ8lyBN8Tok11xHJxeAae7rSWZHlsOQrkx9EC5BuiYAqxC9wADcNqAtKxqP5TKgawbgrlDkVlDjGVFOIGmF8bcWrH-D4ibkvwDhWtqy0bdWWf1WXFZbfQqrK9eojouclRCuj-auNo1SuCtLn7NDaQnPtJ0qQ4C4WIBbQs7Arnwt0lo2mlxmr7Y2zWhi5wjxW4YyZSfprShsXjlk7_WMiiwLXDIyO4FGrCXJwanSmCCpeBgKG5JMCmwGu06OMR9BZpFDxyHITYVfSeBBuoL35NB7lRSwU6bt6DabUpbGov33_oH9975p_0O_gc2Cv7HK_gcd-w_Dqyi48PcEoCt7FQFY4eNw7ge3JrWPE8LJccm2M7pc06a0MFnxkFWc51NYDHpL23BFSZuQ4jLsgCAoAu7pB9BPsmKGFg7ephgMxwVgE2UVmJFaY8IgU3yczS37TSpkVyjkAItbWXVFzwrLoXSSBoyPFJHWLLbmgpQ_BEeR2iGCa45G6Etl6xU5xFJDhOOHpPW0T4MnpdDm6QW5Djvc0EmBVpaujyBGQLoaYWKldZqDoJKnDMBbG29SqPTmhgge-9qi266BsZrmsjHnOJPt6_fNtpwiTUhxLED4H9hy79u2PPBa7o-zGsTOMojZli-B-BvG3FkNYufbIK4xrANNQWiQdz2UGtbETInj6WA9LCbCtiHIJeNcSg5HuYEx9CteCgzalAuwKvsc1LiUZsVK2SWCdZd2o-wCilXa0uAtawjboY4QAK1MNezKu7UdhmuoMewQjQNfVZJz_XBeQprNYsiyUnYoQhSSLYb51p55CBhDKBKwnoax4-rMiAorN9zG_KjqMCjQ5Wkg245BkQY8Mt_XzrmPaK4VEkL9ygyHLYS6tWleB9CD_7Qss-xY5rvbYGxZy_A8-M9u3XlBw1oq_CfgdK1lZNKi_w-BSUEgr9GtDuy0ZzJ_ZFrlm0gwQBkiEKiBicsJHPJ5HM0dSUMhCRZoYMA20OIVKVdWPEpSpMhit0Oxp6yIx0KfsaAbHfP0KYEric3VfjfXCABsUmfgoawcAnHIXoetNKMMaCr4TbDeobbInAqFSVG6PGXoOHDkqEaI1CkrRMcnFUumpuaIND6kLACcOq_Su2GlY7WH5vpQ4j5nAR2N1dAxKFpFodp_glX_L9mCaieK5E2csbPEIf2_5G7VdQGn0mpwatVei2zH660m1C7rLI5iZucZMGo1VtcVkCzJnqyRvYBVS1UeEesvi6PVksCqW2yHosukRUPNPCkMSWrU0Y4U-JdDNp9BrziQyOlTp3oJmrmRatT-luSokSQdyBOQw49GghTH_xVF_pG7J-ywa2ZTXJQiScAJ6zUuZeG5bZ2SHRJLRUbBAIV0qneIVWOwo9i5d4lJ2sQgHFdP7ZL2lgQfJ9B62tVvkZpk0IWP-m8tsf-XWmuHpbJVA6FaJcHGNRBylyG0GkHfsMMLsidrZC9CqHaq-ZlapqN9alnTS-lqSmjrTuSWWD4FeZrbpSzusIoTcjkFmyJZuQnICVKZiNMKs3ChWkA-NTnhbOttShhBXSDMpNizoY4W8zkd4iTX0ycKgBCio6mtWwXNgSIOMDEyoCgl4aiOZFEtEnSwU3kgkstEqBypgRKm8dpYCnSrE64BU_DX0eZZuwCpYzgngbz1lgwnjdmtey_SOtmqimX94OvinsU6SF2NqKtA2LV1AxANApO1pgCyK3OyWuZiSpnKI2y3qgKgQjGbCynIItrALdVuse6HugkoDiIZMHQrHHSBYrCrGhFEFSicyOUfXAnk0Q1o2ya58NUnrFA5E5e8uVS9xkERymdIKjpAZVFI9jLQhQVUbaQ4Rufp2gLFJUg26TDyl1QAg4YipID4GmlF29KKDbEfGMCQqyMD0pXEuCQnMm2qHsKyKmNnh9Cb2IskK0ZK0eGYO8MRPSAQwRxW0azsXK52sqhWi3CrazXdKlWBkAtcIpsaOd7iUGSnA85_4HUE3_A64DqHi14HIakBp-U1QKpLlJoAYguff-90VKInq0WvYnbowqWpdKQUKtG1YghNUHKCEUST-9qYuoRQy4V7SgCle_FMKpP2yIOm8kTKEEsquEMRA1fxWr4u0IVe4kJeCyVjqMSjuDJXxbAWJFe3Kii3CQwhqUal09rQs9To2OQjcNW4hyvnZHINOaCfGhV7qzx1qGWCHkIJurp-j3I82IqjnV2kf7xKMTs6J6hsnVGCPXCAYH4vjqMrAuGYULRTebrkmLIBni7MYr3uUvjd00lKRbkdJLMCAx42JSSRRvSAb1Bo7Qkh9VNlhuBP0zLhm-sYuU9FSzdf8fWENJrh6w6jp6h4jsRtlE5EPxD0BZ1Bz8AXI057W7akL9mg4-aPotV3S_wcp-OHy6ckFUUye5xGZZKlovgYl-MH0adv4IiD-NO_k1L8Ig1RSTav0-tUCHGWTp_F00NUivIhFucjocQknmUijeNJYYg0Kx-S9F7cZbnI42g6fIjyyVOUx4K-ACTQHE2SrNgiaUIsTIgmCMZSXxbiNo-SVPfkb-9Ia3hw9lrwz100nYpJXMZjbMIQRRnPC0M8xBG-XiT6J-dXQ89yLRGNx_E0zrNZXMa52BD3z3k20HKbb_CI6meajSMtMbqLxZcsjUV_b_rlIU5mcf6yEE9ROonzJL2vhCjxWUjrI32zpmAhRYmrSVI6C-zpZO9X25KWEnP6as-GoO_iFHFaZLnop1mJzvXtvCzEOCqjaVbPcTCSwc_KEq2fovrGTZxH5WMe657zx-JBf1mm6omvz_QfsulEKFEMxKa47h2JaCbO_n3dE_15HheFmDxiS7RWOtlx9piWk-wprVbAX68R_PWa1hXUHQ3MYzTHI6JplM80dA4_xfmzkJYoRFKKeZ6kZSFwtLm-r-qgNFyj-Vz0CQx59lTEubjNk8k9d4eIQYWh01NlvLrNsnLXeFXEf-wadMBGMc-UgRO6jGdzg7ExjUpjmqXGQzaLD5KiNIoyKh-LbZLEv28JS2QfDSFF9lgWySRuQGAIxRveEGkm8riYZ2kRG8IWzbeTDOGIafZEl2tcp63LckV0m2b5LJpiaIkd80KFJx6S-4el29wWG9ISO2KeFQm90rs8m4lJHE1EHo8_ZmmS3ps0xeVDLIo4_xTnonzM0wLHWMQiSctM3EWzZPosommcl4XoR_O5IUYnI3EflfFT9DwwxVlKx473yvqEEPA4nWq1QFP0TXOzoIv5QF_4G4hoWmSA76QgeRg4jqZTTJ5nj_cPfJdHJ4FlHVfqYxTnSQTAzGYRBvbx5S3gnvryh7MsTcosH2yJt2cnh2JHlA9J0RxCUgjcniF-Pzs9FK9mcZnHxa4hRpd7l1ej6_THzev0X0k6nj5OYvHqXZLH5sNuu-kySZ_fnI_Op4_Fwicn51dQFx-myf1DufDZWRqvkHUQTadRcdncGX1-nW5uiuHCj5CmGB1eXh6dvhktfcg_1-m_JvFdksbi4nDv4Oj0zYfR4f7Z6cFI4NnQz-Zm58nE9KZORRGPMzrP-hK3hGcNGoEHh6_3ro4vP1zsHRxdjT6cCGVZlUDge0hKDrr5sRBRnj2mEzrmbfEQTT_FEyxgPhND4UFrHI0uG9Gjy8PzD_9uAR1U-Y5Fv4uT9DbO70k1D6dxel8-iHGWQjmWjYjXh78cXnwY_fvo9MM-ibB9sxLxlCdFyW-DX74aOmJf3MZ4ZeMMSm_1eStTnB-djpaM2kAsn_f50emH0cEe63LJE7PBGR3sLXTbP-ZuqtNt_7jb7eery8uzUyEcfchaHZeZeHN6IPoJvt-YRlOogOnwcT7ojj47PXx3dHEopMujK91_8J_FWX7__fBCCKX7dTX0RtP5zfnow8WvfD_S487a8l3-Ku6zuBAPcR6LPj9CNegOvayG-jwU1grfk5x0l3N-dvnh7YUQtsPd5vWXWMVTMo_z5d5nSghbL77-bmrV-Tp9q-mDVg3384J_66vBdgO4zU1xtXdxqUSWijfnR2fS25S-6Ldt6RTHAkYkxg_x-KOYYMfYxcc0eyLtA14lmt23tASm3b5OtXYQs_ljH6pgsH2daq2AN4l_91t3h4-X1AOp9xGZ_P4LPQgdVyPYNkmrHa5RFwzh8UOUC1i_o8n74Gb7OqXnJah57_j06uT9jdgR1z1LKttxPT8I937ePzh8_ebt0f_79_HJ6dn5fy5Gl1e_vPv1t9-ve9vX6WOSlrb6UIoi_uM0EzvCogUmaSmEeMjRYAgYV_3R3TQDHYxn833dcptlUyEeouJo9ih2YDJh5R74JKqGzkwwzpdZGU21dPw9StJxfKEVXbUKngya6TgquTP9kaW6Cy-TFdmJ2FlSfPWCo3T8kOW1FP2nliNoCw9RsUfNrTXz4PkkP-Vx80l-WP8GStE5lbgo6xnwO4s3YM0O8_yk2QBGnuihdHXoMsrHYke8PH3ZwnrnB-pH7OCFGuJc7CxwA0NgjSkU-3Nc1mfHJ3oQ33duS5Od39G72S2fZvw5KffB8fRGoLvqv-la4vRxJl5H0-mojMpY_Clefzg6OD40xOsPry8OD1_vHR_j96OT8739S_w2ujzipv2zq9PLg7N3p-Lr9nXaiCCetaPlACtpkdyn8URMM1DFaDq9rLCS0Ji8e_L3F_Hdr9wDv_7W_Pq72BGyBel5nOJADj_FekOrD7rAx1k6rulKGn8uK0NsoCUV42kckVLsrnYaFeUe-NdJ8d7Ba_zTMoT-39elvU2zpzNF4Oc130aTt3n991L3kh-ZZYhyFI_1b61nY4jbMj3InjTyYBqu0jKZamGjkoj6eDYhLUEagBFRZMWIj4TRsAaAOIrxY56jK_sR0RSn8izyKCniiYhS0ON1Os4xxdvD4_PDi3WkCDqOr3SCN9Ln36eRNIT-NWt-jVTTqgbiT15i_MdjksfjMkrvH6dRbggyQa-Ea4mPM_BSHvJZ7Ij-NFNiCJkD8aMYZ0UfqiRKi35_GkmxgSngPqkBPpdS2ohp3G03Up5JSkRSIsm9LNepe-UxKLoo_sjL_mfxo_gsNsSz-FE8ww58xTHR8SfFKVjo0eiyPxB_YmByJ_o_3M8Ls0xmsZkUv0TTZNIfDCqJ1ZsV4P3iAcvo190fsse8j8V4FvzfqnmWpI9l3B-IDWHbFjbmWQPxP0I57bU-iN0d8J2__hIP4pXwOgslx2JvOs2e4glojUgM0UXofTQ_KfgyOsiBqqHRIrsTcTR-EB-TdCLmcY4hmL8rB5Z6R8yS6TQp-oPt6kzaryu5ET_sCEu8eEG9h2Lhw1fVYpbObKEj9OZT-wzwnyqp9v0pSyb0kPrdBc5ol-0XVi1WbIhZsS0myX1SRtN3eVIyV2D-Zoi3R2_eDrbF13WvxDUrl2DtM9HLKqOPldGsgZOW2reFM9nWdj91_9wS_bYZ-ElIsSUsPuklLVkdf2WndsTL85eDaqKNHSG5D1Mqk_z9_nUPzvp1b7DdbWf-stj60ni52LSxQaxkZc-l2R7y75AIJvOd4jSB-UmTnS2BR22I1cMXZllkNGunbJ3pD2T89S0uLIaZhSG875icmce6viuEV_yK3hJevaZY9PdPUJLp_WCWpP2auhjCtfBjWncDHMwx8XMymxSWyKP0Pt4S1tC1KqX7VcTwDhbwYRA6ls5-5ZECaQut07T_cltvah2LbN4wWShSWnANDNFQ5x9FGX8utdLSPnL5DH87Lbc4rAUNYVAARES1Q55mTyteC6Svegzv944PLy5vxNKDmKZ9mp8GkaYh32VnR5AWrv6wxU_CtixLbInA0g-1owC4pdl-S3mu1TWeKU7OLo_OTrcWAqoGk7JG1zzOJ1EZv-1qm81N8bYK6CFeBX6AeGsrHPscPQ3MViC6dsZ0RBqBiCdxpPZFHt8nBWK2iOAWhaEnKDISS673y0K8Pdl3g8A-RlxpHhUFYkSPoB4ZotXZYnhrKZRFQbQOLx7O5o_mfVzupffT-Hd9jk8PyTQW_VbHV8IatAdu7Ajbs9Z03qUPO_2HVf_GnOLI3yIaWNOuZS45KuM5M1XtypxE4C7SENFJktb0lu4oS9G7upzG0drY2F5-IBsbLSJzTMBNixJB-L6O8vyIQH6_TzMOaTqQClR33xkCiYu7Af2b_grvKi3QiQMJjgNVyq7xsl68EC3N9waajz2tjR1xvEDHmlMcDLbZC9O9iiRd34s8NHQkYyvqo9tuH12jIGYZYo6XyfhjdYIABuNeo0JfAaRUoBmPf-0PDBE9d9p-o7Yvnbbfu0LEDvPCCMQwAjOMQA2jZ_z2Bb994f7fRYwisUv7G1S7jFofvdKXp7fdfPRDjcAXLwREIOl212VUBMBdqJ5BG7CaI7GcrphXQpJp-HMFwNF7QfYrxCfJ9DR438Fjq-C83X4IoGrMnXhq9h0r57G2n-wSbuzAbLt34kfRJxBT82Bbu4mdj5_1x7_pj3_vfvxFf_x7ZUSro7VMl_ZaO7GVE7xde6685gVGfJfH7PmyOLKP1U3a-vwax5ic6bUSoSanyXxLIAUnktk8GiNmVz5kj2V3oq_NRM3JVSuuT69ah1rc2-p1LOyA75e77AppATmLLv6albD8zjoWpLmQ1loRBRe2u5GBZlUrJ6EhnTnuotuiH4mhBu4uh7UXV73aJ55lnyj7dR8l6RZZtmjxWv-sckPat82wSH74Gqf89jUq-fkz2MQmbuJHVhXcuRnE_ZtxDNt66Abga8m7CrG81z6mB2x9y2899dYB7hK_G-BFrvgM92kNmj2J5pTq-E4XIE3PBdpz3XsP2N3ovG482dJRBcoEchAdKE5SYVMq8Y5ymM1-NPLWX3W9onrBa90yAtqmIHz9j1DiJ3LUxJY4PnvXBKAR3Y_jOYVRqkzoOqza-qQWYcRMVBniuofti2E7w2iK160kXjwxiS_yDskadHnYt8idb4pfji73jkeiT7nqwVIXbfk-4USKyvKtiv1Ue6953JZOf6_PfPelGt4mpdg72Kec8gOyyDtiFs37UYpcN3hIv8kkDChG5lihi38aQnqa5Orw85qBZ6o9MMBAZsdrjyUwxfnZ6AisF4n5vdeHnF5cPJUqC9lmBETb7vK4gElDZKUqH2hiNHhSnU-iewRdXhEcaotJMmpQtuPTnbHTqIT9awesu58TBjrB69owizpyvV1Hrrc7kesmZF0vYLsJXdeTbrdC2O52K1j95mXLFtZxeh2TqUP1ZMtrddGE83ny7VZMn6euX_eiA4UU8Y0o4hKZteW4gpb8XW7ylN3ZylNerUbqU139KBCQPx-JaVaUW8RQxF0CGkdMW3xu01_xufIEtFVYOnexwbe1uRBBFCvug_sewjTUQckFxlzLHQyq3bXukC0DERsNh_atnvOtfl0R9Dl9CaPw7auu4m0kpJ3u4JBufUv1-VfRDd5omyMDzp3Y6E91smdTKOx6q2poKG0rqlXDrp3UaJa0K3LxU-uzDY6BtTDdfAaHroXibgal9eSE1u7SWFz5de_48PUl1znsXYrTozdvL8VQzKJncRs3ZTTmdU9soXN8x3VXTVnSys6rwFvtup27abYN2x_g7mn3TZ8V228-3EWMD-9gVe5ohV2HRr0Rt9H4o0hSqqzp7KVj1NZq6tAUx2f7e8ekpC9_E5dvLw5Hb8-OD6rAqNbUHLBp6-m_9ZlIkVelOTvL7o4H23113Hg4MEIvXrAxeiVCOgvCW5PCGXTTOZqj04108zxNOLtpbnyupm1XSMXrIMeqHXyHnQss_hBPjkDngFIcn70TZ7_-9ubwlGyyErMkrXFCao2c72rvL15QC01F4b9cvBKOO6j316SkBt30VHt_S3krnqrVXO-v1faN_clV-3Oxv72fT88uTvaOxcXhCAU24vzqeHS4bq86jPvihY7j7u50C1AW51WGUNJbnNjDxEQHMUxcHp6cH17sXV5dHIqhLjLA_Hco0dHzrwW1tEyhC0Y2xOjw4mjvWOyfnZzsnWpY1zkH8N8l8jHh7J6msTUVYokDqODjs3f1_qn3ixfiB50XHLQShEsxhB-q3nVnrUi6r-khnk7a6Y5h1X-7nX3cXsoptqgCJMDLIOOBP3QM4MUL8S3uLhaZ9Foyz5x9nbsxjtJxPJ3C33hCEjdHELHtWXztGMCFY6HzrDb34sWKg4DnrKm_Tn6NY0p1kXcD0_cEpPBxJiWVucXTCc_dHFvLrKz3av7LI_mqy2_ORiKP59NoHBcrikB5Usa-Deyjvwbt-cXhaHR4AK8FdcBY-bx-c1_bATU69xFF7isIL1I6LuS7oZqWFZRudarouifeXqwigPmKZMJ1j2uNlruvSgZd90hPrOhN6sMQcvUUzPlWzFHHYFfMNM9WDWG6tXoaGPEVQ5DVGNQGfsVMM2Rdl8dp7rQ81zRdSA5e98TZ1eXo6OBQ0xNt1Vu6jq5cF3u2tZYOjmvx0acomUa30xjJbP2sqQYG1FP3QX6l3w6zcYz4-jp9ifdW_ZW_rGzUeDYxmWizo6UGVOOwsSPG2whrl0n6GNdxKvQu82QGx4l-z67m8zjfj4q4OyvKJFAnAcp23VuIWFOu7nu8me9lTI13g-K8hiC1AmtYbYEwTPEuKR_61z3yW697bKzTUswQxkenx9uCaj367sAss6OUvEiImMECsuKdiVc7OtLTlFDNtrvPduUi-Fh0EW5vsDCiPuWmyOTbNE9ytezVudgUx2dn54s9KpYXl491cmOepCfZJG7ZPkMcnZ5fXX44vzo-vjrXiexOL9aDZ1eX51eXHczfxvdJ2pfSVVVijcp_uVmXixpVQSh3yKN0ks1GcTzpz5JxnkHD_a9YE9kQr16JAJ-vjl9olwffDKCaCjafCVVfiGRjY1CV_FGtAtf58fx92xvcVHwWPbybukyrVZSHHITeIzLY5Kd1opmbm5y229iknO0EiUD6HgVaAnHfolNHs8cBCRxH0_HZ3V0Rl9WlN_WOerbBdrutiMt3UVK-zvL9LP0U50WSpX16Djy8qRlsDbqPy4P4UzKOyQ3pU2x2kd0N2gPy-I_HuChbdZjV8uqCUr260LMsQzOwD8GpNHThrKGrYKt8VnSHpCSM5NHJFcrek9u8-spIhtAdogC3z2VciDlU3eOcj39BCetvOhTJ7O-s3SrNj6lXWDy-j5UjQFJXJpurU2vyze2IGT21aZbNv9uV0gq-Od6Ojke4Kk6RxG71YA3PwzsmQ6-pYb7U0I5Pbnex2PgVVBuH2iXiXbpSjnyUdmKvk4fZRLhXvP2ie3RSSj90iBbRv7rWR8-52zQt1gJZf0_EmhSWXj8q-sjNrpjjf_WzuSmkePuFla-uDmyC753XspCOKJdeHLrt__x8lE7iz32rmz5ACmAIwNRVwOW6itW1Cx1K5SP9yV-HopRJWjxRRKOa6rtedJ0A6IZq9WftqEA3oqUPvCqV2N0R3eKuweJXMn6kW7k6JmQ1FRaErm4NhjZ0Pfo_HrrvbaWP06nRu0XYnP7TH4Fhu_SfSemlWUn_10M3Ru9TlOvf8vgP_Vs0n_e2evgPqZtu7-v_Bw)** (view-only, no login; also saved in [`benchtwin-view-link.txt`](../firmware/swasya_sim/benchtwin-view-link.txt)). The link carries the whole project, so nothing is stored on a server. The same link is on the last slide of the pitch deck and in the [README](../README.md).

To build it yourself instead, import [`firmware/swasya_sim/Swasya-band.benchtwin.json`](../firmware/swasya_sim/Swasya-band.benchtwin.json) in BenchTwin (File, Share or import a project, Import). Step by step: [00-BENCHTWIN-BUILD-GUIDE.md](00-BENCHTWIN-BUILD-GUIDE.md).

### 4.2 What we built

8 parts on an ESP32, 20 wires, and the sketch [`swasya_sim.ino`](../firmware/swasya_sim/swasya_sim.ino):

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
4. Open the elder in the app. Readings, alerts and SOS arrive as the band runs.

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
