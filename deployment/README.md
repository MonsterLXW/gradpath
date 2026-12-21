# GradPath — Deployment-Prep Package (Phase 10)

**Status: PREPARED ONLY — nothing published.** No repo created, no accounts, no cloud deploy.
Publishing is the operator's decision (see `checklist.md` for the NEEDS-HUMAN list).
The demo runs fine WITHOUT Docker; the container configs here are an optional local-only path.

**Reference stack (live, was not stopped by this phase):**
backend `http://127.0.0.1:8301` (uvicorn) · frontend `http://127.0.0.1:8302` (vite preview serving `dist/`, `/api` + `/health` proxied).
Probed healthy during deploy-prep: `/health` → `{"status":"ok","llm_model":"Qwen4-35B-A3B-Abliterated","llm_reachable":true}`, frontend index 200, `/api/majors` via proxy 200.

**Files in this folder**

| File | Purpose |
|---|---|
| `README.md` | This package: build verification, env matrix, deployment options, demo-day readiness |
| `deploy-notes.md` | Exact hosting commands (static host + API host), CORS tightening, network-reachability notes |
| `.env.example` | Deployment-context env template (placeholders only — never real secrets) |
| `docker-compose.yml` | OPTIONAL local-only container stack (backend :8301 + frontend :8302) |
| `Dockerfile.backend` | Backend image (python:3.14-slim, uvicorn, no --reload) |
| `Dockerfile.frontend` | Frontend image (node build → nginx serving `dist/`) |
| `nginx.conf` | nginx server block for the frontend image (SPA + `/api` proxy) |
| `checklist.md` | Pre-submission checklist mapped to the official competition requirements |

---

## a. Production build verification

**Verified by running it during this phase (not assumed):**

```
cd app/frontend
npm run build          # = tsc -b && vite build
```

Result: green. `dist/` contains `index.html` + hashed `assets/index-*.js` / `assets/index-*.css` + `favicon.svg` (+ bundled `fonts/` woff2). QA (Phase 9) measured `✓ 45 modules transformed`, `dist/index.html 1.30 kB`, CSS 69.08 kB, JS 288.83 kB, `✓ built in ~1.5s`; the deploy-prep re-run reproduced the same green build.

**Backend production run (no `--reload`):**

```
cd app/backend
python -m uvicorn main:app --host 0.0.0.0 --port 8301
```

- `--host 0.0.0.0` only when the machine should be reachable off-box (container/LAN); `127.0.0.1` for a local-only demo.
- The `HOST`/`PORT` env vars are honored by the `python main.py` entrypoint (same app, same defaults :8301); uvicorn CLI flags win when you pass them.
- Seed first if the DB is missing (idempotent, safe to re-run): `python -I seed.py` → expects `colleges: 33, majors: 44, major_outcomes: 1452, scorecard_extracts: 1 (cache_key 'gradbuddy:sample_plan')`.
- Frontend production preview (serves `dist/`, inherits the `/api` + `/health` proxy): `npm run preview -- --port 8302`.

Full operator runbook (startup, video script, LLM-down rehearsal, teardown) already exists — `app/backend/scripts/run_demo.md`. This package aligns with it and does not duplicate it.

---

## b. Environment matrix

Every variable the app reads (from `app/backend/.env.example` + code), with purpose, default, and demo necessity. The backend's `.env` loader (`llm.py`) is best-effort and **env wins**: process environment overrides the file, and the file only fills missing vars.

| Variable | Purpose | Default (code) | Required for the demo? |
|---|---|---|---|
| `VLLM_BASE_URL` | OpenAI-compatible self-hosted vLLM endpoint (architecture §5). Egress = the interest sentence only. | `https://fih.luranix.win/v1` | **No** — the LLM-firewall fallback completes the full loop without it. **Yes for the AI moment.** Must be network-reachable from wherever the backend runs (Cloudflare tunnel to a Tailscale IP — it changed once already; probe `GET {VLLM_BASE_URL}/models` before demo day). |
| `VLLM_MODEL` | Model id sent in chat requests. | `Qwen4-35B-A3B-Abliterated` | Same as above — no for the loop, yes for the AI moment. |
| `VLLM_API_KEY` | Bearer key for the vLLM endpoint (required on EVERY route incl. `/v1/models`). | `""` (empty → unauthenticated calls fail) | **No for the loop; yes for the AI moment.** Pattern `sk-basalt-…`; the real key lives in `~/ThatGuyBot/.env`. Operator decides: reuse vs issue a demo-specific key. **NEVER commit it** (`.env` is gitignored — verified in qa/security.md §2). |
| `SCORECARD_API_KEY` | Live College Scorecard refresh. | placeholder suppresses live calls | **No** — cache-first: the seeded SQLite cache serves every demo claim with zero HTTP. Optional; register free at collegescorecard.ed.gov when convenient. |
| `GRADBUDDY_API_KEY` | Live GradBuddy Plan API. | placeholder suppresses live calls | **No** — the cached sample plan (`seed_data/sample_plan.json`, cache_key `gradbuddy:sample_plan`) is proven by the e2e suite; co-branded link still renders. Optional; access at uat.gradbuddy.io/developers. |
| `FRONTEND_ORIGIN` | CORS named origin (SEC-1 fix: no wildcard). | `http://localhost:8302` | **No for local demo** (vite preview proxies → same-origin, CORS not exercised). **Yes for real hosting** — set to the public frontend origin and tighten (see `deploy-notes.md`). |
| `HOST` | Bind address (`python main.py` path). | `127.0.0.1` | No — use `0.0.0.0` for container/LAN exposure. |
| `PORT` | Bind port (`python main.py` path). | `8301` | No — state.json pins backend :8301, frontend :8302. |

