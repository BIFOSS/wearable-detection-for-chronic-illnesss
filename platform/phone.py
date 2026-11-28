"""Open Swasya on phones: prints the addresses phones can use and shows a big QR code to scan.

  python phone.py                                   # same Wi-Fi or the laptop's hotspot (http)
  python phone.py --url https://xyz.trycloudflare.com   # a public https link from a tunnel

Start the server for phones first, in another window (listens on the network, not only this laptop):
  $env:NN_HOST = "0.0.0.0"; .venv\\Scripts\\python run.py

The QR page is written to phone-qr.html and opened in the browser. QR codes need the small `segno`
package (pip install segno); without it the addresses are still printed.
"""
import argparse
import html
import os
import socket
import subprocess
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("NN_PORT", "8000"))


def lan_addresses():
    """IPv4 addresses of this laptop that phones on the same network (or its hotspot) can reach."""
    found = set()
    try:
        out = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=10).stdout
        found |= {ln.split(":")[-1].strip() for ln in out.splitlines() if "IPv4" in ln}
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))                      # no packet is sent; this picks the main interface
        found.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return sorted(a for a in found if a and not a.startswith(("127.", "169.254.")))


def label(ip):
    if ip.startswith("192.168.137."):
        return "Laptop hotspot: judges join this laptop's Wi-Fi hotspot first"
    return "Same Wi-Fi: phones must be on the same Wi-Fi as this laptop"


def reachable(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/health", timeout=4) as r:
            return r.status == 200
    except Exception:
        return False


def qr_svg(url):
    try:
        import segno
    except ImportError:
        return None
    return segno.make(url, error="m").svg_inline(scale=9, dark="#26094f", light="#ffffff")


def page(entries):
    cards = []
    for url, note, ok in entries:
        svg = qr_svg(url)
        cards.append(f"""<div class="card"><h2>{html.escape(note)}</h2>
          {svg or '<p class="warn">Install segno for a QR code: pip install segno</p>'}
          <p class="url">{html.escape(url)}</p>
          <p class="{'ok' if ok else 'warn'}">{'Server answers at this address.' if ok else 'Server not answering here yet: start it with NN_HOST=0.0.0.0.'}</p></div>""")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Open Swasya on your phone</title>
<style>body{{font-family:"Segoe UI",sans-serif;background:#f5f3fb;color:#1b1b22;margin:0;padding:32px;text-align:center}}
h1{{color:#26094f;margin:0 0 6px}} .sub{{color:#5f5f6e;margin:0 0 24px;font-size:18px}}
.wrap{{display:flex;gap:24px;justify-content:center;flex-wrap:wrap}}
.card{{background:#fff;border-radius:18px;padding:22px 26px;box-shadow:0 6px 24px rgba(38,9,79,.12);max-width:420px}}
.card h2{{font-size:17px;color:#6a1fd6;margin:0 0 10px}} .url{{font:600 20px Consolas,monospace;word-break:break-all}}
.ok{{color:#2e7d32}} .warn{{color:#c62828}} ol{{text-align:left;display:inline-block;font-size:17px;line-height:1.7}}</style></head>
<body><h1>Open Swasya on your phone</h1><p class="sub">Scan with the phone camera, then press "Try the demo". No sign-up, nothing to install.</p>
<div class="wrap">{''.join(cards)}</div>
<ol><li>Scan the code (or type the address in Chrome or Safari).</li><li>Press <b>Try the demo</b>: you get your own private copy with three demo elders.</li>
<li>Open an elder to see alerts, trends, the map and the AI summary.</li><li>Optional: browser menu, <b>Add to Home screen</b>.</li></ol></body></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", help="a public https address, for example from a Cloudflare tunnel")
    a = ap.parse_args()
    urls = [(a.url.rstrip("/"), "Public link: works on any network, including mobile data")] if a.url else \
           [(f"http://{ip}:{PORT}", label(ip)) for ip in lan_addresses()]
    if not urls:
        print("No network address found. Connect to Wi-Fi or turn on the Windows mobile hotspot.")
        return
    entries = [(u, n, reachable(u)) for u, n in urls]
    for u, n, ok in entries:
        print(f"  {u:42} {n}  [{'server OK' if ok else 'server not reachable yet'}]")
    out = os.path.join(HERE, "phone-qr.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page(entries))
    print(f"\nQR page: {out}")
    webbrowser.open("file:///" + out.replace("\\", "/"))


if __name__ == "__main__":
    main()
