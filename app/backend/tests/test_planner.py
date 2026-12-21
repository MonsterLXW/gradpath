"""pytest for the deterministic financed-plan engine (task t07).

No network, no LLM: services/planner.py is pure math, so every test calls
``build_plan`` directly on fixture rows from the seeded temp DB (t05).
Covers the t07 acceptance contract:
- the demo pair (University of Florida 446653 + Marine Biology CIP4108 at a
  $10,000/yr budget) reproduces the seed_data/sample_plan.json fixture
  figures EXACTLY (gross 114704 / grant -61544 / net 53160 / loans 13160 /
  payback 0.9) — the fixture is ground truth for the UI;
- §4.5 line items are sum-consistent with the deterministic totals;
- the t07 spec figures (sticker 28604 / net 14200): budget 20000 ->
  four_year_total_cost 56800 + grant_4yr 57616 + debt_load 0; budget 10000
  -> debt_load 16800;
- edge cases: null/zero budget, missing major row, missing college
  economics, zero-earnings outcome rows, unknown category, None intake;
- GradBuddy merge: partner line items + co_branded_link flow through while
  the deterministic totals stay the source of truth;
- determinism: two calls -> identical computed dicts (stable key order for
  JSON), only plan_id/share_slug/created_at vary;
- plan shape validates against architecture §4.5 keys;
- persist_plan round-trip: the stored row is readable via db.get_plan /
  db.get_plan_by_slug.
"""

import json
import re
import sys
import uuid
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import seed  # noqa: E402
from services.planner import (  # noqa: E402
    DEFAULT_PROJECTED_EARNINGS_6yr,
    build_plan,
    persist_plan,
)

# The demo-pair intake from the t05 fixture (UF + Marine Biology @ $10k/yr).
INTAKE = {"interests": ["marine biology"], "budget_per_year": 10000,
          "preferences": ["low cost"]}

# §4.5 demo-pair figures (seed_data/sample_plan.json — ground truth).
FIXTURE_GROSS = 114704        # 28676 * 4
FIXTURE_GRANT = -61544        # -(28676 - 13290) * 4
FIXTURE_NET = 53160           # 13290 * 4
FIXTURE_LOANS = 13160         # 53160 - 10000*4
FIXTURE_EARNINGS = 58900
FIXTURE_PAYBACK = 0.9         # round(53160/58900, 2)

# Fields that legitimately vary per generation (uniqueness, not math).
VOLATILE = ("plan_id", "share_slug", "created_at", "plan_json")

REQUIRED_KEYS = {
    "plan_id", "share_slug", "college_id", "college_name", "cip_code",
    "major_name", "student", "budget_per_year", "gross_4yr", "grant_4yr",
    "net_4yr", "line_items", "four_year_total_cost", "debt_load",
    "projected_earnings_6yr", "payback_ratio", "provenance", "source",
    "co_branded_link", "llm_used", "intake_json", "plan_json", "created_at",
}


@pytest.fixture()
def seeded_db(tmp_path):
    """A temp DB seeded by t05's seeder (colleges/majors/outcomes)."""
    path = tmp_path / "gradpath_t07_planner.db"
    seed.seed(db_path=path)
    return path


@pytest.fixture()
def conn(seeded_db):
    c = db.get_connection(seeded_db)
    yield c
    c.close()


@pytest.fixture()
def demo_pair(conn):
    """UF (446653: 28676 sticker / 13290 net) + Marine Biology (CIP4108)
    + the seeded outcome row (median_earnings 58900)."""
    college = db.get_college(conn, 446653)
    major = db.get_major(conn, "CIP4108")
    outcome = db.get_major_outcome(conn, 446653, "CIP4108")
    assert college is not None and major is not None and outcome is not None
    return college, major, outcome


def _core(plan):
    """The computed part of a plan (volatile per-generation fields out)."""
    return {k: v for k, v in plan.items() if k not in VOLATILE}


# ---------------------------------------------------------------------------
# Demo pair reproduces the fixture EXACTLY (the fixture wins for the UI)
# ---------------------------------------------------------------------------

