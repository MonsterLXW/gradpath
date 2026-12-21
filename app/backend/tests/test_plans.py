"""pytest for the plan/share/saved-plans routes (task t09, architecture.md §4.5-§4.10).

No network anywhere: the client fixture seeds a throwaway DB, clears the
GradBuddy/Scorecard keys (zero-HTTP cached paths) and stubs ``llm.chat``
with a hermetic valid-narrative reply; per-test overrides cover the
LLM-down and GradBuddy-down degradation paths. Covers:

- demo arc: POST /api/plan for seeded UF + marine biology @ $10k budget
  reproduces the t05 fixture figures EXACTLY (gross 114704 / grant -61544 /
  net 53160 / debt 13160 @ 10000 budget, payback 0.9, tier-1 CIP4108
  earnings 58900) through the FULL route chain;
- major resolution: explicit cip_code (incl. bare-code normalization),
  interests name-match, category lookup, first-major fallback, defaults;
- narrative: LLM success, one repair retry, LLM-down template fallback
  (llm_used / provenance.narrative_fallback flags on every response);
- share round-trip: POST /api/plan -> GET /api/share/{slug} 200 with
  figures + names + co_branded_link; unknown slug -> 404 envelope;
- saved-plans CRUD lifecycle: save -> list (join-resolved names + figures)
  -> update -> delete -> 404 after delete; label defaults; 422/404 codes;
- error envelope: college_not_found / major_not_found / invalid_plan_request.

Uses the t01/t03/t04 sys.path.insert convention so collection works under
`python -I -m pytest` from app/backend.
"""

import json
import re
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import gradbuddy  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402
import seed  # noqa: E402
from main import app  # noqa: E402

# The t05 demo fixture pair: University of Florida (id 446653, sticker
# 28676 / net 13290) + Marine Biology CIP4108 @ $10k budget.
UF_ID = 446653
UF_NAME = "University of Florida"
DEMO_INTAKE = {
    "college_id": UF_ID,
    "interests": ["marine biology"],
    "budget_per_year": 10000,
}

# A schema-valid §5.2 narrative reply for the hermetic default stub.
VALID_NARRATIVE_JSON = (
    '{"headline": "UF: marine biology, financed", '
    '"why": "Four years cost about $53,160 after aid at a Florida public '
    'university.", '
    '"risks": ["Confirm aid with the financial-aid office"]}'
)


def _stub_chat(monkeypatch, replies):
    """Monkeypatch llm.chat with a scripted reply sequence.

    Each entry is either a str (returned as the assistant content) or an
    Exception instance (raised); the last entry repeats for any extra
    calls. Every recorded call captures ``(messages, kwargs)`` so tests
    can assert the §5.2 prompt contract and the repair-retry behavior.
    """
    calls = []

    def fake_chat(messages, temperature=0.3, max_tokens=1200,
                  json_mode=False, timeout=60, retries=2):
        calls.append((messages, {"json_mode": json_mode, "timeout": timeout}))
        idx = len(calls) - 1
        reply = replies[idx] if idx < len(replies) else replies[-1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm, "chat", fake_chat)
    return calls


def _default_chat(messages, temperature=0.3, max_tokens=1200,
                  json_mode=False, timeout=60, retries=2):
    """Hermetic default narrative stub: valid §5.2 JSON, zero network."""
    assert json_mode is True, "narrative calls must use json_mode=True (§5.2)"
    return VALID_NARRATIVE_JSON


@pytest.fixture
def client(monkeypatch, tmp_path):
    """Seeded, network-free TestClient over the full app.

    Throwaway DB (db.DEFAULT_DB_PATH), GradBuddy/Scorecard keys cleared
    (cached/deterministic paths, zero HTTP), /health probe stubbed, and a
    deterministic valid-narrative llm.chat default (tests override per
    path). seed.seed() populates the colleges/majors/outcomes fixtures.
    """
    monkeypatch.setattr(
        db, "DEFAULT_DB_PATH", tmp_path / "gradpath-plans-test.db"
    )
    monkeypatch.delenv("GRADBUDDY_API_KEY", raising=False)
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    monkeypatch.setattr(llm, "reachable", lambda timeout=3: True)
    monkeypatch.setattr(llm, "chat", _default_chat)
    main.reset_probe_cache()
    seed.seed()
    with TestClient(app) as client:
        yield client


