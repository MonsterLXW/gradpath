/**
 * GradPath — PlanCard tests (tasks.json t14). vitest + @testing-library/react,
 * jsdom only — the api module is mocked (no network), per the project infra
 * lesson. Fixture: the UF marine-bio demo plan — gross $114,704 / grant
 * −$61,544 / net (four-year total) $53,160 / debt $13,160 vs a $10,000/yr
 * budget / earnings $58,900 / payback 0.90x. Covers: the ledger document
 * (masthead + source/budget stamps, ruled line items with mono amounts,
 * grant-negative semantics, the double-rule totals, the verdict row); the
 * honesty stamps (source per value, AI · Live vs Template · Fallback,
 * provenance badges); save firing api.savePlan with the college-name default
 * label (+ custom label, in-flight, error + Retry); compare firing
 * onCompare; the co-branded share anchor (real <a>, rel noopener) + Copy;
 * degraded plans rendering worded ghosts, never "null"/"NaN"; read-only
 * reuse without action callbacks.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within, cleanup } from "@testing-library/react";
import { act } from "react";
import "@testing-library/jest-dom/vitest";
import PlanCard from "./PlanCard";
import type { PlanCardProps } from "./PlanCard";
import type { PlanObject } from "./PlanCard";
import { ApiError, savePlan } from "../api";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, savePlan: vi.fn() };
});

const mockedSavePlan = vi.mocked(savePlan);

// React 19 act() requires the environment flag; RTL alone doesn't set it.
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

/* --- §4.5 fixture: UF marine bio, the demo-arc figures ----------------------
   gross 114,704 = sticker $28,676 × 4 · grant 61,544 = (sticker − net) × 4 ·
   net = four-year total 53,160 = $13,290 × 4 · debt 13,160 = net − $10,000×4 ·
   payback 0.90x = 53,160 ÷ 58,900 (rounded). */

const LINK = "https://uat.gradbuddy.io/plan/x7Kp2mQa?src=gradpath";

const PLAN: PlanObject = {
  plan_id: "3f2b8c1e-9d4a-4e7b-8c2f-1a5e6d7b8c90",
  share_slug: "x7Kp2mQa",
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

function makePlan(overrides: Partial<PlanObject> = {}): PlanObject {
  return { ...PLAN, ...overrides };
}

function renderCard(
  props: Partial<PlanCardProps> = {},
  planOverrides: Partial<PlanObject> = {},
) {
  const plan = makePlan(planOverrides);
  const onSave = vi.fn();
  const onCompare = vi.fn();
  const utils = render(
    <PlanCard
      plan={plan}
      gradbuddyLink={LINK}
      onSave={onSave}
      onCompare={onCompare}
      {...props}
    />,
  );
  return { ...utils, plan, onSave, onCompare };
}

// vitest runs without globals here, so RTL's auto-cleanup never registers —
// unmount between tests explicitly (one ledger page per test).
afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
  mockedSavePlan.mockReset();
});

