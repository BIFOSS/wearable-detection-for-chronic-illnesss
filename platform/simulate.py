"""Demo data for Swasya. ALL DATA IS SYNTHETIC.

  python simulate.py seed            # demo account + 3 elders with 21 days of history
  python simulate.py live            # stream live readings for the demo elders to a running server
  python simulate.py event fall --elder Ramesh   # send one device event (fall | sos | wander | lowspo2 | pulse | fever)

Personas (Bengaluru):
  Ramesh  72  hypertension            Jayanagar     stays normal
  Lakshmi 78  heart failure, diabetes Malleshwaram  last 4 days: resting pulse up, steps and SpO2 down
  Shankar 81  Alzheimer's             Indiranagar   3 night-time wandering episodes this week + a fall 20 min ago
"""
import argparse
import math
import secrets
import os
import sys
import time
import urllib.parse
import urllib.request

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import auth, db, engine  # noqa: E402

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-pass-2026"          # test credential for the local demo only
IST = 5.5 * 3600
STEP_S = 900
PERSONAS = [
    dict(name="Ramesh", age=72, sex="M", conditions="Hypertension", lat=12.9250, lon=77.5938, radius=500, story="normal"),
    dict(name="Lakshmi", age=78, sex="F", conditions="Heart failure|Diabetes", lat=13.0035, lon=77.5647, radius=300, story="hf"),
    dict(name="Shankar", age=81, sex="M", conditions="Alzheimer's / Dementia|Hypertension", lat=12.9784, lon=77.6408, radius=200, story="dementia"),
]


def offset(lat, lon, north_m, east_m):
    return lat + north_m / 110540, lon + east_m / (111320 * math.cos(math.radians(lat)))


def dist(lat1, lon1, lat2, lon2):
    x = (lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2)) * 111320
    y = (lat2 - lat1) * 110540
    return math.hypot(x, y)


