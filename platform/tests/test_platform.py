import math
import os
import sys
import tempfile
import types

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_tmp = tempfile.mkdtemp()
os.environ["NN_DATA_DIR"] = os.path.join(_tmp, "data")
os.environ["NN_MODEL_DIR"] = os.path.join(_tmp, "models")
os.environ["NN_SHARDS"] = "4"
os.environ["NN_ENV_FILE"] = "none"          # tests never read the local .env
os.environ["NN_ENGINE_PERIOD"] = "3600"

from fastapi.testclient import TestClient  # noqa: E402

from app import db, engine, explain, models  # noqa: E402
from app.main import app  # noqa: E402
import simulate  # noqa: E402
import train  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def account(email, password="longpassword"):
    c = TestClient(app)
    r = c.post("/api/auth/register", json={"name": "Test User", "email": email, "phone": "+919000000000", "password": password})
    assert r.status_code == 200, r.text
    return c


# ---------------------------------------------------------------- statistics
def test_news2_lite():
    assert engine.news2_lite(75, 97) == 0
    assert engine.news2_lite(135, 90) == 6
    assert engine.news2_lite(45, 94) == 2


def test_cusum_detects_sustained_shift_not_spike():
    assert engine.cusum([0, 0, 8, 0, 0, 0])[1] == 0              # one spike: no alarm
    assert engine.cusum([2] * 12)[1] > 0                          # sustained +2 sigma: alarm


def test_wilson_interval():
    lo, hi = train.wilson(0, 14)
    assert lo == 0 and 0.2 < hi < 0.25
    lo, hi = train.wilson(50, 100)
    assert 0.40 < lo < 0.41 and 0.59 < hi < 0.60


def test_sensitivity_from_feedback():
    assert models.sensitivity_from(0, 0) == 1.0
    assert models.sensitivity_from(0, 6) == 0.5                  # many false alarms: stricter, clipped
    assert models.sensitivity_from(6, 0) == 2.0


# ---------------------------------------------------------------- engine on sharded demo data
def test_personas_spread_over_shards_and_get_expected_states(client):
    simulate.seed()
    rows = db.query("SELECT id, name, shard FROM elders WHERE simulated = 1")
    assert len({r["shard"] for r in rows}) == 3                   # three elders, three different shards
    states = {}
    for r in rows:
        states[r["name"]] = db.one("SELECT state FROM assessments WHERE elder_id = ?", (r["id"],), name=r["shard"])["state"]
        assert db.one("SELECT COUNT(*) AS n FROM readings WHERE elder_id = ?", (r["id"],), name=r["shard"])["n"] > 1900
        other = (r["shard"] + 1) % db.N_SHARDS
        assert db.one("SELECT COUNT(*) AS n FROM readings WHERE elder_id = ?", (r["id"],), name=other)["n"] == 0
    assert states == {"Ramesh": "green", "Lakshmi": "red", "Shankar": "sos"}


def test_rollups_match_raw(client):
    e = db.one("SELECT id, shard FROM elders WHERE name = 'Ramesh' AND simulated = 1")
    raw = db.one("SELECT COUNT(*) AS n, SUM(steps) AS s FROM readings WHERE elder_id = ?", (e["id"],), name=e["shard"])
    agg = db.one("SELECT SUM(n) AS n, SUM(steps) AS s FROM rollups WHERE elder_id = ?", (e["id"],), name=e["shard"])
    assert raw["n"] == agg["n"] and math.isclose(raw["s"], agg["s"])


def test_population_finetune_and_http_fallback(client):
    train.population(real_only=False)
    e = db.one("SELECT id FROM elders WHERE name = 'Lakshmi' AND simulated = 1")
    r = engine.process_elder(e["id"])
    assert "population-finetuned" in r["ai"]["model"]
    dead = models.HttpModel("http://127.0.0.1:9/never", "k", 0.5, models._builtin)
    X = np.zeros((300, 7))
    out = dead.score(e["id"], X, X[:5], 1, 1.0)
    assert out and "external API failed" in out["model"] and len(out["flags"]) == 5