def test_demo_pair_reproduces_sample_plan_fixture(demo_pair):
    college, major, outcome = demo_pair
    fixture = json.loads(
        (BACKEND_DIR / "seed_data" / "sample_plan.json").read_text(
            encoding="utf-8"))["plan"]

    plan = build_plan(college, major, INTAKE, outcomes=[outcome])

    # the exact fixture figures, reproduced by the deterministic engine
    assert plan["gross_4yr"] == FIXTURE_GROSS == 114704
    assert plan["grant_4yr"] == 61544
    assert plan["net_4yr"] == FIXTURE_NET == 53160
    assert plan["line_items"] == fixture["line_items"]
    assert plan["four_year_total_cost"] == fixture["four_year_total_cost"]
    assert plan["debt_load"] == fixture["debt_load"] == FIXTURE_LOANS
    assert plan["projected_earnings_6yr"] == (
        fixture["projected_earnings_6yr"]) == FIXTURE_EARNINGS
    assert plan["payback_ratio"] == fixture["payback_ratio"] == FIXTURE_PAYBACK
    # student block echoes the demo pair (fixture shape)
    assert plan["student"]["intended_major"] == (
        fixture["student"]["intended_major"])
    assert plan["student"]["cip_code"] == fixture["student"]["cip_code"]
    assert plan["student"]["college_id"] == fixture["student"]["college_id"]
    assert plan["student"]["college_name"] == fixture["student"]["college_name"]
    assert plan["student"]["budget_per_year"] == (
        fixture["student"]["budget_per_year"])
    # earnings came from the major's own outcome row
    assert plan["provenance"]["earnings_source"] == "major_outcomes"


def test_line_items_sum_consistent_with_totals(demo_pair):
    """§4.5 consistency: cost + grant == four_year_total_cost; loan == debt."""
    college, major, outcome = demo_pair
    plan = build_plan(college, major, INTAKE, outcomes=[outcome])

    cost = next(i for i in plan["line_items"] if i["kind"] == "cost")
    grant = next(i for i in plan["line_items"] if i["kind"] == "grant")
    loan = next(i for i in plan["line_items"] if i["kind"] == "loan")
    assert cost["amount"] + grant["amount"] == plan["four_year_total_cost"]
    assert loan["amount"] == plan["debt_load"]
    assert grant["amount"] < 0  # grant aid renders negative (§4.5)


def test_t07_spec_figures_sticker_28604_net_14200():
    """The t07 spec's own example college: budget 20000 -> debt 0; budget
    10000 -> debt 16800 (56800 - 40000)."""
    college = {"id": 1, "name": "Spec U", "sticker_price": 28604,
               "avg_net_price": 14200}
    major = {"cip_code": "CIP4108",
             "name": "Marine Biology and Marine Science",
             "category": "STEM"}

    rich = build_plan(college, major, {"budget_per_year": 20000})
    assert rich["gross_4yr"] == 114416
    assert rich["grant_4yr"] == 57616
    assert rich["four_year_total_cost"] == 56800
    assert rich["debt_load"] == 0  # 56800 <= 80000
    assert rich["line_items"][1]["amount"] == -57616

    lean = build_plan(college, major, {"budget_per_year": 10000})
    assert lean["debt_load"] == 16800  # 56800 - 40000
    assert lean["four_year_total_cost"] == 56800


# ---------------------------------------------------------------------------
# Edge cases: budget, major, economics, earnings, category, intake
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("budget", [None, 0])
def test_null_or_zero_budget_charges_full_net_as_debt(demo_pair, budget):
    college, major, outcome = demo_pair
    intake = dict(INTAKE, budget_per_year=budget)

    plan = build_plan(college, major, intake, outcomes=[outcome])

    assert plan["four_year_total_cost"] == FIXTURE_NET
    assert plan["debt_load"] == FIXTURE_NET  # net_4yr - 0*4
    assert plan["line_items"][2]["amount"] == FIXTURE_NET
    assert plan["provenance"]["budget_known"] is False
    assert plan["payback_ratio"] == FIXTURE_PAYBACK  # zero-guard unaffected


def test_missing_major_row_degrades_gracefully(demo_pair):
    """No major row: the plan still generates from what is known, with the
    degradation flagged in provenance (earnings fall to the seeded default)."""
    college, _, _ = demo_pair

    plan = build_plan(college, None, INTAKE)

    assert plan["cip_code"] is None
    assert plan["major_name"] is None
    assert plan["student"]["intended_major"] is None
    assert plan["student"]["cip_code"] is None
    # economics still compute the §4.5 totals
    assert plan["gross_4yr"] == FIXTURE_GROSS
    assert plan["grant_4yr"] == 61544
    assert plan["four_year_total_cost"] == FIXTURE_NET
    assert plan["debt_load"] == FIXTURE_LOANS
    # no outcome data anywhere -> seeded-default earnings tier
    assert plan["projected_earnings_6yr"] == DEFAULT_PROJECTED_EARNINGS_6yr
    assert plan["provenance"]["earnings_source"] == "seeded_default"
    assert plan["provenance"]["major_matched"] is False
    assert plan["payback_ratio"] == round(
        FIXTURE_NET / DEFAULT_PROJECTED_EARNINGS_6yr, 2)


