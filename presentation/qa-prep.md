# GradPath — Judge Q&A Prep (Phase 11)

12 anticipated questions with concise, evidence-based answers ONLY from verified material
(plan/idea.md, plan/architecture.md, qa/report.md, qa/security.md, qa/integration.json,
app/backend/scripts/run_demo.md, research/brief.json, plan/design-brief.md).
Rule of thumb for live answers: **lead with the claim, then the evidence file** — every answer below is traceable.

---

## 1. Why GradPath instead of BigFuture, Naviance, or the existing college planners?

**Answer:** BigFuture (College Board) is free and covers exploration — Vision Builder, College Cost
Estimators, Career Quiz / College Quiz, Scholarship Search over 29,000 programs — but it produces **no financed
plan, no major-level earnings verification loop, and no shareable co-branded plan**. Naviance is
school-district-gated (the institution controls the experience; flagged as inference, not fetched).
CollegeVine — once a student-facing planning product — now markets itself as "Intelligent operations for
the university": the student-native explorer space has vacated (verified fetch, 2026-12-21). GradPath fills
the named gap: interests → Scorecard-verified majors → GradBuddy-financed plan → multi-plan comparison.
**Evidence:** idea.md §1, §10 (competitor evidence, each item labeled verified vs inference).

## 2. Why not just use GPT / a hosted AI API? (the "why not OpenAI" question)

**Answer:** Three reasons, all verified constraints. (1) **Privacy** — LLM egress is the interest sentence
only, sent to our **self-hosted** vLLM endpoint; no third-party data egress (qa/security.md §2). (2) **Cost**
— no paid AI APIs anywhere (idea.md §5); self-hosted inference is free at demo scale. (3) **Reliability +
portability** — the client is env-configurable (`VLLM_BASE_URL` / `VLLM_MODEL` / `VLLM_API_KEY`), and the
structured-output contract is the schema, not the provider: any OpenAI-compatible endpoint can substitute
without code changes (architecture.md §5). And the LLM-firewall means the product never *depends* on any
provider being up — deterministic fallbacks complete the loop.
**Evidence:** idea.md §4–§5, architecture.md §5, qa/security.md §2.

## 3. What exactly does the AI do — and what does it NOT do?

**Answer:** The AI does three jobs: (a) parse free text into structured JSON (interests 1–8, budget
integer 1000–200000 or null, preferences 0–6), (b) write the plan narrative (headline ≤90 / why ≤280 /
risks 0–3 ×120 chars), (c) write tradeoff sentences (1–4, ≤200 chars each, each citing at least one payload
number). The AI does **NOT** produce any numbers: plan math is deterministic — `services/planner.py` computes
gross = sticker×4, grant aid = (sticker−net)×4, net_4yr = avg_net_price×4, debt_load = max(0, net_4yr −
budget×4), payback_ratio = net_4yr / projected_earnings — and the narrative prompt embeds those figures as
FINAL values, so injected text cannot alter plan math. Compare deltas are likewise deterministic
(`services/compare.py`).
**Evidence:** architecture.md §4.5, §5.1–§5.3; qa/security.md §2 (prompt-injection bound); prompts.py schemas.

## 4. What if the GradBuddy API is gated or down on demo day?

**Answer:** It degrades honestly, proven by tests. `seed_data/sample_plan.json` caches a real plan response
(stored under cache_key `gradbuddy:sample_plan`); when the live API is unreachable, the cached sample is
re-rendered for the chosen college with the **co-branded link still present**, and the source stamp flips to
`gradbuddy_cached`. Proven by `test_e2e.py` step 4 (cached path) + step 4b (live-mocked path). GradBuddy's
Plan API is free for nonprofits and schools (uat.gradbuddy.io/developers, verified), and the Dec 20 workshop
"Packing Your Knapsack for College" is the sanctioned contact point.
**Evidence:** idea.md §5–§6 (risk 1), run_demo.md §d, qa/integration.json (plan_A/plan_B/share_slug checks).

## 5. What if the LLM is down during the demo?

