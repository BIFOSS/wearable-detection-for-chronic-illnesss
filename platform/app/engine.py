"""Swasya processing engine: the "AI system" of PS2. Formulas: docs/05-FORMULAS-AND-STATISTICS.md

Per elder, on every upload and every few minutes:
  1. Data quality gate        -> "insufficient data" instead of false reassurance
  2. Device safety events     -> fall, SOS, wandering, thresholds from the wrist
  3. Early-warning score      -> simplified NEWS2 (pulse + SpO2)
  4. Personal baseline        -> robust median / MAD per 3-hour time-of-day bin, last 14 days
  5. Drift detection          -> robust z, EWMA, robust CUSUM
  6. AI anomaly model         -> pluggable (built-in Isolation Forest, fine-tuned from a population model, or any API)
  7. Pathway signatures       -> heart strain, breathing, infection, mobility, dementia wandering
  8. Explained alerts         -> reasons + family message (template, Gemini or Claude)
  9. Gemini AI review         -> optional second opinion; can raise green to watch, never lowers (ai_review.py)

Family feedback ("useful" / "false alarm") tunes the person's sensitivity for watch-level (yellow) findings
and the AI model. SOS and red safety rules are never relaxed by feedback.
"""
import json
import math

import numpy as np

from . import ai_review, db, explain, features, models, notify
from .features import IST, circadian, ist_hour, robust

BASELINE_DAYS = 14
RECENT_H = 6
MIN_BASELINE_ROWS = 200          # ~2 days at one reading / 15 min
EVENT_CODES = {   # device status (field8 % 10) -> alert
    1: ("red", "wander", "Left the safe zone"),
    2: ("sos", "fall", "Fall detected - no response"),
    3: ("sos", "sos", "SOS button pressed"),
    4: ("red", "low_spo2", "Low oxygen for 2 minutes"),
    5: ("red", "pulse", "Abnormal resting pulse for 2 minutes"),
    6: ("yellow", "temp", "High skin temperature"),
}
RANK = {"insufficient": 0, "green": 1, "yellow": 2, "red": 3, "sos": 4}
DEDUPE_S = {"sos": 1800, "red": 6 * 3600, "yellow": 24 * 3600}


# ---------------------------------------------------------------- statistics
def news2_lite(hr, spo2):
    """NEWS2 points for the two parameters a wrist measures reliably (RCP 2017)."""
    pts = 0
    if hr is not None and not math.isnan(hr):
        pts += 3 if hr <= 40 else 1 if hr <= 50 else 0 if hr <= 90 else 1 if hr <= 110 else 2 if hr <= 130 else 3
    if spo2 is not None and not math.isnan(spo2):
        pts += 3 if spo2 <= 91 else 2 if spo2 <= 93 else 1 if spo2 <= 95 else 0
    return pts


def zc(x_ts, x, b_ts, b, key):
    """Circadian-adjusted robust z of the recent median."""
    rx, mad = circadian(x_ts, x, b_ts, b, key)
    if rx is None or np.all(np.isnan(rx)):
        return None
    return round(float(np.nanmedian(rx)) / mad, 2)


