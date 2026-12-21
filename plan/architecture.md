# GradPath — Technical Architecture (Phase 5)

**Project:** GradPath — "Interests in, financed plans out."
**Division:** College+ (Cosmo Hacks 2026, "Tech for Student & Community Life").
**Binding contract:** plan/idea.md. **Rules source:** research/brief.json, research/opportunity.md.
**Ports (state.json):** backend 8301, frontend 8302.

---

## 1. System overview + stack justification

A two-process web app: a FastAPI backend (port 8301) owning all data, plan math, and LLM
calls, and a React SPA frontend (port 8302) rendering the five-view demo journey. Every
external dependency (Scorecard, GradBuddy, vLLM) sits behind a cache-or-fallback adapter so
the core loop completes with zero live network calls at demo time.

| Layer | Choice | One-line justification |
|---|---|---|
| Frontend | React 19 + Vite 7 + TypeScript (template `fullstack-frontend`) | Fixed factory stack; zero-config dev server + proxy, fast HMR for a 4-week build. |
| Backend | FastAPI + uvicorn + requests/httpx + pytest (template `fullstack-backend`) | Fixed factory stack; Pydantic validation is free, async-ready, and pytest-native for the LLM-down test matrix. |
| Data | SQLite (file `app/backend/data/gradpath.db`, WAL mode) | Idea.md §5 needs a cache, not a server; zero-dep reliability and instant clone-to-demo. |
| LLM | Self-hosted vLLM, OpenAI-compatible — `https://fih.luranix.win/v1`, model `Qwen4-35B-A3B-Abliterated`, key via `VLLM_API_KEY` env | Verified working tunnel (state.json constraint); no paid AI APIs allowed; env-configurable base URL/model so the endpoint can move without code changes. |
| Data APIs | College Scorecard (free key) + GradBuddy Plan API (uat.gradbuddy.io/developers), both with SQLite/cache fallback | idea.md §5-6: verified-free sources with cached-plan fallback per the LLM-firewall doctrine (opportunity.md §4). |
| Routing (frontend) | Hash routes (`#/...`), no router library | Zero dependency, works behind the Vite proxy and from any static host — boring and reliable for a hackathon. |
| Charts/bars | Hand-rolled CSS data bars (no chart library) | The only viz needed is proportional bars + a stretch scatter; a chart lib would be the biggest unnecessary dep. |

**What is deliberately NOT built:** no auth, no ORM, no migration framework, no state
library, no CSS framework. Justification: MVP scope (idea.md §3) — complexity budget goes to
the structured-output LLM contract, the deterministic plan math, and the cache-first data
layer, which is where the judges' Technical-Implementation points live.

---

## 2. Components

