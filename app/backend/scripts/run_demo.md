# GradPath — Demo-Arc Runbook (task t17)

The operator's script for standing up the full stack, recording the 2-3 minute
demo video, and rehearsing the LLM-down fallback. Mapped to the binding
contract: **plan/idea.md §2 (Journey A) + §7 (demo story) + §8 (Devpost
evidence)**. Every command below is verified against the repo (paths, ports,
scripts exist); expected outputs are quoted from real runs.

**The demo arc in one line** (idea.md §7): type *"I like marine biology,
budget $20k/year"* → majors appear with real Scorecard cost/earnings/graduation
bars → one click produces a financed plan card with a co-branded GradBuddy
link → toggle to compare two saved plans (State University vs Community
College + transfer) → share the link.

---

## a. Stack startup

### 0. Prerequisites (one time)

- Python 3.12+ on PATH; Node 20+ / npm for the frontend.
- Backend deps: `cd app/backend && python -I -m pip install -r requirements.txt`
  (fastapi, uvicorn, requests, httpx, pytest).
- Frontend deps: `cd app/frontend && npm install`.
- **LLM key:** copy the committed template and fill the real key (never
  commit it — `.env` is gitignored):
  - `cd app/backend`
  - `cp .env.example .env`  (Windows cmd: `copy .env.example .env`)
  - edit `.env`: set `VLLM_API_KEY` to the real self-hosted vLLM key
    (pattern `sk-basalt-...`, per plan/architecture.md §13). `SCORECARD_API_KEY`
    and `GRADBUDDY_API_KEY` are **optional** — the seeded SQLite cache works
    without them (the demo never depends on a live key).

### 1. Seed the database (idempotent — safe to re-run)

```
cd app/backend
python -I seed.py
```

Expected output (verified):

```
GradPath seed complete (curated demo fixtures; live Scorecard refresh is t06):
  colleges: 33
  majors: 44
  major_outcomes: 1452
  scorecard_extracts: 1 (cache_key 'gradbuddy:sample_plan')
```

This populates the demo colleges/majors/outcomes and caches the sample GradBuddy
plan (the offline fallback, idea.md §6 risk 1). The DB lives at
`app/backend/data/gradpath.db` (gitignored).

### 2. Start the backend (:8301)

```
cd app/backend
python -m uvicorn main:app --host 127.0.0.1 --port 8301
```

(Alternative: `python main.py` — same app, same port. Note: run the server in
normal mode, **not** `python -I main.py`; Python 3.14 isolated mode does not
prepend the script dir to `sys.path`, so `-I` breaks `main.py`'s `import db`.
The seed/pytest/smoke commands below use `-I` because those scripts insert
their own path — the repo convention per seed.py.)

Health check (second terminal):

```
curl http://127.0.0.1:8301/health
```

Expected: `{"status":"ok","llm_model":"Qwen4-35B-A3B-Abliterated","llm_reachable":true}`
(`llm_reachable` is the cached /models probe — `false` is fine if vLLM is down;
the app still works, see §c).

### 3. Start the frontend (:8302)

**Dev server (recommended for the demo — HMR + proxy):**

```
cd app/frontend
npm run dev
```

Open **http://localhost:8302**. vite.config.ts pins the dev server to :8302 and
proxies `/api` + `/health` to `http://127.0.0.1:8301`, so the SPA is same-origin
against the backend (no CORS friction on stage).

**Or preview the production build:**

```
cd app/frontend
npm run build
npm run preview -- --port 8302
```

(vite preview serves `dist/` and inherits `server.proxy`, so `/api` still
proxies to :8301. `dist/` does not exist until you run `npm run build`.)

### 4. Optional live-LLM smoke (before recording)

```
cd app/backend
python -I scripts/smoke_llm.py
```

Hits the real vLLM endpoint with the demo sentence and prints the validated
intake JSON; exits non-zero if the LLM path fails. Run this once with the LLM
up so you know the AI moment works before you film it.

