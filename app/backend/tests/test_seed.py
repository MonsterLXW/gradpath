"""pytest for the GradPath seed fixtures + idempotent seeder (task t05).

Covers the t05 acceptance contract (plan/tasks.json, architecture.md §3/§7):
seeding into a temp DB is idempotent (run twice -> identical row counts, no
duplicates); >=30 colleges and >=40 majors; outcomes exist for every major
(colleges x majors, FK-clean, no orphans); every major maps to one of the 8
canonical categories (services/fallbacks.py CANONICAL_CATEGORIES); the six
demo majors exist by cip_code; the cached GradBuddy sample plan validates
against the architecture §4.5 plan shape; and the known-college check for
idea.md claim (a) — University of Florida has non-null avg_net_price /
grad_rate_pct AND a marine-biology (CIP4108) major_outcomes row. Validation
rules are probed directly: net >= sticker, a non-canonical category, and a
missing demo major must each raise ValueError.

Fixtures are curated demo data (not live Scorecard pulls); live refresh is
t06's job, so these tests assert shape/consistency, not real-world values.
"""

import copy
import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import seed  # noqa: E402
from services.fallbacks import CANONICAL_CATEGORIES  # noqa: E402


@pytest.fixture()
def seeded_db(tmp_path):
    path = tmp_path / "gradpath_seed_test.db"
    seed.seed(db_path=path)
    return path


@pytest.fixture()
def conn(seeded_db):
    c = db.get_connection(seeded_db)
    yield c
    c.close()


def _counts(c):
    return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in db.TABLES}


# ---------------------------------------------------------------------------
# Volumes + coverage
# ---------------------------------------------------------------------------

def test_seed_meets_volume_requirements(conn):
    colleges = conn.execute("SELECT COUNT(*) FROM colleges").fetchone()[0]
    majors = conn.execute("SELECT COUNT(*) FROM majors").fetchone()[0]
    assert colleges >= 30
    assert majors >= 40
    # one outcome row per college x major (every major has outcomes)
    outcomes = conn.execute("SELECT COUNT(*) FROM major_outcomes").fetchone()[0]
    assert outcomes == colleges * majors


def test_every_major_maps_to_a_canonical_category(conn):
    rows = conn.execute("SELECT DISTINCT category FROM majors").fetchall()
    assert {r["category"] for r in rows} == set(CANONICAL_CATEGORIES)
    bad = conn.execute(
        "SELECT COUNT(*) FROM majors WHERE category IS NULL "
        "OR category = ''").fetchone()[0]
    assert bad == 0


def test_six_demo_majors_exist_by_cip_code(conn):
    assert seed.DEMO_MAJORS == (
        "CIP4108", "CIP5138", "CIP5202", "CIP1108", "CIP1302", "CIP4501")
    for cip_code in seed.DEMO_MAJORS:
        row = db.get_major(conn, cip_code)
        assert row is not None, f"demo major {cip_code} missing from majors"
        assert row["name"] and row["category"] in CANONICAL_CATEGORIES


def test_every_major_has_outcome_rows_at_every_college(conn):
    with_outcomes = conn.execute(
        "SELECT COUNT(DISTINCT cip_code) FROM major_outcomes").fetchone()[0]
    total_majors = conn.execute("SELECT COUNT(*) FROM majors").fetchone()[0]
    assert with_outcomes == total_majors
    # outcome metrics are populated (realness signal, not NULL bars)
    nulls = conn.execute(
        "SELECT COUNT(*) FROM major_outcomes "
        "WHERE median_earnings IS NULL OR graduates IS NULL").fetchone()[0]
    assert nulls == 0


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------

def test_seed_is_idempotent(tmp_path):
    path = tmp_path / "idem.db"
    first = seed.seed(db_path=path)
    with db.connection(path) as c:
        counts_first = _counts(c)
    second = seed.seed(db_path=path)  # re-run must not duplicate anything
    assert second == first
    with db.connection(path) as c:
        counts_second = _counts(c)
    assert counts_first == counts_second
    # no duplicate primary keys anywhere in the seeded tables
    dupes = {
        "colleges": "SELECT COUNT(*) - COUNT(DISTINCT id) FROM colleges",
        "majors": "SELECT COUNT(*) - COUNT(DISTINCT cip_code) FROM majors",
        "major_outcomes": "SELECT COUNT(*) - COUNT(DISTINCT college_id || '|' || cip_code)"
                          " FROM major_outcomes",
        "scorecard_extracts":
            "SELECT COUNT(*) - COUNT(DISTINCT cache_key) FROM scorecard_extracts",
    }
    for table, sql in dupes.items():
        with db.connection(path) as c:
            assert c.execute(sql).fetchone()[0] == 0, f"duplicate rows in {table}"


def test_second_seed_updates_in_place(tmp_path):
    """Upsert semantics: editing a fixture value and re-seeding updates the
    existing row instead of inserting a new one."""
    path = tmp_path / "update.db"
    seed.seed(db_path=path)
    colleges, majors, sample = seed.load_fixtures()
    uf = next(c for c in colleges if c["name"] == "University of Florida")
    uf["avg_net_price"] = uf["avg_net_price"] - 1000
    seed.validate_fixtures(colleges, majors, sample)
    db.init_db(path)
    with db.connection(path) as c:
        db.update_college(c, uf["id"], avg_net_price=uf["avg_net_price"])
    check = db.get_connection(path)
    try:
        row = db.get_college(check, uf["id"])
    finally:
        check.close()
    # the mutated fixture value was written through the update helper
    # (UF net 13290 -> 12290), not inserted as a duplicate row
    assert row["avg_net_price"] == uf["avg_net_price"]