```
app/backend/
  main.py               FastAPI app: CORS, router includes, /health (with cached LLM probe)
  llm.py                vLLM client: env-configurable URL/model/key, retries, json_mode
  prompts.py            3 prompt templates + exact JSON output schemas (intake, narrative, explain)
  db.py                 SQLite connection helper, init_db(), WAL, parameterized query helpers
  schema.sql            DDL for the 6 tables (§3)
  seed.py               Seed script: colleges, majors, major_outcomes, sample GradBuddy plan
  seed_data/            colleges.json (>=30), majors.json (>=40 CIP codes, 8 categories),
                        sample_plan.json (cached GradBuddy response)
  scorecard.py          Scorecard fetcher: cache-first (scorecard_extracts), live refresh on miss
  gradbuddy.py          GradBuddy Plan API client: live call -> cached sample -> deterministic
  routers/
    intake.py           POST /api/intake (chat + form dual path)
    majors.py           GET /api/majors, GET /api/colleges
    plans.py            POST /api/plan, GET /api/share/{slug}, saved-plans CRUD
    compare.py          GET /api/compare, POST /api/explain
  services/
    fallbacks.py        Deterministic fallback builders (intake keyword map, template sentences)
    planner.py          Deterministic financed-plan math (line items, 4-yr totals, debt load)
    compare.py          Deterministic multi-plan delta math
    explain.py          Tradeoff explanations: LLM with template fallback
  tests/                pytest: db, seed, scorecard, gradbuddy, planner, intake, plans,
                        majors, compare, explain, health, e2e (incl. LLM-down paths)
  .env.example          Committed template; real .env gitignored

app/frontend/
  src/App.tsx           View state machine + hash router (intake/explore/plan/compare/saved/share)
  src/api.ts            Typed API client for all 12 endpoints + error-envelope handling
  src/lib/format.ts     Currency, delta, payback-ratio formatters (pure, unit-tested)
  src/lib/router.ts     Hash-route parse/emit helpers (pure, unit-tested)
  src/components/
    IntakeView.tsx      Dual-path intake: chat textarea OR form (interests/budget/preferences)
    MajorsView.tsx      Major exploration with Scorecard data bars (cost/earnings/graduation)
    PlanCard.tsx        Financed-plan card: line items, totals, co-branded GradBuddy link, save
    ShareView.tsx       Read-only shared-plan view (counselor/partner journey B)
    SavedPlansView.tsx  Saved-plan list, label edit, delete, select-for-compare
    CompareView.tsx     2-3 saved plans side by side: computed deltas + explain sentences
  src/identity/tokens.css   Design tokens (hf-design replaces wholesale in Phase 6)
  vite.config.ts        Dev server :8302, /api proxy -> http://127.0.0.1:8301
```

Component diagram: see `plan/architecture.mmd` (Mermaid; also reused in the Devpost
write-up per idea.md §8 evidence list).

---

## 3. Data model (SQLite DDL)

Six tables. Justification: one table per concept the UI needs; `scorecard_extracts` keeps
raw API payloads so cache-refresh never loses fidelity; `plans` and `saved_plans` are split
so a generated plan can be shared/saved many times without duplication.

```sql
PRAGMA journal_mode = WAL;  -- set by db.py on connect

CREATE TABLE IF NOT EXISTS colleges (
  id              INTEGER PRIMARY KEY,      -- Scorecard institution Id
  name            TEXT NOT NULL,
  city            TEXT,
  state           TEXT,
  control         TEXT,                     -- Public | Private nonprofit | Private for-profit
  level           TEXT,                     -- e.g. "4-year"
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
  source          TEXT NOT NULL,            -- gradbuddy_live | gradbuddy_cached | deterministic
  llm_used        INTEGER NOT NULL DEFAULT 0,
  created_at      TEXT NOT NULL             -- ISO-8601 UTC
);

CREATE TABLE IF NOT EXISTS saved_plans (
  id              TEXT PRIMARY KEY,         -- uuid4
  plan_id         TEXT NOT NULL REFERENCES plans(id),
  label           TEXT NOT NULL,            -- user label, e.g. "State University"
  saved_at        TEXT NOT NULL
);
```

Seed tables: `colleges`, `majors`, `major_outcomes` are populated by `seed.py` from
`seed_data/*.json` (>=30 colleges, >=40 majors across 8 interest categories, outcomes for
demo majors), then optionally refreshed live from Scorecard via `scorecard.py` when a key
is present. `seed_data/sample_plan.json` holds the cached GradBuddy Plan API response used
when the live API is unreachable (idea.md §6 risk 1).

---

## 4. API contract

Base URL `http://127.0.0.1:8301`. All responses JSON. **Uniform error envelope:**
`{"error": {"code": "<snake_case_code>", "message": "<human readable>"}}` with status
400 (bad input), 404 (not found), 422 (validation), 503 (upstream down, only when no
fallback exists — which for GradPath means never in the demo path; every upstream has a
cached fallback). **12 endpoints.**

