"""OpenRouter client (optional): one API key for many models (Claude, Gemini, GPT).

Turn on with NN_LLM=openrouter and OPENROUTER_API_KEY in platform/.env. The key is read from the
environment only: never put it in code, logs, the app or the repository. No extra package needed.

  OPENROUTER_MODEL       model id (default anthropic/claude-haiku-5.5: structured outputs, low cost)
  NN_LLM_TIMEOUT_S       request timeout (default 30)

Privacy: requests ask OpenRouter to route only to providers that do not store or train on the data
(provider.data_collection = "deny"). Only de-identified numbers are sent (see ai_review.py).
Every failure (no key, timeout, quota, refusal, bad JSON) returns None, and the caller falls back to
the built-in engine and template. Safety never depends on this service.
"""
import copy
import json
import os
import urllib.error
import urllib.request

URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-haiku-5.5")
TIMEOUT_S = float(os.environ.get("NN_LLM_TIMEOUT_S", "30"))


def configured():
    return bool(os.environ.get("OPENROUTER_API_KEY"))


def model_name():
    return MODEL


def _strict(schema):
    """OpenRouter strict JSON schema: every object closed and every property required."""
    s = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                node["additionalProperties"] = False
                node["required"] = list(node.get("properties", {}))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(s)
    return s


def _call(system, text, schema=None, max_tokens=1024, model=None, _retry=True):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        return None
    body = {
        "model": model or MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
        # reasoning models spend tokens thinking before they answer: with a small budget the visible answer
        # came back empty (finish_reason "length"). Low effort plus room for the answer fixes that.
        "max_tokens": max(max_tokens, 1200),
        "reasoning": {"effort": "low"},
        # no "temperature": several current models reject sampling settings, and with
        # require_parameters OpenRouter would then find no provider at all (HTTP 404)
        "provider": {"data_collection": "deny", "require_parameters": schema is not None},
    }
    if schema is not None:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "review", "strict": True, "schema": _strict(schema)}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "Swasya"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as exc:
        try:
            why = json.loads(exc.read()).get("error", {}).get("message", "")[:200]
        except Exception:
            why = ""
        print(f"[openrouter] request failed: HTTP {exc.code} {why}".replace(key, "<key>"))   # never log the key
        return None
    except Exception as exc:                                             # timeout, network: never fatal
        print(f"[openrouter] request failed: {type(exc).__name__}")
        return None
    try:
        choice = out["choices"][0]
        if choice.get("finish_reason") in ("content_filter", "refusal") or choice["message"].get("refusal"):
            return None
        content = choice["message"].get("content") or None
        if choice.get("finish_reason") == "length" and _retry:     # ran out of tokens (Indian scripts use many)
            print(f"[openrouter] reply cut at {body['max_tokens']} tokens, retrying with more")
            return _call(system, text, schema, body["max_tokens"] * 2, model, _retry=False)
        return content
    except (KeyError, IndexError, TypeError):
        return None


def generate_text(system, text, max_tokens=512):
    out = _call(system, text, None, max_tokens)
    return out.strip() if out and out.strip() else None


def generate_json(system, text, schema, max_tokens=1500, model=None):
    out = _call(system, text, schema, max_tokens, model)
    if not out:
        return None
    out = out.strip()
    if out.startswith("```"):                                            # tolerate a fenced answer
        out = out.strip("`").split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        data = json.loads(out)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None
