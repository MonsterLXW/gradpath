"""GradPath plan generation + share + saved-plans routes — task t09.

Three route families make the demo arc real (idea.md §2 journey A / §7):

- ``POST /api/plan`` (§4.5) — intake-shaped request -> resolve the college +
  top-match major rows (explicit ``cip_code``, else interest-token match:
  major-name first, then ``majors.category`` via the shared
  :mod:`services.fallbacks` keyword map, else the first major at that
  college) -> :func:`gradbuddy.get_plan` (live -> cached sample ->
  deterministic; never raises, co-branded link always present) ->
  :func:`services.planner.build_plan` with ``outcomes=`` fed cache-first by
  :func:`scorecard.fetch_outcomes` so ``projected_earnings_6yr`` comes from
  the tier-1 seeded outcome data -> optional LLM narrative
  (:func:`prompts.build_narrative_prompt` -> ``llm.chat(json_mode=True)`` ->
  ``validate_narrative_json``, one repair retry, then
  :func:`services.fallbacks.fallback_narrative`; numbers never come from the
  LLM, §5.2) -> persist with the narrative inside ``plan_json``.
  Response: ``{"plan": {...}, "gradbuddy_link": "..."}``.
- ``GET /api/share/{slug}`` (§4.6) — read-only share payload for the
  counselor/partner journey B (ShareView): full plan object + college/major
  names + co-branded link ("never broken"); zero LLM calls (§5.4). Unknown
  slug -> 404 ``share_not_found``.
- Saved-plans CRUD (§4.7-§4.10) — ``POST /api/saved-plans`` (201; label
  optional, defaults to the college name), ``GET /api/saved-plans`` (list
  via the ``list_saved_plans`` join: resolved names + plan figures),
  ``PUT /api/saved-plans/{saved_id}`` (relabel, 200),
  ``DELETE /api/saved-plans/{saved_id}`` (204, no body).

LLM-firewall guarantee (§5.4): every narrative call site is wrapped — vLLM
down means ``llm_used: false`` + the template narrative, never a 5xx. The
provenance flags ``llm_used`` and ``provenance.narrative_fallback`` ride in
EVERY plan response (POST /plan, GET /share, saved list) so the UI can stamp
"AI-written vs Template" honestly (idea.md tradeoffs narration). Domain
errors raise :class:`main.ApiError` (uniform
``{"error": {"code", "message"}}`` envelope). Endpoints are sync ``def`` so
FastAPI runs the blocking SQLite/LLM work in its threadpool (§10).

Import note: ``from main import ApiError`` relies on the documented entry
order (main.py defines ApiError before ``create_app()`` runs
``include_routers()``); the app is always built through main.
"""

from __future__ import annotations

import json
import re
from typing import Annotated

from fastapi import APIRouter, Body, Response
from pydantic import BaseModel, Field

import db
import gradbuddy
import llm
import prompts
import scorecard
from main import ApiError
from services import fallbacks
from services import planner
from services.explain import REPAIR_RETRY_MESSAGE

router = APIRouter()

# --- Request-body constants (t09 spec / §4.2 bounds) --------------------------

DEFAULT_BUDGET_PER_YEAR = 20000  # t09 spec: budget_per_year optional, default
BUDGET_MIN, BUDGET_MAX = 1000, 200000  # same range as the §4.2 intake budget
MAX_INTERESTS = 8
MAX_INTEREST_LEN = 60
MAX_PREFERENCES = 6
MAX_PREFERENCE_LEN = 40
MAX_LABEL = 80  # §4.7/§4.9 saved-plan label cap

# §8 slug format: ^[A-Za-z0-9_-]{6,16}$ (generated share slugs are exactly
# 8 chars). Enforced on GET /api/share/{slug} so arbitrarily long path
# segments 404 in the uniform envelope without an unbounded error echo.
SLUG_PATTERN = re.compile(r"[A-Za-z0-9_-]{6,16}")