### Teardown

`Ctrl+C` both servers. To reset for a fresh demo: delete
`app/backend/data/gradpath.db*` then re-run `python -I seed.py`.

---

## b. 2-3 minute video script (idea.md §2 Journey A + §7)

Film at http://localhost:8302 with the backend up. Beat-by-beat, with the
compliance trap called out.

| # | Time | Beat | On screen / say |
|---|------|------|-----------------|
| 1 | 0:00-0:20 | **Division statement FIRST** (compliance trap T6) + problem | Say it in the opening line: *"This is our College+ division entry."* Then the problem, cited (idea.md §1): **99% of students report financial stress; 58% link it to mental health** (Forbes, May 19 2026); **three in five college students do not have enough to eat or a stable place to live** (The Hope Center, Temple University). Paying for education is a basic-needs decision, not a luxury. |
| 2 | 0:20-0:45 | **Live intake** | Type the demo sentence into the chat path: **"I like marine biology, budget $20k/year"** — the AI moment: local Qwen4 parses it into structured interests + budget (the `llm_used` stamp is visible). Point out the dual path: the same result is reachable via the **form** (checkboxes, zero AI). |
| 3 | 0:45-1:15 | **Majors with real Scorecard bars** | Marine-biology majors render with **real** cost / earnings / graduation data bars per college (actual numbers, not decoration) and a **budget_fit** marker at the stated budget. |
| 4 | 1:15-1:50 | **One click → financed plan card** | Click a college (University of Florida + Marine Biology). The card shows: **gross $114,704 / grant aid −$61,544 / net four-year $53,160**; at a **$10k/year** budget the loan line is **$13,160** and **payback 0.90x**; plus the **co-branded GradBuddy link**. Call out the honest provenance badge (*Live / Cached / Deterministic GradBuddy plan*) and the narrative stamp (*AI-written* vs *Template*). **Filming note:** the $20k intake sentence makes the loan line $0 (budget covers net cost) — to show the full financed story on camera, use **$10k/year** in the form path so the $13,160 loan line and 0.90x payback appear. |
| 5 | 1:50-2:20 | **Save + compare two plans** | Save **"State University"** (UF) and **"Community College + transfer"** (Community College of Denver), then compare: the deltas band shows **cheapest four-year total**, **best projected earnings**, and **debt spread** — all computed deterministically — plus explain sentences (*AI-written* vs *Template* badge). |
| 6 | 2:20-2:35 | **Share link** | Share the co-branded plan link (Journey B): a counselor/parent opens a **read-only** view of the same financed plan + tradeoffs. |
| 7 | 2:35-3:00 | **How it was built + close** | One breath: local self-hosted vLLM **Qwen4-35B-A3B-Abliterated** (no paid AI APIs), structured-output contract with deterministic fallback, Scorecard cache-first, GradBuddy Plan API with a cached-sample fallback, deterministic plan math. **Close (idea.md §7 verbatim):** *"GradPath turns the scariest decision — paying for college — into an optimization problem you can see, compare, and share. Interests in, financed plans out."* |

Keep the total at 2-3 minutes; judges must be able to open the video
(brief.json §rules). The division statement ("College+") **must** be in the
first seconds — that is the named compliance trap.

---

## c. LLM-down rehearsal (the firewall proof)

The product completes the loop even with vLLM unreachable — rehearse this once
so you can narrate it live if the tunnel drops on stage.

**How to kill the LLM (cross-platform):** edit `app/backend/.env` and set

```
VLLM_BASE_URL=http://127.0.0.1:9/v1
```

(an unreachable endpoint; port 9 = discard, nothing listens). Restart the
backend. (Inline env also works and **wins** over `.env` — llm.py's loader only
fills missing vars — but the `.env` edit is the reliable on-stage move.)

**What the product does (and what to say):**

