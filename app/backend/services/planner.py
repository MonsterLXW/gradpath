"""GradPath deterministic financed-plan engine — task t07 (architecture.md §4.5).

Pure, stdlib-only plan math: ``(college, major, intake) -> financed plan``.
Numbers never come from the LLM (idea.md §4 AI-vs-deterministic split — the
narrative is enrichment t09 layers on top via prompts.py); the deterministic
totals here are the source of truth for every comparison delta (idea.md
testable claim (d)).

§4.5 formulas
-------------
::

    gross_4yr            = sticker_price * 4
    grant_4yr            = max(0, sticker_price - avg_net_price) * 4
    net_4yr              = avg_net_price * 4
    four_year_total_cost = net_4yr
    debt_load            = max(0, net_4yr - budget_per_year * 4)
    payback_ratio        = round(net_4yr / projected_earnings_6yr, 2)

Grant aid is uniform across the 8 interest categories — the architecture
specifies no category-based grant assumptions, so an unknown or missing
``major_row.category`` changes nothing: the plan still generates from what
is known. The zero guard on payback is structural: the earnings chain below
never yields 0/None, so the division cannot fail; a null/zero budget simply
means ``debt_load`` equals the full ``net_4yr``.

Earnings resolution chain for ``projected_earnings_6yr`` (t07 spec)
-------------------------------------------------------------------
1. ``major_outcomes`` — the major's own outcome row: ``median_earnings``
   embedded in ``major_row`` (joined §4.3 shape), else the row in
   ``outcomes`` matching this college + major's ``cip_code``.
2. ``college_estimate`` — college-level estimate: the median earnings of the
   college's cheapest-fit major outcome row (lowest ``avg_net_price`` when
   the rows carry cost data, else the median of the rows'
   ``median_earnings``).
3. ``gradbuddy_plan`` — the GradBuddy plan's own earnings baseline (live or
   the cached re-render gradbuddy.py produces).
4. ``seeded_default`` — :data:`DEFAULT_PROJECTED_EARNINGS_6yr`.

The tier that fired is flagged in ``provenance.earnings_source``.

Graceful degradation
--------------------
A missing major row, a null/zero budget, or missing college economics never
raise: the plan still generates with whatever is known, and ``provenance``
records what degraded (``major_matched`` / ``budget_known`` /
``economics_known`` / ``earnings_source``). When college economics are
unknown but a GradBuddy result was passed, its numeric totals fill in
(``net_4yr`` tracks ``four_year_total_cost`` by definition) instead of
inventing figures.

Determinism
-----------
Same inputs -> identical output with stable dict key order for JSON; only
``plan_id`` (uuid4), ``share_slug`` (8-char random token) and ``created_at``
(ISO-8601 UTC) vary per generation, by design (uniqueness, not math).
No I/O, no network, no LLM in :func:`build_plan` — only :func:`persist_plan`
touches the database (via the t01 ``db`` helpers).
"""

from __future__ import annotations

import json
import statistics
import uuid

import db

YEARS = 4  # §4.5 four-year math

# Seeded default earnings (t07 spec's final earnings tier): a curated round
# national fallback used only when no outcome row, college estimate, or
# GradBuddy baseline exists.
DEFAULT_PROJECTED_EARNINGS_6yr = 50000

# Valid plans.source values (schema.sql CHECK constraint on plans.source).
SOURCES = ("gradbuddy_live", "gradbuddy_cached", "deterministic")


# ---------------------------------------------------------------------------
# Input tolerance helpers
# ---------------------------------------------------------------------------

def _positive_number(value) -> bool:
    """True when ``value`` is a usable non-negative money amount (bools out)."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and value >= 0
    )


def _positive_int(value) -> int | None:
    """``int(value)`` when usable as a non-negative amount, else ``None``."""
    return int(value) if _positive_number(value) else None


def _positive_income(value) -> int | None:
    """``int(value)`` when usable as a strictly-positive earnings figure.

    Earnings tiers reject 0/None/negative as data noise (the zero guard on
    payback: a zero-earnings outcome must fall through to the next tier,
    never reach the division).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value <= 0:
        return None
    return int(value)


def _college_id(college_row: dict):
    """Tolerate both the §3 column name (``id``) and the §4.3 API shape
    (``college_id``) — same tolerance as gradbuddy.py's request builder."""
    value = college_row.get("id")
    if value is None:
        value = college_row.get("college_id")
    return value


def _college_estimate(rows: list[dict]) -> int | None:
    """Tier 2 earnings: the median earnings of the college's cheapest-fit
    major outcome row — lowest ``avg_net_price`` when the rows carry cost
    data (joined shape), else the median of the rows' ``median_earnings``
    (central estimate). ``None`` when no row has usable earnings."""
    priced = [r for r in rows if _positive_number(r.get("avg_net_price"))]
    if priced:
        cheapest = min(priced, key=lambda r: int(r["avg_net_price"]))
        earnings = _positive_income(cheapest.get("median_earnings"))
        if earnings is not None:
            return earnings
    values = sorted(
        e
        for e in (_positive_income(r.get("median_earnings")) for r in rows)
        if e is not None
    )
    if values:
        return int(round(statistics.median(values)))
    return None