# §10: the optional narrative is capped at a 20s timeout — the deterministic
# plan card never waits on vLLM longer than that before degrading honestly.
NARRATIVE_TIMEOUT = 20


# --- Response models ----------------------------------------------------------

class LineItem(BaseModel):
    """One financed-plan line item (§4.5): cost / grant / loan."""

    label: str
    amount: int | float | None
    kind: str


class Narrative(BaseModel):
    """The §5.2 narrative block — LLM prose around the deterministic figures,
    or the template fallback (identical shape either way, idea.md §4)."""

    headline: str
    why: str
    risks: list[str]


class StudentEcho(BaseModel):
    """The planner's student echo (interests/budget in -> plan out)."""

    intended_major: str | None = None
    cip_code: str | None = None
    college_id: int | None = None
    college_name: str | None = None
    budget_per_year: int | None = None


class PlanProvenance(BaseModel):
    """Honest-provenance flags on every plan response: what degraded and
    which earnings tier fired, plus which narrative path ran."""

    major_matched: bool = False
    budget_known: bool = False
    economics_known: bool = False
    earnings_source: str = "unknown"
    narrative_fallback: bool = False


class PlanObject(BaseModel):
    """The §4.5 plan object (deterministic totals + narrative + provenance).

    Field defaults keep stored-row reconstruction (GET /share, saved list)
    valid even if a ``plan_json`` payload is unreadable; generated plans
    always carry every field explicitly.
    """

    plan_id: str
    share_slug: str
    college_id: int | None = None
    college_name: str | None = None
    cip_code: str | None = None
    major_name: str | None = None
    student: StudentEcho = Field(default_factory=StudentEcho)
    budget_per_year: int | None = None
    gross_4yr: int | None = None
    grant_4yr: int | None = None
    net_4yr: int | None = None
    line_items: list[LineItem] = Field(default_factory=list)
    four_year_total_cost: int | float | None = None
    debt_load: int | float | None = None
    projected_earnings_6yr: int | float | None = None
    payback_ratio: float | None = None
    provenance: PlanProvenance = Field(default_factory=PlanProvenance)
    narrative: Narrative = Field(
        default_factory=lambda: Narrative(headline="", why="", risks=[])
    )
    source: str = "deterministic"
    co_branded_link: str | None = None
    llm_used: bool = False
    created_at: str = ""


class PlanResponse(BaseModel):
    """POST /api/plan 200 body (§4.5): plan object + co-branded link."""

    plan: PlanObject
    gradbuddy_link: str | None = None


class ShareResponse(BaseModel):
    """GET /api/share/{slug} 200 body (§4.6): full plan object + names."""

    plan: PlanObject
    college_name: str | None = None
    major_name: str | None = None
    gradbuddy_link: str | None = None


class SavedPlanRef(BaseModel):
    """POST/PUT /api/saved-plans body (§4.7/§4.9)."""

    saved_id: str
    plan_id: str
    label: str
    saved_at: str


class SavedPlanSummary(BaseModel):
    """One GET /api/saved-plans item (§4.8): label + saved_at + the plan
    summary (college_name/major_name resolved by the join, plus the full
    financed-plan figures parsed from ``plan_json``)."""

    saved_id: str
    label: str
    saved_at: str
    plan: PlanObject


class SavedPlansResponse(BaseModel):
    """GET /api/saved-plans 200 body (§4.8)."""

    saved_plans: list[SavedPlanSummary]


# --- Helpers -------------------------------------------------------------------

def _normalize_cip(code: str) -> str:
    """Tolerant CIP code: '4108' / 'cip4108' / '41.0801' -> 'CIP4108'.

    Mirrors the scorecard.py normalization so an explicit ``cip_code``
    override works however the caller spells it.
    """
    code = code.strip().upper()
    if code.startswith("CIP"):
        return code
    digits = "".join(ch for ch in code if ch.isdigit())
    return f"CIP{digits}" if digits else code


