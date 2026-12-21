"""pytest for the explain orchestrator + POST /api/explain (task t11).

No network anywhere: ``llm.chat`` is monkeypatched per test (valid JSON,
prose, schema-violating JSON, raising). Covers the t11 acceptance contract:

- mocked-LLM valid path -> sentences + llm_used True / fallback False, with
  the §5.3 prompt contract (build_explain_prompt -> llm.chat(json_mode=True),
  payload numbers embedded in the user message);
- LLM raising RuntimeError -> fallback_explain template sentences containing
  '$' + llm_used False / fallback True (the LLM-firewall guarantee, §5.4);
- malformed JSON -> exactly one repair retry (same repair turn as the intake
  route), then fallback; repair retry succeeding on attempt 2;
- every fallback sentence cites a number — asserted by running the fallback
  output through prompts.validate_explain_json (the §5.3 validator contract);
- BOTH payload shapes: the compare result (§4.11, has 'deltas') and a single
  plan object (§4.5), plus the §4.5 response wrapper ({"plan": ...}) which
  the service unwraps before prompting/falling back;
- context validation: 'compare' | 'plan' accepted, anything else ->
  ValueError('invalid_context') at the service and 422 invalid_context at
  the route; non-object payload -> 422 invalid_payload;
- graceful None payload: the generic fallback branch still returns
  schema-valid sentences.
"""

import json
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
import prompts  # noqa: E402
from main import app  # noqa: E402
# Direct submodule import: services/__init__ rebinds the package attribute
# ``explain`` to the function, so ``from services import explain`` would
# return the function, not the module.
from services.explain import REPAIR_RETRY_MESSAGE, explain  # noqa: E402

# The §4.11 compare result shape (services.compare output) used as payload.
COMPARE_PAYLOAD = {
    "plans": [
        {"saved_id": "saved-a", "label": "State University",
         "college_name": "State University",
         "four_year_total_cost": 56800, "projected_earnings_6yr": 58900,
         "debt_load": 16800, "payback_ratio": 0.96},
        {"saved_id": "saved-b", "label": "Community College",
         "college_name": "Community College of Denver",
         "four_year_total_cost": 48000, "projected_earnings_6yr": 52000,
         "debt_load": 8000, "payback_ratio": 0.92},
    ],
    "deltas": {
        "best_cost_saved_id": "saved-b", "best_cost_amount": 8800,
        "best_earnings_saved_id": "saved-a", "best_earnings_amount": 6900,
        "debt_spread": 8800,
    },
    "summary": "2 plans compared. Cheapest four-year total: Community College"
               " at $48,000.",
}

# The §4.5 plan object shape (services.planner output) used as payload.
PLAN_PAYLOAD = {
    "college_name": "State University",
    "major_name": "Marine Biology and Marine Science",
    "four_year_total_cost": 56800, "projected_earnings_6yr": 58900,
    "debt_load": 16800, "payback_ratio": 0.96,
    "line_items": [
        {"label": "Tuition & fees (4 yr)", "amount": 114416, "kind": "cost"},
        {"label": "Average grant aid (4 yr)", "amount": -57616, "kind": "grant"},
        {"label": "Loans needed vs budget", "amount": 16800, "kind": "loan"},
    ],
}

VALID_LLM_JSON = (
    '{"sentences": ["State University costs $56,800 over four years after '
    'aid.", "Community College is $8,800 cheaper but projects $6,900 less '
    'in six-year earnings."], "extra_ignored": true}'
)


@pytest.fixture
def client(monkeypatch, tmp_path):
    """Explain-safe TestClient: throwaway DB, LLM probe stubbed (no network)."""
    monkeypatch.setattr(
        db, "DEFAULT_DB_PATH", tmp_path / "gradpath-explain-test.db"
    )
    monkeypatch.setattr(llm, "reachable", lambda timeout=3: True)
    main.reset_probe_cache()
    with TestClient(app) as client:
        yield client


