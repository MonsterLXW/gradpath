"""GradPath data access layer — stdlib sqlite3 only (architecture.md §2/§3).

Conventions
-----------
* Every helper takes an open ``sqlite3.Connection`` as its first argument so the
  caller owns the transaction; for the common case use ``connection()`` — a
  context manager that commits on success, rolls back on exception, and always
  closes.
* ``init_db()`` is idempotent: it creates the ``data/`` directory if needed and
  applies ``schema.sql`` (every statement is ``CREATE ... IF NOT EXISTS``).
  Every connection from ``get_connection()`` sets ``PRAGMA foreign_keys = ON``
  and ``PRAGMA journal_mode = WAL`` (architecture.md §3).
* All data values are bound parameters; only fixed internal identifiers
  (table/column names drawn from the allowlists in this module) are
  interpolated into SQL strings.
* Partial-update helpers treat ``None`` as "leave this column unchanged", so
  callers may pass only the fields they want to change.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

BACKEND_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BACKEND_DIR / "schema.sql"
DEFAULT_DB_PATH = Path(
    os.environ.get("GRADPATH_DB_PATH", str(BACKEND_DIR / "data" / "gradpath.db"))
)

TABLES = (
    "colleges",
    "majors",
    "major_outcomes",
    "scorecard_extracts",
    "plans",
    "saved_plans",
)

# Column allowlists used by the update helpers (values are always parameterized).
COLLEGE_FIELDS = (
    "name", "city", "state", "control", "level",
    "sticker_price", "avg_net_price", "grad_rate_pct", "median_debt",
)
MAJOR_FIELDS = ("name", "category")
OUTCOME_FIELDS = ("median_earnings", "median_debt", "graduates")
PLAN_FIELDS = ("college_id", "cip_code", "intake_json", "plan_json", "source", "llm_used")
SAVED_PLAN_FIELDS = ("label",)


# ---------------------------------------------------------------------------
# Connection plumbing
# ---------------------------------------------------------------------------

def now_iso() -> str:
    """Current UTC time as ISO-8601 with a ``Z`` suffix.

    Default for ``created_at`` / ``saved_at`` / ``fetched_at`` columns.
    """
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a configured connection: Row factory, WAL journal, FKs enforced.

    Creates the parent directory if needed. The caller owns closing the
    connection unless it goes through :func:`connection`.
    """
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context-managed connection: commit on success, rollback on error, always close."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path | None = None) -> Path:
    """Create the data directory (if needed) and apply ``schema.sql``. Idempotent."""
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with connection(path) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    return path


def _get_row(conn: sqlite3.Connection, table: str, pk_column: str, pk_value: Any) -> dict | None:
    row = conn.execute(
        f"SELECT * FROM {table} WHERE {pk_column} = ?", (pk_value,)
    ).fetchone()
    return dict(row) if row is not None else None


def _update_row(
    conn: sqlite3.Connection,
    table: str,
    pk_column: str,
    pk_value: Any,
    fields: dict,
    allowed: tuple,
) -> dict | None:
    """Shared partial-update implementation.

    Keys in ``fields`` that are not in ``allowed`` or are ``None`` are ignored.
    Returns the updated row, or ``None`` when no row matches the primary key.
    """
    updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if updates:
        set_clause = ", ".join(f"{col} = ?" for col in updates)
        conn.execute(
            f"UPDATE {table} SET {set_clause} WHERE {pk_column} = ?",
            (*updates.values(), pk_value),
        )
    return _get_row(conn, table, pk_column, pk_value)


# ---------------------------------------------------------------------------
# colleges (architecture.md §4.3 / §4.4)
# ---------------------------------------------------------------------------

