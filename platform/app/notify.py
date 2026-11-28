"""Alert delivery.

In-app: every alert is stored and shown on the dashboard (phones poll every 15 s and raise a
browser notification for SOS/red alerts).

Optional SMS/WhatsApp: set NN_SMS_WEBHOOK to an HTTPS endpoint of your SMS gateway
(e.g. a small adapter for Fast2SMS / Twilio / WhatsApp Business). It receives
POST {"to": "+91...", "message": "..."} for every SOS and red alert, once per guardian.
The wrist device already SMSes guardians directly for falls, SOS and wandering, so this
channel mainly carries the cloud's slow-drift warnings.
"""
import json
import os
import threading
import urllib.request

from . import db

WEBHOOK = os.environ.get("NN_SMS_WEBHOOK", "")


def _post(payload):
    try:
        req = urllib.request.Request(WEBHOOK, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as exc:
        print(f"[notify] webhook failed: {exc!r}")


def _push(elder, alert):
    """Phone notification for SOS and red alerts. Only live ones: alerts recreated while replaying
    history (demo data) are older than 15 minutes and are never pushed."""
    if alert["level"] not in ("sos", "red") or db.now() - int(alert.get("ts") or db.now()) > 900:
        return
    from . import push
    try:
        push.to_elder_family(elder["id"], {
            "title": ("SOS: " if alert["level"] == "sos" else "Alert: ") + f"{elder['name']}",
            "body": alert["title"] + (". Call them now." if alert["level"] == "sos" else "."),
            "level": alert["level"], "tag": f"nn-{alert['id']}", "url": f"/#/e/{elder['id']}/overview",
            "alert_id": alert["id"], "elder_id": elder["id"]})
    except Exception as exc:                                   # a push problem never blocks the alert itself
        print(f"[push] {exc!r}")


def alert_created(elder, alert):
    print(f"[alert] {alert['level'].upper():6} {elder['name']}: {alert['title']}")
    _push(elder, alert)
    if not WEBHOOK or alert["level"] not in ("sos", "red") or elder.get("simulated"):
        return
    people = db.query("SELECT u.phone FROM memberships m JOIN users u ON u.id = m.user_id "
                      "WHERE m.elder_id = ? AND m.role IN ('owner','guardian') AND u.phone <> ''", (elder["id"],))
    msg = f"Swasya: {elder['name']} - {alert['title']}. {alert['detail']} Not a diagnosis."
    for p in people:
        threading.Thread(target=_post, args=({"to": p["phone"], "message": msg},), daemon=True).start()
