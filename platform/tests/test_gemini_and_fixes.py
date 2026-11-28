"""Gemini hybrid review, tuning dataset, and fixes from the code review.

Runs after test_platform.py's setup: that module sets the temporary data directory and seeds the personas.
"""
import json
from datetime import datetime, timezone

import pytest

import test_platform as tp  # noqa: F401  (sets NN_DATA_DIR etc. before the app is imported)
from test_platform import account, client  # noqa: F401  (fixture)
from app import ai_review, db, engine, explain, gemini, ingest  # noqa: E402
import simulate  # noqa: E402
import train  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def seeded(client):                                     # noqa: F811  (client starts the app: creates the database)
    if not db.query("SELECT id FROM elders WHERE simulated = 1"):
        simulate.seed()


def _elder(name):
    return db.one("SELECT * FROM elders WHERE name = ? AND simulated = 1", (name,))


def _run(eid):
    """Process like the server does; return the stored assessment (after any review re-run)."""
    engine.process_elder(eid)
    row = db.one("SELECT payload FROM assessments WHERE elder_id = ?", (eid,), name=db.shard_of(eid))
    return json.loads(row["payload"])


def _clear_review(eid):
    with db.tx(db.shard_of(eid)) as con:
        con.execute("UPDATE model_state SET ai_review = NULL WHERE elder_id = ?", (eid,))
        con.execute("DELETE FROM alerts WHERE elder_id = ? AND kind = 'ai_review'", (eid,))


@pytest.fixture
def fake_gemini(monkeypatch):
    sent = []
    answer = {}

    def generate_json(system, text, schema, max_tokens=1500, model=None):
        sent.append(text)
        return dict(answer)

    monkeypatch.setenv("NN_LLM", "gemini")
    monkeypatch.setattr(gemini, "configured", lambda: True)
    monkeypatch.setattr(gemini, "generate_json", generate_json)
    monkeypatch.setattr(ai_review, "SYNC", True)
    return sent, answer


# ---------------------------------------------------------------- grounding
def test_grounding_drops_invented_numbers():
    case = {"z_vs_usual": {"hr": 2.47}, "findings": [{"detail": "Resting pulse +10 bpm vs normal"}], "activity": {"ratio": 0.62}}
    allowed = ai_review.allowed_numbers(case)
    assert ai_review.grounded("Resting pulse z 2.5, up 10 bpm, steps 38% lower over 3 days", allowed)
    assert not ai_review.grounded("SpO2 fell to 86%", allowed)                    # 86 is not in the input
    assert ai_review.grounded("Oxygen matches the last 14 days.", allowed)        # a time window, not an SpO2 value
    pulse86 = ai_review.allowed_numbers({"hourly_last_24h": [{"pulse": 86.0, "spo2": 95.5}]})
    assert ai_review.grounded("Pulse reached 86 bpm", pulse86)
    assert not ai_review.grounded("Oxygen dropped to 86%", pulse86)              # same number, wrong quantity
    v = ai_review.validate({"risk": "yellow", "confidence": 0.9, "pathway": "heart_strain",
                            "reasons": ["Pulse up 10 bpm", "Oxygen 86%"], "family_message": "Pulse is 131 bpm.",
                            "check_next": []}, case)
    assert v["reasons"] == ["Pulse up 10 bpm"] and v["dropped_reasons"] == 1 and v["family_message"] is None
    assert ai_review.validate({"risk": "purple"}, case) is None


