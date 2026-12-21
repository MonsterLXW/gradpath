# Cosmo Hacks 2026 — Ideation (Phase 3)

Generated 2026-12-21 by hf-strategy. Machine-readable source: `research/ideas.json` (18 ideas, validated: totals = sum of sub-scores, sorted by total desc). Evidence base: `research/fact-sheet.md` (cited by section), `research/brief.json`, `research/opportunity.md` (Phase 2 rubric decode).

Scoring rubric (each 0-20, total 0-100): **originality, real_world_impact, technical_potential, demonstration_potential, feasibility_execution.** Scores are earned against the fact-sheet evidence and the opportunity.md rubric decode — not inflated. Spread: top 78-80, mid 66-74, weak 61-66.

---

## The table (sorted by total)

| # | ID | Name | Area | Orig | Impact | Tech | Demo | Feas | Total |
|---|----|------|------|------|--------|------|------|------|-------|
| 1 | I17 | GradPath | ai-tools | 16 | 18 | 15 | 15 | 16 | **80** |
| 2 | I01 | LeftFirst | environmental | 14 | 19 | 13 | 16 | 16 | **78** |
| 3 | I02 | Syllabus-to-Semester | productivity | 16 | 15 | 16 | 16 | 15 | **78** |
| 4 | I12 | TalkBoard | accessibility | 15 | 18 | 15 | 16 | 14 | **78** |
| 5 | I14 | LectureLens | cv | 14 | 15 | 15 | 16 | 14 | **74** |
| 6 | I03 | Campus Commons | resource-discovery | 13 | 18 | 12 | 13 | 17 | **73** |
| 7 | I16 | CampusSensory | accessibility | 15 | 16 | 13 | 14 | 14 | **72** |
| 8 | I05 | PulseBoard | mental-health | 13 | 16 | 13 | 13 | 16 | **71** |
| 9 | I09 | FixIt Campus | environmental | 14 | 14 | 13 | 15 | 15 | **71** |
| 10 | I15 | ClassroomClimate | robotics | 14 | 14 | 15 | 15 | 13 | **71** |
| 11 | I06 | CommuteLoop | transportation | 14 | 15 | 14 | 14 | 13 | **70** |
| 12 | I11 | Semester Quest | games | 15 | 14 | 13 | 15 | 12 | **69** |
| 13 | I07 | TokenSwap | education | 13 | 15 | 12 | 13 | 15 | **68** |
| 14 | I13 | CampusGrant | admin | 13 | 14 | 13 | 13 | 15 | **68** |
| 15 | I18 | FieldNote | science | 13 | 14 | 13 | 14 | 14 | **68** |
| 16 | I04 | SafeTrek | safety | 11 | 14 | 12 | 13 | 16 | **66** |
| 17 | I10 | ReadyCampus | emergency | 11 | 13 | 12 | 12 | 14 | **62** |
| 18 | I08 | ClubFeed | community | 11 | 13 | 12 | 12 | 13 | **61** |

All 16 rubric-area values are covered: education, accessibility, safety, community, environmental, emergency, transportation, mental-health, robotics, ai-tools, cv, science, resource-discovery, admin, games, productivity.

---

## Per-idea rationale

### I17 — GradPath (80) — TOP PICK
AI-guided education-decision explorer: interests -> majors -> College Scorecard cost/earnings data -> GradBuddy Plan API financed plan. Scores high because it occupies the dedicated $300 GradBuddy track (fewer competitors, sanctioned API explicitly considered in judging, brief.json) on top of the strongest cited money-stress evidence (99% financial stress, Forbes May 2026, fact-sheet 3.1). Originality 16 (not 18+) because GradBuddy's own products do parts of it — the defense is the orchestration layer, and the rejection_risk field says so. Impact 18, feasibility 16 (both APIs free/verified, fact-sheet 5). Demo 15 is the honest weak axis: the flow is clear but not visually dramatic.

### I01 — LeftFirst (78)
Campus surplus-food rescue marketplace with photo-to-listing AI. The only idea with impact 19: it attacks the single strongest cited statistic in the whole evidence base (3-in-5 students lack enough to eat, Hope Center, fact-sheet 3.1) AND the waste problem simultaneously, with a named incumbent gap (Too Good To Go is store-centric, fact-sheet 4.3). Demo 16 because photo -> structured listing -> claim is a retellable 30-second moment. Originality held at 14 because food-rescue apps exist; the campus-native twist (meal-plan price ceilings, dining-hall filters, staff photo-first listing) is the improvement, exactly what the Creativity rubric credits.

### I02 — Syllabus-to-Semester (78)
Multimodal syllabus extraction -> deadline-aware, commute-aware semester calendar. Technical 16 + demo 16 are the highest pair in the set: vision-first ingestion (drop 5 PDFs -> full calendar renders) is the freshest interaction pattern here, and the deterministic calendar engine with editable-every-field is a clean LLM-firewall story. Impact 15 (not higher) because "planners" is the most crowded category in student tech — the vision ingestion + commute-awareness is what lifts it above Motion/Todoist (named gap, fact-sheet 4.2).