### 4.1 `GET /health`
- **Request:** none.
- **Response 200:** `{"status":"ok","llm_model":"Qwen4-35B-A3B-Abliterated","llm_reachable":true|false}`.
  `llm_reachable` = quick `GET {VLLM_BASE_URL}/models` probe, 3s timeout, result cached 30s
  (justification: demo-day "is the AI up?" glance without hammering vLLM).
- **Errors:** none expected; always 200.

### 4.2 `POST /api/intake`
- **Request (chat path):** `{"mode":"chat","text":"I like marine biology, budget $20k/year"}`
- **Request (form path):** `{"mode":"form","interests":["marine biology","environment"],"budget_per_year":20000,"preferences":["low cost","near coast"]}`
- **Response 200 (both paths):** `{"mode":"chat|form","interests":[...1-8 strings],"budget_per_year":20000|null,"preferences":[...0-6],"llm_used":true|false,"fallback":true|false}`
- **Behavior:** chat path sends text to local Qwen with the §5.1 schema; on validation
  failure, one repair retry; on LLM-down or repeated failure, deterministic fallback
  (keyword interest-category map + `$20k`-style budget regex, services/fallbacks.py).
  Form path validates and passes through (zero AI).
- **Errors:** 422 `invalid_intake` (missing text/interests, text > 500 chars, budget out of
  1000..200000 range).

### 4.3 `GET /api/majors`
- **Request:** query `?interests=marine+biology,environmental&budget_per_year=20000` (both
  optional; empty = all categories).
- **Response 200:** `{"majors":[{"cip_code":"CIP4108","name":"Marine Biology and Marine Science","category":"STEM","colleges":[{"college_id":291823,"name":"...","state":"FL","sticker_price":28604,"avg_net_price":14200,"grad_rate_pct":82.0,"median_debt":19500,"median_earnings":58900,"budget_fit":true}]}],"total":N}`
- **Behavior:** deterministic lookup (idea.md §4: category lookup table, not LLM). Joins
  majors -> major_outcomes -> colleges from SQLite; ranks by category match then budget fit
  (`avg_net_price <= budget_per_year`). Cache-first: SQLite always; live Scorecard refresh
  only on cache miss with a key present.
- **Errors:** 422 `invalid_params` (non-numeric budget).

### 4.4 `GET /api/colleges`
- **Request:** query `?q=marine&state=FL&limit=20` (all optional).
- **Response 200:** `{"colleges":[{...same row shape as 4.3, minus major fields...}]}`.
- **Behavior:** form-path autocomplete/filter over the seeded `colleges` table; same
  cache-first rule. Never calls the LLM.
- **Errors:** 422 `invalid_params`.

### 4.5 `POST /api/plan`
- **Request:** `{"college_id":291823,"interests":["marine biology"],"budget_per_year":20000,"preferences":["low cost"]}` (`cip_code` optional override for the major).
- **Response 200:**
```json
{"plan":{
  "plan_id":"uuid","share_slug":"x7Kp2mQa","college_id":291823,"college_name":"...",
  "cip_code":"CIP4108","major_name":"Marine Biology and Marine Science",
  "source":"gradbuddy_live|gradbuddy_cached|deterministic",
  "line_items":[{"label":"Tuition & fees (4 yr)","amount":114416,"kind":"cost"},
                {"label":"Average grant aid (4 yr)","amount":-57616,"kind":"grant"},
                {"label":"Loans needed vs budget","amount":22384,"kind":"loan"}],
  "four_year_total_cost":56800,"projected_earnings_6yr":58900,
  "debt_load":22384,"payback_ratio":0.96,
  "narrative":{"headline":"...","why":"...","risks":["..."]},
  "llm_used":true},
 "gradbuddy_link":"https://...co-branded..."}
```
- **Behavior:** services/planner.py computes deterministic math (gross = sticker_price*4;
  grant aid = (sticker - net)*4; net_4yr = avg_net_price*4; debt_load = max(0, net_4yr -
  budget*4); payback_ratio = net_4yr / projected_earnings). GradBuddy Plan API is called
  first (live costs/grants/loans -> plan + co-branded link); on failure the cached sample
  plan (seed_data/sample_plan.json) is re-rendered for this college; on no cache the
  deterministic renderer alone. `source` records which path ran. LLM adds narrative only —
  numbers never come from the LLM (idea.md §4).
