"""Swasya server: accounts, device ingest, sharded storage, processing engine, web app."""
import json
import math
import os
import queue
import re
import secrets
import string
import threading
import time
from contextlib import asynccontextmanager
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field, field_validator

from . import auth, db, engine, ingest

STATIC = os.path.join(os.path.dirname(__file__), "static")
SECURE_COOKIE = os.environ.get("NN_SECURE_COOKIE", "0") == "1"   # set 1 behind HTTPS
ENGINE_PERIOD_S = int(os.environ.get("NN_ENGINE_PERIOD", "300"))
LOGIN_MAX_FAILS = 5
LOGIN_WINDOW_S = 15 * 60

# ------------------------------------------------------------ background processing
_jobs: "queue.Queue[int]" = queue.Queue()
_pending: set = set()
_pending_lock = threading.Lock()


def schedule(elder_id: int):
    with _pending_lock:
        if elder_id in _pending:
            return
        _pending.add(elder_id)
    _jobs.put(elder_id)


def _worker():
    while True:
        eid = _jobs.get()
        time.sleep(1)                                  # small debounce: batch bursts of uploads
        with _pending_lock:
            _pending.discard(eid)
        try:
            engine.process_elder(eid)
        except Exception as exc:
            print(f"[engine] {eid}: {exc!r}")


def _ticker():
    while True:
        time.sleep(ENGINE_PERIOD_S)
        engine.process_all()                          # catches "device went silent" too