# ---------------------------------------------------------------- hybrid rule
def test_gemini_can_raise_green_to_watch_but_never_lower_or_go_red(fake_gemini):
    sent, answer = fake_gemini
    ramesh, lakshmi = _elder("Ramesh"), _elder("Lakshmi")
    for e in (ramesh, lakshmi):
        _clear_review(e["id"])
    assert engine.assess(ramesh)["state"] == "green"

    answer.update(risk="red", confidence=0.95, pathway="mobility_decline",
                  reasons=["Activity has been lower than usual for several days."],
                  family_message="Please check on him today.", check_next=["Ask about pain"])
    r = _run(ramesh["id"])
    assert r["state"] == "yellow" and r["ai_review"]["raised"]                    # a red request becomes watch only
    assert any(s["key"] == "ai_review" and s["level"] == "yellow" for s in r["signals"])
    assert r["explain"]["source"].startswith("gemini")
    prompt = sent[-1]
    assert "Ramesh" not in prompt and '"lat"' not in prompt and "+91" not in prompt   # de-identified
    n_calls = len(sent)
    assert _run(ramesh["id"])["state"] == "yellow"                               # the raise persists
    assert len(sent) == n_calls                                                  # unchanged picture: no new request

    _clear_review(ramesh["id"])
    answer.update(risk="yellow", confidence=0.4)                                 # low confidence: no raise
    assert _run(ramesh["id"])["state"] == "green"
    _clear_review(ramesh["id"])
    answer.update(confidence=0.9, reasons=["Resting pulse is 131 bpm."])        # invented number: no raise
    r = _run(ramesh["id"])
    assert r["state"] == "green" and r["ai_review"]["grounded"] is False

    before = engine.assess(lakshmi)["state"]
    assert before in ("red", "sos")
    answer.update(risk="green", confidence=0.99, reasons=["Looks fine."])
    r = _run(lakshmi["id"])
    assert r["state"] == before and r["ai_review"]["agrees"] is False           # Gemini never lowers
    for e in (ramesh, lakshmi):
        _clear_review(e["id"])


def test_gemini_failure_falls_back(monkeypatch):
    monkeypatch.setenv("NN_LLM", "gemini")
    monkeypatch.setattr(gemini, "configured", lambda: True)
    monkeypatch.setattr(gemini, "generate_json", lambda *a, **k: None)
    monkeypatch.setattr(ai_review, "SYNC", True)
    e = _elder("Ramesh")
    _clear_review(e["id"])
    r = _run(e["id"])
    assert r["state"] == "green" and "ai_review" not in r
    assert ai_review.stored(e["id"])["failed"] is True
    _clear_review(e["id"])


