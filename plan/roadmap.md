# GradPath — Build Roadmap (Phase 5)

**Window:** Dec 21, 2026 → **Jan 18, 2027 4:00 PM CST (hard lock** — registration, projects,
and workshop forms due; final submission versions locked for judging, brief.json §dates).
**Build order = plan/tasks.json waves.** Hour budgets are per-agent focus hours, not calendar
hours; holiday weeks (T7 trap: timeline overrun) are front-loaded deliberately.

**Cut-line (mark now, honor later):** if any week slips, cut in this order — (1) stretch
items (partner-view polish, CSV/print export, optimization scatter chart, scholarship
handoff), (2) PUT relabel + preferences chips, (3) live Scorecard refresh (seeded cache
still satisfies every demo claim). NEVER cut: the LLM structured-output contract with its
deterministic fallback, the cache-first data layer, or the compare math — those are the
Technical-Implementation evidence (opportunity.md §1.3).

---

## Week 1 — Dec 21 (Sun) → Dec 27 (Sat): Foundation + walking skeleton (~28 h)

**Goals:** scaffold copied (Phase 6 hands off), data layer real, LLM contract real, shell real.

| Days | Tasks (wave) | Deliverable |
|---|---|---|
| Dec 21-22 | t01, t02, t03, t04 (W1, parallel) | SQLite schema+db; frontend shell/hash-router/api-client; llm.py+prompts+fallbacks; main.py+/health+.env.example |
| Dec 23-25 | t05, t06, t07, t08 (W2, parallel) | seed.py+fixtures (>=30 colleges, >=40 majors); Scorecard+GradBuddy clients w/ cache fallback; planner math; intake route |
| Dec 26-27 | integration smoke | `python -I seed.py` + uvicorn :8301 + `npm run dev` :8302; /health green; intake round-trip via curl |

