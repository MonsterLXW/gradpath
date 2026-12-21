# GradPath — Design Brief (Phase 6, design-brief mode)

**Identity:** Quiet Ledger
**One-line concept:** Every screen in GradPath behaves like a beautifully set financial document — warm paper, hairline rules, small-caps labels, every number in monospace — so that money decisions read as *ordered, calm, and optimizable* instead of scary.
**Contract source:** plan/idea.md (GradPath, College+ division). **Technical constraints:** plan/architecture.md §1–2, §11 (zero-dep: pure TS + CSS, hand-rolled data bars, hash routing, six views). **Law:** C:\HackathonFactory\DESIGN_MANIFESTO.md.

---

## 1. Concept

GradPath's emotional core is financial anxiety (99% of students report money stress — idea.md §1). The identity answer to anxiety is **order**: the app looks like the calmest, most competently set document in the room. We call the direction **Quiet Ledger** — the visual language of ledger paper, annual reports, and accounting practice, translated for students.

Three commitments drive everything:

1. **Calm through structure.** Ruled bands, hairline rules, generous paper margins. Nothing glows, nothing floats, nothing is rounded into softness. Precision *is* the reassurance.
2. **Numbers are the hero.** The product's whole promise is "costed, earnings-verified." Every numeral in the app — prices, deltas, dates, codes, ratios — is set in monospace with tabular figures. The ledger voice is literal: the data *looks like* data, aligned and comparable at a glance.
3. **Honesty is visual.** GradPath's architecture degrades gracefully (LLM-down fallbacks, cached GradBuddy plans). Those system truths are surfaced as designed **stamps** — small small-caps marks ("QWEN · LIVE", "CACHED PLAN", "DETERMINISTIC") — so the fallback story (a judging criterion) is part of the identity, not an afterthought.

The palette is warm paper + deep pine ink + one burnt-ochre signal. No blue, no purple, no gradients-as-decoration, no glass.

---

## 2. Reference tradition

**Fusion:** Swiss International Typographic Style × financial/print tradition (annual reports, bank statements, actuarial documents).

**Borrowed (from the traditions):**
- Müller-Brockmann grid discipline: 12 columns, hairline rules, objective asymmetric layout.
- Accounting conventions: single rule above a subtotal, **double rule below the total**; right-aligned mono numerals; small-caps row labels.
- Ledger-paper structure: ruled horizontal bands as the default container — *rows, not cards*.
- Editorial section numbering ("01 — INTAKE") as a quiet navigational device.

