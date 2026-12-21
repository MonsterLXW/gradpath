"""pytest for the GradPath data layer (task t01).

Covers: init_db creates all 6 tables (idempotently), WAL mode + foreign keys
enforced on every connection, insert/get/list/update/delete round-trips for
every table, the joined query paths used by the API (§4.3 majors payload,
§4.6 share-slug lookup, §4.8/§4.11 saved-plans join), idempotent cache
upserts, share_slug uniqueness, and the connection context manager's
commit/rollback behavior. Fixture values mirror the examples in
architecture.md §3-§4 (Scorecard-style ids and dollars).
"""

import re
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402

SLUG_RE = re.compile(r"^[A-Za-z0-9_-]{8}$")
ISO_Z_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

# Demo-realistic fixtures (architecture.md §4.3/§4.5 example values).
COLLEGES = [
    dict(college_id=291823, name="Florida Institute of Technology", city="Melbourne",
         state="FL", control="Private nonprofit", level="4-year",
         sticker_price=28604, avg_net_price=14200, grad_rate_pct=82.0, median_debt=19500),
    dict(college_id=446653, name="University of Florida", city="Gainesville",
         state="FL", control="Public", level="4-year",
         sticker_price=28676, avg_net_price=13290, grad_rate_pct=91.0, median_debt=14520),
    dict(college_id=100666, name="Coastal Community College", city="Savannah",
         state="GA", control="Public", level="2-year",
         sticker_price=6204, avg_net_price=4100, grad_rate_pct=44.0, median_debt=9000),
]
MAJORS = [
    dict(cip_code="CIP4108", name="Marine Biology and Marine Science", category="STEM"),
    dict(cip_code="CIP5138", name="Nursing", category="Health"),
    dict(cip_code="CIP5202", name="Business Administration and Management", category="Business"),
    dict(cip_code="CIP1101", name="Computer and Information Sciences", category="STEM"),
    dict(cip_code="CIP1312", name="Liberal Arts and Sciences", category="Humanities"),
]
OUTCOMES = [  # (college_id, cip_code, median_earnings, median_debt, graduates)
    (291823, "CIP4108", 58900, 19500, 88),
    (291823, "CIP1101", 71200, 18100, 140),
    (446653, "CIP4108", 56400, 15800, 210),
    (446653, "CIP5138", 63500, 14200, 305),
    (446653, "CIP5202", 61800, 15100, 420),
    (100666, "CIP5202", 48200, 9000, 95),
]


@pytest.fixture()
def db_file(tmp_path):
    path = db.init_db(tmp_path / "gradpath_test.db")
    assert path.exists()
    return path


@pytest.fixture()
def conn(db_file):
    c = db.get_connection(db_file)
    yield c
    c.close()


def seed_reference_data(conn):
    for college in COLLEGES:
        db.insert_college(conn, **college)
    for major in MAJORS:
        db.insert_major(conn, **major)
    for college_id, cip_code, earnings, debt, grads in OUTCOMES:
        db.insert_major_outcome(
            conn, college_id=college_id, cip_code=cip_code,
            median_earnings=earnings, median_debt=debt, graduates=grads,
        )


# ---------------------------------------------------------------------------
# Schema + connection plumbing
# ---------------------------------------------------------------------------

def test_init_db_creates_all_six_tables(conn):
    tables = {
        r["name"]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    user_tables = {t for t in tables if not t.startswith("sqlite_")}
    assert user_tables == set(db.TABLES)
    assert len(db.TABLES) == 6


def test_init_db_creates_lookup_indexes(conn):
    indexes = {
        r["name"]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        ).fetchall()
    }
    expected = {
        "idx_colleges_name",
        "idx_colleges_state",
        "idx_majors_category",
        "idx_major_outcomes_cip_code",
        "idx_plans_college_id",
        "idx_plans_cip_code",
        "idx_saved_plans_plan_id",
    }
    assert expected <= indexes


def test_init_db_is_idempotent(db_file):
    db.init_db(db_file)  # second apply on an existing db must not raise
    db.init_db(db_file)


def test_wal_mode_and_foreign_keys_active(conn):
    assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_default_db_path_points_at_backend_data_dir():
    assert db.DEFAULT_DB_PATH == db.BACKEND_DIR / "data" / "gradpath.db"


def test_now_iso_format():
    assert ISO_Z_RE.match(db.now_iso())


