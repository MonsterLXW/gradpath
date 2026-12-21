# GradPath — Pitch Outline (Phase 11)

**Division:** College+ (Cosmo Hacks 2026, "Tech for Student & Community Life").
**One-liner (idea.md, verbatim):** Turn "I like marine biology" into a financed, earnings-verified education plan — an optimizer that compares real college-cost data and produces a GradBuddy-backed plan you can share.
**Closing statement (idea.md §7, verbatim):** "GradPath turns the scariest decision — paying for college — into an optimization problem you can see, compare, and share. Interests in, financed plans out."

Every claim below traces to verified evidence (plan/idea.md, qa/report.md, qa/security.md, qa/integration.json, app/backend/scripts/run_demo.md). No invented stats.

---

## 2-minute elevator (spoken)

| Time | Beat | Content |
|---|---|---|
| 0:00–0:15 | Division + hook | "This is our **College+** division entry." GradPath turns one sentence — "I like marine biology, budget $20k/year" — into a financed, earnings-verified education plan. |
| 0:15–0:35 | Problem | 99% of students report financial stress; 58% link it to mental health (Forbes, May 19 2026). Three in five college students do not have enough to eat or a stable place to live (Hope Center, Temple University). Paying for education is a basic-needs decision. The student-native explorer space has vacated (CollegeVine pivoted B2B, verified fetch 2026-12-21). |
| 0:35–1:05 | Solution | Interests in, financed plans out. Dual path (SAY IT chat / FILL IT form, zero AI). One sentence → majors with real Scorecard cost/earnings/graduation bars → one click → financed plan card (GradBuddy Plan API) → save → compare 2–3 plans → share co-branded link. Optimization framing ties verbatim to the GradBuddy workshop title: "Big Life Decisions as Optimization Problems." |
| 1:05–1:40 | Demo moment | The UF + Marine Biology @ $10k/year numbers: gross $114,704 / grant aid −$61,544 / four-year net $53,160 / loans needed $13,160 / payback 0.90x — plus the compare deltas (cost gap, earnings gap, debt spread), all deterministic math. |
| 1:40–2:00 | Firewall + evidence + close | Self-hosted vLLM (Qwen4-35B-A3B-Abliterated, no paid AI APIs), structured-output contract with schema validators + repair retry + deterministic fallback; the full loop completes with zero AI calls. 290 backend + 111 frontend tests green; 18/18 live integration gate. Close verbatim. |

---

## 5-minute full version (live judging / closing-ceremony slides)

1. **0:00–0:30 — Division + hook + one-liner.** College+ stated first (compliance trap T6). The problem in two cited stats (Forbes 99%/58%; Hope Center 3-in-5). The student-native education-decision explorer space has vacated — BigFuture is free but produces no financed plan, no major-level earnings verification loop, no shareable co-branded plan (idea.md §1, §10).
2. **0:30–1:15 — Solution + users.** Persona A (the decision-maker: senior/student, vague interests + budget ceiling) and Persona B (the router: counselor/advisor/school-nonprofit partner; GradBuddy Plan API free for them, verified). Journey A (student) and Journey B (counselor). Optimization framing verbatim from the Dec 20 GradBuddy workshop.
3. **1:15–2:30 — Live demo arc** (the repeatable marine-biology scenario): intake (chat + form dual path, llm_used stamp) → majors ledger with real Scorecard-style bars + budget threshold line → one click → financed plan card (UF @ $10k: $114,704 / −$61,544 / $53,160 / $13,160 / 0.90x) + co-branded GradBuddy link + provenance stamps → save + compare (ASU Tempe vs CC Denver + transfer: cost gap +$34,960, earnings gap +$8,200, debt spread — all computed) → share read-only link. (qa/report.md §2, verified math.)
4. **2:30–3:30 — How it's built.** Two-process app: FastAPI backend :8301 + React SPA :8302; SQLite cache-first data layer (6 tables, WAL); 12 endpoints. Inference pipeline: prompt builders → json_mode → schema validators → one repair retry → deterministic fallback (LLM-firewall). Numbers never LLM-sourced — planner.py computes gross/grant/net/debt/payback; the LLM writes prose around final figures. Every upstream (Scorecard, GradBuddy, vLLM) sits behind a cache-or-fallback adapter: the core loop completes with zero live network calls.
5. **3:30–4:15 — AI disclosure + evidence.** Local self-hosted vLLM Qwen4-35B-A3B-Abliterated at fih.luranix.win/v1 (no paid AI APIs); structured-output contract; deterministic fallback; no third-party egress (interest sentence only). Receipts: 290 backend + 111 frontend tests green; 18/18 live integration gate; 10 e2e journey tests incl. full LLM-down loop; slop scan 10/10; AA contrast verified 13.41:1 → 4.97:1; npm audit 0 vulns; pip-audit 183 packages clean; production build 45 modules / 288KB JS.
6. **4:15–4:45 — Why it matters + tradeoffs.** Theme fit both halves (student plan + institutions that route students). Honest tradeoffs: curated realistic-real seed fixtures in Scorecard shape (live refresh optional, never on the critical path); cached GradBuddy sample for demo reliability; LLM-firewall doctrine. Accepted limitations (security.md §4): auth/ownership, rate limiting, security headers, dependency pinning, upstream link scheme validation — each with a recommended fix recorded.
7. **4:45–5:00 — Close.** Verbatim: "GradPath turns the scariest decision — paying for college — into an optimization problem you can see, compare, and share. Interests in, financed plans out." Division reminder: College+.

---

## Mapping to deliverables

- The 2-minute elevator maps 1:1 onto the video beats in `presentation/demo-script.md`.
- The 5-minute version maps onto `presentation/slides.html` (10 slides, 00–09) for live judging.
- Judge Q&A prep: `presentation/qa-prep.md` · Technical depth: `presentation/technical-explanation.md`.