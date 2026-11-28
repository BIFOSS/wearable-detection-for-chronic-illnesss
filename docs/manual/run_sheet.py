"""Builds docs/manual/Swasya_Run_Sheet.pdf: the 2-page card for demo day (start command, BenchTwin, events, phones).

    python docs/manual/run_sheet.py
"""
import os
import subprocess

from build_manual import BROWSERS, CSS, HERE, PULSE_ICON

FOOT = "Swasya run sheet. Team B4ARC, Bearys Institute of Technology"


def cmd(text):
    return f'<div class="cmd">{text}</div>'


def step(n, title, body):
    return f'<div class="step"><span class="num">{n}</span><div><b>{title}</b>{body}</div></div>'


EXTRA = """
.cmd { font-family: Consolas, "Cascadia Mono", monospace; font-size:9.6pt; background:#15151c; color:#e9e4ff;
       padding:3mm 4mm; border-radius:2.5mm; margin:1.5mm 0 3mm; white-space:pre-wrap; word-break:break-all; }
.hero { background: linear-gradient(120deg, #6a1fd6, #26094f); color:#fff; border-radius:4mm; padding:6mm 7mm; margin-bottom:5mm; }
.hero h1 { color:#fff; margin:0 0 1mm; font-size:21pt; }
.hero p { margin:0; opacity:.92; }
.logo { display:flex; align-items:center; gap:2.5mm; font-weight:700; margin-bottom:3mm; }
.logo i { width:8mm; height:8mm; border-radius:2mm; background:#fff; display:inline-flex; align-items:center; justify-content:center; }
.step b { margin-bottom:.6mm; }
section.page h2 { margin:5mm 0 2mm; }
.cmd + p, p { margin-bottom:2.2mm; }
"""

EVENTS = [
    ("Fall, no response", "GY-87: Gravity felt 0 g, at once 3 g, then 1 g with Tilt 90°. Do not press the button. Wait 30 s.", "SOS: Fall detected - no response"),
    ("Fall, wearer OK", "Same fall, then click the button within 30 s.", "No alert"),
    ("SOS button", "Hold the button for 2 s.", "SOS: SOS button pressed"),
    ("Leaves home", "NEO-6M GPS Lat 12.9746 (about 331 m). Wait 30 s.", "Red: Left the safe zone + map"),
    ("Low oxygen", "Speed 10×. SpO2 knob 25 % (85 %). Wait about 12 s.", "Red: Low oxygen for 2 minutes"),
    ("Abnormal pulse", "Speed 10×. Keep still. Pulse knob 75 % (130 bpm). Wait about 12 s.", "Red: Abnormal resting pulse"),
    ("High temperature", "Terminal: <code>python simulate.py event fever --elder Ramesh</code> (BenchTwin's sensor stays at 22 °C)", "Yellow: High skin temperature"),
]