def test_no_data_is_insufficient_not_healthy(client):
    c = account("empty@test.in")
    eid = c.post("/api/elders", json={"name": "Nobody"}).json()["id"]
    engine.process_elder(eid)
    assert c.get(f"/api/elders/{eid}").json()["assessment"]["state"] == "insufficient"


# ---------------------------------------------------------------- API + access control
def test_ingest_access_feedback_and_invites(client):
    owner = account("owner@test.in")
    r = owner.post("/api/elders", json={"name": "Amma", "age": 79, "home_lat": 12.97, "home_lon": 77.59, "radius_m": 200})
    eid, key = r.json()["id"], r.json()["device_key"]
    assert db.shard_of(eid) == eid % db.N_SHARDS

    assert client.get("/api/update", params={"api_key": "WRONG", "field1": 70}).status_code == 401
    far_lat = 12.97 + 500 / 110540
    r = client.get("/api/update", params={"api_key": key, "field1": 101, "field2": 95, "field3": 33.9, "field4": 0,
                                          "field5": far_lat, "field6": 77.59, "field8": 2})
    assert r.status_code == 200 and int(r.text) > 0
    engine.process_elder(eid)
    a = owner.get(f"/api/elders/{eid}").json()["assessment"]
    assert a["state"] == "sos" and a["explain"]["source"] == "template"
    assert math.isclose(a["latest"]["home_dist"], 500, rel_tol=0.02)
    alerts = owner.get(f"/api/elders/{eid}/alerts").json()
    assert {x["kind"] for x in alerts} >= {"event_fall", "outside_now"}
    red = next(x for x in alerts if x["level"] == "red")

    stranger = account("stranger@test.in")
    assert stranger.get(f"/api/elders/{eid}").status_code == 404
    assert stranger.get(f"/api/elders/{eid}/readings").status_code == 404
    assert stranger.post(f"/api/elders/{eid}/alerts/{red['id']}/ack").status_code == 404

    code = owner.post(f"/api/elders/{eid}/invites", json={"role": "viewer"}).json()["code"]
    assert stranger.post("/api/invites/accept", json={"code": code}).status_code == 200
    view = stranger.get(f"/api/elders/{eid}").json()
    assert view["role"] == "viewer" and "device_key" not in view
    assert stranger.post(f"/api/elders/{eid}/alerts/{red['id']}/ack").status_code == 403
    assert stranger.post(f"/api/elders/{eid}/alerts/{red['id']}/feedback", json={"useful": False}).status_code == 403
    assert stranger.patch(f"/api/elders/{eid}", json={"radius_m": 900}).status_code == 403
    assert stranger.post("/api/invites/accept", json={"code": code}).status_code == 404   # one use

    assert owner.post(f"/api/elders/{eid}/alerts/{red['id']}/ack").status_code == 200
    fb = owner.post(f"/api/elders/{eid}/alerts/{red['id']}/feedback", json={"useful": False}).json()
    assert fb["sensitivity"] < 1.0
    assert any(f["level"] == "sos" for f in owner.get("/api/feed").json())