def test_outcome_row_matched_by_cip_code(demo_pair):
    """A plain majors row (no embedded earnings) + the outcome row: tier 1
    matches by cip_code, payback 0.9 exactly."""
    college, major, outcome = demo_pair
    assert "median_earnings" not in major  # db.get_major shape

    plan = build_plan(college, major, INTAKE, outcomes=[outcome])

    assert plan["projected_earnings_6yr"] == FIXTURE_EARNINGS
    assert plan["provenance"]["earnings_source"] == "major_outcomes"
    assert plan["payback_ratio"] == FIXTURE_PAYBACK


def test_college_estimate_uses_cheapest_fit_major(demo_pair):
    """No outcome row for the major: tier 2 estimates from the college's
    cheapest-fit major (lowest avg_net_price)."""
    college, major, _ = demo_pair
    outcomes = [
        {"college_id": 446653, "cip_code": "CIP7777", "avg_net_price": 9000,
         "median_earnings": 61000},
        {"college_id": 446653, "cip_code": "CIP8888", "avg_net_price": 15000,
         "median_earnings": 45000},
    ]

    plan = build_plan(college, major, INTAKE, outcomes=outcomes)

    assert plan["projected_earnings_6yr"] == 61000  # cheapest-fit row wins
    assert plan["provenance"]["earnings_source"] == "college_estimate"
    assert plan["payback_ratio"] == round(FIXTURE_NET / 61000, 2)


def test_college_estimate_without_cost_data_uses_median(demo_pair):
    """Rows without avg_net_price: the estimate is the median of earnings."""
    college, major, _ = demo_pair
    outcomes = [
        {"college_id": 446653, "cip_code": "CIP7777",
         "median_earnings": 60000},
        {"college_id": 446653, "cip_code": "CIP8888",
         "median_earnings": 40000},
    ]

    plan = build_plan(college, major, INTAKE, outcomes=outcomes)

    assert plan["projected_earnings_6yr"] == 50000  # median of the two
    assert plan["provenance"]["earnings_source"] == "college_estimate"


@pytest.mark.parametrize("earnings", [0, None])
def test_zero_earnings_outcome_is_zero_guarded(demo_pair, earnings):
    """A zero/None median_earnings never reaches the division: the chain
    falls through to the seeded default and payback still computes."""
    college, major, _ = demo_pair
    outcomes = [{"college_id": 446653, "cip_code": "CIP4108",
                 "median_earnings": earnings}]

    plan = build_plan(college, major, INTAKE, outcomes=outcomes)

    assert plan["projected_earnings_6yr"] == DEFAULT_PROJECTED_EARNINGS_6yr
    assert plan["provenance"]["earnings_source"] == "seeded_default"
    assert plan["payback_ratio"] == round(
        FIXTURE_NET / DEFAULT_PROJECTED_EARNINGS_6yr, 2)


@pytest.mark.parametrize("category", [None, "Interdisciplinary"])
def test_unknown_category_does_not_change_math(demo_pair, category):
    """Grant aid is uniform across categories (the architecture specifies no
    category-based grant assumptions): an unknown category changes nothing."""
    college, _, outcome = demo_pair
    major = {"cip_code": "CIP4108",
             "name": "Marine Biology and Marine Science",
             "category": category}

    plan = build_plan(college, major, INTAKE, outcomes=[outcome])

    assert plan["gross_4yr"] == FIXTURE_GROSS
    assert plan["grant_4yr"] == 61544
    assert plan["four_year_total_cost"] == FIXTURE_NET
    assert plan["debt_load"] == FIXTURE_LOANS
    assert plan["provenance"]["major_matched"] is True