### I12 — TalkBoard (78)
AI-assisted AAC symbol-board builder for students with speech disabilities. Impact 18 + demo 16: accessibility is a proven winner category in this judge pool (Shepherd and BlinkAI both took grand-prize-tier awards at TreeHacks, fact-sheet 2), and "one sentence of input becomes a usable communication board" is emotional and retellable. Originality 15 because AAC tools exist (Proloquo2Go, TouchChat) — the AI-assisted situation-tailored customization at zero cost is the improvement. Feasibility 14 is the honest dock: symbol-library quality and accessibility auditing are real work, though all checklist-able.

### I14 — LectureLens (74)
Whiteboard photo -> flashcards, summary, and gap list. A solid mid-top: strong demo (16, capture-to-deck in one motion) and real technical pipeline (15, multimodal extraction), but originality 14 because flashcard apps are familiar — the novelty is the capture-to-deck loop (Naptha pattern, fact-sheet 2.5), not the cards. Impact 15: universal student pain but one user behavior (note-taking) rather than a basic-needs category.

### I03 — Campus Commons (73)
Stigma-free basic-needs resource discovery with NL/RAG search. Impact 18 (Hope Center 3-in-5, fact-sheet 3.1) and feasibility 17 (the easiest build in the set — content + search + RAG) pull it up; originality 13 and tech 12 hold it back because directories exist and RAG-over-corpus is a standard pattern. It wins on rubric shape (impact is tie-breaker #1) rather than novelty — a safe, strong choice if the team wants minimum build risk.

### I16 — CampusSensory (72)
Sensory-friendly campus navigation with personal sensory profiles. Originality 15 + impact 16: sensory-aware routing is a genuinely fresh navigation dimension (fact-sheet 3.5 says student-facing accessibility tooling is thin; hidden-disabilities surveys active, The Tab Nov 2026). Tech 13 and demo 14 are honest: the map/routing engine is standard graph search, and the demo (describe profile -> route changes) is clear but less dramatic than I12's or I01's moments.

### I05 — PulseBoard (71)
Anonymous wellbeing pulses -> counselor trend dashboards with opt-in crisis escalation. Impact 16 (ACHA 47.5% traumatic stress + treatment gap, fact-sheet 3.2; Lean On Me precedent, fact-sheet 2.4) and feasibility 16 (small surface, privacy-by-design is architectural not extra build). Originality 13: check-in tools exist (CampusEvolve, LiveWire) — the anonymous-by-default + aggregate-only + guardrail-screened free-text (Qwen3Guard pattern, fact-sheet 5) is the package improvement. Demo 13 is the dock: trend dashboards are less visually arresting than photo or map moments.

### I09 — FixIt Campus (71)
Repair-and-reuse hub with AI-guided diagnosis. Balanced scores across the board (14/14/13/15/15): the conversational diagnosis + repair-café coordination + reuse-listing economy is a coherent circular-economy product, demo 15 because "my lamp flickers -> diagnosis -> fix -> listing" is an engaging flow. Not higher because repair/marketplace patterns are familiar (originality 14) and the impact case, while real (financial stress + waste), is second-order compared to food/housing (impact 14).

### I15 — ClassroomClimate (71)
Sensor-feed environment bot with plain-English AI recommendations and closed-loop actions, simulator-first. Technical 15 + demo 15: the sense -> decide -> act loop (CO2 spike -> recommendation -> relay mock fires) is the most "systems" demo in the set, and simulator-first de-risks hardware entirely (Banana Pi boards optional, brief.json). Impact 14 and feasibility 13 are honest: environment dashboards exist (Facilities IoT), and physical-hardware calibration is a real risk if boards are sourced — the simulator default is the mitigation.

### I06 — CommuteLoop (70)
Schedule-aware commuter planning (class timetables -> week-long door-to-door plans with safe-night-route flags). Strong problem evidence (85-86% of MTU Cork students miss lectures due to commuting, fact-sheet 3.3) and a genuinely underserved persona (fact-sheet 4.5: Citymapper ignores campus-internal logistics). Held to 70 by feasibility 13: GTFS specifics are UNVERIFIED (fact-sheet 7) and campus shuttle data may not exist — the synthetic-feed fallback is mandatory, not optional. That data risk is the rejection_risk and the reason it sits mid-pack despite good impact.

### I11 — Semester Quest (69)
Defold-built semester-optimization game (money/time/energy tradeoffs with debrief). Originality 15 + demo 15: a playable game in the video is inherently demo-able, and the Defold track (EUR 245, up to 10 winners, brief.json) means far fewer competitors. Feasibility 12 is the deliberate dock: games are the hardest form factor to finish in 30 days, and the scope must stay to one tight week-loop + debrief (proof-of-concept pattern, fact-sheet 2). The AI advisor is cuttable without hurting the core.

### I07 — TokenSwap (68)
Campus micro-opportunity board (tutoring, event help, errands) with token/time-bank economy and schedule-aware matching. Targets the explicit Handshake gap (fact-sheet 4.4: micro-opportunities uncovered) and the volunteering-rate decline (fact-sheet 3.6). Solid but not exceptional: marketplace patterns are familiar (originality 13, tech 12), impact 15 is real but indirect, and the demo (post -> matches -> claim) is functional rather than striking.

### I13 — CampusGrant (68)
Funding discovery + AI-assisted application drafting for student organizations. Hits the admin/community-infrastructure angle (Idealist is nonprofit-centric, fact-sheet 4.6) with a clean RAG + draft pipeline. Scores are uniformly mid (13/14/13/13/15): the concept is useful and buildable (feasibility 15) but "AI drafts your application" is becoming common (originality 13) and the impact case (org funding) is narrower than basic-needs or accessibility categories.

### I18 — FieldNote (68)
Photo-first citizen science: snap an observation -> structured record -> weekly campus nature report. Covers the science-experimentation angle with a clean multimodal loop (photo -> species/category suggestion -> confirm -> report). Uniformly solid mid scores (13/14/13/14/14): observation-logging is a known pattern (iNaturalist, eBird — originality 13), but the campus/community-native structuring (class campaigns, exportable reports) and the manual-confirm honesty design keep it credible. Impact 14: real but diffuse compared to food/housing/safety categories.

### I04 — SafeTrek (66)
Privacy-first walk-home safety (timed check-ins, safe-route mapping, anonymous AI-triaged tips). Impact 14 + feasibility 16 are good (campus safety affects enrollment, fact-sheet 3.4; 61% camera-opposition stat drives the privacy-first design, Wellesley News Dec 2026), but originality 11 is the honest dock: safety apps are the most common hackathon category (Noonlight, rPath exist, fact-sheet 4.7). The privacy-first posture + AI tip triage is the differentiation, but the category crowding caps it mid-pack.

### I10 — ReadyCampus (62)
Offline-first emergency preparedness: venue + hazard inputs -> generated plan card + notification tree + drill schedule. A credible product (feasibility 14, offline-first PWA is a real architecture choice) but weak on the axes that decide close races: originality 11 (emergency-prep is commodity — Ready.gov, alert systems), impact 13 (diffuse, one-time-use), demo 12 (plan cards are less visually arresting than photo/map/voice moments). It would score better if the drill-scheduler loop were the centerpiece rather than a feature.

### I08 — ClubFeed (61)
AI-aggregated campus events feed (Discord/Instagram/email/Canvas -> one schedule-aware stream). The weakest score in the set and honestly so: aggregation is the most familiar hackathon pattern (originality 11), the problem is real but soft (social disengagement, The Atlantic Aug 2026 — impact 13), and the demo (paste sources -> feed renders) is the least dramatic. It survives only because the commute-aware filtering + low-commitment hangout formation are genuine improvements over generic event boards — but a team should only pick it if they can sharpen the persona (e.g. commuter-student-first) beyond what is scored here.

---

## Shortlist rationale (top3_shortlist: I17, I01, I12)

The shortlist is the three ideas with the strongest combination of **rubric alignment, demo moment, and buildability** — the axes that decide remote judging (brief.json: judging is remote, Devpost + video + repo only).

- **I17 GradPath (80)** — the only idea with a *dedicated prize track* behind it ($300 GradBuddy, brief.json), the strongest cited money-stress evidence (99%, fact-sheet 3.1), and verified free APIs (College Scorecard + GradBuddy Plan API, fact-sheet 5). It also captures two strategic wedges from opportunity.md at once: W1 (track alignment) and W5 (sponsor-tool leverage). Risk to manage in Phase 4: prove the orchestration layer is more than GradBuddy's own calculators.
- **I01 LeftFirst (78)** — the highest impact score in the set (19/20) on the single strongest statistic in the evidence base (3-in-5, Hope Center, fact-sheet 3.1), attacking food insecurity AND waste simultaneously, with a photo-to-listing demo moment (16/20) and the easiest AI-failure fallback (manual listing form). Impact is tie-breaker #1 (brief.json), so this idea wins ties by construction.
- **I12 TalkBoard (78)** — accessibility is the proven winner category in this exact judge pool (Shepherd smart cane, BlinkAI blink-Morse — fact-sheet 2), impact 18 + demo 16 (one sentence -> usable communication board, emotional and retellable), and the AI layer (situation-tailored board generation) is a clean LLM-firewall story with template fallback. It differentiates on inclusion where incumbents (Proloquo2Go, TouchChat) are expensive and rigid.

**Near-shortlist (strong fourth):** I02 Syllabus-to-Semester (78) — tied on score with I01/I12 but dropped from the shortlist because the "planner" category is the most crowded in student tech and its impact (15) is the lowest of the four top scorers; it wins on engineering showcase (tech 16, demo 16) rather than rubric-decisive impact. If the team prefers an engineering-breadth build over an impact-breadth build, swap I12 -> I02.

**Phase 4 note:** the evaluator should adversarially re-score these three against the rejection_risk fields — each shortlisted idea's strongest counter-argument is already written into ideas.json (GradBuddy's own products; Too Good To Go; Proloquo2Go/TouchChat), so the re-score should test whether the counters hold, not re-derive them.
