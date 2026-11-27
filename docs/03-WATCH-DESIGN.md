# Swasya: band design (screenless, WHOOP-style form factor)

> Design direction requested: a **screenless strap** like the WHOOP band (a small sensor puck on a soft strap, no display, worn 24 × 7). This document adapts that form factor for **elderly users in Karnataka**: they need an SOS button, voice, and clear lights, because they cannot rely on a phone app or a screen. Swasya's band is our own design; it uses no WHOOP branding, parts or artwork.

Related: [02-FINAL-PRODUCT.md](02-FINAL-PRODUCT.md) (chips) · [01-PROTOTYPE.md](01-PROTOTYPE.md) (current build) · [04-SIM-ESIM.md](04-SIM-ESIM.md) (why a soldered eSIM, no SIM tray)

![Band concept: top, side section, bottom](../hardware/watch-design.svg)

---

## 0. The final band at a glance

![Swasya final band concept](../hardware/band-concept.png)

| Part | What it does | Status |
|---|---|---|
| Sweat-sensing strip, 4 layers | A sweat channel on the skin, enzyme electrodes (glucose oxidase, lactate oxidase, sodium and potassium sensors), a flexible circuit and a silicone shell. The enzyme reaction makes a tiny current, so sweat chemistry becomes an electrical signal | Shown in research: Gao et al., *Nature* 529, 509–514 (2016). Sweat glucose does not track blood glucose closely, so it feeds the personal baseline as a trend, never a diagnosis |
| Left thumb pad: ECG | Single-lead ECG while the thumb rests on the pad | The same kind of sensor is in smartwatches today |
| Right thumb pad: glucose | Blood-free glucose check | Research stage: no approved device does this yet. Validate against lab tests with Nitte before any claim |
| Underneath | PPG for pulse and SpO2, skin temperature | Standard wearable sensors |
| Inside | 4G eSIM, GPS, motion sensor (location from steps and heading when GPS or network is lost, like a train tracked through a tunnel), vibration motor | eSIM and dead reckoning: [04](04-SIM-ESIM.md), [05](05-FORMULAS-AND-STATISTICS.md) |

The prototype runs the safety logic today with 8 simulated parts ([BenchTwin guide](00-BENCHTWIN-BUILD-GUIDE.md)); this table is where each sensor goes in the final band.

## 1. Why screenless for elders

| Screenless strap gives | Why it matters for elderly users |
|---|---|
| Nothing to read, tap or navigate | No small text, no menus, no confusion — important for dementia and poor eyesight |
| Smaller, lighter, softer | Comfortable in sleep, so night wandering and night vitals are captured |
| Much longer battery (no display) | Fewer charges; with the slide-on charger it never leaves the wrist |
| Looks like a simple band, not a "patient device" | Less stigma, elders keep wearing it |

**What we add to the WHOOP-style idea:**
1. **One large SOS button** on the side.
2. **Speaker + microphone**: Kannada voice prompts and two-way talk during SOS.
3. **6-LED status ring** on top: battery, network, alert state.
4. **Strong haptics** (LRA) with distinct patterns.
5. **Own 4G + eSIM + GNSS**: no phone needed.
6. **Optional secure clasp** for people with dementia who remove devices.

Trade-off: the 4G modem, GNSS and speaker make the puck **thicker and larger** than a fitness-only band. Target 44 × 32 × 12.5 mm (estimate). A real RF and mechanical design will set the final size.

---

## 2. Exterior specification (target)

| Item | Target |
|---|---|
| Puck size | 44 × 32 × 12.5 mm, rounded rectangle (stadium), domed bottom |
| Weight | ≈ 32 g with strap |
| Top | Matte black cover; brushed stainless-steel bezel ring (ECG electrode, Care model); 6 RGB LEDs under a light guide |
| Side | Large textured **SOS button** (≥ 8 mm, 2.5 N press force, raised ridges so it can be found by touch); speaker and mic slots with waterproof membranes |
| Bottom | Domed for skin contact; central optical window (sapphire or hardened glass); skin-temperature pad; stainless ECG ring; 4 pogo pins |
| Strap | 24 mm wide, swappable via quick-release lugs |
| Water / dust | IP67 (shower, rain, hand-washing; not swimming) |
| Operating temperature | 0–45 °C (Bengaluru summers, Karnataka coast humidity) |
| Colours | Charcoal, sandalwood, teal; high-contrast red SOS button |
| Wrist sizes | Strap S / M / L (130–210 mm wrist) |

---

## 3. How elders and families use it (no screen)

### 3.1 Inputs
| Action | Result |
|---|---|
| Hold SOS button 2 s | SOS: SMS + calls to family, voice line opens, live location on |
| Tap SOS button once | "I am OK" (cancels a fall countdown or answers "are you OK?") |
| Tap twice | Voice reads status in Kannada: battery, "family has been informed", etc. |
| Touch top bezel 30 s (Care) | Records an ECG strip (only when asked by the app or a voice prompt) |
| Double-tap the puck (motion gesture) | Same as tap twice (for weak fingers) |