def test_review_is_off_without_key(monkeypatch):
    monkeypatch.setenv("NN_LLM", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr(gemini, "_client", None)
    monkeypatch.setattr(gemini, "VERTEX", False)
    assert not ai_review.enabled()


def test_explain_with_gemini_provider(monkeypatch):
    monkeypatch.setattr(explain, "PROVIDER", "gemini")
    monkeypatch.setattr(gemini, "configured", lambda: True)
    monkeypatch.setattr(gemini, "generate_text", lambda system, text, max_tokens=512: "Please check on her today.")
    explain._cache.clear()
    out = explain.explain([{"key": "k", "level": "yellow", "title": "Oxygen lower than usual", "detail": "SpO2 z -2.6."}])
    assert out["source"].startswith("gemini") and "check" in out["text"]
    monkeypatch.setattr(gemini, "generate_text", lambda *a, **k: None)
    explain._cache.clear()
    assert explain.explain([{"key": "k2", "level": "yellow", "title": "T", "detail": "D"}])["source"] == "template"


# ---------------------------------------------------------------- Vertex AI tuning dataset
def test_gemini_tuning_dataset_format(tmp_path):
    counts = train.gemini_dataset(str(tmp_path), 14, False, 12)
    assert counts["train"] > 0
    for name in ("gemini_train.jsonl", "gemini_val.jsonl"):
        for line in open(tmp_path / name, encoding="utf-8"):
            ex = json.loads(line)
            assert [c["role"] for c in ex["contents"]] == ["user", "model"]
            assert ex["systemInstruction"]["parts"][0]["text"]
            target = json.loads(ex["contents"][1]["parts"][0]["text"])
            assert set(ai_review.SCHEMA["required"]) <= set(target)
            case = json.loads(ex["contents"][0]["parts"][0]["text"])["case"]
            assert "lat" not in case["latest"] and "lon" not in case["latest"]
            assert not any(n in line for n in ("Lakshmi", "Ramesh", "Shankar"))


# ---------------------------------------------------------------- fixes from the code review
def test_news2_with_missing_pulse_does_not_crash(client):
    owner = account("nopulse@test.in")
    r = owner.post("/api/elders", json={"name": "NoPulse", "home_lat": 12.97, "home_lon": 77.59}).json()
    now = db.now()
    rows = [{"seq": i, "ts": now - 600 + 60 * i, "hr": 0, "spo2": 88, "temp": 33.5, "steps": 0} for i in range(10)]
    assert client.post("/api/ingest", headers={"X-Device-Key": r["device_key"]},
                       json={"boot": "NP1", "readings": rows}).status_code == 200
    res = engine.process_elder(r["id"])
    news = next(s for s in res["signals"] if s["key"] == "news2")
    assert news["detail"] == "SpO2 88%."


def test_escalation_is_not_swallowed_by_dedupe():
    owner = account("escalate@test.in")
    eid = owner.post("/api/elders", json={"name": "Esc", "home_lat": 12.97, "home_lon": 77.59}).json()["id"]
    e = db.one("SELECT * FROM elders WHERE id = ?", (eid,))
    now = db.now()

    def result(level):
        return {"ts": now, "state": level, "score": 0,
                "signals": [{"key": "night_wander", "level": level, "title": "t", "detail": "d"}]}
    engine._store(e, result("yellow"))
    engine._store(e, result("yellow"))                                           # same level: deduplicated
    engine._store(e, result("red"))                                              # escalation: a new alert
    levels = [a["level"] for a in db.query("SELECT level FROM alerts WHERE elder_id = ? ORDER BY id", (eid,),
                                            name=db.shard_of(eid))]
    assert levels == ["yellow", "red"]


def test_iso_time_keeps_offset_and_session_token_is_hashed():
    want = int(datetime(2026, 11, 27, 4, 30, tzinfo=timezone.utc).timestamp())
    assert ingest._time("2026-11-27T10:00:00+05:30", 2 ** 40) == want
    assert ingest._time("2026-11-27T04:30:00", 2 ** 40) == want                  # no offset = UTC
    c = account("hash@test.in")
    token = c.cookies.get("nn_session")
    assert token and db.one("SELECT 1 FROM sessions WHERE token = ?", (token,)) is None
    assert c.get("/api/me").status_code == 200


def test_invite_can_upgrade_role():
    owner = account("upowner@test.in")
    eid = owner.post("/api/elders", json={"name": "Up", "home_lat": 12.97, "home_lon": 77.59}).json()["id"]
    fam = account("upfam@test.in")
    for role in ("viewer", "guardian"):
        code = owner.post(f"/api/elders/{eid}/invites", json={"role": role}).json()["code"]
        assert fam.post("/api/invites/accept", json={"code": code}).status_code == 200
    assert fam.get(f"/api/elders/{eid}").json()["role"] == "guardian"


def test_new_run_after_silence_is_not_insufficient(client):
    """A device (or a BenchTwin run) that was silent for hours and now sends every 10 s is judged on
    the current run, and readings batched in the same second do not break the rate estimate."""
    owner = account("rerun@test.in")
    r = owner.post("/api/elders", json={"name": "Rerun", "home_lat": 12.97, "home_lon": 77.59}).json()
    now = db.now()
    old = [{"seq": i, "ts": now - 5 * 3600 + 10 * i, "hr": 72, "spo2": 97, "temp": 33.0, "steps": 0} for i in range(5)]
    new = [{"seq": i, "ts": now - 60 + 10 * i, "hr": 72, "spo2": 97, "temp": 33.0, "steps": 0} for i in range(6)]
    same_second = [{"seq": i, "hr": 72, "spo2": 97, "temp": 33.0, "steps": 0} for i in range(3)]   # no ts: arrival time
    key = {"X-Device-Key": r["device_key"]}
    assert client.post("/api/ingest", headers=key, json={"boot": "OLD1", "readings": old}).status_code == 200
    assert client.post("/api/ingest", headers=key, json={"boot": "NEW1", "readings": new}).status_code == 200
    assert client.post("/api/ingest", headers=key, json={"boot": "NEW2", "readings": same_second}).status_code == 200
    res = engine.process_elder(r["id"])
    assert res["state"] != "insufficient" and res["coverage"] >= 0.8, (res["state"], res.get("coverage"))


# ---------------------------------------------------------------- OpenRouter provider (offline)
def test_openrouter_request_and_fallback(monkeypatch):
    import io
    import urllib.error
    from app import openrouter
    sent = {}

    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(req, timeout=None):
        sent["body"] = json.loads(req.data)
        sent["auth"] = req.get_header("Authorization")
        answer = {"risk": "yellow", "confidence": 0.8, "pathway": "none", "reasons": ["ok"],
                  "family_message": "Please check on them.", "check_next": []}
        return Resp(json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(answer)}}]}).encode())

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")
    monkeypatch.setattr(openrouter.urllib.request, "urlopen", fake_urlopen)
    out = openrouter.generate_json("sys", "text", ai_review.SCHEMA)
    assert out["risk"] == "yellow"
    b = sent["body"]
    assert b["provider"]["data_collection"] == "deny" and "temperature" not in b
    schema = b["response_format"]["json_schema"]["schema"]
    assert schema["additionalProperties"] is False and set(schema["required"]) == set(schema["properties"])
    assert sent["auth"] == "Bearer test-key-not-real" and "test-key-not-real" not in json.dumps(b)

    def failing(req, timeout=None):
        raise urllib.error.HTTPError(openrouter.URL, 404, "x", {}, io.BytesIO(b'{"error":{"message":"no endpoints"}}'))
    monkeypatch.setattr(openrouter.urllib.request, "urlopen", failing)
    assert openrouter.generate_json("sys", "text", ai_review.SCHEMA) is None
    monkeypatch.delenv("OPENROUTER_API_KEY")
    assert not openrouter.configured() and openrouter.generate_text("s", "t") is None