**Invented (the hand):**
- **Warm paper ground** (#F7F4EC) instead of the clinical white/blue of banking UIs — calm comes from warmth, not sterility.
- **The all-numbers-mono rule** — a system-wide typographic law no template applies by default.
- **The budget threshold line**: a dashed ink line drawn *across* cost bars at the student's budget, making "does this fit?" visible inside the data itself — the product's optimization framing rendered as a mark.
- **Ledger-line intake surface**: the writing field is ruled like ledger paper, baseline-aligned to the type scale — the sentence literally becomes the first entry in the ledger.
- **Stamps as design language**: source/fallback/AI status rendered as letterpress-style small-caps stamps (ink outline, tinted ground), turning system honesty into identity.
- Pine + ochre chromatic decision (deep spruce green for brand/positive/fit; burnt ochre for warmth/attention) — the "money without the fintech blue" move.

---

## 3. Typography

### Pairing and roles

| Role | Family | Used for | Notes |
|---|---|---|---|
| **Display / voice** | **Newsreader** (serif) | View titles, wordmark, section statements, plan *narrative* prose (italic) | Editorial authority with on-screen warmth; the "human voice" layer. Weights 400/500/600 + 400 italic. |
| **Body / interface** | **Public Sans** (sans) | All UI text: labels, buttons, form fields, body copy, table cells | Civic, legible, non-Inter. Weights 400/500/600/700. |
| **Data / ledger** | **IBM Plex Mono** | **Every number**: prices, deltas, ratios, dates, codes (CIP), budget figures, stamps' metadata | Engineered-trust feel; `font-variant-numeric: tabular-nums` everywhere it appears. Weights 400/500/600. |

The split is a rule, not a suggestion: **Newsreader speaks, Public Sans operates, Plex Mono counts.** If a component contains a number, that number is mono. This is the single most recognizable identity move and the easiest for Phase 7 to enforce.

### Scale (deliberate jumps, ~1.4× between steps)

| Token | Size | Leading | Role |
|---|---|---|---|
| `--text-display` | clamp(32px, 4.5vw, 44px) | 1.1 | View titles (one per view) |
| `--text-title` | clamp(26px, 3vw, 30px) | 1.2 | Section/band titles |
| `--text-heading` | 21px | 1.35 | Row/entry titles, card headers |
| `--text-body-lg` | 19px | 1.6 | Intake writing line, lead prose |
| `--text-body` | 17px | 1.6 | Default UI/body (above 16px default = calm reading size) |
| `--text-small` | 14px | 1.5 | Secondary UI, helper text |
| `--text-label` | 12px | 1.3 | Small-caps labels, +0.08em tracking — the "ledger stamp" voice |
| `--text-data-xl` | 30px | 1.15 | Plan totals (4-yr cost, earnings) |
| `--text-data-lg` | 21px | 1.2 | Row totals, compare headline deltas |
| `--text-data` | 15px | 1.4 | Bar labels, table numerals |
| `--text-data-sm` | 13px | 1.4 | Meta: dates, codes, source stamps |

### Measure (chosen, not inherited)

- Body prose capped at **62ch** (`--measure-body`).
- Narrative/italic serif prose capped at **58ch** (`--measure-narrative`).
- Data tables/rows: fluid within the grid; numerals right-aligned in a fixed mono column so scanning stays vertical.

### Loading strategy (demo reliability)

**Bundled woff2, committed to repo — no CDN at demo time.** Phase 7 downloads Google Fonts woff2 (latin subset) into `app/frontend/public/fonts/` and `tokens.css` `@font-face` rules reference them with `font-display: swap`. Exact files (11 faces):

- `newsreader-400.woff2`, `newsreader-500.woff2`, `newsreader-600.woff2`, `newsreader-400i.woff2`
- `public-sans-400.woff2`, `public-sans-500.woff2`, `public-sans-600.woff2`, `public-sans-700.woff2`
- `plex-mono-400.woff2`, `plex-mono-500.woff2`, `plex-mono-600.woff2`

License files committed alongside (all three families are SIL OFL 1.1): `public/fonts/LICENSE-Newsreader.txt`, `LICENSE-PublicSans.txt`, `LICENSE-IBMPlexMono.txt`. Phase 7 adds `<link rel="preload">` for the four most-used faces in `index.html`. Fallback stacks are baked into the font tokens so the app is styled correctly even before fonts land (Georgia / system sans / ui-monospace).

---

## 4. Palette

Few colors, decisive. Three chromatic families + warm neutrals. **Signature accent: deep pine `#0F5D4B`** — it carries the brand (primary buttons, links, positive deltas, budget-fit) and reads "money/growth/calm" without fintech blue. Burnt ochre `#8F5420` is the warm signal (attention, co-brand/share marks, saved-plan marks); rust `#8E3B2F` is reserved for error/alert/negative.

| Token | Hex | Role |
|---|---|---|
| `--color-paper` | `#F7F4EC` | App ground — warm bone |
| `--color-paper-raised` | `#FDFBF5` | Sheets, plan card, input fields |
| `--color-paper-sunk` | `#EFEBE0` | Wells, hover surfaces, bar tracks' neighbors |
| `--color-ink` | `#1D2B25` | Primary text, headings, wordmark |
| `--color-ink-soft` | `#55625B` | Secondary text, cost bars |
| `--color-ink-faint` | `#5E6963` | Placeholder/ghost/disabled text |
| `--color-accent` | `#0F5D4B` | **Signature**: brand, primary action, links, positive delta, earnings bars, fit stamps |
| `--color-accent-hover` | `#0B4A3B` | Pressed-state hover on accent fills |
| `--color-accent-press` | `#093E31` | Active/pressed on accent fills |
| `--color-attention` | `#8F5420` | Warm signal: budget/attention marks, graduation bars, co-brand & share stamps |
| `--color-alert` | `#8E3B2F` | Error, destructive, negative delta |
| `--color-tint-pine` | `#E3ECE6` | Positive/fit badge grounds |
| `--color-tint-ochre` | `#F1E7D9` | Warm/attention badge grounds |
| `--color-tint-rust` | `#F0E2DC` | Error badge grounds |
| `--color-rule` | `#DED8CA` | Decorative hairlines (band separators) |
| `--color-rule-strong` | `#C6BFAD` | Emphasized rules (section ends) |
| `--color-line-strong` | `#87806F` | Control borders (input/button outlines) |
| `--color-bar-track` | `#E7E2D5` | Data-bar track (container only) |

### AA contrast math (verified, WCAG 2.x relative-luminance formula)

Normal text requires ≥ 4.5:1; large text (≥24px or ≥18.66px bold) and meaningful graphics require ≥ 3:1.

| Pair | Ratio | Verdict |
|---|---|---|
| ink `#1D2B25` on paper `#F7F4EC` | **13.41:1** | AA ✓ (AAA) |
| ink on paper-raised `#FDFBF5` | **14.25:1** | AA ✓ |
| ink-soft `#55625B` on paper | **5.82:1** | AA ✓ |
| ink-soft on paper-raised | **6.18:1** | AA ✓ |
| ink-soft on paper-sunk `#EFEBE0` | **5.37:1** | AA ✓ |
| ink-faint `#5E6963` on paper | **5.20:1** | AA ✓ (placeholder text) |
| ink-faint on paper-raised | **5.52:1** | AA ✓ |
| ink-faint on paper-sunk | **4.79:1** | AA ✓ |
| accent `#0F5D4B` on paper (links, text) | **7.11:1** | AA ✓ |
| paper on accent (primary button fill) | **7.11:1** | AA ✓ |
| paper on accent-hover `#0B4A3B` | **9.29:1** | AA ✓ |
| paper on accent-press `#093E31` | **10.95:1** | AA ✓ |
| attention `#8F5420` on paper | **5.53:1** | AA ✓ |
| attention on paper-raised | **5.87:1** | AA ✓ |
| attention on tint-ochre `#F1E7D9` | **4.97:1** | AA ✓ |
| attention on paper-sunk | **5.10:1** | AA ✓ |
| alert `#8E3B2F` on paper | **6.78:1** | AA ✓ |
| alert on paper-raised | **7.20:1** | AA ✓ |
| alert on tint-rust `#F0E2DC` | **5.90:1** | AA ✓ |
| paper on alert (danger button) | **6.78:1** | AA ✓ |
| accent on tint-pine `#E3ECE6` | **6.48:1** | AA ✓ |
| ink on tint-pine | **12.22:1** | AA ✓ |
| ink on tint-ochre | **12.06:1** | AA ✓ |
| ink on tint-rust | **11.67:1** | AA ✓ |
| rust on tint-ochre | **6.10:1** | AA ✓ |
| accent on tint-ochre | **6.39:1** | AA ✓ |
| Graphics: cost bar (ink-soft) vs paper | **5.82:1** | ≥3:1 ✓ |
| Graphics: earnings bar (accent) vs paper | **7.11:1** | ≥3:1 ✓ |
| Graphics: grad bar (attention) vs paper | **5.53:1** | ≥3:1 ✓ |
| Graphics: budget line (ink, dashed) vs track `#E7E2D5` | **13.41:1** vs paper; line is ink on any bar | ≥3:1 ✓ |
| Control border `#87806F` vs paper | **3.57:1** | ≥3:1 ✓ (WCAG 1.4.11) |
| Disabled button: ink-faint on `#E7E2D5` fill | **4.42:1** | Disabled controls are exempt from 1.4.3; ≥3:1 held |

Decorative hairlines (`--color-rule`, `--color-rule-strong`) carry no information — they are composition, not state — so 3:1 is not required; every *meaningful* mark (bars, budget line, borders, stamps) clears 3:1 against its ground.

**Rule for Phase 7:** no hex value outside `tokens.css`. Semantic usage: pine = brand/positive/fit, ochre = warmth/attention/share, rust = error/negative, ink family = text. Color never alone conveys meaning (words or marks accompany every state — see §8).

---

## 5. Grid, composition, and the opening moment

### Signature grid

- **12-column grid**, 24px gutter, page margin `clamp(16px, 4vw, 48px)`; max content width 1200px.
- **Spacing scale** (4px base): 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64 / 96 (`--space-1` … `--space-9`). Vertical rhythm in multiples of 8.
- **Ruled bands** are the composition unit: every view is a stack of horizontal bands separated by 1px `--color-rule` hairlines. Sections open with a marker row: mono section number + small-caps label ("01 — INTAKE", "02 — THE LEDGER OF MAJORS") — editorial numbering, borrowed from print.
- **Asymmetry rules:** intake splits 8/4 (writing surface / constraints column); majors rows use a fixed 4/3/3/2 column logic (name / cost / earnings / grad); compare is a true table with a sticky label column. Nothing is centered-by-default; left alignment dominates, numerals right-align.
- **Radii:** the document is square. `--radius-sharp: 0` (sheets, bands, stamps), `--radius-sm: 2px` (inputs, tags), `--radius-md: 4px` (buttons). No pills, no 8px-everything.

### The characteristic opening moment

**GradPath opens as the first page of a ledger — not as a hero.** The first screen is:

1. A thin **ruled masthead**: wordmark "GradPath" in Newsreader 600, beneath it the small-caps descriptor "EDUCATION DECISION LEDGER", and at right a live **status stamp** (AI source + reachability, from `/health`) — the product's honesty rendered as letterpress.
2. Then **one full-width ruled writing line** — the ledger-line textarea, baseline rules at 32px, ghost prompt in `--color-ink-faint`: *"I like marine biology and I can spend about $20k a year."* A single sentence is the entire ask. No slogan banner, no gradient, no imagery, no CTA maze.
3. Below the line, the path toggle ("SAY IT" / "FILL IT") and the constraints column (budget in mono, preferences as stamp-toggles).

The demo moment *is* the opening moment: the visitor types one sentence and the ledger starts writing entries. A template would open with a headline and a screenshot; this opens with the artifact's own first blank line, waiting.

---

## 6. Per-view direction (six views)

### 6.1 IntakeView — "the first line" (`#/`)
- **Layout:** asymmetric 8/4 split on desktop (writing surface left, constraints column right, separated by a vertical hairline); stacked on tablet/mobile with the constraints column becoming a ruled band beneath.
- **Dual path:** segmented control styled as ledger tabs — "SAY IT" (chat) / "FILL IT" (form). Active tab: tint-pine ground + ink text + 2px accent underline rule. Form path: budget input prefixed `$` in mono; preferences as square stamp-toggles (2px radius, ink outline, tint-pine when selected, small-caps labels).
- **Density:** low — this is the calm screen. One writing line, ≤6 preference stamps, one budget field.
- **Result echo:** parsed intake renders as **ledger entries**: each interest a ruled row with a mono category code ("STEM · Marine Biology"), budget as a mono figure. Entries appear with the motion rule (§7), sequentially (stagger), explaining "we heard you."
- **States:** empty = ghost prompt in the ruled line; loading = indeterminate ruled-line sweep under the writing line ("READING YOUR SENTENCE…" small-caps + mono); error = rust hairline above the field + rust text message; form validation inline (rust border + message, never color-only).

### 6.2 MajorsView — "the ledger of majors" (`#/explore`)
- **Layout:** full-width ruled rows, *not* a card grid. Each row: major name (Newsreader 500, `--text-heading`), mono CIP code + small-caps category, then three data columns.
- **Data-bar treatment (the signature viz):** three hand-rolled CSS bars per row — **Cost/yr** (ink-soft fill), **Earnings 6-yr** (accent fill), **Graduation %** (attention fill). Bars are 8px tall, flat, `--radius-sharp`, on `--color-bar-track`. **The budget threshold line**: a dashed 1px ink line drawn across the cost bar at the student's budget position — "fits budget" is visible inside the data. Real numbers right-aligned in mono beside each bar (never inside it). Every bar carries `role="img"` + `aria-label` with the real figures (architecture §11).
- **Row states:** default = paper with hairline below; hover = paper-sunk ground + rule-strong; selected/focus = 2px accent left edge rule. Click selects a college → plan. Filter/sort controls are small-caps ledger controls in a ruled band above the rows.
- **Density:** medium-high (8–12 rows visible) — this is the working screen; the ledger metaphor keeps it scannable.
- **Mobile composition:** rows re-stack — name on top, three mini-bars with mono labels beneath; the budget line persists. Not a collapse; a re-composition of the same row logic.

### 6.3 PlanCard — "the artifact" (`#/plan`)
- **Treatment:** a printed sheet, not a floating card. `--color-paper-raised` ground, 1px `--color-rule` border, `--radius-sharp`, subtle `--shadow-sheet` (the only elevation in the app, and it reads as paper-on-desk). Top masthead row: college name (Newsreader 600) + major, and the **source stamp** ("GRADBUDDY · LIVE" / "· CACHED" / "· DETERMINISTIC") as a small-caps ink-outline stamp — the fallback story visible.
- **Line items as ledger rows:** label left (Public Sans), amount right (Plex Mono, tabular). Costs in ink; grant aid in accent with a minus sign; loans in attention. **Accounting double rule** below the totals row (single hairline above subtotal block, double rule beneath the grand total) — the oldest money-document cue, and a dead giveaway of intent.
- **Headline figures:** `--text-data-xl` mono for 4-year total cost and projected earnings; payback ratio as a mono stat with small-caps label.
- **Narrative:** the LLM/template prose is the only Newsreader *italic* prose in the app (`--measure-narrative`, 58ch) — the "voice" layer, visually distinct from UI.
- **Share/save affordances:** co-branded GradBuddy link rendered as a ruled **stamp row**: mono link token + ochre "SHARE" stamp + Copy button (accent outline). Save = solid accent button. Both always visible, never icon-only.
- **States:** loading = sheet skeleton of ruled bands (hairline placeholders, no spinner soup); narrative arriving late = its band shows a ruled-line sweep while numbers already stand (numbers never wait for the LLM — architecture §5.2).

### 6.4 ShareView — "the document at a glance" (`#/share/:slug`)
- **Layout:** the PlanCard sheet centered in a single column at document measure (max ~72ch), generous paper margins, read-only chrome: no save/edit controls. Top strip: small-caps "SHARED PLAN — READ-ONLY" + the co-brand line (ochre stamp).
- **Journey B affordance:** "ADJUST" button (ink outline) opens the form path to re-generate — read-only until acted, then it becomes a normal editor. Tradeoff explanations (plain-language sentences) get the Newsreader italic treatment, grounded in mono numbers.
- **Error (bad slug):** designed ledger 404 — rust hairline band, "PLAN NOT FOUND" small-caps + Newsreader title, one accent-outline action ("START A NEW PLAN"). Never a browser default.

### 6.5 SavedPlansView — "the shelf" (`#/saved`)
- **Layout:** a shelf of ruled ledger rows, not cards. Each row: inline-editable label (Newsreader 500; pencil affordance appears on hover/focus; edit-in-place with mono-char counter ≤80), college + major (Public Sans small), 4-yr total right-aligned mono, saved date mono-sm, and actions: OPEN (accent outline), DELETE (rust outline), and a **select-for-compare checkbox** styled as a ledger mark (2px square, ink outline, accent fill + paper check when selected).
- **Compare tray:** selecting 2–3 plans raises a fixed bottom tray (ruled top edge, `--shadow-tray`): "COMPARE 2 OF 3 SELECTED" small-caps + accent "COMPARE" button + clear. The tray is the bridge to CompareView.
- **Empty state:** ruled blank shelf with ghost line "No plans saved yet — generate one from Intake" + accent-outline action.
- **Density:** medium; rows keep the mono right-column discipline so totals scan vertically.

### 6.6 CompareView — "the decision surface" (`#/compare`)
- **Layout:** a true semantic `<table>` — 2–3 plan columns against fixed rows: 4-yr total cost, projected earnings 6-yr, debt load, payback ratio. Sticky label column on horizontal scroll (mobile/tablet). This is the densest, most "optimizer" screen — the deltas ARE the product.
- **Delta treatment:** computed deltas get the display voice — `--text-data-lg` mono signed figures ("+$4,200" / "−$1,850") with small-caps row labels; positive/best = accent, negative/attention = rust, neutral = ink-soft. Direction is worded or marked (+/− signs + a tiny ruled triangle), never color-only. "Best cost" / "best earnings" cells carry a tint-pine ground + small-caps stamp.
- **Verdict band:** below the table, the explain sentences (LLM or template, architecture §4.12) in Newsreader italic at `--measure-narrative` — the plain-language close, with a source stamp ("QWEN · LIVE" or "TEMPLATE · OFFLINE").
- **States:** <2 plans selected → designed prompt band ("Select at least two plans" + accent action back to Saved); loading = ruled-cell sweep; error = rust band with retry.

---

## 7. Motion (meaningful only)

| Token | Value | Used for |
|---|---|---|
| `--motion-fast` | 120ms `--ease-standard` | Hover ticks, toggles, tab switches |
| `--motion-base` | 240ms `--ease-standard` | View transitions, entry reveals, tray raise |
| `--motion-slow` | 400ms `--ease-emphasis` | Bar fills, sheet entrance |
| `--motion-stagger` | 60ms | Sequential reveal of ledger entries (intake echo, majors rows) |

- **What moves and why:** bars animate width only when data arrives (loading → loaded); entries reveal in sequence because they were parsed in sequence; the compare tray raises because selection state changed; view changes transition with an 8px rise + fade *and* focus moves to the new view's heading (architecture §11).
- **What never moves:** nothing bounces, nothing parallaxes, nothing floats. Hover is ground/rule darkening only — information-free motion is banned.
- **Loading:** indeterminate ruled-line sweep (a 2px accent line traveling a hairline track) — the ledger motif doing the work of a spinner.
- **Reduced motion:** `@media (prefers-reduced-motion: reduce)` overrides all `--motion-*` tokens to `0.01ms linear` inside `tokens.css` — components need zero special-casing; bars jump to final width, reveals appear instantly.

---

## 8. States (designed for every interactive element — no browser defaults)

| Element | Default | Hover | Focus | Active/pressed | Loading | Empty | Error |
|---|---|---|---|---|---|---|---|
| Primary button | accent fill, paper text, 4px radius | accent-hover fill | `--focus-ring` (accent) + offset; on dark fills ring = ink | accent-press fill + 1px press shift | label swaps to mono "WORKING…" + ruled sweep inside button; disabled | — | rust border + tint-rust ground variant |
| Outline button | transparent, 1px `--color-line-strong`, ink text | paper-sunk ground | ink focus ring | accent text + accent border | — | — | — |
| Danger button | rust outline, rust text | tint-rust ground | ink ring | rust fill, paper text | — | — | — |
| Text input / textarea | paper-raised ground, 1px `--color-line-strong`, 2px radius | border → ink-soft | accent ring + offset | — | ghost text remains, caret accent | ruled-line ghost prompt | rust border + rust message line beneath (worded, not color-only) |
| Stamp-toggle / checkbox | 2px radius, ink outline, paper ground | paper-sunk | accent ring | tint-pine ground + accent mark (✓ glyph, worded aria) | — | — | rust outline variant |
| Segmented control (tabs) | hairline-separated tabs, ink-soft text | ink text | accent ring on tab | tint-pine + 2px accent underline rule | — | — | — |
| Link (inline) | accent, 1px underline offset 2px | accent-hover + underline thickens | ink ring | accent-press | — | — | — |
| Ledger row (interactive) | paper + hairline | paper-sunk + rule-strong | accent left-edge rule (2px) | — | ruled-cell sweep | ghost row text | rust hairline top + message |
| Inline label edit | static mono-adjacent text | pencil affordance fades in | input takes paper-raised ground + accent ring | — | — | ghost "Label this plan" | rust border + char-count message (>80) |

Focus ring tokens: `--focus-ring: 2px solid var(--color-accent)` + `--focus-offset: 2px`; on accent/dark fills use `--focus-ring-contrast: 2px solid var(--color-ink)` so the ring is always visible against its own surface. All focus states survive AA (ink on paper 13.41:1; accent on paper 7.11:1).

---

## 9. Responsive (composed, not collapsed)

Three breakpoints (as comments in tokens.css — media queries cannot read CSS vars):

- **Mobile < 640px:** full-bleed ruled rows; intake writing line edge-to-edge; constraints column becomes a band beneath; compare transposes (plans stacked as ruled blocks with the same row labels, or sticky label column + horizontal scroll); primary actions bottom-anchored with ≥44px touch targets; mono numerals stay right-aligned (the ledger discipline never breaks).
- **Tablet 640–1023px:** two-column where meaningful (intake 60/40 → stacks at 768 if cramped; saved rows keep actions inline); side columns drop below their band, rules persist.
- **Desktop ≥ 1024px:** full 12-column asymmetric grid; intake 8/4; majors 4/3/3/2 column logic; compare = full table with sticky labels; content max-width 1200px centered in paper margins.
- **≥ 1440px (note):** container caps at 1200px; margins absorb the rest — the sheet never stretches past comfortable measure.

The metaphor survives every breakpoint: ruled bands, small-caps markers, mono numerals. Mobile is the ledger re-composed, not the desktop shrunk.

---

## 10. Accessibility commitments (concrete)

1. **AA minimum everywhere** — every text/background pair in §4 is verified ≥4.5:1 (normal) or ≥3:1 (large/graphics); the math is shown, not asserted.
2. **Keyboard:** logical DOM order = visual order; every interactive element reachable and operable by keyboard; focus moves to the new view's heading on route change (state-machine views, hash routing — architecture §11).
3. **Visible focus:** token-driven ring (`--focus-ring` / `--focus-ring-contrast`), 2px + 2px offset, never removed, never `outline: none` without replacement.
4. **Semantic landmarks:** `header` (masthead), `nav` (path toggle/sections), `main`, `section` with headings; compare view is a real `<table>` with `<th scope>`; data bars `role="img"` + `aria-label` carrying the real numbers ("Cost: $14,200 per year, fits a $20,000 budget").
5. **Not color-alone:** every state (fit/over-budget, delta direction, selected, error) pairs color with a word, glyph, or mark.
6. **Reduced motion honored at the token level** (§7) — no component special-casing required.
7. **Touch:** ≥44px targets on mobile; stamp-toggles and row actions sized accordingly.
8. **Type:** body ≥17px; `tabular-nums` on all mono numerals so columns align for low-vision scanning; measure capped (§3).
9. **Honest flags as text:** AI/fallback/source status is always words in stamps, never a colored dot alone.

---

## 11. Manifesto compliance (banned-pattern audit)

| # | Banned pattern | How Quiet Ledger avoids it |
|---|---|---|
| 1 | Purple/blue gradient headlines | Palette is paper/pine/ochre/rust; zero gradients in the identity |
| 2 | Neon glows | Only elevation is `--shadow-sheet`/`--shadow-tray` (paper-on-desk, ≤10% ink alpha) |
| 3 | Site-wide glassmorphism | Surfaces are opaque paper sheets with hairline borders |
| 4 | Floating particles/blobs | None; motion is state-driven only (§7) |
| 5 | Rounded cards everywhere | Ruled rows/bands/sheets; radii 0/2/4px |
| 6 | Sidebar + card-grid dashboard | Ledger-row and table compositions per view (§6) |
| 7 | Gradient hero + slogan | Opens with the first blank ledger line (§5) |
| 8 | Generic vector imagery | Typography + rules + mono data only; no illustrations |
| 9 | Decorative animation | Every transition explains a state change (§7) |
| 10 | Inter-only default type | Newsreader + Public Sans + IBM Plex Mono with fixed roles (§3) |

---

## 12. Originality self-critique

**What specifically here could not have come out of a template:**
- The **all-numbers-mono law** — a template ships proportional numerals by default; making every figure ledger-mono with tabular alignment is a system-wide typographic decision, visible on every screen.
- The **budget threshold line drawn across cost bars** — the product's optimization thesis rendered as a data mark; no component library offers this.
- The **accounting double rule** under plan totals and the **source/fallback stamps** as visual language — domain-specific craft signals.
- The **ledger-line intake surface** (ruled textarea, baseline-aligned to the type scale) — the opening moment is the artifact's own first blank line, not a hero.
- The **warm paper + pine + ochre** ground — decisively outside the blue/purple SaaS default.

**Would a panel of designers recognize the hand?** Yes — the ruling discipline (hairline bands, section numbering, right-aligned mono columns) plus the two accounting cues (double rule, stamps) read as deliberate financial-print art direction. The risk to watch: the identity drifts generic if Phase 7 (a) drops the hairline rules, (b) lets numerals go proportional, or (c) replaces rows with rounded cards. Those three are the QA design-review checkpoints.

---

## 13. Token map for Phase 7

`app/frontend/src/identity/tokens.css` is the **single source of truth** (imported by `main.tsx` and `index.css`). Consumable groups: colors (surfaces / ink / chromatic / tints / lines / data-viz), type (families / scale / leading / tracking / weights / measure), spacing (`--space-1..9`), grid (`--grid-gutter`, `--grid-margin`, `--container-max`), radii, borders, shadows, motion (+ reduced-motion override), focus, z-index. Breakpoints live as comments (CSS vars cannot be used in media queries). Rules: no hex outside tokens.css; no design values in inline styles; every new component consumes tokens; if a needed token is missing, add it to tokens.css first, then use it.