def _parse_plan_request(payload: dict) -> dict:
    """Validate the §4.5 request body -> normalized request fields.

    Rules (t09 spec): ``college_id`` required positive int; ``cip_code``
    optional non-empty string (normalized); ``interests`` optional list of
    1-8 strings <=60 chars; ``budget_per_year`` optional int in the §4.2
    range (default :data:`DEFAULT_BUDGET_PER_YEAR`); ``preferences``
    optional list of 0-6 strings <=40 chars. Bad shapes -> 422
    ``invalid_plan_request`` in the uniform envelope.
    """
    college_id = payload.get("college_id")
    if (
        isinstance(college_id, bool)
        or not isinstance(college_id, int)
        or college_id < 1
    ):
        raise ApiError(
            422, "invalid_plan_request",
            "college_id is required (positive integer)",
        )

    cip_code = payload.get("cip_code")
    if cip_code is not None:
        if not isinstance(cip_code, str) or not cip_code.strip():
            raise ApiError(
                422, "invalid_plan_request",
                "cip_code must be a non-empty string when given",
            )
        cip_code = _normalize_cip(cip_code)

    interests = payload.get("interests", [])
    if (
        not isinstance(interests, list)
        or len(interests) > MAX_INTERESTS
        or any(
            not isinstance(i, str) or not i.strip() or len(i) > MAX_INTEREST_LEN
            for i in interests
        )
    ):
        raise ApiError(
            422, "invalid_plan_request",
            f"interests must be a list of <= {MAX_INTERESTS} strings "
            f"each <= {MAX_INTEREST_LEN} chars",
        )
    interests = [i.strip() for i in interests]

    budget = payload.get("budget_per_year", DEFAULT_BUDGET_PER_YEAR)
    if (
        isinstance(budget, bool)
        or not isinstance(budget, int)
        or not BUDGET_MIN <= budget <= BUDGET_MAX
    ):
        raise ApiError(
            422, "invalid_plan_request",
            f"budget_per_year must be an integer {BUDGET_MIN}-{BUDGET_MAX}",
        )

    preferences = payload.get("preferences", [])
    if (
        not isinstance(preferences, list)
        or len(preferences) > MAX_PREFERENCES
        or any(
            not isinstance(p, str) or not p.strip()
            or len(p) > MAX_PREFERENCE_LEN
            for p in preferences
        )
    ):
        raise ApiError(
            422, "invalid_plan_request",
            f"preferences must be a list of <= {MAX_PREFERENCES} strings "
            f"each <= {MAX_PREFERENCE_LEN} chars",
        )
    preferences = [p.strip() for p in preferences]

    return {
        "college_id": college_id,
        "cip_code": cip_code,
        "intake": {
            "interests": interests,
            "budget_per_year": budget,
            "preferences": preferences,
        },
    }


def _resolve_major(
    conn, college_row: dict, cip_code: str | None, interests: list[str]
) -> dict | None:
    """Top-match major resolution (t09 spec), in priority order:

    1. explicit ``cip_code`` (404 ``major_not_found`` when unknown);
    2. interest-token match — a major whose NAME contains the token
       ('marine biology' -> Marine Biology and Marine Science), else the
       first candidate whose ``category`` matches an interest token mapped
       through :func:`services.fallbacks.interest_to_category` (the shared
       chat/form keyword map);
    3. otherwise the first major at that college — the college's outcome
       rows in cip order (deterministic), falling back to any seeded major
       when the college has no outcome rows yet.

    ``None`` only when the majors table is entirely empty — build_plan
    degrades gracefully in that case (provenance ``major_matched`` False).
    """
    if cip_code:
        row = db.get_major(conn, cip_code)
        if row is None:
            raise ApiError(
                404, "major_not_found", f"No major with cip_code '{cip_code}'"
            )
        return row

    college_id = college_row.get("id")
    candidates = [
        major
        for major in (
            db.get_major(conn, r["cip_code"])
            for r in db.list_major_outcomes(conn, college_id=college_id)
        )
        if major is not None
    ]
    if not candidates:  # no outcome rows yet: any seeded major will do
        candidates = db.list_majors(conn)
    if not candidates:
        return None

    # 2a. name match, interest order, candidates in deterministic cip order.
    for token in interests:
        needle = token.lower()
        for major in candidates:
            if needle in major["name"].lower():
                return major
    # 2b. category match via the shared keyword map.
    categories = []
    for token in interests:
        category = fallbacks.interest_to_category(token)
        if category and category not in categories:
            categories.append(category)
    for major in candidates:
        if major["category"] in categories:
            return major
    # 3. first major at the college (cip order).
    return candidates[0]


