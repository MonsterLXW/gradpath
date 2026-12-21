# GradPath

**An education decision ledger.** One sentence of input becomes a financed, earnings-verified education plan: candidate majors with real College Scorecard data, a four-year costed plan with grants and loans, two paths side by side, and a shareable co-branded link.

Cosmo Hacks 2026 · Theme: Tech for Student & Community Life · Division: College+

> **Demo video:** `PLACEHOLDER — replace with the video link once recorded (recording plan: presentation/demo-script.md)`

---

## Why it exists

Paying for education is a basic-needs decision, not a luxury decision:

- 99% of students report financial stress; 58% link it to mental health. — *Forbes, May 19 2026*
- Three in five college students do not have enough to eat or a stable place to live. — *The Hope Center, Temple University*

Exploration tools stop at lists and estimates. GradPath is the optimization engine behind the decision. Interests in, financed plans out. The deltas between two plans — four-year total, projected earnings, debt load — are the product.

## What it does

The demo arc, one line: type *"I like marine biology, budget $20k/year"* → majors appear with real cost / earnings / graduation bars → one click produces a financed plan card with a co-branded GradBuddy link → save two paths and compare → share the link.

Six views:

1. **Intake** (`#/intake`) — dual path. **SAY IT:** write one sentence; the local model parses it into structured interests, budget, and preferences. **FILL IT:** form and checkboxes, zero AI. Both paths yield the same ledger entries, honestly stamped (`AI · Live` vs `Zero-AI · deterministic`).
2. **Explore** (`#/explore`) — candidate majors as ruled ledger rows: cost, six-year earnings, and graduation rate per college as proportional data bars, with the student's budget drawn as a dashed threshold line across the cost bars. `✓ Fits budget` markers. Hand-rolled CSS bars; no chart library.
3. **Plan** (`#/plan`) — one click on a college generates a financed plan card: four-year gross, grant aid, four-year net, loans needed, payback ratio. All deterministic math; the LLM writes prose around the final figures and never sources a number. Honest provenance stamp: `GradBuddy · Live / Cached / Deterministic`. Co-branded GradBuddy link with Copy button.
4. **Saved** (`#/saved`) — the plan shelf: labels plus mono four-year / debt / payback columns, and a compare tray that gates on two plans ("One more — a comparison needs at least two plans").
5. **Compare** (`#/compare`) — semantic table of two or three saved plans: cost gap, earnings gap, debt spread, Best-cost / Best-earnings stamps, all computed deterministically. An optional explain button adds 1–4 sentences, each grounded in a payload number (AI-written or template, stamped either way).
6. **Share** (`#/share/{slug}`) — read-only co-branded partner view for the counselor or parent reviewing the plan; a designed 404 state for a bad slug.

## Screenshots

| Intake | Majors with real data bars |
|---|---|
| ![Intake view](qa/screenshots/intake-1280.png) | ![Majors data bars](qa/screenshots/majors-data-bars-1280.png) |

| Financed plan card | Compare two plans |
|---|---|
| ![Plan card](qa/screenshots/plan-card-1280.png) | ![Compare view](qa/screenshots/compare-1280.png) |

Mobile (375) and tablet (768) variants of every view are in `qa/screenshots/` (15 files, captured and browser-verified — see `qa/report.md`).

## Architecture

