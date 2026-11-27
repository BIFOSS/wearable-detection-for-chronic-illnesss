# NammaNaadi — SIM Design: eSIM vs physical SIM vs iSIM

> Which SIM makes the band **smaller, more comfortable, more reliable and easier to run**, and how to set it up for a screenless elder band in India.

Related: [02-FINAL-PRODUCT.md](02-FINAL-PRODUCT.md) · [03-WATCH-DESIGN.md](03-WATCH-DESIGN.md) · [01-PROTOTYPE.md](01-PROTOTYPE.md)

Regulatory and operator points below reflect our understanding as of Nov 2026. **Confirm with DoT rules and the chosen operator before production.**

---

## 1. Decision

| Stage | SIM | Why |
|---|---|---|
| **Hackathon prototype (now)** | **Physical nano-SIM**, prepaid, 2G-capable (Airtel / Vi / BSNL) | The SIM800L module only takes a card; buy today, no partner needed |
| **Engineering prototype** | Physical nano-SIM **and** an MFF2 eSIM footprint on the same dev board | Test eSIM provisioning before committing the product PCB |
| **Final band (Lite and Care)** | **Soldered MFF2 eSIM (eUICC), IoT standard GSMA SGP.32, two operator profiles (e.g. Jio + Airtel)** | Thinner, sealed, nothing to lose, remote operator switch, no screen needed to set it up |
| **Later revision** | **iSIM** (SIM built into the 4G modem chip) | Removes one more part, when a suitable India-certified Cat-1 bis module offers it |

**Verdict: for the band, eSIM is clearly better.** A physical SIM is only better for the prototype.

---

## 2. The three options

| | Physical nano-SIM | eSIM (MFF2 eUICC) | iSIM |
|---|---|---|---|
| What it is | Removable plastic card in a holder or tray | Small chip soldered on the PCB; operator profiles downloaded over the air | SIM function inside the cellular modem's own chip |
| Size on the board | Card 12.3 × 8.8 × 0.67 mm; **holder ≈ 14 × 12 × 1.4 mm (~170 mm²)** plus tray, ejector hole and gasket | **5 × 6 × 0.9 mm (30 mm²)** | **0 mm²** extra |
| Opening in the case | Yes (tray slot) | No | No |
| Change operator | Swap card at a shop | Remote profile switch | Remote profile switch |
| Availability now | Everywhere | Industrial MFF2 eUICCs widely available | Limited; depends on modem + operator support in India |

---

## 3. Why eSIM makes the band better

### 3.1 Comfort and size

| Effect | Physical SIM | eSIM | Gain for the elder |
|---|---|---|---|
| Puck thickness | Holder (1.4 mm) + tray wall and gasket usually force ≈ +1–1.5 mm in a 12.5 mm stack | 0.9 mm chip sits beside other parts: **no extra thickness** | Thinner, lower-profile puck catches less on sleeves and bedsheets |
| Board area | ≈ 170 mm² + tray mechanics | 30 mm² | Space for a larger battery (≈ +40–60 mAh in the same puck, estimate) or a smaller puck |
| Weight | ≈ 0.4 g card + holder + tray | ≈ 0.05 g | Small, but every gram counts in a 24 × 7 band |
| Shape freedom | Flat area needed for the tray along one edge | Any free spot near the modem | Puck can stay round-edged and smooth for sleep |

### 3.2 Waterproofing and reliability

| Risk | Physical SIM | eSIM |
|---|---|---|
| Water entry (IP67) | Tray slot needs a gasket that ages and leaks | Fully sealed case |
| Sweat corrosion of contacts | Possible in Karnataka heat and humidity | Soldered; no exposed contacts |
| Contact loss from wrist movement or a fall | Possible (card micro-movement) | None |
| Elder or carer removes / loses the SIM | Possible; the band then goes silent | Impossible |
| Temperature range | Consumer cards ≈ −25 to 85 °C | Industrial eUICC ≈ −40 to 105 °C |

### 3.3 Running thousands of bands

| Task | Physical SIM | eSIM |
|---|---|---|
| Factory | Insert and track a separate card per device | eUICC soldered and tested with the PCB; EID recorded with the device ID |
| Activation | Ship SIMs, match card to device, KYC per card | Family activates from the app (see §6) |
| Poor coverage at an elder's village | Field visit to swap the card | Remote switch to the second operator |
| Plan or operator change | New card | New profile over the air |
| Device moves to another elder | Card may stay with the old plan | Reassign plan in the platform |
| End of life | Card often lost or reused | Profile deleted remotely |

### 3.4 What physical SIM does better

- **Cheapest and simplest** for a few units; any prepaid plan works.
- **No partner contracts** (eUICC vendor, eSIM manager service, operator IoT account).
- **Easy debugging**: move the card to a phone to check the plan, balance or network.

These matter for the prototype and a 10-unit pilot, not for a product.

---

## 4. Which eSIM standard fits a screenless band