@asynccontextmanager
async def lifespan(app):
    db.init()
    for _ in range(max(2, db.N_SHARDS // 2)):        # parallel workers: shards have independent write locks
        threading.Thread(target=_worker, daemon=True).start()
    threading.Thread(target=_ticker, daemon=True).start()
    yield


app = FastAPI(title="Swasya", version="1.1", lifespan=lifespan)

# ------------------------------------------------------------ device bridge (BenchTwin simulator -> this server)
# Only the device-upload and health routes accept cross-site calls, only from listed origins, never with cookies.
BRIDGE_ORIGINS = {o.strip() for o in os.environ.get("NN_BRIDGE_ORIGINS", "https://benchtwin.com").split(",") if o.strip()}
BRIDGE_PATHS = ("/api/update", "/api/ingest", "/api/health")


@app.middleware("http")
async def device_bridge_cors(request: Request, call_next):
    origin = request.headers.get("origin", "")
    allowed = origin in BRIDGE_ORIGINS and request.url.path in BRIDGE_PATHS
    if request.method == "OPTIONS" and allowed:
        resp = Response(status_code=204)
    else:
        resp = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith("/static/") or path in ("/sw.js", "/manifest.webmanifest"):
        resp.headers["Cache-Control"] = "no-cache"          # always re-check app files (ETag), never run a stale app
    if allowed:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Device-Key"
        resp.headers["Access-Control-Allow-Private-Network"] = "true"     # public page -> localhost (Chrome)
        resp.headers["Vary"] = "Origin"
    return resp


# ------------------------------------------------------------ schemas
def _clean_phone(v):
    """'98450-12345', '(+91) 98450 12345' and '+91.98450.12345' all become '+919845012345' / '9845012345'."""
    if v is None:
        return v
    s = re.sub(r"[\s\-().]", "", str(v))
    if s and not re.fullmatch(r"\+?\d{10,13}", s):
        raise ValueError("phone")
    return s


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    email: EmailStr
    phone: str = Field(default="", max_length=24)
    password: str = Field(min_length=8, max_length=128)

    _phone = field_validator("phone", mode="before")(lambda cls, v: _clean_phone(v) or "")


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class MePatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=60)
    phone: Optional[str] = Field(default=None, max_length=24)
    _phone = field_validator("phone", mode="before")(lambda cls, v: _clean_phone(v))
    lang: Optional[Literal["en", "kn", "hi", "ta", "te", "ml", "mr", "ur"]] = None


class PasswordChange(BaseModel):
    current: str = Field(max_length=128)
    new: str = Field(min_length=8, max_length=128)


class ElderIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    age: Optional[int] = Field(default=None, ge=40, le=120)
    sex: Optional[Literal["F", "M", "O"]] = None
    conditions: list[str] = []
    home_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    home_lon: Optional[float] = Field(default=None, ge=-180, le=180)
    radius_m: int = Field(default=200, ge=50, le=5000)

    @field_validator("conditions")
    @classmethod
    def clean(cls, v):
        return [c.strip()[:40] for c in v if c.strip()][:12]


class ElderPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    age: Optional[int] = Field(default=None, ge=40, le=120)
    conditions: Optional[list[str]] = None
    home_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    home_lon: Optional[float] = Field(default=None, ge=-180, le=180)
    radius_m: Optional[int] = Field(default=None, ge=50, le=5000)


class InviteIn(BaseModel):
    role: Literal["guardian", "viewer"] = "guardian"


class InviteAccept(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class Feedback(BaseModel):
    useful: bool


# ------------------------------------------------------------ friendly form errors
FIELD_LABEL = {"name": "Name", "email": "Email", "password": "Password", "new": "New password", "current": "Current password",
               "phone": "Mobile number", "age": "Age", "radius_m": "Safe-zone radius", "home_lat": "Home latitude",
               "home_lon": "Home longitude", "code": "Invite code", "role": "Role", "sex": "Sex"}


def _friendly(err):
    field = str(err.get("loc", ["", "field"])[-1])
    label = FIELD_LABEL.get(field, field.replace("_", " ").capitalize())
    kind, ctx = err.get("type", ""), err.get("ctx") or {}
    if field == "phone":
        return "Mobile number: use 10 to 13 digits, like +91 98450 12345 or 98450-12345"
    if field == "email":
        return "Email: enter a full address, like name@example.com"
    if kind == "missing":
        return f"{label} is required"
    if kind == "string_too_short":
        n = ctx.get("min_length", 1)
        return f"{label} must be at least {n} characters" if n > 1 else f"{label} is required"
    if kind == "string_too_long":
        return f"{label} must be at most {ctx.get('max_length')} characters"
    if kind in ("greater_than_equal", "greater_than"):
        return f"{label} must be at least {ctx.get('ge', ctx.get('gt'))}"
    if kind in ("less_than_equal", "less_than"):
        return f"{label} must be at most {ctx.get('le', ctx.get('lt'))}"
    if kind.endswith("_parsing") or kind.endswith("_type"):
        return f"{label}: please enter a valid value"
    return f"{label}: {err.get('msg', 'invalid value')}"


@app.exception_handler(RequestValidationError)
async def friendly_validation(request: Request, exc: RequestValidationError):
    """Form errors in plain words ('Password must be at least 8 characters'), not validator jargon."""
    msgs = []
    for e in exc.errors():
        m = _friendly(e)
        if m not in msgs:
            msgs.append(m)
    return JSONResponse(status_code=422, content={"detail": ". ".join(msgs) + "."})


# ------------------------------------------------------------ accounts
def _set_cookie(resp: Response, token: str):
    resp.set_cookie(auth.SESSION_COOKIE, token, max_age=auth.SESSION_DAYS * 86400, httponly=True,
                    samesite="lax", secure=SECURE_COOKIE)


TRUST_PROXY = os.environ.get("NN_TRUST_PROXY", "0") == "1"   # 1 behind a tunnel or proxy (Cloudflare, nginx)


def _client_ip(request: Request) -> str:
    """The phone's own address. Behind a tunnel every request comes from 127.0.0.1, so one judge's wrong
    passwords would lock everyone out; with NN_TRUST_PROXY=1 the proxy's header names the real client."""
    if TRUST_PROXY:
        fwd = request.headers.get("cf-connecting-ip") or (request.headers.get("x-forwarded-for") or "").split(",")[0]
        if fwd.strip():
            return fwd.strip()[:64]
    return request.client.host if request.client else "unknown"


def _too_many_attempts(keys) -> bool:
    since = db.now() - LOGIN_WINDOW_S
    return any(db.one("SELECT COUNT(*) AS n FROM login_attempts WHERE key = ? AND ts > ?", (k, since))["n"] >= LOGIN_MAX_FAILS
               for k in keys)


@app.post("/api/auth/register")
def register(body: Register, request: Request, response: Response):
    if db.one("SELECT 1 FROM users WHERE email = ?", (body.email.lower(),)):
        raise HTTPException(409, "An account with this email already exists")
    with db.tx() as con:
        uid = con.execute("INSERT INTO users(name, email, phone, pw_hash, created_at) VALUES (?,?,?,?,?)",
                          (body.name.strip(), body.email.lower(), body.phone.replace(" ", ""),
                           auth.hash_password(body.password), db.now())).lastrowid
    _set_cookie(response, auth.create_session(uid, request.headers.get("user-agent", "")))
    return {"ok": True}


@app.post("/api/auth/login")
def login(body: Login, request: Request, response: Response):
    email = body.email.strip().lower()
    keys = ("email:" + email, "ip:" + _client_ip(request))
    if _too_many_attempts(keys):
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
    u = db.one("SELECT id, pw_hash FROM users WHERE email = ?", (email,))
    if not u or not auth.verify_password(body.password, u["pw_hash"]):
        with db.tx() as con:
            con.execute("DELETE FROM login_attempts WHERE ts < ?", (db.now() - LOGIN_WINDOW_S,))
            con.executemany("INSERT INTO login_attempts(key, ts) VALUES (?, ?)", [(k, db.now()) for k in keys])
        raise HTTPException(401, "Wrong email or password")
    with db.tx() as con:
        con.execute("DELETE FROM login_attempts WHERE key = ?", (keys[0],))
    _set_cookie(response, auth.create_session(u["id"], request.headers.get("user-agent", "")))
    return {"ok": True}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(auth.SESSION_COOKIE)
    if token:
        auth.drop_session(token)
    response.delete_cookie(auth.SESSION_COOKIE)
    return {"ok": True}


@app.post("/api/auth/logout-all")
def logout_all(response: Response, user=Depends(auth.current_user)):
    with db.tx() as con:
        con.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
    response.delete_cookie(auth.SESSION_COOKIE)
    return {"ok": True}


@app.get("/api/me")
def me(user=Depends(auth.current_user)):
    sessions = db.one("SELECT COUNT(*) AS n FROM sessions WHERE user_id = ? AND expires > ?", (user["id"], db.now()))["n"]
    elders = db.one("SELECT COUNT(*) AS n FROM memberships WHERE user_id = ?", (user["id"],))["n"]
    return user | {"active_sessions": sessions, "elders": elders}


@app.patch("/api/me")
def patch_me(body: MePatch, user=Depends(auth.current_user)):
    fields = body.model_dump(exclude_none=True)
    if "phone" in fields:
        fields["phone"] = fields["phone"].replace(" ", "")
    if fields:
        with db.tx() as con:
            con.execute(f"UPDATE users SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), user["id"]))
    return {"ok": True}


@app.post("/api/me/password")
def change_password(body: PasswordChange, request: Request, response: Response, user=Depends(auth.current_user)):
    row = db.one("SELECT pw_hash FROM users WHERE id = ?", (user["id"],))
    if not auth.verify_password(body.current, row["pw_hash"]):
        raise HTTPException(400, "Current password is wrong")
    with db.tx() as con:
        con.execute("UPDATE users SET pw_hash = ? WHERE id = ?", (auth.hash_password(body.new), user["id"]))
        con.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))       # sign out everywhere else
    _set_cookie(response, auth.create_session(user["id"], request.headers.get("user-agent", "")))
    return {"ok": True}


# ------------------------------------------------------------ elders
def _new_key(n=24):
    return "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(n))


def _payload(row):
    return json.loads(row["payload"]) if row and row.get("payload") else None


@app.get("/api/elders")
def list_elders(user=Depends(auth.current_user)):
    rows = db.query("""SELECT e.id, e.name, e.age, e.conditions, e.radius_m, e.simulated, m.role
                       FROM memberships m JOIN elders e ON e.id = m.elder_id WHERE m.user_id = ?""", (user["id"],))
    by_id = {r["id"]: r for r in rows}
    since = db.now() - 7 * 86400
    for shard, ids in db.group_by_shard(list(by_id)).items():          # one query per shard, not per elder
        marks = ",".join("?" * len(ids))
        for a in db.query(f"SELECT elder_id, state, score, ts, payload FROM assessments WHERE elder_id IN ({marks})", ids, name=shard):
            by_id[a["elder_id"]]["_a"] = a
        for c in db.query(f"""SELECT elder_id, COUNT(*) AS n FROM alerts WHERE elder_id IN ({marks}) AND acked_at IS NULL
                              AND level IN ('sos','red') AND ts > ? GROUP BY elder_id""", (*ids, since), name=shard):
            by_id[c["elder_id"]]["_n"] = c["n"]
    out = []
    for r in by_id.values():
        a = r.get("_a") or {}
        p = _payload(a) or {}
        out.append({k: r[k] for k in ("id", "name", "age", "radius_m", "simulated", "role")}
                   | {"conditions": [c for c in (r["conditions"] or "").split("|") if c],
                      "state": a.get("state"), "score": a.get("score"), "assessed_at": a.get("ts"),
                      "open_alerts": r.get("_n", 0), "latest": p.get("latest"), "phase": p.get("phase"),
                      "headline": p["signals"][0]["title"] if p.get("signals") else p.get("reason")})
    rank = {"sos": 0, "red": 1, "yellow": 2, "insufficient": 3, "green": 4, None: 5}
    return sorted(out, key=lambda e: (rank.get(e["state"], 5), e["name"]))


@app.post("/api/elders")
def create_elder(body: ElderIn, user=Depends(auth.current_user)):
    device_id = "NN-" + _new_key(6)
    key = _new_key()
    with db.tx() as con:
        eid = con.execute("""INSERT INTO elders(name, age, sex, conditions, home_lat, home_lon, radius_m,
                             device_id, device_key, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                          (body.name, body.age, body.sex, "|".join(body.conditions), body.home_lat, body.home_lon,
                           body.radius_m, device_id, key, db.now())).lastrowid
        con.execute("UPDATE elders SET shard = ? WHERE id = ?", (db.pick_shard(eid), eid))
        con.execute("INSERT INTO memberships(user_id, elder_id, role) VALUES (?,?, 'owner')", (user["id"], eid))
    return {"id": eid, "device_id": device_id, "device_key": key}


@app.get("/api/elders/{eid}")
def get_elder(eid: int, user=Depends(auth.current_user)):
    role = auth.require_role(user, eid)
    e = db.one("SELECT * FROM elders WHERE id = ?", (eid,))
    a = db.one("SELECT * FROM assessments WHERE elder_id = ?", (eid,), name=e["shard"])
    members = db.query("""SELECT u.id, u.name, u.phone, m.role FROM memberships m JOIN users u ON u.id = m.user_id
                          WHERE m.elder_id = ? ORDER BY m.role DESC, u.name""", (eid,))
    out = {k: e[k] for k in ("id", "name", "age", "sex", "home_lat", "home_lon", "radius_m", "device_id", "simulated")}
    out["conditions"] = [c for c in (e["conditions"] or "").split("|") if c]
    out["role"] = role
    out["assessment"] = _payload(a)
    out["members"] = members if role != "viewer" else [m | {"phone": ""} for m in members]
    if role == "owner":
        out["device_key"] = e["device_key"]
    return out


@app.patch("/api/elders/{eid}")
def patch_elder(eid: int, body: ElderPatch, user=Depends(auth.current_user)):
    auth.require_role(user, eid, "guardian")
    fields = body.model_dump(exclude_none=True)
    if "conditions" in fields:
        fields["conditions"] = "|".join(c.strip()[:40] for c in fields["conditions"] if c.strip())
    if fields:
        with db.tx() as con:
            con.execute(f"UPDATE elders SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), eid))
    schedule(eid)
    return {"ok": True}


@app.delete("/api/elders/{eid}")
def delete_elder(eid: int, user=Depends(auth.current_user)):
    """Right to erasure: removes the profile, readings, alerts and access for everyone, on its shard and globally."""
    auth.require_role(user, eid, "owner")
    db.delete_elder_data(eid)
    return {"ok": True}


@app.post("/api/elders/{eid}/device/rotate-key")
def rotate_key(eid: int, user=Depends(auth.current_user)):
    auth.require_role(user, eid, "owner")
    key = _new_key()
    with db.tx() as con:
        con.execute("UPDATE elders SET device_key = ? WHERE id = ?", (key, eid))
    return {"device_key": key}


@app.get("/api/elders/{eid}/readings")
def readings(eid: int, hours: int = 72, raw: int = 0, user=Depends(auth.current_user)):
    """Up to 72 h (or raw=1): every reading. Longer ranges: hourly rollups (~4x-12x fewer rows, faster charts)."""
    auth.require_role(user, eid)
    hours = max(1, min(hours, 24 * 21))
    shard, since = db.shard_of(eid), db.now() - hours * 3600
    if hours <= 72 or raw:
        rows = db.query("""SELECT ts, hr, spo2, temp, steps, lat, lon, home_dist, status, pos_src FROM readings
                           WHERE elder_id = ? AND ts >= ? ORDER BY ts""", (eid, since), name=shard)
        resolution = "raw"
    else:
        rows = db.query("""SELECT hour * 3600 AS ts,
                                  CASE WHEN hr_n > 0 THEN ROUND(hr_sum / hr_n, 1) END AS hr,
                                  CASE WHEN spo2_n > 0 THEN ROUND(spo2_sum / spo2_n, 1) END AS spo2,
                                  CASE WHEN temp_n > 0 THEN ROUND(temp_sum / temp_n, 2) END AS temp,
                                  steps, lat, lon, dist_max AS home_dist, status_max AS status, NULL AS pos_src
                           FROM rollups WHERE elder_id = ? AND hour >= ? ORDER BY hour""", (eid, since // 3600), name=shard)
        resolution = "hour"
    cols = ["ts", "hr", "spo2", "temp", "steps", "lat", "lon", "home_dist", "status", "pos_src"]
    return {c: [r[c] for r in rows] for c in cols} | {"resolution": resolution}


@app.get("/api/elders/{eid}/alerts")
def alerts(eid: int, limit: int = 50, user=Depends(auth.current_user)):
    auth.require_role(user, eid)
    rows = db.query("SELECT * FROM alerts WHERE elder_id = ? ORDER BY ts DESC LIMIT ?",
                    (eid, max(1, min(limit, 500))), name=db.shard_of(eid))
    names = {u["id"]: u["name"] for u in db.query(
        "SELECT u.id, u.name FROM memberships m JOIN users u ON u.id = m.user_id WHERE m.elder_id = ?", (eid,))}
    for r in rows:
        r["acked_by_name"] = names.get(r["acked_by"])
    return rows


def _alert(eid, aid):
    a = db.one("SELECT * FROM alerts WHERE id = ? AND elder_id = ?", (aid, eid), name=db.shard_of(eid))
    if not a:
        raise HTTPException(404, "Not found")
    return a


@app.post("/api/elders/{eid}/alerts/{aid}/ack")
def ack(eid: int, aid: int, user=Depends(auth.current_user)):
    auth.require_role(user, eid, "guardian")
    _alert(eid, aid)
    with db.tx(db.shard_of(eid)) as con:
        changed = con.execute("UPDATE alerts SET acked_by = ?, acked_at = ? WHERE id = ? AND acked_at IS NULL",
                              (user["id"], db.now(), aid)).rowcount
    if changed:
        _alert_update(eid, aid, user, cancelled=False)
    return {"ok": True}


@app.post("/api/elders/{eid}/alerts/{aid}/feedback")
def feedback(eid: int, aid: int, body: Feedback, user=Depends(auth.current_user)):
    """'Useful' or 'false alarm' trains this person's sensitivity (watch-level alerts and AI model only)."""
    auth.require_role(user, eid, "guardian")
    a = _alert(eid, aid)
    if a["feedback"]:
        return {"ok": True, "sensitivity": None}
    with db.tx(db.shard_of(eid)) as con:
        con.execute("UPDATE alerts SET feedback = ?, feedback_by = ? WHERE id = ?",
                    ("useful" if body.useful else "false_alarm", user["id"], aid))
    sens = engine.record_feedback(eid, body.useful)
    schedule(eid)
    return {"ok": True, "sensitivity": round(sens, 2)}


def _alert_update(eid, aid, user, cancelled):
    """Tell the rest of the family that an alert was handled: replaces the phone notification (same tag)
    and lets the other phones stop their alarm."""
    a = _alert(eid, aid)
    if a["level"] not in ("sos", "red"):
        return
    elder = db.one("SELECT name FROM elders WHERE id = ?", (eid,))
    from . import push
    try:
        push.to_elder_family(eid, {
            "title": ("Cancelled: " if cancelled else "Handled: ") + elder["name"],
            "body": f"{a['title']}: " + (f"raised by mistake, cancelled by {user['name']}." if cancelled
                                        else f"{user['name']} has seen it and is handling it."),
            "level": "info", "tag": f"nn-{aid}", "url": f"/#/e/{eid}/alerts", "alert_id": aid, "elder_id": eid,
            "handled": True}, urgent=False)
    except Exception as exc:
        print(f"[push] {exc!r}")


@app.post("/api/elders/{eid}/alerts/{aid}/cancel")
def cancel_alert(eid: int, aid: int, user=Depends(auth.current_user)):
    """'Raised by mistake' (an SOS pressed by accident, a fall that was not a fall). The alert stays in the
    history, marked as a mistake, and every family phone stops its alarm. It does not change the person's
    sensitivity: a pressed button is not a wrong reading."""
    auth.require_role(user, eid, "guardian")
    a = _alert(eid, aid)
    with db.tx(db.shard_of(eid)) as con:
        con.execute("UPDATE alerts SET acked_by = COALESCE(acked_by, ?), acked_at = COALESCE(acked_at, ?), "
                    "feedback = 'mistake', feedback_by = ? WHERE id = ?", (user["id"], db.now(), user["id"], aid))
    if a["feedback"] != "mistake":
        _alert_update(eid, aid, user, cancelled=True)
    return {"ok": True}


@app.get("/api/feed/handled")
def feed_handled(since: int = 0, user=Depends(auth.current_user)):
    """Alerts someone acknowledged or cancelled since `since`: other phones stop their alarm."""
    rows = db.query("SELECT e.id FROM memberships m JOIN elders e ON e.id = m.elder_id WHERE m.user_id = ?", (user["id"],))
    since = max(since, db.now() - 86400)
    out = []
    for shard, ids in db.group_by_shard([r["id"] for r in rows]).items():
        marks = ",".join("?" * len(ids))
        out += db.query(f"""SELECT id, elder_id, acked_at, feedback = 'mistake' AS cancelled FROM alerts
                            WHERE elder_id IN ({marks}) AND acked_at > ?""", (*ids, since), name=shard)
    return out


class PushSub(BaseModel):
    endpoint: str = Field(max_length=1000)
    keys: dict


class PushEnd(BaseModel):
    endpoint: str = Field(max_length=1000)


@app.get("/api/push/key")
def push_key():
    from . import push
    return {"key": push.public_key()}


@app.post("/api/push/subscribe")
def push_subscribe(body: PushSub, request: Request, user=Depends(auth.current_user)):
    from . import push
    p256dh, auth_key = str(body.keys.get("p256dh", "")), str(body.keys.get("auth", ""))
    if not push.allowed_endpoint(body.endpoint) or not re.fullmatch(r"[A-Za-z0-9_-]{80,100}", p256dh)             or not re.fullmatch(r"[A-Za-z0-9_-]{16,32}", auth_key):
        raise HTTPException(422, "This browser's push service is not supported.")
    with db.tx() as con:
        con.execute("""INSERT INTO push_subs(endpoint, user_id, p256dh, auth, user_agent, created_at) VALUES (?,?,?,?,?,?)
                       ON CONFLICT(endpoint) DO UPDATE SET user_id = excluded.user_id, p256dh = excluded.p256dh,
                       auth = excluded.auth""",
                    (body.endpoint, user["id"], p256dh, auth_key, (request.headers.get("user-agent") or "")[:200], db.now()))
    return {"ok": True}


@app.post("/api/push/unsubscribe")
def push_unsubscribe(body: PushEnd, user=Depends(auth.current_user)):
    with db.tx() as con:
        con.execute("DELETE FROM push_subs WHERE endpoint = ? AND user_id = ?", (body.endpoint, user["id"]))
    return {"ok": True}


@app.post("/api/push/test")
def push_test(user=Depends(auth.current_user)):
    from . import push
    n = push.to_user(user["id"], {"title": "Swasya notifications are on",
                                  "body": "SOS and urgent alerts will arrive here, with vibration, even when Swasya is closed.",
                                  "level": "test", "tag": "nn-test", "url": "/#/"})
    return {"ok": True, "devices": n}


@app.get("/api/feed")
def feed(since: int = 0, user=Depends(auth.current_user)):
    """New SOS/red alerts across all elders this user can see (phones poll this)."""
    rows = db.query("""SELECT e.id, e.name FROM memberships m JOIN elders e ON e.id = m.elder_id WHERE m.user_id = ?""", (user["id"],))
    names = {r["id"]: r["name"] for r in rows}
    since = max(since, db.now() - 86400)
    out = []
    for shard, ids in db.group_by_shard(list(names)).items():
        marks = ",".join("?" * len(ids))
        for a in db.query(f"""SELECT id, elder_id, ts, level, title FROM alerts WHERE elder_id IN ({marks})
                              AND ts > ? AND level IN ('sos','red') ORDER BY ts DESC LIMIT 20""", (*ids, since), name=shard):
            out.append(a | {"elder_name": names[a["elder_id"]]})
    return sorted(out, key=lambda a: (a["level"] != "sos", -a["ts"]))[:20]


# ------------------------------------------------------------ family access
@app.post("/api/elders/{eid}/invites")
def invite(eid: int, body: InviteIn, user=Depends(auth.current_user)):
    role = auth.require_role(user, eid, "guardian")
    if role == "guardian" and body.role != "viewer":
        raise HTTPException(403, "Only the owner can add guardians")
    code = _new_key(8)
    with db.tx() as con:
        con.execute("INSERT INTO invites(code, elder_id, role, created_by, expires) VALUES (?,?,?,?,?)",
                    (code, eid, body.role, user["id"], db.now() + 7 * 86400))
    return {"code": code, "role": body.role, "expires_days": 7}


@app.post("/api/invites/accept")
def accept(body: InviteAccept, user=Depends(auth.current_user)):
    inv = db.one("SELECT * FROM invites WHERE code = ? AND expires > ?", (body.code.strip().upper(), db.now()))
    if not inv:
        raise HTTPException(404, "Invite code not found or expired")
    with db.tx() as con:
        old = con.execute("SELECT role FROM memberships WHERE user_id = ? AND elder_id = ?",
                          (user["id"], inv["elder_id"])).fetchone()
        if old is None:
            con.execute("INSERT INTO memberships(user_id, elder_id, role) VALUES (?,?,?)",
                        (user["id"], inv["elder_id"], inv["role"]))
        elif auth.ROLE_RANK[inv["role"]] > auth.ROLE_RANK[old["role"]]:      # an invite can upgrade, never downgrade
            con.execute("UPDATE memberships SET role = ? WHERE user_id = ? AND elder_id = ?",
                        (inv["role"], user["id"], inv["elder_id"]))
        con.execute("DELETE FROM invites WHERE code = ?", (inv["code"],))
    return {"elder_id": inv["elder_id"]}


@app.delete("/api/elders/{eid}/members/{uid}")
def remove_member(eid: int, uid: int, user=Depends(auth.current_user)):
    auth.require_role(user, eid, "owner")
    if uid == user["id"]:
        raise HTTPException(400, "The owner cannot remove themselves; delete the profile instead")
    with db.tx() as con:
        con.execute("DELETE FROM memberships WHERE elder_id = ? AND user_id = ?", (eid, uid))
    return {"ok": True}


# ------------------------------------------------------------ try it without a band
GUESTS_PER_HOUR = 40


def _add_demo_elders(uid):
    import simulate                                   # same personas as `python simulate.py seed`
    return simulate.add_personas(uid, replay_days=6)   # 6 days covers both stories


@app.post("/api/demo")
def add_demo(user=Depends(auth.current_user)):
    """Adds the three demo elders (21 days of synthetic data) to the logged-in account."""
    have = db.one("""SELECT COUNT(*) AS n FROM memberships m JOIN elders e ON e.id = m.elder_id
                     WHERE m.user_id = ? AND e.simulated = 1""", (user["id"],))["n"]
    if have:
        return {"ok": True, "added": 0}
    return {"ok": True, "added": len(_add_demo_elders(user["id"]))}


@app.post("/api/demo/guest")
def demo_guest(request: Request, response: Response):
    """One click from the login page: a private guest account with the three demo elders."""
    recent = db.one("SELECT COUNT(*) AS n FROM users WHERE email LIKE 'guest-%@demo.swasya' AND created_at > ?",
                    (db.now() - 3600,))["n"]
    if recent >= GUESTS_PER_HOUR:
        raise HTTPException(429, "Too many demo accounts right now. Please try again in a few minutes.")
    tag = secrets.token_hex(4)
    with db.tx() as con:
        uid = con.execute("INSERT INTO users(name, email, phone, pw_hash, created_at) VALUES (?,?,?,?,?)",
                          (f"Guest {tag[:4].upper()}", f"guest-{tag}@demo.swasya", "",
                           auth.hash_password(secrets.token_urlsafe(24)), db.now())).lastrowid
    _add_demo_elders(uid)
    _set_cookie(response, auth.create_session(uid, request.headers.get("user-agent", "")))
    return {"ok": True}


# ------------------------------------------------------------ device ingest
def _device(key):
    return db.one("SELECT id, shard, home_lat, home_lon FROM elders WHERE device_key = ?", (key or "",))


@app.api_route("/api/update", methods=["GET", "POST"], response_class=PlainTextResponse)
async def update(request: Request):
    """One reading, ThingSpeak-compatible (the SIM800L firmware only changes host + key).
    field1 HR, field2 SpO2, field3 skin temp, field4 steps, field5 lat, field6 lon,
    field7 distance from home, field8 status (+10 = position from dead reckoning).
    Optional: boot + seq make a re-sent reading a no-op; created_at = when it was measured.
    Reply: the reading id (also for a duplicate, so the device stops re-sending), "0" on error."""
    q = dict(request.query_params)
    if request.method == "POST":
        q |= dict(await request.form())
    elder = _device(q.get("api_key"))
    if not elder:
        return PlainTextResponse("0", status_code=401)
    if not ingest.allow(elder["id"], 1):
        ingest.note_rate_limited(elder)
        return PlainTextResponse("0", status_code=429, headers={"Retry-After": "5"})
    names = {"field1": "hr", "field2": "spo2", "field3": "temp", "field4": "steps", "field5": "lat", "field6": "lon",
             "field7": "dist", "field8": "status", "created_at": "ts", "seq": "seq"}
    reading = {v: q.get(k) for k, v in names.items()}
    res = ingest.ingest(elder, [reading], boot=q.get("boot"), transport=q.get("via", "gsm"))
    if res["accepted"]:
        schedule(elder["id"])
    rid = res["ids"][0] if res["ids"] else 0
    return PlainTextResponse(str(rid), status_code=200 if rid else 422)


class IngestReading(BaseModel):
    seq: Optional[int] = Field(default=None, ge=0)
    ts: Optional[float | str] = None
    hr: Optional[float] = None
    spo2: Optional[float] = None
    temp: Optional[float] = None
    steps: Optional[float] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    dist: Optional[float] = None
    status: Optional[int] = None


class IngestBatch(BaseModel):
    key: Optional[str] = Field(default=None, max_length=64)
    boot: Optional[str] = Field(default=None, max_length=16)
    transport: Literal["gsm", "wifi", "bridge", "usb", "other"] = "other"
    readings: list[IngestReading] = Field(max_length=ingest.MAX_BATCH)


@app.post("/api/ingest")
def ingest_batch(body: IngestBatch, request: Request, response: Response):
    """Batch upload (ESP32 Wi-Fi, BenchTwin bridge, USB bridge). Device key in X-Device-Key or body.
    Reply: accepted / duplicates / rejected counts and acked_through = highest seq handled, so the device can
    delete exactly those readings from its queue. 429 = slow down, keep the batch and retry."""
    elder = _device(request.headers.get("x-device-key") or body.key)
    if not elder:
        raise HTTPException(401, "Unknown device key")
    if not body.readings:
        return {"accepted": 0, "duplicates": 0, "rejected": 0, "acked_through": None}
    if not ingest.allow(elder["id"], len(body.readings)):
        ingest.note_rate_limited(elder)
        response.status_code = 429
        response.headers["Retry-After"] = "10"
        return {"error": "rate limited", "acked_through": None}
    res = ingest.ingest(elder, [r.model_dump() for r in body.readings], boot=body.boot, transport=body.transport)
    if res["accepted"]:
        schedule(elder["id"])
    res.pop("ids")
    return res


@app.get("/api/elders/{eid}/summary")
def week_summary(eid: int, user=Depends(auth.current_user)):
    """This week in plain words for the caregiver: numbers from the readings, wording by the AI when available."""
    auth.require_role(user, eid)
    from . import summary
    elder = db.one("SELECT * FROM elders WHERE id = ?", (eid,))
    return summary.week(elder, user.get("lang") or "en")


@app.get("/api/elders/{eid}/link")
def link(eid: int, user=Depends(auth.current_user)):
    """Health of the device link: readings, missing sequence numbers, duplicates ignored, values rejected."""
    auth.require_role(user, eid)
    return ingest.link_quality(eid)


@app.get("/api/health")
def health():
    return {"ok": True, "time": db.now(), "shards": db.N_SHARDS}


# ------------------------------------------------------------ web app (PWA)
@app.get("/sw.js")
def sw():
    return FileResponse(os.path.join(STATIC, "sw.js"), media_type="application/javascript",
                        headers={"Service-Worker-Allowed": "/"})


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(os.path.join(STATIC, "manifest.webmanifest"), media_type="application/manifest+json")


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"))


app.mount("/static", StaticFiles(directory=STATIC), name="static")
