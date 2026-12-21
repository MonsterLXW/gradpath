"""pytest for the intake route (task t08, architecture.md §4.2).

No network anywhere: ``llm.chat`` is monkeypatched per test (valid JSON,
malformed prose, schema-violating JSON, raising) and the /health smoke
stubs ``llm.reachable``. Covers:
- chat path happy: mocked LLM -> validated structured intake with
  llm_used True / fallback False;
- chat path LLM-down: llm.chat raising RuntimeError -> 200 with fallback
  True (deterministic keyword parse + $20k budget regex), after exactly
  one repair retry (t08 spec);
- chat path malformed / schema-invalid LLM JSON -> validator rejects ->
  repair retry -> fallback; and the repair retry succeeding on attempt 2;
- form path: ZERO AI calls (llm.chat replaced by an exploding guard),
  fields echoed, llm_used/fallback both False;
- validation: text 1..500 chars, budget 1000..200000 or null, interests
  1..8 each <=60, preferences 0..6 each <=40 -> 422 invalid_intake in
  the uniform error envelope;
- the demo sentence "I like marine biology, budget $20k/year" through
  BOTH chat sub-paths (mocked LLM and fallback) yields a marine/STEM
  interest and budget_per_year == 20000 (idea.md §7 demo-arc contract);
- the router is picked up by main.py's include_routers hook under /api.

Uses the t01/t03/t04 sys.path.insert convention so collection works under
`python -I -m pytest` from app/backend.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402
from main import app  # noqa: E402

DEMO_SENTENCE = "I like marine biology, budget $20k/year"

VALID_LLM_JSON = (
    '{"interests": ["marine biology", "ocean conservation"], '
    '"budget_per_year": 20000, '
    '"preferences": ["low cost", "near coast"]}'
)


@pytest.fixture
def client(monkeypatch, tmp_path):
    """Intake-safe TestClient: throwaway DB, LLM probe stubbed (no network)."""
    monkeypatch.setattr(
        db, "DEFAULT_DB_PATH", tmp_path / "gradpath-intake-test.db"
    )
    monkeypatch.setattr(llm, "reachable", lambda timeout=3: True)
    main.reset_probe_cache()
    with TestClient(app) as client:
        yield client


def _stub_chat(monkeypatch, replies):
    """Monkeypatch llm.chat with a scripted reply sequence.

    Each entry is either a str (returned as the assistant content) or an
    Exception instance (raised); the last entry repeats for any extra
    calls. Every recorded call captures ``(messages, kwargs)`` so tests
    can assert the §5.1 prompt contract and the repair-retry behavior.
    """
    calls = []

    def fake_chat(messages, temperature=0.3, max_tokens=1200,
                  json_mode=False, timeout=60, retries=2):
        calls.append((messages, {"json_mode": json_mode}))
        idx = len(calls) - 1
        reply = replies[idx] if idx < len(replies) else replies[-1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm, "chat", fake_chat)
    return calls


def _no_ai_guard(monkeypatch):
    """Any llm.chat call becomes an obvious test failure (zero-AI assert)."""

    def exploding_chat(*args, **kwargs):
        raise AssertionError("form path must never call the LLM")

    monkeypatch.setattr(llm, "chat", exploding_chat)


# ---------------------------------------------------------------------------
# Router inclusion (main.py include_routers hook) + health smoke
# ---------------------------------------------------------------------------

def test_intake_router_included_under_api(client):
    # include_routers picked up routers.intake: the OpenAPI schema (built
    # from the app's routes) exposes POST /api/intake. Checked via the
    # schema so the test does not depend on FastAPI's internal route
    # representation (_IncludedRouter wrapping since 0.1xx).
    spec = client.get("/openapi.json").json()
    assert "/api/intake" in spec["paths"]
    assert "post" in spec["paths"]["/api/intake"]


def test_health_smoke_with_intake_mounted(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ---------------------------------------------------------------------------
# Chat path: LLM up, valid JSON
# ---------------------------------------------------------------------------

def test_chat_path_llm_success(client, monkeypatch):
    calls = _stub_chat(monkeypatch, [VALID_LLM_JSON])
    r = client.post("/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
    assert r.status_code == 200
    assert r.json() == {
        "mode": "chat",
        "interests": ["marine biology", "ocean conservation"],
        "budget_per_year": 20000,
        "preferences": ["low cost", "near coast"],
        "llm_used": True,
        "fallback": False,
    }
    # §5.1: the prompt builder feeds llm.chat once, with json_mode=True
    assert len(calls) == 1
    messages, kwargs = calls[0]
    assert kwargs == {"json_mode": True}
    assert [m["role"] for m in messages] == ["system", "user"]
    assert DEMO_SENTENCE in messages[-1]["content"]


def test_chat_path_repair_retry_recovers(client, monkeypatch):
    # Attempt 1 malformed -> attempt 2 (repair turn appended) valid JSON.
    calls = _stub_chat(monkeypatch, ["not json at all", VALID_LLM_JSON])
    r = client.post("/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
    assert r.status_code == 200
    body = r.json()
    assert body["llm_used"] is True
    assert body["fallback"] is False
    assert body["interests"] == ["marine biology", "ocean conservation"]
    assert len(calls) == 2
    # Attempt 2 appends the repair user turn to the ORIGINAL messages.
    assert calls[1][0][:2] == calls[0][0]
    assert calls[1][0][2] == {
        "role": "user",
        "content": "Return ONLY valid JSON matching the schema.",
    }


# ---------------------------------------------------------------------------
# Chat path: LLM down / invalid JSON -> deterministic fallback
# ---------------------------------------------------------------------------

def test_chat_path_llm_down_uses_fallback(client, monkeypatch):
    calls = _stub_chat(
        monkeypatch,
        [RuntimeError("LLM unavailable at https://fih.luranix.win/v1")],
    )
    r = client.post("/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
    assert r.status_code == 200  # never 5xx when vLLM is down (§5.4)
    body = r.json()
    assert body["mode"] == "chat"
    assert body["llm_used"] is False
    assert body["fallback"] is True
    assert "STEM-marine" in body["interests"]
    assert body["budget_per_year"] == 20000
    assert body["preferences"] == []
    # t08 spec: exception -> exactly one repair retry, then fallback
    assert len(calls) == 2
    assert calls[1][0][-1] == {
        "role": "user",
        "content": "Return ONLY valid JSON matching the schema.",
    }


def test_chat_path_malformed_json_falls_back(client, monkeypatch):
    # LLM "up" but replying with prose instead of JSON: the validator
    # rejects both attempts -> fallback_intake parses the demo sentence.
    _stub_chat(
        monkeypatch, ["Sure! Here are my thoughts about your college plans..."]
    )
    r = client.post("/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
    assert r.status_code == 200
    body = r.json()
    assert body["llm_used"] is False
    assert body["fallback"] is True
    assert "STEM-marine" in body["interests"]
    assert body["budget_per_year"] == 20000


def test_chat_path_schema_violation_falls_back(client, monkeypatch):
    # Valid JSON but violates §5.1: empty interests + out-of-range budget.
    _stub_chat(
        monkeypatch,
        ['{"interests": [], "budget_per_year": 500, "preferences": []}'],
    )
    r = client.post("/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
    assert r.status_code == 200
    body = r.json()
    assert body["fallback"] is True
    assert body["llm_used"] is False
    # The deterministic parse took over (not the invalid LLM payload).
    assert body["interests"] == ["STEM-marine"]
    assert body["budget_per_year"] == 20000


def test_chat_garbage_text_graceful_fallback(client, monkeypatch):
    # Non-empty but meaningless text with the LLM down: the deterministic
    # path still returns a schema-valid intake (idea.md §4 LLM-down row).
    _stub_chat(monkeypatch, [RuntimeError("vLLM unreachable")])
    r = client.post("/api/intake", json={"mode": "chat", "text": "blah blah"})
    assert r.status_code == 200
    body = r.json()
    assert body["llm_used"] is False
    assert body["fallback"] is True
    assert body["interests"] == ["General interests"]
    assert body["budget_per_year"] is None
    assert body["preferences"] == []


# ---------------------------------------------------------------------------
# Form path: zero AI
# ---------------------------------------------------------------------------

def test_form_path_zero_ai(client, monkeypatch):
    _no_ai_guard(monkeypatch)  # any llm.chat call fails the test
    r = client.post("/api/intake", json={
        "mode": "form",
        "interests": ["marine biology", "environment"],
        "budget_per_year": 20000,
        "preferences": ["low cost", "near coast"],
    })
    assert r.status_code == 200
    assert r.json() == {
        "mode": "form",
        "interests": ["marine biology", "environment"],
        "budget_per_year": 20000,
        "preferences": ["low cost", "near coast"],
        "llm_used": False,
        "fallback": False,
    }


def test_form_path_minimal_fields_optional(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={"mode": "form", "interests": ["STEM"]})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "form"
    assert body["interests"] == ["STEM"]
    assert body["budget_per_year"] is None
    assert body["preferences"] == []
    assert body["llm_used"] is False
    assert body["fallback"] is False


# ---------------------------------------------------------------------------
# Validation: budget range, text bounds, list bounds -> 422 invalid_intake
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("budget", [1000, 20000, 200000])
def test_form_budget_bounds_ok(client, monkeypatch, budget):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={
        "mode": "form", "interests": ["STEM"], "budget_per_year": budget,
    })
    assert r.status_code == 200
    assert r.json()["budget_per_year"] == budget


@pytest.mark.parametrize("budget", [999, 500, 200001, 1000000])
def test_form_budget_out_of_range_422(client, monkeypatch, budget):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={
        "mode": "form", "interests": ["STEM"], "budget_per_year": budget,
    })
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_intake"


def test_form_budget_non_numeric_422(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={
        "mode": "form", "interests": ["STEM"], "budget_per_year": "abc",
    })
    assert r.status_code == 422
    body = r.json()
    assert body["error"]["code"] == "invalid_intake"
    assert "budget_per_year" in body["error"]["message"]


def test_chat_missing_text_422(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={"mode": "chat"})
    assert r.status_code == 422
    body = r.json()
    assert body["error"]["code"] == "invalid_intake"
    assert "text" in body["error"]["message"]


def test_chat_empty_or_whitespace_text_422(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    for text in ("", "   "):
        r = client.post("/api/intake", json={"mode": "chat", "text": text})
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "invalid_intake"


@pytest.mark.parametrize("length", [1, 500])
def test_chat_text_length_bounds_ok(client, monkeypatch, length):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])
    r = client.post("/api/intake", json={
        "mode": "chat", "text": "x" * length,
    })
    assert r.status_code == 200
    assert r.json()["llm_used"] is True


def test_chat_text_too_long_422(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={
        "mode": "chat", "text": "x" * 501,
    })
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_intake"


def test_form_interests_bounds_422(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    payloads = [
        {"mode": "form", "interests": []},                       # zero
        {"mode": "form", "interests": [f"interest-{i}" for i in range(9)]},
        {"mode": "form", "interests": ["x" * 61]},               # >60 chars
        {"mode": "form"},                                        # missing
    ]
    for payload in payloads:
        r = client.post("/api/intake", json=payload)
        assert r.status_code == 422, payload
        assert r.json()["error"]["code"] == "invalid_intake", payload


def test_form_preferences_bounds_422(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    payloads = [
        {"mode": "form", "interests": ["STEM"],
         "preferences": [f"pref-{i}" for i in range(7)]},  # >6
        {"mode": "form", "interests": ["STEM"],
         "preferences": ["x" * 41]},                       # >40 chars
    ]
    for payload in payloads:
        r = client.post("/api/intake", json=payload)
        assert r.status_code == 422, payload
        assert r.json()["error"]["code"] == "invalid_intake", payload


# ---------------------------------------------------------------------------
# Request-shape validation -> uniform 422 envelope
# ---------------------------------------------------------------------------

def test_missing_mode_422_envelope(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={"text": DEMO_SENTENCE})
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "invalid_intake"


def test_unknown_mode_422_envelope(client, monkeypatch):
    _no_ai_guard(monkeypatch)
    r = client.post("/api/intake", json={"mode": "telepathy"})
    assert r.status_code == 422
    body = r.json()
    assert body["error"]["code"] == "invalid_intake"
    assert "mode" in body["error"]["message"]


def test_non_object_body_422_envelope(client):
    r = client.post("/api/intake", json=["marine biology"])
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]


# ---------------------------------------------------------------------------
# Demo sentence through BOTH chat sub-paths (idea.md §7 demo-arc contract)
# ---------------------------------------------------------------------------

def test_demo_sentence_mocked_llm_path(client, monkeypatch):
    _stub_chat(monkeypatch, [
        '{"interests": ["marine biology"], "budget_per_year": 20000, '
        '"preferences": ["low cost"]}'
    ])
    r = client.post("/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
    assert r.status_code == 200
    body = r.json()
    assert body["llm_used"] is True
    assert body["fallback"] is False
    assert any("marine" in i.lower() or "stem" in i.lower()
               for i in body["interests"])
    assert body["budget_per_year"] == 20000


def test_demo_sentence_fallback_path(client, monkeypatch):
    _stub_chat(monkeypatch, [RuntimeError("LLM unavailable")])
    r = client.post("/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
    assert r.status_code == 200
    body = r.json()
    assert body["llm_used"] is False
    assert body["fallback"] is True
    assert "STEM-marine" in body["interests"]
    assert body["budget_per_year"] == 20000