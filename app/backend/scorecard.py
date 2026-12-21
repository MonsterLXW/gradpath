"""GradPath College Scorecard client — task t06 (plan/architecture.md §3/§7).

Cache-first, never-raise data adapter over the College Scorecard API
(collegescorecard.ed.gov). Every fetch walks the same honesty ladder
(idea.md §6 risk 2 — "Scorecard API key / rate limits"):

  1. **cached** — ``scorecard_extracts`` is read via :func:`get_cached`
     BEFORE any network call; a hit serves the stored payload.
  2. **live** — on a cache miss with a key present (explicit ``api_key``
     arg, else env ``SCORECARD_API_KEY``; unset/empty/.env.example
     placeholders count as "no key"), GET ``{SCORECARD_API_URL}/schools``
     or ``/majors`` with ``timeout=15``; fresh rows are upserted back into
     ``scorecard_extracts`` via :func:`cache_put`.
  3. **seeded** — no key, or any upstream failure (exception, non-200,
     unparseable body, empty page): serve the seeded SQLite tables and
     warm the extract cache so the next identical call is a cache hit.
     The fetch functions NEVER raise on upstream failure — they degrade
     honestly and stamp ``provenance`` ("live" | "cached" | "seeded") on
     every response (system-honesty stamps, design brief).

Cache-key scheme (``scorecard_extracts.cache_key``):
  - ``colleges:list:{limit}``  — college-list payload (fetch_colleges)
  - ``colleges:{id}``          — single-institution payload, written per
    row on a live pull: the extracts table is the reconciliation record
    where real Scorecard unitids land next to the curated fixture ids
    from seed_data/colleges.json (fixture ids are demo keys; live pulls
    self-document the real ones — name-keyed reconciliation happens at
    integration, ids are never rewritten).
  - ``cip2ay:list``            — majors-list payload (fetch_majors)
  - ``cip2ay:{cip_code}``      — single field-of-study payload (live pulls)
  - ``outcomes:{college_id}:{cip_code}`` — institution+field outcomes
    (fetch_outcomes)

Only responses with content are cached (an empty list or a None outcome
is served but not stored — there is nothing to remember, and caching an
empty response would go stale once seed.py runs).

Row shapes match the §3 data model (schema.sql columns), so cached
payloads are directly re-servable and the routers (t09/t10) only add the
§4.3/§4.4 join fields (median_earnings, budget_fit):
  - college:      id, name, city, state, control, level, sticker_price,
                  avg_net_price, grad_rate_pct, median_debt
  - major:        cip_code, name, category
  - outcome:      college_id, cip_code, median_earnings, median_debt,
                  graduates

Live-response field names are Scorecard-style; ``_pick`` tries a short
alias list per field so the exact API spelling can be reconciled at
integration without touching the call sites. CONTROL/LEVEL numeric codes
are mapped to the §3 text values (1/2/3 = Public / Private nonprofit /
Private for-profit; 1/2 = 2-year / 4-year; unknown codes stay None —
the columns are nullable).

Env-configurable at call time (never hardcoded, state.json constraint):
  SCORECARD_API_KEY  optional; absent/placeholder => no live calls at all
  SCORECARD_API_URL  default https://collegescorecard.ed.gov/data/api
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator

import requests

import db

# ---------------------------------------------------------------------------
# Configuration (read at call time so tests/ops can change env per call)
# ---------------------------------------------------------------------------

DEFAULT_SCORECARD_API_URL = "https://collegescorecard.ed.gov/data/api"
DEFAULT_TIMEOUT = 15  # t06 spec: timeout=15 on every Scorecard call

# .env.example placeholder values — treated as "no key" (zero HTTP calls).
PLACEHOLDER_KEYS = frozenset({"your-scorecard-key", "changeme", "your-api-key"})

# The §3 college columns requested from the live API (field spelling is
# reconciled at integration; _pick accepts aliases on the response side).
COLLEGE_FIELDS_PARAM = (
    "ID,NAME,CITY,STATE,CONTROL,LEVEL,"
    "sticker_price,avg_net_price,grad_rate_pct,median_debt"
)

# CIP 2-digit series -> GradPath canonical category heuristic for LIVE
# Scorecard field-of-study codes (idea.md §4: "category lookup table, not
# LLM"). The curated seed_data/majors.json table stays the source of truth
# for the demo path; this map only assigns categories to codes the seeded
# table does not know. Unknown series fall back to DEFAULT_CATEGORY.
CIP_SERIES_TO_CATEGORY = {
    "01": "STEM",             # Agriculture & natural resources
    "03": "STEM",             # Environment & earth systems
    "04": "Arts",             # Architecture & design
    "09": "Business",         # Business, management, marketing
    "11": "STEM",             # Computer & information sciences
    "13": "Education",        # Education & teaching
    "14": "STEM",             # Engineering
    "16": "Humanities",       # Foreign languages & literatures
    "19": "Health",           # Family & consumer sciences
    "22": "Social Science",   # Legal studies
    "23": "Humanities",       # English, literature, composition
    "26": "STEM",             # Biological & biomedical sciences
    "27": "STEM",             # Mathematics & statistics
    "29": "Trades",           # Military technologies
    "30": "STEM",             # Multi / interdisciplinary studies
    "31": "Health",           # Parks, recreation, fitness
    "34": "Social Science",   # Public administration
    "38": "Humanities",       # Philosophy & religious studies
    "41": "STEM",             # Physical / marine sciences
    "42": "Health",           # Kinesiology & exercise science
    "45": "Social Science",   # Psychology, economics, sociology, ...
    "46": "STEM",             # Physical sciences
    "47": "Trades",           # Construction trades
    "49": "Trades",           # Mechanic & repair technologies
    "50": "Arts",             # Visual & performing arts
    "51": "Health",           # Health professions
    "52": "Business",         # Business & finance
}
DEFAULT_CATEGORY = "Social Science"  # catch-all for unknown/interdisciplinary series


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _api_url() -> str:
    """Live API base URL (env-overridable at call time)."""
    return (os.environ.get("SCORECARD_API_URL") or DEFAULT_SCORECARD_API_URL).rstrip("/")


def _resolve_api_key(explicit: str | None) -> str | None:
    """Explicit key wins; else env SCORECARD_API_KEY.

    ``None``/empty/placeholder values mean "no key" -> the fetch functions
    skip the network entirely and serve cached/seeded data.
    """
    if explicit is not None:
        explicit = explicit.strip()
        return explicit or None
    key = (os.environ.get("SCORECARD_API_KEY") or "").strip()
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


def _pick(item: dict, *names: str) -> Any:
    """First non-None value among alias keys (Scorecard field-name leniency)."""
    for name in names:
        value = item.get(name)
        if value is not None:
            return value
    return None


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _normalize_cip(code: Any) -> str:
    """Normalize a field-of-study code to the fixture's CIP#### style.

    Live Scorecard codes may arrive bare ("2703") or dotted ("41.0801");
    both normalize to ``CIP<digits>`` so cache keys and lookups stay
    consistent. Codes already in CIP#### form pass through untouched.
    """
    code = str(code or "").strip().upper()
    if not code:
        return ""
    if code.startswith("CIP"):
        return code
    digits = re.sub(r"\D", "", code)
    return f"CIP{digits}" if digits else code


def _cip_category(cip_code: str) -> str:
    """Canonical category for a CIP code via the 2-digit series heuristic."""
    series = re.sub(r"\D", "", cip_code)[:2]
    return CIP_SERIES_TO_CATEGORY.get(series, DEFAULT_CATEGORY)


def _live_get(url: str, params: dict) -> Any:
    """GET JSON with timeout=15. Non-200 -> None (a miss, not an error);
    transport/parse exceptions propagate to the caller's degrade path."""
    resp = requests.get(url, params=params, timeout=DEFAULT_TIMEOUT)
    if getattr(resp, "status_code", 200) != 200:
        return None
    return resp.json()


