"""Training, export and evaluation for Swasya models.

  python train.py population [--real-only]   train the population model all personal models fine-tune from
  python train.py export --out dataset.csv   de-identified feature table + labels, to train any external model
  python train.py evaluate                   replay the last 14 days per demo elder and report detection metrics
  python train.py stats                      rows per shard

Gemini (docs/07-MODELS-AND-TRAINING.md):
  python train.py gemini-dataset             Vertex AI supervised-tuning JSONL (train + validation) from replays
  python train.py gemini-tune --train-uri gs://.../gemini_train.jsonl --val-uri gs://.../gemini_val.jsonl
                                             start a Vertex AI tuning job (needs NN_GEMINI_VERTEX=1 + project)
  python train.py gemini-status --job NAME   job state; when done, prints the value for NN_GEMINI_TUNED_MODEL
  python train.py gemini-eval                score the current Gemini model on the held-out examples

The population model never sees names, phones or locations: only person-normalised features
(see app/features.py). Synthetic demo elders are included unless --real-only is given; a real
deployment must train on consented, real data only.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import ai_review, db, engine, explain, features, models  # noqa: E402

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
    "Lakshmi": {"onset_days_ago": 4, "kinds": {"hf_pattern", "hr_drift", "spo2_drift", "mobility", "resp_pattern", "spo2_low", "sleep_short"}},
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


# ---------------------------------------------------------------- Gemini fine-tuning (Vertex AI)
CHECK_NEXT = {
    "heart_strain": ["Ask about breathlessness, ankle swelling or needing more pillows at night", "Check today's weight"],
    "respiratory": ["Ask about cough, breathlessness or fever", "Re-check oxygen while sitting still"],
    "infection": ["Ask about fever, burning urine or cough", "Make sure they are drinking water"],
    "mobility_decline": ["Ask about pain, dizziness or low mood", "Check if they are eating normally"],
    "dementia_wandering": ["Check doors and night lighting", "Note what time they leave and tell their doctor"],
    "none": [],
}
PATHWAY_OF = {"Lakshmi": "heart_strain", "Shankar": "dementia_wandering"}


def _label(elder, result, t, now):
    """Target answer for one replayed assessment, or None when the right answer is not clear.
    Real elders: family feedback on alerts in the next 12 h. Synthetic: the persona's known story."""
    keys = {s["key"] for s in result["signals"]}
    if not elder["simulated"]:
        fb = db.query("SELECT level, feedback FROM alerts WHERE elder_id = ? AND feedback IS NOT NULL AND ts >= ? AND ts < ?",
                      (elder["id"], t, t + 12 * 3600), name=db.shard_of(elder["id"]))
        if not fb:
            return None
        useful = [a["level"] for a in fb if a["feedback"] == "useful"]
        if useful:
            return ("red" if any(lv in ("red", "sos") for lv in useful) else "yellow"), "other"
        return "green", "none"
    gt = GROUND_TRUTH.get(elder["name"])
    if gt is None:
        return None
    days_ago = (now - t) / DAY
    if gt["onset_days_ago"] is None or days_ago >= gt["onset_days_ago"]:
        return ("green", "none") if result["state"] in ("green", "yellow") else None    # stable: teach "as usual"
    if keys & gt["kinds"]:
        return "red", PATHWAY_OF.get(elder["name"], "other")
    return None                                         # after onset but no visible evidence yet: ambiguous, skip


def _target(result, risk, pathway):
    findings = [s for s in result["signals"] if s["key"] != "ai_review"]
    if risk == "green":
        reasons = ["Readings are within this person's usual range for the time of day."]
        msg = "Everything looks as usual today. No action is needed."
    else:
        reasons = [f"{s['title']}. {s['detail']}"[:300] for s in findings[:3]]
        msg = explain.template(findings)
    return {"risk": risk, "confidence": 0.9, "pathway": pathway, "reasons": reasons,
            "family_message": msg, "check_next": CHECK_NEXT.get(pathway, [])[:3]}


def gemini_dataset(out_dir, days, real_only, step_h):
    now = db.now()
    os.makedirs(out_dir, exist_ok=True)
    paths = {k: os.path.join(out_dir, f"gemini_{k}.jsonl") for k in ("train", "val")}
    counts = {"train": 0, "val": 0}
    risks = {}
    with open(paths["train"], "w", encoding="utf-8") as ft, open(paths["val"], "w", encoding="utf-8") as fv:
        for e in _elders(real_only):
            for i in range(int(days * 24 / step_h)):
                t = now - int(i * step_h * 3600)
                r = engine.assess(e, now=t)
                if r["state"] == "insufficient":
                    continue
                lab = _label(e, r, t, now)
                if lab is None:
                    continue
                case = ai_review.build_case(e, r)
                examples = [] if e["simulated"] else ai_review.feedback_examples(e["id"], before=t)
                target = _target(r, *lab)
                allowed = ai_review.allowed_numbers(case)
                if not all(ai_review.grounded(x, allowed) for x in target["reasons"]):
                    continue                            # never teach an answer with a number not in the input
                line = {"systemInstruction": {"role": "system", "parts": [{"text": ai_review.SYSTEM}]},
                        "contents": [{"role": "user", "parts": [{"text": ai_review.prompt_text(case, examples)}]},
                                     {"role": "model", "parts": [{"text": json.dumps(target, ensure_ascii=False)}]}]}
                split = "val" if int(hashlib.sha256(f"{e['id']}:{t}".encode()).hexdigest(), 16) % 5 == 0 else "train"
                (fv if split == "val" else ft).write(json.dumps(line, ensure_ascii=False) + "\n")
                counts[split] += 1
                risks[lab[0]] = risks.get(lab[0], 0) + 1
    print(f"Wrote {counts['train']} training and {counts['val']} validation examples -> {out_dir}")
    print(f"Labels: {risks}. De-identified: no names, phones or coordinates.")
    if counts["train"] < 100:
        print("Note: Vertex AI recommends at least 100 training examples. Add real, consented data or more days.")
    print("Next: upload both files to a Cloud Storage bucket, then: python train.py gemini-tune --train-uri gs://...")
    return counts


