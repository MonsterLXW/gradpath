# GradPath — Technical Explanation (judge-readable)

The mission §6 technical substance, grounded in the repo: `plan/architecture.md`, `plan/architecture.mmd`,
`app/backend/llm.py`, `app/backend/prompts.py`, `app/backend/services/`, `qa/report.md`, `qa/security.md`,
`qa/integration.json`, `app/backend/scripts/run_demo.md`. Every figure cited below is verified — no invented
benchmarks.

---

## 1. Model selection — why Qwen4-35B-A3B-Abliterated, self-hosted

GradPath's inference backend is a **self-hosted vLLM** serving **Qwen4-35B-A3B-Abliterated** at
`https://fih.luranix.win/v1` (OpenAI-compatible), configured entirely by environment
(`VLLM_BASE_URL` / `VLLM_MODEL` / `VLLM_API_KEY`; the tunnel requires the Bearer key on **every** route
including `/v1/models`). Why this model, served this way:

- **Open-weight / no paid AI APIs** — the binding constraint (idea.md §5: "No paid AI APIs"). Self-hosted
  inference is free at demo scale and removes per-token cost anxiety from the product design.
- **Privacy** — the only thing that leaves the machine for inference is the student's **interest sentence**,
  and it goes to our own endpoint: no third-party data egress (verified, qa/security.md §2 data/privacy).
- **Multimodal-capable, 1M-token context** — headroom for the structured-output contracts (intake /
  narrative / explain) and for future image-based intake (e.g. a syllabus or financial-aid letter photo)
  without re-platforming.
- **Reliability + portability** — vLLM is the high-throughput OpenAI-compatible inference server; the client
  (`llm.py`) is env-configurable and never hardcoded, so the endpoint can move (or the model can be swapped)
  without code changes. The structured-output contract is the schema, not the provider.

The architecture deliberately keeps the provider interchangeable: every call site is wrapped so a dead
endpoint degrades to the deterministic fallback instead of failing (the LLM-firewall, §5 below).

## 2. Inference pipeline — prompt builders → json_mode → validators → repair retry → fallback

Five stages, all in the backend (`llm.py`, `prompts.py`, `services/fallbacks.py`):

1. **Prompt builders (3 templates, `prompts.py`).** Each template fixes an exact JSON output schema:
   - **Intake:** `{"interests": [1–8 strings ≤60 chars], "budget_per_year": integer 1000–200000 or null,
     "preferences": [0–6 strings ≤40 chars]}`.
   - **Plan narrative (optional enrichment):** `{"headline": ≤90 chars, "why": ≤280 chars, "risks": [0–3 ×
     ≤120 chars]}` — prose only; the deterministic plan figures are embedded in the prompt as FINAL values.
   - **Tradeoff explain:** `{"sentences": [1–4 strings ≤200 chars, each citing at least one payload
     number]}`; the compare payload is truncated to 4,000 chars before prompting.
2. **json_mode.** Structured calls set `response_format: {"type": "json_object"}` (`llm.py` chat()).
3. **Schema validators.** After `json.loads`, the backend enforces required keys, exact types, length caps,
   and the budget range (1000–200000 or null). A response that fails validation is not trusted.
4. **Repair retry.** Exactly one repair attempt ("Return ONLY valid JSON matching the schema") before the
   fallback runs. Transport-level faults additionally get 2 retries with exponential backoff (0.5s, 1s) in
   `llm.py`, then raise `RuntimeError` carrying the last failing exception.
