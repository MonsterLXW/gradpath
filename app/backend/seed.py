"""GradPath seed script — task t05 (plan/tasks.json), architecture.md §3/§7.

Loads the curated JSON fixtures from ``seed_data/`` and populates the SQLite
data layer **idempotently** (safe to run twice — every row is upserted via the
existing ``db.py`` helpers, so re-running updates in place and never
duplicates):

* ``colleges``      <- ``seed_data/colleges.json``  (>=30 rows)
* ``majors``        <- ``seed_data/majors.json``    (>=40 rows, 8 categories)
* ``major_outcomes``  derived per college x major from the fixture's curated
  outcome inputs (``earnings_baseline``/``debt_factor``/``graduates_base``) and
  the college's level/control — deterministic, internally consistent numbers
  (e.g. a private nonprofit earns an 1.08x baseline multiplier, a community
  college 0.86x; outcome debt scales the college's own ``median_debt``).
* ``scorecard_extracts`` <- ``seed_data/sample_plan.json`` cached under
  ``cache_key 'gradbuddy:sample_plan'`` (the offline GradBuddy fallback,
  idea.md §6 risk 1; db.upsert_extract is already idempotent).

The fixtures are curated demo data, not a live College Scorecard pull — live
Scorecard/GradBuddy refresh is t06's job (scorecard.py / gradbuddy.py).

Usage::

    cd app/backend
    python -I seed.py          # seeds data/gradpath.db, prints row counts

Importable: ``from seed import seed, load_fixtures, validate_fixtures`` —
``seed(db_path=...)`` accepts an explicit path so tests can seed a temp DB.
Validation failures (e.g. ``avg_net_price >= sticker_price``, a missing demo
major, a category outside CANONICAL_CATEGORIES) raise ``ValueError``; the CLI
entrypoint turns those into exit code 1.

``python -I`` does not put the script directory on ``sys.path``, so the path
convention below is inserted before importing ``db`` (same convention as the
test modules).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
from services.fallbacks import CANONICAL_CATEGORIES  # noqa: E402

SEED_DATA_DIR = BACKEND_DIR / "seed_data"
SAMPLE_PLAN_CACHE_KEY = "gradbuddy:sample_plan"
SAMPLE_PLAN_SOURCE = "gradbuddy"

MIN_COLLEGES = 30
MIN_MAJORS = 40

# The six demo majors pinned by plan/architecture.md §7 and tasks.json t05.
DEMO_MAJORS = ("CIP4108", "CIP5138", "CIP5202", "CIP1108", "CIP1302", "CIP4501")

COLLEGE_REQUIRED = (
    "id", "name", "city", "state", "control", "level",
    "sticker_price", "avg_net_price", "grad_rate_pct", "median_debt",
)
MAJOR_REQUIRED = (
    "cip_code", "name", "category", "duration_years",
    "earnings_baseline", "debt_factor", "graduates_base",
)

CONTROL_VALUES = ("Public", "Private nonprofit", "Private for-profit")
LEVEL_VALUES = ("2-year", "4-year")
LINE_ITEM_KINDS = ("cost", "grant", "loan")

# Deterministic per-college earnings multiplier applied to each major's
# curated national baseline — keeps college-level and major-level numbers
# hanging together plausibly (selectivity/aid proxies by type).
EARNINGS_FACTOR = {
    ("4-year", "Public"): 1.00,
    ("4-year", "Private nonprofit"): 1.08,
    ("4-year", "Private for-profit"): 0.90,
    ("2-year", "Public"): 0.86,
    ("2-year", "Private nonprofit"): 0.95,
    ("2-year", "Private for-profit"): 0.88,
}
DEFAULT_EARNINGS_FACTOR = 0.95
# Two-year institutions graduate smaller cohorts per program.
LEVEL_GRADUATES_FACTOR = {"4-year": 1.0, "2-year": 0.55}
DEFAULT_GRADUATES_FACTOR = 0.8


# ---------------------------------------------------------------------------
# Fixture loading + validation
# ---------------------------------------------------------------------------

def load_fixtures(fixtures_dir: Path | str = SEED_DATA_DIR) -> tuple[list, list, dict]:
    """Read the three seed fixtures. Raises FileNotFoundError/JSONDecodeError."""
    base = Path(fixtures_dir)
    colleges = json.loads((base / "colleges.json").read_text(encoding="utf-8"))["colleges"]
    majors = json.loads((base / "majors.json").read_text(encoding="utf-8"))["majors"]
    sample = json.loads((base / "sample_plan.json").read_text(encoding="utf-8"))
    return colleges, majors, sample


def _require(cond: bool, message: str) -> None:
    if not cond:
        raise ValueError(message)


def validate_fixtures(colleges: list, majors: list, sample: dict) -> None:
    """Enforce the t05 fixture contract; raises ValueError with the reason.

    Checks: minimum counts, required fields and types, unique keys,
    cost/aid plausibility (``avg_net_price < sticker_price`` on every row —
    the spec's named failure example), category membership in
    CANONICAL_CATEGORIES, full 8-category coverage, the six demo majors by
    cip_code, and the cached GradBuddy sample plan's response shape.
    """
    # --- colleges ---------------------------------------------------------
    _require(len(colleges) >= MIN_COLLEGES,
             f"colleges.json must hold >= {MIN_COLLEGES} colleges, found {len(colleges)}")
    seen_ids = set()
    for row in colleges:
        for key in COLLEGE_REQUIRED:
            _require(key in row and row[key] is not None,
                     f"college {row.get('id', '?')}: missing required field '{key}'")
        cid = row["id"]
        _require(isinstance(cid, int), f"college {cid}: id must be an integer")
        _require(cid not in seen_ids, f"duplicate college id {cid}")
        seen_ids.add(cid)
        _require(row["control"] in CONTROL_VALUES,
                 f"college {cid} ({row['name']}): control '{row['control']}' "
                 f"not in {CONTROL_VALUES}")
        _require(row["level"] in LEVEL_VALUES,
                 f"college {cid} ({row['name']}): level '{row['level']}' "
                 f"not in {LEVEL_VALUES}")
        _require(isinstance(row["sticker_price"], int) and row["sticker_price"] > 0,
                 f"college {cid} ({row['name']}): sticker_price must be a positive int")
        _require(isinstance(row["avg_net_price"], int) and row["avg_net_price"] > 0,
                 f"college {cid} ({row['name']}): avg_net_price must be a positive int")
        _require(row["avg_net_price"] < row["sticker_price"],
                 f"college {cid} ({row['name']}): avg_net_price "
                 f"({row['avg_net_price']}) must be < sticker_price "
                 f"({row['sticker_price']})")
        _require(isinstance(row["grad_rate_pct"], (int, float))
                 and 0 < row["grad_rate_pct"] <= 100,
                 f"college {cid} ({row['name']}): grad_rate_pct must be in (0, 100]")
        _require(isinstance(row["median_debt"], int) and row["median_debt"] >= 0,
                 f"college {cid} ({row['name']}): median_debt must be a non-negative int")

    # --- majors -----------------------------------------------------------
    _require(len(majors) >= MIN_MAJORS,
             f"majors.json must hold >= {MIN_MAJORS} majors, found {len(majors)}")
    seen_cips = set()
    categories = set()
    for row in majors:
        for key in MAJOR_REQUIRED:
            _require(key in row and row[key] is not None,
                     f"major {row.get('cip_code', '?')}: missing required field '{key}'")
        cip = row["cip_code"]
        _require(cip not in seen_cips, f"duplicate major cip_code {cip}")
        seen_cips.add(cip)
        _require(row["category"] in CANONICAL_CATEGORIES,
                 f"major {cip} ({row['name']}): category '{row['category']}' not in "
                 f"CANONICAL_CATEGORIES {CANONICAL_CATEGORIES}")
        categories.add(row["category"])
        _require(isinstance(row["duration_years"], int) and 1 <= row["duration_years"] <= 6,
                 f"major {cip}: duration_years must be an int in 1..6")
        _require(isinstance(row["earnings_baseline"], int) and row["earnings_baseline"] > 0,
                 f"major {cip}: earnings_baseline must be a positive int")
        _require(isinstance(row["debt_factor"], (int, float)) and 0 < row["debt_factor"] <= 2,
                 f"major {cip}: debt_factor must be in (0, 2]")
        _require(isinstance(row["graduates_base"], int) and row["graduates_base"] > 0,
                 f"major {cip}: graduates_base must be a positive int")

    missing_categories = set(CANONICAL_CATEGORIES) - categories
    _require(not missing_categories,
             f"majors.json is missing categories: {sorted(missing_categories)}")
    present_cips = {row["cip_code"] for row in majors}
    missing_demo = [cip for cip in DEMO_MAJORS if cip not in present_cips]
    _require(not missing_demo,
             f"majors.json is missing demo majors: {missing_demo}")

    # --- cached GradBuddy sample plan (architecture.md §4.5 shape) ----------
    _require(isinstance(sample, dict) and isinstance(sample.get("plan"), dict),
             "sample_plan.json must be an object with a 'plan' object "
             "(GradBuddy Plan API response shape)")
    plan = sample["plan"]
    _require(isinstance(sample.get("co_branded_link"), str)
             and sample["co_branded_link"].startswith("http"),
             "sample_plan.json needs a 'co_branded_link' URL")
    items = plan.get("line_items")
    _require(isinstance(items, list) and items,
             "sample plan needs a non-empty 'line_items' list")
    kinds = set()
    for item in items:
        _require(isinstance(item, dict) and isinstance(item.get("label"), str)
                 and item["label"], "sample plan line item needs a 'label'")
        _require(isinstance(item.get("amount"), (int, float)),
                 f"sample plan line item '{item.get('label')}': amount must be numeric")
        _require(item.get("kind") in LINE_ITEM_KINDS,
                 f"sample plan line item '{item['label']}': kind '{item.get('kind')}' "
                 f"not in {LINE_ITEM_KINDS}")
        kinds.add(item["kind"])
    _require(kinds == set(LINE_ITEM_KINDS),
             f"sample plan line_items must cover all kinds {LINE_ITEM_KINDS}, got {sorted(kinds)}")
    for total in ("four_year_total_cost", "projected_earnings_6yr", "debt_load"):
        _require(isinstance(plan.get(total), (int, float)) and plan[total] >= 0,
                 f"sample plan total '{total}' must be a non-negative number")
    _require(isinstance(plan.get("payback_ratio"), (int, float))
             and plan["payback_ratio"] > 0,
             "sample plan total 'payback_ratio' must be a positive number")
    # Internal consistency of the cached sample (planner math, §4.5).
    cost_total = sum(i["amount"] for i in items if i["kind"] == "cost")
    grant_total = sum(i["amount"] for i in items if i["kind"] == "grant")
    _require(cost_total + grant_total == plan["four_year_total_cost"],
             "sample plan line items do not sum to four_year_total_cost")
    student = plan.get("student") or {}
    budget = student.get("budget_per_year")
    if isinstance(budget, int) and budget > 0:
        loan = sum(i["amount"] for i in items if i["kind"] == "loan")
        _require(loan == max(0, plan["four_year_total_cost"] - budget * 4),
                 "sample plan loan line does not match "
                 "max(0, four_year_total_cost - budget*4)")


# ---------------------------------------------------------------------------
# Derived outcome rows (deterministic, fixture-driven)
# ---------------------------------------------------------------------------

def derive_outcomes(colleges: list, majors: list) -> list[dict]:
    """One internally consistent major_outcomes row per college x major.

    median_earnings = major earnings_baseline x college earnings factor
    (by level/control), rounded to the nearest $100; median_debt = the
    college's median_debt x the major's debt_factor, rounded to the nearest
    $100; graduates = major graduates_base x level cohort factor.
    """
    rows = []
    for college in colleges:
        factor = EARNINGS_FACTOR.get(
            (college["level"], college["control"]), DEFAULT_EARNINGS_FACTOR)
        grad_factor = LEVEL_GRADUATES_FACTOR.get(
            college["level"], DEFAULT_GRADUATES_FACTOR)
        for major in majors:
            rows.append({
                "college_id": college["id"],
                "cip_code": major["cip_code"],
                "median_earnings": round(major["earnings_baseline"] * factor, -2),
                "median_debt": round(college["median_debt"] * major["debt_factor"], -2),
                "graduates": max(5, round(major["graduates_base"] * grad_factor)),
            })
    return rows


# ---------------------------------------------------------------------------
# Idempotent seeding (upsert via db.py helpers — never duplicates)
# ---------------------------------------------------------------------------

def seed(db_path=None, fixtures_dir: Path | str = SEED_DATA_DIR) -> dict:
    """Validate the fixtures and upsert them into the database.

    ``db_path`` defaults to ``db.DEFAULT_DB_PATH`` (data/gradpath.db); pass a
    temp path to seed a test database. Returns per-table upsert counts.
    Re-running is safe: existing rows are updated in place, new rows
    inserted, and the sample-plan cache row upserted.
    """
    colleges, majors, sample = load_fixtures(fixtures_dir)
    validate_fixtures(colleges, majors, sample)

    db.init_db(db_path)
    with db.connection(db_path) as conn:
        for college in colleges:
            fields = {k: college[k] for k in db.COLLEGE_FIELDS}
            if db.get_college(conn, college["id"]) is None:
                db.insert_college(conn, college_id=college["id"], **fields)
            else:
                db.update_college(conn, college["id"], **fields)

        for major in majors:
            fields = {k: major[k] for k in db.MAJOR_FIELDS}
            if db.get_major(conn, major["cip_code"]) is None:
                db.insert_major(conn, cip_code=major["cip_code"], **fields)
            else:
                db.update_major(conn, major["cip_code"], **fields)

        for outcome in derive_outcomes(colleges, majors):
            college_id, cip_code = outcome["college_id"], outcome["cip_code"]
            if db.get_major_outcome(conn, college_id, cip_code) is None:
                db.insert_major_outcome(conn, **outcome)
            else:
                db.update_major_outcome(
                    conn, college_id, cip_code,
                    **{k: outcome[k] for k in db.OUTCOME_FIELDS})

        db.upsert_extract(
            conn,
            cache_key=SAMPLE_PLAN_CACHE_KEY,
            payload=json.dumps(sample, ensure_ascii=False),
            source=SAMPLE_PLAN_SOURCE,
            fetched_at=db.now_iso(),
        )

    return {
        "colleges": len(colleges),
        "majors": len(majors),
        "major_outcomes": len(colleges) * len(majors),
        "scorecard_extracts": 1,
    }


def main() -> int:
    """CLI entrypoint: ``python -I seed.py``. Exits non-zero on validation failure."""
    try:
        counts = seed()
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"SEED FAILED: {exc}", file=sys.stderr)
        return 1
    print("GradPath seed complete (curated demo fixtures; live Scorecard refresh is t06):")
    for key in ("colleges", "majors", "major_outcomes"):
        print(f"  {key}: {counts[key]}")
    print(f"  scorecard_extracts: {counts['scorecard_extracts']} "
          f"(cache_key '{SAMPLE_PLAN_CACHE_KEY}')")
    return 0


if __name__ == "__main__":
    sys.exit(main())