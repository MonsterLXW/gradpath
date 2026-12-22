# GradPath Frontend Remake Design

## Intent

Raise GradPath's frontend from a working ledger-style prototype to a more professional, memorable product surface without changing its product truth or breaking the existing demo flow. The redesign preserves the Quiet Ledger identity while making hierarchy, density, and interaction quality stronger across the full student decision journey.

## Goals

- Keep the complete working flow: intake, majors exploration, financed plan, saved plans, comparison, and share view.
- Improve visual hierarchy, spacing, interaction feedback, and responsive composition.
- Preserve deterministic data, cache-first behavior, LLM-down fallbacks, and existing API contracts.
- Make the interface immediately understandable during a short judge demonstration.
- Keep the frontend dependency-light and maintainable.

## Non-goals

- No backend schema or API contract changes.
- No new feature scope beyond frontend presentation and interaction quality.
- No replacement of the Quiet Ledger identity with a generic SaaS aesthetic.
- No fabricated metrics, claims, or user data.

## Constraints

- React 19, Vite 7, TypeScript, and the existing zero-router/state-library approach.
- Quiet Ledger tokens remain the source of design values; no raw color or spacing literals outside tokens.
- All interactive controls must retain keyboard access, visible focus, semantic labels, and reduced-motion support.
- Existing tests must continue to pass; new behavior receives focused tests.

## Approaches considered

1. **Targeted visual remake (selected):** retain the current components and architecture while rebalancing hierarchy, density, motion, and responsive behavior. This offers the best judge impact with the least regression risk.
2. **Component library rebuild:** introduce a broader design system and shared component layer. Stronger long-term scalability, but too much change for the current hackathon window.
3. **Page-by-page visual replacement:** redesign each view independently. Faster visually, but risks inconsistent spacing, typography, and interaction patterns.

The selected approach preserves the established product and visual system, then improves the parts judges notice first: the opening composition, data-rich exploration, plan artifact, and comparison decisions.

## Design direction

The interface continues to behave like a financial ledger, but becomes more decisive: fewer explanatory labels competing for attention, stronger separation between decision stages, clearer primary actions, and more deliberate use of ruled structure. The existing warm paper, pine, ochre, and rust palette remains; typography roles remain Newsreader for voice, Public Sans for operation, and IBM Plex Mono for figures.

## Remaining implementation decisions

- Exact responsive breakpoints and component spacing after the first rendered review.
- Which motion treatments remain versus becoming static states.
- Whether any view benefits from a compact summary rail without turning the page into a card grid.