def test_llm_falls_back_to_second_provider(monkeypatch):
    from app import llm, openrouter
    monkeypatch.setenv("NN_LLM", "openrouter")
    monkeypatch.setenv("NN_LLM_FALLBACK", "gemini")
    monkeypatch.setattr(openrouter, "configured", lambda: True)
    monkeypatch.setattr(gemini, "configured", lambda: True)
    monkeypatch.setattr(openrouter, "generate_json", lambda *a, **k: None)            # main provider fails
    monkeypatch.setattr(gemini, "generate_json", lambda *a, **k: {"risk": "green"})
    monkeypatch.setattr(llm, "_last", {"name": None})
    assert llm.generate_json("s", "t", {}) == {"risk": "green"}
    assert llm.model_name().startswith("gemini")
    monkeypatch.setattr(gemini, "configured", lambda: False)                            # backup without a key: skipped
    assert [n for n, _ in llm.chain()] == ["openrouter"]


# ---------------------------------------------------------------- first-time user experience (strict review fixes)
def test_friendly_form_errors_and_phone_formats(client):
    r = client.post("/api/auth/register", json={"name": "A", "email": "nope", "password": "1"})
    assert r.status_code == 422
    msg = r.json()["detail"]
    assert isinstance(msg, str) and "Password must be at least 8 characters" in msg and "name@example.com" in msg
    assert "pattern" not in msg and "String should" not in msg
    for phone in ("98450-12345", "(+91) 98450 12345", "+91.98450.12345"):
        r = client.post("/api/auth/register", json={"name": "Phone Test", "email": f"ph{abs(hash(phone)) % 10**8}@test.in",
                                                     "phone": phone, "password": "longpassword"})
        assert r.status_code == 200, (phone, r.text)
    r = client.post("/api/auth/register", json={"name": "Phone Test", "email": "badphone@test.in", "phone": "12345", "password": "longpassword"})
    assert r.status_code == 422 and "Mobile number" in r.json()["detail"]