def test_ingest_no_duplicates_no_overwrite_validation_and_link_stats(client):
    owner = account("ingest@test.in")
    r = owner.post("/api/elders", json={"name": "Link", "home_lat": 12.97, "home_lon": 77.59}).json()
    eid, key = r["id"], r["device_key"]
    batch = {"boot": "A1B2", "transport": "bridge",
             "readings": [{"seq": i, "hr": 70 + i, "spo2": 97, "temp": 33.5, "steps": 3, "status": 0} for i in range(1, 11)]}
    first = client.post("/api/ingest", json=batch, headers={"X-Device-Key": key}).json()
    assert first == {"accepted": 10, "duplicates": 0, "rejected": 0, "acked_through": 10}
    again = client.post("/api/ingest", json=batch, headers={"X-Device-Key": key}).json()     # lost reply, device re-sends
    assert again["accepted"] == 0 and again["duplicates"] == 10 and again["acked_through"] == 10
    shard = db.shard_of(eid)
    assert db.one("SELECT COUNT(*) AS n FROM readings WHERE elder_id = ?", (eid,), name=shard)["n"] == 10
    assert db.one("SELECT SUM(n) AS n FROM rollups WHERE elder_id = ?", (eid,), name=shard)["n"] == 10   # rollups not double-counted
    # same seq after a reboot is a new reading (new boot id), never an overwrite of the old one
    client.post("/api/ingest", json={"boot": "C3D4", "readings": [{"seq": 1, "hr": 99}]}, headers={"X-Device-Key": key})
    assert db.one("SELECT hr FROM readings WHERE elder_id = ? AND boot = 'A1B2' AND seq = 1", (eid,), name=shard)["hr"] == 71
    # impossible values are dropped and counted; the rest of the reading is kept
    bad = client.post("/api/ingest", json={"boot": "A1B2", "readings": [{"seq": 12, "hr": 400, "spo2": 120, "temp": -127, "steps": 4}]},
                      headers={"X-Device-Key": key}).json()
    assert bad["accepted"] == 1 and bad["rejected"] == 3
    row = db.one("SELECT hr, spo2, temp, steps FROM readings WHERE elder_id = ? AND seq = 12", (eid,), name=shard)
    assert row == {"hr": None, "spo2": None, "temp": None, "steps": 4}
    # single-reading route is idempotent too and answers the same id for a duplicate
    q = {"api_key": key, "field1": 72, "boot": "A1B2", "seq": 13}
    id1, id2 = client.get("/api/update", params=q).text, client.get("/api/update", params=q).text
    assert id1 == id2 and int(id1) > 0
    link = owner.get(f"/api/elders/{eid}/link").json()
    assert link["missing"] == 1                       # seq 11 never arrived (boot A1B2: 1..13, 12 stored)
    assert link["duplicates_ignored"] == 11 and link["values_rejected"] == 3
    assert client.post("/api/ingest", json={"readings": []}, headers={"X-Device-Key": "WRONG"}).status_code == 401


def test_ingest_rate_limit_keeps_batch_for_retry(client):
    from app import ingest as ing
    owner = account("rate@test.in")
    r = owner.post("/api/elders", json={"name": "Flood"}).json()
    big = {"boot": "Z9", "readings": [{"seq": i, "hr": 70} for i in range(1, 501)]}
    assert client.post("/api/ingest", json=big, headers={"X-Device-Key": r["device_key"]}).status_code == 200
    big2 = {"boot": "Z9", "readings": [{"seq": i, "hr": 70} for i in range(501, 1001)]}
    res = client.post("/api/ingest", json=big2, headers={"X-Device-Key": r["device_key"]})
    assert res.status_code == 429 and res.json()["acked_through"] is None    # nothing acked: device keeps its queue
    assert len(big2["readings"]) <= ing.MAX_BATCH


def test_benchtwin_bridge_cors_only_for_device_routes(client):
    pre = {"Origin": "https://benchtwin.com", "Access-Control-Request-Method": "GET",
           "Access-Control-Request-Private-Network": "true"}
    r = client.options("/api/update", headers=pre)
    assert r.status_code == 204
    assert r.headers["access-control-allow-origin"] == "https://benchtwin.com"
    assert r.headers["access-control-allow-private-network"] == "true"
    assert "access-control-allow-credentials" not in r.headers               # never with cookies
    assert "access-control-allow-origin" not in client.get("/api/health", headers={"Origin": "https://evil.example"}).headers
    assert "access-control-allow-origin" not in client.get("/api/elders", headers={"Origin": "https://benchtwin.com"}).headers