### 3.2 Outputs
| Signal | LED ring | Haptic | Voice (Kannada first) |
|---|---|---|---|
| All normal | 1 slow green pulse every 30 s (can be off at night) | — | — |
| Charging | Amber, fills as it charges | — | "Charging" |
| Low battery 20 % | Amber blink | 2 short | "Please put on the charger." Family also notified |
| Possible fall | Red spin | Strong repeating | "Did you fall? Press the button if you are OK." (30 s) |
| SOS sent | Solid red | 1 long | "Help is coming. Your family has been called." |
| Left safe zone | — (no alarm to the elder, to avoid distress) | — | Optional gentle: "Ajji, let's go home." (family can enable) |
| Medicine / check-in reminder | Soft blue | 3 gentle | "Time for your evening tablet." |
| No network | Purple blink on button press | — | — |

---

## 4. Inside the puck

Stack from top to bottom (12.5 mm):

| Layer | Thickness | Contents |
|---|---|---|
| Top cover + light guide + steel bezel | 1.2 mm | 6 RGB LEDs, ECG top electrode |
| Main PCB (rigid-flex, 8-layer HDI) | 2.5 mm | Processor (Apollo4 Blue Plus / nRF54L15), LTE Cat-1 bis module, GNSS (AG3335-class), MFF2 eSIM, nPM1300 PMIC, NOR flash, audio amp, haptic driver |
| Battery | 4.6 mm | 400 mAh curved Li-polymer (Care) |
| Sensor flex | 1.8 mm | MAX86176 (or MAX86141 Lite), BMI270, BMM350, BMP585 (Care), MAX30208 |
| Domed bottom | 2.4 mm | Optical window, LED/photodiode isolation walls, temp pad, ECG ring, pogo pins |

Around the edge: LRA haptic motor (side), micro-speaker (side, opposite the button), MEMS mic, SOS button switch.

### 4.1 Optical sensor layout (bottom)
- Centre: 2 green LEDs (pulse during movement), 1 red + 1 IR LED (SpO2).
- 4 photodiodes in a ring at ~6 mm from the LEDs; opaque walls stop light leaking straight from LED to photodiode.
- Domed shape presses the window into the skin, which reduces motion noise.
- Temperature pad placed away from the LEDs (LED heat would bias it).

### 4.2 Antennas (hardest part of a small cellular band)
- **LTE**: laser-direct-structured (LDS) antenna on the inner housing wall, plus a flex extension into one strap lug for low bands (B5 / B8). Expect low efficiency at 800–900 MHz in this size; plan RF tuning and operator testing early.
- **GNSS L1 + L5**: LDS on the top edge, facing the sky when the wrist is natural.
- Keep the battery and steel bezel from detuning the antennas: the bezel is split, and RF clearance is reserved on the antenna side.

### 4.3 Thermal and safety
- Skin-contact surfaces must stay < 41 °C during LTE transmission and charging.
- Battery protection in the PMIC + a separate protection IC; certified cell (IS 16046 / IEC 62133).
- SAR test (limb-worn) with the modem at full power.

---

## 5. Strap options

| Strap | Material | For |
|---|---|---|
| **Soft knit loop** (default) | Breathable polyester-elastane knit, hook-and-loop or slide buckle | Daily comfort, sweaty climate, sleep |
| **Medical silicone** | Hypoallergenic platinum-cured silicone, pin buckle | Bathing, carers who prefer wipe-clean |
| **Secure dementia strap** | Silicone with a two-step clasp a carer can open but a confused person usually cannot | People who remove devices; must still be removable in an emergency |

All skin-contact materials: ISO 10993 biocompatibility tests.

---

## 6. Charging without taking it off

**Slide-on battery pack** (recommended): a 300 mAh pack clips over the puck's top edge and connects through the 4 pogo pins on the bottom edge. It charges the band while it is worn; the pack itself charges on USB-C.
- Family charges the pack at night; the elder only slides it on in the morning.
- Pack has its own LED: green = full.
- Fallback: magnetic pogo cable (band off for ~90 min).

---

## 7. Hackathon mock-up (optional)

To show the form factor next to the breadboard:
1. 3D-print a 44 × 32 × 12.5 mm puck shell (PLA, 1.2 mm walls) with a slot for a 24 mm strap.
2. Put a red 12 mm push button on the side and the coin vibration motor inside.
3. Run thin wires to the breadboard so they become the prototype's SOS button (D2) and vibration motor (D5). A 6-LED NeoPixel ring under a frosted top is optional and needs extra code (`Adafruit_NeoPixel`, available in BenchTwin).
4. Use any 24 mm silicone watch strap.

BenchTwin can design the shell (Design step) and export an STL for printing.

---

## 8. Design checklist

- [ ] SOS button findable by touch, works with weak or shaky fingers
- [ ] No screen, no text the elder must read
- [ ] Every alert has light + haptic + Kannada voice
- [ ] Wearable in sleep (domed, soft strap, under 35 g)
- [ ] Never needs removal to charge (slide-on pack)
- [ ] IP67, < 41 °C skin temperature, certified battery
- [ ] LTE + GNSS antenna performance verified on a real wrist
- [ ] Secure clasp option for dementia, always removable by a carer
- [ ] ECG electrodes (Care) and optical window kept clean and simple to wipe
