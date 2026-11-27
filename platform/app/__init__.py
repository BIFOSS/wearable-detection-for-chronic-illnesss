"""NammaNaadi platform package.

Loads settings from platform/.env (or the file named by NN_ENV_FILE) before any module reads them.
Real environment variables always win over the file. Set NN_ENV_FILE=none to skip the file (tests do).
"""
import os


def _load_env_file():
    path = os.environ.get("NN_ENV_FILE", os.path.join(os.path.dirname(__file__), "..", ".env"))
    if path.lower() in ("", "none") or not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if " #" in value and not value.startswith(('"', "'")):
                value = value.split(" #", 1)[0].strip()          # inline comment
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if key and value != "":
                os.environ.setdefault(key, value)


_load_env_file()
