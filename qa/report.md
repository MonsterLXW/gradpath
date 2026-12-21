# GradPath — Phase 9 QA Report (gate document)

**Date:** 2026-12-21 · **Agent:** hf-qa · **Stack live throughout:** backend uvicorn `http://127.0.0.1:8301`, frontend vite preview `http://127.0.0.1:8302` (serving `dist`, `/api` proxied). Neither server was stopped.

**GATE STATUS: ALL PASS-OR-FIXED.** 1 bug found and fixed (missing favicon → 404); everything else passed on first verification.

---

## 1. Full suites — PASS

| Suite | Command | Result |
|---|---|---|
| Backend | `cd app/backend && python -I -m pytest tests/ -q` | **288 passed in 83.96s (0:01:23)** — exact expected count. Raw tail: `........................................................................ [100%]` / `288 passed in 83.96s` |
| Frontend tests | `cd app/frontend && npm test` | **Test Files 9 passed (9) / Tests 111 passed (111)** — exact expected count (vitest v5.1.2, 6.55s) |
| Frontend build | `npm run build` (`tsc -b && vite build`) | **Green** — `✓ 45 modules transformed`, `dist/index.html 1.30 kB`, `dist/assets/index-nFez5Apq.css 69.08 kB`, `dist/assets/index-CQ4JihhC.js 288.83 kB`, `✓ built in 1.51s` (re-run after the favicon fix: green again) |

Note: the first background pytest capture wrote an empty temp file (harness quirk); the suite was re-run in the foreground to produce the real evidence above.

---

## 2. Browser pass (playwright MCP, real UI) — PASS

Demo arc driven as a judge would, at all three breakpoints, every view rendered with REAL seeded data (no placeholder/lorem anywhere observed).

**Arc evidence (desktop 1280 pass):**
1. `#/intake` — masthead (wordmark + "EDUCATION DECISION LEDGER" + live status stamp `AI · LIVE` / `Qwen4-35B-A3B-Abliterated`), editorial nav `01–05`, ruled ledger writing line with ghost prompt. Typed `I like marine biology, budget $20k/year` on the SAY IT path and submitted.
2. `#/explore` — 6 majors (CIP4108/1108/1401/2703/3031/4601) with real Scorecard figures: cost bars (`$11,480`, `$5,480`, `$2,740`…), earnings bars (`$58,900`…`$78,400`), graduation bars (24%–81%), dashed budget threshold line across cost bars (`✓ Fits budget` + aria-labels like "Cost: $11,480 per year, fits a $20,000 budget"). Intake state persisted across hash navigation.
3. `#/plan` — printed-sheet plan card: `GradBuddy · Cached` source stamp, line items (Tuition & fees (4 yr) `$99,744` / Average grant aid (4 yr) `-$53,824` / Loans needed `$0`), Four-year total `$45,920`, verdict (`$58,900` earnings, `$0` debt, `0.78x` payback), `AI · Live` narrative stamp with grounded prose + risks, co-branded GradBuddy link + Copy link, provenance checklist, shelf-label input (30 of 80 counter) + Save. **Math independently verified:** 24,936×4=99,744; (24,936−11,480)×4=53,824; 99,744−53,824=45,920; 45,920/58,900=0.78 ✓.
4. Saved plan 1 (`Arizona State University Tempe`), then generated + saved plan 2 (`CC Denver + Transfer`, Community College of Denver: 18,432−7,472=10,960 ✓, 0.22x ✓).
5. `#/saved` — ruled shelf rows with ledger-mark compare checkboxes, mono 4-yr/debt/payback columns, Open/Rename/Delete. Tray states verified live: "Compare · 1 of 3 selected / One more — a comparison needs at least two plans" with disabled CTA, then "2 of 3 selected / Ready — two plans make a decision row" with enabled CTA.
6. `#/compare` — semantic `<table>` with caption + rowheaders; deltas verified: cost gap `+$34,960` (45,920−10,960 ✓), earnings gap `+$8,200` (58,900−50,700 ✓), `Best cost` / `Best earnings` stamps, debt spread row, deterministic summary line. Opt-in explain clicked: 4 Qwen sentences, all numbers grounded (76.1% = 34,960/45,920 ✓), `AI · Live` stamp; button toggled to "Hide the tradeoffs" (aria-expanded).
7. `#/share/NQSM0jt8` — read-only partner view: "Shared plan · Read-only" strip, "Co-branded · GradBuddy", full plan document, `Adjust` affordance ("this shared document stays read-only until you act"). Loading state seen first ("Ledger · Fetching / Opening the shared plan…").
8. `#/share/BADSLUG99` — designed 404: `alert` role, "Share not found", worded explanation, "Start a new plan" action. Not a browser default.

