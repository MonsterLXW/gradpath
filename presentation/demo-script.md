# GradPath — Demo Video Script (2–3 minutes · College+ division)

**Compliance header (brief.json §rules):** the division statement ("College+") MUST be the first
spoken words — omission = prize-ineligible (compliance trap T6, deployment/checklist.md §2).
Total runtime 2:00–3:00. Judges must be able to open the video (upload public/unlisted, not a local file).
**The scenario is repeatable:** the same marine-biology take every time (see "Repeatability" below).

**Alignment:** stack startup, seeding, health checks, and the LLM-down rehearsal live in
`app/backend/scripts/run_demo.md` (§a–§c) — this file covers the video beats and the recording plan only,
and points at the runbook rather than duplicating it.

---

## Official video requirements → where each is satisfied

| Requirement (mission §9 + brief.json) | Beat |
|---|---|
| State division (College+) IMMEDIATELY at the start | Beat 1 — first spoken line |
| Explain the problem | Beat 2 |
| Identify intended users | Beat 2 (Persona A student / Persona B router) |
| Demonstrate the product working | Beats 3–7 (live, real data) |
| Highlight the most impressive technical feature | Beat 8 (structured-output LLM contract + LLM-firewall) |
| Explain the technical implementation | Beat 8 |
| Explain why it matters | Beats 2 + 6, and the close |
| Real, repeatable scenario | Same marine-biology arc every take (Repeatability section) |

---

## Beat-by-beat script (8 beats · 3:00 total)

### Beat 1 — 0:00–0:15 · Division + hook
- **Screen:** `http://localhost:8302` `#/` intake — ledger masthead ("GradPath · EDUCATION DECISION LEDGER") + ruled writing line, cursor blinking.
- **Action:** open the app; hold on the blank writing line for one beat.
- **Say:** "This is our **College+** division entry for Cosmo Hacks 2026. GradPath turns 'I like marine biology' into a financed, earnings-verified education plan — interests in, financed plans out."

### Beat 2 — 0:15–0:32 · Problem + intended users
- **Screen:** same; caption overlay (not a slideshow): "99% of students report financial stress · 58% link it to mental health — Forbes, 2026" / "3 in 5 lack enough to eat or stable housing — Hope Center, Temple University".
- **Action:** slow pan across the intake screen while the captions read.
- **Say:** "99% of students report financial stress — and 58% link it to their mental health. Three in five don't have enough to eat or a stable place to live. Paying for college is a basic-needs decision. GradPath is built for the student making that decision — and for the counselor, parent, or school partner who reviews it with them."

### Beat 3 — 0:32–0:57 · Live intake (the AI moment)
- **Screen:** `#/` intake, SAY IT (chat) path.
- **Action:** type the demo sentence **"I like marine biology, budget $20k/year"**; submit; parsed ledger entries appear ("STEM · Marine Biology", budget "$20,000/yr"); point at the `AI · LIVE` / `llm_used` stamp. Then flick to the FILL IT (form) tab to show the zero-AI path.
- **Say:** "One sentence. The local Qwen model parses it into structured interests and a budget — you can see the AI-used stamp. And the same result is reachable with zero AI through the form path: SAY IT or FILL IT — both work."

### Beat 4 — 0:57–1:27 · Majors with real Scorecard bars
- **Screen:** `#/explore` — the ledger of majors.
- **Action:** let the rows render; point at the three data bars per row (cost / earnings / graduation), the dashed budget threshold line across the cost bar, and the `✓ Fits budget` marker.
- **Say:** "Candidate majors with real College Scorecard data — cost, six-year earnings, graduation rate per college — actual numbers, not decoration. The dashed line is the student's budget drawn across the cost bars, so 'does this fit?' is visible inside the data itself."

### Beat 5 — 1:27–2:02 · One click → financed plan card
- **Screen:** `#/plan` after selecting **University of Florida + Marine Biology**, budget set to **$10,000/year** (form-path constraint — filming note below).
- **Action:** click the college; the printed-sheet plan card renders; point at the line items, the accounting double rule under the totals, the provenance/source stamp, and the co-branded GradBuddy link + Copy.
- **Say:** "One click generates a financed plan card: four-year gross $114,704, grant aid minus $61,544, four-year net $53,160 — at a ten-thousand-dollar budget, loans needed $13,160, payback 0.90x — plus a co-branded GradBuddy link. Every number is deterministic; the AI only writes the prose around them. And the provenance stamp is honest — live, cached, or deterministic — you can see which path ran."
- **Filming note (run_demo.md §b beat 4):** the $20k chat sentence makes the loan line $0 (budget covers net cost). To show the full financed story on camera, use **$10k/year** in the form path so the $13,160 loan line and 0.90x payback appear.

