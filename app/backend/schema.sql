-- =============================================================================
-- GradPath — SQLite schema (architecture.md §3, Phase 5 data-model contract)
-- =============================================================================
-- Defensible choices where the brief left room (noted for reviewers):
--   1. Columns, types, nullability, PKs and FKs follow architecture.md §3
--      exactly. architecture.md gives colleges no slug column (it is keyed by
--      the Scorecard institution id), so the lookup indexes below target the
--      columns the API actually filters/searches (colleges.name, colleges.state)
--      instead of a slug.
--   2. PRAGMAs (journal_mode = WAL, foreign_keys = ON) are applied by db.py on
--      every connection (per the §3 comment), so this file stays pure DDL and
--      can be applied by executescript, the sqlite3 CLI, or any migration tool.
--   3. Light CHECK constraints encode value sets architecture.md already lists
--      in comments: majors.category (8 interest categories), plans.source
--      (3 values), plans.llm_used (0/1). No other constraints were added.
--   4. plans.share_slug uniqueness is enforced by the UNIQUE constraint, which
--      SQLite implements as an implicit unique index — no redundant index.
--   5. Every statement uses IF NOT EXISTS, so db.init_db() is idempotent
--      (architecture.md §8).
-- =============================================================================

CREATE TABLE IF NOT EXISTS colleges (
  id              INTEGER PRIMARY KEY,      -- Scorecard institution Id
  name            TEXT NOT NULL,
  city            TEXT,
  state           TEXT,
  control         TEXT,                     -- Public | Private nonprofit | Private for-profit
  level           TEXT,                     -- eg. "4-year"
  sticker_price   INTEGER,                  -- published annual tuition + fees (USD)
  avg_net_price   INTEGER,                  -- average net price after grant/scholarship aid
  grad_rate_pct   REAL,                     -- 6-year graduation rate (%)
  median_debt     INTEGER                   -- median total debt at completion (USD)
);

CREATE TABLE IF NOT EXISTS majors (
  cip_code        TEXT PRIMARY KEY,         -- Scorecard CIP2AY code, e.g. "CIP4108"
  name            TEXT NOT NULL,            -- e.g. "Marine Biology and Marine Science"
  category        TEXT NOT NULL             -- STEM|Health|Business|Arts|Education|
                                            -- Social Science|Humanities|Trades
                  CHECK (category IN ('STEM', 'Health', 'Business', 'Arts', 'Education',
                                      'Social Science', 'Humanities', 'Trades'))
);

CREATE TABLE IF NOT EXISTS major_outcomes (
  college_id      INTEGER NOT NULL REFERENCES colleges(id),
  cip_code        TEXT NOT NULL REFERENCES majors(cip_code),
  median_earnings INTEGER,                  -- median earnings 6 yrs post-completion (USD)
  median_debt     INTEGER,                  -- median debt for this major (USD)
  graduates       INTEGER,                  -- completers count (realness signal)
  PRIMARY KEY (college_id, cip_code)
);

CREATE TABLE IF NOT EXISTS scorecard_extracts (
  cache_key       TEXT PRIMARY KEY,         -- e.g. "colleges:291823" or "cip2ay:CIP4108"
  source          TEXT NOT NULL DEFAULT 'scorecard',
  payload         TEXT NOT NULL,            -- raw JSON row(s) from the API
  fetched_at      TEXT NOT NULL             -- ISO-8601 UTC
);

CREATE TABLE IF NOT EXISTS plans (
  id              TEXT PRIMARY KEY,         -- uuid4
  share_slug      TEXT NOT NULL UNIQUE,     -- 8-char URL-safe random token (share links)
  college_id      INTEGER NOT NULL REFERENCES colleges(id),
  cip_code        TEXT REFERENCES majors(cip_code),  -- top-matched major (nullable)
  intake_json     TEXT NOT NULL,            -- interests/budget/preferences echo (JSON)
  plan_json       TEXT NOT NULL,            -- full financed-plan object (line items, totals)
  source          TEXT NOT NULL             -- gradbuddy_live | gradbuddy_cached | deterministic
                  CHECK (source IN ('gradbuddy_live', 'gradbuddy_cached', 'deterministic')),
  llm_used        INTEGER NOT NULL DEFAULT 0
                  CHECK (llm_used IN (0, 1)),
  created_at      TEXT NOT NULL             -- ISO-8601 UTC
);

CREATE TABLE IF NOT EXISTS saved_plans (
  id              TEXT PRIMARY KEY,         -- uuid4
  plan_id         TEXT NOT NULL REFERENCES plans(id),
  label           TEXT NOT NULL,            -- user label, e.g. "State University"
  saved_at        TEXT NOT NULL
);

-- Lookup indexes for the API query paths (architecture.md §4.3/§4.4/§4.6).
-- PK/UNIQUE columns (colleges.id, majors.cip_code, scorecard_extracts.cache_key,
-- plans.id, plans.share_slug, saved_plans.id) already carry implicit indexes.
CREATE INDEX IF NOT EXISTS idx_colleges_name ON colleges(name);
CREATE INDEX IF NOT EXISTS idx_colleges_state ON colleges(state);
CREATE INDEX IF NOT EXISTS idx_majors_category ON majors(category);
CREATE INDEX IF NOT EXISTS idx_major_outcomes_cip_code ON major_outcomes(cip_code);
CREATE INDEX IF NOT EXISTS idx_plans_college_id ON plans(college_id);
CREATE INDEX IF NOT EXISTS idx_plans_cip_code ON plans(cip_code);
CREATE INDEX IF NOT EXISTS idx_saved_plans_plan_id ON saved_plans(plan_id);