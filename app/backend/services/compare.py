"""GradPath deterministic multi-plan delta math — task t11 (architecture.md §4.11).

Pure stdlib comparison of 2-3 saved/generated plans: normalized per-plan
figures + signed spread deltas (4-year total cost, projected earnings, debt
load, payback ratio) + a deterministic template summary. No I/O, no LLM, no
network — the comparison numbers are COMPUTED here and never hallucinated
(idea.md testable claim (d): the comparison view shows computed 4-year
total-cost + projected-earnings deltas).

Public API
----------
:func:`compute_comparison` (aliased :func:`compare_plans`) takes a list of
2-3 plan row dicts and returns the §4.11 response body::

    {"plans": [{"saved_id", "label", "college_name", "major_name",
                "four_year_total_cost", "projected_earnings_6yr",
                "debt_load", "payback_ratio"}],
     "deltas": {"best_cost_saved_id", "best_cost_amount",
                "best_earnings_saved_id", "best_earnings_amount",
                "debt_spread",                       # §4.11 keys
                "best_payback_saved_id", "payback_spread",
                "best_cost_savings_pct"},            # additive extras
     "summary": "..."}                               # template sentence

Row tolerance
-------------
Each input row may carry the figures at the top level (planner-shaped
dict, :mod:`services.planner` output), nested under a ``"plan"`` key, or
inside a ``"plan_json"`` string (the ``db.list_saved_plans`` join shape —
db.py parses figures in the service layer, by design). Canonical field
names are the t07 planner keys: ``four_year_total_cost`` (alias
``net_4yr``), ``projected_earnings_6yr``, ``debt_load`` (canonical — NOT
the shorthand ``debt_needed``), ``payback_ratio``; ``gross_4yr`` /
``grant_4yr`` are planner internals and are not needed for deltas.

Missing or zero figures degrade gracefully: a row with no usable payback
gets ``payback_ratio`` derived when cost AND earnings exist
(``round(cost / earnings, 2)``, zero-earnings guarded — never a
ZeroDivisionError), else ``None``; delta keys whose inputs are all missing
come back ``None`` instead of raising.

Ordering
--------
``plans`` keeps INPUT order (deterministic: the router feeds it in
request-id order); ties in a min/max pick resolve to the earliest row
(Python's stable ``min``/``max``). Rows without a ``saved_id``/``id`` get a
deterministic positional identity (``plan-1``, ``plan-2``, ...) so every
delta can always reference a plan.

Errors
------
:exc:`ValueError` with code ``need_two_to_three_plans`` when the input is
not a 2-3 item list of dicts (the router maps these codes into the §4
error envelope: 422 ``need_two_to_three_plans`` / 422
``invalid_plan_request``).
"""

from __future__ import annotations

import json

__all__ = ["compute_comparison", "compare_plans", "NEED_TWO_TO_THREE"]

NEED_TWO_TO_THREE = "need_two_to_three_plans"
INVALID_ROW = "invalid_plan_row"

# Canonical planner figure names -> the §4.11 output keys they feed, with
# accepted aliases first-match-wins (t07 planner keys are canonical).
_FIGURE_KEYS = {
    "four_year_total_cost": ("four_year_total_cost", "net_4yr"),
    "projected_earnings_6yr": ("projected_earnings_6yr",),
    "debt_load": ("debt_load",),
    "payback_ratio": ("payback_ratio",),
}
_TEXT_KEYS = {
    "college_name": ("college_name",),
    "major_name": ("major_name",),
    "label": ("label",),
}


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------