# ---------------------------------------------------------------------------
# Cache helpers (thin wrappers over the t01 db.py extract API)
# ---------------------------------------------------------------------------

def get_cached(conn: sqlite3.Connection, cache_key: str) -> Any:
    """Parsed extract payload for ``cache_key``, or None on miss/bad JSON.

    Named ``get_cached`` per the t06 spec; reads ``scorecard_extracts``
    via db.get_extract.
    """
    row = db.get_extract(conn, cache_key)
    if not row:
        return None
    try:
        return json.loads(row["payload"])
    except (TypeError, ValueError):
        return None


def cache_put(
    conn: sqlite3.Connection,
    cache_key: str,
    payload: Any,
    source: str = "scorecard",
) -> dict:
    """Store ``payload`` (JSON) in ``scorecard_extracts``; idempotent upsert.

    Named ``cache_put`` per the t06 spec; writes via db.upsert_extract.
    ``source`` records the payload origin ("scorecard" for live pulls,
    "seed" for warmed seeded fallbacks).
    """
    return db.upsert_extract(
        conn, cache_key=cache_key, payload=json.dumps(payload), source=source
    )


def _to_college_row(item: dict) -> dict:
    """Map one live Scorecard school result to the §3 college row shape."""
    control = _pick(item, "CONTROL", "control")
    level = _pick(item, "LEVEL", "level")
    return {
        "id": _pick(item, "ID", "id", "institution_id", "unitid"),
        "name": _pick(item, "NAME", "name", "institution_name", "school_name"),
        "city": _pick(item, "CITY", "city"),
        "state": _pick(item, "STATE", "state"),
        "control": control if isinstance(control, str) else
            {1: "Public", 2: "Private nonprofit", 3: "Private for-profit"}.get(control),
        "level": level if isinstance(level, str) else
            {1: "2-year", 2: "4-year"}.get(level),
        "sticker_price": _as_int(_pick(item, "sticker_price", "latest.cost.tuition.in_state")),
        "avg_net_price": _as_int(
            _pick(item, "avg_net_price", "latest.cost.avg_net_price.all",
                  "latest.cost.avg_net_price")
        ),
        "grad_rate_pct": _as_float(_pick(item, "grad_rate_pct", "grad_rate",
                                         "latest.completion.grad_rate")),
        "median_debt": _as_int(_pick(item, "median_debt", "latest.aid.median_debt")),
    }


