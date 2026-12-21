/**
 * GradPath — ShareView tests (tasks.json t14). vitest + @testing-library/react,
 * jsdom only — the api module is mocked (no network), per the project infra
 * lesson. Same UF marine-bio fixture as PlanCard.test (gross $114,704 /
 * grant −$61,544 / net $53,160 / debt $13,160 / payback 0.90x). Covers: the
 * §4.6 fetch by slug rendering the shared document (masthead, strip, figures,
 * narrative, co-branded anchor); read-only chrome (no save/compare); the
 * wrapped share envelope AND the flat typed-client shape both unwrap; the
 * designed 404 (share_not_found) with the back-to-intake action; the missing-
 * slug-token state; loading skeleton + sweep; generic error + Retry; the
 * optional ADJUST affordance.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within, cleanup } from "@testing-library/react";
import { act } from "react";
import "@testing-library/jest-dom/vitest";
import ShareView from "./ShareView";
import type { ShareViewProps } from "./ShareView";
import type { PlanObject } from "./PlanCard";
import { ApiError, share } from "../api";
import type { ShareResponse } from "../api";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, share: vi.fn() };
});

const mockedShare = vi.mocked(share);

// React 19 act() requires the environment flag; RTL alone doesn't set it.
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

const SLUG = "x7Kp2mQa";
const LINK = "https://uat.gradbuddy.io/plan/x7Kp2mQa?src=gradpath";

/* --- the same §4.5 demo-arc plan fixture as PlanCard.test ------------------ */

const PLAN: PlanObject = {
  plan_id: "3f2b8c1e-9d4a-4e7b-8c2f-1a5e6d7b8c90",
  share_slug: SLUG,
  college_id: 291823,
  college_name: "University of Florida",
  cip_code: "CIP4108",
  major_name: "Marine Biology and Marine Science",
  student: {
    intended_major: "Marine Biology and Marine Science",
    cip_code: "CIP4108",
    college_id: 291823,
    college_name: "University of Florida",
    budget_per_year: 10000,
  },
  budget_per_year: 10000,
  gross_4yr: 114704,
  grant_4yr: 61544,
  net_4yr: 53160,
  line_items: [
    { label: "Tuition & fees (4 yr)", amount: 114704, kind: "cost" },
    { label: "Average grant aid (4 yr)", amount: -61544, kind: "grant" },
    { label: "Loans needed vs budget", amount: 13160, kind: "loan" },
  ],
  four_year_total_cost: 53160,
  debt_load: 13160,
  projected_earnings_6yr: 58900,
  payback_ratio: 0.9,
  narrative: {
    headline: "Marine biology at a coast-side campus, priced under your budget",
    why: "Four years of marine biology at University of Florida costs about $53,160 after grant aid; a $10,000-a-year budget leaves $13,160 to finance. Median six-year earnings of $58,900 put payback at 0.90x — the degree costs less than a year of its own earnings.",
    risks: [
      "Coastal fieldwork semesters can push housing above the stated budget.",
      "Grant aid shown is an average, not an award — your package may differ.",
      "Marine lab placements are competitive; apply early in year two.",
    ],
  },
  provenance: {
    major_matched: true,
    budget_known: true,
    economics_known: true,
    earnings_source: "major_outcomes",
    narrative_fallback: false,
  },
  source: "gradbuddy_live",
  co_branded_link: LINK,
  llm_used: true,
  created_at: "2026-12-21T14:32:05Z",
};

/** The §4.6 envelope as the backend ships it: plan + guaranteed names + link. */
const WRAPPED = {
  plan: PLAN,
  college_name: PLAN.college_name,
  major_name: PLAN.major_name,
  gradbuddy_link: LINK,
} as unknown as ShareResponse;

function renderShare(props: Partial<ShareViewProps> = {}) {
  const onBack = vi.fn();
  const onAdjust = vi.fn();
  const utils = render(
    <ShareView slug={SLUG} onBack={onBack} onAdjust={onAdjust} {...props} />,
  );
  return { ...utils, onBack, onAdjust };
}

