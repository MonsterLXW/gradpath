"""GradPath LLM client — self-hosted vLLM only (OpenAI-compatible).

The ONE inference backend for every GradPath AI feature (plan/architecture.md
§5): POST {URL}/chat/completions with an optional Bearer key. Never add a
paid cloud API; callers catch RuntimeError and run the deterministic
fallbacks in services/fallbacks.py (the LLM-firewall guarantee, idea.md §4).

Env-configurable, never hardcoded:

    VLLM_BASE_URL   default https://fih.luranix.win/v1
    VLLM_MODEL      default Qwen4-35B-A3B-Abliterated
    VLLM_API_KEY    optional; sent as Authorization: Bearer when set
                    (the tunnel requires the key on EVERY route,
                    including /v1/models)

A plain KEY=VALUE .env file next to this module is loaded at import time
(missing vars only — real environment variables always win), so the key can
live in the gitignored app/backend/.env without python-dotenv.
"""
import os
import time
from pathlib import Path

import requests

DEFAULT_BASE_URL = "https://fih.luranix.win/v1"
DEFAULT_MODEL = "Qwen4-35B-A3B-Abliterated"
_ENV_FILE = Path(__file__).resolve().parent / ".env"


def _load_env_file(path=_ENV_FILE):
    """Best-effort KEY=VALUE .env loader: no deps, idempotent, env wins."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key and key not in os.environ:
            os.environ[key] = value.strip('"').strip("'")


_load_env_file()

URL = (os.environ.get("VLLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
MODEL = os.environ.get("VLLM_MODEL") or DEFAULT_MODEL
API_KEY = os.environ.get("VLLM_API_KEY") or ""


def _headers():
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    return headers


def chat(messages, temperature=0.3, max_tokens=1200, json_mode=False,
         timeout=60, retries=2):
    """One chat completion; returns the stripped assistant content string.

    json_mode=True sets response_format {"type": "json_object"} for the
    structured-output pipelines (prompts.py). Retries with exponential
    backoff (0.5s, 1s, ...); on exhaustion raises RuntimeError carrying the
    last failing exception message so callers can run deterministic
    fallbacks instead of hard-failing.
    """
    body = {
        "model": MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    last = None
    for attempt in range(retries + 1):
        try:
            r = requests.post(f"{URL}/chat/completions", json=body,
                              headers=_headers(), timeout=timeout)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:  # network/model hiccup -> retry, then raise
            last = e
            if attempt < retries:
                time.sleep(0.5 * (2 ** attempt))
    raise RuntimeError(f"LLM unavailable at {URL} (model {MODEL}): {last}")


def reachable(timeout=3):
    """GET {URL}/models probe for /health (architecture.md §4.1).

    Returns True/False and NEVER raises — any exception means the endpoint
    is down. The Bearer key is sent because the tunnel requires it on every
    route including /v1/models. (main.py owns the 30s memoized cache.)
    """
    try:
        r = requests.get(f"{URL}/models", headers=_headers(), timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False