def _plan_from_row(row: dict) -> dict:
    """Stored plans row -> response plan object.

    ``plan_json`` carries the full generated plan (the planner re-serializes
    it with the narrative before persisting, t07 contract). On an unreadable
    payload the row's own columns seed a minimal-but-valid plan, and the two
    fields the share/saved views can never be without are guaranteed here:
    ``co_branded_link`` (the real partner site fallback) and ``narrative``
    (the template builder) — §4.6 "never broken". Works for both row shapes:
    the ``plans`` row (share) and the ``list_saved_plans`` join row.
    """
    try:
        plan = json.loads(row["plan_json"])
    except (TypeError, ValueError):
        plan = None
    if not isinstance(plan, dict):
        plan = {}
    plan.setdefault("plan_id", row.get("id") or row.get("plan_id"))
    plan.setdefault("share_slug", row.get("share_slug"))
    plan.setdefault("college_id", row.get("college_id"))
    plan.setdefault("cip_code", row.get("cip_code"))
    plan.setdefault("source", row.get("source"))
    plan.setdefault("llm_used", bool(row.get("llm_used", 0)))
    plan.setdefault("created_at", row.get("created_at"))
    if not plan.get("co_branded_link"):
        plan["co_branded_link"] = gradbuddy.FALLBACK_CO_BRANDED_LINK
    if not isinstance(plan.get("narrative"), dict):
        plan["narrative"] = fallbacks.fallback_narrative(plan)
    return plan


def _narrative(plan: dict) -> tuple[dict, bool]:
    """LLM narrative with exactly one repair retry; never raises.

    Attempt 1: :func:`prompts.build_narrative_prompt` through
    ``llm.chat(json_mode=True, timeout=NARRATIVE_TIMEOUT)`` +
    ``validate_narrative_json``. Attempt 2 (only when the first reply is
    schema-invalid OR the call raises): the same messages with
    :data:`REPAIR_RETRY_MESSAGE` appended (the shared repair turn). On LLM
    down or repeated schema failure: ``fallbacks.fallback_narrative``.
    Returns ``(narrative, llm_used)``.
    """
    messages = prompts.build_narrative_prompt(plan)
    for attempt in (messages, [*messages, REPAIR_RETRY_MESSAGE]):
        try:
            raw = llm.chat(attempt, json_mode=True, timeout=NARRATIVE_TIMEOUT)
        except Exception:
            continue  # vLLM down/hiccup: the repair retry gets one more shot
        ok, parsed = prompts.validate_narrative_json(raw)
        if ok:
            return parsed, True
    return fallbacks.fallback_narrative(plan), False


def _saved_ref(row: dict) -> dict:
    """A ``saved_plans`` row -> the §4.7/§4.9 response body."""
    return {
        "saved_id": row["id"],
        "plan_id": row["plan_id"],
        "label": row["label"],
        "saved_at": row["saved_at"],
    }


# --- Routes --------------------------------------------------------------------