- **Errors:** 404 `college_not_found`; 422 `invalid_plan_request`.

### 4.6 `GET /api/share/{slug}`
- **Request:** path `slug` (8-char token from 4.5).
- **Response 200:** full plan object + college/major names (read-only view payload for
  Journey B). Never calls the LLM.
- **Errors:** 404 `share_not_found`.

### 4.7 `POST /api/saved-plans`
- **Request:** `{"plan_id":"uuid","label":"State University"}` (label <= 80 chars).
- **Response 201:** `{"saved_id":"uuid","plan_id":"uuid","label":"...","saved_at":"..."}`.
- **Errors:** 404 `plan_not_found`; 422 `invalid_label`.

### 4.8 `GET /api/saved-plans`
- **Response 200:** `{"saved_plans":[{"saved_id","label","saved_at","plan":{"college_name","major_name","four_year_total_cost","debt_load","share_slug"}}]}`.
- **Errors:** none.

### 4.9 `PUT /api/saved-plans/{saved_id}`
- **Request:** `{"label":"New label"}`. **Response 200:** updated row.
- **Errors:** 404 `saved_not_found`; 422 `invalid_label`.

### 4.10 `DELETE /api/saved-plans/{saved_id}`
- **Response 204** (no body). **Errors:** 404 `saved_not_found`.

### 4.11 `GET /api/compare`
- **Request:** query `?ids=saved1,saved2[,saved3]` (2-3 ids required).
- **Response 200:** `{"plans":[{"saved_id","label","college_name","major_name","four_year_total_cost","projected_earnings_6yr","debt_load","payback_ratio"}],"deltas":{"best_cost_saved_id","best_cost_amount","best_earnings_saved_id","best_earnings_amount","debt_spread"},"summary":"..."}` — all deterministic computed math (services/compare.py), zero LLM.
- **Errors:** 422 `need_two_to_three_plans`; 404 `saved_not_found`.

### 4.12 `POST /api/explain`
- **Request:** `{"context":"compare|plan","payload":{...the 4.11 or 4.5 object...}}`.
- **Response 200:** `{"sentences":["...1-4 strings..."],"llm_used":true|false}`.
- **Behavior:** LLM writes plain-language tradeoffs grounded in the payload numbers
  (§5.3 schema); LLM-down -> template sentences with the same numbers interpolated
  ("Option A costs $X less over four years; Option B projects $Y more in earnings.").
- **Errors:** 422 `invalid_context`.

---

## 5. LLM integration design

**Client:** `app/backend/llm.py`, adapted from the factory template. Env-configurable,
never hardcoded (state.json constraint):
- `VLLM_BASE_URL` (default `https://fih.luranix.win/v1`), `VLLM_MODEL` (default
  `Qwen4-35B-A3B-Abliterated`), `VLLM_API_KEY` (Bearer header; from `.env`, gitignored).
- OpenAI-compatible `POST {base}/chat/completions`; `temperature 0.2-0.4`, `max_tokens`
  per call, `response_format: json_object` for structured calls; 2 retries with
  exponential backoff, then raise (callers catch and fall back).
- Justification: the template's `HF_LLM_*` defaults point at a dead IP (state.json
  constraint), so the client is re-pointed at the verified tunnel and gains auth support.

### 5.1 Structured-output contract — intake parse
Prompt requires JSON only, exact schema:
```json
{"interests": ["string, 1-8 items, <=60 chars each"],
 "budget_per_year": "integer 1000-200000 or null",
 "preferences": ["string, 0-6 items, <=40 chars each"]}
```
Validation (backend, after `json.loads`): required keys present, types exact, lengths and
budget range enforced. On failure: one repair retry ("Return ONLY valid JSON matching the
schema"), then deterministic fallback (services/fallbacks.py: interest-category keyword map
+ budget regex `$20k` -> 20000). Response flags `llm_used` / `fallback`.