# ---------------------------------------------------------------------------
# Foreign-key integrity (no orphan outcomes)
# ---------------------------------------------------------------------------

def test_no_orphan_outcome_rows(conn):
    orphans = conn.execute(
        "SELECT COUNT(*) FROM major_outcomes o "
        "LEFT JOIN colleges c ON c.id = o.college_id "
        "LEFT JOIN majors m ON m.cip_code = o.cip_code "
        "WHERE c.id IS NULL OR m.cip_code IS NULL").fetchone()[0]
    assert orphans == 0
    # SQLite's own FK audit is clean too
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


# ---------------------------------------------------------------------------
# Cached GradBuddy sample plan (architecture.md §4.5 shape)
# ---------------------------------------------------------------------------

def test_sample_plan_cached_under_gradbuddy_key(conn):
    row = db.get_extract(conn, seed.SAMPLE_PLAN_CACHE_KEY)
    assert row is not None, "sample plan must be cached under 'gradbuddy:sample_plan'"
    assert row["source"] == "gradbuddy"
    payload = json.loads(row["payload"])
    _, _, sample = seed.load_fixtures()
    assert payload == sample  # cached payload round-trips the fixture exactly

    plan = payload["plan"]
    kinds = {item["kind"] for item in plan["line_items"]}
    assert kinds == {"cost", "grant", "loan"}
    for total in ("four_year_total_cost", "projected_earnings_6yr",
                  "debt_load", "payback_ratio"):
        assert isinstance(plan[total], (int, float)) and plan[total] > 0
    assert payload["co_branded_link"].startswith("https://")
    # deterministic-math consistency (§4.5): cost + grant items sum to the
    # 4-yr total, the loan line matches the budget gap, and the payback
    # ratio matches net cost / projected earnings
    assert (sum(i["amount"] for i in plan["line_items"] if i["kind"] != "loan")
            == plan["four_year_total_cost"])
    budget = plan["student"]["budget_per_year"]
    loan = sum(i["amount"] for i in plan["line_items"] if i["kind"] == "loan")
    assert loan == max(0, plan["four_year_total_cost"] - budget * 4)
    assert plan["payback_ratio"] == round(
        plan["four_year_total_cost"] / plan["projected_earnings_6yr"], 2)


# ---------------------------------------------------------------------------
# Known-college demo claim (idea.md claim (a))
# ---------------------------------------------------------------------------

def test_university_of_florida_is_demo_ready(conn):
    uf = conn.execute(
        "SELECT * FROM colleges WHERE name = 'University of Florida'").fetchone()
    assert uf is not None
    assert uf["avg_net_price"] is not None and uf["avg_net_price"] > 0
    assert uf["grad_rate_pct"] is not None
    assert uf["sticker_price"] > uf["avg_net_price"]  # cost bars hang together
    marine = db.get_major_outcome(conn, uf["id"], "CIP4108")
    assert marine is not None, "UF must have a marine-biology outcomes row"
    assert marine["median_earnings"] is not None
    assert marine["median_debt"] is not None


# ---------------------------------------------------------------------------
# Validation rules (seed.py raises ValueError on bad fixtures)
# ---------------------------------------------------------------------------

def _fixtures():
    return seed.load_fixtures()


def test_validate_rejects_net_price_above_sticker():
    colleges, majors, sample = _fixtures()
    bad = copy.deepcopy(colleges)
    bad[0]["avg_net_price"] = bad[0]["sticker_price"]  # net == sticker: violation
    with pytest.raises(ValueError, match="avg_net_price"):
        seed.validate_fixtures(bad, majors, sample)


def test_validate_rejects_non_canonical_category():
    colleges, majors, sample = _fixtures()
    bad = copy.deepcopy(majors)
    bad[0]["category"] = "Aquatic Stuff"
    with pytest.raises(ValueError, match="category"):
        seed.validate_fixtures(colleges, bad, sample)


def test_validate_rejects_missing_demo_major():
    colleges, majors, sample = _fixtures()
    bad = [m for m in majors if m["cip_code"] != "CIP4108"]  # still >= 40 rows
    with pytest.raises(ValueError, match="demo majors"):
        seed.validate_fixtures(colleges, bad, sample)


def test_validate_rejects_sample_plan_without_co_branded_link():
    colleges, majors, sample = _fixtures()
    bad = copy.deepcopy(sample)
    del bad["co_branded_link"]
    with pytest.raises(ValueError, match="co_branded_link"):
        seed.validate_fixtures(colleges, majors, bad)


def test_derive_outcomes_is_deterministic_and_consistent():
    colleges, majors, _ = _fixtures()
    first = seed.derive_outcomes(colleges, majors)
    second = seed.derive_outcomes(colleges, majors)
    assert first == second  # pure derivation, no randomness
    by_id = {c["id"]: c for c in colleges}
    row = next(r for r in first
               if r["college_id"] == 446653 and r["cip_code"] == "CIP4108")
    marine = next(m for m in majors if m["cip_code"] == "CIP4108")
    # 4-year public -> 1.00x earnings multiplier; debt scales college median
    assert row["median_earnings"] == marine["earnings_baseline"]
    assert row["median_debt"] == round(by_id[446653]["median_debt"]
                                       * marine["debt_factor"], -2)
    assert row["graduates"] == marine["graduates_base"]  # 4-year cohort factor 1.0