| GSMA standard | Made for | Fit for NammaNaadi |
|---|---|---|
| **SGP.22** (consumer) | Phones and watches with a screen; user scans a QR code; watch profiles usually tied to a paired phone number | ❌ Our band has no screen and no paired phone |
| **SGP.02** (M2M) | Industrial devices; operator-managed (push) | ⚠️ Works, but tied to one operator's platform; switching operators is harder |
| **SGP.32** (IoT) | Devices **without a user interface**, managed by an **eSIM IoT Remote Manager (eIM)** that we control | ✅ **Choose this.** Our platform tells the eIM to download, enable or delete profiles, and can move between operators |

**Requirements for the final eUICC:**
- MFF2 package, industrial temperature range.
- SGP.32-ready (with SGP.02 fallback if an Indian operator does not yet support SGP.32).
- At least **2 profiles** stored (e.g. Jio + Airtel); one enabled at a time.
- Bootstrap profile from an Indian operator so the band works out of the box.

---

## 5. India-specific setup

| Topic | What we plan |
|---|---|
| Profile source | Indian telecom operators only (DoT eSIM / M2M guidelines) |
| Connection type | **M2M / IoT connection** (13-digit M2M numbering for data), with **voice and SMS** enabled for SOS |
| Voice and SMS | Ask the operator for a **restricted list** of numbers: the guardians' numbers + emergency numbers. This suits safety and prevents misuse of the SIM |
| Emergency calls | **112** (India's national emergency number) works on the network even without a full plan; 108 ambulance as configured |
| KYC | Per DoT rules for the connection type; plan for buyer / guardian KYC during app activation |
| Operators | Jio (4G-only, VoLTE needed), Airtel, Vi, BSNL — all have IoT offerings; check eSIM IoT support per operator |
| Coverage | Bengaluru: Jio and Airtel strong. Rural Karnataka: varies by village, which is why the band carries **two profiles** |

---

## 6. eSIM life cycle for a NammaNaadi band

```text
FACTORY            ACTIVATION (app)            DAILY USE                    CHANGE / END
eUICC soldered     Guardian scans the QR       Profile A (e.g. Jio) on      Move to another elder:
+ bootstrap  ───►  on the box in the app  ───► Band reports operator  ───► reassign in the app
profile; EID         • KYC per DoT rules       + signal every upload        Return / end of life:
stored with          • choose plan             No network 30 min and        profile deleted via eIM,
device ID            • platform asks eIM to    SOS pending: band tries      all data deleted on request
                       enable profile A        profile B (Airtel)
                     • test SOS SMS
```

**Automatic operator switch (rule set):**

| Trigger | Action |
|---|---|
| Profile A has no registration for 30 min while idle | Platform (via eIM) or band switches to profile B; family sees "switched to Airtel" |
| An SOS is pending and A has no network | Band tries B immediately, then 112 emergency call if still nothing |
| A is weak at the elder's home for 3 days (signal reports) | Platform suggests making B the default |
| Plan expired | App warns guardians 7 days before; emergency 112 still works |

---

## 7. Where it sits in the band

| Item | Design rule |
|---|---|
| Placement | On the main PCB, next to the LTE module; SIM traces ≤ 10 mm |
| Protection | ESD diodes on SIM lines; no exposed test pads on the outside |
| Factory test | SIM interface brought to internal test pads for the production test jig |
| Case | No tray, no ejector hole: the puck stays sealed (IP67) |
| Firmware | Reports ICCID, operator, signal (RSRP/RSRQ) and active profile in each upload; never sends SIM identifiers by SMS |
| Platform (to add) | Stores EID, ICCIDs, active profile, plan expiry; shows "network: Jio, good" on the Family & device tab |

---

## 8. Cost (estimates, at 10k units)

| Item | Physical SIM | eSIM (MFF2) |
|---|---|---|
| SIM part | Card free with plan; holder + tray + gasket ≈ ₹40–90 | eUICC ≈ ₹90–170 |
| Management | Manual handling, field visits | eIM / profile fees per device (operator- and vendor-dependent) |
| Lost or failed SIM (support cost) | Real and recurring | Near zero |

The eSIM costs slightly more per unit but less to run, and it improves comfort and waterproofing. Include it in the ₹99–149/month service plan.

---

## 9. Summary scorecard

| Criterion | Physical SIM | eSIM (MFF2, SGP.32) | iSIM |
|---|---|---|---|
| Comfort / thinness | 🟡 | 🟢 | 🟢 |
| Waterproofing | 🔴 | 🟢 | 🟢 |
| Reliability (sweat, falls) | 🟡 | 🟢 | 🟢 |
| Elder can't lose or remove it | 🔴 | 🟢 | 🟢 |
| Works with a screenless band | 🟢 | 🟢 (SGP.32) | 🟢 |
| Remote operator switch | 🔴 | 🟢 | 🟢 |
| Available in India today | 🟢 | 🟢 | 🟡 |
| Prototype simplicity | 🟢 | 🟡 | 🔴 |
| **Choose for** | **Prototype** | **Final band** | **Future revision** |