- **Intake** falls back to the deterministic keyword parse + `$20k` budget
  regex — the same demo sentence still yields a marine/STEM interest and a
  $20,000 budget. Say: *"Even with the AI down, the student's sentence still
  becomes a structured plan."*
- **Plan card** renders with the **template narrative** (the plan's own numbers
  interpolated) — the honesty stamp flips from *AI-written* to *Template*, no
  visual break. Say: *"The numbers were never the AI's — they're deterministic;
  the AI only writes prose around them."*
- **Compare** deltas are deterministic math (never LLM) and **explain** sentences
  come from the template path. **Share** links still work.
- `/health` reports `llm_reachable: false` but the app stays green — the probe
  degrades honestly, never a 5xx.

**Proven by the e2e suite:** `tests/test_e2e.py` step 9 runs the FULL loop with
the **real** `llm.chat` unstubbed against a dead `VLLM_BASE_URL` — every step
200 with the provenance flags `llm_used: false` / `fallback: true` /
`narrative_fallback: true`. Rehearse twice per the roadmap (Week 3): once with
the LLM up, once with `VLLM_BASE_URL` unreachable.

---

## d. Fallback paths (each proven by the e2e suite)

| Upstream | Down/gated behavior | Where the honesty shows | Proven by |
|---|---|---|---|
| **GradBuddy Plan API** (access gating / unreachable) | Cached sample plan re-rendered for the chosen college; **co-branded link still present** | `source: gradbuddy_cached` badge; link `http…` | `test_e2e.py` step 4 (cached path) + step 4b (live-mocked path) |
| **College Scorecard API** (no key / rate limits) | Seeded SQLite cache serves cost/graduation/earnings; **zero HTTP** | `provenance: seeded` / `cached` stamp on `/api/majors` + `/api/colleges` | `test_e2e.py` step 3 (data bars + budget_fit + warmed extract cache) |
| **vLLM** (down / slow) | Keyword intake + template narrative + template explain; deterministic totals untouched | `llm_used: false`, `fallback: true`, `narrative_fallback: true` | `test_e2e.py` step 9 (full LLM-down loop) |

The cached GradBuddy sample lives in `seed_data/sample_plan.json` and is
stored by `seed.py` under cache_key `gradbuddy:sample_plan`.

---

## e. Recording checklist — Devpost evidence (idea.md §8)

Capture these **screenshots** (one per demo beat) plus the write-up assets:

- [ ] **Intake screen** — chat + form dual path (beat 2).
- [ ] **Major-bars view** — Scorecard cost/earnings/graduation bars + budget_fit (beat 3).
- [ ] **Financed-plan card** — line items + deterministic totals + co-branded GradBuddy link + source badge (beat 4).
- [ ] **Comparison view** — two plans side by side + deltas band + explain sentences (beat 5).
- [ ] **Architecture diagram** — render `plan/architecture.mmd` (intake → local vLLM structured output → Scorecard cache → GradBuddy plan math → comparison).
- [ ] **AI-disclosure paragraph** — local vLLM Qwen4-35B-A3B-Abliterated at fih.luranix.win/v1, structured-output contract, deterministic fallback.
- [ ] **Tradeoffs paragraph** — cached Scorecard extracts, cached GradBuddy plan for demo reliability, LLM-firewall.
- [ ] **2-3 min video** — division statement "College+" stated at the START (compliance trap T6); judges must be able to open it.

---

## Verification commands (run before recording)

```
cd app/backend
python -I -m pytest tests/test_e2e.py -q     # 10 e2e journey tests
python -I -m pytest tests/ -q                # FULL suite (288 tests incl. e2e)
test -f scripts/run_demo.md                  # this runbook exists
```

Expected: `10 passed` for the e2e file; `288 passed` for the full backend suite
(278 unit/contract + 10 e2e). The e2e suite is hermetic — throwaway temp DBs,
zero live network — so it is safe to run any time.