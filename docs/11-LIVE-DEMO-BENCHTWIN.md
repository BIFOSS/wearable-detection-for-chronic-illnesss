# Live demo: a fall in BenchTwin, the alert and AI summary in Swasya

This is the script for the judges' demo. You make a fall, an SOS, wandering and low oxygen happen on the simulated band in BenchTwin. Within seconds Swasya shows the alert on the family screen. The AI writes the family message, the AI review (risk, reasons, what to check next) and a "Today so far" summary.

Time needed: 10 minutes to set up, 3 minutes per event.

To let the judges open Swasya on their own phones as well, see [12-OPEN-ON-PHONE.md](12-OPEN-ON-PHONE.md).

## 0. What you need

- The server running with your AI key (section 1).
- Chrome or Edge on a laptop. Two tabs: the Swasya app and BenchTwin.
- The BenchTwin link: in the [README](../README.md) and in [`firmware/swasya_sim/benchtwin-view-link.txt`](../firmware/swasya_sim/benchtwin-view-link.txt).

## 1. Start the server with the AI on

`platform/.env` must have these lines (never commit this file):

```
NN_LLM=openrouter
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODEL=anthropic/claude-haiku-5.5
NN_LLM_FALLBACK=gemini
```

Then, from the `platform` folder:

```powershell
.venv\Scripts\python run.py
```

Open http://localhost:8000 and log in (or register a new account).

## 2. Make a fresh elder for the band

Use a new elder for each demo, so the summary tells only today's story.

1. On the dashboard press **Add elder**. Name: for example `BenchTwin Amma`, age 76.
2. Home latitude `12.9716`, home longitude `77.5946` (Bengaluru). Safe-zone radius: 200 m.
3. Save. Open the elder, then **Family & device**, then **BenchTwin simulator**, and copy the bridge code.

## 3. Start the band in BenchTwin and connect it

1. Open the BenchTwin link and press **Simulate**. The Serial monitor prints `Swasya sim boot ... IMU 1 TEMP 1`, then an `NN2,...` reading every 10 seconds.
2. GPS: nothing to do. BenchTwin's GPS starts in San Francisco, and once the bridge runs (step 3) it sends the elder's home from the app; the Serial monitor shows `[HOME] set to <your home>`. Without the bridge, type `HOME <lat>,<lon>` with the home in the Serial input.
3. Press F12, open **Console**, paste the bridge code, press Enter. A small "Swasya bridge" panel appears.
4. Click **Connect through a window**. Allow pop-ups for benchtwin.com if Chrome asks. A small **Swasya live** window opens: put it beside BenchTwin and keep it open.
5. In the Swasya live window press **Turn on alarm sound** once (browsers allow sound only after a click). It shows the elder's status, pulse, oxygen, temperature, distance and the latest alerts, and sounds the alarm for SOS and red alerts.
6. Keep the BenchTwin tab in front the whole time. BenchTwin pauses the simulation while its tab is hidden, so if you switch tabs the band stops and nothing changes. To see the full app as well, open it in a separate browser window side by side (Windows key + left or right arrow), not in another tab. Click once anywhere in the app so it may play the alarm too.

Set the speed box under the bench to **10×** for the low-oxygen test. 1× is fine for the rest.

## 4. Make the events

Do them in this order, with BenchTwin in front. After each one, watch the Swasya live window: the alert and the alarm sound arrive within one reading (10 s). The app window shows the pop-up within 5 s of the server and refreshes the elder's page every 10 s. The buzzer in BenchTwin beeps for each event too (turn the computer's sound on).

| # | Event | What to do in BenchTwin | Serial monitor shows | Swasya shows |
|---|---|---|---|---|
| 1 | **Fall, no response** | Click the GY-87. Slide **Gravity felt** to 0 g, then straight to 3 g, then back to 1 g and set **Tilt** to 90°. Leave it still. | `[FALL] detected: press the button within 30 s if OK`, the buzzer beeps, then after 30 s `[ALERT] FALL - no response` | Red SOS banner, pop-up "Fall detected - no response", state **SOS** |
| 2 | **Fall, then "I am OK"** (optional) | Repeat the fall, and click the button once during the 30 s countdown | `[FALL] cancelled: wearer is OK` | Nothing: a cancelled fall is not sent as an alert |
| 3 | **SOS button** | Hold the push button for 2 seconds | `[ALERT] SOS BUTTON PRESSED - needs help.` | Pop-up "SOS button pressed", state **SOS** |
| 4 | **Leaves home** | Click the NEO-6M and add 0.003 to Lat (`12.9746`) | After 3 readings: `[ALERT] Left the safe zone`, about 331 m | "Left the safe zone", "Outside the safe zone now (331 m from home)", the map shows the position |
| 5 | **Low oxygen** | Set the speed to 10×, turn the SpO2 knob below 50 % (SpO2 under 90) and wait 2 simulated minutes (about 12 s at 10×) | `[ALERT] LOW OXYGEN for 2 min.` | "Low oxygen for 2 minutes", red |
| 6 | **Back to normal** | Lat back to `12.9716`, SpO2 knob back up, Tilt 0° | `[ZONE] back inside the safe zone` | Alerts stay in the list until a family member taps **I've seen it** in the Alerts tab |