def hourly_z(ts, x, b_ts, b, key):
    """Hourly median of circadian-adjusted z (input for EWMA / CUSUM)."""
    rx, mad = circadian(ts, x, b_ts, b, key)
    if rx is None or len(ts) == 0:
        return np.array([])
    hours = (np.asarray(ts) // 3600).astype(int)
    out = []
    for hb in range(hours.min(), hours.max() + 1):
        v = rx[(hours == hb) & ~np.isnan(rx)]
        if v.size:
            out.append(float(np.median(v)) / mad)
    return np.array(out)


def ewma(series, lam=0.2):
    s = 0.0
    for v in series:
        s = lam * v + (1 - lam) * s
    return round(s, 2)


def cusum(series, k=0.5, direction=1):
    """One-sided CUSUM. Returns (final value, consecutive hours above h = 5).
    Each hour is capped at +/-3 sigma so one spike cannot fake a slow drift."""
    c, above = 0.0, 0
    for v in series:
        c = max(0.0, c + direction * float(np.clip(v, -3, 3)) - k)
        above = above + 1 if c > 5 else 0
    return round(c, 2), above


def sleep_nights(d, now, interval):
    """Hours of stillness (steps <= 2 per reading) in each night window 21:00-09:00 IST.
    A night counts only when at least 60 % of its readings arrived. Returns the last complete night,
    the usual (median of the 14 before it), its spread, and the last 7 nights for charts."""
    ts = d["ts"]
    if ts.size == 0:
        return {"last_h": None, "usual_h": None, "spread_h": 0.0, "nights_known": 0, "nights": []}
    ih = ist_hour(ts)
    in_night = (ih >= 21) | (ih < 9)
    nid = ((ts + IST + 3 * 3600) // 86400).astype(int)              # 21:00 IST starts the next "night day"
    still = np.nan_to_num(d["steps"], nan=99) <= 2
    step = max(min(interval, 3600.0), 30.0)
    expected = 12 * 3600 / step
    nights = []
    for n in np.unique(nid[in_night]):
        end_ts = n * 86400 - IST - 3 * 3600 + 12 * 3600               # 09:00 IST that morning
        if end_ts > now:
            continue                                                  # tonight is not over yet
        m = in_night & (nid == n)
        if m.sum() < 0.6 * expected:
            continue
        nights.append((int(end_ts), round(float(np.sum(still & m)) * step / 3600, 1)))
    nights.sort()
    if not nights:
        return {"last_h": None, "usual_h": None, "spread_h": 0.0, "nights_known": 0, "nights": []}
    last_end, last_h = nights[-1]
    prev = np.array([h for e, h in nights[:-1] if e >= last_end - 15 * 86400])
    usual = round(float(np.median(prev)), 1) if prev.size >= 3 else None
    spread = round(float(1.4826 * np.median(np.abs(prev - np.median(prev)))), 2) if prev.size >= 3 else 0.0
    return {"last_h": last_h if last_end >= now - 30 * 3600 else None, "usual_h": usual, "spread_h": spread,
            "nights_known": int(prev.size), "nights": [{"ts": e, "h": h} for e, h in nights[-7:]]}


# ---------------------------------------------------------------- data
def _load(elder, since, until):
    shard = db.shard_of(elder["id"])
    rows = db.query("SELECT ts, hr, spo2, temp, steps, lat, lon, home_dist, status, pos_src FROM readings "
                    "WHERE elder_id = ? AND ts >= ? AND ts <= ? ORDER BY ts", (elder["id"], since, until), name=shard)
    cols = ["ts", "hr", "spo2", "temp", "steps", "lat", "lon", "home_dist", "status"]
    d = {c: np.array([r[c] if r[c] is not None else np.nan for r in rows], dtype=float) for c in cols}
    d["pos_src"] = [r["pos_src"] for r in rows]
    for c in ("hr", "spo2"):                       # 0 = no skin contact on the device
        d[c][d[c] <= 0] = np.nan
    return d


def _sel(d, mask):
    return {k: (v[mask] if isinstance(v, np.ndarray) else [x for x, m in zip(v, mask) if m]) for k, v in d.items()}


def _sensitivity(elder):
    row = db.one("SELECT sensitivity FROM model_state WHERE elder_id = ?", (elder["id"],), name=db.shard_of(elder["id"]))
    return row["sensitivity"] if row else 1.0


# ---------------------------------------------------------------- assessment
def assess(elder, now=None, use_model=True):
    eid = elder["id"]
    now = int(now or db.now())
    d = _load(elder, now - (BASELINE_DAYS + 7) * 86400, now)
    sens = _sensitivity(elder)
    out = {"ts": now, "signals": [], "phase": "learning", "latest": None, "sensitivity": round(sens, 2)}
    if d["ts"].size == 0:
        out.update(state="insufficient", score=0, reason="No data received from the device yet.")
        return out

    last = int(d["ts"][-1])
    latest = {}
    for k in ("ts", "hr", "spo2", "temp", "steps", "lat", "lon", "home_dist", "status"):
        v = d[k][-1]
        latest[k] = None if np.isnan(v) else float(v)
    latest["pos_src"] = d["pos_src"][-1]
    out["latest"] = latest

    recent = _sel(d, d["ts"] >= now - RECENT_H * 3600)
    base = _sel(d, (d["ts"] < now - 86400) & (d["ts"] >= now - (BASELINE_DAYS + 1) * 86400))
    gaps = np.diff(d["ts"][-50:])
    gaps = gaps[gaps > 0]                                   # readings stamped in the same second say nothing about the rate
    interval = float(np.median(gaps)) if gaps.size else 900.0
    # Coverage counts only the current run: after a long silence (device off, a new simulation) the
    # hours it never sent are not "missing" readings. Silence itself is reported by the stale check below.
    all_gaps = np.diff(d["ts"])
    breaks = np.where(all_gaps > max(1800.0, 20 * interval))[0]
    run_start = float(d["ts"][breaks[-1] + 1]) if breaks.size else float(d["ts"][0])
    window_s = min(RECENT_H * 3600, max(now - run_start, interval))
    expected = max(1.0, window_s / max(interval, 5))
    coverage = round(min(1.0, np.sum(~np.isnan(recent["hr"])) / expected), 2)
    out["coverage"] = coverage
    signals = out["signals"]
    zlim = 1.0 / sens                                # feedback scales watch-level (yellow) thresholds only

    def sig(key, level, title, detail):
        signals.append({"key": key, "level": level, "title": title, "detail": detail})

    # 1) Device safety events in the last 30 min
    recent_ev = d["status"][d["ts"] >= now - 1800]
    for code in sorted({int(s) % 10 for s in recent_ev if not np.isnan(s) and int(s) % 10 in EVENT_CODES}):
        level, key, title = EVENT_CODES[code]
        sig("event_" + key, level, title, "Reported by the wrist device.")

    stale_h = (now - last) / 3600
    if stale_h > 2:
        out.update(state=max([s["level"] for s in signals] + ["insufficient"], key=RANK.get), score=0,
                   reason=f"No data for {stale_h:.0f} h. Check the device battery and mobile network.")
        return out

    # 2) Early-warning score on the latest 30-min median
    w = d["ts"] >= last - 1800
    hr_now = float(np.nanmedian(d["hr"][w])) if np.any(~np.isnan(d["hr"][w])) else None
    o2_now = float(np.nanmedian(d["spo2"][w])) if np.any(~np.isnan(d["spo2"][w])) else None
    news = news2_lite(hr_now, o2_now)
    out["news2"] = news
    vitals = ", ".join(([f"Pulse {hr_now:.0f} bpm"] if hr_now is not None else [])
                       + ([f"SpO2 {o2_now:.0f}%"] if o2_now is not None else [])) + "."   # either may be missing
    if news >= 5:
        sig("news2", "red", f"Early-warning score {news} (high)", vitals)
    elif news >= 3:
        sig("news2", "yellow", f"Early-warning score {news}", vitals)

    # 3) Dementia / wandering
    radius = elder["radius_m"] or 200
    ih = ist_hour(d["ts"])
    night = (ih >= 22) | (ih < 6)
    outside = (np.nan_to_num(d["home_dist"]) > radius) | (np.nan_to_num(d["status"]) % 10 == 1)
    night_out = outside & night

    def nights(m):
        return len({int((t + IST - 6 * 3600) // 86400) for t in d["ts"][m]})

    nights7 = nights(night_out & (d["ts"] >= now - 7 * 86400))
    nights_prev = nights(night_out & (d["ts"] < now - 7 * 86400) & (d["ts"] >= now - 14 * 86400))
    today = d["ts"] >= now - 86400
    out["dementia"] = {
        "night_exits_7d": nights7, "night_exits_prev_7d": nights_prev,
        "hours_outside_24h": round(float(np.sum(outside & today)) * interval / 3600, 1),
        "max_dist_24h": round(float(np.nanmax(d["home_dist"][today])), 0) if np.any(today & ~np.isnan(d["home_dist"])) else None}
    if latest["home_dist"] is not None and latest["home_dist"] > radius:
        sig("outside_now", "red", f"Outside the safe zone now ({latest['home_dist']:.0f} m from home)",
            "Live location is on the map." + (" Position estimated without GPS." if latest["pos_src"] == "P" else ""))
    if nights7 >= 2:
        sig("night_wander", "red", f"Left home at night on {nights7} of the last 7 nights",
            f"Previous week: {nights_prev}. Night-time wandering can signal worsening dementia, pain, infection or poor sleep.")
    elif nights7 == 1:
        sig("night_wander", "yellow", "Left home once at night this week", "Watch for repeats.")

    # 3b) Sleep, estimated from stillness at night (21:00-09:00 IST), the way screenless bands do it.
    #     Each night is compared with this person's own usual nights (median of the last 14).
    out["sleep"] = sleep = sleep_nights(d, now, interval)
    if sleep["last_h"] is not None and sleep["usual_h"] is not None and sleep["nights_known"] >= 5:
        short_by = sleep["usual_h"] - sleep["last_h"]
        if short_by >= max(1.5, 2 * sleep["spread_h"]) * zlim:     # same direction as the other watch-level rules
            sig("sleep_short", "yellow", f"Slept about {sleep['last_h']:.1f} h last night",
                f"Usual {sleep['usual_h']:.1f} h. Short or broken sleep can come with pain, breathlessness, infection or confusion.")

    # 4) Personal baseline analytics
    if base["ts"].size < MIN_BASELINE_ROWS:
        out["learning_pct"] = int(100 * base["ts"].size / MIN_BASELINE_ROWS)
    else:
        out["phase"] = "active"
        rest_r = np.nan_to_num(recent["steps"]) < 20          # resting readings only for pulse
        rest_b = np.nan_to_num(base["steps"]) < 20
        zs = {"hr": zc(recent["ts"][rest_r], recent["hr"][rest_r], base["ts"][rest_b], base["hr"][rest_b], "hr"),
              "spo2": zc(recent["ts"], recent["spo2"], base["ts"], base["spo2"], "spo2"),
              "temp": zc(recent["ts"], recent["temp"], base["ts"], base["temp"], "temp")}
        out["z"] = zs
        bl = {}
        for k in ("hr", "spo2", "temp"):
            med, mad = robust(base[k][rest_b] if k == "hr" else base[k], k)
            bl[k] = {"median": None if med is None else round(med, 1), "mad": None if mad is None else round(mad, 2)}
        out["baseline"] = bl

        days_b = max(1.0, (base["ts"][-1] - base["ts"][0]) / 86400)
        steps_b = float(np.nansum(base["steps"])) / days_b
        days_3 = min(3.0, max(0.5, (now - float(d["ts"][0])) / 86400))     # do not divide a short history by 3 days
        steps_3 = float(np.nansum(d["steps"][d["ts"] >= now - 3 * 86400])) / days_3
        ratio = round(steps_3 / steps_b, 2) if steps_b > 0 else None
        out["steps"] = {"per_day_now": round(steps_3), "per_day_baseline": round(steps_b), "ratio": ratio}

        win = d["ts"] >= now - 72 * 3600
        rest_all = np.nan_to_num(d["steps"]) < 20
        hr_series = hourly_z(d["ts"][win & rest_all], d["hr"][win & rest_all], base["ts"][rest_b], base["hr"][rest_b], "hr")
        o2_series = hourly_z(d["ts"][win], d["spo2"][win], base["ts"], base["spo2"], "spo2")
        c_hr, hr_hours = cusum(hr_series, direction=1)
        c_o2, o2_hours = cusum(o2_series, direction=-1)
        out["drift"] = {"ewma_hr": ewma(hr_series), "cusum_hr": c_hr, "cusum_hr_hours": hr_hours,
                        "ewma_spo2": ewma(o2_series), "cusum_spo2": c_o2, "cusum_spo2_hours": o2_hours}

        # AI model (pluggable)
        Xb, okb = features.build(base, base, radius)
        ai = {"trained_on": int(okb.sum())}
        for label, hours in ((("frac_6h", 6), ("frac_24h", 24)) if use_model else ()):   # skipped in fast history replays
            part = _sel(d, d["ts"] >= now - hours * 3600)
            Xr, okr = features.build(part, base, radius)
            res = models.scorer().score(eid, Xb[okb], Xr[okr], int(now // 86400), sens)
            if res:
                ai[label] = round(float(np.mean(res["flags"])), 2) if res["flags"] else None
                ai["model"] = res["model"]
                if label == "frac_6h" and res["scores"]:
                    ai["score_6h"] = round(float(np.mean(res["scores"])), 3)
        contrib = {k: v for k, v in zs.items() if v is not None}
        if ratio is not None:                           # 0.0 (no steps at all) is the strongest signal, keep it
            contrib["steps"] = round((ratio - 1) * 3, 2)
        ai["top"] = sorted(contrib, key=lambda k: -abs(contrib[k]))[:2]
        out["ai"] = ai

        rx, _ = circadian(recent["ts"][rest_r], recent["hr"][rest_r], base["ts"][rest_b], base["hr"][rest_b], "hr")
        dhr = float(np.nanmedian(rx)) if rx is not None and np.any(~np.isnan(rx)) else 0.0
        zh, zo, zt = zs["hr"] or 0, zs["spo2"] or 0, zs["temp"] or 0
        if zh > 2 and ratio is not None and ratio < 0.7:
            sig("hf_pattern", "red", "Heart-strain pattern: resting pulse up, activity down",
                f"Resting pulse +{dhr:.0f} bpm vs normal (z {zh}); steps {int(100 * (1 - ratio))}% lower over 3 days. "
                "This pattern can come before heart-failure worsening.")
        if zo < -2.5 and zh > 1.5:
            sig("resp_pattern", "red", "Breathing pattern: oxygen down, pulse up",
                f"SpO2 z {zo}, pulse z {zh} over the last {RECENT_H} h. Can come before a COPD/asthma flare or pneumonia.")
        elif zo < -2.5 * zlim:
            sig("spo2_low", "yellow", "Oxygen lower than usual", f"SpO2 z {zo} over the last {RECENT_H} h.")
        if zt > 2.5 and zh > 2:
            sig("infection", "red", "Possible infection: temperature and pulse up together", f"Skin temperature z {zt}, pulse z {zh}.")
        elif zt > 3 * zlim:
            sig("temp_up", "yellow", "Skin temperature higher than usual", f"z {zt}.")
        if hr_hours >= 6:
            sig("hr_drift", "yellow", f"Resting pulse creeping up for {hr_hours} h", f"CUSUM {c_hr} (limit 5).")
        if o2_hours >= 6:
            sig("spo2_drift", "yellow", f"Oxygen drifting down for {o2_hours} h", f"CUSUM {c_o2} (limit 5).")
        if ratio is not None and ratio < 0.6:
            sig("mobility", "yellow", f"Activity down {int(100 * (1 - ratio))}%",
                f"{round(steps_3)} steps/day vs usual {round(steps_b)}. Can signal illness, pain, low mood or frailty.")
        if ai.get("frac_6h") is not None and ai["frac_6h"] >= 0.5:
            sig("ai_anomaly", "yellow", f"AI: {int(ai['frac_6h'] * 100)}% of the last 6 h is unusual for this person",
                "Most different: " + ", ".join(ai.get("top", [])) + ".")

    # 5) Overall state
    signals.sort(key=lambda s: -RANK[s["level"]])
    if coverage < 0.4 and not any(s["level"] in ("sos", "red") for s in signals):
        state = "insufficient"
        out["reason"] = f"Only {int(coverage * 100)}% of expected readings in the last {RECENT_H} h (loose strap or no network)."
    else:
        state = max([s["level"] for s in signals] + ["green"], key=RANK.get)
    ai_frac = (out.get("ai") or {}).get("frac_6h") or 0
    score = min(100, 12 * news + sum(25 if s["level"] in ("red", "sos") else 8 for s in signals) + 30 * ai_frac)
    out.update(state=state, score=round(score))
    return out


# ---------------------------------------------------------------- persistence + alerts
def _store(elder, result):
    eid = elder["id"]
    shard = db.shard_of(eid)
    new = []
    with db.tx(shard) as con:
        con.execute("INSERT INTO assessments(elder_id, ts, state, score, payload) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(elder_id) DO UPDATE SET ts=excluded.ts, state=excluded.state, "
                    "score=excluded.score, payload=excluded.payload",
                    (eid, result["ts"], result["state"], result.get("score", 0), json.dumps(result)))
        for s in result["signals"]:
            # same finding already alerted at the same or a higher level recently: skip.
            # An escalation (watch -> red) is always a new alert.
            prev = con.execute("SELECT level FROM alerts WHERE elder_id=? AND kind=? AND ts>?",
                               (eid, s["key"], result["ts"] - DEDUPE_S[s["level"]])).fetchall()
            if any(RANK[p["level"]] >= RANK[s["level"]] for p in prev):
                continue
            cur = con.execute("INSERT INTO alerts(elder_id, ts, level, kind, title, detail) VALUES (?,?,?,?,?,?)",
                              (eid, result["ts"], s["level"], s["key"], s["title"], s["detail"]))
            new.append({**s, "id": cur.lastrowid, "ts": int(result["ts"])})
    for a in new:
        notify.alert_created(elder, a)


def process_elder(elder_id, now=None, use_model=True):
    elder = db.one("SELECT * FROM elders WHERE id = ?", (elder_id,))
    if not elder:
        return None
    result = assess(elder, now, use_model)
    ai_review.apply(result, ai_review.stored(elder_id))     # hybrid rule: can only raise green to yellow
    if result["state"] in ("yellow", "red", "sos"):
        msg = result.pop("review_message", None)
        result["explain"] = ({"text": msg, "source": ai_review.llm.model_name()} if msg
                             else explain.explain(result["signals"], allow_llm=now is None))   # replays of history use the template
    result.pop("review_message", None)
    _store(elder, result)
    if now is None:                                         # live only, not historical replays
        ai_review.maybe_review(elder, result, on_done=process_elder)
    return result


def process_all():
    for e in db.query("SELECT id FROM elders"):
        try:
            process_elder(e["id"])
        except Exception as exc:          # one bad record must not stop the others
            print(f"[engine] elder {e['id']}: {exc!r}")


def record_feedback(elder_id, useful):
    """Family says an alert was useful or a false alarm -> update this person's sensitivity."""
    shard = db.shard_of(elder_id)
    with db.tx(shard) as con:
        con.execute("INSERT OR IGNORE INTO model_state(elder_id) VALUES (?)", (elder_id,))
        con.execute(f"UPDATE model_state SET {'useful' if useful else 'false_alarms'} = "
                    f"{'useful' if useful else 'false_alarms'} + 1, updated_at = ? WHERE elder_id = ?", (db.now(), elder_id))
        row = con.execute("SELECT useful, false_alarms FROM model_state WHERE elder_id = ?", (elder_id,)).fetchone()
        sens = models.sensitivity_from(row["useful"], row["false_alarms"])
        con.execute("UPDATE model_state SET sensitivity = ? WHERE elder_id = ?", (sens, elder_id))
    return sens