**Tablet 768 pass:** fresh document (`?tablet=1`), same arc re-driven (typed sentence → submit → select Florida State University → save → shelf tray → compare FSU vs CC Denver: 41,880−10,960=$30,920 ✓). **Zero console errors/warnings.**

**Mobile 375 pass:** fresh document (`?mobile=1/2`), same arc re-driven (select Cal State Long Beach → save → compare CSULB vs CC Denver: 21,920−10,960=$10,960 ✓). **Zero console errors/warnings.** Mobile rows re-compose per brief (name on top, meta line, `✓ FITS BUDGET` stamp, three mini-bars with small-caps labels + right-aligned mono numerals, budget dashed line persists) — reviewed personally in viewport screenshots, not collapsed.

**Console errors across session:** only (a) `favicon.ico` 404 on the pre-fix document (fixed, see §5) and (b) the intentional `/api/share/BADSLUG99` 404 probe, which the UI handles with the designed error state. No JS errors on any view.

**Screenshots captured** (all in `qa/screenshots/`, verified on disk via `ls`):
- `intake-1280.png`, `intake-768.png`, `intake-375.png`
- `majors-data-bars-1280.png`, `majors-data-bars-768.png`, `majors-data-bars-375.png`
- `plan-card-1280.png`, `plan-card-768.png`, `plan-card-375.png`
- `compare-1280.png`, `compare-768.png`, `compare-375.png`
- review aids: `review-explore-375-viewport.png`, `review-majors-375-viewport.png`, `review-majors-375-rows.png`

---

## 3. Slop scan (manifesto gate) — PASS

No `qualitygate.py` exists anywhere under `C:\HackathonFactory` (searched root, `tests/`, `skills/`, `templates/`; only `tests/verify.ps1`, an env/tooling smoke script). Manual scan performed instead:

| Banned pattern | Verdict | Evidence |
|---|---|---|
| 1. Purple/blue gradient headlines | PASS | Palette is paper/pine/ochre/rust. Only gradient in the codebase: `IntakeView.css:136` `repeating-linear-gradient` = functional ledger ruling (transparent → `var(--color-rule)`), baseline-locked to the writing line |
| 2. Neon glows | PASS | Elevation limited to `--shadow-sheet` / `--shadow-tray` (paper-on-desk, ≤10% ink alpha); no `box-shadow` glows outside tokens |
| 3. Site-wide glassmorphism | PASS | Zero `backdrop-blur`/`backdrop-filter`/`blur()` in src+css |
| 4. Floating particles/blobs | PASS | None; all 10 `@keyframes` are state-driven (loading sweeps, entry reveals, bar-grow) |
| 5. Rounded cards everywhere | PASS | Ruled rows/bands/sheets; every `border-radius` consumes `--radius-sharp/sm/md` (0/2/4px) |
| 6. Sidebar + card-grid dashboard | PASS | Ledger-row and true-table compositions per view |
| 7. Gradient hero + slogan | PASS | Opens as the ledger's first blank writing line |
| 8. Generic vector imagery | PASS | Typography + rules + mono data only (favicon is a geometric ledger mark, on-palette) |
| 9. Decorative animation | PASS | All animations token-driven (`--motion-*`, `--duration-*`, `--ease-*`) with `animation: none` under `prefers-reduced-motion` |
| 10. Inter-only typography | PASS | Newsreader (speaks) / Public Sans (operates) / IBM Plex Mono (counts) with fixed roles; 11 bundled woff2 + 3 OFL license files in `public/fonts/`; 4 preloads in `index.html`; no Inter reference |

**Single source of design values:** `src/identity/tokens.css` is the only file with hex colors (verified by grep over all `*.css`: zero hex outside tokens.css; `*.tsx`/`index.html`: zero hex). Component CSS consumes `var(--…)` exclusively (108–197 var() references per component file; `index.css` 165). Inline styles carry only data-driven percentages (bar width / threshold position), no design constants.

