# GradPath — Devpost Submission Draft

**Status: PREPARED ONLY.** Everything below is paste-ready; the two link fields are placeholders until the operator creates the public repo and records the video. Every claim traces to a verified artifact in the repo (cited inline in brackets — strip the brackets when pasting, or keep them; judges can open the files).

**Division: College+** (per plan/idea.md §binding contract). Compliance traps handled: division stated at the start of the demo video (Beat 1, presentation/demo-script.md); repo + video links filled before the Jan 18 4:00 PM CST lock.

---

## Field map (Devpost form → text below)

| Devpost field | Where |
|---|---|
| Project title | §1 |
| Tagline (short description) | §2 |
| Project description (full write-up) | §3 — paste as one block, headings included |
| Links → source code repo | §4 (PLACEHOLDER) |
| Links → demo video | §5 (PLACEHOLDER) |
| AI-use explanation | inside §3 (heading "AI usage") — also usable as the standalone AI field |

Note from research/brief.json §gaps: exact Devpost form fields were not verifiable without account access (rules page Cloudflare-blocked at fetch time). The homepage FAQ requires: public GitHub repo, 2–3 min demo video, and an explanation of AI use — all covered.

---

## §1 · Project title

```
GradPath
```

## §2 · Tagline (one-liner)

```
Turn "I like marine biology" into a financed, earnings-verified education plan — interests in, financed plans out.
```

## §3 · Project description (full write-up — paste as one block)

