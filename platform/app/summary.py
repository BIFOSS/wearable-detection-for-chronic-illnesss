"""The caregiver summary in plain words (the PS 2 stretch idea).

Two modes, picked from how long the band has been sending:
  week   7 days or more of history: this week next to the person's own usual (pulse, oxygen, steps, sleep, alerts).
  today  a new band (less than a day of data, for example the BenchTwin prototype): what happened so far,
         event by event with the time, and the state now.

1. Every number comes from the readings and the alert table, never from the language model.
2. The API returns the numbers as rows (a table the app draws) and events (a timeline), plus a short text.
3. The text is a template that always works. When an AI service is configured (NN_LLM, see llm.py), it
   rewrites the template more warmly, in the family's language. The rewrite is cleaned (no markdown, bounded
   length) and kept only if every number in it matches an input number. Otherwise the template is used.
"""
import hashlib
import json
import threading
import time

import numpy as np

from . import ai_review, db, engine, explain, llm

DAY = 86400
IST = 19800
_cache = {}
_lock = threading.Lock()
STATE_WORDS = {"green": "normal", "yellow": "worth watching", "red": "urgent", "sos": "emergency",
               "insufficient": "still learning", "learning": "still learning"}
URGENT = ("red", "sos")

RULES = """- Use only the numbers and times given, written the same way. Never add a number.
- Plain words, kind and calm, in {language}. One paragraph. No headings, lists, bold or emoji.
- Never diagnose, never name a disease as certain, never suggest medicines.
- End with: this is not a diagnosis."""

SYSTEM_WEEK = """You write a short weekly update for the family of an elderly person who wears a health band.
You get this week's numbers next to the person's usual values and a draft. Rules:
- 3 or 4 short sentences.
- Say what was as usual and what changed. If something changed, suggest one simple thing the family can do.
""" + RULES

SYSTEM_TODAY = """You write a short update for the family of an elderly person whose health band started today.
You get the events so far (time, level, what happened), the state now and a draft. Rules:
- 2 to 4 short sentences.
- If any event is urgent (a fall, SOS, very low oxygen), the first sentence says what happened and at what
  time, and tells the family to call them now and, if there is no answer, call 112.
- Mention each event once with its time. If there were no events, say the readings look steady so far.
""" + RULES


def _r(x, nd=0):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    return round(float(x), nd) if nd else int(round(float(x)))


def _hm(ts):
    return time.strftime("%H:%M", time.gmtime(ts + IST))


def _vals(d, key, mask=None):
    v = d[key] if mask is None else d[key][mask]
    return v[~np.isnan(v)]


def _assessment(elder):
    a = db.one("SELECT payload FROM assessments WHERE elder_id = ?", (elder["id"],), name=db.shard_of(elder["id"]))
    return json.loads(a["payload"]) if a else {}


def facts(elder, now=None):
    """The numbers behind the summary, or None when the band has sent nothing in 21 days."""
    now = int(now or db.now())
    d = engine._load(elder, now - 21 * DAY, now)
    if d["ts"].size == 0:
        return None
    a = _assessment(elder)
    if now - float(d["ts"][0]) < DAY:
        return _today(elder, d, now, a)
    return _week(elder, d, now, a)


