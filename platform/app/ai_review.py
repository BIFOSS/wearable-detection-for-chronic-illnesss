"""Gemini AI review: a second opinion on every assessment (hybrid design).

Who decides what
  The numeric engine (engine.py) decides SOS and red alerts: falls, SOS button, wandering, low oxygen,
  heart-strain / breathing / infection patterns. These never wait for, and are never changed by, Gemini.
  Gemini reads the engine's de-identified numbers and gives its own risk level, pathway and reasons.
    - It can RAISE a green assessment to "watch" (yellow), when it sees a combination no single rule caught.
    - It can never lower an alert, never create a red or SOS, and never cancel a safety event.
    - Its reasons are checked: every number it writes must appear in the input ("grounded"). A reason
      with an invented number is dropped; a review with no grounded reason cannot raise anything.

Personal tuning with only an API key ("in-context fine-tuning")
  Each request carries this person's past alerts and what the family said about them (useful / false
  alarm), plus their feedback sensitivity. Gemini is told to weigh similar findings accordingly.
  Real weight fine-tuning on Vertex AI: python train.py gemini-dataset / gemini-tune (docs/07).

Privacy: no name, phone, address or coordinates are sent. Age is sent as a 10-year band.
Cost: at most one request per person every NN_GEMINI_MIN_INTERVAL_S (default 30 min), and only when the
picture changes, or every NN_GEMINI_REFRESH_S (default 6 h). Runs on its own threads.
"""
import hashlib
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor

from . import db, gemini, llm  # noqa: F401  (gemini kept for tests and tuning)

RANK = {"insufficient": 0, "green": 1, "yellow": 2, "red": 3, "sos": 4}
MIN_INTERVAL_S = int(os.environ.get("NN_GEMINI_MIN_INTERVAL_S", "1800"))
REFRESH_S = int(os.environ.get("NN_GEMINI_REFRESH_S", "21600"))
MIN_CONFIDENCE = float(os.environ.get("NN_GEMINI_MIN_CONFIDENCE", "0.7"))
MAX_AGE_S = 12 * 3600                    # an older review is not shown or used
PATHWAYS = ["none", "heart_strain", "respiratory", "infection", "mobility_decline", "dementia_wandering",
            "fall_risk", "data_quality", "other"]
SYNC = False                              # tests: run the review in the calling thread

SCHEMA = {
    "type": "object",
    "properties": {
        "risk": {"type": "string", "enum": ["green", "yellow", "red"],
                 "description": "green = as usual; yellow = worth a check today; red = contact a doctor today"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "pathway": {"type": "string", "enum": PATHWAYS},
        "reasons": {"type": "array", "items": {"type": "string"}, "maxItems": 4,
                    "description": "short reasons; quote only numbers that appear in the input"},
        "family_message": {"type": "string", "description": "2-3 calm sentences for the family, no diagnosis"},
        "check_next": {"type": "array", "items": {"type": "string"}, "maxItems": 3,
                       "description": "simple things the family can check (e.g. ask about breathlessness)"},
    },
    "required": ["risk", "confidence", "pathway", "reasons", "family_message", "check_next"],
}

SYSTEM = """You are the second-opinion reviewer in Swasya, an early-warning service for elderly people in
Karnataka who wear a health band. A validated statistical engine has already analysed the person's data
against their own 14-day baseline. You receive its numbers as JSON (no name, no location).

Your job: judge whether the overall picture is as usual (green), worth a check today (yellow), or needs a
doctor's advice today (red), and say why in plain words.
Rules:
- Use only the numbers in the input. Every number you write must appear in the input. Never invent readings.
- z-scores compare with this person's own usual value at the same time of day: |z| >= 2 is clearly unusual.
- CUSUM above 5 for 6+ hours means a lasting drift, not a single spike.
- Consider the known conditions (for example heart failure: rising resting pulse with falling activity).
- Low coverage means missing data: say so, do not guess.
- Learn from family feedback: if the family marked similar alerts as false alarms, be more cautious;
  if they marked them useful, be more sensitive to the same pattern.
- Never diagnose, never name a disease as certain, never suggest medicines or doses.
- Write in simple English."""

_NUM = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?")
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="gemini-review")
_inflight = set()
_inflight_lock = threading.Lock()