**AA contrast spot-check (independent WCAG 2.x relative-luminance computation from tokens.css hex):** ink-on-paper 13.41:1, ink-soft-on-paper 5.82:1, accent-on-paper 7.11:1, paper-on-accent 7.11:1, attention-on-paper 5.53:1, alert-on-paper 6.78:1, ink-on-tint-pine 12.22:1, attention-on-tint-ochre 4.97:1, alert-on-tint-rust 5.90:1, ink-faint-on-paper 5.20:1 — all ≥4.5:1 (normal text) and reproduce the design-brief §4 table exactly; graphics pairs (bar fills, budget line, control borders) clear 3:1.

---

## 4. Edge cases — PASS

- **Empty states:** code paths verified (`SavedPlansView.tsx:327` ruled blank shelf + ghost guidance + start affordance; `MajorsView.tsx:464` blank ruled shelf + widen lever) and covered by component tests (`SavedPlansView.test.tsx:353`, `MajorsView.test.tsx:332`, `CompareView.test.tsx:434`). Live probe: `/api/majors?interest=underwater basket weaving` and `?budget_per_year=1000` both degrade gracefully (44 majors, `budget_fit` as a signal not an exclusion filter) — no hard-fail path.
- **Error states:** live bad-slug check rendered the designed `alert` state; `api.ts` normalizes the backend envelope (`{error:{code,message}}`) plus network-level failure into typed `ApiError`; component tests cover error+Retry on every view (IntakeView.test.tsx:200, MajorsView.test.tsx:315, PlanCard.test.tsx:266, SavedPlansView.test.tsx:332, CompareView.test.tsx:389/411, ShareView.test.tsx:209). Loading states seen live on share (`Ledger · Fetching`).
- **LLM-down / provenance honesty:** `/health` live returns `llm_reachable: true` with `AI · LIVE` masthead stamp; fallback stamps exist and are tested (`Template · Fallback` — CompareView.test.tsx:292/306/323, `Zero-AI · deterministic` — :232); plan source stamps render honestly (`GradBuddy · Cached`, `SCORECARD · CACHED`); backend e2e suite includes the monkeypatched `llm.chat`-raising LLM-down loop (288 passed).
- **Responsive re-composition:** verified at 375/768/1280 via the screenshots above; mobile reviewed personally (composed ledger rows, stacked constraints band, full-width ≥44px primary actions), tablet two-column intent, desktop 12-col asymmetry — metaphor survives (ruled bands, small-caps markers, mono right-aligned numerals at every width).

---

## 5. Bugs found and fixed

**BUG-1 (fixed): missing favicon → `GET /favicon.ico` 404 console error on every fresh load.**
- Found during the desktop browser pass (only console error on first load; `public/` had no icon asset).
- Fix (smallest correct point): added `app/frontend/public/favicon.svg` (Quiet Ledger mark: warm-paper ground `#F7F4EC`, pine header rule `#0F5D4B`, ink ledger rules + accounting double rule — all palette hex from tokens) and `<link rel="icon" type="image/svg+xml" href="/favicon.svg" />` in `app/frontend/index.html`.
- Re-verified: `npm run build` green after the change; `curl /favicon.svg` → 200; fresh documents (`?tablet=1`, `?mobile=1/2`) load with **0 console errors/warnings**.

No other defects found. Two cosmetic observations (not defects, no fix applied):
- The deterministic compare summary reads "Debt load spans $0 from lightest to heaviest…" when both plans carry $0 debt — accurate and honest, slightly awkward phrasing; the LLM explain path words the same fact more gracefully.
- `budget_per_year` on `/api/majors` is a fit *signal* (`budget_fit` flag + threshold line), not an exclusion filter — matches architecture §4.3 ranking intent; recorded so nobody "fixes" it into a hard filter.

---

## 6. Gate summary

| Gate item | Status |
|---|---|
| Backend suite 288 | PASS |
| Frontend suite 111 + build | PASS |
| Browser demo arc end-to-end, real data, all states | PASS |
| 12 breakpoint screenshots (4 views × 375/768/1280) in `qa/screenshots/` | PASS |
| Slop scan (banned patterns, tokens single-source, AA math) | PASS |
| Edge cases (empty/error/LLM-down/responsive) | PASS |
| Bugs | 1 found, 1 fixed, re-verified |

**Phase 9 gate: ALL PASS-OR-FIXED. No remaining known issues beyond the two cosmetic observations above.**