def _resolve_earnings(
    major_row: dict, college_id, outcomes: list[dict] | None, gradbuddy_plan: dict
) -> tuple[int, str]:
    """Run the §docstring earnings chain; returns ``(earnings, tier_name)``.

    ``earnings`` is always a positive int (the seeded-default tier backstops
    the zero guard on payback). ``outcomes`` rows are filtered to this
    college when a ``college_id`` is known (rows without a ``college_id`` are
    always kept — the caller may pass pre-filtered data).
    """
    rows = [
        r
        for r in (outcomes or [])
        if isinstance(r, dict)
        and (college_id is None or r.get("college_id") in (None, college_id))
    ]

    # Tier 1: the major's own outcome data (embedded or matched by cip_code).
    cip_code = major_row.get("cip_code")
    earnings = _positive_income(major_row.get("median_earnings"))
    if earnings is None and cip_code:
        for row in rows:
            if row.get("cip_code") != cip_code:
                continue
            candidate = _positive_income(row.get("median_earnings"))
            if candidate is not None:
                earnings = candidate
                break
    if earnings is not None:
        return earnings, "major_outcomes"

    # Tier 2: college-level estimate from the outcome rows.
    estimate = _college_estimate(rows)
    if estimate is not None:
        return estimate, "college_estimate"

    # Tier 3: the GradBuddy plan's own earnings baseline (live or cached).
    earnings = _positive_income(gradbuddy_plan.get("projected_earnings_6yr"))
    if earnings is not None:
        return earnings, "gradbuddy_plan"

    # Tier 4: seeded default.
    return DEFAULT_PROJECTED_EARNINGS_6yr, "seeded_default"