```markdown
## Problem

Paying for college is a basic-needs decision, not a luxury decision. 99% of students report
financial stress, and 58% link it to their mental health (Forbes, May 19 2026). Three in five
college students do not have enough to eat or a stable place to live (The Hope Center, Temple
University). Yet the tools students use to plan mostly stop at lists and cost estimates:
explorers (BigFuture) show you options, district tools (Naviance) are gated by schools, and the
student-facing planning space has drifted B2B (CollegeVine now markets itself as "intelligent
operations for the university"). Nobody turns a student's vague interests into a *financed,
earnings-verified plan* they can compare and share.

## Solution

GradPath is an education decision ledger. Type one sentence — "I like marine biology, budget
$20k/year" — and the app returns candidate majors with real College Scorecard cost,
six-year-earnings, and graduation-rate data per college, drawn as data bars with the student's
budget as a dashed threshold line. One click produces a financed plan card: four-year gross,
grant aid, four-year net, loans needed, and a payback ratio, plus a co-branded GradBuddy link.
Save two paths (State University vs Community College + transfer) and the comparison view shows
the deltas that decide the choice: cheapest four-year total, best projected earnings, debt
spread. Share the link and a counselor or parent opens a read-only view of the same plan.

The optimization framing is deliberately tied to the GradBuddy workshop we attended on Dec 20:
"Packing Your Knapsack for College: Big Life Decisions as Optimization Problems." The deltas ARE
the product.

## How it's built

**Stack.** Two processes: a FastAPI backend (:8301) owning all data, plan math, and LLM calls; a
React 19 + Vite 7 + TypeScript SPA (:8302) rendering six hash-routed views (Intake, Explore,
Plan, Saved, Compare, Share). SQLite in WAL mode is the cache-first data layer — six tables
(colleges, majors, major_outcomes, scorecard_extracts, plans, saved_plans), parameterized queries
only. Seed fixtures: 33 colleges, 44 majors, 1,452 major-outcome rows.

**Model selection.** Inference is a self-hosted vLLM endpoint serving Qwen4-35B-A3B-Abliterated
(OpenAI-compatible, fully env-configurable). Chosen because: open-weight with no paid AI APIs;
privacy (the only egress for inference is the student's interest sentence, to our own endpoint);
headroom for structured-output contracts and future image-based intake; and a client that is
never hardcoded, so the endpoint or model can move without code changes.

**Inference pipeline.** Five stages: (1) three prompt builders, each fixing an exact JSON schema
— intake interests (1–8 strings ≤60 chars, budget 1000–200000 or null, 0–6 preferences ≤40
chars); plan narrative (headline ≤90 / why ≤280 / risks 0–3 ×120, prose only, with the
deterministic figures embedded as FINAL values); tradeoff explain (1–4 sentences ≤200 chars,
each citing at least one payload number, payload truncated to 4,000 chars). (2) json_mode
(`response_format: json_object`). (3) strict schema validators — a response that fails
validation is not trusted. (4) exactly one repair retry, plus 2 transport retries with
exponential backoff. (5) deterministic fallback: keyword interest map + `$20k` budget regex,
template narrative, template sentences. Responses carry honest flags (`llm_used`, `fallback`,
`source`).

**Data flow.** Intake (chat or zero-AI form) → majors via a deterministic SQLite join ranked by
category match then budget fit (cache-first; live Scorecard refresh only on cache miss with a
key) → plan generation: GradBuddy Plan API tried first (live), on failure the cached sample plan
re-rendered for the chosen college, on no cache the deterministic renderer alone — with the
co-branded link always present → save → compare on 2–3 saved plans with pure deterministic delta
math → share via an 8-char URL-safe slug (48 bits of entropy, UNIQUE constraint, format-gated).
The LLM is called on exactly three endpoints (intake-chat, plan narrative, explain) and NEVER on
majors, colleges, compare, CRUD, or share.

**Performance (measured, not asserted).** Production build: 45 modules, 288.83 kB JS, 69.08 kB
CSS, built in ~1.5s. Cache-first reads hit SQLite only (sub-10ms); the demo's slowest step is the
chat-intake LLM call (~1–3s on local vLLM), mitigated by the instant form path; plan math is
<100ms; the optional narrative is capped at 20s and non-blocking, so the card renders even if
prose is slow. Every external dependency sits behind a cache-or-fallback adapter: the core loop
completes with zero live network calls at demo time.

**Evaluation.** 290 backend tests + 111 frontend tests green; 18/18 live integration-gate checks
recorded (qa/integration.json); 10 hermetic e2e journey tests including the LLM-down full loop.
Plan arithmetic was independently re-derived by hand during QA, not trusted from the app: ASU
Tempe 24,936×4 = 99,744 gross; (24,936−11,480)×4 = 53,824 grant aid; net 45,920; payback
45,920/58,900 = 0.78x. Compare deltas verified: cost gap +$34,960, earnings gap +$8,200; every
AI explain sentence's number checked against the payload (e.g., 76.1% = 34,960/45,920).

**Failure cases — all proven by tests, none handled by hope.**
- LLM down or slow: the full loop completes with zero AI calls — keyword intake, template
  narrative (the plan's own numbers interpolated), template explain. `/health` degrades honestly
  (`llm_reachable:false`), never a 5xx. Proven by e2e step 9 (real `llm.chat` against a dead
  endpoint).
- GradBuddy API gated or unreachable (UAT endpoint; a hackathon team may not auto-qualify): the
  cached sample plan re-renders for the chosen college with the co-branded link intact
  (`source: gradbuddy_cached`). Proven by e2e steps 4 and 4b.
- Scorecard no-key or rate-limited: the seeded SQLite cache serves cost/graduation/earnings with
  zero HTTP (`provenance: seeded/cached` stamps). Proven by e2e step 3.
- Malformed input or bad share slug: uniform error envelope, snake_case codes, bounded echo,
  designed 404 — no stack traces in client payloads.

## Challenges we ran into

1. **GradBuddy access gating.** The Plan API is a UAT endpoint, "free for nonprofits and schools"
   — a hackathon team may not auto-qualify. We built a three-tier plan-source ladder (live →
   cached sample → deterministic renderer) so the co-branded plan moment survives the outage, and
   used the Dec 20 GradBuddy workshop as the sanctioned contact point for real access. Both live
   and cached paths are proven by tests.
2. **Scorecard rate limits during hackathon week.** We made the data layer cache-first from day
   one: raw API payloads land in a `scorecard_extracts` table (cache_key → payload + fetched_at),
   demo majors are pre-computed, and live refresh happens only on cache miss with a key present.
   The demo never depends on the API being up.
3. **LLM-down on stage.** The obvious fix is "retry," but we designed the LLM firewall instead:
   every call site is wrapped so a dead endpoint degrades to the deterministic fallback with
   honest stamps instead of failing. The e2e suite proves the full loop with the real client
   against an unreachable endpoint.
4. **Genericness.** "AI college explorer" is the most obvious hackathon idea. The wedge is the
   orchestration: interests → Scorecard-verified majors → GradBuddy-financed plan → multi-plan
   comparison, with visible deltas and an honest provenance system. The product is the optimizer,
   not a chatbot over an API.
5. **Prompt injection.** Bounded three ways: json_mode + strict schema validators; one repair
   retry then deterministic fallback; plan numbers computed by deterministic code and embedded as
   FINAL figures, so injected text cannot alter plan math.

## What it does / what we're proud of

- The full decision loop works end to end: one sentence in, financed plan out, two plans
  compared, one link shared.
- Evidence, not adjectives: 290 backend + 111 frontend tests green; 18/18 live integration gate;
  10 e2e journeys including the LLM-down full loop; production build 45 modules / 288.83 kB JS.
- Honesty system baked into the UI: source stamps (GradBuddy · Live / Cached / Deterministic),
  narrative stamps (AI · Live vs Template · Fallback), zero-AI stamps (Zero-AI · deterministic).
  Judges can see which path ran for every claim on screen.
- Security audit clean: 0 Critical / 0 High; `npm audit` 0 vulnerabilities; `pip-audit` clean
  across 183 packages; no PII collected or logged; no third-party data egress.
- Accessibility: AA contrast verified by independent WCAG relative-luminance computation (all
  pairs ≥ 4.5:1; ink-on-paper 13.41:1); reduced-motion support; live-region announcements.
- Repo hygiene: task-by-task commit history across the build window (design → scaffold → t01–t17
  → QA → security → deployment → pitch), `.env`/DB/build artifacts gitignored, zero secrets in
  code, configs, the built bundle, or git history.

## What's next

From our security audit's accepted demo-scope limitations and the scope stretch list:
- User accounts + ownership-scoped saved plans and share management (demo is single-user by design).
- Rate limiting per IP + an LLM concurrency cap before any public deployment.
- Security-headers middleware (`X-Content-Type-Options`, `X-Frame-Options`/CSP, `Referrer-Policy`).
- Exact dependency pinning (lockfile) for reproducible clones; keep npm-audit + pip-audit in the
  release checklist.
- `http`/`https` scheme validation on the upstream co-branded link at the GradBuddy boundary.
- Share-slug collision retry for pathological scale.
- CSV/print export of a plan; multi-plan optimization chart (4-year total cost vs projected
  earnings scatter); scholarship-search handoff.
- Counselor-side constraint adjustment from the shared view (re-generate without re-typing).
- Image-based intake (a photo of a financial-aid letter or syllabus) — the model choice keeps
  that headroom without re-platforming.

## AI usage

GradPath uses a **self-hosted** vLLM endpoint serving the open-weight model
**Qwen4-35B-A3B-Abliterated** (OpenAI-compatible, env-configurable). No paid AI APIs.

- **Runtime AI:** three jobs — parse free-text intake into structured JSON (chat path), write
  plan-narrative prose, and word tradeoff explanations. Every call is behind a structured-output
  contract: `response_format: json_object` + strict schema validators + one repair retry +
  deterministic fallback.
- **What AI never does here:** source a number. Plan math and comparison deltas are deterministic
  code; the LLM writes prose around final figures.
- **Privacy:** the only egress for inference is the student's interest sentence, to the
  self-hosted endpoint. No third-party data egress; no PII collected or logged.
- **Firewall:** if the model is unreachable, the full loop completes on cached/deterministic
  paths with honest stamps — proven by the e2e suite.
- **Development:** AI coding assistance was used during the build period; the team understands
  and can explain the code, design choices, and development process (judge Q&A prep lives in the
  repo at `presentation/qa-prep.md`).
```

## §4 · Links — source code

```
PLACEHOLDER — https://github.com/<operator>/gradpath   (operator creates + pushes the public repo before submitting; see compliance-checklist.md)
```

## §5 · Links — demo video

```
PLACEHOLDER — operator records per presentation/demo-script.md (division "College+" stated in the FIRST seconds — compliance trap) and uploads where judges can open the link. 2:00–3:00 total.
```

---

## Operator notes before pasting

1. Replace both PLACEHOLDER link blocks (§4, §5) — the submission is incomplete without them.
2. Strip or keep the `[bracket citations]` style as you like; every figure above is quoted from verified repo artifacts (`qa/report.md`, `qa/security.md`, `qa/integration.json`, `app/backend/scripts/run_demo.md`, `presentation/technical-explanation.md`).
3. The Devpost description field is one rich-text block: paste §3 as-is (headings render). If the form has a separate "AI usage" field, the §3 "AI usage" heading doubles as it.
4. No invented stats, no user numbers — the only statistics claimed are the two cited problem stats (Forbes 2026; Hope Center) and measured repo evidence.
5. Team-size rule: 1–4 teammates, all in the College+ division (brief.json §team_rules). Add team member names to the Devpost form.