def test_connection_context_manager_commits_and_rolls_back(tmp_path):
    path = tmp_path / "ctx.db"
    db.init_db(path)
    with pytest.raises(ValueError):
        with db.connection(path) as c:
            db.insert_college(c, college_id=1, name="Committed University", state="FL")
            db.insert_college(c, college_id=2, name="Rolled Back University")
            raise ValueError("boom")
    with db.connection(path) as c:
        # The exception aborted the whole transaction: nothing was committed.
        assert db.get_college(c, 1) is None
        assert db.get_college(c, 2) is None
    with db.connection(path) as c:
        db.insert_college(c, college_id=3, name="Second Transaction U", state="GA")
    c2 = db.get_connection(path)
    try:
        assert db.get_college(c2, 3)["name"] == "Second Transaction U"
    finally:
        c2.close()


# ---------------------------------------------------------------------------
# Per-table CRUD round-trips
# ---------------------------------------------------------------------------

def test_colleges_crud(conn):
    row = db.insert_college(
        conn, college_id=291823, name="Florida Institute of Technology",
        city="Melbourne", state="FL", control="Private nonprofit", level="4-year",
        sticker_price=28604, avg_net_price=14200, grad_rate_pct=82.0, median_debt=19500,
    )
    assert row["id"] == 291823
    assert row["avg_net_price"] == 14200
    assert db.get_college(conn, 291823) == row

    db.insert_college(conn, college_id=446653, name="University of Florida",
                      state="FL", control="Public")
    db.insert_college(conn, college_id=100666, name="Coastal Georgia State",
                      state="GA", control="Public")

    assert len(db.list_colleges(conn)) == 3
    assert [r["name"] for r in db.list_colleges(conn, state="FL")] == [
        "Florida Institute of Technology", "University of Florida",
    ]
    marine = db.list_colleges(conn, q="florida")
    assert {r["id"] for r in marine} == {291823, 446653}

    updated = db.update_college(conn, 100666, name="Coastal Georgia State University",
                                avg_net_price=5200, bogus_field="ignored")
    assert updated["name"] == "Coastal Georgia State University"
    assert updated["avg_net_price"] == 5200
    assert updated["sticker_price"] is None  # untouched column keeps its value

    assert db.delete_college(conn, 100666) is True
    assert db.get_college(conn, 100666) is None
    assert db.delete_college(conn, 100666) is False
    assert db.update_college(conn, 999999, name="Ghost") is None


def test_majors_crud(conn):
    row = db.insert_major(conn, cip_code="CIP4108",
                          name="Marine Biology and Marine Science", category="STEM")
    assert row == {"cip_code": "CIP4108", "name": "Marine Biology and Marine Science",
                   "category": "STEM"}
    assert db.get_major(conn, "CIP4108") == row

    db.insert_major(conn, cip_code="CIP5138", name="Nursing", category="Health")
    db.insert_major(conn, cip_code="CIP5202",
                    name="Business Administration and Management", category="Business")

    assert len(db.list_majors(conn)) == 3
    assert [r["cip_code"] for r in db.list_majors(conn, category="STEM")] == ["CIP4108"]
    assert db.list_majors(conn, category="Trades") == []

    updated = db.update_major(conn, "CIP5138", name="Nursing and Health Sciences")
    assert updated["name"] == "Nursing and Health Sciences"
    assert updated["category"] == "Health"  # None-means-skip semantics

    assert db.delete_major(conn, "CIP5202") is True
    assert db.get_major(conn, "CIP5202") is None