def test_demo_guest_and_demo_elders(client):
    from fastapi.testclient import TestClient
    from app.main import app as fastapi_app
    g = TestClient(fastapi_app)
    r = g.post("/api/demo/guest")
    assert r.status_code == 200
    names = sorted(e["name"] for e in g.get("/api/elders").json())
    assert names == ["Lakshmi", "Ramesh", "Shankar"]
    states = {e["name"]: e["state"] for e in g.get("/api/elders").json()}
    assert states["Ramesh"] == "green" and states["Lakshmi"] in ("red", "sos") and states["Shankar"] == "sos"
    assert g.post("/api/demo").json()["added"] == 0                      # never doubles up
    u = account("demoadd@test.in")
    assert u.post("/api/demo").json()["added"] == 3
    assert TestClient(fastapi_app).post("/api/demo").status_code == 401   # needs a login
    for c in (g, u):                                                       # leave no extra demo elders behind
        for e in c.get("/api/elders").json():
            db.delete_elder_data(e["id"])


def test_sleep_and_weekly_summary(client):
    from app import summary
    from fastapi.testclient import TestClient
    from app.main import app as fastapi_app
    g = TestClient(fastapi_app)
    g.post("/api/demo/guest")
    lak = next(e for e in g.get("/api/elders").json() if e["name"] == "Lakshmi")
    a = g.get(f"/api/elders/{lak['id']}").json()["assessment"]
    assert a["sleep"]["usual_h"] and a["sleep"]["last_h"] < a["sleep"]["usual_h"]     # broken sleep in her story
    w = g.get(f"/api/elders/{lak['id']}/summary").json()
    assert w["source"] == "template" and "This is not a diagnosis." in w["text"] and "steps a day" in w["text"]
    assert w["facts"]["usual_sleep_hours"] and w["facts"]["red_or_sos_alerts"] >= 1
    stranger = account("nosummary@test.in")
    assert stranger.get(f"/api/elders/{lak['id']}/summary").status_code == 404
    assert summary.template(None).startswith("No readings yet")
    for e in g.get("/api/elders").json():
        db.delete_elder_data(e["id"])


def test_today_summary_for_a_new_band_and_clean_ai_text(client, monkeypatch):
    """A band that started today (BenchTwin): the summary tells today's events with times, as a table + timeline.
    AI text is cleaned and dropped when it invents a number, for the summary and the alert message."""
    import time as _t
    from app import llm, summary
    owner = account("today@test.in")
    r = owner.post("/api/elders", json={"name": "Today", "home_lat": 12.97, "home_lon": 77.59, "radius_m": 150}).json()
    eid, key = r["id"], {"X-Device-Key": r["device_key"]}
    now = _t.time()
    rows = [{"seq": i + 1, "ts": now - 3600 + i * 60, "hr": 74, "spo2": 97, "temp": 33.6, "steps": 2, "status": 0} for i in range(50)]
    rows.append({"seq": 51, "ts": now - 60, "hr": 104, "spo2": 95, "temp": 33.8, "steps": 0, "status": 2})
    assert client.post("/api/ingest", json={"boot": "T1", "transport": "bridge", "readings": rows}, headers=key).json()["accepted"] == 51
    engine.process_elder(eid)
    w = owner.get(f"/api/elders/{eid}/summary").json()
    assert w["mode"] == "today" and w["title"] == "Today so far"
    assert any(e["level"] == "sos" and "Fall" in e["title"] for e in w["events"])
    assert w["text"].startswith("At ") and "call 112" in w["text"] and "This is not a diagnosis." in w["text"]
    assert {x["label"] for x in w["rows"]} >= {"Pulse", "Oxygen (SpO2)", "Readings"}

    # cleaning: markdown, bullets and long dashes go; a ramble is refused
    assert llm.clean_text("**Call** now — then:\n- check\n- rest") == "Call now, then: check. rest."
    assert llm.clean_text(". ".join(["word"] * 40)) is None

    # the AI rewrite is kept only when grounded
    monkeypatch.setattr(llm, "configured", lambda: True)
    monkeypatch.setattr(llm, "generate_text", lambda *a, **k: "Pulse reached 150 bpm at 03:15. This is not a diagnosis.")
    summary._cache.clear()
    assert owner.get(f"/api/elders/{eid}/summary").json()["source"] == "template"       # 150 was never measured
    good = f"At {w['events'][0]['time']} the band found a fall. Call them now. This is not a diagnosis."
    monkeypatch.setattr(llm, "generate_text", lambda *a, **k: good)
    monkeypatch.setattr(llm, "model_name", lambda: "test-model")
    summary._cache.clear()
    w2 = owner.get(f"/api/elders/{eid}/summary").json()
    assert w2["source"] == "test-model" and w2["text"] == good

    assert explain._grounded("Call them now. If there is no answer, call 112.", "- [sos] Fall detected: status 2")
    assert not explain._grounded("Pulse was 140 bpm after the fall.", "- [sos] Fall detected: status 2")
    db.delete_elder_data(eid)


