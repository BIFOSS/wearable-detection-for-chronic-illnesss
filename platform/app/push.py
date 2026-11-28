"""Phone notifications through Web Push: they arrive with the app closed and the phone locked.

How it works
  1. The phone's browser subscribes (static/app.js) and gives us an endpoint on its push service
     (Google, Mozilla, Microsoft or Apple) plus two keys.
  2. When an SOS or red alert is created, the server encrypts a short message for each family member's
     subscription (RFC 8291, aes128gcm) and posts it to that endpoint, signed with our VAPID key (RFC 8292).
  3. The phone's service worker (static/sw.js) shows it with vibration, even when Swasya is closed.

Needs https (a tunnel or a real domain): browsers allow push only on secure pages (localhost also works).
No extra packages: the `cryptography` package does the maths. The VAPID key pair is made on first use and
kept in the data folder (never in the repository).
"""
import base64
import json
import os
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives import hashes, hmac, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import db

SUBJECT = os.environ.get("NN_VAPID_SUBJECT", "mailto:push@swasya.invalid")   # contact for the push service
# Only real browser push services: the server never posts to an address a user typed (no SSRF).
PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "push.services.mozilla.com",
              ".notify.windows.com", "web.push.apple.com", ".push.apple.com")
_key = None
_lock = threading.Lock()


def b64u(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def unb64u(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _raw_public(pub):
    return pub.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def vapid_key():
    """The server's VAPID key pair, made once and kept in the data folder."""
    global _key
    with _lock:
        if _key is None:
            path = os.path.join(db.DATA_DIR, "vapid_private.pem")
            if os.path.exists(path):
                with open(path, "rb") as f:
                    _key = serialization.load_pem_private_key(f.read(), password=None)
            else:
                _key = ec.generate_private_key(ec.SECP256R1())
                os.makedirs(db.DATA_DIR, exist_ok=True)
                with open(path, "wb") as f:
                    f.write(_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption()))
        return _key


def public_key():
    return b64u(_raw_public(vapid_key().public_key()))


def allowed_endpoint(url):
    try:
        u = urllib.parse.urlparse(url)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    return u.scheme == "https" and len(url) <= 1000 and any(host == h.lstrip(".") or host.endswith(h) for h in PUSH_HOSTS)


def _hkdf(salt, ikm, info, length):
    h = hmac.HMAC(salt, hashes.SHA256())
    h.update(ikm)
    prk = h.finalize()
    h = hmac.HMAC(prk, hashes.SHA256())
    h.update(info + b"\x01")
    return h.finalize()[:length]


def encrypt(payload, p256dh, auth):
    """RFC 8291 message encryption with the aes128gcm content coding (one record)."""
    ua_public = unb64u(p256dh)
    auth_secret = unb64u(auth)
    ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
    as_private = ec.generate_private_key(ec.SECP256R1())
    as_public = _raw_public(as_private.public_key())
    shared = as_private.exchange(ec.ECDH(), ua_key)
    ikm = _hkdf(auth_secret, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    salt = os.urandom(16)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    body = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)           # 0x02 = last (only) record
    return salt + struct.pack("!IB", 4096, len(as_public)) + as_public + body


def vapid_header(endpoint):
    """RFC 8292: a signed JWT that tells the push service who sends, valid for 12 hours."""
    u = urllib.parse.urlparse(endpoint)
    head = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = b64u(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": SUBJECT},
                             separators=(",", ":")).encode())
    signing = f"{head}.{claims}".encode()
    r, s = decode_dss_signature(vapid_key().sign(signing, ec.ECDSA(hashes.SHA256())))
    jwt = f"{head}.{claims}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
    return f"vapid t={jwt}, k={public_key()}"


def send(sub, message, urgent=True, ttl=3600):
    """Post one message. Returns the HTTP status (201 = queued); 404/410 = the subscription is gone."""
    if not allowed_endpoint(sub["endpoint"]):
        return 400
    data = encrypt(json.dumps(message, ensure_ascii=False).encode(), sub["p256dh"], sub["auth"])
    req = urllib.request.Request(sub["endpoint"], data=data, method="POST", headers={
        "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", "TTL": str(ttl),
        "Urgency": "high" if urgent else "normal", "Authorization": vapid_header(sub["endpoint"])})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception:                                   # network: the in-app pop-up still works
        return 0


def subscriptions_for_elder(elder_id):
    return db.query("""SELECT p.* FROM push_subs p JOIN memberships m ON m.user_id = p.user_id
                       WHERE m.elder_id = ?""", (elder_id,))


def _deliver(subs, message, urgent):
    for s in subs:
        status = send(s, message, urgent)
        if status in (404, 410):                        # the phone unsubscribed or the browser was reset
            with db.tx() as con:
                con.execute("DELETE FROM push_subs WHERE endpoint = ?", (s["endpoint"],))
        elif status not in (200, 201, 202):
            print(f"[push] not delivered: HTTP {status}")


def to_elder_family(elder_id, message, urgent=True):
    subs = subscriptions_for_elder(elder_id)
    if subs:
        threading.Thread(target=_deliver, args=(subs, message, urgent), daemon=True).start()
    return len(subs)


def to_user(user_id, message):
    subs = db.query("SELECT * FROM push_subs WHERE user_id = ?", (user_id,))
    _deliver(subs, message, True)
    return len(subs)
