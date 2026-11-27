"""Training, export and evaluation for NammaNaadi models.

  python train.py population [--real-only]   train the population model all personal models fine-tune from
  python train.py export --out dataset.csv   de-identified feature table + labels, to train any external model
  python train.py evaluate                   replay the last 14 days per demo elder and report detection metrics
  python train.py stats                      rows per shard

The population model never sees names, phones or locations: only person-normalised features
(see app/features.py). Synthetic demo elders are included unless --real-only is given; a real
deployment must train on consented, real data only.
"""
import argparse
import csv
import hashlib
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import db, engine, features, models  # noqa: E402

DAY = 86400


def _elders(real_only):
    db.init()
    sql = "SELECT * FROM elders" + (" WHERE simulated = 0" if real_only else "")
    return db.query(sql)


def _windows(elder, now):
    d = engine._load(elder, now - (engine.BASELINE_DAYS + 7) * DAY, now)
    base = engine._sel(d, (d["ts"] < now - DAY) & (d["ts"] >= now - (engine.BASELINE_DAYS + 1) * DAY))
    return d, base


# ---------------------------------------------------------------- population model
def population(real_only):
    from sklearn.ensemble import IsolationForest
    import joblib
    now = db.now()
    parts, used = [], 0
    for e in _elders(real_only):
        d, base = _windows(e, now)
        if base["ts"].size < models.MIN_ROWS:
            continue
        X, ok = features.build(base, base, e["radius_m"])
        parts.append(X[ok])
        used += 1
    if not parts:
        sys.exit("No elder has enough baseline data yet (needs ~2 days each).")
    X = np.vstack(parts)
    t0 = time.time()
    model = IsolationForest(n_estimators=200, contamination=0.03, random_state=42).fit(X)
    os.makedirs(models.MODEL_DIR, exist_ok=True)
    bundle = {"model": model, "feature_version": features.FEATURE_VERSION, "feature_names": features.FEATURE_NAMES,
              "trained_at": now, "rows": int(len(X)), "elders": used, "includes_synthetic": not real_only}
    joblib.dump(bundle, models.POPULATION_PATH)
    print(f"Population model: {len(X)} rows from {used} elders, 200 trees, {time.time() - t0:.1f}s -> {models.POPULATION_PATH}")
    print("Personal models now start from it and add 50 personal trees each (fine-tuning) on their next run.")


# ---------------------------------------------------------------- export
def export(out_path, real_only, salt):
    now = db.now()
    names = features.FEATURE_NAMES
    n = 0
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["subject", "ts", *names, "device_status", "label_useful_alert_72h", "label_false_alarm_72h"])
        for e in _elders(real_only):
            d, base = _windows(e, now)
            if base["ts"].size < models.MIN_ROWS:
                continue
            X, ok = features.build(d, base, e["radius_m"])
            fb = db.query("SELECT ts, feedback FROM alerts WHERE elder_id = ? AND feedback IS NOT NULL",
                          (e["id"],), name=db.shard_of(e["id"]))
            useful = np.array([a["ts"] for a in fb if a["feedback"] == "useful"])
            false = np.array([a["ts"] for a in fb if a["feedback"] == "false_alarm"])
            subject = hashlib.sha256((salt + str(e["id"])).encode()).hexdigest()[:16]
            for i in np.where(ok)[0]:
                t = d["ts"][i]
                lab_u = int(useful.size and np.any((useful >= t) & (useful - t <= 72 * 3600)))
                lab_f = int(false.size and np.any((false >= t) & (false - t <= 72 * 3600)))
                w.writerow([subject, int(t), *np.round(X[i], 4), int(np.nan_to_num(d["status"][i])), lab_u, lab_f])
                n += 1
    print(f"Wrote {n} rows to {out_path} (de-identified; subject = salted hash).")


# ---------------------------------------------------------------- evaluation
def wilson(k, n, z=1.96):
    """Wilson 95% interval for a proportion k/n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


GROUND_TRUTH = {   # synthetic stories from simulate.py: which days should raise which kind of alert
    "Ramesh": {"onset_days_ago": None, "kinds": set()},
    "Lakshmi": {"onset_days_ago": 4, "kinds": {"hf_pattern", "hr_drift", "spo2_drift", "mobility", "resp_pattern", "spo2_low"}},
    "Shankar": {"onset_days_ago": 5.5, "kinds": {"night_wander", "event_fall", "outside_now"}},
}


def evaluate(days):
    now = db.now()
    print(f"Replaying the engine at the end of each of the last {days} days (synthetic personas).\n")
    print(f"{'elder':9}" + "".join(f"{-k:>5}" for k in range(days - 1, -1, -1)) + "   (days ago; . = green  y = yellow  R = red  S = sos  - = no data)")
    rows = {}
    for e in db.query("SELECT * FROM elders WHERE simulated = 1"):
        seq = []
        for k in range(days - 1, -1, -1):
            r = engine.assess(e, now=now - k * DAY)
            seq.append((k, r["state"], {s["key"] for s in r["signals"]}))
        rows[e["name"]] = seq
        mark = {"green": ".", "yellow": "y", "red": "R", "sos": "S", "insufficient": "-"}
        print(f"{e['name']:9}" + "".join(f"{mark[s]:>5}" for _, s, _ in seq))
    print()
    neg_days = neg_alert = 0
    for name, seq in rows.items():
        gt = GROUND_TRUTH.get(name)
        if gt is None:
            continue
        if gt["onset_days_ago"] is None:
            flagged = sum(st in ("yellow", "red", "sos") for _, st, _ in seq)
            neg_days += len(seq); neg_alert += flagged
            lo, hi = wilson(flagged, len(seq))
            print(f"{name}: {flagged}/{len(seq)} days with any alert (false-alert day rate {flagged / len(seq):.0%}, 95% CI {lo:.0%}-{hi:.0%}).")
            continue
        hits = [k for k, st, keys in seq if k < gt["onset_days_ago"] and keys & gt["kinds"]]
        pre = [k for k, st, keys in seq if k >= gt["onset_days_ago"] and st in ("red", "sos")]
        if hits:
            first = max(hits)
            print(f"{name}: change began ~{gt['onset_days_ago']} days ago; first matching alert {first} days ago "
                  f"(detection delay ~{gt['onset_days_ago'] - first:.1f} days). Red/SOS before onset: {len(pre)} days.")
        else:
            print(f"{name}: change began ~{gt['onset_days_ago']} days ago; NOT detected in the replay window.")
    if neg_days:
        weeks = neg_days / 7
        print(f"\nFalse alerts on stable profiles: {neg_alert / weeks:.2f} alert-days per person-week.")
    print("\nSynthetic data only: this checks that the software reacts as designed, not clinical accuracy.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["population", "export", "evaluate", "stats"])
    ap.add_argument("--out", default="dataset.csv")
    ap.add_argument("--real-only", action="store_true")
    ap.add_argument("--salt", default=os.environ.get("NN_EXPORT_SALT", "change-me"))
    ap.add_argument("--days", type=int, default=14)
    a = ap.parse_args()
    db.init()
    if a.cmd == "population":
        population(a.real_only)
    elif a.cmd == "export":
        export(a.out, a.real_only, a.salt)
    elif a.cmd == "evaluate":
        evaluate(a.days)
    else:
        for s in db.stats()["per_shard"]:
            print(f"shard {s['shard']}: {s['elders']} elders, {s['readings']} readings, {s['bytes'] // 1024} KB")