5. **Deterministic fallback (`services/fallbacks.py`).** Interest-category keyword map + budget regex
   (`$20k` → 20000) for intake; template narrative for the plan card ("At {college}, four years costs about
   ${net_4yr} after aid; your budget covers ${budget×4}."); template sentences for explain, built from the
   same payload numbers. Responses carry honest flags: `llm_used` / `fallback` / `narrative_fallback`.

**Client parameters (verified in `llm.py`):** `temperature=0.3`, `max_tokens=1200`, `timeout=60` default
(narrative call sites are capped tighter — architecture.md §10 caps the optional narrative at 20s and makes
it non-blocking, so the plan card renders even if prose is slow; health probe timeout 3s), `retries=2`.

**Which endpoints call the LLM:** `POST /api/intake` (chat mode only), `POST /api/plan` (narrative only),
`POST /api/explain`. **Never:** `/api/majors`, `/api/colleges`, `/api/compare`, saved-plans CRUD,
`/api/share/{slug}` — all deterministic. `GET /health` makes a trivial `/models` probe (3s timeout, never
raises, memoized 30s) so "is the AI up?" is a glance, not a hammer.

## 3. Data flow — the architecture.mmd chain in prose

The demo-arc chain (plan/architecture.mmd, idea.md §7):

1. **One sentence of input** → `POST /api/intake`. Chat path: Qwen parses to structured interests/budget/
   preferences (json_mode + validators + repair retry + fallback). Form path: zero AI, validated pass-through.
2. → `GET /api/majors`. Deterministic lookup joining `majors → major_outcomes → colleges` from SQLite; ranked
   by category match then budget fit (`avg_net_price <= budget_per_year`); cache-first — live Scorecard
   refresh only on cache miss with a key present. Returns real cost/earnings/graduation figures per college.
3. → one click → `POST /api/plan`. `services/planner.py` computes the deterministic math:
   gross = `sticker_price×4`; grant aid = `(sticker − net)×4`; net_4yr = `avg_net_price×4`;
   debt_load = `max(0, net_4yr − budget×4)`; payback_ratio = `net_4yr / projected_earnings`.
   GradBuddy Plan API is tried first (live costs/grants/loans → plan + co-branded link); on failure the
   cached sample (`seed_data/sample_plan.json`) is re-rendered for the college; on no cache the deterministic
   renderer alone. `source` records which path ran (`gradbuddy_live | gradbuddy_cached | deterministic`).
   The LLM adds narrative only — numbers never come from the LLM.
4. → save (`POST /api/saved-plans`, label ≤80 chars) → `GET /api/compare?ids=…` on 2–3 saved plans:
   deterministic delta math (`services/compare.py`) — best cost, best earnings, debt spread, summary. Zero LLM
   for the numbers; `POST /api/explain` optionally words the tradeoffs (LLM or template).
5. → share: each plan carries an 8-char URL-safe `share_slug` (`secrets.token_urlsafe(6)`, 48 bits of
   entropy, UNIQUE constraint, format-gated) → `GET /api/share/{slug}` renders the read-only partner view
   (Journey B). Never calls the LLM.

**Data layer:** SQLite (`data/gradpath.db`, WAL mode), six tables — `colleges`, `majors`, `major_outcomes`,
`scorecard_extracts` (raw API payloads, cache_key → payload + fetched_at, so refreshes are idempotent and
offline-safe), `plans`, `saved_plans` (split so a generated plan can be shared/saved many times without
duplication). Parameterized queries only; `init_db()` idempotent. Seed scale (verified run output,
run_demo.md §a.1): 33 colleges / 44 majors / 1,452 major_outcomes rows / 1 scorecard_extracts.

## 4. Performance evidence (measured, not asserted)

- **Production build:** `npm run build` (`tsc -b && vite build`) — `✓ 45 modules transformed`,
  `dist/assets/index-CQ4JihhC.js 288.83 kB`, `index-nFez5Apq.css 69.08 kB`, `✓ built in 1.51s`
  (qa/report.md §1).
- **Integration gate:** 18/18 live checks against the running stack, all 200/201 — including the frontend
  shell and the `/api` proxy path (qa/integration.json, summary "18/18 passed").
- **Test runtime:** backend 290 tests in 80.38s; frontend 111 tests (9 files) in 6.55s (qa/report.md §1,
  qa/security.md §3).
- **Latency design (architecture.md §10):** cache-first reads hit SQLite only — sub-10ms; the demo's slowest
  step is the chat-intake LLM call (~1–3s on local vLLM), mitigated by the instant form path and a loading
  state; plan generation deterministic math <100ms; optional narrative capped at 20s and non-blocking (the
  card renders with `llm_used:false` if it's slow); compare/share/CRUD are pure SQLite math/reads, instant;
  `/health` stays sub-100ms via the 30s-memoized probe.
- **Demo reliability:** every external dependency sits behind a cache-or-fallback adapter, so the core loop
  completes with **zero live network calls** at demo time (architecture.md §1, §7).

## 5. Evaluation — how we know the AI and the math are right

- **Schema-validator tests:** intake/narrative/explain shapes, length caps, and range enforcement are covered
  by the backend suite (architecture.md §12: test_intake, test_plans, test_explain).
- **Fallback tests:** every LLM call site has an LLM-down test — `test_e2e.py` step 9 runs the full loop with
  the real `llm.chat` unstubbed against a dead `VLLM_BASE_URL` (expect `llm_used:false`, `fallback:true`,
  `narrative_fallback:true`, every step 200). Component tests cover the fallback stamps
  (`Template · Fallback`, `Zero-AI · deterministic` — CompareView.test.tsx).
- **Independent plan-math recomputation (QA, qa/report.md §2):** the plan arithmetic was re-derived by hand,
  not trusted from the app — ASU Tempe: 24,936×4 = 99,744; (24,936−11,480)×4 = 53,824;
  99,744−53,824 = 45,920; 45,920/58,900 = 0.78 ✓. CC Denver: 18,432−7,472 = 10,960 ✓, 0.22x ✓.
  Compare deltas: cost gap +$34,960 (45,920−10,960) ✓, earnings gap +$8,200 (58,900−50,700) ✓.
  Explain grounding: 76.1% = 34,960/45,920 ✓ — every AI sentence's number checked against the payload.
- **Groundedness rule:** explain sentences must cite at least one payload number (schema-enforced), and the
  QA browser pass verified all 4 Qwen sentences were number-grounded.
- **E2E breadth:** 10 journey tests via TestClient, hermetic (throwaway temp DBs, zero live network) —
  safe to run any time (run_demo.md §Verification).

## 6. Failure cases — all proven by tests

| Failure | Behavior | Honesty surface | Proven by |
|---|---|---|---|
| **LLM down / slow** | Full loop completes with zero AI calls: keyword intake + `$20k` regex, template narrative (plan's own numbers interpolated), template explain; deterministic totals untouched | `llm_used:false` · `fallback:true` · `narrative_fallback:true`; `/health` reports `llm_reachable:false`, never a 5xx | `test_e2e.py` step 9 (real `llm.chat` vs dead `VLLM_BASE_URL`) |
| **GradBuddy API gated / unreachable** | Cached sample plan re-rendered for the chosen college; co-branded link still present | `source: gradbuddy_cached` badge | `test_e2e.py` step 4 (cached) + step 4b (live-mocked); run_demo.md §d |
| **Scorecard no key / rate-limited** | Seeded SQLite cache serves cost/graduation/earnings; zero HTTP | `provenance: seeded / cached` stamps on `/api/majors` + `/api/colleges` | `test_e2e.py` step 3 (data bars + budget_fit + warmed extract cache); test_majors no-key mode |
| **Malformed input / bad slug** | Uniform error envelope `{"error":{"code","message"}}`; 422 `invalid_intake` / `invalid_params` / `invalid_plan_request` / `invalid_label` / `invalid_context`; designed 404 for share slugs | snake_case codes; bounded echo (slug ≤16 chars); no stack traces in client payloads | qa/security.md §2 (error-envelope + 500 hygiene, live probes); SEC-2 fix |
| **Prompt injection** | Bounded three ways: json_mode + strict schema validators; one repair retry then deterministic fallback; plan numbers computed by `planner.py` and embedded as FINAL figures — injected text cannot alter plan math | schema caps (lengths/counts/ranges) | qa/security.md §2 (prompt injection); prompts.py schemas |

**Design doctrine (idea.md §4, opportunity.md §4):** the product never hard-fails on an outage — every
upstream failure degrades to cache/fallback with an honest `source` / `llm_used` / `fallback` flag instead of
a 5xx. The fallback story is part of the visual identity (the source/fallback stamps), not an afterthought
(design-brief.md §1).

---

## One-paragraph summary (for the Devpost "how it was built" field)

GradPath is a two-process web app: a FastAPI backend (port 8301) owning all data, plan math, and LLM calls,
and a React 19 + Vite SPA (port 8302) rendering a six-view ledger journey. Inference is a self-hosted vLLM
(Qwen4-35B-A3B-Abliterated, OpenAI-compatible, env-configurable) behind a structured-output contract —
`json_mode` + strict schema validators + one repair retry + deterministic fallback — so the full loop
(intake → majors → plan → compare → share) completes even with the model unreachable. College Scorecard data
is cache-first in SQLite (six tables, WAL); the GradBuddy Plan API degrades live → cached sample →
deterministic renderer, with the co-branded link always present. All plan numbers are deterministic
(gross/grant/net/debt/payback computed by `services/planner.py`); the LLM writes prose around final figures
and never sources a number. Verified: 290 backend + 111 frontend tests green, 18/18 live integration gate,
10 e2e journey tests including the LLM-down full loop, independent plan-math recomputation in QA, AA
contrast math (13.41:1 → 4.97:1), 0 npm-audit vulnerabilities, pip-audit clean across 183 packages, and a
production build of 45 modules / 288KB JS.