def test_missing_college_economics_degrades_and_gradbuddy_fills(demo_pair):
    """No sticker/net on the college row: totals are unknown (None) with
    provenance flagged; a GradBuddy result's numeric totals fill the gap."""
    _, major, _ = demo_pair
    minimal = {"id": 999, "name": "Minimal College"}
    outcomes = [{"college_id": 999, "cip_code": "CIP4108",
                 "median_earnings": FIXTURE_EARNINGS}]

    bare = build_plan(minimal, major, INTAKE, outcomes=outcomes)
    assert bare["gross_4yr"] is None
    assert bare["grant_4yr"] is None
    assert bare["net_4yr"] is None
    assert bare["four_year_total_cost"] is None
    assert bare["debt_load"] is None
    assert bare["payback_ratio"] is None
    assert bare["provenance"]["economics_known"] is False
    # earnings still resolve from the outcome row
    assert bare["projected_earnings_6yr"] == FIXTURE_EARNINGS
    assert all(item["label"] for item in bare["line_items"])

    filled = build_plan(
        minimal, major, INTAKE, outcomes=outcomes,
        gradbuddy_result={"plan": {"four_year_total_cost": 48000,
                                   "debt_load": 12000},
                          "source": "gradbuddy_cached"})
    assert filled["four_year_total_cost"] == 48000
    assert filled["net_4yr"] == 48000  # tracks four_year_total_cost
    assert filled["debt_load"] == 12000
    assert filled["payback_ratio"] == round(48000 / FIXTURE_EARNINGS, 2)


def test_none_intake_is_tolerated(demo_pair):
    college, major, outcome = demo_pair

    plan = build_plan(college, major, None, outcomes=[outcome])

    assert json.loads(plan["intake_json"]) == {
        "interests": [], "budget_per_year": None, "preferences": []}
    assert plan["debt_load"] == FIXTURE_NET  # no budget -> full net as debt
    assert plan["provenance"]["budget_known"] is False


# ---------------------------------------------------------------------------
# GradBuddy merge (partner display data; deterministic totals win)
# ---------------------------------------------------------------------------

def test_gradbuddy_live_merge_keeps_deterministic_totals(demo_pair):
    college, major, _ = demo_pair
    result = {
        "plan": {
            "line_items": [
                {"label": "GradBuddy Cost Plan (4 yr)", "amount": 60000,
                 "kind": "cost"},
                {"label": "GradBuddy Grant Package (4 yr)", "amount": -20000,
                 "kind": "grant"},
                {"label": "GradBuddy Loan Option", "amount": 8000,
                 "kind": "loan"},
            ],
            "four_year_total_cost": 999999,   # partner figures are NOT truth
            "debt_load": 888888,
            "payback_ratio": 5.5,
            "projected_earnings_6yr": 70000,  # earnings baseline tier 3
        },
        "co_branded_link": "https://www.gradbuddy.io/gradpath/demo/live-x",
        "source": "gradbuddy_live",
    }

    plan = build_plan(college, major, INTAKE, gradbuddy_result=result)

    # partner line items + link merge into the response...
    assert plan["line_items"] == result["plan"]["line_items"]
    assert plan["co_branded_link"] == result["co_branded_link"]
    assert plan["source"] == "gradbuddy_live"
    # ...while the deterministic totals stay the source of truth
    assert plan["four_year_total_cost"] == FIXTURE_NET
    assert plan["debt_load"] == FIXTURE_LOANS
    assert plan["payback_ratio"] == round(FIXTURE_NET / 70000, 2)
    assert plan["projected_earnings_6yr"] == 70000
    assert plan["provenance"]["earnings_source"] == "gradbuddy_plan"


def test_gradbuddy_cached_without_line_items_falls_back_to_deterministic(
        demo_pair):
    """A GradBuddy result whose plan lacks usable line items still gets the
    three deterministic items; the link passes through."""
    college, major, _ = demo_pair
    result = {
        "plan": {"projected_earnings_6yr": 61000},
        "co_branded_link": "https://www.gradbuddy.io/gradpath/demo/cached-x",
        "source": "gradbuddy_cached",
    }

    plan = build_plan(college, major, INTAKE, gradbuddy_result=result)

    assert plan["line_items"] == [
        {"label": "Tuition & fees (4 yr)", "amount": FIXTURE_GROSS,
         "kind": "cost"},
        {"label": "Average grant aid (4 yr)", "amount": -61544,
         "kind": "grant"},
        {"label": "Loans needed vs budget", "amount": FIXTURE_LOANS,
         "kind": "loan"},
    ]
    assert plan["co_branded_link"] == result["co_branded_link"]
    assert plan["source"] == "gradbuddy_cached"
    assert plan["projected_earnings_6yr"] == 61000
    assert plan["provenance"]["earnings_source"] == "gradbuddy_plan"