@router.post("/plan", response_model=PlanResponse)
def create_plan(payload: dict = Body(...)) -> dict:
    """POST /api/plan — generate + persist one financed plan (§4.5).

    Deterministic totals are the source of truth (idea.md: comparison
    deltas, no hallucination); the GradBuddy result contributes line items
    and the co-branded link, and the LLM contributes prose only. The
    response plan carries ``provenance`` (including ``narrative_fallback``)
    and ``llm_used`` so the UI can narrate which path ran; the storage-only
    ``intake_json``/``plan_json`` columns are stripped from the wire shape.
    """
    request = _parse_plan_request(payload)
    intake = request["intake"]

    with db.connection() as conn:
        college = db.get_college(conn, request["college_id"])
        if college is None:
            raise ApiError(
                404, "college_not_found",
                f"No college with id {request['college_id']}",
            )
        major = _resolve_major(
            conn, college, request["cip_code"], intake["interests"]
        )

        # Cache-first partner call (never raises; link always present).
        gradbuddy_result = gradbuddy.get_plan(college, major, intake, conn=conn)

        # Tier-1 earnings input for build_plan: the matched pair's outcome
        # row via the scorecard cache-first fetcher (extracts -> live if a
        # key is configured -> seeded tables).
        if major is not None:
            outcome = scorecard.fetch_outcomes(
                college["id"], major["cip_code"], conn=conn
            )["outcome"]
            outcomes = [outcome] if outcome else []
        else:
            outcomes = []

        plan = planner.build_plan(
            college, major, intake,
            gradbuddy_result=gradbuddy_result,
            outcomes=outcomes,
        )

        # Optional narrative enrichment: numbers stay deterministic (§5.2).
        narrative, llm_used = _narrative(plan)
        plan["narrative"] = narrative
        plan["llm_used"] = int(llm_used)
        plan["provenance"]["narrative_fallback"] = not llm_used
        plan["plan_json"] = json.dumps(
            {
                k: v
                for k, v in plan.items()
                if k not in ("intake_json", "plan_json")
            },
            ensure_ascii=False,
        )
        planner.persist_plan(conn, plan)

    response_plan = {
        k: v for k, v in plan.items() if k not in ("intake_json", "plan_json")
    }
    response_plan["llm_used"] = bool(llm_used)
    return {
        "plan": response_plan,
        "gradbuddy_link": plan.get("co_branded_link"),
    }


@router.get("/share/{slug}", response_model=ShareResponse)
def get_share(slug: str) -> dict:
    """GET /api/share/{slug} — read-only shared-plan payload (§4.6).

    Journey B (counselor/partner opens the link): the full plan object +
    college/major names + the co-branded link, resolved by the 8-char
    ``share_slug`` token. Zero LLM calls (§5.4). Unknown slug -> 404
    ``share_not_found`` in the uniform envelope.

    A slug outside the §8 format ``^[A-Za-z0-9_-]{6,16}$`` can never match
    a generated token, so it 404s in the same envelope — and the error
    echo stays bounded even for arbitrarily long path segments.
    """
    if not SLUG_PATTERN.fullmatch(slug):
        raise ApiError(
            404, "share_not_found", f"No shared plan with slug '{slug[:16]}'"
        )
    with db.connection() as conn:
        row = db.get_plan_by_slug(conn, slug)
        if row is not None:
            plan = _plan_from_row(row)
            # Guarantee the names even for a degraded plan_json payload.
            if not plan.get("college_name"):
                college = db.get_college(conn, row["college_id"])
                if college:
                    plan["college_name"] = college["name"]
            if not plan.get("major_name") and row.get("cip_code"):
                major = db.get_major(conn, row["cip_code"])
                if major:
                    plan["major_name"] = major["name"]
    if row is None:
        raise ApiError(
            404, "share_not_found", f"No shared plan with slug '{slug}'"
        )
    return {
        "plan": plan,
        "college_name": plan.get("college_name"),
        "major_name": plan.get("major_name"),
        "gradbuddy_link": plan.get("co_branded_link"),
    }