**Optional overrides read by the code but not in `.env.example`** (all have working defaults; set only for non-standard setups):

| Variable | Read by | Default | Notes |
|---|---|---|---|
| `GRADPATH_DB_PATH` | `db.py` | `app/backend/data/gradpath.db` | SQLite home. Ordering caveat: `db.py` resolves this at import, **before** `llm.py`'s `.env` loader runs — set it as a real process env var (or in the uvicorn/compose environment), not only in `app/backend/.env`. |
| `SCORECARD_API_URL` | `scorecard.py` | `https://collegescorecard.ed.gov/data/api` | Live-refresh endpoint only. |
| `GRADBUDDY_API_URL` | `gradbuddy.py` | `https://uat.gradbuddy.io/api/plan` | Live Plan API only. |
| `VITE_API_TARGET` | `vite.config.ts` (frontend) | `http://127.0.0.1:8301` | Dev/preview proxy target — build/startup-time env, not runtime. |

A deployment-context template lives at `deployment/.env.example` (placeholders only). For the bare-metal demo, the operative file is `app/backend/.env` (copy from `app/backend/.env.example`, gitignored).

---

## c. Three deployment options (operator chooses)

### Option 1 — LOCAL demo only (default; zero cost; fully prepared)

- **What it is:** bare-metal on the demo machine — seeded SQLite + uvicorn :8301 + vite (dev or preview) :8302. This is exactly what `app/backend/scripts/run_demo.md` covers and what the live stack already runs.
- **What it needs:** Python 3.12+ / Node 20+ on the machine; `pip install -r requirements.txt`; `npm install`; `.env` with `VLLM_API_KEY` (gitignored); `python -I seed.py` once; both servers up. No accounts, no hosting, no DNS.
- **Why it's safe:** cache-first data layer means zero live dependency on Scorecard/GradBuddy; the LLM-down path is proven by the 290-test suite (full loop with a dead `VLLM_BASE_URL`).
- **Stays NEEDS-HUMAN:** the operator physically runs it on demo day (start servers, film, present). Nothing to create or publish.

### Option 2 — Free-tier static + API hosting (future work, prepared path)

- **What it is:** frontend `dist/` on a static host (GitHub Pages / Cloudflare Pages / Netlify / Vercel free tier); backend on a free-tier container host (Render / Fly.io / Railway) or a small VPS.
- **What it needs:** host accounts (NEEDS-HUMAN); HTTPS on both; `FRONTEND_ORIGIN` set to the public frontend origin (CORS tightening — see `deploy-notes.md`); backend env vars via the host's secret store (never committed); **the vLLM endpoint must be network-reachable from the hosted backend** — `fih.luranix.win` is a tunnel to a private Tailscale box, so either keep that tunnel public or run the hosted backend in fallback mode (the loop works with the LLM down; the AI moment is lost).
- **Static-host note:** the SPA is hash-routed (`#/intake` etc.), so it works on any static host with no rewrite rules; an SPA fallback to `/index.html` is still recommended for non-hash deep links.
- **Stays NEEDS-HUMAN:** account creation, repo push (if serving from the public repo), DNS/host config, key placement in the host's secret store, the public-vs-tunneled LLM decision.

### Option 3 — Conference-hosted (if the organizers provide it)

- **What it is:** the hackathon hosts the demo (their stall page, a provided VM, or a booth laptop).
- **What it needs:** depends on what they give — a laptop means Option 1 minus the setup talk; a provided VM means Option 2's env matrix with their secret handling; container images (`deployment/docker-compose.yml`) exist if they run Docker. Offline-tolerant: seeded cache + deterministic fallbacks mean a flaky conference network degrades to the template path, never a 5xx.
- **Stays NEEDS-HUMAN:** organizer coordination (what they host, how to get code/keys onto their machine), and any account they require.

---

## d. Demo-day readiness checklist

All items verified green as of this phase unless marked:

- [x] **Seed data present:** 33 colleges / 44 majors / 1452 major_outcomes / `gradbuddy:sample_plan` cached extract (seed.py output, runbook §a.1).
- [x] **Cache warmed:** demo majors (marine biology, nursing, business, CS, education, psychology) pre-computed; cache-first reads hit SQLite only (architecture §7) — every interaction sub-2s.
- [x] **LLM tunnel reachable:** `/health` → `llm_reachable: true` at deploy-prep time; `python -I scripts/smoke_llm.py` passes against the real endpoint. **Re-probe on demo day** (`GET {VLLM_BASE_URL}/models`) — the tunnel IP changed once already.
- [x] **Fallback paths proven:** 290 backend tests (incl. `test_e2e.py` step 9: full loop with the real `llm.chat` against a dead endpoint) + 111 frontend tests + 18/18 integration gate (`qa/integration.json`).
- [x] **Secrets hygiene:** `.env` gitignored, real key never in committed files or the built bundle (qa/security.md §2, `git log --all -p` scanned).
- [x] **Production build green:** `npm run build` re-run during deploy-prep; `dist/` present with hashed assets.
- [ ] **On demo day:** `.env` present on the machine with the real `VLLM_API_KEY`; seed run; backend + frontend up; `/health` green through the :8302 proxy; LLM-down rehearsal done once (runbook §c).

---

*Prepared by hf-deployment (Phase 10). No files outside `deployment/` were modified; no git commits; `state.json` untouched.*