def _stub_chat(monkeypatch, replies):
    """Monkeypatch llm.chat with a scripted reply sequence (str = return,
    Exception = raise; the last entry repeats). Records every call."""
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


def _assert_schema_valid(sentences):
    """Every fallback output must pass the §5.3 validator contract."""
    ok, parsed = prompts.validate_explain_json(
        json.dumps({"sentences": sentences}))
    assert ok is True, parsed
    return parsed["sentences"]


# ---------------------------------------------------------------------------
# Service: LLM-up happy path
# ---------------------------------------------------------------------------

def test_llm_success_path(monkeypatch):
    calls = _stub_chat(monkeypatch, [VALID_LLM_JSON])
    result = explain("compare", COMPARE_PAYLOAD)
    assert result["llm_used"] is True
    assert result["fallback"] is False
    assert 1 <= len(result["sentences"]) <= 4
    assert all(len(s) <= 200 for s in result["sentences"])
    # §5.3 prompt contract: build_explain_prompt -> llm.chat(json_mode=True)
    assert len(calls) == 1
    messages, kwargs = calls[0]
    assert kwargs == {"json_mode": True}
    assert [m["role"] for m in messages] == ["system", "user"]
    # the deterministic payload numbers are embedded in the user message
    assert "56800" in messages[-1]["content"]
    assert "8800" in messages[-1]["content"]


def test_plan_context_success_path(monkeypatch):
    _stub_chat(monkeypatch, [
        '{"sentences": ["Four-year total cost is $56,800 at State '
        'University."]}',
    ])
    result = explain("plan", PLAN_PAYLOAD)
    assert result["llm_used"] is True
    assert result["sentences"] == [
        "Four-year total cost is $56,800 at State University."]


# ---------------------------------------------------------------------------
# Service: LLM-down -> deterministic fallback (both payload shapes)
# ---------------------------------------------------------------------------

def test_llm_down_falls_back_compare_shape(monkeypatch):
    _stub_chat(monkeypatch, [RuntimeError("LLM unavailable at vLLM")])
    result = explain("compare", COMPARE_PAYLOAD)
    assert result["llm_used"] is False
    assert result["fallback"] is True
    assert 2 <= len(result["sentences"]) <= 3  # fallback_explain: 2-3
    assert any("$" in s for s in result["sentences"])
    # validator contract: every sentence cites a number, <=200 chars
    _assert_schema_valid(result["sentences"])


def test_llm_down_falls_back_plan_shape(monkeypatch):
    _stub_chat(monkeypatch, [RuntimeError("vLLM unreachable")])
    result = explain("plan", PLAN_PAYLOAD)
    assert result["llm_used"] is False
    assert result["fallback"] is True
    joined = " ".join(result["sentences"])
    # template sentences interpolate the plan's OWN numbers
    assert "$56,800" in joined
    assert "$58,900" in joined
    _assert_schema_valid(result["sentences"])


def test_llm_down_wrapped_plan_unwraps(monkeypatch):
    # §4.5 response wrapper {"plan": {...}, "gradbuddy_link": ...}
    calls = _stub_chat(monkeypatch, [RuntimeError("vLLM unreachable")])
    result = explain("plan", {
        "plan": PLAN_PAYLOAD,
        "gradbuddy_link": "https://example.test/co-branded",
    })
    assert result["fallback"] is True
    assert "$56,800" in " ".join(result["sentences"])
    # the unwrapped inner plan is what the prompt saw
    assert "56800" in calls[0][0][-1]["content"]


def test_none_payload_graceful(monkeypatch):
    _stub_chat(monkeypatch, [RuntimeError("vLLM unreachable")])
    result = explain("compare", None)
    assert result["fallback"] is True
    assert _assert_schema_valid(result["sentences"]) == result["sentences"]


# ---------------------------------------------------------------------------
# Service: repair retry + schema violations + context validation
# ---------------------------------------------------------------------------

