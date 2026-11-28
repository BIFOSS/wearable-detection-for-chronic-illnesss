"""Device data ingest: one path for every transport (SIM800L/4G upload, ESP32 Wi-Fi batch, BenchTwin bridge, USB).

Guarantees
  No duplicates  every reading may carry (boot, seq): boot = random id the device picks at power-on,
                 seq = counter since boot. The shard has a UNIQUE index on (elder, boot, seq), so a
                 reading re-sent after a lost reply is ignored, never stored or counted twice.
  No overwrite   readings are only ever inserted; nothing updates or replaces an existing reading.
                 The device deletes a queued reading only after this server confirms it (acked_through).
  No overflow    batches are capped (MAX_BATCH), each device has a token-bucket rate limit, and a
                 refused batch is answered with 429 so the device keeps it queued and retries later.
  Clean values   each value is range-checked; an impossible value (pulse 400, SpO2 120, a sensor's
                 -127 error) is dropped and counted, the rest of the reading is kept.
"""
import math
import re
import threading
import time
from datetime import datetime, timezone

from . import db

MAX_BATCH = 500
MAX_AGE_S = 30 * 86400                     # older readings are refused (bad clock or ancient queue)
RATE_CAPACITY = 600                        # burst: a full offline queue can drain in a couple of batches
RATE_PER_S = 5.0                           # sustained readings per second per device
BOOT_RE = re.compile(r"^[A-Za-z0-9]{1,16}$")
RANGES = {"hr": (25, 250), "spo2": (50, 100), "temp": (20, 45), "steps": (0, 5000), "dist": (0, 500_000),
          "lat": (-90, 90), "lon": (-180, 180)}
TRANSPORTS = {"gsm", "wifi", "bridge", "usb", "other"}

_buckets = {}
_bucket_lock = threading.Lock()


def allow(elder_id, n):
    """Token bucket per device. True if n readings may be accepted now."""
    now = time.monotonic()
    with _bucket_lock:
        tokens, last = _buckets.get(elder_id, (RATE_CAPACITY, now))
        tokens = min(RATE_CAPACITY, tokens + (now - last) * RATE_PER_S)
        if tokens < n:
            _buckets[elder_id] = (tokens, now)
            return False
        _buckets[elder_id] = (tokens - n, now)
        return True


def _num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _time(v, now):
    """Unix seconds, or ISO-8601 text; missing = now; future = now."""
    if v in (None, ""):
        return now
    x = _num(v)
    if x is None:
        try:
            t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            if t.tzinfo is None:                   # no offset given: UTC. An explicit +05:30 is kept.
                t = t.replace(tzinfo=timezone.utc)
            x = t.timestamp()
        except ValueError:
            return now
    return int(min(x, now))


def clean(raw, now):
    """Returns (reading dict or None if unusable, number of values dropped)."""
    dropped = 0
    r = {}
    for k in ("hr", "spo2", "temp", "steps", "lat", "lon", "dist"):
        v = _num(raw.get(k))
        if v is None:
            r[k] = None
            continue
        lo, hi = RANGES[k]
        if lo <= v <= hi:
            r[k] = v
        else:
            r[k] = None
            if not (k in ("hr", "spo2", "temp") and v == 0):  # 0 = no skin contact / no sensor fitted, not an error
                dropped += 1
    if r["lat"] is None or r["lon"] is None or (r["lat"] == 0 and r["lon"] == 0):
        r["lat"] = r["lon"] = r["dist"] = None
    status = _num(raw.get("status"))
    if status is not None and not 0 <= status <= 19:
        dropped += 1                                          # unknown event code: counted, stored as 0
    r["status"] = int(status) if status is not None and 0 <= status <= 19 else 0
    r["ts"] = _time(raw.get("ts"), now)
    seq = _num(raw.get("seq"))
    r["seq"] = int(seq) if seq is not None and seq >= 0 and seq == int(seq) else None
    if now - r["ts"] > MAX_AGE_S:
        return None, dropped + 1
    return r, dropped


