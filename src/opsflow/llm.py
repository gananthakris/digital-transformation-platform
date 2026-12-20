"""Claude client settings. Everything works without a key; with one, the planner can read free-text requests."""

from __future__ import annotations

import os
from functools import cache

import anthropic

MODEL = os.environ.get("OPSFLOW_MODEL", "claude-opus-5-5")
# If the model declines, the API reruns the request on a fallback model in the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


@cache
def client() -> anthropic.Anthropic:
    # Resolves ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile.
    return anthropic.Anthropic(max_retries=2, timeout=120)


def llm_available() -> bool:
    mode = os.environ.get("OPSFLOW_MODE", "auto")
    if mode in ("llm", "offline"):
        return mode == "llm"
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
