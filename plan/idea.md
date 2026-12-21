# GradPath — Binding Contract (Phase 4 SELECTION)

**Final project name:** GradPath
**One-liner:** Turn "I like marine biology" into a financed, earnings-verified education plan — an optimizer that compares real college-cost data and produces a GradBuddy-backed plan you can share.
**Division:** College+ (per opportunity.md §6: professional engineering capacity is the advantage; GradBuddy Best Overall $200 is division-agnostic).
**Theme fit:** "Tech for Student & Community Life" — GradPath serves the student life/financial decision AND the community/school partner layer (GradBuddy Plan API is free for nonprofits and schools, verified at uat.gradbuddy.io/developers), so it covers both halves of the theme: the individual student's plan and the institutions that route students to help.

---

## 1. Problem statement (cited, no invented stats)

- **99% of students report financial stress; 58% link it to mental health.** Forbes, May 19 2026 (headline-level, fact-sheet §3.1).
- **Three in five college students do not have enough to eat or a stable place to live.** The Hope Center for Student Basic Needs, Temple University (fact-sheet §3.1). Paying for education is a basic-needs decision, not a luxury one.
- **The GradBuddy track exists because "paying for education" decisions are underserved** — the sanctioned integration point is the GradBuddy Plan API (brief.json §sponsors; "considered in judging, not mandatory," brief.json §judging).
- **The student-facing education-decision explorer space has vacated.** CollegeVine, once a student-facing planning product, now markets itself as "Intelligent operations for the university" (verified fetch, 2026-12-21) — B2B/institutional, not student-native.
- **BigFuture (College Board) is free and covers exploration + cost estimators** (verified fetch: Vision Builder, College Cost Estimators, Career Quiz, College Quiz, Scholarship Search over 29,000 programs) **but produces no financed plan, no major-level earnings verification loop, and no shareable co-branded plan.** That is the named gap GradPath fills.

---

## 2. Users + core user journeys

**Personas**
- **Persona A — the decision-maker:** a high-school senior or college student choosing a major/college with financial anxiety (Forbes 99% stat). Enters vague interests + a budget ceiling.
- **Persona B — the router:** a counselor, advisor, or school/nonprofit partner (GradBuddy is free for them, verified) who reviews and shares a student's plan.

**Journey A (student, the demo arc)**
1. Enter interests + constraints (free text "I like marine biology, budget $20k/year" OR form/checkboxes).
2. See candidate majors with **real** Scorecard cost / graduation / earnings bars per institution and field.
3. Pick a college → one click generates a **financed plan card** (costs + grants + loans → plan) with a **co-branded GradBuddy link**.
4. Save the plan; toggle to **compare two saved plans** (e.g., State University vs Community College + transfer) showing 4-year total cost, projected earnings, and debt-load deltas.
5. Share the co-branded link with a counselor/parent.

**Journey B (counselor/partner)**
1. Open a shared plan link.
2. Review the tradeoffs (plain-language explanations from local Qwen).
3. Adjust constraints → re-generate.

**2-3 min demo arc mapped onto Journey A:** division statement (College+) → problem stat (Forbes 99% / Hope Center 3-in-5) → live intake → majors with real Scorecard bars → one click → financed plan card with co-branded link → compare two saved plans → how-it-was-built (local vLLM Qwen4, Scorecard cache, GradBuddy API, deterministic plan math, LLM-down fallback) → close.

---

## 3. Scope

**MVP core (must-build, ~4 weeks)**
- Interest/constraint intake (chat + form, both paths).
- Major exploration with Scorecard cost/earnings/graduation data (cached extracts).
- GradBuddy Plan API integration producing a financed plan + co-branded link.
- Plain-language tradeoff explanations from local Qwen.
- Saved-plan comparison view (2-3 plans, computed deltas).