```mermaid
flowchart LR
  U["Student / Counselor<br/>(Persona A + B)"]

  subgraph FE["Frontend - React 19 + Vite, port 8302"]
    direction TB
    IV["IntakeView<br/>chat + form dual path"]
    MV["MajorsView<br/>Scorecard data bars"]
    PC["PlanCard<br/>financed plan + co-branded link"]
    SV["SavedPlansView + CompareView<br/>computed deltas"]
    SHV["ShareView<br/>read-only partner view"]
    IV --> MV --> PC --> SV --> SHV
  end

  subgraph BE["Backend - FastAPI, port 8301"]
    direction TB
    R1["routers/intake.py<br/>POST /api/intake"]
    R2["routers/majors.py<br/>GET /api/majors, /api/colleges"]
    R3["routers/plans.py<br/>POST /api/plan, /api/share, saved-plans CRUD"]
    R4["routers/compare.py<br/>GET /api/compare, POST /api/explain"]
    P["services/planner.py<br/>deterministic 4-year plan math"]
    C["services/compare.py<br/>delta math"]
    E["services/explain.py<br/>tradeoff sentences"]
    F["services/fallbacks.py<br/>keyword map + template sentences"]
    L["llm.py<br/>OpenAI-compatible client"]
    R1 --> P
    R3 --> P
    R4 --> C
    R4 --> E
    R1 --> F
    E --> F
    P --> L
    E --> L
    R1 --> L
  end

  subgraph DATA["SQLite cache-first data layer - data/gradpath.db"]
    direction TB
    T1["colleges"]
    T2["majors"]
    T3["major_outcomes"]
    T4["scorecard_extracts"]
    T5["plans"]
    T6["saved_plans"]
  end

  subgraph EXT["External sources - all with cached fallback"]
    direction TB
    SC["College Scorecard API<br/>costs, graduation, earnings by college + major"]
    GB["GradBuddy Plan API<br/>costs/grants/loans -> plan + co-branded link"]
    VL["Local vLLM<br/>fih.luranix.win/v1<br/>Qwen4-35B-A3B-Abliterated"]
  end

  U -->|"1. one sentence of input"| IV
  IV -->|"2. POST /api/intake"| R1
  MV -->|"3. GET /api/majors"| R2
  PC -->|"4. POST /api/plan"| R3
  SV -->|"5. compare saved plans"| R4
  SHV -->|"6. GET /api/share/slug"| R3

  R2 --> T1
  R2 --> T2
  R2 --> T3
  R3 --> T5
  R3 --> T6
  R4 --> T5
  R4 --> T6
  P --> T5
  T4 -.->|"cache misses refreshed"| SC
  P -.->|"live plan, else cached sample"| GB
  L -.->|"structured JSON or fallback"| VL

  classDef ext fill:#f4f1ea,stroke:#8a8578,color:#1a1a1a;
  class SC,GB,VL ext;
```

In prose, the chain is **intake → local vLLM structured output → Scorecard cache → GradBuddy plan math → comparison**:

- The **backend** (FastAPI, :8301) owns all data, plan math, and LLM calls. The **frontend** (React SPA, :8302) renders the ledger; hash routing, no router library, so it works behind any static host.
- The **data layer** is SQLite in WAL mode, six tables: `colleges`, `majors`, `major_outcomes`, `scorecard_extracts` (cache_key → raw payload, so refreshes are idempotent and offline-safe), `plans`, `saved_plans` (split so one generated plan can be saved and shared many times).
- Every external dependency — Scorecard, GradBuddy, vLLM — sits behind a **cache-or-fallback adapter**. The core loop (intake → majors → plan → compare → share) completes on cached, deterministic paths even if the model endpoint is unreachable: the **LLM firewall**. Every LLM call has a schema-validated structured-output contract, and the deterministic fallback is a keyword map plus template sentences. Responses carry honest flags (`llm_used`, `fallback`, `source`) so the UI never overclaims what ran.

## Technology stack

| Layer | Choice | Why |
|---|---|---|
| Frontend | React 19 + Vite 7 + TypeScript | zero-config dev server + proxy, fast HMR |
| Backend | FastAPI + uvicorn (requests/httpx, pytest) | Pydantic validation, pytest-native LLM-down test matrix |
| Data | SQLite (WAL mode), `app/backend/data/gradpath.db` | a cache, not a server; zero-dep reliability; instant clone-to-demo |
| Inference | Self-hosted vLLM serving Qwen4-35B-A3B-Abliterated (OpenAI-compatible, env-configurable) | no paid AI APIs; privacy; the endpoint can move without code changes |
| Data APIs | College Scorecard + GradBuddy Plan API, both cache-first | verified-free sources with cached fallback |
| Routing | Hash routes (`#/...`), no router library | zero dependency, works from any static host |
| Charts | Hand-rolled CSS data bars | the only viz needed is proportional bars; a chart lib would be the biggest unnecessary dep |
| Type | Newsreader (speaks) / Public Sans (operates) / IBM Plex Mono (counts), bundled woff2 | fixed roles, no web-font runtime dependency; SIL OFL licenses included |

Design identity: **Quiet Ledger** — warm paper, pine/ochre/rust accents, ruled rows, mono right-aligned numerals. All design values live in one file (`app/frontend/src/identity/tokens.css`); AA contrast verified by independent computation (13.41:1 ink-on-paper down to 4.97:1, all pairs ≥ 4.5:1).

## Getting started

### Prerequisites

Python 3.12+ and Node 20+ / npm on PATH.

### 1. Backend (:8301)

```
cd app/backend
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env — set VLLM_API_KEY (optional, see Configuration)
python -I seed.py           # idempotent; expected: colleges 33 / majors 44 / major_outcomes 1452 / scorecard_extracts 1
python -m uvicorn main:app --host 127.0.0.1 --port 8301
```

Health check (second terminal): `curl http://127.0.0.1:8301/health` →
`{"status":"ok","llm_model":"Qwen4-35B-A3B-Abliterated","llm_reachable":true}`.
`llm_reachable: false` is fine — the app still completes the full loop without the LLM.

### 2. Frontend (:8302)

