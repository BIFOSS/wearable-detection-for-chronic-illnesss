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

Run the band in the simulator: **[open the Swasya band live in BenchTwin](https://benchtwin.com/#view=ztX0LVxvH0u1f6fCteyzFI3neD3DIIoBtvvA6SMSOg6_XIA2gZb2ikYxx4v9-a1f1PDUixGtdzlkg9XRXv3ZV7arucf7amseLZbq1_cdfW6vRcGt7a2VtGVvLh3lCn5N07tj09cvWtmlsfeXfi9mS_84Xszm1-2trPrtPFmiYXlPVwWw4mt5ubS8Xq-SbsTWOr5MxPTzsnZOkb0bei130knZuHzphIP10POmp4zT1tRyNpYR6sEriX_9OAtTRyWW5C6foYtKZJjN_Uu3C8tZ7KMk8PTzr-Cfq9XmvLNQthM6pLQt8dMjzGf1xzJLg89U4TdSn6ey6LNjbLHij2NArie3Nz-w1qX55mYepFV7bZmcyG67GSaWLpqGXZX8aTdUymczLsoNC9vVyWoaJ2zTiSTxYzACF6ZLwUhZ-1lPXq-VyNi1LD0sjH0068WA5-px0rldfv1Lryj56j4_9F2ny7YOxdT9aJIL1mDH492_7-yTrmmH_t_ObwwAezwDn_0k8J3KwKzfj5Asm8Clvs5vXTkiQ1XWNLRLrdk3XjtAxddExu5ZlmN0oMuij6VDvY-rnDyp2pZhKXSrlyl7YDSPD6oZGx3a6KEbdjhV0g9CwzK5jdCzqBlKGG6QPG6XPqfAP06D_fTC4lU-9ONLKoyKrawaG17UdauBYVOB0zcgIu34IMfTd67rUhEZG4-h6KAnR3nK7nmPYXdeFEBtSLK8bOobT9SCGvkSOYfld2zfcrs-1om5o6SKvGwRURHOljlA3MnxaARQFEExFnk3DMG0MiUYcoEcaQ9S1HBR5PBMXa2NDuCMLaPNvqo92Lv21qAWGbvMioYjWLex6qBQFHz58A-I0GF6fHhRgkC85GGzfsZ1wHQxUbTevXQWDZdpeAQYzKrYrKoHBzrbLyrHg8DqtYYF2yRUs1KFQlz1skr2GBCdHgoXVoqoekIBGoY-d6AbYAs_HNqPARQH17Xu0pTb2LyCQYWMcm7bPAZ5otbHFpkMtQ0-wwSUBo8jzBRshNaPGNjdGUci75HejkB-gpU07ZHNTGinJRZGLQVIRdWjbBBQBTMTgox5sGj96cExdRrDk5yhzWJyL1aLnDEnH55HYeELPeU6EJOqQUeNQd6EUeQGjhkpCp4qa3sFegZoD2yqjxkrCMGkwIdRmN69dRg2N0SdUFybEaTYhfq7kTgYbl8ddh03Q9e1NBsRpNiBV2WuwCQsDwloNVPJCm3rtgZgQpSZtCRX4DDWqB1A7jBFsPKGctpJWXkDisNJHFoHN5yICEUEmIIPiWmI9IkCDzAKBzxHjEQQoCiwMwBMs-IwsH0YtDMR4eBaKXI8w6kdiPBxuaBmBWCsn4tHRcxgHhy2Fw9j2YXEwT1egwgpCQ0FvnglYEKLEDgWo5rmspTbDmbrGVDwf9XI7pIscb5Md6u0flxFllxHlOrHpBg2I2j_ezWvXnJJvlexQ5h-egCiP9ixYQ1TJDq1Dyv0eSNl1RLnYUPZvNtbZBZyAJpvRxAtrwlvatlicEGjyURJAXekLuRhYGY_Q5GDLtbEJsHu0sWzeaEgAGCyKo90R6TtNLYR5cbsuu6OQ_VgI-NDEGSy2LqIxw8uJHYFtCaEdvpgW1wSYSXzoE8octp_swQBFdm0YKiktUOXjAekvO1yyuxG7SVghT8CCyXmADPwdVsFkL-kybE3xnD7bYTFmgB7k-2Q93QJ6lhR5G1yg8x18yHmUD9leuG7MTN6AHHklM-RXfSDREONpXKgqedgseZMpM2UvCD1wbKGNBgEvPG0mlXVsMQEhqBDvccfRRsqGkw3hejqE2Eg7N4ycsNXxBVZkupjMEGo6oUCB9Mm2hGZ1yJpAuq1BQAjF_MQumYRCwAdlGrfkgsi7klGlgYGFBYI_ATaJA3WypMyEPwi4yHWqG_3vuY6zmevQZlW4TkY86jbGafBaNJGottGbiU5d8LBR8No-B2sGxsVGw8AwaSHFMdg0WMIS2YuE4p9CpidkayJSIxeUN2B35KJD2lhiCV1fGIwPekq2KzMdttj4CP7RYfvCDi7AL1-Mlx2hWx9gCEQ9yV9ZYNEm9t0NNJnxeCODtW3svyt28eJdxVPcuAPbHK7vYv_dbl65pq1Wk6OQQKEevOj4oUw9KpvoAYuPOwktYdgseG0To1xZA1FW3kMHDVgXXaicj9XuWKK-Idy86BgZRV8HKrCqRA86rjgXEMcIIyV_Q6NmqwmFDdjURlBipiiksdr8BtBipjpEN0BtMGKoMUdHDqwxusA4TGlLKuvbgoQODSELWGjnA1BqqDarLEUngcPQYNXmSbjMkwrVliLf26DZ7neYcPdREx44GR-t6p-dgQKb4-VbamtQkBvzXPhoWnyOJP_Biq8LHzYLrwCjqtxY604W0YJzsNnucFBIqw91xxbR1kfsKF306GMnOwEL8sQocLxAGwqvG6Jr4a3YO8IFxSXw2cIlsQMUathslMkbeFwWAVOk7Q5iJ5-lga0SHfG7TGl5pAQfxCw-wOEIfeyQ-qOpj4EQQkMu48Dahjdh_8RlEYgFlXm5dekAKgF3YYOYWFzGBISGAl_m8uiI1pFwGrGPMg5wOp4HnQDLA1uRahHgT5P1URTxZH0b32h6zGA49u_4ngR4IWwdB44dn5XOAvFgHesEQlfIm4Wa06DIAZNGgO4GVQj_e-fkPuacIsfxCgiXSEHQDOFQQ5jWDrmPNQhv8E_rsofNsusIZhoSciAuAHYMjnNNDR1GTgCDZwlVIJtEyMIIGEuhoBUAhneixkEGVw54aWfJpmRodZlKUpydbaoV6lQN-y8O2To2KwdH4nnY3hH3hbgpAuF2pJBdHgqZcltcCIrMrTmoiqTM57yRZAJC3Q9gHKAQntXU_bhian0EYOxEudCHElAPPqAriu3xHnjwHbZm4mCO6IAtLhSMtcULmCgDCoatAUgUGlYU62c4lsT-AHhkaaA6doZwWlVGqoMwtQrVs8t-KVZz3DJUw8R243gdqtRmN69ds7ZRydgWYArLQF3LGHnmGkgtyfQ1YbQqddgotY5Qt0gVWeKOmdQUMX4HSxRiQW2hwWRjfc7EkakElxcbCzwgG0htxXpGvKk-rEOgTRECGA_gEXfriU6wUUNgz1tmhtrMOlxmMy5y4HJsjwg_lEQBgOtzNySYFokbU2AXsN0izWPfrq0vth-jY0SJ9cWYyTiGXbHQIScGHHB6OHsxvSbPLcdNkIHbbQaO9x1u2tvspgnYbhCtuWmdA66buE4p81y46Yh3_qlOWosYbhC9wUnrpDN8NDBgMXtztI92mUFSAVPuDkdiHKKC0LklBCHSAqUTWRHYvCVxk63RiLgsMCTCJ_Ppedr2IW3oQDNIuuwREo_svj2P6Z-lQeSx0yTLRraWeV3Hlqwj57VpIL64ZiiUzTFMR8fvHccB37A5gAfApRAtuCaWlOdnwbvYTDl4wFzI-SWbQ33QQrZeLkeTNMbAYl4optxjX0zTIf_OcxNH7sOe0QTAetmual8uy4G1DHShtnWcecU6CIkgdx5xRgIDyPw3OfSAFQ992ZqCV7w6SmWdCsfOZTXY1127_c--3Sv59qbsFrnCHPhWM_AbgpbCuZeBvym3tSZ6uEF0Hfh-FfiMSA9b1NHnLYRZD2E_tsaUlDnACVcOSFqZD0ICCsC1tQkOOfkZYbxQHgGzBe9uI10B2GtdcFHTdjlwIaVyNexddpq0gR1fwmLAnqTZfEBDCBdeQV9NRrPP2QvP1U4_YjIbCMStDPesDD4vnmAEuGeeanuMcsfJsB-ie7KzHP2EGfh5pAzIjOm6vDagzy4j2nQ0-jEBizUc7CPIaKyNVfE9hjTn63C45rn6cAGYlrq-JezIdAXSmasPozVI5wSgCdE1BuCVAW2a8WBgrQM6ZwBegyE3wxzPyHICSQ3O36x5_wLFRcq_BuFc2rBZWh27pbys9vqcVrc9I1suDlYihD6auzrcysZemXqdXT6WIOPpZicEyIuF2CWcGThZrMVWy0GRJ-zV0a4ZRRIcIX8rUObTSdYVG5OnIvh73aPNngUhGbudUCOWXAcCnOwYEyQVimFjQpaQAkfArg_HhI_gZFFSxxHITYZfi8GD4wqZk8v6anHCjubh6jKHjyyNuv_3v8P_-4_6_ygoYFOLN5r8f1jx_3C8NicX_pkAVGUPN8iuYUnOfrBrlo5xIgQ5Hvt2QRd5MD4WZi8eiYnzA06LwW5pH27zoU3EeRkJQJAUAfekAXeQnNXM0MTCO5yDkbwAfKKVJWYsbTHhkDk_Lu5W4iY7klAokgSLl3l1m9UKw-HjJA2YAEdE2rI4mgvy-SE4iqUDIoTmKIS9JBDKiFxmqRHS8R22ejqmgUrZKPP1gDxXAm7YpFAbSwppIpTBViNNbGub5iKpRAYA8NbOmw0q61wHyeNAe3SiGGiraa44c8kzOYHWb_HlnGnCEUcNwt_hy_3HfXnol8IftxnE7jqIxZevgfgRZ-42g9h9HMQ5hnWiibaYo-uOpWHNzJQ5nk7Ww2MibRuBXArOLUvSUeT1O0HGS4FBh88CzMw_hzkurW7GSiUkgncnsObGLuRcpWMZMmUNYSfSGQKgVaiGk0W3jitwjTSGXaZx4Ku2JWf9CF4i7s0UyIpRdjlDFLEvhvvWkXkEGEMoDmB9DWPX0ycjNBgdhjvoH7c6DE50-RrI1JIzDVCyINDBeYBsLlljIDTI3HBUQqiXu-ZNAD34b8kzWxXPfHMdDkxzHZ4H_93NK9csrGlH3wNO8s9ryORB_38EJieB_MK2uvDTflf4o9AqMh8Gn3MgUvc0MLE5hDvEPK7mjmyhcAgWamDAN_DgbTauYngINiajhcMOWyJlm3ks7JkIynKeAR_gWszm8rhb7ggAbJY-gYexchnEkUQdjq0ZZchdIW6C9460R5ajULgUW19P6bguAjm-I8TmVAyiG7CJZVeTc0RuH_EpAII6P7O7UWZjdYRGcA2QrOBTQFdjlSImzlZxqvZ7sBr8bZWgWski-UN34K5xSGqwm1Wt4dQyC5yaedRilfP1ZpFqt_JTHFuYnW_AqeVY3XSBZE32cIPsGlZNO4uIxH6Zkq22GKy6xHE5u8xWNNLMk9OQbEZdHUiBf7ns8wX0tiQS5fjUzTRBMzc2jTresiRrZLENlA444EchQ0ry_zZn_nF2z9iR0MzhvChnkoATsWtylUX6dvSRbIdZKk4UDFBIN9NDjBqNiRva2mXwZRgwCNfTXXtsvS2GjxtqO-1pXeQi4jkV-Nj_1hNTk41-2LJJuXMI5SYJPq6AkLcOoWYEPeKHa7KHG2TXIZQH1aKmZIR0TG3l9NLyNCV0dCUOSygg6MgZmt5dPsXtZHlCuU4hrsjKwgScCfI1EbeUZpGLaiHH1ByEi693-MAI5gJpJltnOFFmCp_TKU4OPQOmAEghutnhUpY0B4okwSTIgKG0GEdewRgkn8VA8nWO1I_0daQCSujGL2Mp1KVutAFM4d9HL87KF5AqjnMYWtf-muPkNrt57Tqts0q3YsU-BPpyT_0epL6NqG-BSGhL8buvwWRuuABZlTlsllk_UubrEY6X3QLgi2KOXKRgj-gAt3x3S2w_zE3IeRBLAMO7IkkXGAYnuyOCrAKnE-X6h9wE8nkHtG-z5OJrwFjh60xy5c3j22uSFOHzDIsvHeBmUcT-MtQXC_i2kS05Ol_fLbDlCpLDNozjJXJvllxCCpmvsVV0TG3YkPuBA4zkdmTItpIZlyUHmQ7fHsKwMmdHrNCXuVjsxdgoupJzFziiBgQimSMmWoydJ7edTL6rxbjVdzW97KgCKReERA4XSr7F5cxOBZzfEXWEj0QdCJ2jetTBSCrAafoFkPIrSkUCsYTPfw46MtHDZtFNzA5V5GoqLymnSvRdMaQm-HBCEMSdB9qZeoxQAmLEHTiyL36Xr0n7HEHz9UQ-Ibb4wh0uMcgtXjPQF3Rhl-Qir4krY7iJx3lluRUjVpBD3exCucNgiNg02vpYG3aWC12HYwS5Ne5jy-UwOYcc0M-FtkSr0nWkZYIewgh6-v4en_FgKq4OdnH842eG2dVngjQKOVGCP3CBYNEX19U3AhGYcLbT9vWVYz4N8PXFLLHrHqfffX1IafPZDg6zSKavDyRxjOgD36DQOhLC0U92MoR4moeJ2FznyAO-tFRB-BNSQ3iZYRpP8HJE7z5OH2J1HU-HqhUqfp2nTU1Wo-EpwdviV3JQ8cWPqlR3W_2STAd3_fvRVKWjyWocL0cz-vgpWQ7uVIvf11EHyedfR0v1m2WoTHL3ano1VUqdTccP6v4uXqrlXaLOe8pWw2QyU9MkGaaGms6Wd6PprbqZLdQiicedu3gxvI8XieLXhRSK4-Folm6zNKVqHaIIgjHUZ6m6XsSjqa4p7_pYZufg7JWSn5t4PKbul8kAkzBUukzmNIi7JMbLSKp1cn5JO-eZKh4MknGymE2o7kI9V7cPi1lbyy3e91HZz3g2iLXE-CZRX2fTRLX2xl_vktEkWdC47ml4yYL6yITY6gsN7RO_h5OKkHSJraFlxlpgTid77xzTMm015xeBnit-cydNpilVaNHKoXK-O9QLDSIez_I-DnpW-IttqtJPmr2fkyzi5WqR6JrzVXqnX63JauJlm9bdbDykoaZt9UJdbR2peKLOfr3aUq35IklTNVxhSjxWXtnBbDVdDmf302wE8jKOkpdxSluQVzTQj1Esj4rH8WKioXP4OVk80CqpVNFez-n5MlVY2oXer2yhNFzj-Vy1GAyL2X1KHV4vRsNbqQ4R7QxDp6e28fJ6NlvuGi_T5M9dgxfYSOcz28AK9WmBDMEGwd0Y08beERQORumSimnh0h2WJJ-3lalmnwxlqdlqmY6GSQECgxaPJ_ycgE7joB6m1JFyVPEuk6Fcws89b65xNS1tlqfi6-lsMYnHaLrEjGWgyld3o9u7td3cUc9ptX4i1UlHrKU3hGDCezwkAYNPsymJ6HIXfVolWiFaYEUNpymWkSBGKzyjAU9GpLMx4Z_Wu0WrSrt00lO38TK5jx_aXdJpXnboq9gTRsCK5ilmgbtodbsvUt6Yj_x6YJskpjPAlzYD8tBwQIuDzhezFc2H9_LoJDTN48x89AgWMQAzmcRo2MKrXsA915WHE5rYcrZob6s3ZyeHNH8yKWmxCPQZu2eo92enh-olqTSt5i7Nqb_Xv-xdTX98cTX9n9F0MF7R1r18O1ok3bvdclF_NH0gbT8fr9LaE7IXMBcfx7Qby9qzs2nSIOuAJhyn_WLP-PnV9MUL1an9KKureof9_tHp697aQ_khycPkZkQqcXG4d0AVP_YO989OD8gyWVrvSXBZZRLWqVPahsGM1zPfxG3lm-1C4MHhq73L4_7HC5J72ft4omzTzAQC3x02crDNq1TFtH-0m1jmHXUXjz8nQwxgPlEdwipZjaNevxDd6x-ef_y1BHQQ6xsR_TYZTa-TxS2b5s44md4u72j3pzCOy0LEq8PfDi8-9n49Ov24zyIcoqlaxP2C9FR0QzTf7rhqX10n0LLBDEaveb3trjo_Ou2tObW2Wl9vqvixd7AnttySjsXhUGmt2v6xVLMr1faPq9V-uez3z04VWQOpps0xKSSxUdUa4W3IKe0VmYBxZzVvV1sTtN8eXRwqy5PWme0_-G-9l_fvDy9oMLpe1ULLC5-KYjTVInZByFHEK0pdoflHjJJ-js_esghootOZ03Lr5qRwtNS0eZ-TsVouRre3ySIhfNFipsAJucO7ke4GikoTIryQuHo_r9hvvzl6_aZ4Qor48eKd4MbyZRLaI_ffqdtZQtpO3amWGAe7XW3az5oG0hReFG97DqvLdH7W__iGlslxpdo8fxWXapPqrtcmz6wcvaj5G7ZZ5avpG01rtMm6nafyqWW3dwpFoLaXexd9Gwv_-vzozPJf0EBbZR8_xnaBqanBHdl0NcSMMQvq7573AnxPFbMvWS90S55LWy01ma9aMFFtKtPWCrYCf1slTOHxmtlit9NjKtL6j26Eis2a5XTZ2h5uMGOiWgOifgpe-Wj4R_iBZLHaKy7eOz69PPnjA9n2qy3Tsh3X84Mw2vtln8zU6zdH__vr8cnp2fl_L3r9y9_evvv9_dUWtV-Rzjj2R0Jd8ufpjNqaPEAqpaW-W6CACBs5ff3oZjwDTaWJ7esSGs2Yqsbp0WRFReTK4X3vZCWygkpPIA39GdEwLR3fe2T9kwttgLNRSGewmMf0lyvzF9p5qSLDFAN7QmV1g5wPOKaVmy1yKfqrlqN4CjTiPS4ujVkaz4eLU2lHnw7zT6A6lVUh_pH3gM8i3oCXPVwsTooJoOWJbspbhyq9xYCKnp0-21HNPzCLVINwaqhz-lDlLIbCGKdwOA_JMl87WdGD5LayW5qEvUftYraymsmX0XIf3FNPBDY1_87bkkxXE_WK0N4jbpeov9Srj0cHx4cG_X11cUhbcHyMz0cn53v7fXzq9Y-kaP_s8rR_cPb2VH0jSYUI5n8_aTnAyjQd3U7J4BGtvOWn_QwrI26zqK787UVy805q4OPvxcf39NEqQXpO1IoWhGiznlDzQqd4PCNIZjRqmnxZZgTBQMlUDcZJzEaxOlqyAcs98MKT9A8X2vgXDUX__9va3MgJnNkMfhnzdTx8s8i_r1VfipJRxWUvGehPJbUhAcvpAQUN-gu5rMsprZkW1ltyADGYDNlKsAUQRKQEQFkSQcMGAGIpBqvFAlUlvonHWJUHUsJRSqOMp6Dtm2yc21VvDo_PDy96arONky0dQkda8nkcU9CsP86Kj7FdlBJ1_kuGmPy5Ijs7IC50S4H4gqrABb1UZMw_TcCXpckXmmqL2hH7Iplt9SM5jLQFUxJP01aLuqSAhLpAWGe38dyyLAeZmZudQsoDS4lZSmxJLdNz81qLBKGDSv9cLFtf6OkXEvpAfx_gB75hmXj5R-kp2DExwBbNAw1HN6r1A7mi7pKi4-4o_S0ej4YtGoeWmOmsQjyi7jCMVl79brZatDAY30RcnhVPRtPVMqEHz5XjmJgYsVn1f5Ttlsd6p3Z_Ag_7-2_6-FL5lYFywLM3JtQmQ9AtNTJUFaG38fwklc2oIAemhlur2Y1K4sGdIvI5JH1coAn6r8qBp_5JUZQ1HqWt9k62JmXtGn1QPxCu1X_-w7U7qvbwZTaYtTWrVYTdvC-vAf7BlWzen2ejIStSqzrACc-yrGHZYGl9J-kOIfh2RE7u7WK0FK4gvNLICCKRmm-bFMXrZtHKRk3RI1vGnzK_mWNnutRhN-LcssH7ufp1W7XKnuBnCs8pUJfFXjOU2Q5krop81fmzdtbRczKzUkdYVZdTEa2rLeQRrrZorpVyoTD10mfGs3rR8-dMTBprrvV2t3iCRJCZJ4rTHOZnzXdobUivDWU_pZc6qdnYZWlNf2D_r3exNhghF4byn9C5kI9NdRuEZxSL1QmKr1kWf_8ZdpImQOajlbMXg-wpfmhB2liYY6bo7Dk5Y7Ig85tQeYeqabv7TSUIEGr4MBgda2vfuKRAWq10PG0929GT2kQkCzVmJ8V2C9GBoQr2_CPt8Zeltls6fF8-IBUwXW5Lxg1GwuDcjIrzXAGVNWgLpDcpwx97x4cX_Q9qTSFoGtw_N2Jjw-ELKRkb4uyLQ5vh0KrTioemVtSKAZCSYvol-7nR1vhddXLWPzo73a7leg3hZYWtWc2HxNbeVK0NiXyT5RqRSgNFQCq4lCl-iO_b3VKOPI_HdLIcOZJ7dWTv07LeEroIP0gup6mhO0hnLJazAhTfvTnZ98LQOUbKax4TCaEIeQX2MUMifVbPvK1l2Ti_V6HGHYrzurfJcm96O07e63WUCLxVqviSrGO5IVk9xzc3VN7lh5X6nax-4VGx5G-QqMyZ1zqd7FEdIas6mjmJQV-ICcUno2nOcHmPZlPUzjaniLWeP99ZVxAqLLjMMQOXFALnAy2dgPoRZwytFvfY4e7AK3BNnQwhTmBu2vyXv0U3mRWopKiUpKgyY1cEWuS4S5bvNSyfBFu0rsc1RlasYps64UBM10pptBtrcZCGiuxsVb50O-WlKwzEZIZ0aH80-JStIIAhuNeo0FsAKRloBoN3LVqG-KFS9juXfa2Uva8KoWdMDWNwwxjkMAY7pF_P0ZI-fZX6T-JGsdrl-bWzWcalRy_15ulpF49-yBFI2wEROD28qZIqBuAuTE-7DFhNk0ROVcxLEgPX8FcDwFG7JvslUqfsegq8_wRly-C8U1YEsDXhTtK1hI9Z_Jj7T4kKafNxnHpDq9liEHMxCZRIsfL4QT_-XT9-X338VT9-nznRbGnNrsdzzePYLA7eyYNXGXONFN8sEgl-RRz7x2wnHb1-RWzM8fRGiTCT49F8W-F0UI3IMA6QtltSMLCsdvSt6KhYuWzE-epl47Drc2seR20Gsr9ShSBlAjn1KH_DSER-ZRw1aR6klUbE-YWdanKgGFVjJ9yk0sdNfJ3ShDsauLuSca-Pujksnsw-88HcLVnObfZscX1b_8qOrXR4O8MgRfE1TkX3NSpF_QVsFKjRwH4UUyGVi0ZSv2gnsM2bPgd8TesmQ6zMtYXuAdvADEqqXlrAXeZ3bWhkwzPsp9ku5qSKVcpTPFWAFDVrtIdIEWD3QR85IwcuiQU-pJT8PlBMVsvhU84bPl4t5qORt3mr8xHlA94YmTHQXijGF8XFxLayZP52nm6Hi8PRQ5LMOZeSHdNuQquj16oOJOGitkFkEAtALUrHn131qnTCmAy7zBhljuwPqkzsMXoXdNVvR_29455q8UF6W22IJD9jTdLM9ym1OQ2ZM7ltfTa_-Vi-Zdmd69FS7R3s84H3HY64yXfF81Y8xUE8mEirOE5oc6LMNSMPvw1l-Zrm6hz0hoZndrlhiIbCjzcuS9hV52e9I_Be3BrYe3UoZ5_1VcmOSMucgIkbmdQUTg3plexuQ5GogVJVnsS3yLy8ZDjkPpNl5LAsJ6krbYkiwwOWs9bV54yBSgY7d80qT1_v5OnrnUr6ushb5wPYKfLXeac7pTy2t1PKWL9-VvKGebJeJ2byfD1789xgFDl96XynlNiXrnP9rodQOL_-QGHYEsd-65kFLflJgfJYAtosVm42JPmqNisFsvLnPeJlKcWJ4CjqZgQix1xbfSkTYPqm-an2C2vrTu14t17U0oiqYT-k7iGcQ56ZrHHmXG67nc2utIfiG5jaaDiUd_VcdvVbQ9rn9BncwuNbnSXdWEj5zEPyuvku5euf5TdkomWWDDhXEqQ_5yc-L4id0Ky3s4KC1JbyWjnsyicbxZB2qYOfS8-eSxashOniGUK6EoqrxygllVPaulOEVhv51dbx4au-XMLY66vTo9dv-mT6J-T7r5Pijg_ZexoEVU5u5FJYcWeqsXITeLNZlw9wimnD-4fYe559Uadh-sXDXWT5oAdNB0gNnh0W9QMF4YNP5Bz42k9lLhWnttFSR111fLa_d8xGuv-76r-5OOy9OTs-yFKj2lJLyqZsp_8xamJDnt0b-mk94PHhuy-PixgHToigzn9fqojXgvFWnOO0q2c6mqXzjlQPe4qcdlFcRF1FGdEtW8bBoVU5Aw8_F5ryECrHoHNBKXDx4Ozd768PT9kn2zTvaY4TNmscfmdzp48o4a44Abig6bleO59fcS7Vrp5Rlee3dnglXZWK8_mVyh6Zn9U0Pw_z2_vl9OzihEBBWMDtH3V-edw73DRXncgl8ZLJJRxXbsfU-yVWZlt-vWMfHeOmhUIz1T88OT-82OtfXhBr0DcN0P8N7g_p_jeC2jK7St9mIfZxeHFEU9k_OznZO9Wwzg8ewIDXyMdQjvg0kc2pkEhswwQTAPL5c22a4w_6cLBdOiVcyyL8kNXOK2tDUtWmu2Q8LJ95dLL6O-UjyJ21g8USVYAExBnsPPBFZwHo62PsXdWZ9D8ctDBl3xR1DMhHJrhbs63ucZy7QC6xHGB8q3jB2trwomYzpM_rq4EAWvN_fQxGiMehFwc58H_3gIusKfFkXMSjpZC-i7Ur-ZbNwc33rMs3fRvnrEe2YD6OB0nacFdVehYtcKAFqK_he04a2Ds8QPyC68oY_jzXvm_l5Bovfo-z-BmY6-RO7ht-4Csu6qnHRuQr31w0UcFFuykJL1eP1qs3HQxRbViMhtpsSMg8NXch7K-hjzwf29ATUayGJkK8mruBO29oghOOdu7qG3qa4BB2vZ1mUet9kcZUDwpJxtllv3d0cKiJivbvJavHW67vpJbtl06Ua_Hx53g0jq_HCc62tYLzlRiQUF0HZy2tcspN8sVXV9NnULrs2-JZ5q0Gk2FXKLeEXHabrzw8_0kNdpDiJpdH6pRlDlB7uRhNEELx59nlnDR0P06Taq-4NYFrEyBvNONq9prP7Z4S1zyVOxVxDu7qFVSplGTDaFOkZNK3I5rr1RZHsFSVF4IMxwQpfVRaXad89aPltWl-R1OOJyFiAl8oJniiXv6ksz7FjarJTlVtGwchy6LvCm-1ay3yVS7unDxO-Cy51Ht5Tvz--OzsXDXnK2hpVvlBx3w0PZkNk5IXNNTR6fll_yMRg-PLcxnGUyxiFtX9uRrR2l8n5NKFtuL25nVCiCYTGU-xjfPVcr1vEUjaQZ0_udeSwl0nt6MphXSenZ3w8RVpKdZXao3s0qxUWJCKzSY9Mr-tyWiwmMG8_l-1IcGiXr5UIZ43p1F05IW3J_h-h3jxEd8EUaPnz9vZ9UO-NyF3DqX_luO3P2S0GjX8D_mVsdIFQRyG6DniKJ3DxZ1aRM3nh89f8OHxECeS_K4JSkJ1W2J1JLHNAgfxeHB2c0OQyBBX3L3UvdHWlsqo5tt4tHw1o8hmSg44Hc2mLdZFaV7cXyw1uk2WB8nn0SDhaKjFSeI6yWyXGyySP1ek9qU7odnw8sutenQRsU1DE8GP4SktjVziNfSN3OxgLb7B6SjgeHRyiVcDRteL7LWaGTKISEZcPywJo3PY2dVclr_mAfTbIOlo8k-utsntoOsGdyv70dgCXLnx1DtbteLgu5y4Yz0fz2bzJ0d02rsUy1txMMiaJVOcppdqiHuR5hV_pcdUEHAuKKdJd6pYLMIbvqeHe1TM_PStPQ6VyieMlQOhF8g7qzdfdY3K2dYPFarHBDS_d6T73C2K6veSzCdSweJATU8CVww55M8I7L_6oQlZNB8x__q6YnEUUFGZ2uHIck3tUG3_l4ej6TD50jKrhxk4kOgANfm15OXOvx1ox7IDHMbKe2N8gDNN7zm7knX1JLXOjyOqaWP9rJyhqGbX9IJnFzdo0au3zdr1d1d-5F25PGZ4Ffc9GGLVGyHa1W7xf8_pdmt7uhqPja1rpPD5X1QJDcfjf31mi6bN_0Un-vg5XuhPNFf9KZ7Pt7a38O_Td72tb_8P)** (view-only, no login; the link holds the whole project). Build steps: [docs/00-BENCHTWIN-BUILD-GUIDE.md](docs/00-BENCHTWIN-BUILD-GUIDE.md) (§5 wiring, §6.1 sending BenchTwin data to the app).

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