### Beat 6 — 2:02–2:32 · Save + compare two plans
- **Screen:** `#/saved` shelf → compare tray → `#/compare`.
- **Action:** save **"State University"** (UF) and **"Community College + transfer"** (Community College of Denver); select both in the tray; open compare; click the explain button. Point at the deltas band and the explain sentences with their stamp.
- **Say:** "Save two paths — State University versus Community College plus transfer — and compare: cheapest four-year total, best projected earnings, debt spread — all computed deterministically. The explain sentences are written by the model, grounded in the payload's numbers, or by templates if the AI is down. This is the optimizer: the deltas ARE the product."

### Beat 7 — 2:32–2:42 · Share link (Journey B)
- **Screen:** `#/share/{slug}` — read-only partner view.
- **Action:** copy the share link; open it; show the read-only strip + co-brand mark.
- **Say:** "Share the co-branded link — a counselor or parent opens a read-only view of the same financed plan and tradeoffs, and can adjust the constraints to re-generate."

### Beat 8 — 2:42–3:00 · How it was built + close
- **Screen:** architecture diagram (render `plan/architecture.mmd` — intake → local vLLM structured output → Scorecard cache → GradBuddy plan math → comparison, with the fallback lane) or a quick pan of the app; end on the closing title card.
- **Action:** show the diagram; cut to the end card with the closing statement + "Division · College+" stamp.
- **Say:** "Under the hood: a self-hosted vLLM running Qwen4-35B — no paid AI APIs — behind a structured-output contract with schema validators and a deterministic fallback. That's the LLM firewall: even if the model goes down, the full loop completes. Scorecard data is cache-first; GradBuddy plans fall back to a cached sample. **GradPath turns the scariest decision — paying for college — into an optimization problem you can see, compare, and share. Interests in, financed plans out.**"

**Runtime control:** the beats total 3:00. To land at ~2:30, trim Beat 4 and Beat 6 narration (keep every required element); do NOT trim the Beat 1 division statement or the closing line.

---

## Features to demonstrate (checklist — all verified in qa/report.md §2)

- [ ] Dual-path intake: SAY IT (chat, local Qwen, `llm_used` stamp) vs FILL IT (form, zero AI)
- [ ] Structured parse → ledger entries (interests + budget + preferences echoed as ruled rows)
- [ ] Majors: real Scorecard-style cost / earnings / graduation bars + dashed budget threshold line + `✓ Fits budget`
- [ ] Plan card: line items (gross / grant aid / loans) + four-year net + projected earnings + payback ratio + accounting double rule
- [ ] Provenance honesty: source stamp (GradBuddy · Live / Cached / Deterministic) + narrative stamp (AI · Live vs Template)
- [ ] Co-branded GradBuddy link + Copy button
- [ ] Save shelf: labels, mono 4-yr/debt/payback columns, compare tray states ("1 of 3 selected" → "Ready — two plans make a decision row")
- [ ] Compare: computed deltas (cost gap, earnings gap, debt spread) + explain sentences with AI/template stamp
- [ ] Share: read-only co-branded view; designed 404 for a bad slug
- [ ] (If narrating the fallback) LLM-down stamps: `Template · Fallback`, `Zero-AI · deterministic`

---

## Shot-by-shot recording plan