```
cd app/frontend
npm install
npm run dev                 # http://localhost:8302 — vite pins :8302 and proxies /api + /health to :8301
```

Production build instead of dev server:

```
cd app/frontend
npm run build               # tsc -b && vite build → dist/ (45 modules, verified green)
npm run preview -- --port 8302
```

### Configuration

Every variable has a working default; nothing is required to run the loop.

| Variable | Purpose | Required? |
|---|---|---|
| `VLLM_BASE_URL` | Self-hosted vLLM endpoint (OpenAI-compatible) | No — the LLM-firewall fallback completes the full loop without it. **Yes for the AI moment.** |
| `VLLM_MODEL` | Model id sent in chat requests | Default `Qwen4-35B-A3B-Abliterated`; same necessity as above |
| `VLLM_API_KEY` | Bearer key for the endpoint (required on EVERY route incl. `/v1/models`) | Only for the AI moment. **Never commit it** — `.env` is gitignored (verified) |
| `SCORECARD_API_KEY` | Live Scorecard refresh | No — the seeded SQLite cache serves every demo claim with zero HTTP. Optional: register free at collegescorecard.ed.gov |
| `GRADBUDDY_API_KEY` | Live GradBuddy Plan API | No — the cached sample plan is proven by the e2e suite; the co-branded link still renders. Optional: uat.gradbuddy.io/developers |
| `FRONTEND_ORIGIN` | CORS named origin | No for local demo (the vite proxy is same-origin). **Yes for real hosting** |

Full operator runbook (startup, video script, LLM-down rehearsal, teardown): `app/backend/scripts/run_demo.md`. Deployment options and env matrix: `deployment/README.md`.

## Testing

```
cd app/backend && python -I -m pytest tests/ -q    # 290 passed — incl. 10 hermetic e2e journey tests
cd app/frontend && npm test                        # 111 passed (9 files)
cd app/frontend && npm run build                   # production build green (45 modules transformed)
```

- The **e2e suite** uses throwaway temp DBs and zero live network, so it is safe to run any time. It includes the **LLM-down journey**: the real `llm.chat` unstubbed against a dead `VLLM_BASE_URL` — the full loop (intake → majors → plan → compare → share) completes with `llm_used:false` / `fallback:true` / `narrative_fallback:true` stamps.
- **Integration gate:** 18/18 live checks against the running stack, recorded in `qa/integration.json` (health, both intake paths, majors, colleges search/list, plan generation, share slug, saved-plans CRUD, compare, explain, frontend shell + `/api` proxy).
- **Gate documents:** `qa/report.md` (browser pass at 375/768/1280 with real data, slop scan, AA contrast math, edge cases) and `qa/security.md` (0 Critical / 0 High; `npm audit` 0 vulnerabilities; `pip-audit` clean across 183 packages).

## AI usage

GradPath runs a **self-hosted** vLLM endpoint serving the open-weight model **Qwen4-35B-A3B-Abliterated** (`VLLM_BASE_URL`, OpenAI-compatible, env-configurable). No paid AI APIs.

- **What the model does at runtime:** parses free-text intake into structured JSON (chat path only), writes plan-narrative prose, and words tradeoff explanations. Every call sits behind a structured-output contract: `response_format: json_object` + strict schema validators (length caps, ranges, required keys) + one repair retry + deterministic fallback (keyword map, `$20k` budget regex, template sentences).
- **What the model never does:** source a number. Plan math (gross, grant aid, net, debt load, payback ratio) and comparison deltas are deterministic (`services/planner.py`, `services/compare.py`). The LLM writes prose around final figures; injected text cannot alter plan math.
- **Privacy:** the only thing that leaves the machine for inference is the student's interest sentence, and it goes to the self-hosted endpoint — no third-party data egress. No PII is collected or logged.
- **Firewall:** if the endpoint is unreachable, the full loop completes on cached/deterministic paths with honest stamps (`Template · Fallback`, `Zero-AI · deterministic`). Proven by the e2e suite; every upstream (Scorecard, GradBuddy, vLLM) has a cached fallback.
- **Development:** AI coding assistance was used during the build period; the team understands and can explain the code, design choices, and development process (judge Q&A prep: `presentation/qa-prep.md`).

## Credits & license

- Built for Cosmo Hacks 2026 by the GradPath team — *replace with your team name*.
- Data: U.S. Department of Education College Scorecard (free public API); GradBuddy Plan API (sponsor track). Seed fixtures are curated demo data (real institution names, plausible Scorecard-style figures, internally consistent).
- Fonts: Newsreader, Public Sans, IBM Plex Mono — SIL Open Font License; license files bundled in `app/frontend/public/fonts/`.
- Licensed under MIT — see [LICENSE](LICENSE).