**Answer:** The full loop completes with **zero AI calls** — that is the LLM-firewall guarantee (idea.md §4,
testable claim (c)). Intake falls back to a deterministic keyword parse + `$20k`-style budget regex; the plan
card renders with the template narrative (the plan's own numbers interpolated); compare deltas are
deterministic and explain sentences come from the template path; share links still work. The honesty stamps
flip (`llm_used:false`, `fallback:true`, `narrative_fallback:true`) with no visual break, and `/health`
reports `llm_reachable:false` but never a 5xx. Proven by `test_e2e.py` step 9 — the FULL loop with the real
`llm.chat` unstubbed against a dead `VLLM_BASE_URL`. Rehearsed per run_demo.md §c (kill switch:
`VLLM_BASE_URL=http://127.0.0.1:9/v1`).
**Evidence:** architecture.md §5.4, run_demo.md §c, qa/report.md §4 (fallback stamps tested).

## 6. How real is the data? (the "is any of this fake?" question)

**Answer:** Honest answer, two layers. **Schema/shape:** College Scorecard (collegescorecard.ed.gov) is a
verified free US college data source — costs, graduation, earnings by institution + field, 350+ major
categories. **Demo fixtures:** the seeded cache is curated "realistic-real" — real institution names across
public/state, community college, private nonprofit, and private for-profit; costs, graduation rates, and
debt are plausible Scorecard-style approximations chosen to be internally consistent
(`avg_net_price < sticker_price` on every row). Live Scorecard refresh is optional (free API key) and never
on the critical path — cache-first means the demo has zero live dependency. We state this plainly so nobody
oversells: the demo numbers are seeded approximations in Scorecard shape, and the architecture is built so a
real key upgrades them without code changes.
**Evidence:** idea.md §5, seed_data notes (colleges.json/majors.json), run_demo.md §a.1, qa/security.md §2.

## 7. What about student data privacy?

**Answer:** No PII collected or logged: uvicorn access logs carry path/query only; interests are non-PII
category labels; `intake_json` stores only the interests/budget/preferences echo. LLM egress = the interest
sentence only, to the self-hosted endpoint — no third-party data egress (qa/security.md §2). Share links are
`secrets.token_urlsafe(6)` — 48 bits of entropy, read-only, not enumerable, format-gated by `SLUG_PATTERN`
(SEC-2 fixed: malformed slug → 404 envelope, echo bounded). No secrets in the repo: full-history scan
(`git log --all -p`) found 0 real-key hits; `.env`, `*.db*` gitignored and confirmed with `git check-ignore -v`.
**Evidence:** qa/security.md §2 (data/privacy, share-link entropy), §3 (secrets checked and clean).

## 8. Why this tech stack?

**Answer:** Every choice is a reliability choice (architecture.md §1). **React 19 + Vite 7 + TypeScript** —
fixed factory stack; zero-config dev server + proxy, fast HMR for a 4-week build. **FastAPI + uvicorn +
pytest** — Pydantic validation is free, async-ready, pytest-native for the LLM-down test matrix. **SQLite
(WAL)** — the idea needs a cache, not a server; zero-dep reliability and instant clone-to-demo. **Hash
routes + hand-rolled CSS data bars** — zero dependency, works behind the proxy and from any static host; a
chart library would be the biggest unnecessary dep. Deliberately NOT built: auth, ORM, migration framework,
state library, CSS framework — the complexity budget goes to the structured-output LLM contract, the
deterministic plan math, and the cache-first data layer, which is where the Technical-Implementation points
live.
**Evidence:** architecture.md §1–§2; qa/report.md §1 (build: 45 modules, 288.83 kB JS + 69.08 kB CSS, 1.51s).

## 9. How do you know it works?

**Answer:** Four independent layers, all green. (1) **Unit/contract:** 290 backend pytest + 111 frontend
vitest tests green (290 passed in 80.38s; 111 tests / 9 files in 6.55s). (2) **Integration:** 18/18 live
checks against the running stack (qa/integration.json) — health, intake chat+form, majors, colleges, plan
A/B, share, saved CRUD, compare, explain, frontend shell + proxy — all 200/201. (3) **E2E:** 10 journey
tests via TestClient, hermetic (throwaway temp DBs, zero live network), including the full LLM-down loop.
(4) **Independent recomputation:** QA re-derived the plan math by hand — e.g. ASU Tempe: 24,936×4 = 99,744;
(24,936−11,480)×4 = 53,824; 99,744−53,824 = 45,920; 45,920/58,900 = 0.78 ✓; compare deltas +$34,960 and
+$8,200 ✓; explain grounding 76.1% = 34,960/45,920 ✓.
**Evidence:** qa/report.md §1–§2, qa/security.md §3, qa/integration.json, run_demo.md §Verification.

## 10. What breaks first under real load — and what's the path to production?

**Answer:** The audit found 0 Critical, 0 High, 1 Medium (fixed), 6 Low (1 fixed, 5 accepted as demo-scope
limitations with recommended fixes recorded). First to break, in order: (1) **no auth/ownership** — anyone can
relabel/delete any saved plan (single-user demo by design) → user/session layer + ownership-scoped saved plans;
(2) **no rate limiting** — including the LLM-backed endpoints → per-IP throttling + LLM concurrency cap before
public deployment; (3) **no security headers** → `nosniff` / `DENY` / `Referrer-Policy` middleware; (4)
**floating dependency versions** → exact-pin / lockfile for reproducible clones; (5) **upstream link scheme** →
require `http`/`https` on the GradBuddy `co_branded_link` before passthrough (SEC-7 fix recorded). Plus an
optional share-slug collision retry at pathological scale.
**Evidence:** qa/security.md §1 (findings table), §4 (accepted limitations / future-work notes).

## 11. Is it accessible?

**Answer:** Yes, verified with math, not assertions. **AA contrast** (WCAG 2.x relative-luminance): every text
pair ≥4.5:1 — ink-on-paper 13.41:1 down to attention-on-tint-ochre 4.97:1; meaningful graphics ≥3:1 (bar
fills, budget line, control borders). **Keyboard:** logical DOM order = visual order; visible focus ring
(2px accent + 2px offset, never removed); focus moves to the new view's heading on route change.
**Semantics:** landmarks (`header`/`nav`/`main`/`section`), compare is a real `<table>` with `<th scope>`,
data bars carry `role="img"` + `aria-label` with the real numbers ("Cost: $11,480 per year, fits a $20,000
budget"). **Not color-alone:** every state pairs color with a word, glyph, or mark. **Reduced motion** honored
at the token level. **Touch:** ≥44px targets on mobile. Verified live at 375/768/1280 with zero console
errors.
**Evidence:** design-brief.md §4, §10; architecture.md §11; qa/report.md §2–§3.

## 12. How is this an "optimization problem"? (sponsor workshop tie-in)

**Answer:** The GradBuddy workshop title is verbatim: **"Packing Your Knapsack for College: Big Life
Decisions as Optimization Problems"** (Dec 20, confirmed). GradPath renders that framing literally, not
 rhetorically: (a) the **budget threshold line** is drawn across the cost bars — "does this fit?" visible
inside the data; (b) the plan math is a deterministic objective — four-year net cost, projected earnings,
debt load, payback ratio; (c) the compare view computes **deltas across 2–3 plans** (cost gap, earnings gap,
debt spread) — an optimizer's output, not a chatbot's reply. The product is the orchestration engine:
interests in, financed plans out.
**Evidence:** brief.json §workshops_confirmed (Dec 20 entry), idea.md §6 risk 4, design-brief.md §2 (budget
threshold line as "the product's optimization framing rendered as a mark").

---

## Delivery notes for live Q&A

- **Never oversell the data** (Q6): seeded fixtures are realistic-real approximations in Scorecard shape —
  say so first, then the upgrade path (free key → live refresh).
- **The firewall is the safest answer** to any "what if X is down" question: every upstream has a
  cache-or-fallback adapter; the loop completes with zero live network calls; proven by e2e.
- **Numbers discipline:** cite only the verified figures above (UF @ $10k: $114,704 / −$61,544 / $53,160 /
  $13,160 / 0.90x; ASU vs CC Denver deltas +$34,960 / +$8,200; 290+111 tests; 18/18 gate; AA 13.41:1 →
  4.97:1). If a judge asks for a number not in this pack, say "I'll get you the exact figure from the repo"
  rather than guessing.
- **AI disclosure is mandatory** (brief.json §rules): the team must understand and explain what AI was used
  for — Q3, Q5, and the AI-disclosure slide (slides.html 06) cover it.