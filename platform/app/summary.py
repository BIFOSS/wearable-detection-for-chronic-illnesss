"""The week in plain words for the caregiver (the PS 2 stretch idea).

1. The numbers come from the readings, never from the language model: resting pulse, SpO2, steps,
   sleep and alerts over the last 7 days, each next to this person's usual value.
2. A template turns them into short sentences. It always works, with no outside service.
3. When an AI service is configured (NN_LLM, see llm.py), it rewrites the template more warmly, in the
   family's language. The rewrite is kept only if every number in it matches the input (the same check as
   the AI review). Otherwise the template is used.
"""
import hashlib
import json
import threading

import numpy as np

from . import ai_review, db, engine, explain, llm

DAY = 86400
_cache = {}
_lock = threading.Lock()

SYSTEM = """You write a short weekly update for the family of an elderly person who wears a health band.
You get this week's numbers next to the person's usual values. Rules:
- 3 or 4 short sentences, plain words, kind and calm, in {language}. No headings or lists.
- Use only the numbers given, rounded the same way. Never add a number.
- Say what was as usual and what changed. If something changed, suggest one simple thing the family can do.
- Never diagnose, never name a disease as certain, never suggest medicines.
- End with: this is not a diagnosis."""


def _r(x, nd=0):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), nd) if nd else int(round(float(x)))


def facts(elder, now=None):
    """This week vs usual, from the readings and the latest assessment."""
    now = int(now or db.now())
    d = engine._load(elder, now - 21 * DAY, now)
    if d["ts"].size == 0:
        return None
    week = d["ts"] >= now - 7 * DAY
    base = (d["ts"] < now - 7 * DAY) & (d["ts"] >= now - 21 * DAY)
    rest = np.nan_to_num(d["steps"]) < 20

    def med(mask, key):
        v = d[key][mask]
        v = v[~np.isnan(v)]
        return float(np.median(v)) if v.size else None

    a = db.one("SELECT payload FROM assessments WHERE elder_id = ?", (elder["id"],), name=db.shard_of(elder["id"]))
    a = json.loads(a["payload"]) if a else {}
    alerts = db.query("SELECT level FROM alerts WHERE elder_id = ? AND ts > ?", (elder["id"], now - 7 * DAY),
                      name=db.shard_of(elder["id"]))
    days_week = max(1.0, min(7.0, (now - float(d["ts"][week][0])) / DAY)) if week.any() else 1.0
    days_base = max(1.0, (float(d["ts"][base][-1]) - float(d["ts"][base][0])) / DAY) if base.any() else None
    sleep = engine.sleep_nights(d, now, float(np.median(np.diff(d["ts"][-50:]))) if d["ts"].size > 2 else 900.0)
    week_nights = [n["h"] for n in sleep["nights"] if n["ts"] >= now - 7 * DAY]
    return {
        "name": elder["name"], "days_with_data": _r(days_week, 1),
        "resting_pulse_bpm": _r(med(week & rest, "hr")), "usual_resting_pulse_bpm": _r(med(base & rest, "hr")),
        "spo2_percent": _r(med(week, "spo2"), 1), "usual_spo2_percent": _r(med(base, "spo2"), 1),
        "steps_per_day": _r(np.nansum(d["steps"][week]) / days_week),
        "usual_steps_per_day": _r(np.nansum(d["steps"][base]) / days_base) if days_base else None,
        "sleep_hours_per_night": _r(np.mean(week_nights), 1) if week_nights else None,
        "usual_sleep_hours": sleep["usual_h"],
        "alerts_this_week": len(alerts), "red_or_sos_alerts": sum(x["level"] in ("red", "sos") for x in alerts),
        "night_exits_7d": (a.get("dementia") or {}).get("night_exits_7d"),
        "status_now": a.get("state"),
    }


def _pct(now, usual):
    return None if not now or not usual else round(100 * (now - usual) / usual)


def template(f):
    if not f:
        return "No readings yet this week. Check that the band is worn and charged."
    if (f["days_with_data"] or 0) < 1:
        return ("The band started sending readings less than a day ago, so there is no weekly picture yet. "
                "Safety alerts (falls, SOS, leaving home, low oxygen) already work. This is not a diagnosis.")
    s = []
    if f["resting_pulse_bpm"] is not None:
        usual = f["usual_resting_pulse_bpm"]
        diff = None if usual is None else f["resting_pulse_bpm"] - usual
        s.append(f"Resting pulse averaged {f['resting_pulse_bpm']} bpm" +
                 ("" if usual is None else " (usual {}{})".format(usual, "" if abs(diff) < 4 else f", {abs(diff)} {'higher' if diff > 0 else 'lower'}")) + ".")
    if f["spo2_percent"] is not None:
        s.append(f"Oxygen was {f['spo2_percent']}%" + ("" if f["usual_spo2_percent"] is None else f" (usual {f['usual_spo2_percent']}%)") + ".")
    if f["steps_per_day"] is not None:
        ch = _pct(f["steps_per_day"], f["usual_steps_per_day"])
        s.append(f"About {f['steps_per_day']:,} steps a day" +
                 ("" if ch is None else f" (usual {f['usual_steps_per_day']:,}{'' if abs(ch) < 15 else f', {abs(ch)}% ' + ('more' if ch > 0 else 'fewer')})") + ".")
    if f["sleep_hours_per_night"] is not None:
        s.append(f"Slept about {f['sleep_hours_per_night']} h a night" +
                 ("" if f["usual_sleep_hours"] is None else f" (usual {f['usual_sleep_hours']} h)") + ".")
    if f.get("night_exits_7d"):
        s.append(f"Left home at night on {f['night_exits_7d']} of 7 nights.")
    s.append("No alerts this week." if not f["alerts_this_week"] else
             f"{f['alerts_this_week']} alert{'s' if f['alerts_this_week'] > 1 else ''} this week"
             + (f", {f['red_or_sos_alerts']} urgent." if f["red_or_sos_alerts"] else "."))
    s.append("This is not a diagnosis.")
    return " ".join(s)


def week(elder, lang="en", now=None):
    f = facts(elder, now)
    text = template(f)
    if not f:
        return {"text": text, "source": "template", "facts": None}
    key = hashlib.sha256(json.dumps([f, lang], sort_keys=True).encode()).hexdigest()
    with _lock:
        if key in _cache:
            return _cache[key]
    out = {"text": text, "source": "template", "facts": f}
    if llm.configured():
        prompt = json.dumps({"week": {k: v for k, v in f.items() if k != "name"}, "draft": text}, ensure_ascii=False)
        ai = llm.generate_text(SYSTEM.format(language=explain.LANGUAGE_NAMES.get(lang, "simple English")), prompt, max_tokens=400)
        nums = set().union(*ai_review.allowed_numbers(f).values())      # every weekly fact is a checked number
        if ai and ai_review.grounded(ai, {c: nums for c in ai_review.CATS}):
            out = {"text": ai, "source": llm.model_name(), "facts": f}
    with _lock:
        if len(_cache) > 2000:
            _cache.clear()
        _cache[key] = out
    return out