def ingest(elder, readings, boot=None, transport="other"):
    """Store a batch for one elder in one shard transaction. Idempotent per (boot, seq)."""
    now = db.now()
    boot = boot if boot and BOOT_RE.match(str(boot)) else None
    transport = transport if transport in TRANSPORTS else "other"
    accepted = duplicates = rejected = 0
    ids = []
    max_seq = None
    with db.tx(elder["shard"]) as con:
        for raw in readings:
            raw_seq = _num(raw.get("seq"))
            if boot and raw_seq is not None and raw_seq >= 0:     # ack every handled reading, stored or refused
                max_seq = int(raw_seq) if max_seq is None else max(max_seq, int(raw_seq))
            r, dropped = clean(raw, now)
            rejected += dropped
            if r is None:
                continue
            seq = r["seq"] if boot else None             # a sequence number only means something with a boot id
            home_dist = r["dist"]
            if r["lat"] is not None and elder["home_lat"] is not None:
                x = (r["lon"] - elder["home_lon"]) * math.cos(math.radians((r["lat"] + elder["home_lat"]) / 2)) * 111320
                y = (r["lat"] - elder["home_lat"]) * 110540
                home_dist = (x * x + y * y) ** 0.5
            pos_src = None if r["lat"] is None else ("P" if r["status"] >= 10 else "G")
            rid = db.add_reading(con, elder["id"], r["ts"], r["hr"], r["spo2"], r["temp"], r["steps"], r["lat"], r["lon"],
                                 home_dist, r["status"], pos_src, boot, seq)
            if rid is None:
                duplicates += 1
                old = con.execute("SELECT id FROM readings WHERE elder_id = ? AND boot = ? AND seq = ?",
                                  (elder["id"], boot, seq)).fetchone()
                ids.append(old["id"] if old else 0)
            else:
                accepted += 1
                ids.append(rid)
        con.execute("""INSERT INTO link_stats(elder_id, received, duplicates, rejected, last_boot, last_seq, last_ts, transport, updated_at)
                       VALUES (?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(elder_id) DO UPDATE SET received = received + excluded.received,
                         duplicates = duplicates + excluded.duplicates, rejected = rejected + excluded.rejected,
                         last_boot = COALESCE(excluded.last_boot, last_boot), last_seq = COALESCE(excluded.last_seq, last_seq),
                         last_ts = excluded.last_ts, transport = excluded.transport, updated_at = excluded.updated_at""",
                    (elder["id"], accepted, duplicates, rejected, boot, max_seq, now, transport, now))
    return {"accepted": accepted, "duplicates": duplicates, "rejected": rejected,
            "acked_through": max_seq, "ids": ids}


def note_rate_limited(elder):
    with db.tx(elder["shard"]) as con:
        con.execute("""INSERT INTO link_stats(elder_id, rate_limited, updated_at) VALUES (?, 1, ?)
                       ON CONFLICT(elder_id) DO UPDATE SET rate_limited = rate_limited + 1, updated_at = excluded.updated_at""",
                    (elder["id"], db.now()))


def link_quality(elder_id, hours=24):
    """Counters plus exact gaps: for each device boot, (max seq - min seq + 1) - readings stored."""
    shard = db.shard_of(elder_id)
    stats = db.one("SELECT * FROM link_stats WHERE elder_id = ?", (elder_id,), name=shard) or {}
    since = db.now() - hours * 3600
    rows = db.query("""SELECT boot, MIN(seq) AS mn, MAX(seq) AS mx, COUNT(*) AS n FROM readings
                       WHERE elder_id = ? AND seq IS NOT NULL AND ts >= ? GROUP BY boot""", (elder_id, since), name=shard)
    expected = sum(r["mx"] - r["mn"] + 1 for r in rows)
    got = sum(r["n"] for r in rows)
    total = db.one("SELECT COUNT(*) AS n, MAX(ts) AS last FROM readings WHERE elder_id = ? AND ts >= ?", (elder_id, since), name=shard)
    return {
        "hours": hours, "readings": total["n"], "last_ts": total["last"],
        "sequenced": got, "missing": max(0, expected - got),
        "completeness": round(got / expected, 3) if expected else None,
        "boots": len(rows),
        "received_total": stats.get("received", 0), "duplicates_ignored": stats.get("duplicates", 0),
        "values_rejected": stats.get("rejected", 0), "rate_limited": stats.get("rate_limited", 0),
        "transport": stats.get("transport"), "last_seq": stats.get("last_seq"), "last_boot": stats.get("last_boot"),
    }