def insert_college(
    conn: sqlite3.Connection,
    *,
    college_id: int,
    name: str,
    city: str | None = None,
    state: str | None = None,
    control: str | None = None,
    level: str | None = None,
    sticker_price: int | None = None,
    avg_net_price: int | None = None,
    grad_rate_pct: float | None = None,
    median_debt: int | None = None,
) -> dict:
    """Insert one college (``college_id`` is the Scorecard institution id)."""
    conn.execute(
        "INSERT INTO colleges (id, name, city, state, control, level,"
        " sticker_price, avg_net_price, grad_rate_pct, median_debt)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (college_id, name, city, state, control, level,
         sticker_price, avg_net_price, grad_rate_pct, median_debt),
    )
    return get_college(conn, college_id)


def get_college(conn: sqlite3.Connection, college_id: int) -> dict | None:
    return _get_row(conn, "colleges", "id", college_id)


def list_colleges(
    conn: sqlite3.Connection,
    *,
    q: str | None = None,
    state: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """Filter/search rows for GET /api/colleges (architecture.md §4.4).

    ``q`` is a case-insensitive substring match on the college name; ``state``
    is an exact match. Both filters are optional; values are bound parameters.
    """
    clauses: list[str] = []
    params: list[Any] = []
    if q:
        clauses.append("name LIKE ?")
        params.append(f"%{q}%")
    if state:
        clauses.append("state = ?")
        params.append(state)
    sql = "SELECT * FROM colleges"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY name LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def update_college(conn: sqlite3.Connection, college_id: int, **fields) -> dict | None:
    """Partial update (see :data:`COLLEGE_FIELDS`); ``None`` if not found."""
    return _update_row(conn, "colleges", "id", college_id, fields, COLLEGE_FIELDS)


def delete_college(conn: sqlite3.Connection, college_id: int) -> bool:
    """Delete a college; returns True if a row was removed.

    With foreign keys enforced, a college referenced by ``major_outcomes`` or
    ``plans`` must have those dependent rows removed first (or the caller
    handles ``sqlite3.IntegrityError``).
    """
    cur = conn.execute("DELETE FROM colleges WHERE id = ?", (college_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# majors (architecture.md §4.3)
# ---------------------------------------------------------------------------

def insert_major(
    conn: sqlite3.Connection, *, cip_code: str, name: str, category: str
) -> dict:
    """Insert one major (``cip_code`` is the Scorecard CIP2AY code, e.g. CIP4108).

    ``category`` must be one of the 8 interest categories (CHECK-enforced).
    """
    conn.execute(
        "INSERT INTO majors (cip_code, name, category) VALUES (?, ?, ?)",
        (cip_code, name, category),
    )
    return get_major(conn, cip_code)


def get_major(conn: sqlite3.Connection, cip_code: str) -> dict | None:
    return _get_row(conn, "majors", "cip_code", cip_code)


def list_majors(
    conn: sqlite3.Connection,
    *,
    category: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """Majors for GET /api/majors; optional ``category`` filter (empty = all)."""
    sql = "SELECT * FROM majors"
    params: list[Any] = []
    if category:
        sql += " WHERE category = ?"
        params.append(category)
    sql += " ORDER BY category, name LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def update_major(conn: sqlite3.Connection, cip_code: str, **fields) -> dict | None:
    """Partial update (see :data:`MAJOR_FIELDS`); ``None`` if not found."""
    return _update_row(conn, "majors", "cip_code", cip_code, fields, MAJOR_FIELDS)


def delete_major(conn: sqlite3.Connection, cip_code: str) -> bool:
    """Delete a major; returns True if a row was removed (FK-referenced rows
    in ``major_outcomes`` / ``plans`` must go first)."""
    cur = conn.execute("DELETE FROM majors WHERE cip_code = ?", (cip_code,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# major_outcomes (architecture.md §4.3 join payload)
# ---------------------------------------------------------------------------

def insert_major_outcome(
    conn: sqlite3.Connection,
    *,
    college_id: int,
    cip_code: str,
    median_earnings: int | None = None,
    median_debt: int | None = None,
    graduates: int | None = None,
) -> dict:
    """Insert one (college, major) outcome row; composite PK (college_id, cip_code)."""
    conn.execute(
        "INSERT INTO major_outcomes (college_id, cip_code, median_earnings,"
        " median_debt, graduates) VALUES (?, ?, ?, ?, ?)",
        (college_id, cip_code, median_earnings, median_debt, graduates),
    )
    return get_major_outcome(conn, college_id, cip_code)


def get_major_outcome(
    conn: sqlite3.Connection, college_id: int, cip_code: str
) -> dict | None:
    row = conn.execute(
        "SELECT * FROM major_outcomes WHERE college_id = ? AND cip_code = ?",
        (college_id, cip_code),
    ).fetchone()
    return dict(row) if row is not None else None


def list_major_outcomes(
    conn: sqlite3.Connection,
    *,
    college_id: int | None = None,
    cip_code: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[dict]:
    """Outcome rows, optionally filtered by either half of the composite PK."""
    clauses: list[str] = []
    params: list[Any] = []
    if college_id is not None:
        clauses.append("college_id = ?")
        params.append(college_id)
    if cip_code:
        clauses.append("cip_code = ?")
        params.append(cip_code)
    sql = "SELECT * FROM major_outcomes"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY college_id, cip_code LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def update_major_outcome(
    conn: sqlite3.Connection, college_id: int, cip_code: str, **fields
) -> dict | None:
    """Partial update of outcome metrics (see :data:`OUTCOME_FIELDS`)."""
    updates = {k: v for k, v in fields.items() if k in OUTCOME_FIELDS and v is not None}
    if updates:
        set_clause = ", ".join(f"{col} = ?" for col in updates)
        conn.execute(
            f"UPDATE major_outcomes SET {set_clause}"
            " WHERE college_id = ? AND cip_code = ?",
            (*updates.values(), college_id, cip_code),
        )
    return get_major_outcome(conn, college_id, cip_code)


def delete_major_outcome(conn: sqlite3.Connection, college_id: int, cip_code: str) -> bool:
    cur = conn.execute(
        "DELETE FROM major_outcomes WHERE college_id = ? AND cip_code = ?",
        (college_id, cip_code),
    )
    return cur.rowcount > 0


def list_major_college_rows(
    conn: sqlite3.Connection,
    *,
    cip_code: str | None = None,
    category: str | None = None,
    budget_per_year: int | None = None,
    limit: int = 200,
) -> list[dict]:
    """Joined majors -> major_outcomes -> colleges payload for GET /api/majors
    (architecture.md §4.3).

    One row per (major, college): major fields, college fields, and the
    outcome metrics. ``cip_code`` / ``category`` filter rows. When
    ``budget_per_year`` is given, a ``budget_fit`` column is added (1 when
    ``avg_net_price <= budget_per_year``, else 0) without filtering — ranking
    and display filtering belong to the service layer. When omitted,
    ``budget_fit`` is None on every row.
    """
    sql = (
        "SELECT m.cip_code, m.name AS major_name, m.category,"
        " c.id AS college_id, c.name AS college_name, c.city, c.state, c.control, c.level,"
        " c.sticker_price, c.avg_net_price, c.grad_rate_pct, c.median_debt,"
        " o.median_earnings, o.median_debt AS major_median_debt, o.graduates"
    )
    params: list[Any] = []
    if budget_per_year is not None:
        sql += ", CASE WHEN c.avg_net_price <= ? THEN 1 ELSE 0 END AS budget_fit"
        params.append(budget_per_year)
    else:
        sql += ", NULL AS budget_fit"
    sql += (
        " FROM majors m"
        " JOIN major_outcomes o ON o.cip_code = m.cip_code"
        " JOIN colleges c ON c.id = o.college_id"
    )
    clauses: list[str] = []
    if cip_code:
        clauses.append("m.cip_code = ?")
        params.append(cip_code)
    if category:
        clauses.append("m.category = ?")
        params.append(category)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY m.category, m.name, c.name LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


# ---------------------------------------------------------------------------
# scorecard_extracts (cache; architecture.md §7)
# ---------------------------------------------------------------------------

def upsert_extract(
    conn: sqlite3.Connection,
    *,
    cache_key: str,
    payload: str,
    source: str = "scorecard",
    fetched_at: str | None = None,
) -> dict:
    """Idempotent cache write (architecture.md §7): re-fetching the same
    ``cache_key`` updates source/payload/fetched_at in place instead of
    duplicating. ``fetched_at`` defaults to :func:`now_iso`."""
    fetched_at = fetched_at or now_iso()
    conn.execute(
        "INSERT INTO scorecard_extracts (cache_key, source, payload, fetched_at)"
        " VALUES (?, ?, ?, ?)"
        " ON CONFLICT(cache_key) DO UPDATE SET"
        " source = excluded.source, payload = excluded.payload,"
        " fetched_at = excluded.fetched_at",
        (cache_key, source, payload, fetched_at),
    )
    return get_extract(conn, cache_key)


def get_extract(conn: sqlite3.Connection, cache_key: str) -> dict | None:
    return _get_row(conn, "scorecard_extracts", "cache_key", cache_key)


def list_extracts(
    conn: sqlite3.Connection,
    *,
    source: str | None = None,
    key_prefix: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """Cached raw API rows, optionally filtered by ``source`` or a
    ``cache_key`` prefix (e.g. ``"cip2ay:"``)."""
    clauses: list[str] = []
    params: list[Any] = []
    if source:
        clauses.append("source = ?")
        params.append(source)
    if key_prefix:
        clauses.append("cache_key LIKE ?")
        params.append(f"{key_prefix}%")
    sql = "SELECT * FROM scorecard_extracts"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY cache_key LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def delete_extract(conn: sqlite3.Connection, cache_key: str) -> bool:
    cur = conn.execute("DELETE FROM scorecard_extracts WHERE cache_key = ?", (cache_key,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# plans (architecture.md §4.5 / §4.6)
# ---------------------------------------------------------------------------

def generate_share_slug() -> str:
    """8-char URL-safe random token for share links (architecture.md §3/§8,
    format ``^[A-Za-z0-9_-]{6,16}$``; not enumerable, read-only)."""
    return secrets.token_urlsafe(6)  # 6 random bytes -> 8 chars of [A-Za-z0-9_-]


def insert_plan(
    conn: sqlite3.Connection,
    *,
    college_id: int,
    intake_json: str,
    plan_json: str,
    source: str,
    cip_code: str | None = None,
    llm_used: bool = False,
    plan_id: str | None = None,
    share_slug: str | None = None,
    created_at: str | None = None,
) -> dict:
    """Persist a generated plan (architecture.md §4.5).

    ``plan_id`` (uuid4), ``share_slug`` (8-char token) and ``created_at``
    (ISO-8601 UTC) are auto-generated unless passed. ``llm_used`` is stored as
    integer 0/1. ``source`` must be one of ``gradbuddy_live``,
    ``gradbuddy_cached``, ``deterministic`` (CHECK-enforced).
    """
    plan_id = plan_id or str(uuid.uuid4())
    share_slug = share_slug or generate_share_slug()
    created_at = created_at or now_iso()
    conn.execute(
        "INSERT INTO plans (id, share_slug, college_id, cip_code,"
        " intake_json, plan_json, source, llm_used, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (plan_id, share_slug, college_id, cip_code, intake_json, plan_json,
         source, int(bool(llm_used)), created_at),
    )
    return get_plan(conn, plan_id)


def get_plan(conn: sqlite3.Connection, plan_id: str) -> dict | None:
    return _get_row(conn, "plans", "id", plan_id)


def get_plan_by_slug(conn: sqlite3.Connection, share_slug: str) -> dict | None:
    """Lookup for GET /api/share/{slug} (architecture.md §4.6)."""
    row = conn.execute(
        "SELECT * FROM plans WHERE share_slug = ?", (share_slug,)
    ).fetchone()
    return dict(row) if row is not None else None


def list_plans(
    conn: sqlite3.Connection,
    *,
    college_id: int | None = None,
    cip_code: str | None = None,
    source: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """Generated plans, newest last; optional filters on college / major /
    source path."""
    clauses: list[str] = []
    params: list[Any] = []
    if college_id is not None:
        clauses.append("college_id = ?")
        params.append(college_id)
    if cip_code:
        clauses.append("cip_code = ?")
        params.append(cip_code)
    if source:
        clauses.append("source = ?")
        params.append(source)
    sql = "SELECT * FROM plans"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY created_at DESC, id LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def update_plan(conn: sqlite3.Connection, plan_id: str, **fields) -> dict | None:
    """Partial update (see :data:`PLAN_FIELDS`); ``None`` if not found.

    ``share_slug`` is intentionally not updatable — it is the stable identity
    of the share link.
    """
    return _update_row(conn, "plans", "id", plan_id, fields, PLAN_FIELDS)


def delete_plan(conn: sqlite3.Connection, plan_id: str) -> bool:
    """Delete a plan; returns True if a row was removed. Referencing
    ``saved_plans`` rows must be deleted first (FK enforcement)."""
    cur = conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# saved_plans (architecture.md §4.7 - §4.11)
# ---------------------------------------------------------------------------

def insert_saved_plan(
    conn: sqlite3.Connection,
    *,
    plan_id: str,
    label: str,
    saved_id: str | None = None,
    saved_at: str | None = None,
) -> dict:
    """Save a generated plan under a user label (architecture.md §4.7).

    ``saved_id`` (uuid4) and ``saved_at`` (ISO-8601 UTC) are auto-generated
    unless passed.
    """
    saved_id = saved_id or str(uuid.uuid4())
    saved_at = saved_at or now_iso()
    conn.execute(
        "INSERT INTO saved_plans (id, plan_id, label, saved_at) VALUES (?, ?, ?, ?)",
        (saved_id, plan_id, label, saved_at),
    )
    return get_saved_plan(conn, saved_id)


def get_saved_plan(conn: sqlite3.Connection, saved_id: str) -> dict | None:
    return _get_row(conn, "saved_plans", "id", saved_id)


def list_saved_plans(
    conn: sqlite3.Connection, *, limit: int = 100, offset: int = 0
) -> list[dict]:
    """Joined rows for GET /api/saved-plans (§4.8) and GET /api/compare (§4.11):
    ``saved_id``, ``label``, ``saved_at``, ``plan_id``, plus the plan's
    ``share_slug``, ``source``, ``llm_used``, ``created_at`` and ``plan_json``
    with resolved ``college_name`` / ``major_name``. Numeric plan figures
    (four_year_total_cost, debt_load, ...) live inside ``plan_json`` and are
    parsed by the service layer, not here. Newest first.
    """
    sql = (
        "SELECT s.id AS saved_id, s.label, s.saved_at, s.plan_id,"
        " p.share_slug, p.college_id, p.cip_code, p.source, p.llm_used, p.created_at,"
        " p.plan_json,"
        " c.name AS college_name,"
        " m.name AS major_name"
        " FROM saved_plans s"
        " JOIN plans p ON p.id = s.plan_id"
        " LEFT JOIN colleges c ON c.id = p.college_id"
        " LEFT JOIN majors m ON m.cip_code = p.cip_code"
        " ORDER BY s.saved_at DESC, s.id"
        " LIMIT ? OFFSET ?"
    )
    return [dict(r) for r in conn.execute(sql, (limit, offset)).fetchall()]


def update_saved_plan(conn: sqlite3.Connection, saved_id: str, *, label: str) -> dict | None:
    """Relabel a saved plan (architecture.md §4.9); ``None`` if not found."""
    cur = conn.execute(
        "UPDATE saved_plans SET label = ? WHERE id = ?", (label, saved_id)
    )
    if cur.rowcount == 0:
        return None
    return get_saved_plan(conn, saved_id)


def delete_saved_plan(conn: sqlite3.Connection, saved_id: str) -> bool:
    """Delete a saved plan (architecture.md §4.10); True if a row was removed."""
    cur = conn.execute("DELETE FROM saved_plans WHERE id = ?", (saved_id,))
    return cur.rowcount > 0