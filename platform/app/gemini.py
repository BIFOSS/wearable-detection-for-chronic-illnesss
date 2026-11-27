"""Google Gemini client (optional; pip install -r requirements-gemini.txt).

Turn on with NN_LLM=gemini and GEMINI_API_KEY in platform/.env. The key is read from the environment
only: never put it in code, logs, the app or the repository.

  NN_GEMINI_MODEL        model for the AI review and family messages (default gemini-3.8-flash, stable)
  NN_GEMINI_THINKING     thinking level: minimal | low | medium | high (default low)
  NN_GEMINI_TIMEOUT_S    request timeout (default 30)
  NN_GEMINI_VERTEX=1     call through Vertex AI instead of the API key (needed for a fine-tuned model):
                         GOOGLE_CLOUD_PROJECT, GOOGLE_CLOUD_LOCATION and Google Cloud credentials
  NN_GEMINI_TUNED_MODEL  a tuned model from `python train.py gemini-tune` (Vertex endpoint or model name);
                         used for the AI review instead of NN_GEMINI_MODEL

Every failure (no package, no key, timeout, quota, blocked answer, bad JSON) returns None, and the caller
falls back to the built-in engine and template. Safety never depends on this service.
"""
import json
import os
import threading

MODEL = os.environ.get("NN_GEMINI_MODEL", "gemini-3.8-flash")
TUNED_MODEL = os.environ.get("NN_GEMINI_TUNED_MODEL", "").strip()
THINKING = os.environ.get("NN_GEMINI_THINKING", "low").upper()
TIMEOUT_S = float(os.environ.get("NN_GEMINI_TIMEOUT_S", "30"))
VERTEX = os.environ.get("NN_GEMINI_VERTEX", "0") == "1"

_client = None
_lock = threading.Lock()


def configured():
    """True when Gemini can be called: package installed and a key (or Vertex project) present."""
    if _client is not None:
        return True
    try:
        import google.genai  # noqa: F401
    except ImportError:
        return False
    if VERTEX:
        return bool(os.environ.get("GOOGLE_CLOUD_PROJECT"))
    return bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))


def client():
    global _client
    with _lock:
        if _client is None:
            from google import genai
            from google.genai import types
            opts = types.HttpOptions(timeout=int(TIMEOUT_S * 1000))      # milliseconds
            if VERTEX:
                _client = genai.Client(vertexai=True, project=os.environ.get("GOOGLE_CLOUD_PROJECT"),
                                       location=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1"),
                                       http_options=opts)
            else:
                _client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"),
                                       http_options=opts)
        return _client


def _config(system, schema=None, max_tokens=1024):
    from google.genai import types
    kw = {"system_instruction": system, "max_output_tokens": max_tokens, "temperature": 0.2}
    if THINKING in ("MINIMAL", "LOW", "MEDIUM", "HIGH"):
        kw["thinking_config"] = types.ThinkingConfig(thinking_level=THINKING)
    if schema is not None:
        kw["response_mime_type"] = "application/json"
        kw["response_json_schema"] = schema
    return types.GenerateContentConfig(**kw)


def _call(model, system, text, schema=None, max_tokens=1024):
    try:
        resp = client().models.generate_content(model=model, contents=text,
                                                config=_config(system, schema, max_tokens))
    except Exception as exc:                       # quota, timeout, network, bad request: never fatal
        code = getattr(exc, "code", None)
        print(f"[gemini] request failed: {type(exc).__name__}{f' {code}' if code else ''}")   # never log the key
        return None
    try:
        cand = (resp.candidates or [None])[0]
        reason = str(getattr(cand, "finish_reason", "") or "")
        if cand is None or any(r in reason for r in ("SAFETY", "BLOCKLIST", "PROHIBITED", "RECITATION")):
            return None
        return resp.text
    except Exception:
        return None


def generate_text(system, text, max_tokens=512):
    out = _call(MODEL, system, text, None, max_tokens)
    return out.strip() if out and out.strip() else None


def generate_json(system, text, schema, max_tokens=1500, model=None):
    """Structured answer that must match `schema` (JSON Schema). Returns a dict or None."""
    out = _call(model or TUNED_MODEL or MODEL, system, text, schema, max_tokens)
    if not out:
        return None
    try:
        data = json.loads(out)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def model_name():
    return TUNED_MODEL or MODEL
