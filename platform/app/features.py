"""Feature engineering shared by the engine, the built-in model, external model APIs and training.

All model features are person-normalised (deviation from that person's usual value at that time
of day), so a model trained on many people transfers to a new person, and a new person's model can
start from the population model and be fine-tuned.
"""
import numpy as np

IST = 5.5 * 3600
BIN_H = 3                      # time-of-day bins: 3 am is never compared with 6 pm
MAD_FLOOR = {"hr": 2.0, "spo2": 0.7, "temp": 0.15, "steps": 5.0, "home_dist": 20.0}
FEATURE_NAMES = ["hr_dev_z", "spo2_dev_z", "temp_dev_z", "log_steps", "log_dist_over_radius", "hour_sin", "hour_cos"]
FEATURE_VERSION = "nn-features-1"


def ist_hour(ts):
    return ((np.asarray(ts) + IST) % 86400) / 3600.0


def robust(x, key):
    """median and 1.4826 x MAD (consistent with SD for normal data), with a floor so tiny MADs don't explode z."""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if x.size == 0:
        return None, None
    med = float(np.median(x))
    mad = float(1.4826 * np.median(np.abs(x - med)))
    return med, max(mad, MAD_FLOOR[key])


def circadian(x_ts, x, b_ts, b, key):
    """Residual of x from this person's usual value in the same IST time-of-day bin.
    Returns (residuals for x, robust spread of the baseline residuals) or (None, None)."""
    b = np.asarray(b, dtype=float)
    x = np.asarray(x, dtype=float)
    ok_b = ~np.isnan(b)
    if ok_b.sum() < 20:
        return None, None
    overall = float(np.median(b[ok_b]))
    bb = (ist_hour(b_ts) // BIN_H).astype(int)
    xb = (ist_hour(x_ts) // BIN_H).astype(int)
    usual = np.full(24 // BIN_H, overall)
    for k in range(24 // BIN_H):
        v = b[(bb == k) & ok_b]
        if v.size >= 10:
            usual[k] = np.median(v)
    rb = (b - usual[bb])[ok_b]
    centre = float(np.median(rb))
    mad = max(float(1.4826 * np.median(np.abs(rb - centre))), MAD_FLOOR[key])
    return (x - usual[xb]) - centre, mad


def build(d, base, radius_m):
    """Feature matrix for rows in d, normalised with the person's baseline `base`.
    Returns (X, ok_mask). Rows with missing pulse or SpO2 are not usable."""
    n = len(d["ts"])
    cols = []
    for key in ("hr", "spo2", "temp"):
        r, mad = circadian(d["ts"], d[key], base["ts"], base[key], key)
        cols.append(np.zeros(n) if r is None else np.clip(r / mad, -8, 8))
    if np.all(np.isnan(np.asarray(d["temp"], dtype=float))):
        cols[2] = np.zeros(n)
    h = ist_hour(d["ts"])
    cols += [np.log1p(np.nan_to_num(np.asarray(d["steps"], dtype=float))),
             np.log1p(np.nan_to_num(np.asarray(d["home_dist"], dtype=float)) / max(radius_m or 200, 50)),
             np.sin(2 * np.pi * h / 24), np.cos(2 * np.pi * h / 24)]
    X = np.column_stack(cols)
    ok = ~np.isnan(np.asarray(d["hr"], dtype=float)) & ~np.isnan(np.asarray(d["spo2"], dtype=float))
    ok &= ~np.isnan(X).any(axis=1)
    return X, ok