def test_client_ip_behind_a_tunnel(monkeypatch):
    """Phones reaching the server through a tunnel all arrive from 127.0.0.1; with NN_TRUST_PROXY=1 each
    phone is told apart by the proxy header, so one judge's wrong passwords never lock out the others."""
    from types import SimpleNamespace
    from app import main
    req = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"),
                          headers={"cf-connecting-ip": "49.37.1.2", "x-forwarded-for": "10.0.0.9, 127.0.0.1"})
    monkeypatch.setattr(main, "TRUST_PROXY", False)
    assert main._client_ip(req) == "127.0.0.1"                 # never trust a header that anyone can send
    monkeypatch.setattr(main, "TRUST_PROXY", True)
    assert main._client_ip(req) == "49.37.1.2"
    req.headers = {"x-forwarded-for": "10.0.0.9, 127.0.0.1"}
    assert main._client_ip(req) == "10.0.0.9"


def test_web_push_encryption_and_vapid_are_correct():
    """Decrypt a push message the way a phone does (RFC 8291) and check the VAPID signature (RFC 8292)."""
    import base64
    import json as _json
    import struct
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from app import push
    ua = ec.generate_private_key(ec.SECP256R1())                      # the phone's key pair
    ua_pub = push._raw_public(ua.public_key())
    auth = b"0123456789abcdef"
    body = push.encrypt(b'{"title":"SOS"}', push.b64u(ua_pub), push.b64u(auth))
    salt, rs, idlen = body[:16], *struct.unpack("!IB", body[16:21])
    as_pub, ct = body[21:21 + idlen], body[21 + idlen:]
    assert rs == 4096 and idlen == 65
    shared = ua.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))
    ikm = push._hkdf(auth, shared, b"WebPush: info\x00" + ua_pub + as_pub, 32)
    cek = push._hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = push._hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    assert AESGCM(cek).decrypt(nonce, ct, None) == b'{"title":"SOS"}\x02'

    hdr = push.vapid_header("https://fcm.googleapis.com/fcm/send/abc")
    jwt, k = hdr[len("vapid t="):].split(", k=")
    h, c, sig = jwt.split(".")
    claims = _json.loads(base64.urlsafe_b64decode(c + "=="))
    assert claims["aud"] == "https://fcm.googleapis.com" and claims["exp"] > 0 and claims["sub"].startswith(("mailto:", "https:"))
    raw = push.unb64u(sig)
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push.unb64u(k))
    pub.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")),
               f"{h}.{c}".encode(), ec.ECDSA(hashes.SHA256()))           # raises if the signature is wrong
    assert k == push.public_key()
    assert push.allowed_endpoint("https://fcm.googleapis.com/fcm/send/x")
    assert push.allowed_endpoint("https://wns2-bl2p.notify.windows.com/w/?token=x")
    assert not push.allowed_endpoint("http://fcm.googleapis.com/x")       # not https
    assert not push.allowed_endpoint("https://127.0.0.1/admin")           # never a local or chosen address
    assert not push.allowed_endpoint("https://evil.example/fcm.googleapis.com")