### 5.2 Structured-output contract — plan narrative (optional enrichment)
```json
{"headline": "string <=90 chars", "why": "string <=280 chars",
 "risks": ["string <=120 chars, 0-3 items"]}
```
Numbers are NEVER taken from the LLM — the prompt embeds the deterministic plan figures and
the LLM only writes prose around them. On failure: template narrative ("At {college}, four
years costs about ${net_4yr} after aid; your budget covers ${budget*4}.").

### 5.3 Structured-output contract — tradeoff explain
```json
{"sentences": ["string <=200 chars, 1-4 items, each citing at least one payload number"]}
```
Validation: count 1-4, length cap; on failure: deterministic template sentences built from
the same numbers (idea.md §4 "template sentences").

### 5.4 Which endpoints call the LLM, and when it's down
- **Calls LLM:** `POST /api/intake` (chat mode only), `POST /api/plan` (narrative only),
  `POST /api/explain`. `GET /health` makes a trivial `/models` probe (cached 30s).
- **Never calls LLM:** `/api/majors`, `/api/colleges`, `/api/compare`, `/api/saved-plans`
  (all CRUD), `/api/share/{slug}`.
- **LLM-down behavior:** every call site is wrapped try/except -> fallback path runs, the
  response still returns 200 with `llm_used:false` and a `fallback`/template marker. The
  full demo loop (intake -> majors -> plan -> compare -> share) completes with zero AI
  calls — idea.md testable claim (c), enforced by pytest (monkeypatched `llm.chat` raising).

---

## 6. Demo-arc data flow (one sentence of input -> financed plan on screen)

Type "I like marine biology, budget $20k/year" -> `POST /api/intake` (Qwen parses to
structured interests; regex/keyword fallback if the LLM is down) -> `GET /api/majors`
(SQLite-joined Scorecard cache returns marine-biology majors at budget-fitting colleges
with real cost/earnings/graduation bars) -> one click -> `POST /api/plan` (deterministic
4-year math + GradBuddy live/cached financed plan + co-branded link + optional Qwen
narrative) -> save -> `GET /api/compare` on two saved plans (computed 4-year total,
earnings, debt deltas) -> share link (`GET /api/share/{slug}`) to a counselor.

---

## 7. Caching strategy

- **Scorecard extracts seeded week 1** (idea.md §5): `seed.py` populates colleges/majors/
  major_outcomes from curated fixtures; `scorecard.py` writes every live fetch into
  `scorecard_extracts` (cache_key -> payload, fetched_at) so refreshes are idempotent and
  offline-safe.
- **Demo majors pre-computed:** marine biology, nursing, business, computer science,
  education, psychology — the exact demo path has zero live dependency (idea.md §6 risk 2).
- **GradBuddy:** `seed_data/sample_plan.json` caches a real plan response; the deterministic
  renderer re-shapes it per college when the live API is gated/down (idea.md §6 risk 1).
- **Health probe:** LLM reachability cached 30s to keep `/health` sub-100ms.
- Justification: cache-first reads make every demo interaction sub-2s and every outage a
  non-event (opportunity.md T4: dependency on unreliable external services).

---

## 8. Error handling + validation strategy

- Pydantic models on every request body/query; length caps (intake text <= 500 chars,
  labels <= 80, slug format `^[A-Za-z0-9_-]{6,16}$`).
- Uniform error envelope (§4); upstream failures degrade to cache/fallback with an honest
  `source`/`llm_used`/`fallback` flag instead of 5xx — the product never hard-fails on an
  outage (LLM-firewall doctrine, opportunity.md §4).
- SQLite: parameterized queries only; `init_db()` idempotent (`IF NOT EXISTS`); WAL for
  concurrent read demo + seed writes.
- Frontend: `api.ts` normalizes the error envelope into typed states; every view has
  designed loading/empty/error states (manifesto "Details" rule).

## 9. Security notes

- No secrets in the repo: `app/backend/.env` gitignored (VLLM_API_KEY, SCORECARD_API_KEY,
  GRADBUDDY_API_KEY); `.env.example` committed with placeholder values only.
- Input validation server-side (Pydantic) + client-side pre-validation; share slugs are
  random 8-char URL-safe tokens (not enumerable, read-only).
- CORS: template default (`*`) acceptable for a hackathon demo; noted for the write-up.
- No paid AI APIs anywhere; LLM base URL/model from env only (state.json constraint).

## 10. Performance notes

- Cache-first reads hit SQLite only: sub-10ms; the demo's slowest step is the chat-intake
  LLM call (~1-3s on local vLLM) — mitigated by the instant form path and a loading state.
- Plan generation: deterministic math < 100ms; optional narrative capped at 20s timeout,
  non-blocking for the plan card (card renders with `llm_used:false` if it's slow).
- Compare + share + saved CRUD: pure SQLite math/reads, instant.
- Frontend: Vite dev server :8302 proxies `/api` -> :8301 (vite.config.ts); no client-side
  chart library to download.

## 11. Accessibility notes (manifesto compliance)

- Identity-first design via `src/identity/tokens.css` (hf-design replaces wholesale in
  Phase 6); AA contrast minimum enforced by tokens, not per-component hexes.
- Keyboard navigation + visible focus on every interactive element; focus moves to the new
  view's heading on route change (state-machine views, hash routing).
- Semantic landmarks (`main`, `nav`, sections with headings); data bars carry `role="img"`
  + `aria-label` with the real numbers ("Cost: $14,200 per year, fits budget").
- Motion honors `prefers-reduced-motion` via the `--motion` token; all transitions explain
  state changes (loading -> loaded), none decorative.

## 12. Testing strategy

- **Backend pytest** (`app/backend/tests/`): test_db (schema), test_seed (row counts +
  known-college cached fields, e.g. a seeded institution has non-null avg_net_price,
  grad_rate_pct, and a marine-biology outcomes row — idea.md claim (a)), test_scorecard /
  test_gradbuddy (mocked HTTP, cache-hit path asserts no network), test_planner (math:
  totals == sum of line items), test_intake (chat + form + LLM-down fallback), test_plans
  (plan shape, CRUD round-trip, share slug), test_majors (ranking + budget filter, no-key
  mode), test_compare / test_explain (delta math exact; LLM-down -> template sentences),
  test_health (200 + shape), test_e2e (full loop via TestClient incl. monkeypatched
  `llm.chat` raising — idea.md claim (c)).
- **Frontend vitest + @testing-library/react** (`src/**/*.test.tsx`): format.ts (currency/
  delta rendering), router.ts (hash parse/emit), each view component (renders states,
  keyboard-activatable), App.test.tsx (route -> view mapping with mocked fetch).
- **Verify commands** per task live in plan/tasks.json (`verify` field) — every task ends
  in an executable check, never "looks done".

---

## 13. NEEDS-HUMAN items (operator actions, not build tasks)

1. **Register a free College Scorecard API key** at collegescorecard.ed.gov (idea.md §5:
   "Register for a free key early") — needed only for live refresh; the seeded cache
   works without it.
2. **GradBuddy API access**: register at uat.gradbuddy.io/developers and contact them
   (the Dec 20 workshop "Packing Your Knapsack for College: Big Life Decisions as
   Optimization Problems" is the sanctioned contact point; attendance form still due by
   Jan 18 4pm CST for the bonus). Cached sample plan covers the gap if access is gated.
3. **Confirm `VLLM_API_KEY`** is present in `app/backend/.env` (pattern: ~/ThatGuyBot/.env,
   `sk-basalt-...`); never commit it.
