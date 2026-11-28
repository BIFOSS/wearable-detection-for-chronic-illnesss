"""Builds the Swasya user manual as three PDFs (English, Kannada, Hindi).

    python docs/manual/build_manual.py

Writes docs/manual/Swasya_Manual_<EN|KN|HI>.html and .pdf. The PDF is printed by Microsoft Edge (or Chrome)
in headless mode, because Kannada and Devanagari need a real text shaper; Windows' Nirmala UI font has both.
"""
import os
import shutil
import subprocess
import sys

from content import LANGS  # noqa: E402  (texts for each language)

HERE = os.path.dirname(os.path.abspath(__file__))
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            shutil.which("msedge") or "", shutil.which("chrome") or "", shutil.which("chromium") or ""]

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
:root { --brand:#6a1fd6; --deep:#26094f; --soft:#f2ebfe; --ink:#1b1b22; --muted:#5f5f6e; --line:#e4e1ee;
        --green:#2e7d32; --yellow:#e0a100; --red:#c62828; --sos:#8e0000; --teal:#00796b; --paper:#ffffff; }
html, body { margin:0; padding:0; background:#fff; }
body { font-family: FONT; color: var(--ink); font-size: 10.4pt; line-height: 1.5; }
.page { width:210mm; height:297mm; padding:15mm 16mm 16mm; position:relative; overflow:hidden; page-break-after:always; }
.page:last-child { page-break-after:auto; }
.foot { position:absolute; left:16mm; right:16mm; bottom:8mm; display:flex; justify-content:space-between;
        font-size:8pt; color:var(--muted); border-top:1px solid var(--line); padding-top:2.5mm; }
h1 { font-size:22pt; line-height:1.2; margin:0 0 2mm; color:var(--deep); }
h2 { font-size:13pt; margin:6mm 0 2.5mm; color:var(--deep); }
h3 { font-size:11pt; margin:4mm 0 1.5mm; color:var(--brand); }
p { margin:0 0 2.6mm; }
.kicker { font-size:9pt; font-weight:700; letter-spacing:.08em; color:var(--brand); text-transform:uppercase; margin-bottom:1.5mm; }
.lead { font-size:11.5pt; color:#33334a; margin-bottom:5mm; }
.muted { color:var(--muted); }
code, .mono { font-family: Consolas, "Cascadia Mono", monospace; font-size:8.6pt; background:#f3f2f8; padding:0 3px; border-radius:3px; }
table { width:100%; border-collapse:collapse; font-size:9pt; margin:2mm 0 4mm; }
th { text-align:left; background:var(--deep); color:#fff; font-weight:600; padding:2mm 2.2mm; }
td { padding:1.8mm 2.2mm; border-bottom:1px solid var(--line); vertical-align:top; }
tr:nth-child(even) td { background:#faf8ff; }
.tight td, .tight th { padding:1.4mm 1.6mm; font-size:8.3pt; line-height:1.35; }
.tight code { font-size:7.6pt; }
.num { display:inline-flex; width:7mm; height:7mm; border-radius:50%; background:var(--brand); color:#fff;
       align-items:center; justify-content:center; font-weight:700; font-size:10pt; flex:none; }
.steps { display:flex; flex-direction:column; gap:3mm; }
.step { display:flex; gap:3.5mm; align-items:flex-start; }
.step b { display:block; color:var(--deep); }
.box { border:1px solid var(--line); border-radius:4mm; padding:4mm 5mm; background:#fcfbff; margin:3mm 0; }
.note { border-left:3px solid var(--brand); background:var(--soft); padding:3mm 4mm; border-radius:0 3mm 3mm 0; margin:3mm 0; font-size:9.6pt; }
.warn { border-left:3px solid var(--red); background:#fdecec; padding:3mm 4mm; border-radius:0 3mm 3mm 0; margin:3mm 0; font-size:9.6pt; }
.cols { display:flex; gap:7mm; }
.cols > div { flex:1; min-width:0; }
.phone { width:64mm; border:2.2mm solid #15151c; border-radius:7mm; overflow:hidden; background:#fff; box-shadow:0 2mm 6mm rgba(30,10,70,.18); }
.phone img { display:block; width:100%; }
.cap { font-size:8.6pt; color:var(--muted); margin-top:2mm; text-align:center; }
.chip { display:inline-block; white-space:nowrap; padding:.4mm 2.4mm; border-radius:2mm; font-size:8.4pt; font-weight:700; color:#fff; }
.c-green { background:var(--green); } .c-yellow { background:var(--yellow); color:#222; } .c-red { background:var(--red); } .c-sos { background:var(--sos); }
.flow { display:flex; align-items:stretch; gap:2mm; margin:4mm 0; }
.flow .n { flex:1; border-radius:3.5mm; padding:3.5mm; background:var(--soft); border:1px solid #e0d2fb; }
.flow .n.dark { background:var(--deep); color:#fff; border-color:var(--deep); }
.flow .n b { display:block; font-size:10.5pt; margin-bottom:1mm; }
.flow .n span { font-size:8.6pt; line-height:1.35; display:block; }
.flow .arr { align-self:center; color:var(--brand); font-size:14pt; flex:none; }
.grid2 { display:grid; grid-template-columns:1fr 1fr; gap:3.5mm; }
.card { border:1px solid var(--line); border-radius:3.5mm; padding:3.5mm 4mm; background:#fff; }
.card b { color:var(--deep); }
.toc { columns:2; column-gap:10mm; margin:3mm 0 0; padding:0; list-style:none; }
.toc li { padding:1.6mm 0; border-bottom:1px dotted #d8d4e6; break-inside:avoid; display:flex; justify-content:space-between; }
/* cover */
.cover { background: radial-gradient(120% 80% at 80% 10%, #8b45f0 0%, #5a18c4 40%, #26094f 100%); color:#fff; padding:22mm 18mm; }
.cover h1 { color:#fff; font-size:34pt; margin-top:20mm; }
.cover .sub { font-size:14pt; opacity:.93; max-width:150mm; }
.cover .lang { display:inline-block; margin-top:6mm; padding:1.5mm 4mm; border:1px solid rgba(255,255,255,.5); border-radius:10mm; font-size:10pt; }
.cover .meta { position:absolute; left:18mm; right:18mm; bottom:18mm; font-size:9.8pt; opacity:.92; line-height:1.6; }
.cover .logo { display:flex; align-items:center; gap:3mm; font-size:15pt; font-weight:700; }
.cover .logo i { width:10mm; height:10mm; border-radius:2.5mm; background:#fff; display:inline-flex; align-items:center; justify-content:center; }
.bandart { position:absolute; right:14mm; top:92mm; }
"""

PULSE_ICON = '<svg width="7mm" height="7mm" viewBox="0 0 24 24" fill="none" stroke="#6a1fd6" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l2-5 4 10 2-5h6"/></svg>'


def band_svg(t, width="78mm"):
    """Top view of the next band, labels in the manual's language."""
    return f"""<svg width="{width}" viewBox="0 0 300 330" xmlns="http://www.w3.org/2000/svg" font-family="inherit">
  <rect x="105" y="0" width="90" height="330" rx="30" fill="#3a1677" opacity=".55"/>
  <rect x="62" y="85" width="176" height="160" rx="58" fill="#15151c"/>
  <rect x="74" y="97" width="152" height="136" rx="50" fill="#22222d"/>
  <circle cx="150" cy="165" r="44" fill="none" stroke="#8b45f0" stroke-width="6" stroke-dasharray="14 9"/>
  <circle cx="150" cy="165" r="27" fill="#2d2d3a"/>
  <rect x="236" y="140" width="16" height="50" rx="6" fill="#ff5252"/>
  <circle cx="96" cy="165" r="9" fill="#4dd0e1"/>
  <circle cx="204" cy="165" r="9" fill="#f4b740"/>
  <text x="150" y="171" text-anchor="middle" font-size="14" fill="#fff" font-weight="700">SOS</text>
</svg>"""


def pins_html(t):
    left = [("GY-87", t["pin_imu"], "SDA D21, SCL D22"), ("NEO-6M GPS", t["pin_gps"], "TX to RX2 (GPIO16)"),
            (t["part_buzzer"], t["pin_buzzer"], "I/O D25")]
    right = [(t["part_pulse"], t["pin_pulse"], "OUT D34"), (t["part_spo2"], t["pin_spo2"], "OUT D35"),
             ("DS18B20", t["pin_temp"], "DQ D15"), (t["part_button"], t["pin_button"], "D4 + GND")]

    def col(items):
        return "".join(f'<div class="card" style="margin-bottom:2.5mm"><b>{n}</b><br><span class="muted" style="font-size:8.6pt">{j}</span>'
                       f'<br><code>{p}</code></div>' for n, j, p in items)
    return f"""<div style="display:flex;gap:4mm;align-items:center;margin:3mm 0">
  <div style="flex:1">{col(left)}</div>
  <div style="flex:none;width:44mm;height:74mm;border-radius:4mm;background:#15151c;color:#fff;display:flex;flex-direction:column;
       align-items:center;justify-content:center;text-align:center;padding:3mm">
     <div style="font-size:15pt;font-weight:800">ESP32</div><div style="font-size:8.6pt;opacity:.8">DevKit V1</div>
     <div style="font-size:8.4pt;margin-top:4mm;opacity:.9">{t["pin_power"]}</div></div>
  <div style="flex:1">{col(right)}</div></div>"""


def page(body, n, t, cls=""):
    return f'<section class="page {cls}">{body}<div class="foot"><span>{t["foot"]}</span><span>{n}</span></div></section>'


def build(code, t):
    P = []
    # 1 cover -------------------------------------------------------------
    P.append(f"""<section class="page cover">
  <div class="logo"><i>{PULSE_ICON}</i> Swasya</div>
  <h1>{t["cover_title"]}</h1>
  <div class="sub">{t["cover_sub"]}</div>
  <div class="lang">{t["cover_lang"]}</div>
  <div class="bandart">{band_svg(t, "70mm")}</div>
  <div class="meta">{t["cover_meta"]}</div>
</section>""")
    # 2 welcome + how it works --------------------------------------------
    flow = "".join((f'<div class="n{" dark" if i == 0 else ""}"><b>{a}</b><span>{b}</span></div>'
                    + ('<div class="arr">&#9656;</div>' if i < 3 else "")) for i, (a, b) in enumerate(t["flow"]))
    toc = "".join(f"<li><span>{a}</span><span>{b}</span></li>" for a, b in t["toc"])
    P.append(page(f"""<div class="kicker">{t["k_welcome"]}</div><h1>{t["welcome_h"]}</h1>
  <p class="lead">{t["welcome_lead"]}</p>
  <h2>{t["how_h"]}</h2><div class="flow">{flow}</div>
  <p>{t["how_p"]}</p>
  <div class="grid2">{"".join(f'<div class="card"><b>{a}</b><br>{b}</div>' for a, b in t["two_parts"])}</div>
  <h2>{t["toc_h"]}</h2><ul class="toc">{toc}</ul>""", 2, t))
    # 3 first time --------------------------------------------------------
    steps = "".join(f'<div class="step"><span class="num">{i + 1}</span><div><b>{a}</b>{b}</div></div>' for i, (a, b) in enumerate(t["start_steps"]))
    P.append(page(f"""<div class="kicker">{t["k_start"]}</div><h1>{t["start_h"]}</h1>
  <p class="lead">{t["start_lead"]}</p>
  <div class="cols"><div><div class="steps">{steps}</div></div>
  <div style="flex:none;width:66mm"><div class="phone"><img src="img/login_en.jpg"></div><div class="cap">{t["cap_login"]}</div></div></div>
  <div class="note">{t["start_note"]}</div>""", 3, t))
    # 4 reading the screen -------------------------------------------------
    rows = "".join(f'<tr><td><span class="chip {c}">{a}</span></td><td>{b}</td><td>{d}</td></tr>' for c, a, b, d in t["levels"])
    P.append(page(f"""<div class="kicker">{t["k_screen"]}</div><h1>{t["screen_h"]}</h1>
  <p class="lead">{t["screen_lead"]}</p>
  <table><tr><th>{t["th_level"]}</th><th>{t["th_means"]}</th><th>{t["th_do"]}</th></tr>{rows}</table>
  <div class="cols" style="gap:9mm;align-items:flex-start">
    <div style="flex:none;width:66mm"><div class="phone"><img src="img/alert_en.jpg"></div><div class="cap">{t["cap_alert"]}</div></div>
    <div><h3>{t["screen_parts_h"]}</h3>{"".join(f'<p><b>{a}</b> {b}</p>' for a, b in t["screen_parts"])}</div></div>""", 4, t))
    # 5 AI summary ---------------------------------------------------------
    P.append(page(f"""<div class="kicker">{t["k_ai"]}</div><h1>{t["ai_h"]}</h1>
  <p class="lead">{t["ai_lead"]}</p>
  <div class="cols" style="gap:9mm;align-items:flex-start">
    <div style="flex:none;width:66mm"><div class="phone"><img src="img/today_{code.lower()}.jpg"></div><div class="cap">{t["cap_today"]}</div></div>
    <div><h3>{t["ai_three_h"]}</h3>{"".join(f'<div class="card" style="margin-bottom:2.5mm"><b>{a}</b><br>{b}</div>' for a, b in t["ai_three"])}
      <h3>{t["ai_checks_h"]}</h3><div class="steps">{"".join(f'<div class="step"><span class="num">{i + 1}</span><div>{x}</div></div>' for i, x in enumerate(t["ai_checks"]))}</div></div></div>
  <div class="note">{t["ai_note"]}</div>""", 5, t))
    # 6 prototype hardware --------------------------------------------------
    parts = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in t["parts"])
    P.append(page(f"""<div class="kicker">{t["k_proto"]}</div><h1>{t["proto_h"]}</h1>
  <p class="lead">{t["proto_lead"]}</p>
  <table><tr><th>{t["th_part"]}</th><th>{t["th_job"]}</th><th>{t["th_real"]}</th></tr>{parts}</table>
  <h2>{t["pins_h"]}</h2>{pins_html(t)}
  <p class="muted" style="font-size:9pt">{t["pins_note"]}</p>""", 6, t))
    # 7 controls + connect ---------------------------------------------------
    ctl = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in t["controls"])
    con = "".join(f'<div class="step"><span class="num">{i + 1}</span><div><b>{a}</b>{b}</div></div>' for i, (a, b) in enumerate(t["connect_steps"]))
    P.append(page(f"""<div class="kicker">{t["k_proto"]}</div><h1>{t["ctl_h"]}</h1>
  <table><tr><th>{t["th_action"]}</th><th>{t["th_result"]}</th></tr>{ctl}</table>
  <h2>{t["line_h"]}</h2><p>{t["line_p"]}</p>
  <p><code>NN2,A41F,128,76,97,22.0,0,12.971600,77.594600,3,0;</code></p>
  <p class="muted" style="font-size:9pt">{t["line_fields"]}</p>
  <h2>{t["connect_h"]}</h2><div class="steps">{con}</div>""", 7, t))
    # 8 test data table -----------------------------------------------------
    tr = "".join(f"<tr><td><b>{i + 1}</b></td><td><b>{a}</b></td><td>{b}</td><td>{c}</td><td>{d}</td><td style='text-align:center'><b>{e}</b></td></tr>"
                 for i, (a, b, c, d, e) in enumerate(t["tests"]))
    P.append(page(f"""<div class="kicker">{t["k_test"]}</div><h1>{t["test_h"]}</h1>
  <p>{t["test_lead"]}</p>
  <table class="tight"><tr><th>#</th><th style="width:17%">{t["th_test"]}</th><th style="width:30%">{t["th_set"]}</th><th style="width:25%">{t["th_band"]}</th>
  <th style="width:21%">{t["th_app"]}</th><th>{t["th_code"]}</th></tr>{tr}</table>
  <p class="muted" style="font-size:8.6pt">{t["test_foot"]}</p>""", 8, t))
    # 9 knob table + terminal tests ------------------------------------------
    knob = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in t["knobs"])
    term = "".join(f"<tr><td><code>{a}</code></td><td>{b}</td></tr>" for a, b in t["terminal"])
    P.append(page(f"""<div class="kicker">{t["k_test"]}</div><h1>{t["knob_h"]}</h1>
  <p>{t["knob_lead"]}</p>
  <table><tr><th>{t["th_knob"]}</th><th>{t["th_value"]}</th><th>{t["th_effect"]}</th></tr>{knob}</table>
  <h2>{t["term_h"]}</h2><p>{t["term_lead"]}</p>
  <table><tr><th>{t["th_cmd"]}</th><th>{t["th_app"]}</th></tr>{term}</table>
  <div class="box"><b>{t["verified_h"]}</b><br>{t["verified_p"]}</div>""", 9, t))
    # 10 next band ------------------------------------------------------------
    feats = "".join(f'<div class="card"><b>{a}</b><br><span style="font-size:9pt">{b}</span></div>' for a, b in t["next_feats"])
    legend = "".join(f'<p style="margin:0 0 1.8mm"><span class="chip" style="background:{c}">&nbsp;</span> {x}</p>' for c, x in t["band_legend"])
    P.append(page(f"""<div class="kicker">{t["k_next"]}</div><h1>{t["next_h"]}</h1>
  <p class="lead">{t["next_lead"]}</p>
  <div class="cols" style="align-items:center"><div style="flex:none;width:66mm">{band_svg(t, "62mm")}</div><div>{legend}</div></div>
  <div class="grid2" style="margin-top:4mm">{feats}</div>""", 10, t))
    # 11 next band: models + daily use --------------------------------------
    models = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in t["models"])
    use = "".join(f'<div class="step"><span class="num">{i + 1}</span><div><b>{a}</b>{b}</div></div>' for i, (a, b) in enumerate(t["use_steps"]))
    P.append(page(f"""<div class="kicker">{t["k_next"]}</div><h1>{t["models_h"]}</h1>
  <table><tr><th></th><th>Swasya Lite</th><th>Swasya Care</th></tr>{models}</table>
  <p class="muted" style="font-size:8.8pt">{t["models_note"]}</p>
  <h2>{t["use_h"]}</h2><div class="steps">{use}</div>""", 11, t))
    # 12 concept + safety + help ----------------------------------------------
    trouble = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in t["trouble"])
    P.append(page(f"""<div class="kicker">{t["k_next"]}</div><h1>{t["concept_h"]}</h1>
  <p>{t["concept_p"]}</p>
  <div class="grid2">{"".join(f'<div class="card"><b>{a}</b><br><span style="font-size:9pt">{b}</span></div>' for a, b in t["concept"])}</div>
  <h2>{t["trouble_h"]}</h2>
  <table><tr><th>{t["th_problem"]}</th><th>{t["th_fix"]}</th></tr>{trouble}</table>
  <div class="warn">{t["safety"]}</div>""", 12, t))
    font = ('"Nirmala UI", "Segoe UI", sans-serif' if code in ("KN", "HI") else '"Segoe UI", "Nirmala UI", sans-serif')
    return (f'<!doctype html><html lang="{t["html_lang"]}"><head><meta charset="utf-8"><title>Swasya manual {code}</title>'
            f'<style>{CSS.replace("FONT", font)}{"" if code == "EN" else ".kicker{letter-spacing:0;text-transform:none}"}</style></head><body>{"".join(P)}</body></html>')


def main():
    browser = next((b for b in BROWSERS if b and os.path.exists(b)), None)
    for code, t in LANGS.items():
        html = os.path.join(HERE, f"Swasya_Manual_{code}.html")
        pdf = os.path.join(HERE, f"Swasya_Manual_{code}.pdf")
        with open(html, "w", encoding="utf-8", newline="\n") as f:
            f.write(build(code, t))
        if not browser:
            print("No Edge or Chrome found: open the HTML and print to PDF.", html)
            continue
        subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--print-to-pdf-no-header",
                        f"--print-to-pdf={pdf}", "file:///" + html.replace("\\", "/")], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        print(code, os.path.getsize(pdf) // 1024, "KB", pdf)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    main()