def day_rows(p, rng, now, days=21):
    """One reading every 15 min: circadian pulse, sleep, two walks a day, persona story on top."""
    rows = []
    start = (now // STEP_S) * STEP_S - days * 86400
    for ts in range(int(start), int(now) - 60, STEP_S):
        h = ((ts + IST) % 86400) / 3600
        days_left = (now - ts) / 86400
        asleep = h >= 22.5 or h < 5.5
        walking = 7 <= h < 8 or 17 <= h < 18
        hr = 72 + 5 * math.sin(2 * math.pi * (h - 15) / 24) + rng.normal(0, 2.2) - (7 if asleep else 0)
        spo2 = 96.8 + rng.normal(0, 0.6) - (0.8 if asleep else 0)
        temp = 33.6 + rng.normal(0, 0.18) + (0.4 if asleep else 0)
        steps = 0 if asleep else max(0, rng.normal(450 if walking else 40, 60 if walking else 35))
        north = east = 0.0
        if walking:
            phase = (h % 1)
            reach = 0.8 * p["radius"] * math.sin(math.pi * phase)
            north, east = reach * 0.8, reach * 0.6
            hr += 18
        if p["story"] == "hf" and days_left < 4:
            k = 4 - days_left                                    # 0..4 days into the decline
            hr += 2.6 * k
            spo2 -= 0.55 * k
            steps *= max(0.35, 1 - 0.17 * k)
            if asleep and days_left < 2.5 and rng.random() < 0.35:
                steps = rng.integers(6, 30)                      # wakes breathless at night: broken sleep
        lat, lon = offset(p["lat"], p["lon"], north + rng.normal(0, 4), east + rng.normal(0, 4))
        d = dist(p["lat"], p["lon"], lat, lon)
        rows.append((ts, round(hr, 1), round(min(spo2, 100), 1), round(temp, 2), round(steps), lat, lon, d,
                     1 if d > p["radius"] else 0, "G"))
    if p["story"] == "dementia":
        rows += wander_episodes(p, rng, now)
        rows = [r for r in rows if not (now - 1500 <= r[0])]   # replace the last 25 min with the fall
        rows += fall_event(p, rng, now)
    return sorted(rows)


def wander_episodes(p, rng, now):
    """Three nights this week: leaves home ~02:00 IST, walks ~700 m, part of it without GPS."""
    out = []
    for nights_ago in (1, 3, 5):
        midnight_ist = ((now + IST) // 86400) * 86400 - IST - nights_ago * 86400
        t0 = int(midnight_ist + 2 * 3600 + rng.integers(0, 1200))
        for i in range(0, 13):                                  # 5-min points for one hour
            ts = t0 + i * 300
            frac = math.sin(math.pi * i / 12)
            lat, lon = offset(p["lat"], p["lon"], 700 * frac * 0.9, -700 * frac * 0.45 + 60 * math.sin(i))
            d = dist(p["lat"], p["lon"], lat, lon)
            pdr = 4 <= i <= 6                                   # under trees / between buildings
            out.append((ts, round(88 + rng.normal(0, 3), 1), round(96 + rng.normal(0, 0.5), 1), 32.4, 420, lat, lon, d,
                        (11 if pdr else 1) if d > p["radius"] / 2 else 0, "P" if pdr else "G"))
    return out


def fall_event(p, rng, now):
    lat, lon = offset(p["lat"], p["lon"], 35, 20)
    d = dist(p["lat"], p["lon"], lat, lon)
    return [(int(now - 1200), 104.0, 95.0, 33.9, 160, lat, lon, d, 2, "G"),
            (int(now - 300), 98.0, 95.5, 33.8, 0, lat, lon, d, 2, "G")]


def add_personas(uid, seed_value=7, replay_days=14):
    """Create the three demo elders for one account: 21 days of readings, then replay the engine every 6 h
    over the last 14 days so alerts carry the time the system FIRST noticed each change."""
    rng = np.random.default_rng(seed_value)
    now = db.now()
    created = []
    for p in PERSONAS:
        with db.tx() as con:                                       # global: profile, shard map, access
            eid = con.execute("""INSERT INTO elders(name, age, sex, conditions, home_lat, home_lon, radius_m, device_id,
                                 device_key, simulated, created_at) VALUES (?,?,?,?,?,?,?,?,?,1,?)""",
                              (p["name"], p["age"], p["sex"], p["conditions"], p["lat"], p["lon"], p["radius"],
                               f"SW-DEMO-{p['name'].upper()}-{secrets.token_hex(3).upper()}", "DEMO" + secrets.token_hex(10).upper(),
                               now - 21 * 86400)).lastrowid
            con.execute("UPDATE elders SET shard = ? WHERE id = ?", (db.pick_shard(eid), eid))
            con.execute("INSERT INTO memberships(user_id, elder_id, role) VALUES (?,?, 'owner')", (uid, eid))
        with db.tx(db.shard_of(eid)) as con:                       # shard: time series + rollups
            con.executemany("""INSERT INTO readings(elder_id, ts, hr, spo2, temp, steps, lat, lon, home_dist, status, pos_src)
                               VALUES (?,?,?,?,?,?,?,?,?,?,?)""", [(eid, *r) for r in day_rows(p, rng, now)])
            db.rebuild_rollups(con, eid)
        created.append(eid)
    for eid in created:
        for t in range(now - replay_days * 86400, now, 6 * 3600):
            engine.process_elder(eid, now=t, use_model=replay_days >= 14)   # quick replay skips the model
    for eid in created:
        engine.process_elder(eid)
    return created


def seed():
    db.init()
    now = db.now()
    user = db.one("SELECT id FROM users WHERE email = ?", (DEMO_EMAIL,))
    if user:
        uid = user["id"]
        for e in db.query("SELECT e.id FROM elders e JOIN memberships m ON m.elder_id = e.id WHERE e.simulated = 1 AND m.user_id = ?", (uid,)):
            db.delete_elder_data(e["id"])
    else:
        with db.tx() as con:
            uid = con.execute("INSERT INTO users(name, email, phone, pw_hash, created_at) VALUES (?,?,?,?,?)",
                              ("Demo Guardian", DEMO_EMAIL, "", auth.hash_password(DEMO_PASSWORD), now)).lastrowid
    created = add_personas(uid)
    for eid in created:
        r = engine.process_elder(eid)
        name = db.one("SELECT name FROM elders WHERE id = ?", (eid,))["name"]
        print(f"  {name:8} shard {db.shard_of(eid)}  {r['state']:12} score {r['score']}  model: {(r.get('ai') or {}).get('model', '-')}")
    for s in db.stats()["per_shard"]:
        print(f"  shard {s['shard']}: {s['elders']} elders, {s['readings']} readings, {s['bytes'] // 1024} KB")
    print(f"\nDemo login: {DEMO_EMAIL} / {DEMO_PASSWORD}")


def _send(server, key, fields):
    q = urllib.parse.urlencode({"api_key": key, **{f"field{k}": v for k, v in fields.items() if v is not None}})
    with urllib.request.urlopen(f"{server}/api/update?{q}", timeout=10) as r:
        return r.read().decode()


def live(server, period):
    rng = np.random.default_rng()
    elders = db.query("SELECT * FROM elders WHERE simulated = 1")
    print(f"Streaming to {server} every {period}s for {', '.join(e['name'] for e in elders)}. Ctrl+C to stop.")
    while True:
        for e in elders:
            lat, lon = offset(e["home_lat"], e["home_lon"], rng.normal(0, 5), rng.normal(0, 5))
            _send(server, e["device_key"], {1: round(74 + rng.normal(0, 2)), 2: round(96.5 + rng.normal(0, 0.5), 1),
                                            3: round(33.6 + rng.normal(0, 0.2), 2), 4: int(abs(rng.normal(40, 30))), 5: lat, 6: lon, 8: 0})
        time.sleep(period)


def event(server, kind, name):
    e = db.one("SELECT * FROM elders WHERE simulated = 1 AND name = ?", (name,))
    if not e:
        sys.exit(f"No demo elder called {name}")
    code = {"wander": 1, "fall": 2, "sos": 3, "lowspo2": 4, "pulse": 5, "fever": 6}[kind]
    far = e["radius_m"] * 1.6 if kind == "wander" else 20
    lat, lon = offset(e["home_lat"], e["home_lon"], far, far / 3)
    hr = {"lowspo2": 96, "pulse": 132}.get(kind, 108)
    spo2 = 86 if kind == "lowspo2" else 95
    temp = 37.9 if kind == "fever" else 33.8            # skin reads 2 to 4 C below core
    print(_send(server, e["device_key"], {1: hr, 2: spo2, 3: temp, 4: 0, 5: lat, 6: lon, 8: code}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["seed", "live", "event"])
    ap.add_argument("kind", nargs="?", choices=["fall", "sos", "wander", "lowspo2", "pulse", "fever"])
    ap.add_argument("--elder", default="Ramesh")
    ap.add_argument("--server", default="http://127.0.0.1:8000")
    ap.add_argument("--period", type=int, default=10)
    a = ap.parse_args()
    if a.cmd == "seed":
        seed()
    elif a.cmd == "live":
        live(a.server, a.period)
    else:
        event(a.server, a.kind or "fall", a.elder)