def test_push_subscribe_alerts_cancel_and_handled(client, monkeypatch):
    import time as _t
    from app import push
    sent = []
    monkeypatch.setattr(push, "to_elder_family", lambda eid, msg, urgent=True: sent.append((eid, msg, urgent)) or 1)
    owner = account("pushowner@test.in")
    viewer = account("pushviewer@test.in")
    assert owner.get("/api/push/key").json()["key"] == push.public_key()
    good = {"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": "B" + "A" * 86, "auth": "A" * 22}}
    assert owner.post("/api/push/subscribe", json=good).status_code == 200
    assert owner.post("/api/push/subscribe", json={**good, "endpoint": "https://127.0.0.1/x"}).status_code == 422
    assert db.one("SELECT COUNT(*) AS n FROM push_subs WHERE endpoint = ?", (good["endpoint"],))["n"] == 1

    r = owner.post("/api/elders", json={"name": "Pushy", "home_lat": 12.97, "home_lon": 77.59}).json()
    eid, key = r["id"], {"X-Device-Key": r["device_key"]}
    code = owner.post(f"/api/elders/{eid}/invites", json={"role": "viewer"}).json()["code"]
    viewer.post("/api/invites/accept", json={"code": code})
    now = _t.time()
    rows = [{"seq": i + 1, "ts": now - 600 + i * 10, "hr": 74, "spo2": 97, "temp": 33.6, "steps": 1, "status": 0} for i in range(40)]
    rows.append({"seq": 41, "ts": now - 2, "hr": 108, "spo2": 95, "temp": 33.8, "steps": 0, "status": 3})
    client.post("/api/ingest", json={"boot": "P1", "transport": "bridge", "readings": rows}, headers=key)
    engine.process_elder(eid)
    sos = [m for e_, m, u in sent if e_ == eid and m.get("level") == "sos"]
    assert sos and sos[0]["tag"].startswith("nn-") and "Call them now" in sos[0]["body"]
    aid = sos[0]["alert_id"]

    n_replay = len(sent)
    engine.process_elder(eid, now=int(now) - 60)                    # a replay (now given) of an older moment
    from app import notify
    notify._push({"id": eid, "name": "Pushy"}, {"id": 1, "level": "sos", "title": "old", "ts": int(now) - 3600})
    assert len(sent) == n_replay                                     # alerts older than 15 min are never pushed
    n_before = len(sent)

    assert viewer.post(f"/api/elders/{eid}/alerts/{aid}/cancel").status_code in (403, 404)   # viewers cannot cancel
    assert owner.post(f"/api/elders/{eid}/alerts/{aid}/cancel").status_code == 200
    a = db.one("SELECT acked_at, feedback FROM alerts WHERE id = ?", (aid,), name=db.shard_of(eid))
    assert a["feedback"] == "mistake" and a["acked_at"]
    upd = sent[n_before:]
    assert upd and upd[0][1]["handled"] and upd[0][1]["tag"] == f"nn-{aid}" and upd[0][2] is False and "mistake" in upd[0][1]["body"]
    handled = viewer.get(f"/api/feed/handled?since={int(now) - 60}").json()
    assert any(h["id"] == aid and h["cancelled"] for h in handled)
    sens = db.one("SELECT sensitivity FROM model_state WHERE elder_id = ?", (eid,), name=db.shard_of(eid))
    assert sens is None or sens["sensitivity"] == 1.0                # a pressed button does not retune the person
    assert owner.post("/api/push/unsubscribe", json={"endpoint": good["endpoint"]}).status_code == 200
    db.delete_elder_data(eid)