def _week(elder, d, now, a):
    week = d["ts"] >= now - 7 * DAY
    base = (d["ts"] < now - 7 * DAY) & (d["ts"] >= now - 21 * DAY)
    rest = np.nan_to_num(d["steps"]) < 20

    def med(mask, key):
        v = _vals(d, key, mask)
        return float(np.median(v)) if v.size else None

    alerts = db.query("SELECT level FROM alerts WHERE elder_id = ? AND ts > ?", (elder["id"], now - 7 * DAY),
                      name=db.shard_of(elder["id"]))
    days_week = max(1.0, min(7.0, (now - float(d["ts"][week][0])) / DAY)) if week.any() else 1.0
    days_base = max(1.0, (float(d["ts"][base][-1]) - float(d["ts"][base][0])) / DAY) if base.any() else None
    sleep = engine.sleep_nights(d, now, float(np.median(np.diff(d["ts"][-50:]))) if d["ts"].size > 2 else 900.0)
    week_nights = [n["h"] for n in sleep["nights"] if n["ts"] >= now - 7 * DAY]
    return {
        "mode": "week", "name": elder["name"], "days_with_data": _r(days_week, 1),
        "resting_pulse_bpm": _r(med(week & rest, "hr")), "usual_resting_pulse_bpm": _r(med(base & rest, "hr")),
        "spo2_percent": _r(med(week, "spo2"), 1), "usual_spo2_percent": _r(med(base, "spo2"), 1),
        "steps_per_day": _r(np.nansum(d["steps"][week]) / days_week),
        "usual_steps_per_day": _r(np.nansum(d["steps"][base]) / days_base) if days_base else None,
        "sleep_hours_per_night": _r(np.mean(week_nights), 1) if week_nights else None,
        "usual_sleep_hours": sleep["usual_h"],
        "alerts_this_week": len(alerts), "red_or_sos_alerts": sum(x["level"] in URGENT for x in alerts),
        "night_exits_7d": (a.get("dementia") or {}).get("night_exits_7d"),
        "status_now": a.get("state"),
    }


def _today(elder, d, now, a):
    rows = db.query("SELECT ts, level, title FROM alerts WHERE elder_id = ? AND ts > ? ORDER BY ts",
                    (elder["id"], now - DAY), name=db.shard_of(elder["id"]))
    hr, spo2, temp = _vals(d, "hr"), _vals(d, "spo2"), _vals(d, "temp")
    last = -1
    return {
        "mode": "today", "name": elder["name"],
        "hours_of_data": max(1, int(round((now - float(d["ts"][0])) / 3600))),
        "readings": int(d["ts"].size),
        "first_reading": _hm(float(d["ts"][0])), "last_reading": _hm(float(d["ts"][last])),
        "latest_pulse_bpm": _r(d["hr"][last]), "pulse_low_bpm": _r(hr.min()) if hr.size else None,
        "pulse_high_bpm": _r(hr.max()) if hr.size else None,
        "latest_spo2_percent": _r(d["spo2"][last], 1), "spo2_lowest_percent": _r(spo2.min(), 1) if spo2.size else None,
        "latest_temp_c": _r(d["temp"][last], 1) if temp.size else None,
        "steps_today": _r(np.nansum(d["steps"])),
        "events": [{"time": _hm(r["ts"]), "level": r["level"], "title": r["title"]} for r in rows][-8:],
        "status_now": a.get("state"),
    }


def _pct(now, usual):
    return None if not now or not usual else round(100 * (now - usual) / usual)


def _fmt(v, unit=""):
    if v is None:
        return "-"
    return (f"{v:,}" if isinstance(v, int) else f"{v}") + (f" {unit}" if unit else "")


def rows(f):
    """The numbers as a table: [label, value, compared with]."""
    if not f:
        return []
    if f["mode"] == "today":
        pulse_range = (f"{f['pulse_low_bpm']} to {f['pulse_high_bpm']} bpm"
                       if f["pulse_low_bpm"] is not None else "-")
        return [
            {"label": "Pulse", "value": _fmt(f["latest_pulse_bpm"], "bpm"), "compare": pulse_range},
            {"label": "Oxygen (SpO2)", "value": _fmt(f["latest_spo2_percent"], "%"),
             "compare": f"lowest {_fmt(f['spo2_lowest_percent'], '%')}"},
            {"label": "Skin temperature", "value": _fmt(f["latest_temp_c"], "°C"), "compare": ""},
            {"label": "Steps today", "value": _fmt(f["steps_today"]), "compare": ""},
            {"label": "Readings", "value": _fmt(f["readings"]),
             "compare": f"{f['first_reading']} to {f['last_reading']} IST"},
        ]
    out = [
        {"label": "Resting pulse", "value": _fmt(f["resting_pulse_bpm"], "bpm"), "compare": _fmt(f["usual_resting_pulse_bpm"], "bpm")},
        {"label": "Oxygen (SpO2)", "value": _fmt(f["spo2_percent"], "%"), "compare": _fmt(f["usual_spo2_percent"], "%")},
        {"label": "Steps a day", "value": _fmt(f["steps_per_day"]), "compare": _fmt(f["usual_steps_per_day"])},
        {"label": "Sleep a night", "value": _fmt(f["sleep_hours_per_night"], "h"), "compare": _fmt(f["usual_sleep_hours"], "h")},
        {"label": "Alerts", "value": _fmt(f["alerts_this_week"]), "compare": f"{f['red_or_sos_alerts']} urgent"},
    ]
    if f.get("night_exits_7d"):
        out.append({"label": "Nights out of home", "value": f"{f['night_exits_7d']} of 7", "compare": ""})
    return out


