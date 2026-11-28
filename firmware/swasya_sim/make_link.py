"""Rebuild the BenchTwin view-only link after changing the sketch or the wiring.

    python firmware/swasya_sim/make_link.py

Reads the project inside benchtwin-view-link.txt (BenchTwin's format: "z" + base64url of the raw-deflated
project JSON), puts swasya_sim.ino in as the code, makes sure every wire in WIRES exists, then writes the
new link to benchtwin-view-link.txt and the same wires and code to Swasya-band.benchtwin.json.
"""
import base64
import json
import os
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
LINK = os.path.join(HERE, "benchtwin-view-link.txt")
SKETCH = os.path.join(HERE, "swasya_sim.ino")
EXPORT = os.path.join(HERE, "Swasya-band.benchtwin.json")
# The active buzzer module is low-level triggered: it needs VCC powered (from 3V3, so a HIGH pin at 3.3 V
# keeps it quiet) and sounds while I/O is LOW. Without this wire it can never sound.
WIRES = [{"a": "u8|VCC", "b": "u1|3V3", "color": "#e53935"}]


def unpack(link):
    v = link.split("#view=", 1)[1].strip()
    assert v[0] == "z", "unknown link format"
    data = v[1:] + "=" * (-len(v[1:]) % 4)
    return json.loads(zlib.decompress(base64.urlsafe_b64decode(data), -15))


def pack(project):
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    raw = c.compress(json.dumps(project, ensure_ascii=False, separators=(",", ":")).encode()) + c.flush()
    return "https://benchtwin.com/#view=z" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def add_wires(wires):
    have = {(w["a"], w["b"]) for w in wires} | {(w["b"], w["a"]) for w in wires}
    for w in WIRES:
        if (w["a"], w["b"]) not in have:
            wires.append(dict(w))


def main():
    with open(LINK, encoding="utf-8") as f:
        project = unpack(f.read())
    with open(SKETCH, encoding="utf-8") as f:
        code = f.read()
    project["code"] = code
    add_wires(project["wires"])
    link = pack(project)
    assert unpack(link)["code"] == code
    with open(LINK, "w", encoding="utf-8", newline="\n") as f:
        f.write(link + "\n")
    with open(EXPORT, encoding="utf-8") as f:
        export = json.load(f)
    export["code"] = code
    add_wires(export["wires"])
    with open(EXPORT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(export, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"link {len(link)} chars, {len(project['wires'])} wires")


if __name__ == "__main__":
    main()