def test_majors_category_check_constraint(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_major(conn, cip_code="CIP9999", name="Underwater Basket Weaving",
                        category="Aquatic Stuff")


def test_major_outcomes_crud(conn):
    seed_reference_data(conn)
    row = db.get_major_outcome(conn, 291823, "CIP4108")
    assert row == {"college_id": 291823, "cip_code": "CIP4108",
                   "median_earnings": 58900, "median_debt": 19500, "graduates": 88}

    assert len(db.list_major_outcomes(conn)) == len(OUTCOMES)
    assert len(db.list_major_outcomes(conn, college_id=446653)) == 3
    assert len(db.list_major_outcomes(conn, cip_code="CIP4108")) == 2

    db.insert_major_outcome(conn, college_id=100666, cip_code="CIP4108",
                            median_earnings=52100, graduates=40)
    updated = db.update_major_outcome(conn, 100666, "CIP4108",
                                      median_earnings=53400, graduates=45,
                                      median_debt=None, bogus="ignored")
    assert updated["median_earnings"] == 53400
    assert updated["graduates"] == 45
    assert updated["median_debt"] is None  # None skipped, original kept

    assert db.delete_major_outcome(conn, 100666, "CIP4108") is True
    assert db.get_major_outcome(conn, 100666, "CIP4108") is None
    assert db.delete_major_outcome(conn, 100666, "CIP4108") is False


def test_list_major_college_rows_join(conn):
    seed_reference_data(conn)

    rows = db.list_major_college_rows(conn, category="STEM")
    assert {(r["cip_code"], r["college_id"]) for r in rows} == {
        ("CIP4108", 291823), ("CIP1101", 291823), ("CIP4108", 446653),
    }
    stem_row = next(r for r in rows if r["college_id"] == 291823 and r["cip_code"] == "CIP4108")
    assert stem_row["major_name"] == "Marine Biology and Marine Science"
    assert stem_row["college_name"] == "Florida Institute of Technology"
    assert stem_row["median_earnings"] == 58900
    assert stem_row["budget_fit"] is None  # no budget given -> unannotated

    rows = db.list_major_college_rows(conn, cip_code="CIP4108", budget_per_year=20000)
    assert len(rows) == 2
    fits = {r["college_id"]: r["budget_fit"] for r in rows}
    # 291823 net $14,200 <= $20k fits; 446653 net $13,290 fits too.
    assert fits == {291823: 1, 446653: 1}

    rows = db.list_major_college_rows(conn, budget_per_year=5000)
    # Annotated, not filtered out: only the $4,100-net community college fits $5k.
    assert len(rows) == 6
    assert {(r["college_id"], r["budget_fit"]) for r in rows} == {
        (291823, 0), (446653, 0), (100666, 1),
    }


def test_scorecard_extracts_upsert_roundtrip(conn):
    first = db.upsert_extract(
        conn, cache_key="colleges:291823",
        payload='{"id": 291823, "name": "Florida Institute of Technology"}',
        fetched_at="2026-12-21T00:00:00Z",
    )
    assert first["source"] == "scorecard"  # column default
    assert first["fetched_at"] == "2026-12-21T00:00:00Z"

    db.upsert_extract(
        conn, cache_key="colleges:291823",
        payload='{"id": 291823, "name": "Florida Tech (refreshed)"}',
        source="scorecard", fetched_at="2026-12-21T06:00:00Z",
    )
    refreshed = db.get_extract(conn, "colleges:291823")
    assert "refreshed" in refreshed["payload"]
    assert refreshed["fetched_at"] == "2026-12-21T06:00:00Z"
    count = conn.execute(
        "SELECT COUNT(*) AS n FROM scorecard_extracts WHERE cache_key = 'colleges:291823'"
    ).fetchone()["n"]
    assert count == 1  # idempotent upsert, not a duplicate row

    db.upsert_extract(conn, cache_key="cip2ay:CIP4108", payload="{}",
                      fetched_at=db.now_iso())
    assert len(db.list_extracts(conn)) == 2
    assert [r["cache_key"] for r in db.list_extracts(conn, key_prefix="cip2ay:")] == [
        "cip2ay:CIP4108"
    ]
    assert db.delete_extract(conn, "cip2ay:CIP4108") is True
    assert db.get_extract(conn, "cip2ay:CIP4108") is None
    assert db.delete_extract(conn, "cip2ay:CIP4108") is False


def test_plans_crud(conn):
    db.insert_college(conn, college_id=291823, name="Florida Institute of Technology",
                      state="FL")
    db.insert_major(conn, cip_code="CIP4108", name="Marine Biology and Marine Science",
                    category="STEM")
    db.insert_major(conn, cip_code="CIP1101",
                    name="Computer and Information Sciences", category="STEM")

    plan = db.insert_plan(
        conn, college_id=291823, cip_code="CIP4108",
        intake_json='{"interests": ["marine biology"], "budget_per_year": 20000}',
        plan_json='{"four_year_total_cost": 56800, "debt_load": 22384}',
        source="gradbuddy_cached", llm_used=True,
    )
    uuid.UUID(plan["id"])  # raises if not a valid uuid4 string
    assert SLUG_RE.match(plan["share_slug"])
    assert ISO_Z_RE.match(plan["created_at"])
    assert plan["llm_used"] == 1
    assert db.get_plan(conn, plan["id"]) == plan
    assert db.get_plan_by_slug(conn, plan["share_slug"]) == plan

    db.insert_plan(conn, college_id=291823, cip_code="CIP1101",
                   intake_json="{}", plan_json="{}", source="deterministic")
    assert len(db.list_plans(conn)) == 2
    assert len(db.list_plans(conn, source="deterministic")) == 1
    assert len(db.list_plans(conn, college_id=291823, cip_code="CIP4108")) == 1

    updated = db.update_plan(conn, plan["id"], plan_json='{"four_year_total_cost": 60000}',
                             share_slug="should-not-change")
    assert updated["plan_json"] == '{"four_year_total_cost": 60000}'
    assert updated["share_slug"] == plan["share_slug"]  # slug is stable identity

    assert db.get_plan_by_slug(conn, "no-such-slug") is None
    assert db.delete_plan(conn, plan["id"]) is True
    assert db.get_plan(conn, plan["id"]) is None
    assert db.delete_plan(conn, plan["id"]) is False


def test_saved_plans_crud(conn):
    db.insert_college(conn, college_id=446653, name="University of Florida", state="FL")
    db.insert_major(conn, cip_code="CIP5202",
                    name="Business Administration and Management", category="Business")
    plan = db.insert_plan(
        conn, college_id=446653, cip_code="CIP5202",
        intake_json='{"interests": ["business"]}',
        plan_json='{"four_year_total_cost": 53160, "debt_load": 8160,'
                  ' "projected_earnings_6yr": 61800}',
        source="gradbuddy_live", llm_used=False,
    )

    saved = db.insert_saved_plan(conn, plan_id=plan["id"], label="State University")
    uuid.UUID(saved["id"])
    assert ISO_Z_RE.match(saved["saved_at"])
    assert db.get_saved_plan(conn, saved["id"]) == saved

    db.insert_saved_plan(conn, plan_id=plan["id"], label="UF Backup")
    rows = db.list_saved_plans(conn)
    assert len(rows) == 2
    joined = next(r for r in rows if r["label"] == "State University")
    assert joined["college_name"] == "University of Florida"
    assert joined["major_name"] == "Business Administration and Management"
    assert joined["share_slug"] == plan["share_slug"]
    assert joined["plan_json"] == plan["plan_json"]  # service layer parses the figures
    assert joined["saved_id"] == saved["id"]

    updated = db.update_saved_plan(conn, saved["id"], label="Best Option")
    assert updated["label"] == "Best Option"
    assert db.update_saved_plan(conn, "no-such-id", label="Ghost") is None

    assert db.delete_saved_plan(conn, saved["id"]) is True
    assert db.get_saved_plan(conn, saved["id"]) is None
    assert db.delete_saved_plan(conn, saved["id"]) is False


# ---------------------------------------------------------------------------
# Constraints + uniqueness
# ---------------------------------------------------------------------------

def test_foreign_keys_enforced(conn):
    db.insert_college(conn, college_id=291823, name="Florida Institute of Technology")
    db.insert_major(conn, cip_code="CIP4108", name="Marine Biology and Marine Science",
                    category="STEM")

    # major_outcomes -> colleges / majors
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_major_outcome(conn, college_id=999999, cip_code="CIP4108")
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_major_outcome(conn, college_id=291823, cip_code="CIP0000")

    # plans -> colleges
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_plan(conn, college_id=999999, intake_json="{}", plan_json="{}",
                       source="deterministic")
    # plans -> majors (nullable cip_code is allowed; a bad one is not)
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_plan(conn, college_id=291823, cip_code="CIP0000",
                       intake_json="{}", plan_json="{}", source="deterministic")

    # plans -> colleges for saved_plans chain, then saved_plans -> plans
    plan = db.insert_plan(conn, college_id=291823, cip_code="CIP4108",
                          intake_json="{}", plan_json="{}", source="deterministic")
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_saved_plan(conn, plan_id="no-such-plan-id", label="Orphan")
    # deleting a referenced college must fail while dependents exist
    with pytest.raises(sqlite3.IntegrityError):
        db.delete_college(conn, 291823)
    # ...and succeed once dependents are removed
    db.delete_plan(conn, plan["id"])
    db.delete_major(conn, "CIP4108")
    assert db.delete_college(conn, 291823) is True


def test_share_slug_uniqueness(conn):
    db.insert_college(conn, college_id=291823, name="Florida Institute of Technology")
    db.insert_plan(conn, college_id=291823, intake_json="{}", plan_json="{}",
                   source="deterministic", share_slug="x7Kp2mQa")
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_plan(conn, college_id=291823, intake_json="{}", plan_json="{}",
                       source="deterministic", share_slug="x7Kp2mQa")
    # a distinct slug inserts fine
    db.insert_plan(conn, college_id=291823, intake_json="{}", plan_json="{}",
                   source="deterministic", share_slug="Qm2x7Kp9")
    assert db.get_plan_by_slug(conn, "x7Kp2mQa")["college_id"] == 291823


def test_generated_share_slugs_are_unique_and_url_safe():
    slugs = [db.generate_share_slug() for _ in range(200)]
    assert len(set(slugs)) == 200
    assert all(SLUG_RE.match(s) for s in slugs)


def test_plans_source_check_constraint(conn):
    db.insert_college(conn, college_id=291823, name="Florida Institute of Technology")
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_plan(conn, college_id=291823, intake_json="{}", plan_json="{}",
                       source="vibes")