def _template_today(f, count=True):
    s = [f"{f['name']}'s band has sent {f['readings']:,} readings over the last {f['hours_of_data']} h." if count
         else f"{f['name']}'s band has been sending for {f['hours_of_data']} h."]
    ev = f["events"]
    urgent = [e for e in ev if e["level"] in URGENT]
    if urgent:
        e = min(urgent, key=lambda x: (x["level"] != "sos", x["time"]))   # the first emergency, else first red
        s.insert(0, f"At {e['time']}: {e['title']}. Call them now. If there is no answer, call 112.")
    if ev:
        s.append("Events today: " + "; ".join(f"{e['time']} {e['title']}" for e in ev) + ".")
    else:
        s.append("No alerts so far. The readings look steady.")
    if f["status_now"] in STATE_WORDS:
        s.append(f"Status now: {STATE_WORDS[f['status_now']]}.")
    s.append("A weekly picture comes after 7 days of wear. This is not a diagnosis.")
    return " ".join(s)


def template(f):
    if not f:
        return "No readings yet. Check that the band is worn and charged."
    if f["mode"] == "today":
        return _template_today(f)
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


def _ai_input(f):
    """What the model sees. In today mode only the story (events, state, ranges): the live values change with
    every reading and sit in the table, so the AI text stays valid and is not re-written every few seconds."""
    if f["mode"] == "week":
        return {k: v for k, v in f.items() if k not in ("name", "mode")}
    keep = ("hours_of_data", "events", "status_now", "pulse_low_bpm", "pulse_high_bpm", "spo2_lowest_percent")
    out = {"name": f["name"], **{k: f[k] for k in keep}}
    out["status_now"] = STATE_WORDS.get(f["status_now"], f["status_now"])   # plain words, not engine codes
    return out


def _draft(f):
    if f["mode"] == "week":
        return template(f)
    return _template_today(f, count=False)


def week(elder, lang="en", now=None):
    """The summary for the app: {mode, title, text, source, rows, events}."""
    f = facts(elder, now)
    base = {"mode": f["mode"] if f else "none", "rows": rows(f), "events": (f or {}).get("events", []),
            "title": "Today so far" if f and f["mode"] == "today" else "This week"}
    if not f:
        return {**base, "text": template(f), "source": "template", "facts": None}
    out = {**base, "text": template(f), "source": "template", "facts": f}
    if not llm.configured():
        return out
    data = _ai_input(f)
    draft = _draft(f)
    key = hashlib.sha256(json.dumps([data, draft, lang], sort_keys=True).encode()).hexdigest()
    with _lock:
        hit = _cache.get(key)
    if hit is None:
        system = (SYSTEM_TODAY if f["mode"] == "today" else SYSTEM_WEEK).format(
            language=explain.LANGUAGE_NAMES.get(lang, "simple English"))
        raw = llm.generate_text(system, json.dumps({"numbers": data, "draft": draft}, ensure_ascii=False), max_tokens=400)
        ai = llm.clean_text(raw, max_sentences=5)
        allowed = ai_review.allowed_numbers({"f": data, "d": draft})
        nums = allowed["general"]
        hit = {"text": ai, "source": llm.model_name()} if ai and ai_review.grounded(ai, {c: nums for c in ai_review.CATS}) else {}
        if raw is not None:                                   # a network failure is retried next time
            with _lock:
                if len(_cache) > 2000:
                    _cache.clear()
                _cache[key] = hit
    if hit:
        out.update(text=hit["text"], source=hit["source"])
    return out
