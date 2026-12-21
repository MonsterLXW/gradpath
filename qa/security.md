# GradPath — Phase 9 Security Audit (gate document)

**Date:** 2026-12-21 · **Agent:** hf-security · **Stack live throughout:** backend `http://127.0.0.1:8301`, frontend `http://127.0.0.1:8302` — neither server was stopped (re-probed 200/200 after all edits).

**GATE STATUS: PASS — no unfixed Critical/High.** 0 Critical, 0 High, 1 Medium, 6 Low, 1 Info. 2 findings fixed in code + re-verified (290 backend tests, 111 frontend tests, build green); 6 accepted as demo-scope limitations with recommended fixes recorded below.

---

## 1. Findings table

| ID | Severity | Area | Finding | Evidence | Status |
|---|---|---|---|---|---|
| SEC-1 | Medium | CORS / config | Committed default `allow_origins` included `"*"` alongside the named origin — effectively a wildcard CORS posture, while architecture §9 and the audit scope call for a named-origin committed default (env-overridable `FRONTEND_ORIGIN`). Live preflight probe confirmed `access-control-allow-origin: *`. | `app/backend/main.py:221-229` (post-fix); pre-fix `allow_origins=[FRONTEND_ORIGIN, "*"]` | **FIXED** — `allow_origins=[FRONTEND_ORIGIN]` (default `http://localhost:8302`, main.py:41/226); methods/headers stay permissive per §9 template default |
| SEC-2 | Low | Input validation | `GET /api/share/{slug}` accepted any unbounded string; the §8 slug format `^[A-Za-z0-9_-]{6,16}$` was not enforced and the error message echoed arbitrarily long input verbatim (live probe: 300-char slug echoed in full). | `app/backend/routers/plans.py:73-77, 496-512` | **FIXED** — `SLUG_PATTERN` gate at the top of `get_share` (plans.py:508): malformed slug → 404 `share_not_found` in the uniform envelope, echo bounded to `slug[:16]`; valid-format unknown slugs still hit the DB lookup |
| SEC-3 | Low | Auth / authz | No user accounts, no ownership model on saved-plans / share / compare endpoints — anyone can relabel or delete any saved plan. By design for a single-user demo (architecture §1: "What is deliberately NOT built: no auth"). | `app/backend/routers/plans.py` (all CRUD routes); architecture §1 | **ACCEPTED** — future work: user/session layer + ownership-scoped saved plans before multi-tenant production |
| SEC-4 | Low | Response headers | No security headers (`X-Content-Type-Options`, `X-Frame-Options`/CSP `frame-ancestors`, `Referrer-Policy`). Optional for a hackathon demo per audit scope; JSON API + hash-route SPA, low exposure. | live probe: only `server: uvicorn` + content headers | **ACCEPTED** — recommended fix: small middleware in `main.py` adding `nosniff`, `DENY` (or CSP frame-ancestors), `strict-origin-when-cross-origin` |
| SEC-5 | Low | Supply chain | Floating version specs: `requirements.txt` uses `>=` (no backend lockfile); `package.json` uses `^`. Audits are clean at current resolutions (see §3), so no bump was needed. | `app/backend/requirements.txt:1-5`; `app/frontend/package.json:12-27` | **ACCEPTED** — recommended fix: pin exact versions / add a requirements lock for reproducible demo clones |
| SEC-6 | Low | Rate limiting | No rate limits on any endpoint, including the LLM-backed `/api/intake`, `/api/plan`, `/api/explain` (local demo stack only). | all routers | **ACCEPTED** — future work: per-IP limits + LLM concurrency cap before any public deployment |
| SEC-7 | Low | Upstream data trust | `co_branded_link` from the (possibly live) GradBuddy response is rendered as an `href` without scheme validation; a compromised/MITM'd upstream could return a `javascript:` URL. Mitigations present: `rel="noopener noreferrer"`, https-only fallback constant, trusted partner endpoint. | `app/frontend/src/components/PlanCard.tsx:357-362`; `app/backend/gradbuddy.py:154-179` | **ACCEPTED** — recommended fix: require `http`/`https` scheme in `gradbuddy._try_live_plan` before passthrough |
| SEC-8 | Info | Config hygiene | `app/backend/.env` does not exist in the working tree; the live `VLLM_API_KEY` is supplied via process environment at launch. Verified the real key never lands in committed files (see §2). | `app/backend/.env.example` (placeholders only); architecture §13 item 3 | **ACCEPTED** (verified clean) — operator note: keep provisioning the key via env/`.env` (gitignored) on demo machines; never commit it |

---

## 2. Checked and clean (what was actually verified — no false all-clears)

**Secrets (scope 1).** Grepped all code, configs, the built frontend bundle (`dist/`), and full git history (`git log --all -p`) for `sk-` literals, `Bearer` strings, private-key blocks, and high-entropy assignments: only `.env.example` placeholders (`sk-your-key-here`, `your-scorecard-key`, `your-gradbuddy-key`) — permitted by scope. Real-key fragment scan across history + working tree: 0 hits. `.gitignore` (root) and `app/backend/.gitignore` cover `.env`, `.env.*`, `*.db`, `data/*.db*` — confirmed with `git check-ignore -v` (`.env` → backend .gitignore:6, `data/gradpath.db` → backend .gitignore:12); `git ls-files` shows the DB is untracked. No secrets in the built JS/CSS bundle.