def _line_items(gross_4yr, grant_4yr, debt_load, gradbuddy_plan: dict) -> list[dict]:
    """The §4.5 line items: the GradBuddy partner's own items when it returned
    a usable list, else the three deterministic items (cost / negative grant /
    loan) built from the computed totals."""
    partner_items = gradbuddy_plan.get("line_items")
    if (
        isinstance(partner_items, list)
        and partner_items
        and all(isinstance(item, dict) for item in partner_items)
    ):
        return partner_items
    return [
        {"label": "Tuition & fees (4 yr)", "amount": gross_4yr, "kind": "cost"},
        {
            "label": "Average grant aid (4 yr)",
            "amount": -grant_4yr if grant_4yr is not None else None,
            "kind": "grant",
        },
        {"label": "Loans needed vs budget", "amount": debt_load, "kind": "loan"},
    ]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_plan(
    college_row: dict | None,
    major_row: dict | None,
    intake: dict | None,
    gradbuddy_result: dict | None = None,
    outcomes: list[dict] | None = None,
) -> dict:
    """Build the financed-plan dict for one (college, major, intake) triple.

    Args:
      college_row: a ``colleges`` row (``id``/``college_id``, ``name``,
        ``sticker_price``, ``avg_net_price``); missing economics degrade
        gracefully (totals fall back to the GradBuddy figures, else None).
      major_row: a ``majors`` row (``cip_code``, ``name``, ``category``);
        ``None`` still yields a valid plan (degraded, flagged in provenance).
        A joined §4.3 row carrying ``median_earnings`` is tolerated.
      intake: the §4.2 intake result (``interests``, ``budget_per_year``,
        ``preferences``); ``None``/missing keys are tolerated (budget None
        => debt_load equals the full net_4yr).
      gradbuddy_result: the gradbuddy.get_plan result
        (``{"plan": ..., "co_branded_link": ..., "source": ...}``). Its line
        items and co-branded link merge into the response; its own totals are
        ignored — the deterministic totals stay the source of truth
        (idea.md: comparison deltas are deterministic, no hallucination).
      outcomes: optional ``major_outcomes`` rows for this college (e.g.
        ``db.list_major_outcomes(conn, college_id=...)``) feeding the
        earnings chain tiers 1-2.

    Returns the output dict of the t07 spec — the ``plans`` row shape
    (``plan_id``, ``share_slug``, ``college_id``, ``cip_code``,
    ``intake_json``, ``plan_json``, ``source``, ``llm_used`` 0, ``created_at``)
    plus the computed fields (``student``, line items, ``gross_4yr`` /
    ``grant_4yr`` / ``net_4yr`` intermediates, ``four_year_total_cost``,
    ``debt_load``, ``projected_earnings_6yr``, ``payback_ratio``,
    ``provenance``, ``co_branded_link`` passthrough for t09). ``plan_json``
    serializes every field except the two ``*_json`` row strings, so t09 can
    add the narrative and re-store it directly.
    """
    college_row = college_row or {}
    major_row = major_row or {}
    intake = intake or {}
    gradbuddy_result = gradbuddy_result or {}
    gradbuddy_plan = gradbuddy_result.get("plan")
    if not isinstance(gradbuddy_plan, dict):
        gradbuddy_plan = {}

    college_id = _college_id(college_row)
    raw_budget = intake.get("budget_per_year")
    budget = _positive_int(raw_budget)  # None when null/zero/negative/odd type
    budget_val = budget or 0            # math: null/zero budget -> full debt

    # §4.5 deterministic totals (degrade to the GradBuddy figures only when
    # the college economics themselves are unknown).
    sticker = _positive_int(college_row.get("sticker_price"))
    net = _positive_int(college_row.get("avg_net_price"))
    economics_known = sticker is not None and net is not None
    if economics_known:
        gross_4yr = sticker * YEARS
        grant_4yr = max(0, sticker - net) * YEARS
        net_4yr = net * YEARS
        four_year_total_cost = net_4yr
        debt_load = max(0, net_4yr - budget_val * YEARS)
    else:
        gross_4yr = grant_4yr = net_4yr = None
        four_year_total_cost = _positive_int(
            gradbuddy_plan.get("four_year_total_cost"))
        debt_load = _positive_int(gradbuddy_plan.get("debt_load"))
        net_4yr = four_year_total_cost  # net_4yr == four_year_total_cost

    earnings, earnings_source = _resolve_earnings(
        major_row, college_id, outcomes, gradbuddy_plan
    )
    # Zero-guarded: earnings is always a positive int, so this division is
    # safe; payback is None only when net_4yr itself is unknown.
    payback_ratio = (
        round(net_4yr / earnings, 2) if net_4yr is not None else None
    )

    source = gradbuddy_result.get("source")
    if source not in SOURCES:
        source = "deterministic"
    link = gradbuddy_result.get("co_branded_link")
    co_branded_link = link if isinstance(link, str) and link.strip() else None

    student = {
        "intended_major": major_row.get("name"),
        "cip_code": major_row.get("cip_code"),
        "college_id": college_id,
        "college_name": college_row.get("name"),
        "budget_per_year": raw_budget,
    }
    intake_echo = {
        "interests": (
            intake.get("interests")
            if isinstance(intake.get("interests"), list)
            else []
        ),
        "budget_per_year": raw_budget,
        "preferences": (
            intake.get("preferences")
            if isinstance(intake.get("preferences"), list)
            else []
        ),
    }

    plan = {
        # --- plans row shape (schema.sql §3) -------------------------------
        "plan_id": str(uuid.uuid4()),
        "share_slug": db.generate_share_slug(),
        "college_id": college_id,
        "college_name": college_row.get("name"),
        "cip_code": major_row.get("cip_code"),
        "major_name": major_row.get("name"),
        # --- computed plan fields (§4.5 + t07 spec) ------------------------
        "student": student,
        "budget_per_year": raw_budget,
        "gross_4yr": gross_4yr,
        "grant_4yr": grant_4yr,
        "net_4yr": net_4yr,
        "line_items": _line_items(gross_4yr, grant_4yr, debt_load, gradbuddy_plan),
        "four_year_total_cost": four_year_total_cost,
        "debt_load": debt_load,
        "projected_earnings_6yr": earnings,
        "payback_ratio": payback_ratio,
        "provenance": {
            "major_matched": bool(major_row.get("cip_code") or major_row.get("name")),
            "budget_known": budget is not None and budget > 0,
            "economics_known": economics_known,
            "earnings_source": earnings_source,
        },
        "source": source,
        "co_branded_link": co_branded_link,
        "llm_used": 0,
        "created_at": db.now_iso(),
        # --- serialized row payloads ---------------------------------------
        "intake_json": json.dumps(intake_echo, ensure_ascii=False),
    }
    plan["plan_json"] = json.dumps(
        {k: v for k, v in plan.items() if k not in ("intake_json", "plan_json")},
        ensure_ascii=False,
    )
    return plan


def persist_plan(conn, plan: dict) -> dict:
    """Insert a :func:`build_plan` output into the ``plans`` table.

    Uses the t01 :func:`db.insert_plan` helper and carries the planner's
    ``plan_id`` / ``share_slug`` / ``created_at`` over, so the stored row
    matches the returned dict exactly (readable back via ``db.get_plan`` /
    ``db.get_plan_by_slug``). Returns the inserted row.
    """
    return db.insert_plan(
        conn,
        college_id=plan["college_id"],
        intake_json=plan["intake_json"],
        plan_json=plan["plan_json"],
        source=plan["source"],
        cip_code=plan.get("cip_code"),
        llm_used=bool(plan.get("llm_used", 0)),
        plan_id=plan["plan_id"],
        share_slug=plan["share_slug"],
        created_at=plan["created_at"],
    )