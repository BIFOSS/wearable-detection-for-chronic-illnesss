"""Which language-model service the AI review and family messages use.

  NN_LLM=openrouter   OpenRouter (OPENROUTER_API_KEY, OPENROUTER_MODEL)   see openrouter.py
  NN_LLM=gemini       Google Gemini (GEMINI_API_KEY, NN_GEMINI_MODEL)     see gemini.py
  NN_LLM=claude       Claude for family messages only                      see explain.py
  NN_LLM=off          no outside service (default): engine + template messages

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


def configured():
    p = provider()
    return bool(p and p.configured())


def generate_json(system, text, schema, max_tokens=1500):
    p = provider()
    return p.generate_json(system, text, schema, max_tokens=max_tokens) if p else None


def generate_text(system, text, max_tokens=512):
    p = provider()
    return p.generate_text(system, text, max_tokens=max_tokens) if p else None


def model_name():
    p = provider()
    return f"{name()}: {p.model_name()}" if p else "none"
