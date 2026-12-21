# GradPath — Deliverable Compliance Checklist (Phase 12)

**Date:** 2026-12-21 · **Scope:** every official requirement in `research/brief.json` (required_deliverables + rules), verified against the repo on disk.
**Hard lock:** January 18, 2027, 4:00 PM CST — registration, Devpost submission, and workshop forms due; final versions locked for judging.
**Status key:** `DONE` = prepared/verified by this phase (nothing published) · `NEEDS-HUMAN` = operator action required (external: accounts, recording, submission clicks).

---

## 1. Official requirements — verification table

| # | Requirement (brief.json source) | Where it is satisfied | Status |
|---|---|---|---|
| 1 | Built during the official build period (Dec 19, 2026 10:00 AM CST – Jan 18, 2027 4:00 PM CST); team's own work; no prebuilt finished projects (§tech_constraints, §rules) | `git log`: all 21 commits dated **2026-12-21**, task-by-task story (design → scaffold → t01–t17 → integration → QA → security → deployment → pitch). Verified by re-reading the log this phase. | **DONE** (verified) |
| 2 | Theme fit: Tech for Student & Community Life (§rules) | README.md "Why it exists" + devpost-draft §3 Problem/Solution: serves the individual student (plan, compare, share) AND the community/institution layer (counselor read-only share view; GradBuddy free for nonprofits/schools). | **DONE** (prepared) |
| 3 | One **public GitHub repo** with commit history reviewed for prize eligibility (§required_deliverables) | Repo NOT yet created (publishing is the operator's decision). Hygiene pre-verified: root `.gitignore` + `app/backend/.gitignore` exclude `.env`, `.env.*`, `*.db*`, `node_modules/`, `dist/`, `__pycache__/`; secrets scan clean per `qa/security.md` §2 (history + working tree + built bundle, 0 hits). Commit history already tells the build story (row 1). | **NEEDS-HUMAN** — operator creates + pushes |
| 4 | **2–3 min demo video**; judges must be able to open it; **state division at the start** (omission = prize-ineligible) (§required_deliverables) | Script + shot plan fully prepared: `presentation/demo-script.md` (8 beats, 3:00, division statement "College+" as the FIRST spoken line — compliance trap T6 flagged; recording checklist; LLM-down rehearsal per `app/backend/scripts/run_demo.md` §c). Operator must record and upload (public/unlisted link, not a local file). | **NEEDS-HUMAN** — record + upload |
| 5 | **Devpost submission** with project description (§required_deliverables) | Complete paste-ready text: `submission/devpost-draft.md` (title, tagline, full description: problem/solution/technical implementation/challenges/accomplishments/what's next; link fields marked PLACEHOLDER). | **NEEDS-HUMAN** — account + submit by Jan 18 4:00 PM CST |
| 6 | **AI-use explanation** in the submission (§required_deliverables, §rules) | Drafted twice: `submission/devpost-draft.md` §3 "AI usage" (self-hosted vLLM Qwen4-35B-A3B-Abliterated; structured-output contract; deterministic fallback; no third-party egress; AI-assisted development disclosed) and README.md "AI usage". | **DONE** (prepared) |
| 7 | **Workshop attendance forms** (+ recording takeaways if not live) by Jan 18 4:00 PM CST — 3 bonus points per team per workshop (§required_deliverables, §judging) | Two relevant workshops confirmed in brief.json §workshops: **Dec 20, 12:30 PM CST GradBuddy** ("Packing Your Knapsack for College: Big Life Decisions as Optimization Problems" — GradPath's framing is verbatim-tied to it) and **Jan 18, 10:30 AM CST Thunderstrike** mechanical design. Forms + any takeaways must be filed by the lock. | **NEEDS-HUMAN** — attend/file forms |
| 8 | Division stated: **College+** (§divisions; video rule) | Stated in README header, devpost-draft header + §2 context, demo-script Beat 1. Operator must also say it on camera (row 4). | **DONE** (prepared) |
| 9 | Team rules: 1–4 members, all same division, one final submission (§team_rules) | Operator fills Devpost team fields; all members must be College+ division. | **NEEDS-HUMAN** — confirm team on form |
| 10 | Respectful, non-harmful content; permission for third-party content (§rules) | Verified: data sources are public/free (College Scorecard API, GradBuddy sponsor track); fonts bundled under SIL OFL with license files in `app/frontend/public/fonts/` (per `qa/report.md` §3); seed fixtures curated; no scraped or licensed-risk assets. | **DONE** (verified) |
| 11 | Repo-face README with detailed description, install, architecture, stack, features, screenshots, testing, credits, license, AI disclosure (mission §10; idea.md §8e "README with architecture diagram") | **README.md created this phase** at project root: all required sections; `plan/architecture.mmd` embedded inline as mermaid + prose chain (intake → local vLLM structured output → Scorecard cache → GradBuddy plan math → comparison); 4 screenshots embedded via relative paths (`qa/screenshots/*.png`). | **DONE** (prepared) |
| 12 | License file at repo root | **LICENSE created this phase**: MIT, "Copyright (c) 2026 GradPath Contributors". Operator should replace the placeholder holder with the real name/team before/after push (cosmetic; MIT does not require it, but it is the team's credit). | **DONE** (prepared) |
| 13 | Evidence screenshots (idea.md §8 Devpost evidence) | `qa/screenshots/`: 15 files on disk (intake / majors-data-bars / plan-card / compare × 375/768/1280 + 3 review aids), captured in the Phase 9 browser pass (`qa/report.md` §2). Re-capture fresh during video recording if preferred (run_demo.md §e). | **DONE** (verified) |
| 14 | Demo link in README (clearly marked placeholder) | README.md header: `PLACEHOLDER — replace with the video link once recorded`. | **DONE** (prepared) |

**Tally: 9 of 14 official requirements DONE (prepared/verified) · 5 NEEDS-HUMAN** (rows 3, 4, 5, 7, 9 — all external operator actions: repo, video, Devpost, workshop forms, team fields).

Optional supporting items (not blockers, all operator-side):

| Item | Why optional | Where documented |
|---|---|---|
| Register free `SCORECARD_API_KEY` (collegescorecard.ed.gov) | Cache-first: seeded SQLite serves every demo claim with zero HTTP | `deployment/README.md` §b env matrix |
| Register `GRADBUDDY_API_KEY` (uat.gradbuddy.io/developers) | Cached sample plan proven by e2e suite; co-branded link still renders | same; Dec 20 workshop = sanctioned contact |
| Place real `VLLM_API_KEY` in `app/backend/.env` on the demo machine | Loop works without it (firewall); key needed only for the AI moment | `deployment/README.md` §b; `.env` gitignored, never commit |
| Redeem n8n Cloud Pro perk by Jan 24, 2027 | Post-submission stretch perk | brief.json §sponsors; deployment/checklist.md §5 |

---

## 2. Verified this phase (evidence re-read, not assumed)

- **Commit window:** `git log` re-read — 21 commits, all 2026-12-21, inside the build period; history reads as the build story judges will review (design identity → scaffold → t01–t17 per-task → integration gate → QA + 15 screenshots → security fixes → deployment prep → pitch package).
- **Gitignore hygiene:** root `.gitignore` re-read — covers `node_modules/`, `.venv/`, `dist/`, `build/`, `*.db*`, `app/backend/data/*` (keeps `.gitkeep`), `.env`/`.env.*`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, OS/editor files, `*.tsbuildinfo`. Secrets scan already performed in Phase 9 (`qa/security.md` §2: code, configs, `dist/` bundle, and full `git log --all -p` history — only `.env.example` placeholders).
- **Test evidence:** backend **290 passed** (incl. 10 hermetic e2e journeys, LLM-down full loop), frontend **111 passed** (9 files), integration gate **18/18** (`qa/integration.json` summary), production build green (45 modules / 288.83 kB JS) — quoted from `qa/report.md` §1 + `qa/security.md` §3.
- **Deliverable files written this phase:** `README.md` (root), `LICENSE` (root, MIT), `submission/devpost-draft.md`, `submission/compliance-checklist.md` (this file). No files outside the project root + `submission/` were modified; no git commits; `state.json` untouched; running servers not stopped.

---

## 3. NEEDS-HUMAN — operator action table

| # | Action | Deadline / trap | Prepared material |
|---|---|---|---|
| 1 | **Create the public GitHub repo + push** (e.g. `gradpath`) | Before Devpost submission; commit history is judged — push as-is, do not squash | Hygiene verified (§2 above); README + LICENSE already at root |
| 2 | **Record the 2–3 min demo video + upload** (public/unlisted link) | **Trap:** "College+" division statement must be the FIRST spoken words — omission = prize-ineligible (Beat 1 of the script); judges must be able to open the link; rehearse LLM-down once (`VLLM_BASE_URL=http://127.0.0.1:9/v1`) | `presentation/demo-script.md` (beats, shot plan, recording checklist, repeatability); `app/backend/scripts/run_demo.md` (stack startup, fallback rehearsal, teardown) |
| 3 | **Submit on Devpost**: title, tagline, description, repo link, video link, team members | **Jan 18, 2027 4:00 PM CST** — no changes after the lock | `submission/devpost-draft.md` — everything paste-ready; replace the two PLACEHOLDER link blocks first |
| 4 | **File workshop attendance forms** (+ recording takeaways if not attended live): Dec 20 GradBuddy workshop; Jan 18 Thunderstrike mechanical-design workshop (10:30 AM CST, file same morning) | **Jan 18, 2027 4:00 PM CST** — 3 bonus points per workshop (max 21) | brief.json §workshops + §judging.workshop_bonus; GradPath framing is verbatim-tied to the GradBuddy workshop title |
| 5 | **Set the LICENSE copyright holder** to the real name/team (placeholder: "GradPath Contributors") | Before or shortly after push (cosmetic) | `LICENSE` at root |
| 6 | **Confirm team composition** on the Devpost form: 1–4 members, ALL in the College+ division, one submission per participant | At submission | brief.json §team_rules |
| 7 | **Optional:** register free Scorecard API key + GradBuddy API access (live data paths; demo works without them) | Before demo day if desired (probe `{VLLM_BASE_URL}/models` too — the tunnel IP changed once already) | `deployment/README.md` §b env matrix; `deployment/checklist.md` §5 |
| 8 | **Place `VLLM_API_KEY`** in `app/backend/.env` on the demo/recording machine (gitignored) — **never commit it**; required on EVERY route incl. `/v1/models` | Before recording the AI moment | `app/backend/.env.example` template; run_demo.md §a.0 |
| 9 | **Replace the README demo-link placeholder** with the uploaded video URL after recording | After action 2 | README.md header line marked PLACEHOLDER |

**Verdict: 9/14 official requirements DONE (prepared/verified); 5 NEEDS-HUMAN (rows 3, 4, 5, 7, 9 of §1) — plus 4 optional supporting items, all operator-side.** Nothing was published by this phase; publishing is the operator's decision.