def _to_major_row(item: dict) -> dict | None:
    """Map one live Scorecard field-of-study result; None if unmappable."""
    cip_code = _normalize_cip(_pick(item, "CIP2AY", "cip_code", "cip", "CIP", "code"))
    name = _pick(item, "NAME", "name", "title", "field_of_study", "major_name")
    if not cip_code or not name:
        return None
    return {"cip_code": cip_code, "name": name, "category": _cip_category(cip_code)}


# ---------------------------------------------------------------------------
# Fetch functions (cache-first; never raise on upstream failure)
# ---------------------------------------------------------------------------

def fetch_colleges(
    api_key: str | None = None,
    limit: int = 50,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Institution details (architecture.md §3 colleges shape).

    Returns ``{"colleges": [row...], "provenance": "live"|"cached"|"seeded",
    "cache_key": str}``. Cache-first: ``colleges:list:{limit}`` is read
    before any network call; a live pull (key present) also upserts one
    ``colleges:{id}`` extract per row — the unitid reconciliation record.
    On no-key/upstream failure the seeded ``colleges`` table serves and
    warms the list cache (source "seed").
    """
    cache_key = f"colleges:list:{limit}"
    with _maybe_conn(conn, db_path) as c:
        cached = get_cached(c, cache_key)
        if isinstance(cached, dict) and isinstance(cached.get("colleges"), list):
            return {
                "colleges": cached["colleges"],
                "provenance": "cached",
                "cache_key": cache_key,
            }

        rows: list[dict] | None = None
        provenance = "seeded"
        key = _resolve_api_key(api_key)
        if key is not None:
            try:
                payload = _live_get(
                    f"{_api_url()}/schools",
                    {"api_key": key, "fields": COLLEGE_FIELDS_PARAM, "limit": limit},
                )
            except Exception:
                payload = None  # degrade: the product never hard-fails (§8)
            if isinstance(payload, dict) and isinstance(payload.get("results"), list):
                rows = [
                    row
                    for row in (
                        _to_college_row(item)
                        for item in payload["results"][:limit]
                        if isinstance(item, dict)
                    )
                    if row.get("id") is not None and row.get("name")
                ]
                if not rows:
                    rows = None  # empty live page = a miss -> seeded tier

        if rows is None:
            rows = db.list_colleges(c, limit=limit)
            provenance = "seeded"
        else:
            provenance = "live"

        if rows:  # warm the cache only when there is content to remember
            cache_put(
                c,
                cache_key,
                {"colleges": rows},
                source="scorecard" if provenance == "live" else "seed",
            )
            if provenance == "live":
                for row in rows:
                    if row.get("id") is not None:
                        cache_put(c, f"colleges:{row['id']}", row, source="scorecard")

        return {"colleges": rows, "provenance": provenance, "cache_key": cache_key}


def fetch_majors(
    api_key: str | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Field-of-study dimension (architecture.md §3 majors shape).

    Returns ``{"majors": [{"cip_code", "name", "category"}...],
    "provenance", "cache_key"}``. Cache-first on ``cip2ay:list``; a live
    pull (GET ``{base}/majors``) normalizes codes to CIP#### style,
    assigns categories via the series heuristic, and upserts both the
    list payload and one ``cip2ay:{cip_code}`` extract per row. On
    no-key/upstream failure the seeded ``majors`` table serves and warms
    the list cache.
    """
    cache_key = "cip2ay:list"
    with _maybe_conn(conn, db_path) as c:
        cached = get_cached(c, cache_key)
        if isinstance(cached, dict) and isinstance(cached.get("majors"), list):
            return {
                "majors": cached["majors"],
                "provenance": "cached",
                "cache_key": cache_key,
            }

        rows: list[dict] | None = None
        provenance = "seeded"
        key = _resolve_api_key(api_key)
        if key is not None:
            try:
                payload = _live_get(f"{_api_url()}/majors", {"api_key": key})
            except Exception:
                payload = None  # degrade: the product never hard-fails (§8)
            if isinstance(payload, dict) and isinstance(payload.get("results"), list):
                rows = [
                    row
                    for row in (
                        _to_major_row(item)
                        for item in payload["results"]
                        if isinstance(item, dict)
                    )
                    if row is not None
                ]
                if not rows:
                    rows = None  # empty live page = a miss -> seeded tier

        if rows is None:
            rows = db.list_majors(c)
            provenance = "seeded"
        else:
            provenance = "live"

        if rows:  # warm the cache only when there is content to remember
            cache_put(
                c,
                cache_key,
                {"majors": rows},
                source="scorecard" if provenance == "live" else "seed",
            )
            if provenance == "live":
                for row in rows:
                    if row.get("cip_code"):
                        cache_put(c, f"cip2ay:{row['cip_code']}", row, source="scorecard")

        return {"majors": rows, "provenance": provenance, "cache_key": cache_key}


def fetch_outcomes(
    college_id: int,
    cip_code: str,
    api_key: str | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Costs/graduation/earnings by institution+field (§3 major_outcomes).

    Returns ``{"outcome": row|None, "provenance", "cache_key"}`` where
    ``cache_key`` is ``outcomes:{college_id}:{cip_code}``. Cache-first;
    a live pull (GET ``{base}/schools`` filtered by ``ID``) reads the
    field-of-study block for the cip (nested or flat dotted keys). A live
    200 with no data for the pair is a miss -> the seeded
    ``major_outcomes`` row serves (None when the pair has no outcome
    row anywhere — routers must handle null earnings gracefully, §4.3).
    """
    cip_code = _normalize_cip(cip_code)
    cache_key = f"outcomes:{college_id}:{cip_code}"
    with _maybe_conn(conn, db_path) as c:
        cached = get_cached(c, cache_key)
        if isinstance(cached, dict) and isinstance(cached.get("outcome"), dict):
            return {
                "outcome": cached["outcome"],
                "provenance": "cached",
                "cache_key": cache_key,
            }

        key = _resolve_api_key(api_key)
        outcome: dict | None = None
        provenance = "seeded"
        if key is not None:
            try:
                payload = _live_get(
                    f"{_api_url()}/schools",
                    {
                        "api_key": key,
                        "ID": college_id,
                        "fields": f"ID,CIP2AY.{cip_code}",
                    },
                )
            except Exception:
                payload = None
            if isinstance(payload, dict) and isinstance(payload.get("results"), list):
                results = [r for r in payload["results"] if isinstance(r, dict)]
                if results:
                    item = results[0]
                    earnings = _pick_outcome(item, cip_code, "median_earnings",
                                             "MD_EARNINGS", "earnings")
                    debt = _pick_outcome(item, cip_code, "median_debt", "MD_DEBT", "debt")
                    graduates = _pick_outcome(item, cip_code, "graduates",
                                              "completers", "GRADUATES")
                    if earnings is not None or debt is not None or graduates is not None:
                        outcome = {
                            "college_id": college_id,
                            "cip_code": cip_code,
                            "median_earnings": _as_int(earnings),
                            "median_debt": _as_int(debt),
                            "graduates": _as_int(graduates),
                        }
                        provenance = "live"

        if outcome is None:
            outcome = db.get_major_outcome(c, college_id, cip_code)

        if outcome is not None:  # cache only content, not absence
            cache_put(
                c,
                cache_key,
                {"outcome": outcome},
                source="scorecard" if provenance == "live" else "seed",
            )

        return {"outcome": outcome, "provenance": provenance, "cache_key": cache_key}


def _pick_outcome(item: dict, cip_code: str, *names: str) -> Any:
    """Outcome value for a cip from a live school result.

    Tries the nested field-of-study block (``item[cip]``,
    ``item["CIP2AY.{cip}"]``, lowercase variant), then flat dotted keys
    (``"{cip}.median_earnings"``) — Scorecard field spelling is
    reconciled at integration.
    """
    for key in (cip_code, f"CIP2AY.{cip_code}", f"cip2ay.{cip_code}"):
        block = item.get(key)
        if isinstance(block, dict):
            for name in names:
                if block.get(name) is not None:
                    return block[name]
    for name in names:
        value = item.get(f"{cip_code}.{name}")
        if value is not None:
            return value
    return None