# ---------------------------------------------------------------------------
# Router inclusion (main.py include_routers hook)
# ---------------------------------------------------------------------------

def test_plan_routes_included_under_api(client):
    spec = client.get("/openapi.json").json()
    expected = (
        ("/api/plan", "post"),
        ("/api/share/{slug}", "get"),
        ("/api/saved-plans", "post"),
        ("/api/saved-plans", "get"),
        ("/api/saved-plans/{saved_id}", "put"),
        ("/api/saved-plans/{saved_id}", "delete"),
    )
    for path, method in expected:
        assert path in spec["paths"], path
        assert method in spec["paths"][path], (path, method)


# ---------------------------------------------------------------------------
# POST /api/plan — demo-arc figures, resolution, defaults, errors
# ---------------------------------------------------------------------------

def test_demo_arc_plan_figures_exact(client):
    r = client.post("/api/plan", json=DEMO_INTAKE)
    assert r.status_code == 200
    body = r.json()
    plan = body["plan"]
    # The §4.5 deterministic totals for the seeded UF fixture @ $10k budget,
    # reproduced through the FULL route chain (resolve -> gradbuddy ->
    # planner -> narrative -> persist -> respond).
    assert plan["college_id"] == UF_ID
    assert plan["college_name"] == UF_NAME
    assert plan["cip_code"] == "CIP4108"  # 'marine biology' name match
    assert plan["major_name"] == "Marine Biology and Marine Science"
    assert plan["budget_per_year"] == 10000
    assert plan["gross_4yr"] == 114704  # 28676 * 4
    assert plan["grant_4yr"] == 61544  # (28676 - 13290) * 4
    assert plan["net_4yr"] == 53160  # 13290 * 4
    assert plan["four_year_total_cost"] == 53160
    assert plan["debt_load"] == 13160  # 53160 - 10000*4
    assert plan["projected_earnings_6yr"] == 58900  # tier-1 CIP4108 outcome
    assert plan["payback_ratio"] == 0.9  # 53160 / 58900
    assert plan["provenance"]["earnings_source"] == "major_outcomes"
    # Line items: the re-rendered GradBuddy cached plan — 3 entries,
    # grant negative, sums consistent with the deterministic totals.
    items = plan["line_items"]
    assert len(items) == 3
    assert [item["kind"] for item in items] == ["cost", "grant", "loan"]
    assert items[0]["amount"] == 114704
    assert items[1]["amount"] == -61544
    assert items[2]["amount"] == 13160
    assert (
        items[0]["amount"] + items[1]["amount"] == plan["four_year_total_cost"]
    )
    # Co-branded link never broken + honest provenance (no key -> cached).
    assert plan["source"] == "gradbuddy_cached"
    assert body["gradbuddy_link"] == plan["co_branded_link"]
    assert body["gradbuddy_link"].startswith("http")
    # Identity: uuid4 plan id, 8-char URL-safe share slug.
    uuid.UUID(plan["plan_id"])
    assert re.fullmatch(r"[A-Za-z0-9_-]{8}", plan["share_slug"])
    assert plan["llm_used"] is True  # default hermetic narrative stub
    assert plan["narrative"] == json.loads(VALID_NARRATIVE_JSON)


def test_plan_default_budget_when_omitted(client):
    r = client.post("/api/plan", json={"college_id": UF_ID})
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["budget_per_year"] == 20000  # t09 spec default
    assert plan["debt_load"] == 0  # 53160 <= 20000*4
    assert plan["four_year_total_cost"] == 53160
    assert re.fullmatch(r"[A-Za-z0-9_-]{8}", plan["share_slug"])


@pytest.mark.parametrize("cip", ["CIP5138", "cip5138", "5138"])
def test_explicit_cip_code_override(client, cip):
    r = client.post("/api/plan", json={"college_id": UF_ID, "cip_code": cip})
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["cip_code"] == "CIP5138"  # normalization: bare/lower -> CIP####
    assert plan["major_name"] == "Nursing"