// vitest runs without globals here, so RTL's auto-cleanup never registers —
// unmount between tests explicitly (one ledger page per test).
afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
  mockedShare.mockReset();
});

describe("ShareView", () => {
  it("fetches §4.6 by slug and renders the shared document, read-only", async () => {
    mockedShare.mockResolvedValue(WRAPPED);
    const { onBack } = renderShare();
    // the fetch carries the route token
    await waitFor(() => expect(mockedShare).toHaveBeenCalledWith(SLUG));
    // the sheet: college in the display voice, major + mono CIP
    expect(
      await screen.findByRole("heading", { name: /university of florida/i, level: 2 }),
    ).toBeInTheDocument();
    expect(screen.getByText(/marine biology and marine science/i)).toBeInTheDocument();
    expect(screen.getByText("CIP4108")).toBeInTheDocument();
    // the read-only strip: Journey B chrome + co-brand stamp + link token
    expect(screen.getByText(/shared plan · read-only/i)).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`link · ${SLUG}`, "i"))).toBeInTheDocument();
    expect(screen.getByText(/co-branded · gradbuddy/i)).toBeInTheDocument();
    // the same figures the partner needs, scoped to their regions
    expect(
      within(screen.getByRole("region", { name: /line items/i })).getByText("-$61,544"),
    ).toBeInTheDocument();
    expect(
      within(screen.getByRole("region", { name: /four-year total/i })).getByText("$53,160"),
    ).toBeInTheDocument();
    const verdict = screen.getByRole("region", { name: /the verdict/i });
    expect(within(verdict).getByText("$58,900")).toBeInTheDocument();
    expect(within(verdict).getByText("0.90x")).toBeInTheDocument();
    // narrative + the co-branded anchor (real link, new-tab safe)
    expect(
      within(screen.getByRole("region", { name: /the read/i })).getByText(
        /marine biology at a coast-side campus/i,
      ),
    ).toBeInTheDocument();
    const anchor = screen.getByRole("link");
    expect(anchor).toHaveAttribute("href", LINK);
    expect(anchor).toHaveAttribute("target", "_blank");
    expect(anchor).toHaveAttribute("rel", "noopener noreferrer");
    // read-only: no save/compare chrome anywhere
    expect(onBack).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /^save$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^compare$/i })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/shelf label/i)).not.toBeInTheDocument();
  });

  it("404 share_not_found renders the designed ledger 404 with the back action", async () => {
    mockedShare.mockRejectedValue(
      new ApiError("share_not_found", `No shared plan with slug '${SLUG}'`, 404),
    );
    const { onBack } = renderShare();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/share not found/i); // small-caps code
    expect(alert).toHaveTextContent(
      /this share link has expired or never existed/i,
    ); // Newsreader title
    expect(alert).toHaveTextContent(/shared plans are read-only documents/i);
    fireEvent.click(within(alert).getByRole("button", { name: /start a new plan/i }));
    expect(onBack).toHaveBeenCalled(); // shell routes to intake — never the hash here
    // the sheet never renders for a dead token
    expect(screen.queryByRole("heading", { name: /university of florida/i })).not.toBeInTheDocument();
  });

  it("a missing slug token renders the worded no-token state without fetching", async () => {
    const { onBack } = renderShare({ slug: undefined });
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/this share link is missing its token/i);
    expect(alert).toHaveTextContent(/8-character token/i);
    expect(mockedShare).not.toHaveBeenCalled();
    fireEvent.click(within(alert).getByRole("button", { name: /start a new plan/i }));
    expect(onBack).toHaveBeenCalled();
  });

  it("loading: ledger-voice skeleton + sweep, then the sheet fills in", async () => {
    let resolveImpl: ((value: ShareResponse) => void) | null = null;
    mockedShare.mockImplementationOnce(
      () =>
        new Promise<ShareResponse>((resolve) => {
          resolveImpl = resolve;
        }),
    );
    const { container } = renderShare();
    // in-flight: status stamp + ruled-line sweep + sheet-shaped skeleton
    expect(screen.getByText(/ledger · fetching/i)).toBeInTheDocument();
    expect(screen.getByText(/opening the shared plan/i)).toBeInTheDocument();
    expect(container.querySelector(".share-sweep-line")).not.toBeNull();
    expect(container.querySelector(".share-skeleton")).not.toBeNull();
    expect(container.querySelector(".plan-sheet")).toBeNull();
    await act(async () => {
      resolveImpl?.(WRAPPED);
    });
    expect(
      screen.getByRole("heading", { name: /university of florida/i, level: 2 }),
    ).toBeInTheDocument();
    expect(container.querySelector(".share-skeleton")).toBeNull();
    expect(container.querySelector(".plan-sheet")).not.toBeNull();
  });

  it("generic error renders the envelope with the message, and Retry recovers", async () => {
    mockedShare
      .mockRejectedValueOnce(
        new ApiError(
          "network_unreachable",
          "Could not reach the GradPath API — is the backend running on port 8301?",
          0,
        ),
      )
      .mockResolvedValueOnce(WRAPPED);
    renderShare();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/network unreachable/i); // envelope code, ledger voice
    expect(alert).toHaveTextContent(/could not reach the gradpath api/i);
    fireEvent.click(within(alert).getByRole("button", { name: /^retry$/i }));
    await waitFor(() => expect(mockedShare).toHaveBeenCalledTimes(2));
    expect(
      await screen.findByRole("heading", { name: /university of florida/i, level: 2 }),
    ).toBeInTheDocument();
  });

  it("the flat typed-client shape (no envelope) still unwraps and renders", async () => {
    mockedShare.mockResolvedValue(PLAN as ShareResponse);
    renderShare();
    expect(
      await screen.findByRole("heading", { name: /university of florida/i, level: 2 }),
    ).toBeInTheDocument();
    expect(screen.getByText("$53,160")).toBeInTheDocument();
    // the anchor falls back to the plan's own co-branded link
    expect(screen.getByRole("link")).toHaveAttribute("href", LINK);
  });

  it("degraded wrapped payload: envelope names win, link ghosts honestly", async () => {
    const DEGRADED = {
      plan: {
        ...PLAN,
        college_name: null,
        major_name: null,
        co_branded_link: null,
      },
      college_name: "University of Florida",
      major_name: "Marine Biology and Marine Science",
      gradbuddy_link: null,
    } as unknown as ShareResponse;
    mockedShare.mockResolvedValue(DEGRADED);
    renderShare();
    // the guaranteed top-level names rescue the degraded inner plan
    expect(
      await screen.findByRole("heading", { name: /university of florida/i, level: 2 }),
    ).toBeInTheDocument();
    expect(screen.getByText(/marine biology and marine science/i)).toBeInTheDocument();
    // no link anywhere: the share row words the absence instead of breaking
    expect(screen.getByText(/co-branded link not available/i)).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("ADJUST affordance fires onAdjust when wired, and stays absent without it", async () => {
    mockedShare.mockResolvedValue(WRAPPED);
    const { onAdjust, unmount } = renderShare();
    await screen.findByRole("heading", { name: /university of florida/i, level: 2 });
    fireEvent.click(screen.getByRole("button", { name: /^adjust$/i }));
    expect(onAdjust).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/opens the intake to re-generate/i)).toBeInTheDocument();
    // unwired: the read-only sheet stands alone, no adjust row
    unmount();
    renderShare({ onAdjust: undefined });
    await screen.findByRole("heading", { name: /university of florida/i, level: 2 });
    expect(screen.queryByRole("button", { name: /^adjust$/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/opens the intake to re-generate/i)).not.toBeInTheDocument();
  });
});