def test_junk_gradbuddy_source_falls_back_to_deterministic(demo_pair):
    college, major, _ = demo_pair

    plan = build_plan(college, major, INTAKE,
                      gradbuddy_result={"source": "whatever",
                                        "co_branded_link": "  "})

    assert plan["source"] == "deterministic"  # schema CHECK-compatible
    assert plan["co_branded_link"] is None    # blank link is not a link


# ---------------------------------------------------------------------------
# Shape, determinism, persistence
# ---------------------------------------------------------------------------

def test_plan_shape_validates_against_architecture_45(demo_pair):
    college, major, outcome = demo_pair

    plan = build_plan(college, major, INTAKE, outcomes=[outcome])

    assert set(plan) == REQUIRED_KEYS
    # §4.5 plan-object keys the API response mirrors
    assert {"plan_id", "share_slug", "college_id", "college_name",
            "cip_code", "major_name", "source", "line_items",
            "four_year_total_cost", "projected_earnings_6yr", "debt_load",
            "payback_ratio", "llm_used"} <= set(plan)
    assert re.fullmatch(r"[0-9a-f-]{36}", plan["plan_id"])
    uuid.UUID(plan["plan_id"])  # parses as uuid4
    assert re.fullmatch(r"[A-Za-z0-9_-]{8}", plan["share_slug"])
    kinds = {item["kind"] for item in plan["line_items"]}
    assert kinds == {"cost", "grant", "loan"}
    assert all({"label", "amount", "kind"} <= set(item)
               for item in plan["line_items"])
    assert plan["source"] == "deterministic"  # no gradbuddy result passed
    assert plan["llm_used"] == 0 and isinstance(plan["llm_used"], int)
    assert isinstance(plan["created_at"], str) and plan["created_at"]
    # serialized row payloads parse and carry the same figures
    intake_echo = json.loads(plan["intake_json"])
    assert intake_echo["interests"] == ["marine biology"]
    assert intake_echo["budget_per_year"] == 10000
    plan_obj = json.loads(plan["plan_json"])
    assert set(plan_obj) == REQUIRED_KEYS - {"intake_json", "plan_json"}
    assert plan_obj["four_year_total_cost"] == FIXTURE_NET


def test_determinism_same_inputs_identical_computed_plan(demo_pair):
    college, major, outcome = demo_pair

    a = build_plan(college, major, INTAKE, outcomes=[outcome])
    b = build_plan(college, major, INTAKE, outcomes=[outcome])

    assert _core(a) == _core(b)
    # stable dict key order -> byte-identical JSON for the computed fields
    assert json.dumps(_core(a), ensure_ascii=False) == (
        json.dumps(_core(b), ensure_ascii=False))
    assert list(a.keys()) == list(b.keys())
    # volatile per-generation fields are well-formed and unique
    assert a["plan_id"] != b["plan_id"]
    assert a["share_slug"] != b["share_slug"]
    assert json.loads(a["plan_json"])["four_year_total_cost"] == (
        json.loads(b["plan_json"])["four_year_total_cost"])


def test_persist_plan_roundtrip(seeded_db, demo_pair):
    college, major, outcome = demo_pair
    plan = build_plan(college, major, INTAKE, outcomes=[outcome])

    with db.connection(seeded_db) as conn:
        row = persist_plan(conn, plan)
        assert row["id"] == plan["plan_id"]
        assert row["share_slug"] == plan["share_slug"]
        assert row["college_id"] == 446653
        assert row["cip_code"] == "CIP4108"
        assert row["source"] == "deterministic"
        assert row["llm_used"] == 0
        assert json.loads(row["plan_json"])["four_year_total_cost"] == (
            FIXTURE_NET)
        assert json.loads(row["plan_json"])["debt_load"] == FIXTURE_LOANS
        assert json.loads(row["intake_json"])["budget_per_year"] == 10000
        # readable back by id and by share slug (t09's share path)
        assert db.get_plan(conn, plan["plan_id"])["id"] == plan["plan_id"]
        by_slug = db.get_plan_by_slug(conn, plan["share_slug"])
        assert by_slug["id"] == plan["plan_id"]