def _number(value):
    """Usable real figure (int/float, bools out; numeric strings coerced)
    or ``None`` — the graceful-degradation gate for every delta."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("$", "").strip())
        except ValueError:
            return None
    return None


def _money(value):
    """'$56,800' / '-$1,200' for a figure (summary text only)."""
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def _figures_from(row: dict, key: str, chain: tuple):
    """First usable value for ``key`` across top level, ``plan`` dict, and
    parsed ``plan_json`` (the three row shapes the router may hand over)."""
    sources = [row]
    nested = row.get("plan")
    if isinstance(nested, dict):
        sources.append(nested)
    raw_json = row.get("plan_json")
    if isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                sources.append(parsed)
        except ValueError:
            pass  # unparseable plan_json: other sources still apply
    for source in sources:
        for name in chain:
            value = source.get(name)
            if value is not None:
                return value
    return None


def _normalize_row(row: dict, index: int) -> dict:
    """One input row -> the §4.11 ``plans[]`` entry (eight fixed keys).

    Figures go through :func:`_number`; a missing ``payback_ratio`` is
    DERIVED (``round(cost / earnings, 2)``) when both inputs exist and
    earnings are non-zero, else left ``None`` (zero guard — no
    ZeroDivisionError). Identity: ``saved_id`` / ``id`` when present, else
    ``label``, else the deterministic positional ``plan-{index+1}``.
    """
    cost = _number(_figures_from(row, "four_year_total_cost",
                                 _FIGURE_KEYS["four_year_total_cost"]))
    earnings = _number(_figures_from(row, "projected_earnings_6yr",
                                     _FIGURE_KEYS["projected_earnings_6yr"]))
    debt = _number(_figures_from(row, "debt_load", _FIGURE_KEYS["debt_load"]))
    payback = _number(_figures_from(row, "payback_ratio",
                                    _FIGURE_KEYS["payback_ratio"]))
    if payback is None and cost is not None:
        if earnings is not None and earnings > 0:
            payback = round(cost / earnings, 2)  # planner §4.5 formula, guarded

    college = _figures_from(row, "college_name", _TEXT_KEYS["college_name"])
    major = _figures_from(row, "major_name", _TEXT_KEYS["major_name"])
    label = _figures_from(row, "label", _TEXT_KEYS["label"])
    saved_id = row.get("saved_id")
    if saved_id is None:
        saved_id = row.get("id")
    if saved_id is None:
        saved_id = label or f"plan-{index + 1}"

    return {
        "saved_id": str(saved_id),
        "label": str(label or college or saved_id),
        "college_name": str(college) if college is not None else None,
        "major_name": str(major) if major is not None else None,
        "four_year_total_cost": cost,
        "projected_earnings_6yr": earnings,
        "debt_load": debt,
        "payback_ratio": payback,
    }


def _spread(plan_rows: list[dict], key: str, *, lowest_wins: bool):
    """``(winner_row, spread_amount)`` over the rows with a usable ``key``
    figure; ``(None, None)`` when no row has one. ``lowest_wins`` picks the
    best value (True for cost/debt/payback, False for earnings); ties keep
    the earliest row (stable min/max over the ordered list)."""
    priced = [r for r in plan_rows if r[key] is not None]
    if not priced:
        return None, None
    if lowest_wins:
        winner = min(priced, key=lambda r: r[key])
        worst = max(priced, key=lambda r: r[key])
    else:
        winner = max(priced, key=lambda r: r[key])
        worst = min(priced, key=lambda r: r[key])
    # Positive magnitude of the gap either way (earnings winner is the max,
    # cost/debt/payback winner is the min — abs keeps the sign convention).
    spread = round(abs(worst[key] - winner[key]), 2)
    return winner, spread


def _deltas(plans: list[dict]) -> dict:
    """§4.11 deltas + the documented additive extras, all None-safe.

    Sign convention: every amount is a positive MAGNITUDE of the spread or
    gap between the best and worst option (``best_cost_amount`` =
    most-expensive minus cheapest, etc.); per-plan signed values live in
    ``plans[]``. ``best_cost_savings_pct`` is the cheapest option's
    savings as a percentage of the priciest one (``None`` when the priciest
    cost is 0/unknown — guarded division).
    """
    cost_winner, cost_amount = _spread(plans, "four_year_total_cost",
                                       lowest_wins=True)
    earnings_winner, earnings_amount = _spread(plans, "projected_earnings_6yr",
                                               lowest_wins=False)
    debt_winner, debt_spread = _spread(plans, "debt_load", lowest_wins=True)
    payback_winner, payback_spread = _spread(plans, "payback_ratio",
                                             lowest_wins=True)

    savings_pct = None
    if cost_winner is not None and cost_amount:
        costs = [r["four_year_total_cost"] for r in plans
                 if r["four_year_total_cost"] is not None]
        priciest = max(costs)
        if priciest > 0:
            savings_pct = round(cost_amount / priciest * 100, 1)

    return {
        # --- §4.11 keys (verbatim names/semantics) -------------------------
        "best_cost_saved_id": cost_winner["saved_id"] if cost_winner else None,
        "best_cost_amount": cost_amount,
        "best_earnings_saved_id": (earnings_winner["saved_id"]
                                   if earnings_winner else None),
        "best_earnings_amount": earnings_amount,
        "debt_spread": debt_spread,
        # --- additive extras (t11 brief: payback deltas + pct) --------------
        "best_payback_saved_id": (payback_winner["saved_id"]
                                  if payback_winner else None),
        "payback_spread": payback_spread,
        "best_cost_savings_pct": savings_pct,
    }


def _summary(plan_count: int, plans: list[dict], deltas: dict) -> str:
    """Deterministic template summary citing the computed numbers (the t11
    spec's "summary: template sentence with the numbers"). Always opens
    with the plan count so the sentence cites a number even when every
    figure degraded to None."""
    by_id = {p["saved_id"]: p for p in plans}
    parts = [f"{plan_count} plans compared."]

    def name(saved_id):
        row = by_id.get(saved_id) or {}
        return row.get("label") or row.get("college_name") or "Option"

    if deltas["best_cost_saved_id"] is not None:
        row = by_id[deltas["best_cost_saved_id"]]
        parts.append(
            f"Cheapest four-year total: {name(row['saved_id'])} at "
            f"{_money(row['four_year_total_cost'])}."
        )
    if deltas["best_earnings_saved_id"] is not None:
        row = by_id[deltas["best_earnings_saved_id"]]
        parts.append(
            f"Best projected six-year earnings: {name(row['saved_id'])} at "
            f"{_money(row['projected_earnings_6yr'])}."
        )
    if deltas["debt_spread"] is not None:
        parts.append(f"Debt-load spread across the options: "
                     f"{_money(deltas['debt_spread'])}.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def compute_comparison(plan_rows: list) -> dict:
    """Compare 2-3 plan rows -> the §4.11 body ``{plans, deltas, summary}``.

    Args:
      plan_rows: 2-3 dicts, each a saved-plan row (``saved_id``, ``label``,
        ``college_name``, ``major_name`` + figures at top level, under
        ``"plan"``, or inside ``"plan_json"``). Planner-shaped dicts from
        :func:`services.planner.build_plan` work as-is.

    Returns:
      The §4.11 response body with the additive delta extras documented in
      the module docstring; ``plans`` keeps input order.

    Raises:
      ValueError: ``need_two_to_three_plans`` when ``plan_rows`` is not a
        list of 2-3 dicts; ``invalid_plan_row`` for a non-dict entry.
    """
    if not isinstance(plan_rows, (list, tuple)) or not (
            2 <= len(plan_rows) <= 3):
        raise ValueError(NEED_TWO_TO_THREE)
    plans = []
    for index, row in enumerate(plan_rows):
        if not isinstance(row, dict):
            raise ValueError(INVALID_ROW)
        plans.append(_normalize_row(row, index))
    deltas = _deltas(plans)
    return {
        "plans": plans,
        "deltas": deltas,
        "summary": _summary(len(plans), plans, deltas),
    }


# The t11 brief's short name for the same pure computation.
compare_plans = compute_comparison