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

Run the band in the simulator: **[open the Swasya band live in BenchTwin](https://benchtwin.com/#view=ztX0LU9zGtvVf6cypa88EjVC33mBIEcA23-F1GIiTGK5LzAhQeUaaSMIYJ_7vX629W695OD6putSpBHq6d79W7732Y3L-7M2jvCx6W-__7D0mk95W71H2jF75PI97W724mNuqZ_Q-97Yso_eF_plnJf17nmfzorf1Z2-ePcU5Bha3PaM3ziZJet_bKvPH-KvRm0a38bS31Tscnduq99WoZ1HNLMXw_nkY-DzP0OWZhvaqucpkyi33vS3ZEv_mt2Hgi6OTq_YUdjPFbJjGmTfrTiHd5RlaMk8Pz4beiXhzPmoLdRqh86xkgd9c8jwrelu21RJ8_jgtYvExzW7bgt31gteKDdyW2NH8TC1J9drHPClkcKus4SybPE7jzhSrlt6W_TFJRRnP5m3ZfiP7tkzbMHFWrXgWjfMMUEjLOO-1hZ-NxO1jWWZpW3rQWnkyG0bjMvkUD28fv3yJ8-49ut9e-8885OuN0XtK8pixHhEG__plf79n9G4J9n_Zv9gE4GkGOP8rdu3Qxq3cTePP2MDHesxu3TuOelvSdIxe0dtyTMtRISbubb0fWqaUhmWGoTG0TMu-MXrT297We8uUDjdbpuXcGD3q7AZmEBrSDIyhsk00o-9Q-qYfGNIybWMopelAymSN9MlK6fPe1vv3lmEZ1o1BozxDmjaPcm-M99K0fMM1lW1Ypi1vjPe2aYVGYHoBxNwY713T8QwpzSAwpOmiJcB46ZiubSjTcSBEQYp0zcA2bNOFGOmaoW1Iz1Se4Zge9QrNQOom1_T9G-O9sjER-oaGZwaQrnwIlq7pKiMwLYUlSdP2MWMQGKEpbTS5tBMHZ6Mg3OYDVPRPadoY50jTlkZIS1d0SGiS0ghMF51C_-bmKxCnwfDm9KABA_9Rg0F5trKDZTC8OT3YrXt3wSAt5TZgsMLmusIWGFR1XbLGgk3ntIQF11QOY2ERCouyJ6tkLyHBrpEgcVqWGbpAAgYFHm7C9HEFrodrRoODBilNzzUcU-H-fNNycDG2MjzTBp5CM8AVW7YRmIHL2KAWn1DkeoyNwDGkb1qKBqMpoFvyzDCgDzBSSTNUNNQ2gB00OVik9DChUqZrM2BCAp_vGco1FWawLd1m-QZ9jjabxDk4LdtiSNoerUThE9vmPdkBJiTU2I4ZBtzk-oQa2zEDu4ua0cFeg5oDJduokXEQxCtUyOhgb7fu3UaNbYaedFoqxF6tQrz6kdsVbBxa9yJsfNNT6xSIvVqBdGUvwSZoFAi9aqCSDtrSZw_EBGi1TB8NHkFNmgqgtgkjuHjbDFwDV8wgsenRh9JQpkdNnml5hvQN23Qka48Q0HAVwGez8vB9NPkSC3AZCx4hy4NSC3xWHq5Ek-ManumFrDxsGigNn7WVHdLqPNODcrBJU9iEbQ8aB_t0GCr0QEIzxGyuBVhIx2Q95KOb69ArVQRnabrYiuuhX62HdJPtrtNDo_3jNqJUG1GOHVmOvwJR-8e7de8Fo-TJlh6q7MN3IMqVpvKXENXSQ8uQcv4JpNQiohxcKNk3hXN2ACegSRGa6GAtWEulWOMEQJOHFh_PVdowMdAyrqFMG1eulY2P27NNi9SbZYYAGDSKrc2RY4aOIQOoF8d0yBwFZMcCwMc1FYFF6SY7NGDlWI9AtwR4HR6rFscCmKVvBp7hmzbpT7JggCKZNizVCQhVHj4ITJ8MrjL9kMwktJDLYMHmXEAG9g6nYJGVdAi2FltOj_QwKzNAD_I9z_SdBnqSm9w1JtD-B3zI_iYfUm6wrMwsuoAaeS015HVtYGB6xvdxoa7kyWrJ61SZxXchTR-GLVAY4NPBGx7ahopVQAAqRHc8tLWSUjCyAUzP0DVlqI0bVh56xtBjWMmQyUxoG8OAoaBs3BzRrGFohpCuNAiUov2xXrJMJwR80KZxazuwrp4pXWMIFuYz_hjYgQGewGPJCkvTpybH7l70f8917PVcxzaDDtepiMeijrFXWC3PlOHCRa8nOouCJysFL92zv6RgHFw0FAyRFse0DVINklkiWZGA7VNA9ESaKjRC0wHl9ckcOZgwNN3AsE2PGYwHeurIWnUo1vEh7KNN-oUMnI9_eKy8VIhpPYDB5-dpS2yHWLhvOr4mMy5dpL90jZe_Nrd48WvHUtw5Y2VNlm_x8tfduvPCa5WrDAU7CovOi_Yf2tSjc4kusPhtI6ElTFYLXrrEsH6sPj9WukMbA-gtOnhyHk57KPn5BjDz_MaUGXraUYFW9Xxj6LBxAXEMsVIp8YZJa-LB-qRqQzxioijKrtSvj1dMVEf5RG2wYjxj8o5saGNMgXVYPNZ2wMICXpuqHRalDB-UGk-bnqwjcY4eqwCHN-EQT2qeNjd57pqX7fwDFe58U4X7dsVHu-9PVaDA5bj1lSoNCleZrgMbbQwVeZJ_o8WXhU9WC-8Ao_u4cdbDyqMF5yC1PSSnMDAhgcjA0CETqWCHLdPDTQ59EuSyUiB_YRiS1Q0wNfNW3J3rG0qSzWYuiRsIfUORUlamdKktBKaUa9rwnTySBrbqGsozidLSSpVPPosHcNhMH4e2pKEeFuKYKqA2cqwVrAnZJ2oLQSyUh0PW2mUIqPg0hQIxkdRGBES5JmyZQ6tzJYQrByDy2MEZui7eBFge2Ap3CwF_JU0PTSFt1lP4S4bMYMj3H3ouO3gBdB05jkOPHp0E8aA3NvSZrlimE2hOgyYbTBoOuuN3IfzfGyfnW8YptG23gXCLFPirIRxoCDs-xT6WILzGPi3LXoHgYAWCiYYE5IgzgG2D_FxLQ4eQ40PhSaYKQw_IwgoISwGjFQCGdTIc06_gSg6v50OnVGh1iEqGQX2pMtChGrJf5LINFT0O8sRrt33I5gt-UwjCbXMjmTw0EuWW1AiKTKPJqQq5zaO4EUcCAj0PYOyjEZbV0vM4rGo9OGBkRKnRwyOQrukBuvywXboDF7ZDaSYO5ogJSOPigdFrcX0iyoCCoTQAPYu0KM7PsCX7_gB4KDVQbVUhXJk-IdWGm9qF6tnVZctXs502VINYOVG0DNWzq8vduveCtg1byrYBU9AG6lLEyLWWQCo50rcKo12pk5VSFxHqNKEiyeaYSE3j4w9xRAEOVDENHjqkPUlVgsuzjgUeEA00XK09Q7pUD9rB16oIDowL8LC5dflNkFKDY09XZgVazdrUpggXNXDJt4eHH3CgAMD1aJrQBcposArIEHl4eWTbtfbF9WN1hCjWvlizb6jAZA0dUGDABqeHsWfVa9Heatz4Fbid1cBx_4GZdtebadsMHT9cMtM6Bryo4oatyHNjpkO6-e810lrEooYbrgo7N0ZaB51ho4EBSezN1jbaIQY5tJhyD8kTIxcVhM5pIQieFigdywrB5iX7TUqjEX6Zb7CHP7RN19W6D2FDGy9j6Og7QuCRzLfrEv2TGkQuGU1Hgv8RrxsqjjpSXHvomx6bZjwoRT7MUPvvQ9sG31DkwAPg3IgR1BNHSvuTsC6KKActmBopvqTI1QctJO3lkDepHOh28EJW5S7ZYmXDvtPe2JB70GdKEeslvaptOR8HztLXjVrXUeQV58AkwnMpBuKZWEBlv70AJkjyXEpT8I5VRyufU2PYqW0B9oumXf29bXdbtn1VdMv2GuDL1cBf4bQ0xr0N_HWxrSXRkzWiF4HvdYFPiHRxRUOdbxkq-JABXY3FIXOAE6YckJSVDUIACsBVWgUHFPwMsV48HgazhHVXCFcA9votOOipHHJcHDNwNOwdMpquDYRbjoa9cgi4HhDOvEJ5cEVBUil64Tra6IdEZn2GuKxwT4_Bo8NjjAD3xFOVSyi37Qr7Aab3QvZ-ggr8tFICZMV0HTob0GeHEG3ZGv3YgKQXDvbhVzRW4VQ8lyBN8Tok11xHJxeAae7rSWZHlsOQrkx9EC5BuiYAqxC9wADcNqAtKxqP5TKgawbgrlDkVlDjGVFOIGmF8bcWrH-D4ibkvwDhWtqy0bdWWf1WXFZbfQqrK9eojouclRCuj-auNo1SuCtLn7NDaQnPtJ0qQ4C4WIBbQs7Arnwt0lo2mlxmr7Y2zWhi5wjxW4YyZSfprShsXjlk7_WMiiwLXDIyO4FGrCXJwanSmCCpeBgKG5JMCmwGu06OMR9BZpFDxyHITYVfSeBBuoL35NB7lRSwU6bt6DabUpbGov33_oH9975p_0O_gc2Cv7HK_gcd-w_Dqyi48PcEoCt7FQFY4eNw7ge3JrWPE8LJccm2M7pc06a0MFnxkFWc51NYDHpL23BFSZuQ4jLsgCAoAu7pB9BPsmKGFg7ephgMxwVgE2UVmJFaY8IgU3yczS37TSpkVyjkAItbWXVFzwrLoXSSBoyPFJHWLLbmgpQ_BEeR2iGCa45G6Etl6xU5xFJDhOOHpPW0T4MnpdDm6QW5Djvc0EmBVpaujyBGQLoaYWKldZqDoJKnDMBbG29SqPTmhgge-9qi266BsZrmsjHnOJPt6_fNtpwiTUhxLED4H9hy79u2PPBa7o-zGsTOMojZli-B-BvG3FkNYufbIK4xrANNQWiQdz2UGtbETInj6WA9LCbCtiHIJeNcSg5HuYEx9CteCgzalAuwKvsc1LiUZsVK2SWCdZd2o-wCilXa0uAtawjboY4QAK1MNezKu7UdhmuoMewQjQNfVZJz_XBeQprNYsiyUnYoQhSSLYb51p55CBhDKBKwnoax4-rMiAorN9zG_KjqMCjQ5Wkg245BkQY8Mt_XzrmPaK4VEkL9ygyHLYS6tWleB9CD_7Qss-xY5rvbYGxZy_A8-M9u3XlBw1oq_CfgdK1lZNKi_w-BSUEgr9GtDuy0ZzJ_ZFrlm0gwQBkiEKiBicsJHPJ5HM0dSUMhCRZoYMA20OIVKVdWPEpSpMhit0Oxp6yIx0KfsaAbHfP0KYEric3VfjfXCABsUmfgoawcAnHIXoetNKMMaCr4TbDeobbInAqFSVG6PGXoOHDkqEaI1CkrRMcnFUumpuaIND6kLACcOq_Su2GlY7WH5vpQ4j5nAR2N1dAxKFpFodp_glX_L9mCaieK5E2csbPEIf2_5G7VdQGn0mpwatVei2zH660m1C7rLI5iZucZMGo1VtcVkCzJnqyRvYBVS1UeEesvi6PVksCqW2yHosukRUPNPCkMSWrU0Y4U-JdDNp9BrziQyOlTp3oJmrmRatT-luSokSQdyBOQw49GghTH_xVF_pG7J-ywa2ZTXJQiScAJ6zUuZeG5bZ2SHRJLRUbBAIV0qneIVWOwo9i5d4lJ2sQgHFdP7ZL2lgQfJ9B62tVvkZpk0IWP-m8tsf-XWmuHpbJVA6FaJcHGNRBylyG0GkHfsMMLsidrZC9CqHaq-ZlapqN9alnTS-lqSmjrTuSWWD4FeZrbpSzusIoTcjkFmyJZuQnICVKZiNMKs3ChWkA-NTnhbOttShhBXSDMpNizoY4W8zkd4iTX0ycKgBCio6mtWwXNgSIOMDEyoCgl4aiOZFEtEnSwU3kgkstEqBypgRKm8dpYCnSrE64BU_DX0eZZuwCpYzgngbz1lgwnjdmtey_SOtmqimX94OvinsU6SF2NqKtA2LV1AxANApO1pgCyK3OyWuZiSpnKI2y3qgKgQjGbCynIItrALdVuse6HugkoDiIZMHQrHHSBYrCrGhFEFSicyOUfXAnk0Q1o2ya58NUnrFA5E5e8uVS9xkERymdIKjpAZVFI9jLQhQVUbaQ4Rufp2gLFJUg26TDyl1QAg4YipID4GmlF29KKDbEfGMCQqyMD0pXEuCQnMm2qHsKyKmNnh9Cb2IskK0ZK0eGYO8MRPSAQwRxW0azsXK52sqhWi3CrazXdKlWBkAtcIpsaOd7iUGSnA85_4HUE3_A64DqHi14HIakBp-U1QKpLlJoAYguff-90VKInq0WvYnbowqWpdKQUKtG1YghNUHKCEUST-9qYuoRQy4V7SgCle_FMKpP2yIOm8kTKEEsquEMRA1fxWr4u0IVe4kJeCyVjqMSjuDJXxbAWJFe3Kii3CQwhqUal09rQs9To2OQjcNW4hyvnZHINOaCfGhV7qzx1qGWCHkIJurp-j3I82IqjnV2kf7xKMTs6J6hsnVGCPXCAYH4vjqMrAuGYULRTebrkmLIBni7MYr3uUvjd00lKRbkdJLMCAx42JSSRRvSAb1Bo7Qkh9VNlhuBP0zLhm-sYuU9FSzdf8fWENJrh6w6jp6h4jsRtlE5EPxD0BZ1Bz8AXI057W7akL9mg4-aPotV3S_wcp-OHy6ckFUUye5xGZZKlovgYl-MH0adv4IiD-NO_k1L8Ig1RSTav0-tUCHGWTp_F00NUivIhFucjocQknmUijeNJYYg0Kx-S9F7cZbnI42g6fIjyyVOUx4K-ACTQHE2SrNgiaUIsTIgmCMZSXxbiNo-SVPfkb-9Ia3hw9lrwz100nYpJXMZjbMIQRRnPC0M8xBG-XiT6J-dXQ89yLRGNx_E0zrNZXMa52BD3z3k20HKbb_CI6meajSMtMbqLxZcsjUV_b_rlIU5mcf6yEE9ROonzJL2vhCjxWUjrI32zpmAhRYmrSVI6C-zpZO9X25KWEnP6as-GoO_iFHFaZLnop1mJzvXtvCzEOCqjaVbPcTCSwc_KEq2fovrGTZxH5WMe657zx-JBf1mm6omvz_QfsulEKFEMxKa47h2JaCbO_n3dE_15HheFmDxiS7RWOtlx9piWk-wprVbAX68R_PWa1hXUHQ3MYzTHI6JplM80dA4_xfmzkJYoRFKKeZ6kZSFwtLm-r-qgNFyj-Vz0CQx59lTEubjNk8k9d4eIQYWh01NlvLrNsnLXeFXEf-wadMBGMc-UgRO6jGdzg7ExjUpjmqXGQzaLD5KiNIoyKh-LbZLEv28JS2QfDSFF9lgWySRuQGAIxRveEGkm8riYZ2kRG8IWzbeTDOGIafZEl2tcp63LckV0m2b5LJpiaIkd80KFJx6S-4el29wWG9ISO2KeFQm90rs8m4lJHE1EHo8_ZmmS3ps0xeVDLIo4_xTnonzM0wLHWMQiSctM3EWzZPosommcl4XoR_O5IUYnI3EflfFT9DwwxVlKx473yvqEEPA4nWq1QFP0TXOzoIv5QF_4G4hoWmSA76QgeRg4jqZTTJ5nj_cPfJdHJ4FlHVfqYxTnSQTAzGYRBvbx5S3gnvryh7MsTcosH2yJt2cnh2JHlA9J0RxCUgjcniF-Pzs9FK9mcZnHxa4hRpd7l1ej6_THzev0X0k6nj5OYvHqXZLH5sNuu-kySZ_fnI_Op4_Fwicn51dQFx-myf1DufDZWRqvkHUQTadRcdncGX1-nW5uiuHCj5CmGB1eXh6dvhktfcg_1-m_JvFdksbi4nDv4Oj0zYfR4f7Z6cFI4NnQz-Zm58nE9KZORRGPMzrP-hK3hGcNGoEHh6_3ro4vP1zsHRxdjT6cCGVZlUDge0hKDrr5sRBRnj2mEzrmbfEQTT_FEyxgPhND4UFrHI0uG9Gjy8PzD_9uAR1U-Y5Fv4uT9DbO70k1D6dxel8-iHGWQjmWjYjXh78cXnwY_fvo9MM-ibB9sxLxlCdFyW-DX74aOmJf3MZ4ZeMMSm_1eStTnB-djpaM2kAsn_f50emH0cEe63LJE7PBGR3sLXTbP-ZuqtNt_7jb7eery8uzUyEcfchaHZeZeHN6IPoJvt-YRlOogOnwcT7ojj47PXx3dHEopMujK91_8J_FWX7__fBCCKX7dTX0RtP5zfnow8WvfD_S487a8l3-Ku6zuBAPcR6LPj9CNegOvayG-jwU1grfk5x0l3N-dvnh7YUQtsPd5vWXWMVTMo_z5d5nSghbL77-bmrV-Tp9q-mDVg3384J_66vBdgO4zU1xtXdxqUSWijfnR2fS25S-6Ldt6RTHAkYkxg_x-KOYYMfYxcc0eyLtA14lmt23tASm3b5OtXYQs_ljH6pgsH2daq2AN4l_91t3h4-X1AOp9xGZ_P4LPQgdVyPYNkmrHa5RFwzh8UOUC1i_o8n74Gb7OqXnJah57_j06uT9jdgR1z1LKttxPT8I937ePzh8_ebt0f_79_HJ6dn5fy5Gl1e_vPv1t9-ve9vX6WOSlrb6UIoi_uM0EzvCogUmaSmEeMjRYAgYV_3R3TQDHYxn833dcptlUyEeouJo9ih2YDJh5R74JKqGzkwwzpdZGU21dPw9StJxfKEVXbUKngya6TgquTP9kaW6Cy-TFdmJ2FlSfPWCo3T8kOW1FP2nliNoCw9RsUfNrTXz4PkkP-Vx80l-WP8GStE5lbgo6xnwO4s3YM0O8_yk2QBGnuihdHXoMsrHYke8PH3ZwnrnB-pH7OCFGuJc7CxwA0NgjSkU-3Nc1mfHJ3oQ33duS5Od39G72S2fZvw5KffB8fRGoLvqv-la4vRxJl5H0-mojMpY_Clefzg6OD40xOsPry8OD1_vHR_j96OT8739S_w2ujzipv2zq9PLg7N3p-Lr9nXaiCCetaPlACtpkdyn8URMM1DFaDq9rLCS0Ji8e_L3F_Hdr9wDv_7W_Pq72BGyBel5nOJADj_FekOrD7rAx1k6rulKGn8uK0NsoCUV42kckVLsrnYaFeUe-NdJ8d7Ba_zTMoT-39elvU2zpzNF4Oc130aTt3n991L3kh-ZZYhyFI_1b61nY4jbMj3InjTyYBqu0jKZamGjkoj6eDYhLUEagBFRZMWIj4TRsAaAOIrxY56jK_sR0RSn8izyKCniiYhS0ON1Os4xxdvD4_PDi3WkCDqOr3SCN9Ln36eRNIT-NWt-jVTTqgbiT15i_MdjksfjMkrvH6dRbggyQa-Ea4mPM_BSHvJZ7Ij-NFNiCJkD8aMYZ0UfqiRKi35_GkmxgSngPqkBPpdS2ohp3G03Up5JSkRSIsm9LNepe-UxKLoo_sjL_mfxo_gsNsSz-FE8ww58xTHR8SfFKVjo0eiyPxB_YmByJ_o_3M8Ls0xmsZkUv0TTZNIfDCqJ1ZsV4P3iAcvo190fsse8j8V4FvzfqnmWpI9l3B-IDWHbFjbmWQPxP0I57bU-iN0d8J2__hIP4pXwOgslx2JvOs2e4glojUgM0UXofTQ_KfgyOsiBqqHRIrsTcTR-EB-TdCLmcY4hmL8rB5Z6R8yS6TQp-oPt6kzaryu5ET_sCEu8eEG9h2Lhw1fVYpbObKEj9OZT-wzwnyqp9v0pSyb0kPrdBc5ol-0XVi1WbIhZsS0myX1SRtN3eVIyV2D-Zoi3R2_eDrbF13WvxDUrl2DtM9HLKqOPldGsgZOW2reFM9nWdj91_9wS_bYZ-ElIsSUsPuklLVkdf2WndsTL85eDaqKNHSG5D1Mqk_z9_nUPzvp1b7DdbWf-stj60ni52LSxQaxkZc-l2R7y75AIJvOd4jSB-UmTnS2BR22I1cMXZllkNGunbJ3pD2T89S0uLIaZhSG875icmce6viuEV_yK3hJevaZY9PdPUJLp_WCWpP2auhjCtfBjWncDHMwx8XMymxSWyKP0Pt4S1tC1KqX7VcTwDhbwYRA6ls5-5ZECaQut07T_cltvah2LbN4wWShSWnANDNFQ5x9FGX8utdLSPnL5DH87Lbc4rAUNYVAARES1Q55mTyteC6Svegzv944PLy5vxNKDmKZ9mp8GkaYh32VnR5AWrv6wxU_CtixLbInA0g-1owC4pdl-S3mu1TWeKU7OLo_OTrcWAqoGk7JG1zzOJ1EZv-1qm81N8bYK6CFeBX6AeGsrHPscPQ3MViC6dsZ0RBqBiCdxpPZFHt8nBWK2iOAWhaEnKDISS673y0K8Pdl3g8A-RlxpHhUFYkSPoB4ZotXZYnhrKZRFQbQOLx7O5o_mfVzupffT-Hd9jk8PyTQW_VbHV8IatAdu7Ajbs9Z03qUPO_2HVf_GnOLI3yIaWNOuZS45KuM5M1XtypxE4C7SENFJktb0lu4oS9G7upzG0drY2F5-IBsbLSJzTMBNixJB-L6O8vyIQH6_TzMOaTqQClR33xkCiYu7Af2b_grvKi3QiQMJjgNVyq7xsl68EC3N9waajz2tjR1xvEDHmlMcDLbZC9O9iiRd34s8NHQkYyvqo9tuH12jIGYZYo6XyfhjdYIABuNeo0JfAaRUoBmPf-0PDBE9d9p-o7Yvnbbfu0LEDvPCCMQwAjOMQA2jZ_z2Bb994f7fRYwisUv7G1S7jFofvdKXp7fdfPRDjcAXLwREIOl212VUBMBdqJ5BG7CaI7GcrphXQpJp-HMFwNF7QfYrxCfJ9DR438Fjq-C83X4IoGrMnXhq9h0r57G2n-wSbuzAbLt34kfRJxBT82Bbu4mdj5_1x7_pj3_vfvxFf_x7ZUSro7VMl_ZaO7GVE7xde6685gVGfJfH7PmyOLKP1U3a-vwax5ic6bUSoSanyXxLIAUnktk8GiNmVz5kj2V3oq_NRM3JVSuuT69ah1rc2-p1LOyA75e77AppATmLLv6albD8zjoWpLmQ1loRBRe2u5GBZlUrJ6EhnTnuotuiH4mhBu4uh7UXV73aJ55lnyj7dR8l6RZZtmjxWv-sckPat82wSH74Gqf89jUq-fkz2MQmbuJHVhXcuRnE_ZtxDNt66Abga8m7CrG81z6mB2x9y2899dYB7hK_G-BFrvgM92kNmj2J5pTq-E4XIE3PBdpz3XsP2N3ovG482dJRBcoEchAdKE5SYVMq8Y5ymM1-NPLWX3W9onrBa90yAtqmIHz9j1DiJ3LUxJY4PnvXBKAR3Y_jOYVRqkzoOqza-qQWYcRMVBniuofti2E7w2iK160kXjwxiS_yDskadHnYt8idb4pfji73jkeiT7nqwVIXbfk-4USKyvKtiv1Ue6953JZOf6_PfPelGt4mpdg72Kec8gOyyDtiFs37UYpcN3hIv8kkDChG5lihi38aQnqa5Orw85qBZ6o9MMBAZsdrjyUwxfnZ6AisF4n5vdeHnF5cPJUqC9lmBETb7vK4gElDZKUqH2hiNHhSnU-iewRdXhEcaotJMmpQtuPTnbHTqIT9awesu58TBjrB69owizpyvV1Hrrc7kesmZF0vYLsJXdeTbrdC2O52K1j95mXLFtZxeh2TqUP1ZMtrddGE83ny7VZMn6euX_eiA4UU8Y0o4hKZteW4gpb8XW7ylN3ZylNerUbqU139KBCQPx-JaVaUW8RQxF0CGkdMW3xu01_xufIEtFVYOnexwbe1uRBBFCvug_sewjTUQckFxlzLHQyq3bXukC0DERsNh_atnvOtfl0R9Dl9CaPw7auu4m0kpJ3u4JBufUv1-VfRDd5omyMDzp3Y6E91smdTKOx6q2poKG0rqlXDrp3UaJa0K3LxU-uzDY6BtTDdfAaHroXibgal9eSE1u7SWFz5de_48PUl1znsXYrTozdvL8VQzKJncRs3ZTTmdU9soXN8x3VXTVnSys6rwFvtup27abYN2x_g7mn3TZ8V228-3EWMD-9gVe5ohV2HRr0Rt9H4o0hSqqzp7KVj1NZq6tAUx2f7e8ekpC9_E5dvLw5Hb8-OD6rAqNbUHLBp6-m_9ZlIkVelOTvL7o4H23113Hg4MEIvXrAxeiVCOgvCW5PCGXTTOZqj04108zxNOLtpbnyupm1XSMXrIMeqHXyHnQss_hBPjkDngFIcn70TZ7_-9ubwlGyyErMkrXFCao2c72rvL15QC01F4b9cvBKOO6j316SkBt30VHt_S3krnqrVXO-v1faN_clV-3Oxv72fT88uTvaOxcXhCAU24vzqeHS4bq86jPvihY7j7u50C1AW51WGUNJbnNjDxEQHMUxcHp6cH17sXV5dHIqhLjLA_Hco0dHzrwW1tEyhC0Y2xOjw4mjvWOyfnZzsnWpY1zkH8N8l8jHh7J6msTUVYokDqODjs3f1_qn3ixfiB50XHLQShEsxhB-q3nVnrUi6r-khnk7a6Y5h1X-7nX3cXsoptqgCJMDLIOOBP3QM4MUL8S3uLhaZ9Foyz5x9nbsxjtJxPJ3C33hCEjdHELHtWXztGMCFY6HzrDb34sWKg4DnrKm_Tn6NY0p1kXcD0_cEpPBxJiWVucXTCc_dHFvLrKz3av7LI_mqy2_ORiKP59NoHBcrikB5Usa-Deyjvwbt-cXhaHR4AK8FdcBY-bx-c1_bATU69xFF7isIL1I6LuS7oZqWFZRudarouifeXqwigPmKZMJ1j2uNlruvSgZd90hPrOhN6sMQcvUUzPlWzFHHYFfMNM9WDWG6tXoaGPEVQ5DVGNQGfsVMM2Rdl8dp7rQ81zRdSA5e98TZ1eXo6OBQ0xNt1Vu6jq5cF3u2tZYOjmvx0acomUa30xjJbP2sqQYG1FP3QX6l3w6zcYz4-jp9ifdW_ZW_rGzUeDYxmWizo6UGVOOwsSPG2whrl0n6GNdxKvQu82QGx4l-z67m8zjfj4q4OyvKJFAnAcp23VuIWFOu7nu8me9lTI13g-K8hiC1AmtYbYEwTPEuKR_61z3yW697bKzTUswQxkenx9uCaj367sAss6OUvEiImMECsuKdiVc7OtLTlFDNtrvPduUi-Fh0EW5vsDCiPuWmyOTbNE9ytezVudgUx2dn54s9KpYXl491cmOepCfZJG7ZPkMcnZ5fXX44vzo-vjrXiexOL9aDZ1eX51eXHczfxvdJ2pfSVVVijcp_uVmXixpVQSh3yKN0ks1GcTzpz5JxnkHD_a9YE9kQr16JAJ-vjl9olwffDKCaCjafCVVfiGRjY1CV_FGtAtf58fx92xvcVHwWPbybukyrVZSHHITeIzLY5Kd1opmbm5y229iknO0EiUD6HgVaAnHfolNHs8cBCRxH0_HZ3V0Rl9WlN_WOerbBdrutiMt3UVK-zvL9LP0U50WSpX16Djy8qRlsDbqPy4P4UzKOyQ3pU2x2kd0N2gPy-I_HuChbdZjV8uqCUr260LMsQzOwD8GpNHThrKGrYKt8VnSHpCSM5NHJFcrek9u8-spIhtAdogC3z2VciDlU3eOcj39BCetvOhTJ7O-s3SrNj6lXWDy-j5UjQFJXJpurU2vyze2IGT21aZbNv9uV0gq-Od6Ojke4Kk6RxG71YA3PwzsmQ6-pYb7U0I5Pbnex2PgVVBuH2iXiXbpSjnyUdmKvk4fZRLhXvP2ie3RSSj90iBbRv7rWR8-52zQt1gJZf0_EmhSWXj8q-sjNrpjjf_WzuSmkePuFla-uDmyC753XspCOKJdeHLrt__x8lE7iz32rmz5ACmAIwNRVwOW6itW1Cx1K5SP9yV-HopRJWjxRRKOa6rtedJ0A6IZq9WftqEA3oqUPvCqV2N0R3eKuweJXMn6kW7k6JmQ1FRaErm4NhjZ0Pfo_HrrvbaWP06nRu0XYnP7TH4Fhu_SfSemlWUn_10M3Ru9TlOvf8vgP_Vs0n_e2evgPqZtu7-v_Bw)** (view-only, no login; the link holds the whole project). Build steps: [docs/00-BENCHTWIN-BUILD-GUIDE.md](docs/00-BENCHTWIN-BUILD-GUIDE.md) (§5 wiring, §6.1 sending BenchTwin data to the app).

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
