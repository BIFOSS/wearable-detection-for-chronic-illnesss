"""Sharded storage.

Layout (one directory, NN_DATA_DIR):
  global.db        users, sessions, login attempts, elders (+ shard map), memberships, invites
  shard_00.db ...  readings, hourly rollups, alerts, assessments, model state  -- for the elders on that shard

Shard key = elder_id. An elder's whole time series lives on one shard, so every hot query
(ingest, engine, charts, alerts) touches exactly one small file with its own write lock.
The shard number is stored in elders.shard (directory-based sharding), so elders can be moved
to a new shard later without rehashing everyone.

Production uses the same key on PostgreSQL + Citus (see docs/06-DATA-AND-SHARDING.md).
"""
import os
import sqlite3
import threading
import time
from contextlib import contextmanager

DATA_DIR = os.environ.get("NN_DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
N_SHARDS = int(os.environ.get("NN_SHARDS", "4"))
GLOBAL = "global"

GLOBAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, phone TEXT,
  pw_hash TEXT NOT NULL, lang TEXT DEFAULT 'en', created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires INTEGER NOT NULL, created_at INTEGER, user_agent TEXT);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE TABLE IF NOT EXISTS login_attempts (key TEXT NOT NULL, ts INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_login_attempts ON login_attempts(key, ts);
CREATE TABLE IF NOT EXISTS elders (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, age INTEGER, sex TEXT, conditions TEXT DEFAULT '',
  home_lat REAL, home_lon REAL, radius_m INTEGER DEFAULT 200,
  device_id TEXT UNIQUE NOT NULL, device_key TEXT UNIQUE NOT NULL,
  shard INTEGER NOT NULL DEFAULT 0, simulated INTEGER DEFAULT 0, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS memberships (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  elder_id INTEGER NOT NULL REFERENCES elders(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('owner','guardian','viewer')),
  PRIMARY KEY (user_id, elder_id));
CREATE INDEX IF NOT EXISTS idx_memberships_elder ON memberships(elder_id);
CREATE TABLE IF NOT EXISTS invites (
  code TEXT PRIMARY KEY, elder_id INTEGER NOT NULL REFERENCES elders(id) ON DELETE CASCADE,
  role TEXT NOT NULL, created_by INTEGER, expires INTEGER NOT NULL);
-- phone notifications (Web Push): one row per browser that turned notifications on
CREATE TABLE IF NOT EXISTS push_subs (
  endpoint TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  p256dh TEXT NOT NULL, auth TEXT NOT NULL, user_agent TEXT, created_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_push_user ON push_subs(user_id);
"""

SHARD_SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
  id INTEGER PRIMARY KEY, elder_id INTEGER NOT NULL, ts INTEGER NOT NULL,
  hr REAL, spo2 REAL, temp REAL, steps REAL, lat REAL, lon REAL,
  home_dist REAL, status INTEGER DEFAULT 0, pos_src TEXT, boot TEXT, seq INTEGER);
CREATE INDEX IF NOT EXISTS idx_readings ON readings(elder_id, ts);
-- hourly rollups: long-range charts and model features read ~24x fewer rows
CREATE TABLE IF NOT EXISTS rollups (
  elder_id INTEGER NOT NULL, hour INTEGER NOT NULL, n INTEGER NOT NULL,
  hr_n INTEGER, hr_sum REAL, hr_min REAL, hr_max REAL,
  spo2_n INTEGER, spo2_sum REAL, spo2_min REAL,
  temp_n INTEGER, temp_sum REAL, steps REAL,
  lat REAL, lon REAL, dist_max REAL, status_max INTEGER,
  PRIMARY KEY (elder_id, hour)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS alerts (
  id INTEGER PRIMARY KEY, elder_id INTEGER NOT NULL, ts INTEGER NOT NULL,
  level TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL, detail TEXT,
  acked_by INTEGER, acked_at INTEGER, feedback TEXT, feedback_by INTEGER);
CREATE INDEX IF NOT EXISTS idx_alerts ON alerts(elder_id, ts);
CREATE TABLE IF NOT EXISTS assessments (
  elder_id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, state TEXT NOT NULL, score REAL, payload TEXT NOT NULL);
-- device link health: counters the server keeps per elder (received, duplicates ignored, values rejected)
CREATE TABLE IF NOT EXISTS link_stats (
  elder_id INTEGER PRIMARY KEY, received INTEGER NOT NULL DEFAULT 0, duplicates INTEGER NOT NULL DEFAULT 0,
  rejected INTEGER NOT NULL DEFAULT 0, rate_limited INTEGER NOT NULL DEFAULT 0, last_boot TEXT, last_seq INTEGER,
  last_ts INTEGER, transport TEXT, updated_at INTEGER);
CREATE TABLE IF NOT EXISTS model_state (
  elder_id INTEGER PRIMARY KEY, sensitivity REAL NOT NULL DEFAULT 1.0,
  useful INTEGER NOT NULL DEFAULT 0, false_alarms INTEGER NOT NULL DEFAULT 0, updated_at INTEGER, ai_review TEXT);
"""

ROLLUP_UPSERT = """
INSERT INTO rollups (elder_id, hour, n, hr_n, hr_sum, hr_min, hr_max, spo2_n, spo2_sum, spo2_min,
                     temp_n, temp_sum, steps, lat, lon, dist_max, status_max)
VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(elder_id, hour) DO UPDATE SET
  n = n + 1,
  hr_n = hr_n + excluded.hr_n, hr_sum = hr_sum + excluded.hr_sum,
  hr_min = MIN(COALESCE(hr_min, excluded.hr_min), COALESCE(excluded.hr_min, hr_min)),
  hr_max = MAX(COALESCE(hr_max, excluded.hr_max), COALESCE(excluded.hr_max, hr_max)),
  spo2_n = spo2_n + excluded.spo2_n, spo2_sum = spo2_sum + excluded.spo2_sum,
  spo2_min = MIN(COALESCE(spo2_min, excluded.spo2_min), COALESCE(excluded.spo2_min, spo2_min)),
  temp_n = temp_n + excluded.temp_n, temp_sum = temp_sum + excluded.temp_sum,
  steps = steps + excluded.steps,
  lat = COALESCE(excluded.lat, lat), lon = COALESCE(excluded.lon, lon),
  dist_max = MAX(COALESCE(dist_max, excluded.dist_max), COALESCE(excluded.dist_max, dist_max)),
  status_max = MAX(status_max, excluded.status_max)
"""

ROLLUP_REBUILD = """
INSERT OR REPLACE INTO rollups
SELECT elder_id, ts / 3600 AS hour, COUNT(*),
       COUNT(hr), COALESCE(SUM(hr), 0), MIN(hr), MAX(hr),
       COUNT(spo2), COALESCE(SUM(spo2), 0), MIN(spo2),
       COUNT(temp), COALESCE(SUM(temp), 0), COALESCE(SUM(steps), 0),
       MAX(CASE WHEN lat IS NOT NULL THEN lat END), MAX(CASE WHEN lon IS NOT NULL THEN lon END),
       MAX(home_dist), MAX(COALESCE(status, 0))
FROM readings WHERE elder_id = ? GROUP BY elder_id, ts / 3600
"""

_local = threading.local()
_locks = {}
_locks_guard = threading.Lock()
_shard_cache = {}
_shard_cache_lock = threading.Lock()


def _path(name):
    return os.path.join(os.path.abspath(DATA_DIR), f"{name}.db" if name == GLOBAL else f"shard_{int(name):02d}.db")


def _open(name):
    os.makedirs(os.path.abspath(DATA_DIR), exist_ok=True)
    con = sqlite3.connect(_path(name), timeout=15, isolation_level=None, check_same_thread=False)
    con.row_factory = sqlite3.Row
    for pragma in ("journal_mode = WAL", "synchronous = NORMAL", "foreign_keys = ON", "temp_store = MEMORY",
                   "mmap_size = 268435456", "cache_size = -20000", "busy_timeout = 5000"):
        con.execute(f"PRAGMA {pragma}")
    return con


def conn(name=GLOBAL):
    """One reused connection per thread per database: no connect/pragma cost on the hot path."""
    cache = getattr(_local, "cons", None)
    if cache is None:
        cache = _local.cons = {}
    key = (_path(name),)
    if key not in cache:
        cache[key] = _open(name)
    return cache[key]


def _lock(name):
    with _locks_guard:
        return _locks.setdefault(_path(name), threading.Lock())


def init():
    conn(GLOBAL).executescript(GLOBAL_SCHEMA)
    for s in range(N_SHARDS):
        c = conn(s)
        c.executescript(SHARD_SCHEMA)
        cols = {r["name"] for r in c.execute("PRAGMA table_info(readings)")}
        for col, kind in (("boot", "TEXT"), ("seq", "INTEGER")):
            if col not in cols:
                c.execute(f"ALTER TABLE readings ADD COLUMN {col} {kind}")
        if "ai_review" not in {r["name"] for r in c.execute("PRAGMA table_info(model_state)")}:
            c.execute("ALTER TABLE model_state ADD COLUMN ai_review TEXT")      # latest Gemini review (JSON)
        # one row per (device boot, sequence number): a re-sent reading is ignored, never stored twice
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_readings_seq ON readings(elder_id, boot, seq) WHERE seq IS NOT NULL")


@contextmanager
def tx(name=GLOBAL):
    """Serialized write transaction on ONE database (global or a shard). Shards write in parallel."""
    with _lock(name):
        con = conn(name)
        con.execute("BEGIN IMMEDIATE")
        try:
            yield con
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


def query(sql, args=(), name=GLOBAL):
    return [dict(r) for r in conn(name).execute(sql, args).fetchall()]


def one(sql, args=(), name=GLOBAL):
    r = conn(name).execute(sql, args).fetchone()
    return dict(r) if r else None


# ------------------------------------------------------------ shard routing
def pick_shard(elder_id):
    """New elders: hash by id. Stored in elders.shard, so rebalancing only rewrites the map."""
    return elder_id % N_SHARDS


def shard_of(elder_id):
    with _shard_cache_lock:
        if elder_id in _shard_cache:
            return _shard_cache[elder_id]
    row = one("SELECT shard FROM elders WHERE id = ?", (elder_id,))
    if row is None:
        return None
    with _shard_cache_lock:
        _shard_cache[elder_id] = row["shard"]
    return row["shard"]


def forget(elder_id):
    with _shard_cache_lock:
        _shard_cache.pop(elder_id, None)


def group_by_shard(elder_ids):
    groups = {}
    for eid in elder_ids:
        s = shard_of(eid)
        if s is not None:
            groups.setdefault(s, []).append(eid)
    return groups


def add_reading(con, elder_id, ts, hr, spo2, temp, steps, lat, lon, home_dist, status, pos_src, boot=None, seq=None):
    """Insert one reading and update its hourly rollup. Returns the new row id, or None when the same
    (boot, seq) was already stored: duplicates never reach the rollups or the AI."""
    cur = con.execute("""INSERT OR IGNORE INTO readings(elder_id, ts, hr, spo2, temp, steps, lat, lon, home_dist, status,
                         pos_src, boot, seq) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (elder_id, ts, hr, spo2, temp, steps, lat, lon, home_dist, status, pos_src, boot, seq))
    if cur.rowcount == 0:
        return None
    rid = cur.lastrowid
    con.execute(ROLLUP_UPSERT, (elder_id, ts // 3600,
                                int(hr is not None), hr or 0, hr, hr,
                                int(spo2 is not None), spo2 or 0, spo2,
                                int(temp is not None), temp or 0, steps or 0,
                                lat, lon, home_dist, status or 0))
    return rid


def rebuild_rollups(con, elder_id):
    con.execute("DELETE FROM rollups WHERE elder_id = ?", (elder_id,))
    con.execute(ROLLUP_REBUILD, (elder_id,))


def delete_elder_data(elder_id):
    s = shard_of(elder_id)
    if s is not None:
        with tx(s) as con:
            for table in ("readings", "rollups", "alerts", "assessments", "model_state", "link_stats"):
                con.execute(f"DELETE FROM {table} WHERE elder_id = ?", (elder_id,))
    with tx(GLOBAL) as con:
        con.execute("DELETE FROM elders WHERE id = ?", (elder_id,))
    forget(elder_id)


def stats():
    out = {"shards": N_SHARDS, "per_shard": []}
    for s in range(N_SHARDS):
        r = one("SELECT COUNT(DISTINCT elder_id) AS elders, COUNT(*) AS readings FROM readings", name=s)
        size = sum(os.path.getsize(p) for p in (_path(s), _path(s) + "-wal") if os.path.exists(p))
        out["per_shard"].append({"shard": s, **r, "bytes": size})
    return out


def now():
    return int(time.time())