def test_interests_category_lookup(client):
    # 'STEM' matches no major NAME -> the category path fires: the first
    # STEM candidate in deterministic cip order is CIP1108 Computer Science.
    r = client.post("/api/plan", json={"college_id": UF_ID, "interests": ["STEM"]})
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["cip_code"] == "CIP1108"
    assert plan["provenance"]["major_matched"] is True


def test_unknown_college_404(client):
    r = client.post("/api/plan", json={"college_id": 999999})
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "college_not_found"


def test_unknown_major_404(client):
    r = client.post("/api/plan", json={"college_id": UF_ID, "cip_code": "CIP9999"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "major_not_found"


@pytest.mark.parametrize("payload", [
    {},  # college_id missing
    {"college_id": "abc"},  # non-int college_id
    {"college_id": True},  # bool is not an int id
    {"college_id": UF_ID, "budget_per_year": 500},  # out of range
    {"college_id": UF_ID, "interests": "marine"},  # non-list interests
    {"college_id": UF_ID, "interests": [f"i{i}" for i in range(9)]},  # > 8
    {"college_id": UF_ID, "interests": ["x" * 61]},  # > 60 chars
    {"college_id": UF_ID, "preferences": [f"p{i}" for i in range(7)]},  # > 6
    {"college_id": UF_ID, "preferences": ["x" * 41]},  # > 40 chars
    {"college_id": UF_ID, "cip_code": ""},  # empty cip override
])
def test_bad_plan_body_422_envelope(client, payload):
    r = client.post("/api/plan", json=payload)
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "invalid_plan_request"


def test_gradbuddy_live_failure_degrades_to_cached(client, monkeypatch):
    # A key present -> the live tier runs; an exploding requests.post proves
    # the cached-sample degradation keeps figures + co_branded_link (§4.5,
    # t09 verify: "gradbuddy_link present even when the live call raises").
    monkeypatch.setenv("GRADBUDDY_API_KEY", "test-key-not-real")

    def exploding_post(*args, **kwargs):
        raise RuntimeError("GradBuddy API unreachable (demo network failure)")

    monkeypatch.setattr(gradbuddy.requests, "post", exploding_post)
    r = client.post("/api/plan", json=DEMO_INTAKE)
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["source"] == "gradbuddy_cached"
    assert plan["four_year_total_cost"] == 53160
    assert plan["debt_load"] == 13160
    assert r.json()["gradbuddy_link"].startswith("http")


# ---------------------------------------------------------------------------
# Narrative: LLM success / repair retry / LLM-down fallback (§5.2, §5.4)
# ---------------------------------------------------------------------------

def test_narrative_llm_success_single_call(client, monkeypatch):
    calls = _stub_chat(monkeypatch, [VALID_NARRATIVE_JSON])
    r = client.post("/api/plan", json=DEMO_INTAKE)
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["llm_used"] is True
    assert plan["provenance"]["narrative_fallback"] is False
    assert plan["narrative"] == json.loads(VALID_NARRATIVE_JSON)
    # §5.2 prompt contract: json_mode + the §10 20s narrative timeout cap.
    assert len(calls) == 1
    assert calls[0][1] == {"json_mode": True, "timeout": 20}
    assert [m["role"] for m in calls[0][0]] == ["system", "user"]


def test_narrative_repair_retry_recovers(client, monkeypatch):
    # Attempt 1 schema-invalid -> attempt 2 (repair turn appended) valid.
    calls = _stub_chat(
        monkeypatch, ["headline only, no json at all", VALID_NARRATIVE_JSON]
    )
    r = client.post("/api/plan", json=DEMO_INTAKE)
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["llm_used"] is True
    assert len(calls) == 2
    assert calls[1][0][:2] == calls[0][0]  # repair turn appends, never replaces
    assert calls[1][0][2] == {
        "role": "user",
        "content": "Return ONLY valid JSON matching the schema.",
    }


def test_narrative_llm_down_uses_template(client, monkeypatch):
    _stub_chat(
        monkeypatch,
        [RuntimeError("LLM unavailable at https://fih.luranix.win/v1")],
    )
    r = client.post("/api/plan", json=DEMO_INTAKE)
    assert r.status_code == 200  # never 5xx when vLLM is down (§5.4)
    plan = r.json()["plan"]
    assert plan["llm_used"] is False
    assert plan["provenance"]["narrative_fallback"] is True
    narrative = plan["narrative"]
    # Template sentences interpolate the plan's own numbers (fallbacks.py).
    assert UF_NAME in narrative["headline"]
    assert "$" in narrative["why"]
    assert narrative["risks"]
    # The deterministic figures survive the LLM-down path untouched.
    assert plan["four_year_total_cost"] == 53160
    assert plan["debt_load"] == 13160
    assert plan["projected_earnings_6yr"] == 58900


# ---------------------------------------------------------------------------
# GET /api/share/{slug} — round-trip + 404 (§4.6)
# ---------------------------------------------------------------------------

def test_share_roundtrip(client):
    created = client.post("/api/plan", json=DEMO_INTAKE).json()
    slug = created["plan"]["share_slug"]
    r = client.get(f"/api/share/{slug}")
    assert r.status_code == 200
    body = r.json()
    plan = body["plan"]
    assert plan["plan_id"] == created["plan"]["plan_id"]
    assert plan["share_slug"] == slug
    # Figures persisted with the narrative round-trip byte-for-byte.
    assert plan["four_year_total_cost"] == 53160
    assert plan["projected_earnings_6yr"] == 58900
    assert plan["debt_load"] == 13160
    assert plan["payback_ratio"] == 0.9
    assert plan["line_items"][1]["amount"] == -61544
    assert body["college_name"] == UF_NAME
    assert body["major_name"] == "Marine Biology and Marine Science"
    # Co-branded link never broken on the read-only journey-B view.
    assert body["gradbuddy_link"] == created["gradbuddy_link"]
    assert body["gradbuddy_link"].startswith("http")
    assert plan["co_branded_link"] == body["gradbuddy_link"]
    # Provenance flags ride the share payload too (§5.4 honesty stamps).
    assert plan["provenance"]["narrative_fallback"] is False
    assert plan["narrative"]["headline"]


def test_share_unknown_slug_404_envelope(client):
    r = client.get("/api/share/nosuch1")
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "share_not_found"


def test_share_malformed_slug_404_envelope(client):
    # §8 slug format ^[A-Za-z0-9_-]{6,16}$: a malformed slug can never match
    # a generated token, so it 404s in the same envelope — and the error
    # echo stays bounded even for an arbitrarily long path segment.
    r = client.get("/api/share/Bad$slug!")
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "share_not_found"

    long_r = client.get("/api/share/" + "Z" * 200)
    assert long_r.status_code == 404
    long_body = long_r.json()
    assert long_body["error"]["code"] == "share_not_found"
    assert len(long_body["error"]["message"]) <= 60  # bounded echo (slug[:16])


# ---------------------------------------------------------------------------
# Saved-plans CRUD lifecycle (§4.7-§4.10)
# ---------------------------------------------------------------------------

def test_saved_plans_crud_lifecycle(client):
    plan_id = client.post("/api/plan", json=DEMO_INTAKE).json()["plan"]["plan_id"]

    # CREATE — 201 with the §4.7 body.
    r = client.post("/api/saved-plans", json={"plan_id": plan_id, "label": "UF marine"})
    assert r.status_code == 201
    created = r.json()
    assert created["plan_id"] == plan_id
    assert created["label"] == "UF marine"
    uuid.UUID(created["saved_id"])
    assert created["saved_at"]

    # READ — list with join-resolved names + plan figures (§4.8).
    r = client.get("/api/saved-plans")
    assert r.status_code == 200
    items = r.json()["saved_plans"]
    assert len(items) == 1
    item = items[0]
    assert item["saved_id"] == created["saved_id"]
    assert item["label"] == "UF marine"
    assert item["plan"]["college_name"] == UF_NAME
    assert item["plan"]["major_name"] == "Marine Biology and Marine Science"
    assert item["plan"]["four_year_total_cost"] == 53160
    assert item["plan"]["debt_load"] == 13160
    assert item["plan"]["share_slug"]

    # UPDATE — relabel, 200 with the updated row.
    saved_id = created["saved_id"]
    r = client.put(f"/api/saved-plans/{saved_id}", json={"label": "UF marine v2"})
    assert r.status_code == 200
    updated = r.json()
    assert updated["label"] == "UF marine v2"
    assert updated["saved_id"] == saved_id
    assert updated["plan_id"] == plan_id
    assert client.get("/api/saved-plans").json()["saved_plans"][0]["label"] == "UF marine v2"

    # DELETE — 204, no body.
    r = client.delete(f"/api/saved-plans/{saved_id}")
    assert r.status_code == 204
    assert r.content == b""

    # Gone: list empty; PUT/DELETE -> 404 saved_not_found envelope.
    assert client.get("/api/saved-plans").json() == {"saved_plans": []}
    r = client.put(f"/api/saved-plans/{saved_id}", json={"label": "x"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "saved_not_found"
    r = client.delete(f"/api/saved-plans/{saved_id}")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "saved_not_found"


def test_saved_label_optional_defaults_to_college(client):
    plan_id = client.post("/api/plan", json=DEMO_INTAKE).json()["plan"]["plan_id"]
    r = client.post("/api/saved-plans", json={"plan_id": plan_id})
    assert r.status_code == 201
    assert r.json()["label"] == UF_NAME  # college-name default


def test_saved_missing_plan_id_422(client):
    r = client.post("/api/saved-plans", json={"label": "x"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_plan_request"


def test_saved_unknown_plan_404(client):
    r = client.post("/api/saved-plans", json={"plan_id": "not-a-real-plan"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "plan_not_found"


def test_saved_label_bounds(client):
    plan_id = client.post("/api/plan", json=DEMO_INTAKE).json()["plan"]["plan_id"]
    r = client.post("/api/saved-plans", json={"plan_id": plan_id, "label": "L" * 80})
    assert r.status_code == 201
    saved_id = r.json()["saved_id"]
    # Oversized label on POST -> 422 invalid_label.
    r = client.post("/api/saved-plans", json={"plan_id": plan_id, "label": "L" * 81})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_label"
    # Oversized / missing label on PUT -> 422 invalid_label.
    r = client.put(f"/api/saved-plans/{saved_id}", json={"label": "L" * 81})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_label"
    r = client.put(f"/api/saved-plans/{saved_id}", json={})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_label"


def test_saved_list_empty_on_fresh_db(client):
    assert client.get("/api/saved-plans").json() == {"saved_plans": []}


# ---------------------------------------------------------------------------
# Cross-cutting: provenance flags + zero-AI read/write routes
# ---------------------------------------------------------------------------

def test_provenance_flags_present_in_every_plan_response(client):
    created = client.post("/api/plan", json=DEMO_INTAKE).json()["plan"]
    share = client.get(f"/api/share/{created['share_slug']}").json()["plan"]
    for plan in (created, share):
        prov = plan["provenance"]
        assert prov["major_matched"] is True
        assert prov["budget_known"] is True
        assert prov["economics_known"] is True
        assert prov["earnings_source"] == "major_outcomes"
        assert prov["narrative_fallback"] is False  # default hermetic stub
        assert isinstance(plan["llm_used"], bool)
        assert plan["narrative"]["headline"]
        assert plan["co_branded_link"].startswith("http")


def test_share_and_saved_never_call_llm(client, monkeypatch):
    # §5.4: share + saved CRUD are pure reads/writes — zero AI calls.
    created = client.post("/api/plan", json=DEMO_INTAKE).json()

    def exploding_chat(*args, **kwargs):
        raise AssertionError("share/saved routes must never call the LLM (§5.4)")

    monkeypatch.setattr(llm, "chat", exploding_chat)
    slug = created["plan"]["share_slug"]
    assert client.get(f"/api/share/{slug}").status_code == 200
    saved = client.post(
        "/api/saved-plans", json={"plan_id": created["plan"]["plan_id"]}
    )
    assert saved.status_code == 201
    saved_id = saved.json()["saved_id"]
    assert client.get("/api/saved-plans").status_code == 200
    assert client.put(
        f"/api/saved-plans/{saved_id}", json={"label": "Renamed"}
    ).status_code == 200
    assert client.delete(f"/api/saved-plans/{saved_id}").status_code == 204