If the fall does not trigger, the slider moved too slowly between 0 g and 3 g (the impact must come within 1 second of the free fall). Another way is to slide straight to 3.5 g or more (a hard slip), then 1 g with Tilt 90°.

Between 10 pm and 6 am the safe zone is half its size. The alert then reads "Left home at night", and the app also flags night-time wandering.

## 5. What the AI gives you

Open the elder's **Overview**. Three AI outputs, each one structured and checked:

**1. The family message (on the alert banner).** 2 to 4 sentences: what happened, and what to do now. Example from a live run with the OpenRouter key:

> Please call them now, and if there is no answer, call 112 straight away. The band reported a fall with no response, an SOS button press, low oxygen for two minutes, and them leaving the safe zone.

**2. The AI review card.** It arrives a few seconds after the alert, in the background, and has fixed fields:

| Field | Live example |
|---|---|
| Risk | red, confidence 0.9 |
| Pathway | fall_risk |
| Reasons | "Fall detected with no response, and the SOS button was pressed"; "Latest oxygen reading (spo2) is 86.0, and the device reported low oxygen for 2 minutes"; "Left the safe zone, with a maximum distance of 332.0 m in the last 24 hours" |
| Check next | "Call the person now and ask whether they are conscious, breathing normally, and in pain"; "If there is no answer, go to them or send someone nearby" |
| Grounded | yes, 0 reasons dropped |

**3. The "Today so far" summary card** (at the top of Overview). For a band that started today it shows:

- a short AI note in the family's language;
- a timeline of the events with the time (red tag for urgent);
- a table: pulse now and today's range, oxygen now and today's lowest, skin temperature, steps, readings received.

Live example:

> At 06:03 BenchTwin Amma's band detected a fall with no response, and she pressed the SOS button, so please call her now, and if there is no answer, call 112. At the same time, the band shows she left the safe zone and is now 332 m from home, and her oxygen dropped to a low level for 2 minutes, with her lowest reading at 86.0 percent. This is not a diagnosis.

After 7 days of wear the same card becomes **This week**: resting pulse, oxygen, steps and sleep next to this person's usual values. To show that version, use **Try the demo** and open Lakshmi.

Change the language with the picker at the top of the app (for example Kannada) and reopen the elder: the note is rewritten in that language, with the same numbers.

## 6. Why the AI output is never random

Point the judges to this section. Each AI answer passes 4 checks before anyone sees it:

1. **Fixed input.** The AI gets the numbers the engine measured (events, times, ranges) and a draft from a template. It never sees the raw sensor stream or GPS coordinates.
2. **Fixed form.** The review must match a strict JSON schema (risk, confidence, pathway, reasons, check next). The messages are cleaned: no markdown, lists or long dashes, at most 4 or 5 sentences.
3. **Number check.** Every number in the answer must match a number in the input (same quantity, allowing rounding). One made-up number and the answer is thrown away.
4. **Safe fallback.** If the AI fails, is slow, or fails a check, the template text is shown instead. Alerts never wait for the AI, and the AI can only raise a level (green to watch), never lower one.

The card says who wrote the words: "Wording by AI (openrouter: anthropic/claude-haiku-5.5)" or "Written from the readings".

## 7. Backup plan if BenchTwin or Wi-Fi fails

The same events can be sent from a terminal to a demo elder (after **Try the demo** or `simulate.py seed`):

```powershell
.venv\Scripts\python simulate.py event fall --elder Ramesh
```

```powershell
.venv\Scripts\python simulate.py event sos --elder Ramesh
```

`wander` and `lowspo2` work the same way. Ramesh's card then shows the alert and the AI message, on top of his 3 weeks of history.

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| Card says "Written from the readings" | The AI key is missing or wrong in `platform/.env`, or the AI call failed. The server window prints `[openrouter] request failed: ...` with the reason (never the key). |
| No readings arrive | The relay window was closed or blocked. Click **Connect through a window** again and allow pop-ups. |
| Nothing changes when I move a control | BenchTwin was in a background tab, so the simulation was paused. Keep it in front; the bridge panel warns after 25 s without a reading. Also check the rule's time: low oxygen and an abnormal pulse need 2 minutes (12 s at 10× speed). |
| No sound | Press **Turn on alarm sound** in the Swasya live window, and click once in the app window. Check the computer's volume. In BenchTwin, use the link in the README (the buzzer's VCC must go to 3V3). |
| Distance is thousands of km | The band has no home yet. Check the elder has a home location in the app (Edit elder), then restart the simulation with the bridge running, or type `HOME <lat>,<lon>` in the Serial input. |
| Fall not detected | Move the slider faster from 0 g to 3 g, or use 3.5 g directly (section 4). |
| Old events in the summary | Use a new elder for each demo (section 2). |