**SQL injection (scope 3).** `db.py`: every data value is a bound `?` parameter; f-strings appear only in table/column *identifiers* drawn from module allowlists (`TABLES`, `COLLEGE_FIELDS`, `MAJOR_FIELDS`, `OUTCOME_FIELDS`, `PLAN_FIELDS`, `SAVED_PLAN_FIELDS`) and in generated `set_clause` fragments built from those allowlisted keys (`_update_row`, db.py:115-135). `routers/compare.py:97-107` `_SAVED_COMPARE_SQL` is a constant with a bound parameter. `db.list_major_college_rows` (db.py:348-394) builds clauses from constants, values bound. No string-concatenated user input anywhere; no `eval`/`exec`.

**XSS (scope 3).** Zero `dangerouslySetInnerHTML` / `innerHTML` / `document.write` / `eval` / `new Function` in `app/` (grep over ts/tsx/js/html/py). All API data renders through escaped JSX. `api.ts` applies `encodeURIComponent` to path segments (share slug, saved id) and `URLSearchParams` for query strings. The only raw-value surface is the `href` note in SEC-7.

**Prompt injection (scope 3).** User text is embedded in LLM prompts (`prompts.build_intake_prompt`, prompts.py:70-80) but damage is bounded three ways: (1) `response_format: json_object` + strict schema validators — intake: interests 1-8 strings ≤60 chars, `budget_per_year` integer 1000-200000 or null, preferences 0-6 ≤40 chars (prompts.py:212-242); narrative: prose-only schema (headline ≤90 / why ≤280 / risks 0-3 ×120, prompts.py:245-277); explain: 1-4 sentences ≤200 chars each containing a digit (prompts.py:280-301); (2) exactly one repair retry, then deterministic fallback (`services/fallbacks.py`); (3) plan numbers are computed by `services/planner.py` and never taken from the LLM — the narrative prompt embeds them as FINAL figures (prompts.py:125-144) and the router only writes `plan["narrative"]` (routers/plans.py:465-468), so injected text cannot alter plan math. Explain payload truncated to 4000 chars (prompts.py:147-159).

**SSRF (scope 3).** Scorecard / GradBuddy / vLLM base URLs are env-only (`SCORECARD_API_URL`, `GRADBUDDY_API_URL`, `VLLM_BASE_URL` — scorecard.py:130-132, gradbuddy.py:72-74, llm.py:51), never per-request user-controlled. No endpoint fetches a user-supplied URL. Keys ride as query params / Bearer headers per each API's documented convention; placeholder keys (`PLACEHOLDER_KEYS`) suppress live calls entirely.

**Input validation (scope 5).** Matches the scope contract exactly: intake text 1-500 (`StringConstraints`, routers/intake.py:73-75), interests 1-8 × ≤60 (intake.py:67-69, 93), `budget_per_year` int 1000-200000 or null (intake.py:94 `ge=1000, le=200000`; plan path `BUDGET_MIN/MAX = 1000, 200000`, plans.py:66), preferences 0-6 × ≤40 (intake.py:70-72, 95-97); plan request `college_id` positive int + normalized `cip_code` (plans.py:219-237); saved label ≤80 on both POST and PUT (plans.py:539-546, 602-611); `/api/majors` + `/api/colleges` query params hand-parsed with ranges and allowlists (category / control / level / state / limit, majors.py:145-245). Error codes are snake_case per §4 (`invalid_intake`, `invalid_params`, `invalid_plan_request`, `invalid_label`, `invalid_context`, `invalid_payload`).

**Error envelope + 500 hygiene (scope 5/7).** Uniform `{"error":{"code","message"}}` for `ApiError`, plain `HTTPException` (status-derived codes), `RequestValidationError` (422), and unhandled exceptions (500 → "Internal server error", traceback stays in the server log — main.py:137-181). Live probes confirmed: unknown route → `{"error":{"code":"not_found",...}}`; `PUT /health` → `method_not_allowed`; malformed JSON body → `validation_error` ("1: JSON decode error"); empty intake text → `invalid_intake` ("text: String should have at least 1 character"). No stack traces in any client payload. `/health` leaks no internals (only `status`, `llm_model`, `llm_reachable` per §4.1; probe memoized 30s, never raises — main.py:92-117).

**Share-link entropy/uniqueness (scope 4).** `db.generate_share_slug()` = `secrets.token_urlsafe(6)` → 6 random bytes = 48 bits of entropy over the 8-char `[A-Za-z0-9_-]` URL-safe alphabet (db.py:463-466); not enumerable; `plans.share_slug` carries a UNIQUE constraint (schema.sql:62) and tests pin the 8-char format (test_plans.py:178). Collision would surface as an IntegrityError → 500 envelope; probability is negligible at demo scale (noted as future-work: retry-on-collision).

