"""Pluggable anomaly models.

  NN_MODEL=builtin  (default) Isolation Forest. If a population model exists (train.py population),
                    each person's model starts from it and is FINE-TUNED: 50 personal trees are added
                    on that person's own baseline and the alert threshold is re-fitted to them.
  NN_MODEL=http     Any external model behind an HTTPS API (NN_MODEL_URL, NN_MODEL_KEY). Contract in
                    docs/07-MODELS-AND-TRAINING.md. If the API is slow or fails, the built-in model answers,
                    so safety never depends on a third-party service.

Personal sensitivity (from family feedback on alerts) shifts the flag threshold:
  flag if  decision(x) < margin,  margin = 0.05 x (sensitivity - 1)
  sensitivity 1 = default; < 1 after false alarms (stricter); > 1 after confirmed useful alerts.
"""
import copy
import hashlib
import hmac
import json
import os
import threading
import urllib.request

import numpy as np
from sklearn.ensemble import IsolationForest

from .features import FEATURE_NAMES, FEATURE_VERSION

MODEL_DIR = os.environ.get("NN_MODEL_DIR", os.path.join(os.path.dirname(__file__), "..", "models"))
POPULATION_PATH = os.path.join(MODEL_DIR, "population.joblib")
MIN_ROWS = 200


def _margin(sensitivity):
    return 0.05 * (float(np.clip(sensitivity, 0.5, 2.0)) - 1.0)


class BuiltinForest:
    name = "builtin-isolation-forest"

    def __init__(self):
        self._cache = {}                       # elder_id -> (day, model, fine_tuned)
        self._lock = threading.Lock()
        self._pop = None
        self._pop_mtime = None

    def population(self):
        try:
            mtime = os.path.getmtime(POPULATION_PATH)
        except OSError:
            return None
        if mtime != self._pop_mtime:
            import joblib
            bundle = joblib.load(POPULATION_PATH)
            if bundle.get("feature_version") == FEATURE_VERSION:
                self._pop, self._pop_mtime = bundle, mtime
        return self._pop

    def fit(self, elder_id, Xb, day):
        pop = self.population()
        version = (day, self._pop_mtime)          # retrain daily, or at once when a new population model lands
        with self._lock:
            hit = self._cache.get(elder_id)
            if hit and hit[0] == version:
                return hit[1], hit[2]
        if len(Xb) < MIN_ROWS:
            return None, False
        if pop is not None:
            model = copy.deepcopy(pop["model"])
            model.set_params(warm_start=True, n_estimators=model.n_estimators + 50)
            model.fit(Xb)                      # adds 50 personal trees, re-fits threshold on this person
            tuned = True
        else:
            model = IsolationForest(n_estimators=150, contamination=0.03, random_state=42).fit(Xb)
            tuned = False
        with self._lock:
            self._cache[elder_id] = (version, model, tuned)
        return model, tuned

    def score(self, elder_id, Xb, Xr, day, sensitivity):
        model, tuned = self.fit(elder_id, Xb, day)
        if model is None or len(Xr) == 0:
            return None
        decision = model.decision_function(Xr)
        return {"scores": np.clip(0.5 - decision, 0, 1).tolist(),
                "flags": (decision < _margin(sensitivity)).tolist(),
                "model": self.name + ("+population-finetuned" if tuned else "+personal")}


class HttpModel:
    """Any model behind an API. Sends only de-identified, person-normalised features."""
    name = "http"

    def __init__(self, url, key, timeout, fallback):
        self.url, self.key, self.timeout, self.fallback = url, key, timeout, fallback

    def score(self, elder_id, Xb, Xr, day, sensitivity):
        subject = hmac.new((self.key or "nn").encode(), str(elder_id).encode(), hashlib.sha256).hexdigest()[:16]
        if len(Xb) > 500:                              # keep the request small: even sample of the baseline
            Xb = Xb[np.linspace(0, len(Xb) - 1, 500).astype(int)]
        body = {"api_version": "nn-1", "feature_version": FEATURE_VERSION, "feature_names": FEATURE_NAMES,
                "subject": subject, "sensitivity": sensitivity,
                "baseline": np.round(Xb, 4).tolist(), "recent": np.round(Xr, 4).tolist()}
        try:
            req = urllib.request.Request(self.url, data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json",
                                                  **({"Authorization": f"Bearer {self.key}"} if self.key else {})})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                out = json.loads(r.read())
            scores, flags = out["scores"], out["flags"]
            if len(scores) != len(Xr) or len(flags) != len(Xr):
                raise ValueError("length mismatch")
            return {"scores": [float(np.clip(s, 0, 1)) for s in scores], "flags": [bool(f) for f in flags],
                    "model": "http:" + str(out.get("model", "external"))[:60]}
        except Exception as exc:                       # never let an outside API break safety
            res = self.fallback.score(elder_id, Xb, Xr, day, sensitivity)
            if res:
                res["model"] += f" (external API failed: {type(exc).__name__})"
            return res


_builtin = BuiltinForest()
_active = None


def scorer():
    global _active
    if _active is None:
        if os.environ.get("NN_MODEL", "builtin") == "http" and os.environ.get("NN_MODEL_URL"):
            _active = HttpModel(os.environ["NN_MODEL_URL"], os.environ.get("NN_MODEL_KEY", ""),
                                float(os.environ.get("NN_MODEL_TIMEOUT", "3")), _builtin)
        else:
            _active = _builtin
    return _active


def sensitivity_from(useful, false_alarms):
    """Beta-smoothed ratio, prior 2:2. Many false alarms -> < 1 (fewer alerts). Clipped 0.5..2."""
    return float(np.clip((useful + 2) / (false_alarms + 2), 0.5, 2.0))