def build():
    p1 = f"""<section class="page">
<div class="hero"><div class="logo"><i>{PULSE_ICON}</i> Swasya</div><h1>Demo day run sheet</h1>
<p>One command starts everything. Then connect the BenchTwin band and trigger the events.</p></div>
<h2 style="margin-top:0">1. Start everything (one command)</h2>
<p>Open PowerShell in the project folder <code>wtach-health-care</code> and run:</p>
{cmd("powershell -ExecutionPolicy Bypass -File .\\start.ps1")}
<p>It checks Python and the packages, makes <code>platform\\.env</code> if missing, trains the shared model if missing, seeds fresh demo data,
starts the server in its own window (reachable from phones), and opens the app, the BenchTwin band and the phone QR page.</p>
<table><tr><th>Option</th><th>Use it when</th></tr>
<tr><td style="white-space:nowrap"><code>-NoSeed</code></td><td>You want to keep the current demo data (no fresh 3 weeks).</td></tr>
<tr><td style="white-space:nowrap"><code>-Tunnel</code></td><td>Judges should open it on mobile data: a public https link through Cloudflare (install once: <code>winget install --id Cloudflare.cloudflared</code>).</td></tr></table>
<div class="note">The AI wording needs <code>OPENROUTER_API_KEY</code> in <code>platform\\.env</code>. Without it, alerts and summaries still work with plain template text.</div>
<h2>2. Connect the BenchTwin band to the app</h2>
<div class="steps">
{step(1, "Make an elder for the band.", ' In the app press "Add elder": name <code>BenchTwin Amma</code>, home latitude <code>12.9716</code>, longitude <code>77.5946</code>, safe zone 200 m.')}
{step(2, "Copy the bridge code.", ' Open the elder, then "Family & device", then "BenchTwin simulator", and copy the code.')}
{step(3, "Start the band.", " In the BenchTwin tab press Simulate. The bridge (step 4) sets the GPS to the elder's home from the app by itself; the Serial monitor shows <code>[HOME] set to ...</code>.")}
{step(4, "Paste the bridge.", " Press F12, open Console, paste the code, press Enter. A small Swasya bridge panel appears.")}
{step(5, "Open the live window.", ' Click "Connect through a window", allow pop-ups. Put the Swasya live window beside BenchTwin and press "Turn on alarm sound" once.')}
{step(6, "Keep BenchTwin in front.", " BenchTwin pauses while its tab is hidden. Watch the live window (status, alerts, alarm), or open the app in a separate window side by side.")}
</div>
<div class="foot"><span>{FOOT}</span><span>1</span></div></section>"""
    rows = "".join(f"<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td></tr>" for a, b, c in EVENTS)
    p2 = f"""<section class="page">
<h2 style="margin-top:0">3. Trigger the events (band connected)</h2>
<table class="tight"><tr><th style="width:18%">Event</th><th>Do this in BenchTwin</th><th style="width:30%">The app shows</th></tr>{rows}</table>
<p>After each event open the elder's Overview: the alert banner with the AI family message, the AI review card (risk, reasons, what to check)
and the <b>Today so far</b> summary with a timeline of the events. Change the language at the top to see it in Kannada or Hindi.</p>
<h2>4. Judges on their phones</h2>
<p>Turn on Windows <b>Mobile hotspot</b> (safest at a venue) or use the same Wi-Fi. The QR page opened by the start command shows a code for each address.
Judges scan it and press <b>Try the demo</b>: each gets a private copy with three demo elders. To show the page again:</p>
{cmd("cd platform; .venv\\Scripts\\python phone.py")}
<h2>5. Without BenchTwin (backup)</h2>
<p>From the <code>platform</code> folder, each command sends one band event for the demo elder Ramesh (log in as <code>demo@example.com</code> / <code>demo-pass-2026</code>):</p>
{cmd(".venv\\Scripts\\python simulate.py event fall --elder Ramesh")}
<p>Other events: <code>sos</code>, <code>wander</code>, <code>lowspo2</code>, <code>pulse</code>, <code>fever</code>.</p>
<h2>6. Stop</h2>
<p>Close the <b>Swasya server</b> window (and the <b>Swasya tunnel</b> window if you used <code>-Tunnel</code>). Turn off the hotspot.</p>
<table class="tight"><tr><th>Problem</th><th>Fix</th></tr>
<tr><td>"Port 8000 is already in use"</td><td>A server is already running: close the old Swasya server window, or use that one.</td></tr>
<tr><td>Scripts are disabled on this system</td><td>Use the command exactly as written: <code>-ExecutionPolicy Bypass</code> allows this one script.</td></tr>
<tr><td>No readings from BenchTwin</td><td>The relay window was closed: click "Connect through a window" again.</td></tr>
<tr><td>Distance from home is thousands of km</td><td>Set GPS Lat and Lng, then type <code>HOME</code>.</td></tr>
<tr><td>Phone: "site can't be reached"</td><td>Phone on another network or venue Wi-Fi isolates devices: use the laptop hotspot.</td></tr></table>
<p class="muted" style="font-size:8.4pt;margin:0">Full guides: docs/11-LIVE-DEMO-BENCHTWIN.md, docs/12-OPEN-ON-PHONE.md and the user manual (English, Kannada, Hindi) in docs/manual.</p>
<div class="foot"><span>{FOOT}</span><span>2</span></div></section>"""
    css = CSS.replace("FONT", '"Segoe UI", "Nirmala UI", sans-serif') + EXTRA
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Swasya run sheet</title><style>{css}</style></head><body>{p1}{p2}</body></html>'


def main():
    html = os.path.join(HERE, "Swasya_Run_Sheet.html")
    pdf = os.path.join(HERE, "Swasya_Run_Sheet.pdf")
    with open(html, "w", encoding="utf-8", newline="\n") as f:
        f.write(build())
    browser = next(b for b in BROWSERS if b and os.path.exists(b))
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                    "file:///" + html.replace("\\", "/")], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    print(os.path.getsize(pdf) // 1024, "KB", pdf)


if __name__ == "__main__":
    main()
