"""pytest for compare + explain routes (task t11, architecture.md §4.11).

No network anywhere: service tests call services.compare.compute_comparison
directly (pure math), route tests use a seeded temp DB with ``llm.chat``
monkeypatched per test. Covers the t11 acceptance contract:

- exact delta math on a hand-computed 2-plan fixture (State University vs
  Community College — idea.md Journey A step 4): best cost/earnings ids +
  amounts, debt spread, payback spread + savings pct, template summary;
- the 3-plan case (costs 56800/48000/72000) with exact best-cost id/amount
  and debt_spread math;
- single-plan / empty / 4-plan edges -> ValueError('need_two_to_three_plans');
  non-dict row -> ValueError('invalid_plan_row');
- missing/zero figures degrade gracefully (payback DERIVED when cost+earnings
  exist, zero-earnings guard — no ZeroDivisionError; all-None rows still
  produce a valid body);
- deterministic ordering: plans keep input order, identical input ->
  identical output, positional identity for rows without saved_id;
- row-shape tolerance: figures at top level, under "plan", or inside
  "plan_json" (the db.list_saved_plans join shape);
- routes: GET /api/compare?ids= (200 exact deltas, 422 need_two_to_three_plans
  on 1/4/missing ids, 404 saved_not_found on unknown id, optional explain
  block), POST /api/compare with ids OR inline plans (200 + error codes),
  and the router is picked up by main.py's include_routers hook under /api.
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
import seed  # noqa: E402
from main import app  # noqa: E402
from services import compare as compare_service  # noqa: E402

# --- Hand-computed 2-plan fixture (idea.md Journey A step 4) ----------------
# State University: net $14,200/yr (t07 fixture) -> cost 56800; budget
# $10,000/yr -> debt 56800 - 40000 = 16800; payback round(56800/58900,2)=0.96.
# Community College: net $12,000/yr -> cost 48000; debt 48000 - 40000 = 8000;
# payback round(48000/52000,2)=0.92.
PLAN_A = {
    "saved_id": "saved-a", "label": "State University",
    "college_name": "State University",
    "major_name": "Marine Biology and Marine Science",
    "four_year_total_cost": 56800, "projected_earnings_6yr": 58900,
    "debt_load": 16800, "payback_ratio": 0.96,
}
PLAN_B = {
    "saved_id": "saved-b", "label": "Community College",
    "college_name": "Community College of Denver",
    "major_name": "Marine Biology and Marine Science",
    "four_year_total_cost": 48000, "projected_earnings_6yr": 52000,
    "debt_load": 8000, "payback_ratio": 0.92,
}
# Hand-computed expected deltas for the pair above:
#   best cost      -> saved-b, amount 56800-48000 = 8800
#   best earnings  -> saved-a, amount 58900-52000 = 6900
#   debt spread    -> 16800-8000 = 8800
#   best payback   -> saved-b (0.92), spread round(0.96-0.92, 2) = 0.04
#   savings pct    -> round(8800/56800*100, 1) = 15.5
PLAN_C = {
    "saved_id": "saved-c", "label": "Research University",
    "college_name": "Research University",
    "major_name": "Marine Biology and Marine Science",
    "four_year_total_cost": 72000, "projected_earnings_6yr": 71000,
    "debt_load": 32000, "payback_ratio": 1.01,  # round(72000/71000, 2)
}


@pytest.fixture
def client(monkeypatch, tmp_path):
    """Compare-safe TestClient: seeded temp DB, LLM probe stubbed (no network)."""
    db_path = tmp_path / "gradpath-compare-test.db"
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", db_path)
    monkeypatch.setattr(llm, "reachable", lambda timeout=3: True)
    main.reset_probe_cache()
    seed.seed(db_path=db_path)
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


def _make_saved_plans(specs):
    """Persist (label, figures) specs into the temp DB; returns saved ids.

    Uses the t01 db helpers (insert_plan + insert_saved_plan) with a seeded
    college and the CIP4108 marine-biology major, so the route's join
    resolves real college_name/major_name.
    """
    saved_ids = []
    with db.connection() as conn:
        college_ids = [r["id"] for r in
                       conn.execute("SELECT id FROM colleges ORDER BY id LIMIT 3")]
        for i, (label, figures) in enumerate(specs):
            plan = db.insert_plan(
                conn,
                college_id=college_ids[i % len(college_ids)],
                cip_code="CIP4108",
                intake_json="{}",
                plan_json=json.dumps(figures),
                source="deterministic",
            )
            saved = db.insert_saved_plan(conn, plan_id=plan["id"], label=label)
            saved_ids.append(saved["id"])
    return saved_ids


# ---------------------------------------------------------------------------
# Service: exact delta math (2-plan, hand-computed)
# ---------------------------------------------------------------------------

def test_two_plan_deltas_exact():
    result = compare_service.compute_comparison([PLAN_A, PLAN_B])
    assert set(result) == {"plans", "deltas", "summary"}
    # plans keep INPUT order and carry the §4.11 eight-key row shape
    assert [p["saved_id"] for p in result["plans"]] == ["saved-a", "saved-b"]
    assert set(result["plans"][0]) == {
        "saved_id", "label", "college_name", "major_name",
        "four_year_total_cost", "projected_earnings_6yr", "debt_load",
        "payback_ratio",
    }
    deltas = result["deltas"]
    assert deltas["best_cost_saved_id"] == "saved-b"        # 48000 < 56800
    assert deltas["best_cost_amount"] == 8800               # 56800 - 48000
    assert deltas["best_earnings_saved_id"] == "saved-a"    # 58900 > 52000
    assert deltas["best_earnings_amount"] == 6900           # 58900 - 52000
    assert deltas["debt_spread"] == 8800                    # 16800 - 8000
    # additive extras (t11 brief): payback deltas + savings percentage
    assert deltas["best_payback_saved_id"] == "saved-b"     # 0.92 < 0.96
    assert deltas["payback_spread"] == 0.04                 # 0.96 - 0.92
    assert deltas["best_cost_savings_pct"] == 15.5          # 8800/56800*100


def test_two_plan_summary_cites_computed_numbers():
    result = compare_service.compute_comparison([PLAN_A, PLAN_B])
    summary = result["summary"]
    assert "2 plans compared." in summary
    assert "Community College" in summary and "$48,000" in summary
    assert "$58,900" in summary   # best earnings figure
    assert "$8,800" in summary    # debt spread figure


# ---------------------------------------------------------------------------
# Service: 3-plan case (tasks.json: costs 56800/48000/72000)
# ---------------------------------------------------------------------------

def test_three_plan_deltas_exact():
    result = compare_service.compute_comparison([PLAN_A, PLAN_B, PLAN_C])
    assert len(result["plans"]) == 3
    deltas = result["deltas"]
    # best cost: Community College 48000; amount = priciest - cheapest
    assert deltas["best_cost_saved_id"] == "saved-b"
    assert deltas["best_cost_amount"] == 24000              # 72000 - 48000
    # best earnings: Research University 71000; amount vs lowest (52000)
    assert deltas["best_earnings_saved_id"] == "saved-c"
    assert deltas["best_earnings_amount"] == 19000          # 71000 - 52000
    # debt spread: 32000 - 8000
    assert deltas["debt_spread"] == 24000
    # payback: best is lowest ratio (0.92), spread round(1.01-0.92, 2)
    assert deltas["best_payback_saved_id"] == "saved-b"
    assert deltas["payback_spread"] == 0.09
    assert deltas["best_cost_savings_pct"] == 33.3          # 24000/72000*100
    assert "3 plans compared." in result["summary"]


# ---------------------------------------------------------------------------
# Service: count edges + invalid rows
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("rows", [
    [],
    [PLAN_A],
    [PLAN_A, PLAN_B, PLAN_C, dict(PLAN_A, saved_id="saved-d")],
    {"a": 1},                       # not a list
    None,
])
def test_count_outside_two_to_three_raises(rows):
    with pytest.raises(ValueError) as exc:
        compare_service.compute_comparison(rows)
    assert str(exc.value) == "need_two_to_three_plans"


def test_non_dict_row_raises_invalid_plan_row():
    with pytest.raises(ValueError) as exc:
        compare_service.compute_comparison([PLAN_A, "not a plan"])
    assert str(exc.value) == "invalid_plan_row"


def test_compare_plans_alias_is_the_same_function():
    # The t11 brief's short name is an alias of compute_comparison.
    assert compare_service.compare_plans is compare_service.compute_comparison
    result = compare_service.compare_plans([PLAN_A, PLAN_B])
    assert result["deltas"]["best_cost_amount"] == 8800


# ---------------------------------------------------------------------------
# Service: graceful degradation + tolerance + determinism
# ---------------------------------------------------------------------------

def test_missing_payback_is_derived_with_zero_guard():
    rows = [
        # cost + earnings but NO payback_ratio -> derived round(56800/58900,2)
        {"saved_id": "x", "label": "X", "four_year_total_cost": 56800,
         "projected_earnings_6yr": 58900, "debt_load": 16800},
        # zero earnings -> payback stays None (no ZeroDivisionError)
        {"saved_id": "y", "label": "Y", "four_year_total_cost": 48000,
         "projected_earnings_6yr": 0, "debt_load": 0},
    ]
    result = compare_service.compute_comparison(rows)
    by_id = {p["saved_id"]: p for p in result["plans"]}
    assert by_id["x"]["payback_ratio"] == 0.96   # derived, planner formula
    assert by_id["y"]["payback_ratio"] is None   # zero-earnings guard
    # deltas still compute over the usable figures only
    assert result["deltas"]["best_cost_saved_id"] == "y"
    assert result["deltas"]["best_cost_amount"] == 8800


def test_all_figures_missing_degrades_gracefully():
    rows = [{"saved_id": "p", "label": "Mystery"},
            {"saved_id": "q", "label": "Also mystery"}]
    result = compare_service.compute_comparison(rows)
    assert len(result["plans"]) == 2
    assert all(p["four_year_total_cost"] is None for p in result["plans"])
    deltas = result["deltas"]
    assert deltas["best_cost_saved_id"] is None
    assert deltas["best_cost_amount"] is None
    assert deltas["debt_spread"] is None
    # summary still cites a number (the plan count) — schema-safe for t15
    assert result["summary"] == "2 plans compared."


def test_row_shape_tolerance_plan_json_and_nested_plan():
    # db.list_saved_plans join shape: figures inside plan_json
    joined = {
        "saved_id": "j1", "label": "UF",
        "college_name": "University of Florida",
        "major_name": "Marine Biology and Marine Science",
        "plan_json": json.dumps({
            "four_year_total_cost": 53160, "projected_earnings_6yr": 58900,
            "debt_load": 13160, "payback_ratio": 0.9,
        }),
    }
    # planner-shaped nested variant: figures under "plan"
    nested = {"saved_id": "j2", "label": "CC", "plan": {
        "four_year_total_cost": 48000, "projected_earnings_6yr": 52000,
        "debt_load": 8000,
    }}
    result = compare_service.compute_comparison([joined, nested])
    by_id = {p["saved_id"]: p for p in result["plans"]}
    assert by_id["j1"]["four_year_total_cost"] == 53160
    assert by_id["j1"]["payback_ratio"] == 0.9
    assert by_id["j1"]["college_name"] == "University of Florida"
    assert by_id["j2"]["four_year_total_cost"] == 48000
    # j2 has no payback but cost+earnings -> derived round(48000/52000,2)=0.92
    assert by_id["j2"]["payback_ratio"] == 0.92
    assert result["deltas"]["best_cost_saved_id"] == "j2"
    assert result["deltas"]["debt_spread"] == 5160  # 13160 - 8000


def test_deterministic_ordering_and_positional_identity():
    # No saved_id and no label -> deterministic positional identity.
    rows = [
        {"college_name": "First College", "four_year_total_cost": 60000,
         "projected_earnings_6yr": 61000, "debt_load": 20000},
        {"college_name": "Second College", "four_year_total_cost": 50000,
         "projected_earnings_6yr": 55000, "debt_load": 10000},
    ]
    first = compare_service.compute_comparison(rows)
    second = compare_service.compute_comparison(rows)
    assert first == second  # pure function: identical input -> identical output
    assert [p["saved_id"] for p in first["plans"]] == ["plan-1", "plan-2"]
    assert first["plans"][0]["label"] == "First College"
    assert first["deltas"]["best_cost_saved_id"] == "plan-2"
    # input order is preserved even when the winner is the second row
    assert [p["label"] for p in first["plans"]] == [
        "First College", "Second College"]


# ---------------------------------------------------------------------------
# Routes: GET /api/compare
# ---------------------------------------------------------------------------

def test_compare_router_included_under_api(client):
    spec = client.get("/openapi.json").json()
    assert "/api/compare" in spec["paths"]
    assert "get" in spec["paths"]["/api/compare"]
    assert "post" in spec["paths"]["/api/compare"]
    assert "post" in spec["paths"]["/api/explain"]


def test_get_compare_two_saved_ids_exact_deltas(client):
    ids = _make_saved_plans([
        ("State University", PLAN_A),
        ("Community College", PLAN_B),
    ])
    r = client.get(f"/api/compare?ids={ids[0]},{ids[1]}")
    assert r.status_code == 200
    body = r.json()
    assert [p["label"] for p in body["plans"]] == [
        "State University", "Community College"]
    # the join resolves real college/major names from the seed data
    assert body["plans"][0]["college_name"]  # non-empty seeded college name
    assert body["plans"][1]["major_name"] == "Marine Biology and Marine Science"
    deltas = body["deltas"]
    assert deltas["best_cost_saved_id"] == ids[1]      # 48000 < 56800
    assert deltas["best_cost_amount"] == 8800
    assert deltas["best_earnings_saved_id"] == ids[0]  # 58900 > 52000
    assert deltas["best_earnings_amount"] == 6900
    assert deltas["debt_spread"] == 8800
    assert "$48,000" in body["summary"]
    # default response carries NO explain block (§4.11 purity, zero LLM)
    assert body["explain"] is None


def test_get_compare_three_saved_ids(client):
    ids = _make_saved_plans([
        ("State University", PLAN_A),
        ("Community College", PLAN_B),
        ("Research University", PLAN_C),
    ])
    r = client.get(f"/api/compare?ids={','.join(ids)}")
    assert r.status_code == 200
    body = r.json()
    assert len(body["plans"]) == 3
    assert body["deltas"]["best_cost_saved_id"] == ids[1]
    assert body["deltas"]["best_cost_amount"] == 24000
    assert body["deltas"]["debt_spread"] == 24000


def test_get_compare_explain_flag_adds_sentences(client, monkeypatch):
    ids = _make_saved_plans([("State University", PLAN_A),
                             ("Community College", PLAN_B)])
    _stub_chat(monkeypatch, [
        '{"sentences": ["State University costs $56,800 over four years.", '
        '"Community College saves $8,800 against it."]}',
    ])
    r = client.get(f"/api/compare?ids={ids[0]},{ids[1]}&explain=true")
    assert r.status_code == 200
    body = r.json()
    assert body["explain"]["llm_used"] is True
    assert body["explain"]["fallback"] is False
    assert len(body["explain"]["sentences"]) == 2


def test_get_compare_explain_flag_llm_down(client, monkeypatch):
    ids = _make_saved_plans([("State University", PLAN_A),
                             ("Community College", PLAN_B)])
    _stub_chat(monkeypatch, [RuntimeError("vLLM unreachable")])
    r = client.get(f"/api/compare?ids={ids[0]},{ids[1]}&explain=true")
    assert r.status_code == 200  # never 5xx when vLLM is down (§5.4)
    body = r.json()
    assert body["explain"]["llm_used"] is False
    assert body["explain"]["fallback"] is True
    assert any("$" in s for s in body["explain"]["sentences"])


@pytest.mark.parametrize("ids_param", ["", None])
def test_get_compare_missing_ids_422(client, ids_param):
    url = "/api/compare" if ids_param is None else f"/api/compare?ids={ids_param}"
    r = client.get(url)
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "need_two_to_three_plans"


def test_get_compare_one_id_422(client):
    ids = _make_saved_plans([("State University", PLAN_A)])
    r = client.get(f"/api/compare?ids={ids[0]}")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "need_two_to_three_plans"


def test_get_compare_four_ids_422(client):
    ids = _make_saved_plans([
        ("State University", PLAN_A), ("Community College", PLAN_B),
        ("Research University", PLAN_C), ("Tech Institute", PLAN_C),
    ])
    r = client.get(f"/api/compare?ids={','.join(ids)}")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "need_two_to_three_plans"


def test_get_compare_unknown_id_404(client):
    ids = _make_saved_plans([("State University", PLAN_A),
                             ("Community College", PLAN_B)])
    r = client.get(f"/api/compare?ids={ids[0]},does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert body["error"]["code"] == "saved_not_found"
    assert "does-not-exist" in body["error"]["message"]


# ---------------------------------------------------------------------------
# Routes: POST /api/compare (ids OR inline plans)
# ---------------------------------------------------------------------------

def test_post_compare_by_ids(client):
    ids = _make_saved_plans([("State University", PLAN_A),
                             ("Community College", PLAN_B)])
    r = client.post("/api/compare", json={"ids": ids})
    assert r.status_code == 200
    body = r.json()
    assert body["deltas"]["best_cost_saved_id"] == ids[1]
    assert body["deltas"]["best_cost_amount"] == 8800


def test_post_compare_inline_planner_shaped_plans(client):
    # Inline objects straight from POST /api/plan (no saved ids yet):
    # positional identity plan-1/plan-2 when saved_id is absent.
    r = client.post("/api/compare", json={"plans": [
        {"college_name": "State University", "major_name": "Marine Biology",
         "four_year_total_cost": 56800, "projected_earnings_6yr": 58900,
         "debt_load": 16800, "payback_ratio": 0.96},
        {"college_name": "Community College", "major_name": "Marine Biology",
         "four_year_total_cost": 48000, "projected_earnings_6yr": 52000,
         "debt_load": 8000, "payback_ratio": 0.92},
    ]})
    assert r.status_code == 200
    body = r.json()
    assert body["deltas"]["best_cost_saved_id"] == "plan-2"
    assert body["deltas"]["best_cost_amount"] == 8800
    assert body["deltas"]["best_earnings_saved_id"] == "plan-1"
    assert body["explain"] is None


def test_post_compare_inline_with_explain_flag(client, monkeypatch):
    _stub_chat(monkeypatch, [
        '{"sentences": ["The cheaper plan costs $48,000 over four years."]}',
    ])
    r = client.post("/api/compare", json={
        "explain": True,
        "plans": [
            {"label": "State University", "four_year_total_cost": 56800},
            {"label": "Community College", "four_year_total_cost": 48000},
        ],
    })
    assert r.status_code == 200
    body = r.json()
    assert body["explain"]["llm_used"] is True
    assert "$48,000" in body["explain"]["sentences"][0]


@pytest.mark.parametrize("payload", [
    {},                                        # neither ids nor plans
    {"plans": [{"label": "Only one"}]},         # 1 inline plan
    {"plans": [PLAN_A, PLAN_B, PLAN_C,
              dict(PLAN_A, saved_id="saved-d")]},  # 4 inline plans
    {"ids": "saved-a,saved-b"},                 # ids not a list
    {"ids": ["ok", 42]},                        # non-string id
])
def test_post_compare_bad_shapes_422(client, payload):
    r = client.post("/api/compare", json=payload)
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] in ("need_two_to_three_plans",
                                     "invalid_plan_request")


def test_post_compare_non_dict_plan_entry_422(client):
    r = client.post("/api/compare", json={"plans": [
        {"label": "State University", "four_year_total_cost": 56800},
        "not a plan object",
    ]})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_plan_request"


def test_post_compare_unknown_id_404(client):
    ids = _make_saved_plans([("State University", PLAN_A)])
    r = client.post("/api/compare", json={"ids": [ids[0], "ghost-id"]})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "saved_not_found"


def test_post_compare_non_object_body_422_envelope(client):
    r = client.post("/api/compare", json=["saved-a", "saved-b"])
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}