def _vertex_client():
    from app import gemini
    if not gemini.VERTEX or not os.environ.get("GOOGLE_CLOUD_PROJECT"):
        sys.exit("Set NN_GEMINI_VERTEX=1, GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION, and sign in with "
                 "`gcloud auth application-default login`. Tuning runs on Vertex AI, not with an API key.")
    try:
        return gemini.client()
    except ImportError:
        sys.exit("Install the Gemini package first: pip install -r requirements-gemini.txt")


def gemini_tune(train_uri, val_uri, base, epochs):
    from google.genai import types
    client = _vertex_client()
    cfg = types.CreateTuningJobConfig(
        tuned_model_display_name="swasya-review", epoch_count=epochs,
        validation_dataset=types.TuningValidationDataset(gcs_uri=val_uri) if val_uri else None)
    job = client.tunings.tune(base_model=base, training_dataset=types.TuningDataset(gcs_uri=train_uri), config=cfg)
    print(f"Tuning job started: {job.name}\nState: {job.state}\nCheck it with: python train.py gemini-status --job {job.name}")


def gemini_status(job_name):
    job = _vertex_client().tunings.get(name=job_name)
    print(f"State: {job.state}")
    if job.error:
        print(f"Error: {job.error}")
    tm = job.tuned_model
    if tm and (tm.endpoint or tm.model):
        print(f"Done. Put this in platform/.env:\nNN_GEMINI_TUNED_MODEL={tm.endpoint or tm.model}")


def gemini_eval(path, limit):
    """Scores the AI service the app uses (NN_LLM=openrouter or gemini) on the held-out examples."""
    from app import llm
    if not llm.configured():
        sys.exit("No AI service configured: set NN_LLM=openrouter + OPENROUTER_API_KEY "
                 "(or NN_LLM=gemini + GEMINI_API_KEY) in platform/.env")
    n = ok = grounded = failed = 0
    confusion = {}
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            if n >= limit:
                break
            ex = json.loads(raw)
            prompt = ex["contents"][0]["parts"][0]["text"]
            want = json.loads(ex["contents"][1]["parts"][0]["text"])["risk"]
            case = json.loads(prompt)["case"]
            got = ai_review.validate(llm.generate_json(ai_review.SYSTEM, prompt, ai_review.SCHEMA), case)
            n += 1
            if got is None:
                failed += 1
                continue
            ok += got["risk"] == want
            grounded += got["grounded"] or got["risk"] == "green"
            confusion[(want, got["risk"])] = confusion.get((want, got["risk"]), 0) + 1
    answered = n - failed
    lo, hi = wilson(ok, answered)
    print(f"Model {llm.model_name()}: {ok}/{answered} risk levels correct ({ok / max(answered, 1):.0%}, "
          f"95% CI {lo:.0%}-{hi:.0%}); {failed} failed calls; grounded answers {grounded}/{answered}.")
    for (w, g), c in sorted(confusion.items()):
        print(f"  expected {w:6} got {g:6} x{c}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["population", "export", "evaluate", "stats",
                                    "gemini-dataset", "gemini-tune", "gemini-status", "gemini-eval"])
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--out-dir", default=os.path.join(here, "data"))
    ap.add_argument("--step-hours", type=float, default=6)
    ap.add_argument("--train-uri")
    ap.add_argument("--val-uri")
    ap.add_argument("--base", default=os.environ.get("NN_GEMINI_TUNE_BASE", "gemini-2.5-flash"))
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--job")
    ap.add_argument("--file", default=os.path.join(here, "data", "gemini_val.jsonl"))
    ap.add_argument("--limit", type=int, default=50)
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
    elif a.cmd == "gemini-dataset":
        gemini_dataset(a.out_dir, a.days, a.real_only, a.step_hours)
    elif a.cmd == "gemini-tune":
        if not a.train_uri:
            sys.exit("--train-uri gs://bucket/gemini_train.jsonl is required")
        gemini_tune(a.train_uri, a.val_uri, a.base, a.epochs)
    elif a.cmd == "gemini-status":
        if not a.job:
            sys.exit("--job is required")
        gemini_status(a.job)
    elif a.cmd == "gemini-eval":
        gemini_eval(a.file, a.limit)
    else:
        for s in db.stats()["per_shard"]:
            print(f"shard {s['shard']}: {s['elders']} elders, {s['readings']} readings, {s['bytes'] // 1024} KB")