**Data / privacy (scope 6).** No PII collected or logged: uvicorn access logs carry path/query only; interests are non-PII category labels; `intake_json` stores only the interests/budget/preferences echo. Seed data is curated and fictional-realistic (`seed_data/colleges.json` note: real institution names, plausible Scorecard-style approximations, internally consistent `avg_net_price < sticker_price`). Runtime DB (`data/gradpath.db`) gitignored and untracked. LLM egress = the interest sentence only, to the SELF-HOSTED endpoint `https://fih.luranix.win/v1` — no third-party data egress (ready for the Devpost AI-disclosure paragraph).

---

## 3. Dependency audit (scope 2) + fixes re-verification

| Check | Result |
|---|---|
| `npm audit` (frontend, live registry) | **found 0 vulnerabilities** |
| `pip-audit --progress-spinner off -f columns -d` (backend env, incl. transitive) | **audited 183 packages — no known vulnerabilities found** |
| Installed backend versions (all current, no bumps required) | fastapi 0.165.1 · uvicorn 0.55.0 · requests 2.34.2 · httpx 0.28.1 · pydantic 2.14.1 · starlette 1.10.0 · anyio 4.15.1 · h11 0.16.0 · pytest 9.2.0 (Python 3.14.7) |
| Frontend | react/react-dom ^19, vite ^7, vitest ^5.1.2, typescript ^5.7 — lockfile pins resolutions; audit clean |

No dependency changes were applied (nothing vulnerable to fix); SEC-5 records the pinning recommendation.

**Fixes applied (2 files + 2 test files, +50/−3 per `git diff --stat`):**
1. `app/backend/main.py` — CORS `allow_origins=[FRONTEND_ORIGIN]` (named-origin committed default, env-overridable; comment updated).
2. `app/backend/routers/plans.py` — `import re`; `SLUG_PATTERN = re.compile(r"[A-Za-z0-9_-]{6,16}")` (plans.py:77); format gate at the top of `get_share` (plans.py:508) → 404 `share_not_found` with bounded echo for malformed slugs.
3. New tests: `tests/test_health.py:119` `test_cors_default_names_origin_not_wildcard` (matching origin echoes exactly; unrelated origin gets no wildcard ACAO) and `tests/test_plans.py:362` `test_share_malformed_slug_404_envelope` (malformed + 200-char slug → 404 envelope, message ≤60 chars).

**Re-verification (all green):**
- `python -I -m pytest tests/ -q` (app/backend): **290 passed in 80.38s** (was 288; +2 new security tests, 0 regressions).
- `npm test` (app/frontend): **Test Files 9 passed / Tests 111 passed** (no frontend source changed — confirms nothing broke).
- `npm run build`: **green** — `✓ 45 modules transformed`, asset hashes identical to the QA report (`index-CQ4JihhC.js`, `index-nFez5Apq.css`).
- Live stack re-probed after edits: backend `/health` 200, frontend 200 (never stopped). Note: uvicorn runs without `--reload`, so the fixes take effect in the live process at the next orchestrator restart; demo behavior is unchanged meanwhile (the frontend calls the API same-origin through the vite preview proxy, so CORS is not exercised in the demo path).

No git commits were made (orchestrator commits); `state.json` untouched.

---

## 4. Accepted limitations — future-work notes for the Devpost write-up

1. **Auth/ownership (SEC-3):** demo is single-user by design; production path = user accounts + sessions + ownership-scoped saved plans and share management.
2. **Rate limiting (SEC-6):** add per-IP throttling and an LLM concurrency cap before public deployment (protects the vLLM endpoint from abuse).
3. **Security headers (SEC-4):** add `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` (or CSP `frame-ancestors`), `Referrer-Policy: strict-origin-when-cross-origin` via a small middleware.
4. **Dependency pinning (SEC-5):** exact-pin `requirements.txt` (or add a lock) for reproducible demo clones; keep `npm audit` + `pip-audit` in the release checklist.
5. **Upstream link scheme (SEC-7):** validate `http`/`https` on `co_branded_link` at the gradbuddy.py boundary.
6. **Share-slug collision retry (SEC-4 verification note):** optional retry-on-IntegrityError for pathological scale.
7. **Demo-machine config (SEC-8):** provision `VLLM_API_KEY` via env or gitignored `.env` on demo machines (architecture §13 item 3); never commit it.
8. **AI-disclosure paragraph material (verified):** LLM calls send only the interest sentence to a self-hosted vLLM endpoint (no third-party egress); plan numbers are deterministic and never LLM-sourced; every upstream has a cached fallback (LLM-firewall).

---

## 5. Gate verdict

**No unfixed Critical/High.** 0 Critical, 0 High, 1 Medium (SEC-1, fixed), 6 Low (SEC-2 fixed; SEC-3…SEC-7 accepted with recommended fixes; SEC-8 Info accepted/verified), 0 open code defects. All fixes re-verified: 290 backend + 111 frontend tests green, build green, live stack healthy and never stopped. **Phase 9 security gate: PASS.**