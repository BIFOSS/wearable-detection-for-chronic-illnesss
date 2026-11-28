"""Plain-language alert explanations for families.

Default: a fixed template (no outside service).
Optional: OpenRouter (NN_LLM=openrouter, see openrouter.py), Gemini (NN_LLM=gemini, see gemini.py) or Claude writes a short, warm, non-diagnostic message in English or Kannada.
  Install requirements-claude.txt, then enable with NN_LLM=claude and Anthropic credentials (ANTHROPIC_API_KEY, or an `ant auth login` profile).
  Model: NN_LLM_MODEL (default claude-opus-5-5).

Privacy: only the alert titles/details (numbers, no name, no location, no phone) are sent.
The numeric engine decides every alert; Claude only words it. Any failure falls back to the template.
"""
import hashlib
import os
import threading

PROVIDER = os.environ.get("NN_LLM", "off")              # off | openrouter | gemini | claude
ENABLED = PROVIDER == "claude"
MODEL = os.environ.get("NN_LLM_MODEL", "claude-opus-5-5")
LANGUAGE_NAMES = {   # same set as the app's language picker (static/i18n.js)
    "en": "simple English", "kn": "Kannada (ಕನ್ನಡ)", "hi": "Hindi (हिन्दी)", "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)", "ml": "Malayalam (മലയാളം)", "mr": "Marathi (मराठी)", "ur": "Urdu (اردو)",
}
_cache = {}
_lock = threading.Lock()
_client = None

SYSTEM = """You write short messages to the family of an elderly person who wears a Swasya health band.
You receive the alert signals the monitoring engine found (already decided; do not add new findings).
Rules:
- 2 or 3 short sentences, plain everyday words, kind and calm. No headings, no lists.
- Say what changed compared with this person's own usual pattern and what the family should do now.
- Never diagnose, never name a disease as certain, never suggest medicines or doses.
- If any signal is an emergency (fall, SOS, very low oxygen), first say: call them now; if no answer, call 112.
- Otherwise suggest checking on them and talking to their doctor if it continues.
- Write the whole message in {language}."""


def template(signals, lang="en"):
    if not signals:
        return "No unusual change from their normal pattern."
    top = signals[0]
    urgent = top["level"] == "sos"
    first = "Call them now. If there is no answer, call 112. " if urgent else ""
    tail = ("" if urgent else
            " Swasya compared this with their usual pattern. It is not a diagnosis. Check on them, "
            "and talk to their doctor if it continues.")
    more = f" ({len(signals) - 1} more finding{'s' if len(signals) > 2 else ''} below.)" if len(signals) > 1 else ""
    return f"{first}{top['title']}.{more}{tail}"


def _claude():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic(timeout=30.0, max_retries=1)
    return _client


def _ask_claude(signals, lang):
    try:
        import anthropic                     # optional: pip install -r requirements-claude.txt
    except ImportError:
        if _client is None:                  # no SDK and no injected client: use the template
            print("[explain] NN_LLM=claude but the anthropic package is not installed")
            return None
        anthropic = None
    api_errors = ((anthropic.RateLimitError, anthropic.APIStatusError, anthropic.APIConnectionError)
                  if anthropic else ())
    lines = "\n".join(f"- [{s['level']}] {s['title']}: {s['detail']}" for s in signals[:6])
    try:
        response = _claude().beta.messages.create(
            model=MODEL,
            max_tokens=1024,                      # deliberately short output
            output_config={"effort": "low"},      # simple wording task
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",                  # re-run on a fallback model if the request is declined
            system=SYSTEM.format(language=LANGUAGE_NAMES.get(lang, "simple English")),
            messages=[{"role": "user", "content": f"Alert signals:\n{lines}"}],
        )
    except api_errors as exc:
        print(f"[explain] Claude API error {getattr(exc, 'status_code', type(exc).__name__)}")
        return None
    if response.stop_reason == "refusal":
        return None
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return text or None


def _grounded(text, lines):
    from . import ai_review
    nums = ai_review.allowed_numbers({"signals": lines + " 112"})["general"]
    return ai_review.grounded(text, {c: nums for c in ai_review.CATS})


def explain(signals, lang="en", allow_llm=True):
    """Returns {"text", "source"}; cached by signal content so the same alert is never re-sent."""
    if not signals:
        return {"text": template(signals, lang), "source": "template"}
    key = hashlib.sha256(repr([(s["key"], s["title"], s["detail"]) for s in signals[:6]] + [lang, allow_llm]).encode()).hexdigest()
    with _lock:
        if key in _cache:
            return _cache[key]
    out = None
    if allow_llm and PROVIDER in ("gemini", "openrouter"):
        from . import llm                                   # this provider, then NN_LLM_FALLBACK
        if llm.chain(PROVIDER):
            lines = "\n".join(f"- [{s['level']}] {s['title']}: {s['detail']}" for s in signals[:6])
            text = llm.generate_text(SYSTEM.format(language=LANGUAGE_NAMES.get(lang, "simple English")),
                                     f"Alert signals:\n{lines}", primary=PROVIDER)
            text = llm.clean_text(text, max_sentences=4, max_chars=500)
            if text and not _grounded(text, lines):
                text = None                                 # a number the engine never found: use the template
            if text:
                out = {"text": text, "source": llm.model_name()}
    if out is None and allow_llm and ENABLED:
        text = _ask_claude(signals, lang)
        if text:
            out = {"text": text, "source": f"claude ({MODEL})"}
    if out is None:
        out = {"text": template(signals, lang), "source": "template"}
    with _lock:
        if len(_cache) > 5000:
            _cache.clear()
        _cache[key] = out
    return out
