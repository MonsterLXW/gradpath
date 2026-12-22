# GradPath Frontend Remake Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the GradPath frontend's visual hierarchy and interaction quality while preserving every existing workflow and API contract.

**Architecture:** Keep the current React 19 + Vite 7 + TypeScript shell and six view components. Improve the shared Quiet Ledger token system and view-specific composition in focused passes, with browser verification and a fresh design judge after each meaningful iteration.

**Tech Stack:** React 19, Vite 7, TypeScript, Vitest, Testing Library, existing FastAPI backend contract.

**Spec:** `docs/superpowers/specs/2026-12-22-frontend-remake-design.md`

## Global Constraints

- Preserve the Quiet Ledger identity and existing product truth.
- Do not change backend APIs, data contracts, or deterministic fallback behavior.
- Keep design values in `app/frontend/src/identity/tokens.css`.
- Preserve keyboard navigation, visible focus, semantic landmarks, AA contrast, and reduced-motion support.
- Run the relevant tests and production build after each implementation batch.

## Review Focus

- Long intake sentences and many selected interests must not overflow or crush the layout.
- Missing earnings, cost, graduation, or narrative values must remain honest em-dash states rather than fake zeros.
- Loading, error, empty, and success states must remain reachable and legible at every breakpoint.
- Comparison tables must remain usable with two or three plans and narrow screens.
- Motion must communicate state changes and disappear under `prefers-reduced-motion`.

---

### Task 1: Establish the remake baseline

**Files:**
- Verify: `app/frontend/src/App.tsx`
- Verify: `app/frontend/src/identity/tokens.css`
- Verify: `app/frontend/src/components/*.tsx`
- Test: existing frontend suite

**Interfaces:**
- Consumes: current six-view shell and API client.
- Produces: a verified baseline for visual iteration and regression comparison.

- [ ] **Step 1: Run the frontend regression gate**

Run: `cd app/frontend && npm test && npm run build`
Expected: all Vitest tests pass and the production build completes.

- [ ] **Step 2: Capture the current desktop and mobile rendering**

Use the running app at `http://127.0.0.1:8302` and capture the intake, majors, plan, saved, compare, and share states where reachable.

Expected: screenshots show the current Quiet Ledger composition and expose the highest-leverage layout issues.

- [x] **Step 3: Send the rendered result to a fresh design judge**

Provide the screenshots, current component paths, product goal, and the instruction to judge originality, hierarchy, usability, accessibility, polish, and demo impact.

Expected: a ranked list of concrete improvements without file edits. Completed: the judge is reviewing the live frontend and responsive flow.

### Task 2: Strengthen shared composition and hierarchy

**Files:**
- Modify: `app/frontend/src/identity/tokens.css`
- Modify: `app/frontend/src/index.css`
- Modify: `app/frontend/src/App.tsx`
- Test: `app/frontend/src/App.test.tsx`

**Interfaces:**
- Consumes: judge findings and current shell structure.
- Produces: stronger shared spacing, navigation, section hierarchy, and state treatments reusable by every view.

- [ ] **Step 1: Write or extend shell tests for the new hierarchy**

Assert that the masthead, navigation, main landmark, route announcements, and primary view heading remain present and correctly associated after the remake.

- [ ] **Step 2: Run the shell test and confirm the intended failure**

Run: `cd app/frontend && npm test -- App.test.tsx`
Expected: the new hierarchy assertions fail before the visual changes.

- [ ] **Step 3: Implement the shared composition pass**

Refine token-driven spacing, navigation emphasis, masthead hierarchy, section rhythm, and route-state treatment. Keep all values token-based and preserve the existing route behavior.

- [ ] **Step 4: Run the frontend gate**

Run: `cd app/frontend && npm test && npm run build`
Expected: all tests and the production build pass.

- [ ] **Step 5: Review the rendered result with a fresh judge**

Capture the same viewport set and send it to a new design-review subagent. Expected: a verdict and the next ranked correction list.

### Task 3: Improve the decision journey views

**Files:**
- Modify: `app/frontend/src/components/IntakeView.tsx`
- Modify: `app/frontend/src/components/IntakeView.css`
- Modify: `app/frontend/src/components/MajorsView.tsx`
- Modify: `app/frontend/src/components/MajorsView.css`
- Modify: `app/frontend/src/components/PlanCard.tsx`
- Modify: `app/frontend/src/components/PlanCard.css`
- Modify: `app/frontend/src/components/SavedPlansView.tsx`
- Modify: `app/frontend/src/components/SavedPlansView.css`
- Modify: `app/frontend/src/components/CompareView.tsx`
- Modify: `app/frontend/src/components/CompareView.css`
- Modify: `app/frontend/src/components/ShareView.tsx`
- Modify: `app/frontend/src/components/ShareView.css`
- Test: corresponding component test files

**Interfaces:**
- Consumes: the improved shared composition from Task 2.
- Produces: a more professional, readable, and demo-ready journey across all six views.

- [ ] **Step 1: Extend component tests for responsive and stateful behavior**

Cover long text, missing figures, selected/unselected controls, loading/error/empty/success states, and the two-to-three-plan comparison constraint.

- [ ] **Step 2: Run the component tests and confirm the intended failures**

Run: `cd app/frontend && npm test`
Expected: new assertions fail before the view remake.

- [ ] **Step 3: Implement the view-level remake in one coherent batch**

Improve information density, heading scale, primary-action placement, data-bar readability, ledger-row rhythm, and responsive composition. Preserve all existing callbacks and API behavior.

- [ ] **Step 4: Run the full frontend gate**

Run: `cd app/frontend && npm test && npm run build`
Expected: all tests and the production build pass.

- [ ] **Step 5: Review the rendered result with a fresh judge**

Capture desktop, tablet, and mobile views of the complete journey. Send the evidence to a fresh design-review subagent and apply only its material findings.

### Task 4: Finish and document the remake

**Files:**
- Modify: `app/frontend/src/identity/tokens.css` only if the final review exposes a token gap
- Modify: `README.md` only if setup or visual documentation changes
- Create or update: `qa/report.md` evidence section if the review produces new screenshots

**Interfaces:**
- Consumes: the final rendered journey.
- Produces: a verified, documented frontend remake ready for submission preparation.

- [ ] **Step 1: Run the final mechanical design check**

Run the Impeccable detector over the changed frontend files once after the final visual batch.

Expected: mechanical findings are fixed or consciously accepted.

- [ ] **Step 2: Run the complete verification gate**

Run: `cd app/backend && python -I -m pytest tests/ -q`
Run: `cd app/frontend && npm test && npm run build`
Expected: backend and frontend suites pass; production build completes.

- [ ] **Step 3: Capture the final review evidence**

Capture desktop and mobile views of every major view and verify that each screenshot matches its filename and shows a settled, non-animated state.

- [ ] **Step 4: Commit the completed remake**

Stage only the frontend remake files and documentation. Use a descriptive commit message without Claude attribution.