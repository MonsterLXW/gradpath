# GradPath — Judge Simulation (Mission §8)

Five separate judges, the official 100-point rubric (5 × 20), scored extremely critically.
Points are earned against VERIFIED evidence only — never because a feature exists.
Date: 2026-12-21. Evidence base: qa/report.md, qa/security.md, qa/integration.json,
submission/compliance-checklist.md, git history (21+ commits, all inside the build window).

---

## Judge 1 — Creativity: 16/20

**For:** The Quiet Ledger identity is genuinely distinct — ledger-paper surfaces, ruled
writing lines, small-caps labels, the dashed budget-threshold line, system-honesty stamps
(live/cached/fallback) as visual language. It would not read as template SaaS. The product
framing is an *optimization engine* ("interests in, financed plans out"), not a chatbot
wrapper, and the framing ties verbatim to the sponsor's own workshop title.
**Against:** "AI college explorer" is a familiar category. A judge who has seen five of
these docks originality regardless of execution; the differentiation lives in the
orchestration + identity, not the category itself.
**Verdict: 16.** Identity + orchestration earn the points; category familiarity caps them.
Fixable? Only by changing the product — not a build weakness.

## Judge 2 — Functionality: 18/20

**For:** All 12 endpoints live-verified (18/18 integration gate). Browser demo arc driven
at 375/768/1280 with zero console errors. Success criteria (a)–(d) e2e-proven. Fallback
paths (LLM-down, API-gated, no-key) proven, not claimed. Uniform error envelopes.
**Against:** No user accounts / ownership model (single-user demo by design — accepted
limitation, documented); no rate limiting on LLM endpoints; the video itself is not yet
recorded (operator action).
**Verdict: 18.** Works unassisted; deductions are demo-scope limitations a real customer
would notice, all documented in qa/security.md future-work.

## Judge 3 — Technical Implementation: 18/20

**For:** A real structured-output LLM contract (json_mode + schema validators + one repair
retry + deterministic fallback), not a prompt wrapper. Cache-first data layer with
live/cached/seeded provenance. Deterministic planner engine with a 4-tier earnings
provenance chain. 290 backend + 111 frontend tests including an LLM-down e2e journey.
Security-audited: 0 Critical/High, npm audit 0 vulns, pip-audit clean. Zero-dep frontend
reliability choices (no router/chart/state libraries).
**Against:** SQLite single-file (fine for demo, not scale); no CI pipeline in the repo
(commit history is judged, but there are no automated checks on push); floating dependency
specs (SEC-5, accepted).
**Verdict: 18.** Substantive and defensible; CI + lockfiles are the honest gaps.

## Judge 4 — Impact and Theme Fit: 17/20

**For:** Real, cited problems: 99% of students report financial stress (Forbes, May 2026),
3-in-5 lack enough food or stable housing (Hope Center). Serves BOTH theme halves — the
student's financial decision AND the community/institutional layer (GradBuddy free for
nonprofits/schools). Sponsor-track alignment ($300 GradBuddy track).
**Against:** Impact is decision-support, not a measured outcome — no user pilot data
exists (honest: none yet, and none is claimed).
**Verdict: 17.** Strong theme fit + cited evidence; the cap is the absence of pilot/impact
measurement, recorded as future work.

## Judge 5 — Presentation: 17/20

**For:** Demo script (8 beats / 3:00, division statement College+ FIRST — compliance trap
handled), 10-slide browser-verified deck, 12-question judge Q&A prep, technical
explanation. The arc is retellable: "one sentence of input becomes a costed,
earnings-verified, shareable education plan on screen." README speaks in the product's
voice.
**Against:** The video is not yet recorded and the repo not yet pushed — presentation
deliverables are PREPARED but not DELIVERED (operator actions #1–#3).
**Verdict: 17.** Everything is ready to present; the delivery itself is the remaining work.

---

## Total: 86/100 — strong, with honest caps

**Weakest category:** Creativity (category familiarity) — mitigated by the identity +
optimization framing; not further fixable without changing the product.
**Only category where points are lost to incomplete work:** Presentation — the NEEDS-HUMAN
table (repo push, video recording, Devpost submission) closes it.

**Fix-what-can-be-fixed check:** every remaining weakness is either an operator action
(video/repo/Devpost/workshop forms) or documented future work (CI, lockfiles, pilot impact
measurement). Nothing fixable in the build remains outstanding.

**Tie-breaker posture** (Impact → Functionality → Technical): GradPath leads on Impact
(17–18 range) and Functionality (18) — the rubric's own tie-break order favors it.