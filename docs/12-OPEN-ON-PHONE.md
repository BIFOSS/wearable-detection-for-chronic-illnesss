# Let the judges open Swasya on their own phones

Swasya runs in the phone's browser (Chrome on Android, Safari on iPhone). Nothing to install. Each judge presses **Try the demo** and gets a private copy with the three demo elders, so judges never see each other's clicks.

Pick one of three ways. Way 1 is the safest at a venue.

| Way | Works when | Phone needs | Notifications on the phone |
|---|---|---|---|
| 1. Laptop hotspot | Always, even if the venue Wi-Fi blocks devices from seeing each other | Join the laptop's hotspot | In-app pop-ups only |
| 2. Same Wi-Fi | Venue or phone Wi-Fi that lets devices talk to each other | Same Wi-Fi as the laptop | In-app pop-ups only |
| 3. Public https link | The laptop has internet | Any network, mobile data too | Yes, and "Add to Home screen" installs it as an app |

Phone browsers allow system notifications and the offline app only on https. Over the http address (ways 1 and 2) everything else works: login, Try the demo, alerts with in-app pop-ups, the map, trends and the AI summary.

## Step 1. Start the server for phones (all ways)

From the `platform` folder, in PowerShell:

```powershell
$env:NN_HOST = "0.0.0.0"; .venv\Scripts\python run.py
```

`0.0.0.0` means "listen on the network", not only on this laptop. Windows Firewall already allows Python on private and public networks on this laptop. If Windows asks, press **Allow access**.

## Step 2. Show the QR code

In a second PowerShell window, from the `platform` folder:

```powershell
python phone.py
```

It prints each address the phones can use, checks that the server answers there, and opens `phone-qr.html` with a big QR code for each. Put that page on the projector or turn the laptop around. Judges scan with the camera app.

## Way 1. Laptop hotspot (recommended at the venue)

1. Windows Settings, Network & internet, **Mobile hotspot**: turn it on. Note the network name and password shown there.
2. Judges join that Wi-Fi on their phones.
3. Run `python phone.py`. Use the code labelled **Laptop hotspot** (address `http://192.168.137.1:8000`).

The laptop keeps its own internet (venue Wi-Fi or a phone's USB tethering) and shares it, so the AI summary still works. Up to 8 phones can join a Windows hotspot.

## Way 2. Same Wi-Fi

1. Laptop and phones on the same Wi-Fi.
2. Run `python phone.py`. Use the code labelled **Same Wi-Fi** (on this laptop today: `http://192.168.1.6:8000`; the address changes with the network, so always read it from `phone.py`).

If a phone shows "site can't be reached", the Wi-Fi isolates devices (common at colleges and hotels). Switch to way 1.

## Way 3. Public https link (any network)

A Cloudflare quick tunnel gives a temporary `https://....trycloudflare.com` address that forwards to your laptop. No account is needed. Install it once:

```powershell
winget install --id Cloudflare.cloudflared
```

Start the server this way instead of step 1 (the proxy setting counts each phone separately for login limits), then start the tunnel in a second window:

```powershell
$env:NN_HOST = "0.0.0.0"; $env:NN_TRUST_PROXY = "1"; .venv\Scripts\python run.py
```

```powershell
cloudflared tunnel --url http://localhost:8000
```

Copy the `https://....trycloudflare.com` line it prints, then:

```powershell
python phone.py --url https://PASTE-THE-ADDRESS.trycloudflare.com
```

Anyone with the link can open the app while the tunnel runs, so close the tunnel (Ctrl+C) after judging. The address changes every time. On https the BenchTwin bridge also sends directly, with no relay window.

## Phone notifications, vibration and cancelling a mistake

**Notifications that arrive when Swasya is closed** (Web Push). Open Swasya on the https link (way 3), log in, then
either press **Turn on alerts** on the dashboard or go to **Account**, **Alerts on this phone**, **Turn on**. Allow
notifications when the phone asks. A test notification arrives at once. From then on every SOS and urgent (red) alert
for the elders you follow arrives as a phone notification, with vibration, even when the app is closed or the phone is
locked. An SOS stays on the lock screen until someone taps it.

| Phone | Works |
|---|---|
| Android, Chrome or Edge | Notifications, vibration, sound in the app |
| iPhone, Safari (iOS 16.4 or newer) | Notifications after **Add to Home Screen** and opening Swasya from that icon. iPhones do not allow vibration from web apps. |
| Any phone on the http address (ways 1 and 2) | Pop-up, alarm sound and vibration (Android) while Swasya is open; no notifications when closed |

**Vibration and sound** are on by default. Each can be turned off on **Account**, **Alerts on this phone** (saved on
that phone only).

**Raised by mistake.** If the elder pressed SOS by accident, or a fall was not a fall, any guardian can cancel it:

- on the alert pop-up in the app: **Raised by mistake**;
- on the phone notification: the **Raised by mistake** button;
- in the elder's **Alerts** tab.

Every family member's alarm and vibration stops, their notification changes to "Cancelled", and the alert stays in
the history marked "Cancelled: raised by mistake". **Stop alarm** only silences your own phone and keeps the alert
open. **I've seen it** stops everyone's alarm and says who is handling it.

## What the judges do on the phone

1. Scan the QR code (or type the address into Chrome or Safari).
2. Press **Try the demo** (about 5 seconds).
3. Open **Shankar**: a fall with no response, night wandering, the AI message and the map.
4. Open **Lakshmi**: the slow heart-strain pattern, broken sleep, and the **This week** AI summary.
5. Change the language at the top, for example to Kannada.
6. Optional on https: browser menu, **Add to Home screen**.

Each judge's copy is private, so a live event you trigger does not reach their copies. Show the live part on the projector: the BenchTwin band connected to your own account ([11-LIVE-DEMO-BENCHTWIN.md](11-LIVE-DEMO-BENCHTWIN.md)). The judges' phones already hold a fall, wandering and a slow heart-strain story to explore.

## Checklist before the judges arrive

- [ ] Server started with `NN_HOST=0.0.0.0` (step 1).
- [ ] `python phone.py` says **server OK** for the address you will use.
- [ ] One test phone has scanned the code and pressed Try the demo.
- [ ] Laptop on charger, sleep turned off (Settings, System, Power).
- [ ] After judging: stop the tunnel and the hotspot.

## Troubleshooting

| Problem | Fix |
|---|---|
| Phone: "site can't be reached" | Server not started with `NN_HOST=0.0.0.0`, phone on a different network, or the Wi-Fi isolates devices. Use the hotspot (way 1). |
| `phone.py` says "server not reachable yet" | Start the server first (step 1), then run `phone.py` again. |
| Phone opens but shows an old page | Pull down to refresh. |
| "Too many demo accounts right now" | More than 40 guest copies in an hour. Wait a few minutes, or log in with `demo@example.com` / `demo-pass-2026`. |
| "Too many failed attempts" for everyone on the tunnel | Start the server with `NN_TRUST_PROXY=1` (way 3). |
| QR page says "Install segno" | `pip install segno`, or type the printed address. |