@router.post("/saved-plans", response_model=SavedPlanRef, status_code=201)
def save_plan(payload: dict = Body(...)) -> dict:
    """POST /api/saved-plans — save a generated plan under a label (§4.7).

    Body ``{"plan_id": "uuid", "label": "..."}``; label optional (defaults
    to the plan's college name) and capped at :data:`MAX_LABEL` chars.
    Unknown plan_id -> 404 ``plan_not_found``; bad label -> 422
    ``invalid_label``. 201 body: ``{saved_id, plan_id, label, saved_at}``.
    """
    plan_id = payload.get("plan_id")
    if not isinstance(plan_id, str) or not plan_id.strip():
        raise ApiError(
            422, "invalid_plan_request", "plan_id is required (string)"
        )
    plan_id = plan_id.strip()

    label = payload.get("label")
    if label is not None and not isinstance(label, str):
        raise ApiError(422, "invalid_label", "label must be a string")
    label = (label or "").strip()
    if len(label) > MAX_LABEL:
        raise ApiError(
            422, "invalid_label", f"label must be <= {MAX_LABEL} chars"
        )

    with db.connection() as conn:
        plan_row = db.get_plan(conn, plan_id)
        if plan_row is None:
            raise ApiError(
                404, "plan_not_found", f"No plan with id '{plan_id}'"
            )
        if not label:  # optional label -> default to the college name
            college = db.get_college(conn, plan_row["college_id"])
            label = (
                college["name"]
                if college and college.get("name")
                else "Saved plan"
            )[:MAX_LABEL]
        row = db.insert_saved_plan(conn, plan_id=plan_id, label=label)
    return _saved_ref(row)


@router.get("/saved-plans", response_model=SavedPlansResponse)
def list_saved() -> dict:
    """GET /api/saved-plans — saved-plan list (§4.8).

    One item per saved plan via the ``list_saved_plans`` join:
    ``{saved_id, label, saved_at, plan}`` where ``plan`` is the stored
    plan_json with the join-resolved ``college_name``/``major_name``
    winning — the §4.8 summary keys (college_name, major_name,
    four_year_total_cost, debt_load, share_slug) are all inside it.
    """
    with db.connection() as conn:
        rows = db.list_saved_plans(conn)
    items = []
    for row in rows:
        plan = _plan_from_row(row)
        if row.get("college_name"):
            plan["college_name"] = row["college_name"]
        if row.get("major_name"):
            plan["major_name"] = row["major_name"]
        items.append({
            "saved_id": row["saved_id"],
            "label": row["label"],
            "saved_at": row["saved_at"],
            "plan": plan,
        })
    return {"saved_plans": items}


@router.put("/saved-plans/{saved_id}", response_model=SavedPlanRef)
def update_saved(saved_id: str, payload: dict = Body(...)) -> dict:
    """PUT /api/saved-plans/{saved_id} — relabel a saved plan (§4.9).

    Body ``{"label": "..."}`` (required, <= :data:`MAX_LABEL` chars; bad
    label -> 422 ``invalid_label``). Unknown saved_id -> 404
    ``saved_not_found``. 200 body: the updated
    ``{saved_id, plan_id, label, saved_at}`` row.
    """
    label = payload.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ApiError(
            422, "invalid_label", "label is required (non-empty string)"
        )
    label = label.strip()
    if len(label) > MAX_LABEL:
        raise ApiError(
            422, "invalid_label", f"label must be <= {MAX_LABEL} chars"
        )
    with db.connection() as conn:
        row = db.update_saved_plan(conn, saved_id, label=label)
    if row is None:
        raise ApiError(
            404, "saved_not_found", f"No saved plan with id '{saved_id}'"
        )
    return _saved_ref(row)


@router.delete("/saved-plans/{saved_id}", status_code=204)
def delete_saved(saved_id: str) -> Response:
    """DELETE /api/saved-plans/{saved_id} — remove a saved plan (§4.10).

    204 with no body; unknown saved_id -> 404 ``saved_not_found``.
    """
    with db.connection() as conn:
        deleted = db.delete_saved_plan(conn, saved_id)
    if not deleted:
        raise ApiError(
            404, "saved_not_found", f"No saved plan with id '{saved_id}'"
        )
    return Response(status_code=204)