describe("PlanCard", () => {
  it("renders the masthead: college in the display voice, major + mono CIP, budget stamp", () => {
    renderCard();
    expect(
      screen.getByRole("heading", { name: /university of florida/i, level: 2 }),
    ).toBeInTheDocument();
    expect(screen.getByText(/marine biology and marine science/i)).toBeInTheDocument();
    expect(screen.getByText("CIP4108")).toBeInTheDocument();
    // the budget stamp carries the student's constraint in mono
    const budgetStamp = screen.getByText(/budget · year/i);
    expect(budgetStamp).toHaveTextContent("$10,000");
    // the view band keeps its editorial marker + focusable title
    expect(screen.getByRole("heading", { name: /the financed plan/i, level: 1 }))
      .toHaveAttribute("tabindex", "-1");
  });

  it("stamps the source honestly per source value (live / cached / deterministic)", () => {
    const { unmount } = renderCard({}, { source: "gradbuddy_live" });
    expect(screen.getByText(/gradbuddy · live/i)).toBeInTheDocument();
    unmount();
    renderCard({}, { source: "gradbuddy_cached" });
    expect(screen.getByText(/gradbuddy · cached/i)).toBeInTheDocument();
    cleanup();
    renderCard({}, { source: "deterministic" });
    expect(screen.getByText(/deterministic plan/i)).toBeInTheDocument();
    expect(screen.queryByText(/gradbuddy · live/i)).not.toBeInTheDocument();
  });

  it("renders line items as ruled ledger entries with mono amounts; grant reads negative in accent", () => {
    renderCard();
    const lines = screen.getByRole("region", { name: /line items/i });
    expect(within(lines).getByText("Tuition & fees (4 yr)")).toBeInTheDocument();
    expect(within(lines).getByText("Average grant aid (4 yr)")).toBeInTheDocument();
    expect(within(lines).getByText("Loans needed vs budget")).toBeInTheDocument();
    // the demo-arc figures, formatted through lib/format (money())
    expect(within(lines).getByText("$114,704")).toBeInTheDocument();
    expect(within(lines).getByText("-$61,544")).toBeInTheDocument();
    expect(within(lines).getByText("$13,160")).toBeInTheDocument();
    // semantics are marked, not color-only: the grant row's minus sign +
    // accent amount class, the loan row's ochre amount class (scoped — the
    // debt figure repeats $13,160 in the verdict row by design)
    expect(within(lines).getByText("-$61,544")).toHaveClass("plan-amount-grant");
    expect(within(lines).getByText("$13,160")).toHaveClass("plan-amount-loan");
  });

  it("closes the totals with the four-year total figure under the double rule", () => {
    renderCard();
    const totals = screen.getByRole("region", { name: /four-year total/i });
    expect(within(totals).getByText(/cost after grant aid/i)).toBeInTheDocument();
    // net = gross − grant: 114,704 − 61,544 = 53,160 stands as the total
    expect(within(totals).getByText("$53,160")).toBeInTheDocument();
    expect(screen.getByText("$53,160")).toHaveClass("plan-total-figure");
  });

  it("renders the verdict row: earnings, debt load, and payback as mono stats", () => {
    renderCard();
    const verdict = screen.getByRole("region", { name: /the verdict/i });
    expect(within(verdict).getByText(/projected earnings · 6-yr/i)).toBeInTheDocument();
    expect(within(verdict).getByText("$58,900")).toBeInTheDocument();
    expect(within(verdict).getByText(/debt load/i)).toBeInTheDocument();
    expect(within(verdict).getByText("$13,160")).toBeInTheDocument();
    expect(within(verdict).getByText(/payback ratio/i)).toBeInTheDocument();
    // payback(0.9) renders through the format helper: fixed 2 decimals + x
    expect(within(verdict).getByText("0.90x")).toBeInTheDocument();
    expect(within(verdict).getByText(/net cost ÷ 6-yr earnings/i)).toBeInTheDocument();
  });

  it("save fires api.savePlan with the college-name default label, then onSave + confirmation", async () => {
    mockedSavePlan.mockResolvedValue({
      saved_id: "s1",
      plan_id: PLAN.plan_id,
      label: PLAN.college_name!,
      saved_at: "2026-12-21T14:33:00Z",
    });
    const { onSave } = renderCard();
    // the shelf-label input defaults to the college name (§4.7 default)
    const input = screen.getByLabelText(/shelf label/i);
    expect(input).toHaveValue("University of Florida");
    expect(input).toHaveAttribute("maxlength", "80");
    fireEvent.click(screen.getByRole("button", { name: /^save$/i }));
    await waitFor(() =>
      expect(mockedSavePlan).toHaveBeenCalledWith({
        plan_id: PLAN.plan_id,
        label: "University of Florida",
      }),
    );
    await waitFor(() => expect(onSave).toHaveBeenCalledWith(PLAN));
    // worded confirmation — the plan is on the shelf
    expect(screen.getByText(/is on your shelf/i)).toBeInTheDocument();
    expect(screen.getByText(/✓ saved/i)).toBeInTheDocument();
  });

  it("save sends a custom shelf label when typed", async () => {
    mockedSavePlan.mockResolvedValue({
      saved_id: "s2",
      plan_id: PLAN.plan_id,
      label: "UF · marine bio",
      saved_at: "2026-12-21T14:33:00Z",
    });
    const { onSave } = renderCard();
    fireEvent.change(screen.getByLabelText(/shelf label/i), {
      target: { value: "UF · marine bio" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^save$/i }));
    await waitFor(() =>
      expect(mockedSavePlan).toHaveBeenCalledWith({
        plan_id: PLAN.plan_id,
        label: "UF · marine bio",
      }),
    );
    await waitFor(() => expect(onSave).toHaveBeenCalledTimes(1));
  });

  it("save in-flight: WORKING… swap + disabled button, status stamp, then confirmation", async () => {
    let resolveImpl:
      | ((value: { saved_id: string; plan_id: string; label: string; saved_at: string }) => void)
      | null = null;
    mockedSavePlan.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveImpl = resolve;
        }),
    );
    const { onSave } = renderCard();
    fireEvent.click(screen.getByRole("button", { name: /^save$/i }));
    // in-flight: label swap + disabled + ledger status
    const saveBtn = screen.getByRole("button", { name: /saving/i });
    expect(saveBtn).toBeDisabled();
    expect(screen.getByText(/ledger · saving/i)).toBeInTheDocument();
    expect(screen.getByText(/entering this plan on your shelf/i)).toBeInTheDocument();
    await act(async () => {
      resolveImpl?.({
        saved_id: "s3",
        plan_id: PLAN.plan_id,
        label: "University of Florida",
        saved_at: "2026-12-21T14:33:00Z",
      });
    });
    expect(onSave).toHaveBeenCalledWith(PLAN);
    expect(screen.getByText(/is on your shelf/i)).toBeInTheDocument();
  });

  it("save error renders the envelope in the ledger voice, and Retry recovers", async () => {
    mockedSavePlan
      .mockRejectedValueOnce(
        new ApiError("invalid_label", "label must be <= 80 chars", 422),
      )
      .mockResolvedValueOnce({
        saved_id: "s4",
        plan_id: PLAN.plan_id,
        label: "University of Florida",
        saved_at: "2026-12-21T14:33:00Z",
      });
    const { onSave } = renderCard();
    fireEvent.click(screen.getByRole("button", { name: /^save$/i }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/label must be <= 80 chars/i);
    expect(alert).toHaveTextContent(/invalid label/i); // envelope code, ledger voice
    fireEvent.click(within(alert).getByRole("button", { name: /^retry$/i }));
    await waitFor(() => expect(mockedSavePlan).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(onSave).toHaveBeenCalledTimes(1));
    expect(screen.getByText(/is on your shelf/i)).toBeInTheDocument();
  });

  it("compare affordance fires onCompare with the plan", () => {
    const { onCompare } = renderCard();
    fireEvent.click(screen.getByRole("button", { name: /^compare$/i }));
    expect(onCompare).toHaveBeenCalledWith(PLAN);
  });

  it("share row: real anchor to the co-branded link (target _blank, rel noopener) + working Copy", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    renderCard();
    const share = screen.getByRole("region", { name: /^share$/i });
    expect(within(share).getByText(/share · co-branded/i)).toBeInTheDocument();
    const anchor = within(share).getByRole("link");
    expect(anchor).toHaveAttribute("href", LINK);
    expect(anchor).toHaveAttribute("target", "_blank");
    expect(anchor).toHaveAttribute("rel", "noopener noreferrer");
    // Copy writes the link and says so in words (never icon-only)
    fireEvent.click(within(share).getByRole("button", { name: /copy link/i }));
    expect(await screen.findByText(/link copied to the clipboard/i)).toBeInTheDocument();
    expect(writeText).toHaveBeenCalledWith(LINK);
  });

  it("narrative: headline + why + risks under the AI · Live stamp (llm_used)", () => {
    renderCard();
    const narrative = screen.getByRole("region", { name: /the read/i });
    expect(
      within(narrative).getByText(/marine biology at a coast-side campus/i),
    ).toBeInTheDocument();
    expect(
      within(narrative).getByText(/costs about \$53,160 after grant aid/i),
    ).toBeInTheDocument();
    const risks = within(narrative).getByRole("list", { name: /risks to weigh/i });
    expect(risks).toBeInTheDocument();
    expect(within(risks).getAllByRole("listitem")).toHaveLength(3);
    expect(within(narrative).getByText(/ai · live/i)).toBeInTheDocument();
  });

  it("narrative stamp reads Template · Fallback when the LLM did not write", () => {
    renderCard({}, {
      llm_used: false,
      provenance: { ...PLAN.provenance!, narrative_fallback: true },
    });
    expect(screen.getByText(/template · fallback/i)).toBeInTheDocument();
    expect(screen.queryByText(/ai · live/i)).not.toBeInTheDocument();
  });

  it("degraded plans render worded ghosts — never null/NaN/undefined", () => {
    renderCard(
      { onSave: undefined, onCompare: undefined, gradbuddyLink: null },
      {
        college_name: null,
        major_name: null,
        budget_per_year: null,
        line_items: [],
        four_year_total_cost: null,
        debt_load: null,
        projected_earnings_6yr: null,
        payback_ratio: null,
        narrative: null,
        provenance: null,
        co_branded_link: null,
      },
    );
    // worded absence for the degraded fields (the format helpers ghost the
    // missing figures as em-dashes)
    expect(screen.getByRole("heading", { name: /college name not recorded/i })).toBeInTheDocument();
    expect(screen.getByText(/major not matched yet/i)).toBeInTheDocument();
    expect(screen.getByText(/no line items recorded/i)).toBeInTheDocument();
    expect(screen.getByText(/no narrative recorded/i)).toBeInTheDocument();
    expect(
      screen.getByText(/co-branded link not available/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(3);
    // the budget stamp and provenance badges omit rather than invent
    expect(screen.queryByText(/budget · year/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^provenance$/i)).not.toBeInTheDocument();
    // and no raw JS values leak into the document
    expect(screen.queryByText(/null/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/undefined/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/\bNaN\b/)).not.toBeInTheDocument();
  });

  it("provenance badges speak in the ledger voice (confirmed and degraded)", () => {
    const { unmount } = renderCard();
    expect(screen.getByText("✓ Major matched")).toBeInTheDocument();
    expect(screen.getByText("✓ Budget known")).toBeInTheDocument();
    expect(screen.getByText("✓ Economics known")).toBeInTheDocument();
    expect(screen.getByText(/earnings · major outcomes/i)).toBeInTheDocument();
    expect(screen.getByText(/created/i)).toBeInTheDocument();
    expect(screen.getByText(/token/i)).toBeInTheDocument();
    unmount();
    renderCard({}, {
      provenance: {
        major_matched: false,
        budget_known: false,
        economics_known: false,
        earnings_source: "seeded_default",
      },
    });
    expect(screen.getByText("— Major unmatched")).toBeInTheDocument();
    expect(screen.getByText("— Budget unknown")).toBeInTheDocument();
    expect(screen.getByText("— Economics estimated")).toBeInTheDocument();
    expect(screen.getByText(/earnings · seeded default/i)).toBeInTheDocument();
  });

  it("read-only reuse: no action row when the shell wires no callbacks", () => {
    renderCard({ onSave: undefined, onCompare: undefined });
    // the sheet stands alone — figures, narrative, share row
    expect(
      screen.getByRole("heading", { name: /university of florida/i, level: 2 }),
    ).toBeInTheDocument();
    expect(screen.getByText("$53,160")).toBeInTheDocument();
    // but no save/compare chrome
    expect(screen.queryByRole("button", { name: /^save$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^compare$/i })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/shelf label/i)).not.toBeInTheDocument();
  });
});