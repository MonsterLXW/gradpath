"""GradPath GradBuddy Plan API client — task t06 (plan/architecture.md §4.5).

Sends the student's costs / grants / loan options to the GradBuddy Plan
API (uat.gradbuddy.io/developers) and receives a financed plan plus the
co-branded partner link. Cache-first with the t05 sample plan as the
offline fallback (idea.md §6 risk 1 — "GradBuddy API access gating"):

  1. **gradbuddy_live** — key present (explicit ``api_key`` arg, else env
     ``GRADBUDDY_API_KEY``; unset/empty/.env.example placeholders count as
     "no key"): POST ``{GRADBUDDY_API_URL}`` (default
     https://uat.gradbuddy.io/api/plan — exact path confirmed at
     integration, env-configurable per the state.json constraint) with
     ``timeout=15``, Bearer auth. A 200 whose body carries ``plan`` (dict)
     and a non-empty ``co_branded_link`` (str) is returned verbatim.
  2. **gradbuddy_cached** — no key, or any upstream failure (exception,
     non-200, malformed body): load the sample plan response from
     (a) the ``cached_sample`` argument, else (b) the ``scorecard_extracts``
     row ``gradbuddy:sample_plan`` written by seed.py, else (c)
     ``seed_data/sample_plan.json`` — and RE-RENDER it for the given
     college/major/intake with the architecture §4.5 deterministic math
     (gross = sticker*4; grant aid = (sticker-net)*4; net_4yr = net*4;
     debt = max(0, net_4yr - budget*4); payback = net_4yr/earnings,
     zero-guarded). The sample's ``projected_earnings_6yr`` is reused as
     the cached earnings baseline — services/planner.py (t07) keeps the
     deterministic totals as the source of truth for comparison math and
     overrides earnings from live major_outcomes.
  3. **deterministic** — no sample anywhere: an empty-but-valid plan
     skeleton (every §4.5 plan key present; planner.py fills the figures).

``get_plan`` NEVER raises on upstream failure, and ``co_branded_link`` is
present in EVERY response — the live URL when available, the cached
sample's link when re-rendering, and :data:`FALLBACK_CO_BRANDED_LINK`
(the real GradBuddy partner site) for the deterministic skeleton — so the
UI never breaks (design-brief system-honesty stamps).

Env-configurable at call time (never hardcoded):
  GRADBUDDY_API_KEY  optional; absent/placeholder => cached path, zero HTTP
  GRADBUDDY_API_URL  default https://uat.gradbuddy.io/api/plan
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import requests

import db

BACKEND_DIR = Path(__file__).resolve().parent

DEFAULT_GRADBUDDY_API_URL = "https://uat.gradbuddy.io/api/plan"
DEFAULT_TIMEOUT = 15  # same budget as the Scorecard client

# The co-branded partner link for the deterministic skeleton: the real
# GradBuddy site (idea.md §5 — verified real). Live/cached responses carry
# their own link; this only guarantees "never breaks" when no sample exists.
FALLBACK_CO_BRANDED_LINK = "https://www.gradbuddy.io"

# seed.py caches the sample plan under this extract key (t05).
SAMPLE_PLAN_CACHE_KEY = "gradbuddy:sample_plan"
SAMPLE_PLAN_FILE = BACKEND_DIR / "seed_data" / "sample_plan.json"

# .env.example placeholder values — treated as "no key" (zero HTTP calls).
PLACEHOLDER_KEYS = frozenset({"your-gradbuddy-key", "changeme", "your-api-key"})


def _api_url() -> str:
    """Live Plan API endpoint (env-overridable at call time)."""
    return (os.environ.get("GRADBUDDY_API_URL") or DEFAULT_GRADBUDDY_API_URL).rstrip("/")


def _resolve_api_key(explicit: str | None) -> str | None:
    """Explicit key wins; else env GRADBUDDY_API_KEY.

    ``None``/empty/placeholder values mean "no key" -> the cached/deterministic
    paths run with zero HTTP calls.
    """
    if explicit is not None:
        explicit = explicit.strip()
        return explicit or None
    key = (os.environ.get("GRADBUDDY_API_KEY") or "").strip()
    if not key or key.lower() in PLACEHOLDER_KEYS:
        return None
    return key


@contextmanager
def _maybe_conn(conn: sqlite3.Connection | None, db_path: str | None) -> Iterator[sqlite3.Connection]:
    """Use the caller's connection when given, else open a committed one.

    Mirrors db.py's ownership convention: a passed ``conn`` is never
    committed or closed here (the caller owns the transaction).
    """
    if conn is not None:
        yield conn
    else:
        with db.connection(db_path) as owned:
            yield owned


def _college_id(college_row: dict) -> Any:
    """Tolerate both the §3 column name (``id``) and the §4.3 API shape."""
    return college_row.get("id") if college_row.get("id") is not None \
        else college_row.get("college_id")


def _headers(api_key: str) -> dict:
    """JSON + Bearer auth (assumed scheme; confirmed at integration)."""
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }


def _plan_request(college_row: dict, major_row: dict, intake: dict) -> dict:
    """The POST body: student costs / grants / loan options (t06 spec).

    ``grants.estimated_annual_grant_aid`` is derived from the college's own
    economics (sticker - avg net price) so the live API receives a complete
    cost picture even though GradPath computes the deterministic totals
    itself (services/planner.py stays the source of truth).
    """
    sticker = college_row.get("sticker_price")
    net = college_row.get("avg_net_price")
    grant_aid = (
        max(0, int(sticker) - int(net))
        if sticker is not None and net is not None
        else None
    )
    return {
        "college": {
            "id": _college_id(college_row),
            "name": college_row.get("name"),
            "state": college_row.get("state"),
        },
        "major": {
            "cip_code": major_row.get("cip_code"),
            "name": major_row.get("name"),
            "category": major_row.get("category"),
        },
        "costs": {"sticker_price": sticker, "avg_net_price": net},
        "grants": {"estimated_annual_grant_aid": grant_aid},
        "loan_options": {"budget_per_year": intake.get("budget_per_year")},
        "interests": intake.get("interests") or [],
        "preferences": intake.get("preferences") or [],
    }


def _try_live_plan(api_key: str, college_row: dict, major_row: dict, intake: dict) -> dict | None:
    """POST the Plan API; None on any failure (caller degrades, never raises).

    A 200 is only "live" when the body carries ``plan`` (dict) and a
    non-empty ``co_branded_link`` (str) — anything else is a malformed
    upstream response and falls through to the cached tier.
    """
    try:
        resp = requests.post(
            _api_url(),
            json=_plan_request(college_row, major_row, intake),
            headers=_headers(api_key),
            timeout=DEFAULT_TIMEOUT,
        )
        if getattr(resp, "status_code", 200) != 200:
            return None
        payload = resp.json()
    except Exception:
        return None  # degrade: the product never hard-fails (§8)
    if not isinstance(payload, dict):
        return None
    plan = payload.get("plan")
    link = payload.get("co_branded_link")
    if not isinstance(plan, dict) or not isinstance(link, str) or not link.strip():
        return None
    return {"plan": plan, "co_branded_link": link}


def _load_sample(
    cached_sample: dict | None,
    conn: sqlite3.Connection | None,
    db_path: str | None,
) -> dict | None:
    """The sample GradBuddy response, best source first.

    (a) ``cached_sample`` argument, (b) the ``gradbuddy:sample_plan``
    extract row (seed.py), (c) ``seed_data/sample_plan.json``. A source
    counts only when it carries a ``plan`` object; unreadable/missing
    sources are skipped, never raised.
    """
    if isinstance(cached_sample, dict) and isinstance(cached_sample.get("plan"), dict):
        return cached_sample
    with _maybe_conn(conn, db_path) as c:
        row = db.get_extract(c, SAMPLE_PLAN_CACHE_KEY)
        if row:
            try:
                payload = json.loads(row["payload"])
            except (TypeError, ValueError):
                payload = None
            if isinstance(payload, dict) and isinstance(payload.get("plan"), dict):
                return payload
    try:
        payload = json.loads(SAMPLE_PLAN_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(payload, dict) and isinstance(payload.get("plan"), dict):
        return payload
    return None


def _rerender(sample: dict, college_row: dict, major_row: dict, intake: dict) -> dict:
    """Re-render the cached sample plan for the given college (§4.5 math).

    The student echo is updated from the inputs; line items and totals are
    recomputed with the architecture §4.5 deterministic formulas so the
    cached path is internally consistent even standalone:
    gross_4yr = sticker*4; grant_4yr = (sticker-net)*4 (shown negative);
    four_year_total_cost = net_4yr; debt_load = max(0, net_4yr -
    budget*4); payback_ratio = round(net_4yr/earnings, 2) with the sample's
    cached ``projected_earnings_6yr`` as the earnings baseline (zero/None
    -> payback None). When the college economics are missing, the sample's
    curated figures are kept and only the student echo updates.
    """
    plan = dict(sample.get("plan") or {})
    student = dict(plan.get("student") or {})
    budget = intake.get("budget_per_year")
    cid = _college_id(college_row)
    student.update({
        "intended_major": major_row.get("name") or student.get("intended_major"),
        "cip_code": major_row.get("cip_code") or student.get("cip_code"),
        "college_id": cid if cid is not None else student.get("college_id"),
        "college_name": college_row.get("name") or student.get("college_name"),
        "budget_per_year": budget if budget is not None else student.get("budget_per_year"),
    })

    sticker = college_row.get("sticker_price")
    net = college_row.get("avg_net_price")
    if sticker is not None and net is not None:
        gross_4yr = int(sticker) * 4
        grant_4yr = max(0, int(sticker) - int(net)) * 4
        net_4yr = int(net) * 4
        budget_val = int(student.get("budget_per_year") or 0)
        debt_load = max(0, net_4yr - budget_val * 4)
        earnings = plan.get("projected_earnings_6yr")
        payback = round(net_4yr / earnings, 2) if earnings else None
        plan.update({
            "student": student,
            "line_items": [
                {"label": "Tuition & fees (4 yr)", "amount": gross_4yr, "kind": "cost"},
                {"label": "Average grant aid (4 yr)", "amount": -grant_4yr, "kind": "grant"},
                {"label": "Loans needed vs budget", "amount": debt_load, "kind": "loan"},
            ],
            "four_year_total_cost": net_4yr,
            "projected_earnings_6yr": earnings,
            "debt_load": debt_load,
            "payback_ratio": payback,
        })
    else:
        plan["student"] = student  # economics unknown: keep the sample's figures
    return plan


def _skeleton(college_row: dict, major_row: dict, intake: dict) -> dict:
    """Empty-but-valid plan skeleton for services/planner.py to fill.

    Every §4.5 plan key is present; the figures are None and the planner
    computes them (deterministic totals stay the source of truth).
    """
    return {
        "student": {
            "intended_major": major_row.get("name"),
            "cip_code": major_row.get("cip_code"),
            "college_id": _college_id(college_row),
            "college_name": college_row.get("name"),
            "budget_per_year": intake.get("budget_per_year"),
        },
        "line_items": [],
        "four_year_total_cost": None,
        "projected_earnings_6yr": None,
        "debt_load": None,
        "payback_ratio": None,
    }


def get_plan(
    college_row: dict,
    major_row: dict,
    intake: dict,
    api_key: str | None = None,
    cached_sample: dict | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """One financed-plan request (architecture.md §4.5 inputs).

    Args:
      college_row: a ``colleges`` table row (id, name, sticker_price,
        avg_net_price, ...); the §4.3 API shape (college_id) is tolerated.
      major_row: a ``majors`` table row (cip_code, name, category).
      intake: the §4.2 intake result (interests, budget_per_year,
        preferences); None/missing keys are tolerated.
      api_key: explicit GradBuddy key; None -> env GRADBUDDY_API_KEY
        (unset/placeholder => cached path, zero HTTP calls).
      cached_sample: optional pre-loaded sample response (skips the
        extract/file lookups).
      conn / db_path: where to look up the ``gradbuddy:sample_plan``
        extract; conn wins, else db_path opens its own committed
        connection (None -> the default db path).

    Returns ``{"plan": {...}, "co_branded_link": "...", "source":
    "gradbuddy_live"|"gradbuddy_cached"|"deterministic"}`` — never raises
    on upstream failure; ``co_branded_link`` is always present.
    """
    college_row = college_row or {}
    major_row = major_row or {}
    intake = intake or {}

    key = _resolve_api_key(api_key)
    if key is not None:
        live = _try_live_plan(key, college_row, major_row, intake)
        if live is not None:
            return {
                "plan": live["plan"],
                "co_branded_link": live["co_branded_link"],
                "source": "gradbuddy_live",
            }

    sample = _load_sample(cached_sample, conn, db_path)
    if sample is not None:
        return {
            "plan": _rerender(sample, college_row, major_row, intake),
            "co_branded_link": sample.get("co_branded_link") or FALLBACK_CO_BRANDED_LINK,
            "source": "gradbuddy_cached",
        }

    return {
        "plan": _skeleton(college_row, major_row, intake),
        "co_branded_link": FALLBACK_CO_BRANDED_LINK,
        "source": "deterministic",
    }