| Beat | Screen / route | Action | Say (abridged) | Moment to capture (screenshot evidence) |
|---|---|---|---|---|
| 1 | `#/` intake | open app, hold on writing line | division + one-liner | intake screen (cf. `qa/screenshots/intake-1280.png`) |
| 2 | `#/` + captions | pan, captions overlay | problem stats + users | — (overlay graphics, not app shots) |
| 3 | `#/` SAY IT | type sentence, submit, flick to FILL IT | AI moment + dual path | typed-sentence intake + parsed entries (cf. `intake-*.png`) |
| 4 | `#/explore` | let rows render, point at bars + budget line | real data, optimization mark | majors data-bars view (cf. `majors-data-bars-1280.png`) |
| 5 | `#/plan` (UF @ $10k) | click college, point at totals + link | financed plan + honesty stamps | plan card (cf. `plan-card-1280.png`) |
| 6 | `#/saved` → `#/compare` | save 2 plans, tray, compare, explain | deltas are the product | compare view (cf. `compare-1280.png`) |
| 7 | `#/share/{slug}` | copy link, open read-only view | Journey B | shared-plan view (capture fresh) |
| 8 | architecture diagram / app pan | diagram + end card | firewall + close | rendered `plan/architecture.mmd` |

---

## Recording checklist

**Stack (per run_demo.md §a — do not re-derive):**
- [ ] Seed: `cd app/backend && python -I seed.py` (idempotent; expected: colleges 33 / majors 44 / major_outcomes 1452)
- [ ] Backend `:8301` up (`python -m uvicorn main:app --host 127.0.0.1 --port 8301`); `curl http://127.0.0.1:8301/health` → `llm_reachable: true` before filming
- [ ] Frontend `:8302` up (`npm run dev`, or `npm run build && npm run preview -- --port 8302`)
- [ ] Optional live-LLM smoke: `python -I scripts/smoke_llm.py` (prints the validated intake JSON; exits non-zero if the LLM path fails)

**Capture settings:**
- [ ] Screen capture 1920×1080 (or 1280×720), browser zoom 100%, light OS theme or neutral — the app is warm-paper; hide bookmarks bar / notifications / unrelated tabs
- [ ] Mic checked (levels, no clipping); record voice-over live or separately in a quiet room; keep the division statement as the FIRST spoken line — do not let the edit drop it
- [ ] Total runtime 2:00–3:00; upload where judges can open it (public/unlisted link), not a local file

**Fallback-path rehearsal (run_demo.md §c — do this before filming):**
- [ ] Set `VLLM_BASE_URL=http://127.0.0.1:9/v1` in `app/backend/.env`, restart the backend, run the whole arc once (keyword intake + `$20k` regex → template narrative → template explain → share still works; `/health` reports `llm_reachable: false` but the app stays green)
- [ ] Restore the real `VLLM_BASE_URL` and re-verify `/health` → `true`
- [ ] Rehearse twice per the roadmap: once with the LLM up, once with it down — so the firewall proof is narratable live

**Verification commands before recording (run_demo.md §Verification):**
- [ ] `cd app/backend && python -I -m pytest tests/test_e2e.py -q` → `10 passed`
- [ ] `python -I -m pytest tests/ -q` → full suite green (290 passed after the security fixes; qa/security.md §3)

---

## Repeatability (the video must be re-filmable, same scenario every take)

The scenario is fixed and repeatable: **"I like marine biology, budget $20k/year"** (SAY IT) →
UF + Marine Biology at **$10,000/year** (plan shot) → save **"State University"** + **"Community College + transfer"** →
compare → share. Same clicks, same numbers, every take. To reset between takes: delete
`app/backend/data/gradpath.db*` then re-run `python -I seed.py` (run_demo.md teardown). If a take drifts
(wrong college, wrong budget, stale saved plans), re-seed and re-record rather than editing around it —
the Devpost evidence (screenshots, video, write-up) must all show the same scenario.

## Pre-recorded fallback plan (for recording-day risk and live judging)

- **Tunnel/LLM flaky at recording time:** the deterministic path is proven (e2e step 9) — record with the
  fallback stamps visible (`Template · Fallback`, `Zero-AI · deterministic`). It is honest, complete, and
  shows the firewall working; no need to force a live AI take.
- **GradBuddy API gated/down:** the cached sample plan re-renders for the chosen college with the co-branded
  link intact (`source: gradbuddy_cached`; e2e steps 4 + 4b). The co-brand moment survives the outage.
- **AI moment needs a hero shot:** pre-record the intake AI moment separately and cut it in — keep the
  scenario identical (same sentence, same stamps) so the cut is invisible.
- **Live-judging backup:** run_demo.md §c gives the on-stage kill switch (`VLLM_BASE_URL=http://127.0.0.1:9/v1`)
  — narrate the firewall live if the tunnel drops on stage.