**Stretch (if time)**
- Counselor/school-partner view (shared plan link, adjust constraints).
- CSV/print export of a plan.
- Multi-plan optimization chart (4-year total cost vs projected earnings scatter).
- Scholarship-search handoff (link out to BigFuture/GradBuddy scholarship search).

**Explicitly OUT of scope**
- Application essay help, campus-visit scheduling, tutoring/matching, application-status tracking. (BigFuture and GradBuddy's own products cover these; GradPath is the decision/financing orchestration layer, not the whole funnel.)

---

## 4. Feature list — AI-vs-deterministic split + LLM-down fallback

| Feature | AI (local Qwen4-35B-A3B-Abliterated, vLLM) | Deterministic | LLM-down fallback |
|---|---|---|---|
| Intake | free-text → structured interests/constraints JSON | form + checkboxes | form-only path (zero AI) |
| Major suggestion | maps interests → candidate majors + tradeoff language | lookup table by interest category | category lookup table |
| Cost/earnings/graduation data | — | Scorecard API + SQLite cache | cache (no AI needed) |
| Plan generation | narrative around the plan | GradBuddy Plan API math | cached plan + deterministic renderer |
| Tradeoff explanations | plain-language comparison | computed deltas | template sentences |
| Comparison view | — | computed 4-year totals | — |

**LLM-firewall guarantee:** the core product (intake → majors → Scorecard data → plan → compare) completes on cached/deterministic paths if the vLLM endpoint is unreachable. Every LLM call has a schema-validated structured-output contract; the deterministic fallback is a category lookup + template sentences. The demo video shows the AI moment working AND the write-up states the fallback (honest-tradeoff narration, opportunity.md §4).

---

## 5. Data / integration plan

| Source | What it gives | Realness (verified) | Local seed if unreliable |
|---|---|---|---|
| **College Scorecard API** (collegescorecard.ed.gov) | costs, graduation, earnings by institution + field (350+ major categories) | Verified free, fact-sheet §5. Register for a free key early. | Cache extracts in SQLite week 1; pre-compute demo majors. |
| **GradBuddy Plan API** (uat.gradbuddy.io/developers) | costs/grants/loans → plan + co-branded link; free for nonprofits/schools | Verified real (fetched 2026-12-21). Risk: access gating for hackathon teams. | Cache a sample plan response + deterministic plan-card renderer; contact at Dec 20 workshop. |
| **Local seed data** | realistic colleges + major categories | — | ~30-50 colleges + 350 major categories cached from Scorecard; sample GradBuddy plan for demo. |
| **n8n** (sponsor perk, optional) | plan-comparison workflow automation | brief.json §sponsors (Cloud Pro, redeem by Jan 24 2027) | Stretch only, not core. |

**No paid AI APIs.** Inference = self-hosted vLLM at https://fih.luranix.win/v1, model Qwen4-35B-A3B-Abliterated (OpenAI-compatible, env-configurable). Free-tier/no-key APIs only for data.

---

## 6. Technical risk register (top 5 + mitigations)

1. **GradBuddy API access gating** (UAT endpoint; "free for nonprofits and schools" — a hackathon team may not auto-qualify). → Mitigation: cache a sample plan response; deterministic plan-card renderer as fallback; contact GradBuddy at the Dec 20 workshop (also a bonus-point workshop); demo shows both live and cached paths.
2. **Scorecard API key / rate limits** (hackathon-week spikes). → Mitigation: cache extracts in SQLite in week 1; pre-compute the demo majors; no live dependency at demo time.
3. **LLM-down / slow inference on stage.** → Mitigation: structured-output contract + cached plan; demo narrates the fallback path (LLM-firewall principle).
4. **Genericness — "AI college explorer" is the most obvious idea.** → Mitigation: the optimization framing ("Big Life Decisions as Optimization Problems," the GradBuddy workshop title, verbatim) + named gap vs BigFuture/Naviance/CollegeVine + visible co-branded plan + comparison view. The product is the orchestration engine, not a chatbot over an API.
5. **Demo-day network failure.** → Mitigation: local vLLM primary; cached Scorecard data; pre-recorded fallback for the GradBuddy API call (Baddy Buddy cached-inference pattern, fact-sheet §2.2).

---

## 7. Demo story

**Single memorable moment:** type "I like marine biology, budget $20k/year" → majors appear with real Scorecard cost/earnings/graduation bars → one click produces a financed plan card with a co-branded GradBuddy link → toggle to compare two saved plans (State University vs Community College + transfer) showing 4-year total cost + projected earnings deltas. One sentence of input becomes a costed, earnings-verified, shareable education plan on screen.

**Closing statement:** "GradPath turns the scariest decision — paying for college — into an optimization problem you can see, compare, and share. Interests in, financed plans out."

---

## 8. Success criteria (testable claims + Devpost evidence)

**Testable claims (how we KNOW it works)**
- (a) Intake → majors render with real Scorecard numbers (verify a cached extract against a known college, e.g., check cost/graduation/earnings fields for one institution).
- (b) Plan card generates with a co-branded link (live GradBuddy API OR cached-plan renderer — both paths must work).
- (c) LLM-down mode still completes the full loop (form → majors → plan → compare) with zero AI calls.
- (d) Comparison view shows computed 4-year total-cost + projected-earnings deltas (deterministic math, no hallucination).
- (e) Repo has steady commits across the 30-day window + README with architecture diagram.

**Devpost evidence to capture**
- Screenshots: intake screen, major-bars view, financed-plan card, comparison view.
- Architecture diagram (intake → local vLLM structured output → Scorecard cache → GradBuddy plan math → comparison).
- AI-disclosure paragraph: local vLLM Qwen4-35B-A3B-Abliterated at fih.luranix.win/v1, structured-output contract, deterministic fallback.
- Tradeoffs paragraph: cached Scorecard extracts, cached GradBuddy plan for demo reliability, LLM-firewall.
- 2-3 min video stating division (College+) at the start (compliance trap T6).

---

## 9. Why this beat the other finalists (head-to-head, re-scores)

**Adversarial re-scores (20 each, 100 total) — earned, not carried over from ideation:**

| Criterion | GradPath | LeftFirst | TalkBoard | Syllabus-to-Semester |
|---|---|---|---|---|
| Originality | 14 | 14 | 15 | 13 |
| Impact & theme fit | 18 | 19 | 17 | 15 |
| Technical implementation | 15 | 13 | 14 | 15 |
| Demonstration potential | 16 | 16 | 16 | 14 |
| Feasibility / execution | 15 | 16 | 14 | 15 |
| **Total** | **78** | **78** | **76** | **72** |

**GradPath (78) — SELECTED.** Strongest competition entry, not the easiest. Attacks faced and answered:
- *Strongest argument against:* "AI college explorer is the most obvious idea — dozens of teams will do this." *Judge who discounts:* a judge who has seen 5 "AI college planner" entries scores originality 12-14. *Answer:* the product is the **orchestration engine** (interests → Scorecard-verified majors → GradBuddy-financed plan → multi-plan comparison), not a chatbot over an API; the optimization framing ties verbatim to the sponsor's workshop title.
- *Demo failure mode:* GradBuddy API call fails on stage. *Answer:* cached plan + deterministic renderer; demo shows both live and cached paths.
- *Why it wins head-to-head:* the only finalist with a **cash-track wedge** ($300 GradBuddy track, division-agnostic Best Overall $200) that most teams ignore (opportunity.md W1), plus the strongest verified-evidence chain (two verified free APIs + Forbes/Hope Center stats). LeftFirst edges raw impact (19 vs 18) but is the easiest build (CRUD marketplace) with a thin technical story and no track alignment; the impact gap is within noise and the track wedge tips expected value decisively to GradPath.

**LeftFirst (78) — dropped (runner-up).** Campus surplus-food rescue marketplace. Strongest impact stat (3-in-5 food insecurity, Hope Center) and strongest community theme fit, but: the marketplace pattern is familiar ("Too Good To Go for campus"), technical depth is thin (CRUD + one AI step), no track alignment. Wins on impact tie-break but loses on expected total once the track wedge is counted.

**TalkBoard (76) — dropped.** AI-assisted AAC symbol-board builder. Accessibility is a proven judge-pool favorite (Shepherd TreeHacks 2026 grand prize, BlinkAI Best Beginner, fact-sheet §2), and the AI-assisted situation-tailored customization is genuinely fresh. But: narrower user base (speech disabilities) vs food/money, symbol-asset licensing risk (ARASAAC/SymbolStix terms — label inference), and builder-UI labor (drag-drop, symbol grid, print/export) is the bulk of work in 4 weeks.

**Syllabus-to-Semester (72) — dropped (weakest).** Multimodal syllabus extraction → semester calendar. Good AI use (unstructured → structured, fact-sheet §6 top leverage) but: the "planner" category is the most crowded in student life (Google Calendar, Todoist, Motion, Notion, MyStudyLife — all verified/fact-sheet-scanned), the demo theater is weaker (a calendar rendering is not retellable like "interests → financed plan"), and there is no track alignment. MyStudyLife already ships an AI study coach ("Scout") that builds timetables from photos (verified fetch), so the AI-ingestion angle is not a wedge — the commute-awareness + syllabus-PDF-first extraction is, but it is incremental.

---

## 10. Competitor evidence (cited, with inferences labeled)

- **GradBuddy Plan API** — verified real (fetched uat.gradbuddy.io/developers, 2026-12-21): "Send a student's costs, grants and loan options; get back the plan GradBuddy would show them and a co-branded link. Free for nonprofits and schools." Products: College Cost Planner, Compare Colleges.
- **BigFuture (College Board)** — verified (fetched bigfuture.collegeboard.org): free; Vision Builder, College Cost Estimators, Career Quiz, College Quiz, Scholarship Search (29,000 programs). Gap: no financed-plan output, no major-level earnings verification, no shareable co-branded plan.
- **CollegeVine** — verified (fetched collegevine.com): pivoted to B2B "Intelligent operations for the university" — no longer a student-facing explorer. The student-native education-decision space has vacated.
- **Naviance** — [inference] school-district-gated planning (not fetched; known pattern). Gap: institutions control the experience, not the student.
- **College Scorecard** — verified (fact-sheet §5): free US college data, costs/graduation/earnings by institution + field, 350+ major categories. A data source, not a decision product.
- **Too Good To Go** — verified (fact-sheet §4.3): store/restaurant-centric, pickup windows, 200k+ businesses. Gap: no campus-dining/budget-aware variant.
- **LeanPath** — verified (fetched leanpath.com): AI food-waste management for enterprise (universities, hospitals, hotels); 5-15% of kitchen purchases wasted; 2-7X ROI. Gap: B2B ops-side analytics, not a student-facing rescue marketplace.
- **Proloquo2Go** — verified (fetched assistiveware.com/proloquo2go): "world's most popular AAC app," 27,000 symbols, 23 layouts, 100+ voices, 4 languages, "See pricing" (paywall). Gap: expensive, rigid for situation-tailored boards.
- **Cboard / LetMeTalk** — [inference] free/open-source AAC, rigid templates (fetches failed: cboard.org empty, letmetalk.eu DNS). Gap: no AI-assisted situation-tailored generation.
- **MyStudyLife** — verified (fetched mystudylife.com): 10M+ downloads, 187 countries, Scout AI study coach (builds timetable from photo, plans week), free + MSL+ upgrade, rotating/block/Week 1/2 timetables. Gap: no syllabus-PDF parsing for deadlines/weightings; no commute-awareness.
- **Motion** — verified (fact-sheet §4.2): work/team-centric AI scheduling. Gap: student semester-calendar use cases not centered.