def test_malformed_json_repair_retry_then_fallback(monkeypatch):
    # Attempt 1 prose -> attempt 2 (repair turn appended) ALSO prose ->
    # deterministic fallback ran.
    calls = _stub_chat(monkeypatch, ["Sure! Some tradeoff thoughts..."])
    result = explain("compare", COMPARE_PAYLOAD)
    assert result["llm_used"] is False
    assert result["fallback"] is True
    assert len(calls) == 2
    assert calls[1][0][:2] == calls[0][0]
    assert calls[1][0][2] == {
        "role": "user",
        "content": "Return ONLY valid JSON matching the schema.",
    }


def test_repair_retry_recovers(monkeypatch):
    # Attempt 1 schema-violating -> attempt 2 valid -> llm_used True.
    calls = _stub_chat(monkeypatch, [
        '{"sentences": []}',  # violates §5.3: needs 1-4 items
        VALID_LLM_JSON,
    ])
    result = explain("compare", COMPARE_PAYLOAD)
    assert result["llm_used"] is True
    assert result["fallback"] is False
    assert len(calls) == 2
    assert calls[1][0][2] == REPAIR_RETRY_MESSAGE


def test_schema_violation_twice_falls_back(monkeypatch):
    calls = _stub_chat(monkeypatch, [
        '{"sentences": []}',                       # zero items
        '{"sentences": ["no digits here at all"]}',  # cites no number
    ])
    result = explain("compare", COMPARE_PAYLOAD)
    assert result["llm_used"] is False
    assert result["fallback"] is True
    assert len(calls) == 2


@pytest.mark.parametrize("context", ["telepathy", "", None, "COMPARE!"])
def test_invalid_context_raises(monkeypatch, context):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])  # must never be reached
    with pytest.raises(ValueError) as exc:
        explain(context, COMPARE_PAYLOAD)
    assert str(exc.value) == "invalid_context"


def test_valid_context_case_insensitive(monkeypatch):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])
    result = explain(" Compare ", COMPARE_PAYLOAD)
    assert result["llm_used"] is True


# ---------------------------------------------------------------------------
# Routes: POST /api/explain
# ---------------------------------------------------------------------------

def test_explain_route_success(client, monkeypatch):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])
    r = client.post("/api/explain", json={
        "context": "compare", "payload": COMPARE_PAYLOAD})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"sentences", "llm_used", "fallback"}
    assert body["llm_used"] is True
    assert body["fallback"] is False
    assert 1 <= len(body["sentences"]) <= 4


def test_explain_route_llm_down(client, monkeypatch):
    _stub_chat(monkeypatch, [RuntimeError("LLM unavailable")])
    r = client.post("/api/explain", json={
        "context": "plan", "payload": PLAN_PAYLOAD})
    assert r.status_code == 200  # never 5xx when vLLM is down (§5.4)
    body = r.json()
    assert body["llm_used"] is False
    assert body["fallback"] is True
    assert any("$" in s for s in body["sentences"])


def test_explain_route_unknown_context_422(client, monkeypatch):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])
    r = client.post("/api/explain", json={
        "context": "telepathy", "payload": COMPARE_PAYLOAD})
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "invalid_context"
    assert "context" in body["error"]["message"]


def test_explain_route_missing_context_422(client, monkeypatch):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])
    r = client.post("/api/explain", json={"payload": COMPARE_PAYLOAD})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_context"


def test_explain_route_bad_payload_422(client, monkeypatch):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])
    for payload in ("just text", ["list"], None):
        r = client.post("/api/explain",
                        json={"context": "compare", "payload": payload})
        assert r.status_code == 422, payload
        body = r.json()
        assert body["error"]["code"] == "invalid_payload", payload


def test_explain_route_missing_payload_422(client, monkeypatch):
    _stub_chat(monkeypatch, [VALID_LLM_JSON])
    r = client.post("/api/explain", json={"context": "compare"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_payload"


def test_explain_route_non_object_body_422_envelope(client):
    r = client.post("/api/explain", json=["compare", {}])
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert isinstance(body["error"]["message"], str)