# Cosmo Hacks 2026 — Opportunity Analysis (Phase 2)

Compiled 2026-12-21 by hf-strategy. Evidence source: `research/fact-sheet.md` (cited by section), `research/brief.json`, `research/brief.md`, `C:\HackathonFactory\DESIGN_MANIFESTO.md`. All claims trace to fetched pages; headline-only items are labeled as such.

---

## 0. The single most important fact about this competition

**3,800+ registrations, 120 countries, 84 judges (brief.json §event_stats).** Two divisions judged separately, so roughly half the field competes against itself. With a rubric of 5x20 and a +21 workshop bonus on top, the median submission will look like: decent idea, decent demo, thin code story, no sponsor alignment, workshop forms forgotten. Winning here is not about being the smartest build — it is about being the most *evidenced, aligned, and demo-able* submission in a field where most teams under-deliver on exactly the things the rubric weights.

The base score is out of 100; the workshop bonus pushes the ceiling to 121. A project scoring 80/100 with all 7 workshop forms filed beats a 95/100 project that skipped the forms. Free points are free points.

---

## 1. Rubric decode — what scores 16-20 in each category

The official guide (brief.json §judging): 16-20 = "Exceptionally strong, with clear evidence." Note the phrase: **clear evidence**. Every category below is written around what evidence a judge can verify from the Devpost submission + repo + video alone, because judging is remote (Jan 18-22, no live pitch).

### 1.1 Creativity (20 pts) — "Is the idea original, or does it improve an existing solution in a thoughtful way?"

