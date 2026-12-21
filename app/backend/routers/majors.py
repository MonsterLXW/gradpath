"""GradPath majors exploration + colleges search routes — task t10.

Two zero-LLM read routes feed MajorsView (t13) and PlanCard (t14):

- ``GET /api/majors`` (architecture.md §4.3) — interest-token exploration.
  Query params (all optional, all strings parsed by hand so bad params
  raise the §4.3 ``invalid_params`` code): ``interests`` (comma-separated
  tokens — each mapped to a majors category through the SHARED
  :func:`services.fallbacks.interest_to_category` keyword map so the chat
  and form intake paths agree), ``budget_per_year`` (int 500..500000;
  annotates ``budget_fit`` on every college row WITHOUT filtering rows
  out), ``category`` (canonical filter), ``cip_code`` (single-major
  lookup, tolerant normalization; unknown -> 404 ``major_not_found``),
  ``limit`` (colleges per major, default 6). Majors are ranked by
  (name matches, category coverage, cip_code); within a major, colleges
  are ordered budget-fit-first (when a budget is given) then by name.
  A major with no outcome rows still returns colleges from the colleges
  table with null earnings (graceful, never a 500).
- ``GET /api/colleges`` (architecture.md §4.4) — search/list for the
  form-path browse surface: ``q`` (case-insensitive substring on
  name/city/state), ``state`` (2-letter), ``control``, ``level``,
  ``limit`` (default 20, max 100).

Cache-first on both routes (§4.3/§7): the Scorecard dimension comes from
:mod:`scorecard` (extract cache -> live refresh on cache miss when a key
is configured -> seeded tables, which warm the cache). The fetchers never
raise on upstream failure; the honest tier ("live" | "cached" | "seeded")
is stamped as ``provenance`` on every response. Zero LLM calls anywhere
(§5.4) — these routes serve deterministic data bars (idea.md §2 journey
A step 2: real Scorecard cost/graduation/earnings figures per college).
Domain errors raise :class:`main.ApiError` (uniform
``{"error": {"code", "message"}}`` envelope). Endpoints are sync ``def``
so FastAPI runs the blocking SQLite work in its threadpool (§10).

Import note: ``from main import ApiError`` relies on the documented entry
order (main.py defines ApiError before ``create_app()`` runs
``include_routers()``); the app is always built through main.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

import db
import scorecard
from main import ApiError
from services import fallbacks

router = APIRouter()

# --- Query-param constants (t10 spec / §4.2 bounds) ---------------------------

# Sane annual-budget range for the exploration annotation (§4.3 errors).
BUDGET_MIN, BUDGET_MAX = 500, 500000
# Colleges per major on /api/majors: default 6 (t10 spec), bounds 1..50.
DEFAULT_COLLEGES_PER_MAJOR = 6
MAJORS_LIMIT_MIN, MAJORS_LIMIT_MAX = 1, 50
# /api/colleges page size (t10 spec: default 20, max 100).
DEFAULT_COLLEGE_LIMIT = 20
MAX_COLLEGE_LIMIT = 100
# Interest tokens echo the §4.2 intake caps (chat and form paths agree).
MAX_INTERESTS = 8
MAX_INTEREST_LEN = 60

# Scan bounds for candidate selection (the curated fixture is 44 majors /
# 33 colleges; these only bound the SQLite scan on larger tables).
MAX_CANDIDATE_MAJORS = 500
COLLEGE_SCAN_LIMIT = 500

# §3 college vocabulary — the control/level filter allowlists.
CONTROL_VALUES = ("Public", "Private nonprofit", "Private for-profit")
LEVEL_VALUES = ("2-year", "4-year")

# Case-insensitive category lookup for the ``category`` filter.
_CATEGORY_LOOKUP = {c.lower(): c for c in fallbacks.CANONICAL_CATEGORIES}


# --- Response models (§4.3 / §4.4 wire shapes) --------------------------------

class MajorCollegeRow(BaseModel):
    """One college inside a major section (§4.3): the Scorecard data-bar
    figures (cost / graduation / earnings) + the budget_fit annotation
    (null when no budget was given — annotation, never filtering)."""

    college_id: int | None
    name: str | None
    city: str | None
    state: str | None
    control: str | None
    level: str | None
    sticker_price: int | float | None
    avg_net_price: int | float | None
    grad_rate_pct: int | float | None
    median_debt: int | float | None
    median_earnings: int | float | None
    major_median_debt: int | float | None
    graduates: int | None
    budget_fit: bool | None


class MajorEntry(BaseModel):
    """One candidate major (§4.3): identity + its college data-bar rows."""

    cip_code: str
    name: str
    category: str
    colleges: list[MajorCollegeRow] = Field(default_factory=list)


class MajorsResponse(BaseModel):
    """GET /api/majors 200 body (§4.3) + the honest provenance stamp."""

    majors: list[MajorEntry]
    total: int
    provenance: str


class CollegeSearchRow(BaseModel):
    """One college row (§4.4, "same row shape as 4.3 minus major fields"):
    the fields MajorsView/PlanCard need for browse + select."""

    id: int | None
    name: str | None
    city: str | None
    state: str | None
    control: str | None
    level: str | None
    sticker_price: int | float | None
    avg_net_price: int | float | None
    grad_rate_pct: int | float | None
    median_debt: int | float | None


class CollegesResponse(BaseModel):
    """GET /api/colleges 200 body (§4.4) + the honest provenance stamp."""

    colleges: list[CollegeSearchRow]
    total: int
    provenance: str


# --- Param parsing helpers (bad params -> 422 invalid_params envelope) --------

def _parse_int_param(
    name: str, raw: str | None, lo: int, hi: int
) -> int | None:
    """Optional int query param: strip, tolerate ``$``/commas, enforce
    ``lo..hi``. Absent/blank -> None; bad -> 422 ``invalid_params``."""
    if raw is None:
        return None
    text = raw.strip().replace("$", "").replace(",", "")
    if not text:
        return None
    try:
        value = int(text)
    except ValueError:
        raise ApiError(
            422, "invalid_params", f"{name} must be an integer"
        ) from None
    if not lo <= value <= hi:
        raise ApiError(
            422, "invalid_params", f"{name} must be between {lo} and {hi}"
        )
    return value


def _parse_interests(raw: str | None) -> list[str]:
    """Comma-separated interest tokens (t10 spec); blank tokens dropped.
    ``None``/empty-after-trim -> [] (no category filter — all categories
    show, per the :func:`services.fallbacks.interest_to_category`
    contract). Caps echo §4.2: <= 8 tokens, each <= 60 chars."""
    if raw is None:
        return []
    tokens = [t.strip() for t in raw.split(",") if t.strip()]
    if not tokens:
        return []
    if len(tokens) > MAX_INTERESTS:
        raise ApiError(
            422, "invalid_params",
            f"interests must be at most {MAX_INTERESTS} comma-separated tokens",
        )
    if any(len(t) > MAX_INTEREST_LEN for t in tokens):
        raise ApiError(
            422, "invalid_params",
            f"each interest token must be at most {MAX_INTEREST_LEN} chars",
        )
    return tokens


def _parse_category(raw: str | None) -> str | None:
    """Canonical category filter (case-insensitive); unknown -> 422."""
    if raw is None:
        return None
    value = raw.strip()
    if not value:
        return None
    canonical = _CATEGORY_LOOKUP.get(value.lower())
    if canonical is None:
        raise ApiError(
            422, "invalid_params",
            "category must be one of: " + ", ".join(fallbacks.CANONICAL_CATEGORIES),
        )
    return canonical


def _normalize_cip(code: str) -> str:
    """Tolerant CIP normalization mirroring scorecard.py/plans.py:
    '4108' / 'cip4108' -> 'CIP4108' (the majors-table key style)."""
    code = code.strip().upper()
    if code.startswith("CIP"):
        return code
    digits = "".join(ch for ch in code if ch.isdigit())
    return f"CIP{digits}" if digits else code


def _parse_state(raw: str | None) -> str | None:
    """2-letter postal-code filter (t10 spec); bad -> 422."""
    if raw is None:
        return None
    value = raw.strip()
    if not value:
        return None
    if len(value) != 2 or not value.isalpha():
        raise ApiError(
            422, "invalid_params",
            "state must be a 2-letter postal code (e.g. FL)",
        )
    return value.upper()


def _parse_choice(name: str, raw: str | None, choices: tuple[str, ...]) -> str | None:
    """Case-insensitive allowlist filter (control/level); bad -> 422."""
    if raw is None:
        return None
    value = raw.strip()
    if not value:
        return None
    canonical = {c.lower(): c for c in choices}.get(value.lower())
    if canonical is None:
        raise ApiError(
            422, "invalid_params",
            f"{name} must be one of: " + ", ".join(choices),
        )
    return canonical


# --- Payload shaping helpers ---------------------------------------------------

def _rank_majors(majors: list[dict], tokens: list[str]) -> list[dict]:
    """Deterministic major ranking (t10 spec): rank by (number of matched
    interests, category coverage). A token 'matches' a major by NAME
    substring (strongest signal, e.g. 'marine biology' -> Marine Biology
    and Marine Science) or by CATEGORY via the shared keyword map
    (:func:`services.fallbacks.interest_to_category`). Sort order:
    name hits desc, category hits desc, cip_code asc (deterministic
    tiebreak). No tokens (or nothing matched) -> the curated
    ``db.list_majors`` order (category, name) — all categories show."""
    if not tokens:
        return majors
    token_categories = {
        t: fallbacks.interest_to_category(t) for t in tokens
    }
    scored = []
    for major in majors:
        lowered_name = major["name"].lower()
        name_hits = sum(1 for t in tokens if t.lower() in lowered_name)
        category_hits = sum(
            1 for t in tokens
            if token_categories[t] is not None
            and token_categories[t] == major["category"]
        )
        scored.append((major, name_hits, category_hits))
    matched = [s for s in scored if s[1] + s[2] > 0]
    if not matched:
        return majors  # nothing matched: show all categories
    matched.sort(key=lambda s: (-s[1], -s[2], s[0]["cip_code"]))
    return [s[0] for s in matched]


def _major_college_row(row: dict, budget: int | None) -> dict:
    """One join row (:func:`db.list_major_college_rows`) or plain college
    row (graceful no-outcomes path) -> the §4.3 college wire shape.
    ``budget_fit`` is the SQL CASE result when the join produced it;
    otherwise it is computed here (None-safe: unknown price or no budget
    -> null — annotation only, rows are never filtered out)."""
    net = row.get("avg_net_price")
    fit = row.get("budget_fit")
    if fit is None and budget is not None and net is not None:
        fit = net <= budget
    return {
        "college_id": row.get("college_id", row.get("id")),
        "name": row.get("college_name") or row.get("name"),
        "city": row.get("city"),
        "state": row.get("state"),
        "control": row.get("control"),
        "level": row.get("level"),
        "sticker_price": row.get("sticker_price"),
        "avg_net_price": net,
        "grad_rate_pct": row.get("grad_rate_pct"),
        "median_debt": row.get("median_debt"),
        "median_earnings": row.get("median_earnings"),
        "major_median_debt": row.get("major_median_debt"),
        "graduates": row.get("graduates"),
        "budget_fit": None if fit is None else bool(fit),
    }


def _major_colleges(
    conn, major: dict, budget: int | None, limit: int
) -> list[dict]:
    """College data-bar rows for one major (t10 spec).

    Join path: ``majors -> major_outcomes -> colleges`` via
    :func:`db.list_major_college_rows` (annotates ``budget_fit`` when a
    budget is given, without filtering). Graceful path: a major with no
    outcome rows still returns colleges from the colleges table with null
    earnings — never a 500. Ordering (§4.3 "rank ... budget fit"): when
    a budget is given, fitting colleges sort first (then name);
    otherwise deterministic name order. Capped at ``limit``."""
    rows = db.list_major_college_rows(
        conn, cip_code=major["cip_code"], budget_per_year=budget,
        limit=COLLEGE_SCAN_LIMIT,
    )
    if not rows:  # no outcome rows for this major: colleges table, nulls
        rows = db.list_colleges(conn, limit=COLLEGE_SCAN_LIMIT)
    shaped = [_major_college_row(r, budget) for r in rows]
    shaped.sort(key=lambda r: (0 if r["budget_fit"] else 1, r["name"] or ""))
    return shaped[:limit]


def _college_search_row(row: dict) -> dict:
    """A fetch_colleges row -> the §4.4 wire shape (college fields only,
    major fields removed; ``provenance`` rides the response envelope)."""
    return {
        "id": row.get("id"),
        "name": row.get("name"),
        "city": row.get("city"),
        "state": row.get("state"),
        "control": row.get("control"),
        "level": row.get("level"),
        "sticker_price": row.get("sticker_price"),
        "avg_net_price": row.get("avg_net_price"),
        "grad_rate_pct": row.get("grad_rate_pct"),
        "median_debt": row.get("median_debt"),
    }


def _matches_q(row: dict, q: str | None) -> bool:
    """Case-insensitive substring match on name / city / state (t10
    spec extends the §4.4 name LIKE to city + state)."""
    if not q:
        return True
    needle = q.lower()
    return any(
        needle in str(row.get(field) or "").lower()
        for field in ("name", "city", "state")
    )


# --- Routes --------------------------------------------------------------------

@router.get("/majors", response_model=MajorsResponse)
def explore_majors(
    interests: str | None = None,
    interest: str | None = None,
    budget_per_year: str | None = None,
    category: str | None = None,
    cip_code: str | None = None,
    limit: str | None = None,
) -> dict:
    """GET /api/majors — candidate majors with Scorecard data-bar figures.

    All query params are optional strings parsed by hand (so bad values
    raise the §4.3 ``invalid_params`` code in the uniform envelope):

    - ``interests`` — comma-separated tokens (<= 8, each <= 60 chars,
      echoing the §4.2 intake caps). ``interest`` is accepted as a
      singular alias (same parsing) so single-interest callers work
      however they spell it. Each token maps to a majors category
      via the SHARED :func:`services.fallbacks.interest_to_category`
      keyword map, so the chat and form intake paths agree. Majors are
      ranked by (name matches, category coverage, cip_code); a major with
      no outcome rows still returns colleges with null earnings.
    - ``budget_per_year`` — int 500..500000. Annotates ``budget_fit``
      (``avg_net_price <= budget``) on every college row WITHOUT
      filtering rows out; colleges are ordered fit-first then name.
    - ``category`` — canonical category filter (case-insensitive).
    - ``cip_code`` — single-major lookup (tolerant normalization);
      unknown code -> 404 ``major_not_found``.
    - ``limit`` — colleges per major, 1..50, default 6.

    Cache-first (§4.3/§7): the majors dimension goes through
    :func:`scorecard.fetch_majors` (extract cache -> live on cache miss
    with a key present -> seeded tables, warming the cache); the joined
    payload always reads SQLite. Zero LLM calls (§5.4). Response:
    ``{"majors": [...], "total": N, "provenance": tier}``.
    """
    tokens = _parse_interests(interests or interest)  # singular alias ok
    budget = _parse_int_param("budget_per_year", budget_per_year, BUDGET_MIN, BUDGET_MAX)
    category = _parse_category(category)
    cip = _normalize_cip(cip_code) if cip_code and cip_code.strip() else None
    per_major = (
        _parse_int_param("limit", limit, MAJORS_LIMIT_MIN, MAJORS_LIMIT_MAX)
        or DEFAULT_COLLEGES_PER_MAJOR
    )

    with db.connection() as conn:
        # Cache-first majors dimension: never raises on upstream failure;
        # the honest tier stamps the response (live | cached | seeded).
        provenance = scorecard.fetch_majors(conn=conn)["provenance"]

        if cip is not None:
            major = db.get_major(conn, cip)
            if major is None:
                raise ApiError(
                    404, "major_not_found", f"No major with cip_code '{cip}'"
                )
            candidates = [major]
        else:
            candidates = db.list_majors(
                conn, category=category, limit=MAX_CANDIDATE_MAJORS
            )
        candidates = _rank_majors(candidates, tokens)

        majors_payload = [
            {
                "cip_code": major["cip_code"],
                "name": major["name"],
                "category": major["category"],
                "colleges": _major_colleges(conn, major, budget, per_major),
            }
            for major in candidates
        ]
    return {
        "majors": majors_payload,
        "total": len(majors_payload),
        "provenance": provenance,
    }


@router.get("/colleges", response_model=CollegesResponse)
def search_colleges(
    q: str | None = None,
    state: str | None = None,
    control: str | None = None,
    level: str | None = None,
    limit: str | None = None,
) -> dict:
    """GET /api/colleges — search/list over the cache-first college data.

    All query params are optional (bad values -> 422 ``invalid_params``):

    - ``q`` — case-insensitive substring on name / city / state;
    - ``state`` — 2-letter postal code (case-insensitive);
    - ``control`` — Public | Private nonprofit | Private for-profit;
    - ``level`` — 2-year | 4-year;
    - ``limit`` — page size, 1..100, default 20.

    Cache-first (§4.4): :func:`scorecard.fetch_colleges` serves the
    institution rows (extract cache -> live on cache miss with a key
    present -> seeded tables, warming the cache); filtering/sorting is
    pure Python over those rows, deterministic by name. Never calls the
    LLM (§5.4). Response: ``{"colleges": [...], "total": N,
    "provenance": tier}`` with the §4.4 row shape (college fields only).
    """
    query = q.strip() if q and q.strip() else None
    state = _parse_state(state)
    control = _parse_choice("control", control, CONTROL_VALUES)
    level = _parse_choice("level", level, LEVEL_VALUES)
    page = (
        _parse_int_param("limit", limit, 1, MAX_COLLEGE_LIMIT)
        or DEFAULT_COLLEGE_LIMIT
    )

    with db.connection() as conn:
        # Cache-first institution rows (never raises; honest tier stamp).
        result = scorecard.fetch_colleges(conn=conn, limit=MAX_COLLEGE_LIMIT)
    rows = result["colleges"]
    provenance = result["provenance"]

    matched = [
        row for row in rows
        if _matches_q(row, query)
        and (state is None or (row.get("state") or "").upper() == state)
        and (
            control is None
            or (row.get("control") or "").lower() == control.lower()
        )
        and (
            level is None
            or (row.get("level") or "").lower() == level.lower()
        )
    ]
    matched.sort(key=lambda row: row.get("name") or "")  # deterministic order
    colleges = [_college_search_row(row) for row in matched[:page]]
    return {
        "colleges": colleges,
        "total": len(colleges),
        "provenance": provenance,
    }