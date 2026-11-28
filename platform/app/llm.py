"""Which language-model service the AI review and family messages use.

  NN_LLM=openrouter   OpenRouter (OPENROUTER_API_KEY, OPENROUTER_MODEL)   see openrouter.py
  NN_LLM=gemini       Google Gemini (GEMINI_API_KEY, NN_GEMINI_MODEL)     see gemini.py
  NN_LLM=claude       Claude for family messages only                      see explain.py
  NN_LLM=off          no outside service (default): engine + template messages

  NN_LLM_FALLBACK=gemini   optional backup: used when the main provider fails (quota, network, refusal)

Both review providers expose the same functions, and every failure returns None so the
numeric engine and the template message take over.
"""
import os

from . import gemini, openrouter

REVIEW_PROVIDERS = {"gemini": gemini, "openrouter": openrouter}


def name():
    return os.environ.get("NN_LLM", "off")


def provider():
    return REVIEW_PROVIDERS.get(name())


def chain(primary=None):
    """Main provider, then the backup (NN_LLM_FALLBACK), each only if it has its key."""
    names = [primary or name(), os.environ.get("NN_LLM_FALLBACK", "")]
    out = []
    for n in names:
        p = REVIEW_PROVIDERS.get(n)
        if p and p.configured() and (n, p) not in out:
            out.append((n, p))
    return out


_last = {"name": None}


def configured():
    return bool(chain())


def generate_json(system, text, schema, max_tokens=1500):
    for n, p in chain():
        out = p.generate_json(system, text, schema, max_tokens=max_tokens)
        if out is not None:
            _last["name"] = f"{n}: {p.model_name()}"
            return out
    return None


def generate_text(system, text, max_tokens=512, primary=None):
    for n, p in chain(primary):
        out = p.generate_text(system, text, max_tokens=max_tokens)
        if out is not None:
            _last["name"] = f"{n}: {p.model_name()}"
            return out
    return None


def model_name():
    """The model that answered last (or the main one)."""
    if _last["name"]:
        return _last["name"]
    c = chain()
    return f"{c[0][0]}: {c[0][1].model_name()}" if c else "none"


_DASHES = {"—": ", ", "–": "-", "‒": "-", "−": "-"}


def clean_text(text, max_sentences=6, max_chars=700):
    """Make a model reply safe to show as plain text: no markdown, bullets, headings or long dashes,
    one paragraph, a bounded length. Returns None when the reply is empty or far too long (a ramble)."""
    if not text:
        return None
    import re
    s = text.replace("\r", "\n")
    for a, b in _DASHES.items():
        s = s.replace(a, b)
    s = re.sub(r"[*_`#>]+", "", s)                                   # bold, italics, code, headings, quotes
    s = re.sub(r"(?m)^\s*(?:[-+•]|\d+[.)])\s+", "", s)          # list markers at line start
    lines = [x.strip() for x in s.split("\n") if x.strip()]
    s = " ".join(x if x[-1] in ".!?:,;।" else x + "." for x in lines)  # each list line ends a sentence
    s = re.sub(r"\s{2,}", " ", s).strip().strip('"').strip()
    s = re.sub(r"\s+([,.;:!?])", r"\1", s).replace(" ,", ",")
    if not s:
        return None
    sentences = [x for x in re.split(r"(?<=[.!?।])\s+", s) if x]
    if len(sentences) > max_sentences + 2 or len(s) > max_chars * 1.5:
        return None
    return " ".join(sentences[:max_sentences])[:max_chars].strip()