| Band | What it looks like in this competition |
|---|---|
| 11-15 (meets well) | A sensible student-life app (campus finder, study planner, event board) executed cleanly. No novelty, no risk. |
| 16-20 (exceptional) | A **concept a judge can repeat in one sentence** that they have not seen three times this hackathon. Per fact-sheet §2 pattern: winners pair "a REAL daily friction with a recently-unlocked capability" — the novelty lives in the *application pattern*, not the model. Concretely for Cosmo Hacks: a capability combo that is fresh in 2026-27 (multimodal vision+voice agent loops, computer-use, on-device/local inference as a design choice, agentic workflows — cf. HackOverflow winning TreeHacks 2026's agent prize), OR a thoughtful improvement on a scanned incumbent with a named gap (fact-sheet §4: e.g. Too Good To Go is store-centric; no campus-dining/budget-aware variant exists). |
| Trap that caps you at 8-12 | "AI chatbot for [student domain]." The rubric explicitly allows improvement on existing solutions — so name the incumbent, name its gap (from a fetched product page, not a vibe), and state the improvement. |

**Evidence a judge accepts:** a named competitor + documented gap + a visible new interaction pattern in the demo video. Not a claims slide.

### 1.2 Functionality (20 pts) — "Do the main features work? Does the demo show a usable project?"

| Band | What it looks like |
|---|---|
| 11-15 | 2-3 features work end-to-end; demo shows a happy path. |
| 16-20 | **The full product loop works live in the video**, with zero visible seams: input -> process -> output -> next action. Includes empty states, an error/edge case handled gracefully, and *realistic seed data* (a judge who sees "Dining Hall: 3 items left, $2.50, closes 9pm" believes; a judge who sees "Lorem ipsum food" does not). The Baddy Buddy lesson (fact-sheet §2.2): honest engineering tradeoffs like caching heavy inference for the demo read as maturity, not shortcuts — as long as it's narrated. |
| Trap that caps you at 6-10 | Feature sprawl (6 half-working features) or a "demo-only shell" where the UI exists but the backend is mocked and never explained. The rubric asks whether the demo shows a *usable* project — usable means a stranger could adopt it, not a screenshot. |

**Evidence a judge accepts:** unbroken screen recording of the real flow; the video must be openable by judges (brief.json §required_deliverables — a broken/private video link silently costs Presentation points).

### 1.3 Technical implementation (20 pts) — "Is the project built well? Can the team explain its code, tools, and technical decisions?"

This criterion has two halves and most teams only earn the first:

- **Half A — the code is well-built.** Public GitHub repo with *commit history reviewed* (brief.json §rules). A repo that shows steady commits across the 30-day window, clean structure, tests or at least a working build, a README that explains architecture. Deployxa ($1,000/$500/$250 credits, fact-sheet §sponsors) makes free hosting available — a live deployed URL + repo is the strongest package.
- **Half B — the team can explain decisions.** Remote judging + Devpost Q&A means the "explanation" is written: architecture diagram, why-this-stack, honest tradeoffs, AI-use disclosure. FaceTimeOS's REST-first parallel-build narration and Baddy Buddy's cached-inference narration are the model (fact-sheet §2). For an AI feature: state the model/endpoint, the prompt strategy, the structured-output contract, the fallback when the LLM is down.
- 16-20 = both halves with **clear evidence**: repo + deployed demo + architecture doc + narrated tradeoffs + a defensible AI layer (local vLLM Qwen4 — zero cost, offline-safe, fact-sheet §5-6).

**Trap that caps you at 8-12:** no-code-only builds with no architecture story (rules require the team to explain the build), or AI bolted on without disclosure of how it works.

### 1.4 Impact and theme fit (20 pts) — "Does it address a clear problem for students, schools, or communities? Would the intended users benefit?"

**This is the load-bearing criterion: it is tie-breaker #1** (brief.json §judging tie_breakers: impact -> functionality -> technical). A project can be technically modest and still win if impact is exceptional and clearly evidenced.

- 16-20 = a problem **named with a cited stat or a real user story** from the fact-sheet evidence base (e.g. Hope Center: 3-in-5 college students lack enough food or stable housing, §3.1; MTU Cork: 85-86% of students miss lectures due to commuting, §3.3; Forbes: 99% financial stress, 58% linked to mental health, §3.1 — headline-level, cite as such), **plus** a defined user persona, **plus** visible proof in the demo that the intended user benefits (the flow that a real student would actually run).
- The theme is "Tech for **Student & Community Life**" — projects that touch *community* (not just individual student productivity) get an edge on the tie-break. Fact-sheet §4's cross-cutting observation: every scanned incumbent owns one slice; nothing integrates campus-life slices around basic-needs reality.
- Trap that caps you at 8-12: "useful for students" stated in the abstract with no persona, no stat, no evidence the user benefits. Also: drifting off-theme into generic SaaS (the rubric asks theme fit explicitly — a project that could be any company's product loses points even if it works).

### 1.5 Presentation (20 pts) — "Does the submission clearly explain the problem, solution, how it was built, and demonstrate it working?"

Remote judging means Presentation = **the Devpost page + the 2-3 min video**, self-contained. The video must: state the division at the start (omission = prize-ineligible, brief.json §rules), show the product working, and explain the build. 16-20 = a video structured problem(15s) -> solution(30s) -> live demo(90s) -> how-it-was-built(30s) -> close(15s), with the design manifesto's visual discipline carried into the deck/UI (fact-sheet §2: "memorable-demo beats feature-count" — one shot a judge retells).

**Traps that cap you at 6-10:** video that is a feature tour without a problem statement; no architecture explanation; or the compliance traps (division not stated, repo not public, AI use undisclosed).

### Cross-cutting: the workshop bonus is strategy, not admin

+3 pts per workshop, verified by attendance form, max 7 confirmed workshops = +21 (brief.json §judging). The 7 confirmed (brief.json §workshops_confirmed): Formaloo (Dec 19 2pm), Momen (Dec 19 9pm), Defold (Dec 20 10:30am), GradBuddy (Dec 20 12:30pm), IMC FRC 4191 "AI Applications in FRC" (Dec 20 2:30pm), Building with AI (Dec 20 4pm), Thunderstrike FTC mechanical design (Jan 18 10:30am — note: this one lands on submission day; the form rule allows recording + takeaway if timezone conflicts, but the Jan 18 form deadline is 4pm CST same day — plan to attend live or file the recording takeaway immediately). **Counter-move: calendar all 7 at kickoff; file forms same day; the two Dec 19-20 workshops overlap the first build week, so treat attendance as non-negotiable and schedule build sprints around them.** The GradBuddy workshop ("Packing Your Knapsack for College: Big Life Decisions as Optimization Problems") doubles as free domain research for the $300 track.

---

## 2. Win-pattern extraction — what the 8 case studies share

Source: fact-sheet §2 (full case studies 1-8 + verified winner headlines 9-19). The patterns below are labeled [INFERENCE] in the fact sheet itself; they are the distilled DNA of verified winners:

1. **Real daily friction + recently-unlocked capability.** FaceTimeOS: homework locked on the desktop when AWS went down -> computer-use agent over a FaceTime call. Baddy Buddy: badminton practice analytics -> bundled pose model. run-from-duo: heritage-language reconnect -> realtime voice in a VR game. Shepherd: visual impairment -> CV-steered smart cane. Hawkwatch: missed surveillance moments -> multi-stream CV alerts. OmNom: late-night hunger -> autonomous food robot. **Tactic to copy: write the friction as a sentence before writing any code; the friction is the why, the capability is the how (fact-sheet §2 patterns).**
2. **One-sentence memorable demo.** "Call your Mac on FaceTime"; "a robot that delivers late-night food"; "a smart cane that steers." Each is retellable by a judge. **Tactic: design the demo moment first (a single 30-second sequence), then build the product around it. Do not design a tour; design a moment.**
3. **Scope discipline via reuse.** Baddy Buddy reused a bundled open model instead of training; FaceTimeOS pre-defined REST interfaces so teammates built in parallel; run-from-duo reused game scripts. **Tactic: for a 30-day window, reuse is a feature — bundled models, open datasets, sponsor tools, scaffolded UI. Spend novelty budget on the interaction loop, not the plumbing.**
4. **Concrete user context named.** "Car commute," "campus bike ride," "nationally-ranked junior player," "visually impaired user," "security monitor," "hungry late-night student." **Tactic: every idea must name its persona in one line; this feeds Impact directly (tie-breaker #1).**
5. **Honest tradeoff narration.** Cached inference, tool-wrapping weak model behavior, offline fallbacks. **Tactic: the Devpost write-up should include a "tradeoffs" paragraph — judges reward teams who know what they compromised and why.**
6. **Judge-pool alignment signal.** TreeHacks 2025-26 judged creativity + technological complexity + social impact and awarded Most Creative / Most Impactful / Most Technically Complex / Best Beginner — "nearly the same rubric as Cosmo Hacks" (fact-sheet §2 note, [INFERENCE]). Accessibility and student food/safety repeated as grand-prize material across two years. **Tactic: a project that would plausibly win at TreeHacks 2025-26 is well-aimed here. Bias toward accessibility + student basic needs + a visible AI/CV mechanism.**

---

## 3. Trap zones — failure modes and counter-moves

| # | Trap zone | Why it loses in *this* competition | Counter-move |
|---|---|---|---|
| T1 | **Generic AI chatbot wrapper** ("chatbot for campus life") | 3,800 registrations means dozens of chatbot entries; rubric Creativity asks for originality or a thoughtful improvement — a wrapper has neither, and the rubric explicitly credits improvement on existing solutions, which a wrapper doesn't name. | Anchor on a named incumbent + documented gap (fact-sheet §4 scans YNAB, Motion, Too Good To Go, Handshake, Citymapper, Idealist, Noonlight, GradBuddy) and add an interaction pattern the incumbent lacks (vision input, agentic loop, community layer). |
| T2 | **Feature sprawl** (5-8 half-built features) | Functionality rubric asks "do the *main* features work" — sprawl dilutes evidence; judges can't verify 8 features in a 2-3 min video. | Pick ONE core loop, prove it end-to-end, add at most two supporting features. Say "we cut X to keep Y solid" in the write-up (narrated tradeoffs, pattern 5). |
| T3 | **Demo-only shell** (UI mocks a backend that never runs) | Functionality + Technical both collapse: the repo shows no real logic, the video shows no real flow. | Build the thinnest real end-to-end path first (input -> local vLLM -> structured output -> persisted state -> UI). Mock only what you explicitly disclose as mocked. |
| T4 | **Dependency on unreliable external services** | Free tiers throttle (fact-sheet §6 caveat: hackathon-week spikes); GTFS/Idealist specifics are UNVERIFIED (fact-sheet §7); demo-day network failure kills a live demo (FaceTimeOS hit "no WiFi"). | Local vLLM as primary AI path; cache/precompute heavy results (Baddy Buddy pattern); pre-recorded fallback for every live moment; prefer no-key APIs (Open-Meteo, Overpass, College Scorecard, Wikipedia — fact-sheet §5). |
| T5 | **Un-demo-able backend** (great architecture, invisible in video) | Remote judging: if the judge can't see it work, it scores 1-10 on Functionality regardless of code quality. | Design a "show, don't tell" moment for every serious backend piece: a live query, a structured-output JSON card, a before/after state change. Architecture diagram in the Devpost page covers the Technical half. |
| T6 | **Compliance self-own** | Brief.json §rules lists prize-killers: division not stated in video, non-public repo, undisclosed AI use, recycled prior project. | Build a compliance checklist into the submission plan: public repo with steady commits, video script that opens with the division statement, AI-disclosure paragraph, workshop forms filed for all 7. |
| T7 | **Timeline overrun across the holidays** | 30-day window spans Dec 19 - Jan 18 including New Year; verified winners all scoped to proof-of-concept (fact-sheet §2). | Week 1: friction statement + architecture + one walking skeleton. Weeks 2-3: core loop + demo moment. Week 4: polish + video + submission + workshop forms. Front-load. |
| T8 | **Theme drift** | "Tech for Student & Community Life" is the theme AND tie-breaker #1; a generic productivity SaaS loses even if polished. | Every feature must map to a student/school/community need with a named persona; if a feature serves none, cut it. |

---

## 4. The AI doctrine

### Where AI/LLM earns real advantage (fact-sheet §6 capability scan)

- **Unstructured input -> structured output.** Vision+text models (Qwen4 57B, Qwen3.8-Flash-Next are Image-Text-to-Text per §5) turning flyers, syllabi, whiteboards, posters into data. This is the highest-leverage use: it replaces a form-filling burden students actually hate.
- **Conversational/tutoring/Q&A + summarization** — core strength, zero-cost local inference (vLLM + Qwen4-35B-A3B, 128K context, §5).
- **Agentic/tool-use loops** — classify, route, book, generate; multi-step agent demos are current judge-bait (HackOverflow pattern, §2.8; Groq docs list tool use/structured outputs as first-class, §5).
- **Voice** — Qwen3-TTS + Web Speech API STT for realtime voice demos; complexity caveat: audio plumbing is the risky part (§6), so scope voice to ONE moment.
- **RAG over campus docs** — syllabi, dining menus, club lists; standard pattern, cost-free demo (§6).
- **Moderation/safety** — Qwen3Guard exists as a dedicated open guardrail model (§5); use it rather than building moderation from scratch.

### Where deterministic code is better (do NOT LLM-ify these)

- Scheduling math, route/timing calculations, budget comparisons, eligibility checks, notification rules — deterministic logic is testable, explainable to judges, and never hallucinates. Use the LLM at the edges (understanding input, generating natural-language explanations), not the core.
- Data persistence, search, filtering — SQLite/Postgres + plain queries. An LLM over a searchable store is slower and less reliable than the store.

### The LLM firewall principle (hard rule for every idea)

**The core product must work with the LLM down. The AI layer enhances, never gates.**

Concretely: (1) the app boots, renders, and completes its primary loop on cached/deterministic paths if the vLLM endpoint is unreachable; (2) every LLM call has a schema-validated output contract (structured outputs, not free text) with a deterministic fallback (e.g. rule-based classifier, canned summary); (3) the demo video shows the AI moment working AND the write-up states the fallback — this is exactly the "honest tradeoff narration" winners earned points for, and it directly feeds the Technical-implementation criterion ("can the team explain its code, tools, and technical decisions?").

Build assets: local vLLM at https://fih.luranix.win/v1, model Qwen4-35B-A3B-Abliterated (OpenAI-compatible, env-configurable) — offline-safe, zero marginal cost, no rate limits at demo time. Free-tier fallbacks (Gemini/Groq) exist but must stay secondary (§6 caveat: throttling).

---

## 5. Strategic wedges — 4-6 distinct positions available

Each wedge is a way to win that most of the 3,800-team field will not occupy. Evidence per wedge in parentheses.

**W1 — GradBuddy track alignment ($300: $200 Best Overall + $100 Best High School).**
The track explicitly rewards "the best project helping students make informed decisions about paying for education" (brief.json §sponsors). The sanctioned integration point is the GradBuddy Plan API (post costs/grants/loans -> get plan + co-branded link; free for nonprofits/schools, fact-sheet §4.8), and using it "is considered as part of the judging criteria but is not mandatory" (brief.json §judging). Pair with College Scorecard (free US college data: costs, graduation, earnings by institution/field, §5) and the financial-stress evidence (Forbes: 99% report financial stress, 58% link it to mental health — headline-level, §3.1). Fewer competitors: most teams will ignore a named API track; a project that visibly uses the API + Scorecard data competes for $300 against a much smaller pool than the general field. The GradBuddy workshop (Dec 20 12:30pm, "Packing Your Knapsack...") is free domain research AND a bonus point.

**W2 — Workshop-bonus capture (+21 free points).**
7 confirmed workshops, +3/team each via attendance form (brief.json §judging, §workshops_confirmed). Cheap, verifiable, and it separates a tied 80 from an 83 — and ties break on Impact, so bonus points literally decide close races. Counter-move: calendar + file forms same-day for all 7; the two Dec 19-20 workshops overlap the first build week, so treat attendance as non-negotiable and schedule build sprints around them.

**W3 — Demo-theater design (the one-sentence moment).**
Fact-sheet §2 pattern 2: winners are defined by a retellable demo moment. With 84 remote judges scoring from a 2-3 min video, the video IS the pitch. Counter-move: design the 30-second winning moment first (e.g. a phone call that drives a computer; a cane that steers), then build the product around proving it. This wedge is free and applies to every idea in Phase 3.

**W4 — Community-layer differentiation (the theme's second half).**
The theme is "Student **& Community** Life." Competitor scan (fact-sheet §4) shows every incumbent owns one slice (money, schedule, food, careers, transit, volunteering, safety) and none integrates campus-life slices around basic-needs reality (3-in-5 stat, §3.1). Cross-cutting observation [INFERENCE]: "A hackathon project that integrates 2-3 slices around one clear student problem would differentiate against all of them." Wedge: build a community/basic-needs-native tool (food+transport+money discovery, campus mutual aid, community resource mapping) rather than another individual-productivity app. This feeds tie-breaker #1 directly.

**W5 — Sponsor-tool leverage (tools = fewer competitors + judge familiarity).**
Defold track: EUR 245 Steam gift cards, up to 10 winning games (1st EUR100...4th-10th EUR10, brief.json §sponsors) — a *game* entry competes in a track with far fewer entrants than the general field, and Defold sponsors a workshop + mentoring. ONLYOFFICE ($150 toward division prizes) and n8n (Cloud Pro perk, redeem by Jan 24 2027) + Firecrawl (10k credits) are sanctioned tooling that signals sponsor-awareness. Hardware sponsors (WCH CH32H417 boards, Banana Pi BPI-M2 Zero, Kensington) reward a physical/compute angle if the team can source boards. Counter-move: pick 1-2 sponsor tools that genuinely fit the idea and *say so* in the Devpost write-up — sponsor judges notice their own product being used well.

**W6 — Privacy-first design as a stated differentiator.**
Fact-sheet §3.4: 61% of Wellesley students oppose camera installation (Wellesley News, Dec 9 2026 — headline-level) — safety tools that respect privacy (no cameras, no location surveillance by default, anonymous channels) differentiate against B2B players like Noonlight (§4.7). This is a cheap wedge: state the privacy posture explicitly in the write-up and demo (e.g. on-device processing, opt-in data, anonymized tips). Judges reward a *stated, reasoned* design choice — it reads as technical maturity.

**Division-choice wedge (see §6):** competing where the operator's professional engineering capacity is an advantage rather than a constraint.

---

## 6. Division recommendation

**Recommendation: compete in the College+ division.**

Reasoning, grounded in the fetched facts:

1. **Eligibility fit.** The task brief specifies "a solo-operator build with professional engineering capacity" — the College+ division (undergrad/master's/PhD, brief.json §divisions) is the natural home for professional-grade engineering. The Middle & High School division (ages 13-18) would under-sell the build and force artificial simplification.
2. **Judge-pool alignment.** The verified winner DNA (fact-sheet §2) comes overwhelmingly from collegiate hackathons (Cal Hacks, TreeHacks, HackMIT, SBHacks) judged on creativity/complexity/impact — the same rubric shape. A College+ entry is judged against peers who expect exactly the evidence package this operator can produce: public repo with commit history, deployed demo, architecture narration, AI disclosure.
3. **The GradBuddy track has a High-School sub-prize ($100 Best High School, brief.json §sponsors) — but the Best Overall $200 award is division-agnostic**, so College+ competes for the full $300 track plus the $200 division cash ($100/$60/$40).
4. **Workshop bonus is division-neutral** (+3/workshop, max 7 = +21) — the College+ operator still files all 7 forms.
5. **Contingency:** if the operator is actually 13-18 years old, the Middle & High division is equally winnable with the same idea set (rubric is identical across divisions, brief.json §judging) — the ideas below are division-agnostic; only the framing changes ("we built this for students like us" vs "we built this with professional tooling"). The compliance trap (state division at video start) applies either way.

---

## 7. What this means for Phase 3 (ideation constraints)

- Every idea must name: persona (one line), friction (one sentence), demo moment (one 30-second sequence), AI-vs-deterministic split, and the LLM-firewall fallback.
- Score honestly against the rubric decode in §1: a generic chatbot wrapper scores 50-64 even if polished; an idea with a named gap + fresh capability combo + community impact scores 78+.
- Coverage must span the theme's full width: education, accessibility, safety, community, environmental, emergency, transportation, mental health, robotics, AI tools, CV, science, resource discovery, admin, games, productivity (brief.json §rules: "app, website, game, tool, experiment, or another tech project").
- Build path for every idea: Python/TypeScript/Node/Rust + SQLite/Postgres + local vLLM (Qwen4-35B-A3B-Abliterated at https://fih.luranix.win/v1, OpenAI-compatible) + no-key free APIs (Open-Meteo, Overpass/OSM, College Scorecard, Wikipedia, GDELT) — no paid-API dependencies (fact-sheet §5-6).
- 30-day feasibility is a hard filter: proof-of-concept scope, reuse-first, front-loaded (fact-sheet §2 pattern 3, §3 timeline risk).