def enabled():
    review_on = os.environ.get("NN_LLM_REVIEW", os.environ.get("NN_GEMINI_REVIEW", "1")) != "0"
    return llm.name() in llm.REVIEW_PROVIDERS and review_on and llm.configured()


# ---------------------------------------------------------------- input
def _age_band(age):
    if not age:
        return None
    lo = int(age) // 10 * 10
    return f"{lo}-{lo + 9}"


def _hourly(elder_id, now):
    rows = db.query("""SELECT hour, hr_n, hr_sum, spo2_n, spo2_sum, steps FROM rollups
                       WHERE elder_id = ? AND hour > ? AND hour <= ? ORDER BY hour""",
                    (elder_id, now // 3600 - 24, now // 3600), name=db.shard_of(elder_id))
    return [{"hours_ago": int(now // 3600 - r["hour"]),
             "pulse": round(r["hr_sum"] / r["hr_n"], 1) if r["hr_n"] else None,
             "spo2": round(r["spo2_sum"] / r["spo2_n"], 1) if r["spo2_n"] else None,
             "steps": int(r["steps"] or 0)} for r in rows]


def feedback_examples(elder_id, limit=10, before=None):
    """This person's past alerts with the family's verdict: the per-person tuning examples."""
    rows = db.query("""SELECT level, kind, title, detail, feedback FROM alerts WHERE elder_id = ? AND feedback IS NOT NULL
                       AND ts < ? ORDER BY ts DESC LIMIT ?""",
                    (elder_id, before if before is not None else 2 ** 62, limit), name=db.shard_of(elder_id))
    return [{"alert": r["title"], "level": r["level"], "detail": r["detail"],
             "family_said": "useful" if r["feedback"] == "useful" else "false alarm"} for r in rows]


def build_case(elder, result, hourly=True):
    """De-identified JSON the reviewer sees. Same builder for live reviews and the tuning dataset."""
    latest = dict(result.get("latest") or {})
    for k in ("lat", "lon", "ts", "pos_src"):
        latest.pop(k, None)
    conds = [c for c in (elder.get("conditions") or "").split(",") if c.strip()]
    case = {
        "person": {"age_band": _age_band(elder.get("age")), "sex": elder.get("sex"), "known_conditions": conds,
                   "safe_zone_radius_m": elder.get("radius_m")},
        "engine": {"state": _engine_state(result), "score": result.get("score"), "phase": result.get("phase"),
                   "data_coverage_6h": result.get("coverage"), "early_warning_score_news2": result.get("news2"),
                   "feedback_sensitivity": result.get("sensitivity")},
        "findings": [{"level": s["level"], "title": s["title"], "detail": s["detail"]}
                     for s in result.get("signals", []) if s["key"] != "ai_review"],
        "latest": latest,
        "z_vs_usual": result.get("z"), "drift": result.get("drift"), "baseline": result.get("baseline"),
        "activity": result.get("steps"), "wandering": result.get("dementia"),
        "anomaly_model": {k: v for k, v in (result.get("ai") or {}).items() if k != "model"} or None,
    }
    if hourly:
        case["hourly_last_24h"] = _hourly(elder["id"], int(result["ts"]))
    return case


def _engine_state(result):
    """State the numeric engine chose, before any Gemini raise (so a raise cannot trigger a new review)."""
    return result.get("engine_state") or result.get("state")


def signature(result):
    """Changes only when the picture changes: state, which findings, z rounded to 0.5."""
    z = {k: (None if v is None else round(v * 2) / 2) for k, v in (result.get("z") or {}).items()}
    keys = sorted(s["key"] for s in result.get("signals", []) if s["key"] != "ai_review")
    raw = json.dumps([_engine_state(result), result.get("phase"), keys, z], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


# ---------------------------------------------------------------- grounding
# Each number is checked against values of the SAME quantity: "oxygen 86%" must match an SpO2 value,
# not a pulse of 86 that happens to be in the input.
_KEY_CAT = {"hr": "hr", "pulse": "hr", "spo2": "spo2", "temp": "temp", "steps": "steps", "per_day_now": "steps",
            "per_day_baseline": "steps", "home_dist": "dist", "max_dist_24h": "dist", "safe_zone_radius_m": "dist",
            "hours_outside_24h": "time", "hours_ago": "time"}
_STAT_PARENTS = {"z_vs_usual", "drift"}
_FRACTION_KEYS = {"ratio", "data_coverage_6h", "frac_6h", "frac_24h", "score_6h"}
_TEXT_CAT = [   # keyword in the text before a number -> quantity
    (("z-score", "z ", "z=", "cusum", "ewma", "sigma"), "stat"),
    (("pulse", "heart", "bpm"), "hr"),
    (("spo2", "oxygen", "o2 "), "spo2"),
    (("temperature", "temp"), "temp"),
    (("step", "activity", "walking"), "steps"),
    (("distance", "from home", "safe zone", "metres", "meters"), "dist"),
]
CATS = ("hr", "spo2", "temp", "steps", "dist", "stat", "pct", "time", "general")


def _text_category(text, start, end):
    after = (text[end:end + 8] + " ").lower()              # a unit at the very end still counts
    before = text[max(0, start - 32):start].lower()
    best, pos = "general", -1
    for words, cat in _TEXT_CAT:
        for w in words:
            i = before.rfind(w)
            if i > pos:
                best, pos = cat, i
    if after.lstrip().startswith(("day", "hour", "h ", "h.", "h,", "h)", "night", "week", "min", "time")):
        return "time"                                       # "the last 14 days", "for 6 h"
    if after.startswith(" bpm") or after.startswith("bpm"):
        return "hr"
    if after.startswith("%"):
        return "spo2" if best == "spo2" else "pct"
    if after.lstrip().startswith(("°", "c ", "c.")) and best in ("temp", "general"):
        return "temp"
    if after.lstrip().startswith(("km", "m ", "m.", "m,", "m)")) and best in ("dist", "general"):
        return "dist"
    return best


def _collect(obj, out, path=()):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        v = float(obj)
        key = path[-1] if path else ""
        if key.endswith("_hours"):
            cat = "time"
        elif any(p in _STAT_PARENTS for p in path):
            cat = "stat"
        else:
            cat = next((_KEY_CAT[p] for p in reversed(path) if p in _KEY_CAT), "general")
        out[cat].add(v)
        out["general"].add(v)
        if key in _FRACTION_KEYS and 0 <= v <= 1:            # fractions are written as percent
            out["pct"].update((100 * v, 100 * (1 - v)))
    elif isinstance(obj, str):
        for m in _NUM.finditer(obj):
            v = float(m.group())
            out[_text_category(obj, m.start(), m.end())].add(v)
            out["general"].add(v)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _collect(v, out, path + (str(k),))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect(v, out, path)


def allowed_numbers(case):
    """Numbers in the input, grouped by quantity (plus 'general' = all of them)."""
    out = {c: set() for c in CATS}
    _collect(case, out)
    latest, base = case.get("latest") or {}, case.get("baseline") or {}
    for k in ("hr", "spo2", "temp"):                         # "pulse up 10 bpm" = latest - usual
        med = (base.get(k) or {}).get("median")
        if latest.get(k) is not None and med is not None:
            out[k].add(round(latest[k] - med, 1))
    return out


def grounded(text, allowed):
    """True when every number in text matches an input value of the same quantity (allowing rounding).
    Whole numbers 0-24 that are counts or time windows (hours, days, nights) need no match."""
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)                  # 5,102 is one number, not 5 and 102
    for m in _NUM.finditer(text):
        s = m.group()
        n = float(s)
        cat = _text_category(text, m.start(), m.end())
        if n == int(n) and 0 <= abs(n) <= 24 and cat in ("general", "time", "steps", "dist", "pct"):
            continue
        if cat in ("general", "time"):                      # durations are low-risk: any input number
            pool = allowed["general"]
        else:
            pool = allowed[cat] | (allowed["spo2"] if cat == "pct" else set())
        decimals = len(s.split(".")[1]) if "." in s else 0
        tol = 0.5 * 10 ** -decimals + 1e-9
        if not any(abs(abs(n) - abs(v)) <= tol for v in pool):
            return False
    return True


def validate(raw, case):
    """Schema check + grounding. Returns a clean review dict or None."""
    if not isinstance(raw, dict) or raw.get("risk") not in ("green", "yellow", "red"):
        return None
    try:
        conf = min(1.0, max(0.0, float(raw.get("confidence", 0))))
    except (TypeError, ValueError):
        return None
    allowed = allowed_numbers(case)
    reasons = [str(r)[:300] for r in (raw.get("reasons") or []) if isinstance(r, str) and r.strip()][:4]
    kept = [r for r in reasons if grounded(r, allowed)]
    msg = str(raw.get("family_message") or "")[:600].strip()
    return {
        "risk": raw["risk"], "confidence": round(conf, 2),
        "pathway": raw.get("pathway") if raw.get("pathway") in PATHWAYS else "other",
        "reasons": kept, "dropped_reasons": len(reasons) - len(kept),
        "family_message": msg if msg and grounded(msg, allowed) else None,
        "check_next": [str(c)[:200] for c in (raw.get("check_next") or []) if isinstance(c, str)][:3],
        "grounded": bool(kept),
    }


# ---------------------------------------------------------------- call + store
def prompt_text(case, examples):
    """The exact user message, shared by live reviews, the tuning dataset and evaluation."""
    return json.dumps({"case": case, "family_feedback_on_past_alerts": examples}, ensure_ascii=False)


def ask(case, examples):
    return validate(llm.generate_json(SYSTEM, prompt_text(case, examples), SCHEMA), case)


def stored(elder_id):
    row = db.one("SELECT ai_review FROM model_state WHERE elder_id = ?", (elder_id,), name=db.shard_of(elder_id))
    if not row or not row["ai_review"]:
        return None
    try:
        return json.loads(row["ai_review"])
    except ValueError:
        return None


def _save(elder_id, review):
    with db.tx(db.shard_of(elder_id)) as con:
        con.execute("INSERT OR IGNORE INTO model_state(elder_id) VALUES (?)", (elder_id,))
        con.execute("UPDATE model_state SET ai_review = ? WHERE elder_id = ?", (json.dumps(review), elder_id))


def _run(elder, result, on_done):
    eid = elder["id"]
    try:
        case = build_case(elder, result)
        review = ask(case, feedback_examples(eid))
        base = {"ts": int(result["ts"]), "sig": signature(result), "engine_state": _engine_state(result),
                "model": llm.model_name()}
        _save(eid, {**base, **review} if review else {**base, "failed": True})
        if review and on_done:
            on_done(eid)
    except Exception as exc:                               # never break the engine
        print(f"[ai_review] elder {eid}: {type(exc).__name__}")
    finally:
        with _inflight_lock:
            _inflight.discard(eid)


def maybe_review(elder, result, on_done=None):
    """Queue a Gemini review if enabled and the picture changed. Never blocks safety alerts."""
    if not enabled() or _engine_state(result) is None:
        return False
    eid = elder["id"]
    now = int(result["ts"])
    prev = stored(eid)
    if prev:
        age = now - prev.get("ts", 0)
        same = prev.get("sig") == signature(result)
        escalated = RANK.get(_engine_state(result), 0) > RANK.get(prev.get("engine_state"), 0)
        if same and age < REFRESH_S:
            return False
        if age < MIN_INTERVAL_S and not escalated:
            return False
    with _inflight_lock:
        if eid in _inflight:
            return False
        _inflight.add(eid)
    if SYNC:
        _run(elder, result, on_done)
    else:
        _pool.submit(_run, elder, result, on_done)
    return True


# ---------------------------------------------------------------- merge (hybrid rule)
def apply(result, review):
    """Attach the latest review and apply the hybrid rule. Gemini can only raise green to yellow."""
    if not review or review.get("failed") or int(result["ts"]) - review.get("ts", 0) > MAX_AGE_S:
        return result
    state = result.get("state")
    result["engine_state"] = state
    current = review.get("sig") == signature(result)
    view = {k: review.get(k) for k in ("risk", "confidence", "pathway", "reasons", "check_next", "model", "ts",
                                       "grounded", "dropped_reasons")}
    view["agrees"] = review["risk"] == state or (review["risk"] == "red" and state == "sos")
    view["current"] = current
    view["raised"] = False
    if (current and state == "green" and result.get("phase") == "active" and review["grounded"]
            and RANK[review["risk"]] >= RANK["yellow"] and review["confidence"] >= MIN_CONFIDENCE):
        result["signals"].append({"key": "ai_review", "level": "yellow",
                                  "title": "AI review: worth a check today",
                                  "detail": " ".join(review["reasons"][:2])[:400]})
        result["state"] = "yellow"
        result["score"] = min(100, (result.get("score") or 0) + 8)
        view["raised"] = True
    result["ai_review"] = view
    if current and review.get("family_message") and result["state"] in ("yellow", "red", "sos"):
        result["review_message"] = review["family_message"]
    return result
