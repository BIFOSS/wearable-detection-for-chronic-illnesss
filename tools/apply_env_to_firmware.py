"""Copy the hardware (HW_*) settings from platform/.env into the Arduino sketch.

  python tools/apply_env_to_firmware.py            # writes firmware/nammanaadi/nammanaadi.ino
  python tools/apply_env_to_firmware.py --check    # only shows what would change

Only the values of the #define lines in sections 1 and 2 of the sketch change. Pins are wiring,
so they stay in the sketch (see docs/08-SOFTWARE-AND-HARDWARE.md for the pin map).
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = os.path.join(ROOT, "platform", ".env")
INO = os.path.join(ROOT, "firmware", "nammanaadi", "nammanaadi.ino")

# .env key -> (#define name, kind)   kind: int | float | text | flag
MAP = {
    "HW_SIM_BENCH": ("SIM_BENCH", "flag"),
    "HW_UPLOAD_MIN": ("UPLOAD_MIN", "int"),
    "HW_BRIDGE_SECONDS": ("BRIDGE_SECONDS", "int"),
    "HW_DEVICE_NAME": ("DEVICE_NAME", "text"),
    "HW_PAIR_PIN": ("PAIR_PIN", "text"),
    "HW_APN": ("APN", "text"),
    "HW_CLOUD_URL": ("CLOUD_URL", "text"),
    "HW_DEVICE_KEY": ("TS_WRITE_KEY", "text"),
    "HW_RADIUS_M": ("DEFAULT_RADIUS_M", "int"),
    "HW_STEP_K": ("STEP_K", "float"),
    "HW_MAG_DECL_DEG": ("MAG_DECL_DEG", "float"),
    "HW_FEVER_SKIN_C": ("FEVER_SKIN_C", "float"),
}


def read_env(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = (x.strip() for x in line.split("=", 1))
            if " #" in v and not v.startswith(('"', "'")):
                v = v.split(" #", 1)[0].strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            out[k] = v
    return out


def literal(value, kind, key):
    if kind == "flag":
        if value not in ("0", "1"):
            sys.exit(f"{key} must be 0 or 1")
        return value
    if kind == "int":
        if not re.fullmatch(r"-?\d+", value):
            sys.exit(f"{key} must be a whole number")
        return value
    if kind == "float":
        if not re.fullmatch(r"-?\d+(\.\d+)?", value):
            sys.exit(f"{key} must be a number")
        return (value if "." in value else value + ".0") + "f"
    if '"' in value or "\\" in value:
        sys.exit(f"{key} must not contain quotes or backslashes")
    return f'"{value}"'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", default=ENV)
    ap.add_argument("--ino", default=INO)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    env = read_env(a.env)
    src = open(a.ino, encoding="utf-8", newline="").read()
    changes = []
    for key, (name, kind) in MAP.items():
        if key not in env or env[key] == "":
            continue
        lit = literal(env[key], kind, key)
        pattern = re.compile(rf'^(#define {name}\s+)("[^"]*"|\S+)(\s+//.*)?$', re.M)
        m = pattern.search(src)
        if not m:
            sys.exit(f"#define {name} not found in the sketch")
        old = m.group(2)
        if old != lit:
            # keep the column where the comment starts
            new_line = m.group(1) + lit + (" " * max(1, len(old) - len(lit) + 1) + m.group(3).lstrip() if m.group(3) else "")
            src = src[:m.start()] + new_line + src[m.end():]
            changes.append(f"{name}: {old} -> {lit}")
    if not changes:
        print("Firmware already matches .env.")
        return
    print("\n".join(changes))
    if a.check:
        print("(check only: nothing written)")
        return
    open(a.ino, "w", encoding="utf-8", newline="").write(src)
    print(f"Updated {os.path.relpath(a.ino, ROOT)}. Re-run BenchTwin's Check or the Arduino IDE compile.")


if __name__ == "__main__":
    main()
