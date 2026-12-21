"""GradPath compare + explain routes — task t11 (architecture.md §4.11/§4.12).

- ``GET /api/compare?ids=a,b,c`` — 2-3 saved plan ids; reads the rows via
  the saved_plans -> plans -> colleges/majors join (the db.py
  ``list_saved_plans`` shape), runs the pure delta math in
  :mod:`services.compare`, and returns the §4.11 body. An optional
  ``explain=true`` query flag adds the §4.12 ``explain`` block
  (``{sentences, llm_used, fallback}``) via :mod:`services.explain` —
  opt-in so the default response stays exactly §4.11, and safe when vLLM
  is down because explain() falls back to template sentences (§5.4).
- ``POST /api/compare`` — same computation from either ``{"ids": [...]}``
  (2-3 saved ids) or ``{"plans": [...]}`` (2-3 inline planner-shaped plan
  objects, e.g. straight from POST /api/plan before saving); optional
  ``"explain": true`` flag as above. Additive extension of §4.11 — the GET
  contract is unchanged.
- ``POST /api/explain`` — ``{"context": "compare"|"plan", "payload": {...}}``
  -> §4.12 ``{sentences, llm_used, fallback}``; unknown context -> 422
  ``invalid_context``, non-object payload -> 422 ``invalid_payload``.

Domain errors raise ``ApiError`` (main.py renders the uniform
``{"error": {"code", "message"}}`` envelope, §4/§8). The endpoints are
sync ``def`` so FastAPI runs the blocking SQLite/LLM work in its
threadpool (the §10 performance note).

Import note: ``from main import ApiError`` relies on the documented entry
order (main.py defines ApiError before ``create_app()`` runs
``include_routers()``); the app is always built through main.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query
from pydantic import BaseModel

import db
from main import ApiError
from services import compare as compare_service
# Direct submodule import: services/__init__ rebinds the package attribute
# ``explain`` to the function, so ``from services import explain`` would
# return the function, not the module.
from services.explain import VALID_CONTEXTS, explain

router = APIRouter()


class PlanComparison(BaseModel):
    """One normalized plan row in the §4.11 ``plans`` array."""

    saved_id: str
    label: str
    college_name: str | None
    major_name: str | None
    four_year_total_cost: int | float | None
    projected_earnings_6yr: int | float | None
    debt_load: int | float | None
    payback_ratio: float | None


class CompareDeltas(BaseModel):
    """The §4.11 deltas band + the documented additive extras."""

    best_cost_saved_id: str | None
    best_cost_amount: int | float | None
    best_earnings_saved_id: str | None
    best_earnings_amount: int | float | None
    debt_spread: int | float | None
    best_payback_saved_id: str | None = None
    payback_spread: float | None = None
    best_cost_savings_pct: float | None = None


class ExplainResult(BaseModel):
    """The §4.12 body + the provenance ``fallback`` flag (t11 brief)."""

    sentences: list[str]
    llm_used: bool
    fallback: bool


class CompareResponse(BaseModel):
    """GET/POST /api/compare 200 body (§4.11 + optional explain block)."""

    plans: list[PlanComparison]
    deltas: CompareDeltas
    summary: str
    explain: ExplainResult | None = None


# ---------------------------------------------------------------------------
# Row loading (GET/POST ids path)
# ---------------------------------------------------------------------------

# Mirrors db.list_saved_plans' join, filtered to one saved id: the figures
# live inside plan_json and are parsed by services.compare (db.py contract).
_SAVED_COMPARE_SQL = (
    "SELECT s.id AS saved_id, s.label,"
    " c.name AS college_name,"
    " m.name AS major_name,"
    " p.plan_json"
    " FROM saved_plans s"
    " JOIN plans p ON p.id = s.plan_id"
    " LEFT JOIN colleges c ON c.id = p.college_id"
    " LEFT JOIN majors m ON m.cip_code = p.cip_code"
    " WHERE s.id = ?"
)


def _parse_ids(ids: str | None) -> list[str]:
    """Comma-separated query string -> stripped non-empty id tokens."""
    return [token.strip() for token in (ids or "").split(",") if token.strip()]


def _rows_for_ids(saved_ids: list[str]) -> list[dict]:
    """Load the comparison rows for 2-3 saved ids (parameterized reads).

    Wrong count -> 422 ``need_two_to_three_plans``; an id with no saved
    row -> 404 ``saved_not_found`` (§4.11).
    """
    if not 2 <= len(saved_ids) <= 3:
        raise ApiError(
            422, compare_service.NEED_TWO_TO_THREE,
            f"provide 2-3 saved plan ids (got {len(saved_ids)})",
        )
    rows = []
    with db.connection() as conn:
        for saved_id in saved_ids:
            row = conn.execute(_SAVED_COMPARE_SQL, (saved_id,)).fetchone()
            if row is None:
                raise ApiError(
                    404, "saved_not_found",
                    f"No saved plan with id '{saved_id}'",
                )
            rows.append(dict(row))
    return rows


def _run_comparison(rows: list[dict]) -> dict:
    """services.compare.compute_comparison with ValueError codes mapped to
    the §4 envelope (422 need_two_to_three_plans / 422 invalid_plan_request)."""
    try:
        return compare_service.compute_comparison(rows)
    except ValueError as exc:
        code = str(exc)
        if code == compare_service.NEED_TWO_TO_THREE:
            raise ApiError(
                422, code, "a comparison needs 2-3 plans"
            ) from exc
        raise ApiError(
            422, "invalid_plan_request", f"invalid plan row: {code}"
        ) from exc


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/compare", response_model=CompareResponse)
def get_compare(
    ids: Annotated[
        str | None,
        Query(description="2-3 comma-separated saved plan ids (§4.11)"),
    ] = None,
    include_explain: Annotated[
        bool,
        Query(
            alias="explain",
            description="opt-in: add the §4.12 explain block",
        ),
    ] = False,
) -> dict:
    """GET /api/compare — computed deltas for 2-3 saved plans (§4.11).

    Pure deterministic math (zero LLM by default); ``?explain=true``
    appends template-or-LLM sentences via services.explain (never 5xx
    when vLLM is down, §5.4). The parameter is aliased so the wire query
    key stays ``explain`` without shadowing the service function.
    """
    result = _run_comparison(_rows_for_ids(_parse_ids(ids)))
    if include_explain:
        result["explain"] = explain("compare", result)
    return result


@router.post("/compare", response_model=CompareResponse)
def post_compare(payload: dict = Body(...)) -> dict:
    """POST /api/compare — same §4.11 computation, ids OR inline plans.

    Body: ``{"ids": [2-3 saved ids]}`` or ``{"plans": [2-3 planner-shaped
    plan objects]}`` (additive extension — the GET contract is unchanged),
    plus optional ``"explain": true`` for the §4.12 block. Bad shapes ->
    422 in the uniform error envelope (``need_two_to_three_plans`` /
    ``invalid_plan_request``).
    """
    ids = payload.get("ids")
    plans = payload.get("plans")
    want_explain = bool(payload.get("explain", False))

    if ids is not None:
        if not isinstance(ids, list) or any(
                not isinstance(item, str) or not item.strip() for item in ids):
            raise ApiError(
                422, compare_service.NEED_TWO_TO_THREE,
                "ids must be a list of 2-3 saved plan id strings",
            )
        rows = _rows_for_ids([item.strip() for item in ids])
    elif plans is not None:
        if not isinstance(plans, list) or not 2 <= len(plans) <= 3:
            raise ApiError(
                422, compare_service.NEED_TWO_TO_THREE,
                f"plans must be a list of 2-3 plan objects (got "
                f"{len(plans) if isinstance(plans, list) else 'a non-list'})",
            )
        rows = plans  # services.compare normalizes; non-dict -> invalid_plan_row
    else:
        raise ApiError(
            422, compare_service.NEED_TWO_TO_THREE,
            "provide 'ids' (2-3 saved ids) or 'plans' (2-3 inline plan objects)",
        )

    result = _run_comparison(rows)
    if want_explain:
        result["explain"] = explain("compare", result)
    return result


@router.post("/explain", response_model=ExplainResult)
def post_explain(payload: dict = Body(...)) -> dict:
    """POST /api/explain — tradeoff sentences for a compare/plan payload.

    §4.12: ``{"context": "compare"|"plan", "payload": {...the §4.11 or §4.5
    object...}}`` -> ``{sentences, llm_used, fallback}``. LLM writes
    plain-language tradeoffs grounded in the payload numbers (§5.3);
    LLM-down -> template sentences with the same numbers interpolated —
    the response is always 200 (§5.4). Unknown context -> 422
    ``invalid_context``; missing/non-object payload -> 422
    ``invalid_payload``.
    """
    context = payload.get("context")
    if not isinstance(context, str) or context.strip().lower() not in (
            VALID_CONTEXTS):
        raise ApiError(
            422, "invalid_context", "context must be 'compare' or 'plan'"
        )
    body = payload.get("payload")
    if not isinstance(body, dict):
        raise ApiError(
            422, "invalid_payload", "payload must be a JSON object"
        )
    return explain(context.strip().lower(), body)