**Week-1 milestone (hard):** walking skeleton — a seeded DB serving /health, /api/intake,
and a shell that renders. Scorecard key registration started (NEEDS-HUMAN #1) so live
refresh can be tested before Week 3.

**Workshop bonus (NEEDS-HUMAN #2):** GradBuddy workshop "Packing Your Knapsack for College:
Big Life Decisions as Optimization Problems" ran Dec 20 12:30 PM CST — if not attended
live, submit the recording-takeaway/attendance form by Jan 18 4pm CST; also request API
access at uat.gradbuddy.io/developers this week (cached sample plan covers the gap if gated).

## Week 2 — Dec 28 → Jan 3: Core API + all views (~30 h)

**Goals:** every endpoint and every view built; holidays are low-distraction because waves
are file-disjoint and agent-parallel (owner cap: max 2 concurrent subagents — dispatch in
pairs, e.g. t09+t10 then t11, and t12+t13 then t14+t15).

| Days | Tasks (wave) | Deliverable |
|---|---|---|
| Dec 28-30 | t09, t10, t11 (W3) | plan+share+saved CRUD routes; majors/colleges exploration routes; compare+explain routes/services |
| Dec 31-Jan 2 | t12, t13, t14, t15 (W4) | IntakeView (dual path); MajorsView (data bars); PlanCard+ShareView; SavedPlansView+CompareView |
| Jan 3 | route-level QA | every endpoint curl-checked; every view rendered with mocked + real data; pytest suite green |

**Week-2 milestone (hard):** the full demo arc exists end-to-end in code: intake -> majors
bars -> financed plan card -> save -> compare -> share link, with LLM-down fallback tested
(test_intake/test_plans/test_compare already prove it per-task).

## Week 3 — Jan 4 → Jan 10: Integration + hardening (~24 h)

**Goals:** wire it all, make it demo-proof, dress-rehearse.

| Days | Tasks (wave) | Deliverable |
|---|---|---|
| Jan 4-6 | t16, t17 (W5) | App.tsx wiring + hash routes + a11y pass; test_e2e.py (happy path + LLM-down path + seed verification); run_demo.md |
| Jan 7-8 | hardening | full pytest + vitest green; responsive pass at 375/768/1280; keyboard-only walkthrough; manifesto slop-scan pre-check (hf/qualitygate.py patterns) |
| Jan 9-10 | demo dress rehearsal #1 | run scripts/run_demo.md twice: once with LLM up, once with VLLM_BASE_URL pointed at an unreachable host (firewall proof); record timings — every interaction sub-2s or fix |

**Week-3 milestone (hard):** e2e suite green including the zero-AI-calls path; rehearsal #1
completes without manual intervention.

## Week 4 — Jan 11 → Jan 17: Polish + demo recording + submission prep (~26 h)

**Goals:** the submission package itself — this is where Presentation points (20) are won.

| Days | Deliverable |
|---|---|
| Jan 11-12 | polish cut-list items ONLY if Week 3 finished early (stretch: optimization scatter, CSV export); otherwise freeze scope (T2: no feature sprawl) |
| Jan 12-13 | **demo recording milestone:** 2-3 min video per idea.md §7 arc — opens with the division statement "College+" (compliance trap T6), live intake sentence, majors bars, one-click financed plan + co-branded link, compare two saved plans, how-it-was-built beat (local vLLM Qwen4, Scorecard cache, GradBuddy API, deterministic math, LLM-down fallback); judges must be able to open the video (brief.json §rules) |
| Jan 14-15 | Devpost write-up draft: problem stats (Forbes 99% / Hope Center 3-in-5, cited), AI-disclosure paragraph (local vLLM, structured-output contract, deterministic fallback), tradeoffs paragraph (cached Scorecard extracts, cached GradBuddy plan, LLM-firewall), architecture diagram = plan/architecture.mmd rendered; public GitHub repo with steady commits (claim (e)) |
| Jan 16-17 | submission dry-run: repo public + README run steps; video uploaded/openable; write-up complete; workshop attendance forms filed (all eligible workshops + recording takeaways, due Jan 18 4pm CST); n8n Cloud Pro perk redemption noted (by Jan 24 2027 — stretch, do not block) |

**Week-4 milestone (hard):** everything submit-ready by Jan 17 evening — one buffer day
before the lock.

## Jan 18 — Submission day

- Morning: attend the 10:30 AM CST mechanical-design workshop if eligible; file ANY
  remaining attendance forms + recording takeaways.
- **By 4:00 PM CST:** final Devpost submission locked (project + video + repo link +
  write-up + workshop forms). No changes after the lock — the Jan 17 dry-run exists so
  this day is confirm-and-submit only.

---

## Dependency picture (waves, from tasks.json)

- **W1 (parallel):** t01 schema/db · t02 shell/router/api-client · t03 llm/prompts/fallbacks · t04 core wiring/health
- **W2 (parallel):** t05 seed+fixtures · t06 Scorecard+GradBuddy clients · t07 planner · t08 intake route
- **W3 (parallel):** t09 plan/share/saved routes · t10 majors/colleges routes · t11 compare/explain
- **W4 (parallel):** t12 IntakeView · t13 MajorsView · t14 PlanCard+ShareView · t15 Saved+Compare views
- **W5:** t16 integration wiring (needs t12-t15) · t17 e2e + runbook (needs t05, t08-t11)

Same-wave tasks touch disjoint files (tasks.json `files`), so waves dispatch concurrently
within the owner's 2-subagent cap; wave order is strict (deps acyclic).

## Risk checkpoints (tie to idea.md §6 register)

1. **GradBuddy access gated** -> t06 cached-sample path must be green by end of Week 2;
   contact at uat.gradbuddy.io/developers in Week 1 (NEEDS-HUMAN #2).
2. **Scorecard key/rate limits** -> t05/t06 seed+cache means zero live dependency at demo;
   key registration is Week 1 (NEEDS-HUMAN #1), never on the critical path.
3. **LLM down/slow on stage** -> t03/t08/t11 fallbacks + t17(e) LLM-down e2e test; rehearsal
   #1 in Week 3 proves it.
4. **Genericness** -> the optimization framing lives in PlanCard/CompareView wording + the
   Devpost write-up (Week 4), verbatim-tied to the GradBuddy workshop title.
5. **Demo-day network failure** -> cache-first reads (t01/t05/t06/t10) + run_demo.md
   offline mode (t17): seeded DB + local vLLM tunnel are the only externals, both with
   fallbacks.
