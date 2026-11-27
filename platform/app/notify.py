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


def alert_created(elder, alert):
    print(f"[alert] {alert['level'].upper():6} {elder['name']}: {alert['title']}")
    if not WEBHOOK or alert["level"] not in ("sos", "red") or elder.get("simulated"):
        return
    people = db.query("SELECT u.phone FROM memberships m JOIN users u ON u.id = m.user_id "
                      "WHERE m.elder_id = ? AND m.role IN ('owner','guardian') AND u.phone <> ''", (elder["id"],))
    msg = f"NammaNaadi: {elder['name']} - {alert['title']}. {alert['detail']} Not a diagnosis."
    for p in people:
        threading.Thread(target=_post, args=({"to": p["phone"], "message": msg},), daemon=True).start()