def test_long_range_uses_rollups(client):
    c = TestClient(app)
    c.post("/api/auth/login", json={"email": simulate.DEMO_EMAIL, "password": simulate.DEMO_PASSWORD})
    eid = db.one("SELECT id FROM elders WHERE name = 'Ramesh' AND simulated = 1")["id"]
    short = c.get(f"/api/elders/{eid}/readings?hours=24").json()
    long = c.get(f"/api/elders/{eid}/readings?hours=336").json()
    raw = c.get(f"/api/elders/{eid}/readings?hours=336&raw=1").json()
    assert short["resolution"] == "raw" and long["resolution"] == "hour"
    assert len(long["ts"]) < len(raw["ts"]) / 3


# ---------------------------------------------------------------- accounts
def test_account_profile_password_and_login_limit(client):
    c = account("me@test.in")
    assert c.patch("/api/me", json={"name": "Kavya", "lang": "kn"}).status_code == 200
    assert c.get("/api/me").json()["lang"] == "kn"
    for code in ("hi", "ta", "te", "ml", "mr", "ur"):
        assert c.patch("/api/me", json={"lang": code}).status_code == 200
    assert c.patch("/api/me", json={"lang": "xx"}).status_code == 422
    other = TestClient(app)
    assert other.post("/api/auth/login", json={"email": "me@test.in", "password": "longpassword"}).status_code == 200
    assert c.post("/api/me/password", json={"current": "wrong-one", "new": "newpassword1"}).status_code == 400
    assert c.post("/api/me/password", json={"current": "longpassword", "new": "newpassword1"}).status_code == 200
    assert other.get("/api/me").status_code == 401                # other devices signed out
    assert c.get("/api/me").status_code == 200                    # this device keeps a fresh session
    bad = TestClient(app)
    codes = [bad.post("/api/auth/login", json={"email": "me@test.in", "password": "nope-nope"}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_delete_removes_everything(client):
    c = account("del@test.in")
    r = c.post("/api/elders", json={"name": "Temp"}).json()
    client.get("/api/update", params={"api_key": r["device_key"], "field1": 70})
    shard = db.shard_of(r["id"])
    assert c.delete(f"/api/elders/{r['id']}").status_code == 200
    assert db.one("SELECT COUNT(*) AS n FROM readings WHERE elder_id = ?", (r["id"],), name=shard)["n"] == 0
    assert db.one("SELECT COUNT(*) AS n FROM rollups WHERE elder_id = ?", (r["id"],), name=shard)["n"] == 0


# ---------------------------------------------------------------- Claude explanation layer (mocked: no paid calls)
def _fake_response(stop_reason, text):
    return types.SimpleNamespace(stop_reason=stop_reason, content=[types.SimpleNamespace(type="text", text=text)])


def test_explain_uses_claude_and_falls_back(monkeypatch):
    sig = [{"key": "hf_pattern", "level": "red", "title": "Heart-strain pattern", "detail": "Resting pulse +10 bpm."}]
    calls = {}

    class FakeMessages:
        def create(self, **kw):
            calls.update(kw)
            return _fake_response("end_turn", "Amma's resting pulse is higher than usual. Please check on her and call her doctor.")

    fake = types.SimpleNamespace(beta=types.SimpleNamespace(messages=FakeMessages()))
    monkeypatch.setattr(explain, "ENABLED", True)
    monkeypatch.setattr(explain, "_client", fake)
    explain._cache.clear()
    out = explain.explain(sig)
    assert out["source"].startswith("claude") and "doctor" in out["text"]
    assert calls["model"] == "claude-opus-5-5" and calls["fallbacks"] == "default"
    assert "Amma" not in calls["messages"][0]["content"]          # no name sent, only signals

    FakeMessages.create = lambda self, **kw: _fake_response("refusal", "")
    explain._cache.clear()
    assert explain.explain(sig)["source"] == "template"
