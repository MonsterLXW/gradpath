/**
 * GradPath — App shell integration tests (tasks.json t16). vitest +
 * @testing-library/react, jsdom only — the api module is mocked via
 * vi.mock(importOriginal) so the real ApiError/normalizeError envelope
 * mapping stays intact (no network, no browser). Shell-level wiring only:
 * hash-route → view rendering, the demo-arc handoffs (intake submit →
 * explore carrying the reading; college select → POST /api/plan body;
 * save → shelf; compare ids → decision surface; share slug → fetch),
 * nav aria-current, and the route-change focus move. Component-internal
 * behavior belongs to t12–t15's suites.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  within,
  cleanup,
} from "@testing-library/react";
import { act } from "react";
import "@testing-library/jest-dom/vitest";
import App from "./App";
import {
  ApiError,
  compare,
  getHealth,
  intake,
  majors,
  plan,
  savePlan,
  savedPlans,
  share,
} from "./api";
import type {
  CompareResponse,
  HealthStatus,
  IntakeResult,
  MajorsResponse,
  PlanResponse,
  SavedPlanCreated,
} from "./api";
import type { ShelfEntry } from "./components/SavedPlansView";

vi.mock("./api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api")>();
  return {
    ...actual,
    getHealth: vi.fn(),
    intake: vi.fn(),
    majors: vi.fn(),
    plan: vi.fn(),
    savePlan: vi.fn(),
    savedPlans: vi.fn(),
    share: vi.fn(),
    compare: vi.fn(),
  };
});

const mockedHealth = vi.mocked(getHealth);
const mockedIntake = vi.mocked(intake);
const mockedMajors = vi.mocked(majors);
const mockedPlan = vi.mocked(plan);
const mockedSave = vi.mocked(savePlan);
const mockedSaved = vi.mocked(savedPlans);
const mockedShare = vi.mocked(share);
const mockedCompare = vi.mocked(compare);

// React 19 act() requires the environment flag; RTL alone doesn't set it.
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

/* --- demo-arc fixtures (the §4 contract shapes, idea.md journey A) --------- */

const SENTENCE = "I like marine biology and I can spend about $20k a year.";

const HEALTH: HealthStatus = {
  status: "ok",
  llm_model: "Qwen4-35B-A3B-Abliterated",
  llm_reachable: true,
};

const INTAKE_RESULT: IntakeResult = {
  mode: "chat",
  interests: ["marine biology", "environment"],
  budget_per_year: 20000,
  preferences: ["low cost"],
  llm_used: true,
  fallback: false,
};

const MAJORS_RESPONSE: MajorsResponse = {
  total: 1,
  majors: [
    {
      cip_code: "CIP4108",
      name: "Marine Biology and Marine Science",
      category: "STEM",
      colleges: [
        {
          college_id: 291823,
          name: "University of Florida",
          city: "Gainesville",
          state: "FL",
          sticker_price: 28604,
          avg_net_price: 14200,
          grad_rate_pct: 82,
          median_debt: 19500,
          median_earnings: 58900,
          budget_fit: true,
        },
      ],
    },
  ],
};

const PLAN_RESPONSE: PlanResponse = {
  plan: {
    plan_id: "p-1",
    share_slug: "x7Kp2mQa",
    college_id: 291823,
    college_name: "University of Florida",
    cip_code: "CIP4108",
    major_name: "Marine Biology and Marine Science",
    source: "gradbuddy_cached",
    line_items: [
      { label: "Tuition & fees (4 yr)", amount: 114416, kind: "cost" },
      { label: "Average grant aid (4 yr)", amount: -57616, kind: "grant" },
      { label: "Loans needed vs budget", amount: 22384, kind: "loan" },
    ],
    four_year_total_cost: 56800,
    projected_earnings_6yr: 58900,
    debt_load: 0,
    payback_ratio: 0.96,
    llm_used: true,
  },
  gradbuddy_link: "https://example.gradbuddy.io/plan/x7Kp2mQa",
};

const SAVE_CREATED: SavedPlanCreated = {
  saved_id: "s-1",
  plan_id: "p-1",
  label: "University of Florida",
  saved_at: "2026-12-21T10:00:00Z",
};

const SHELF_ROWS: ShelfEntry[] = [
  {
    saved_id: "s-1",
    label: "University of Florida",
    saved_at: "2026-12-21T10:00:00Z",
    plan: {
      college_name: "University of Florida",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 56800,
      debt_load: 0,
      share_slug: "x7Kp2mQa",
    },
  },
  {
    saved_id: "s-2",
    label: "Community College of Denver",
    saved_at: "2026-12-21T11:00:00Z",
    plan: {
      college_name: "Community College of Denver",
      major_name: "General Studies",
      four_year_total_cost: 24000,
      debt_load: 0,
      share_slug: "ccd12345",
    },
  },
  {
    saved_id: "s-3",
    label: "Miami Dade College",
    saved_at: "2026-12-21T12:00:00Z",
    plan: {
      college_name: "Miami Dade College",
      major_name: "Nursing",
      four_year_total_cost: 31000,
      debt_load: 5000,
      share_slug: "mdc67890",
    },
  },
];

const COMPARE_RESPONSE: CompareResponse = {
  plans: [
    {
      saved_id: "s-1",
      label: "University of Florida",
      college_name: "University of Florida",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 56800,
      projected_earnings_6yr: 58900,
      debt_load: 0,
      payback_ratio: 0.96,
    },
    {
      saved_id: "s-2",
      label: "Community College of Denver",
      college_name: "Community College of Denver",
      major_name: "General Studies",
      four_year_total_cost: 24000,
      projected_earnings_6yr: 41000,
      debt_load: 0,
      payback_ratio: 0.58,
    },
  ],
  deltas: {
    best_cost_saved_id: "s-2",
    best_cost_amount: 32800,
    best_earnings_saved_id: "s-1",
    best_earnings_amount: 17900,
    debt_spread: 5000,
  },
  summary: "The cheapest plan saves $32,800 over four years.",
};

/** Drive the demo arc from a fresh intake reading to the financed-plan
 *  sheet: chat submit → #/explore carrying the reading → college row →
 *  #/plan with the §4.5 sheet on screen. */
async function driveToPlanSheet(): Promise<void> {
  fireEvent.change(screen.getByRole("textbox"), { target: { value: SENTENCE } });
  fireEvent.click(screen.getByRole("button", { name: /^enter$/i }));
  await waitFor(() => expect(window.location.hash).toBe("#/explore"));
  const row = await screen.findByRole("button", {
    name: /select university of florida/i,
  });
  fireEvent.click(row);
  await screen.findByRole("heading", {
    level: 2,
    name: "University of Florida",
  });
}

// vitest runs without globals here, so RTL's auto-cleanup never registers —
// unmount between tests explicitly (one ledger page per test).
afterEach(() => {
  cleanup();
  window.location.hash = "";
});

beforeEach(() => {
  vi.clearAllMocks();
  // Sensible defaults so every route's self-fetch resolves cleanly.
  mockedHealth.mockResolvedValue(HEALTH);
  mockedIntake.mockResolvedValue(INTAKE_RESULT);
  mockedMajors.mockResolvedValue(MAJORS_RESPONSE);
  mockedPlan.mockResolvedValue(PLAN_RESPONSE);
  mockedSave.mockResolvedValue(SAVE_CREATED);
  mockedSaved.mockResolvedValue([]);
  mockedShare.mockResolvedValue(PLAN_RESPONSE.plan);
  mockedCompare.mockResolvedValue(COMPARE_RESPONSE);
  window.location.hash = "";
});

describe("App shell", () => {
  it("renders the correct view for each hash route, with the shell landmarks intact", async () => {
    const cases: { hash: string; heading: string }[] = [
      { hash: "#/intake", heading: "The first line" },
      { hash: "#/explore", heading: "The ledger of majors" },
      { hash: "#/plan", heading: "The financed plan" },
      { hash: "#/saved", heading: "The shelf" },
      { hash: "#/compare", heading: "The decision surface" },
      { hash: "#/share/x7Kp2mQa", heading: "The document at a glance" },
    ];
    for (const testCase of cases) {
      window.location.hash = testCase.hash;
      const { unmount } = render(<App />);
      expect(
        screen.getByRole("heading", { level: 1, name: testCase.heading }),
      ).toBeInTheDocument();
      expect(screen.getByRole("banner")).toBeInTheDocument();
      expect(
        screen.getByRole("navigation", { name: "GradPath views" }),
      ).toBeInTheDocument();
      expect(screen.getByRole("main")).toBeInTheDocument();
      expect(screen.getByRole("contentinfo")).toBeInTheDocument();
      expect(
        screen.getByRole("link", { name: "Skip to content" }),
      ).toBeInTheDocument();
      unmount();
    }
  });

  it("demo arc: intake submit routes to explore carrying the reading", async () => {
    render(<App />);
    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: SENTENCE },
    });
    fireEvent.click(screen.getByRole("button", { name: /^enter$/i }));
    await waitFor(() =>
      expect(mockedIntake).toHaveBeenCalledWith({
        mode: "chat",
        text: SENTENCE,
      }),
    );
    // the handoff: the shell stores the reading and routes to the majors
    await waitFor(() => expect(window.location.hash).toBe("#/explore"));
    expect(
      screen.getByRole("heading", { level: 1, name: "The ledger of majors" }),
    ).toBeInTheDocument();
    // MajorsView self-fetches §4.3 with the carried intake context
    await waitFor(() =>
      expect(mockedMajors).toHaveBeenCalledWith({
        interests: ["marine biology", "environment"],
        budget_per_year: 20000,
      }),
    );
    // the reading is visible in the ledger's context band
    const context = screen.getByRole("group", {
      name: /current reading of the ledger/i,
    });
    expect(within(context).getByText("marine biology")).toBeInTheDocument();
    expect(within(context).getByText(/budget · year/i)).toBeInTheDocument();
  });

  it("demo arc: selecting a college POSTs /api/plan with the carried reading and renders the sheet", async () => {
    render(<App />);
    await driveToPlanSheet();
    // the shell's §4.5 request: selection + carried intake context
    expect(mockedPlan).toHaveBeenCalledWith({
      college_id: 291823,
      cip_code: "CIP4108",
      interests: ["marine biology", "environment"],
      budget_per_year: 20000,
    });
    expect(window.location.hash).toBe("#/plan");
    // the sheet: totals, ledger line items, co-branded GradBuddy link
    expect(screen.getByText("$56,800")).toBeInTheDocument();
    expect(screen.getByText("Average grant aid (4 yr)")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /gradbuddy\.io/ }),
    ).toBeInTheDocument();
    // focus follows the h1 across the loading-band → sheet swap (shell continuity)
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("heading", {
          level: 1,
          name: "The financed plan",
        }),
      ),
    );
  });

  it("demo arc: saving the sheet files it on the shelf and routes there", async () => {
    render(<App />);
    await driveToPlanSheet();
    fireEvent.click(screen.getByRole("button", { name: /^save$/i }));
    // PlanCard persisted via api.savePlan (label defaults to the college),
    // THEN the shell routes to the shelf
    await waitFor(() =>
      expect(mockedSave).toHaveBeenCalledWith({
        plan_id: "p-1",
        label: "University of Florida",
      }),
    );
    await waitFor(() => expect(window.location.hash).toBe("#/saved"));
    expect(
      screen.getByRole("heading", { level: 1, name: "The shelf" }),
    ).toBeInTheDocument();
    // the shelf self-fetches §4.8
    await waitFor(() => expect(mockedSaved).toHaveBeenCalled());
  });

  it("demo arc: comparing two shelf rows routes to the decision surface with the ids", async () => {
    mockedSaved.mockResolvedValue(SHELF_ROWS);
    window.location.hash = "#/saved";
    render(<App />);
    await screen.findByRole("heading", {
      level: 2,
      name: "University of Florida",
    });
    fireEvent.click(
      screen.getByRole("checkbox", {
        name: /select university of florida for compare/i,
      }),
    );
    fireEvent.click(
      screen.getByRole("checkbox", {
        name: /select community college of denver for compare/i,
      }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: /compare selected \(2\)/i }),
    );
    // the handoff: the shell stores the ids and routes to compare
    await waitFor(() =>
      expect(mockedCompare).toHaveBeenCalledWith({ ids: ["s-1", "s-2"] }),
    );
    expect(window.location.hash).toBe("#/compare");
    // CompareView self-fetches §4.11 with the carried ids; the deltas render
    expect(await screen.findByRole("table")).toBeInTheDocument();
    expect(screen.getByText("Best cost")).toBeInTheDocument();
    expect(screen.getByText("Best earnings")).toBeInTheDocument();
  });

  it("demo arc: the sheet's Compare action routes to the decision surface with the plan", async () => {
    render(<App />);
    await driveToPlanSheet();
    fireEvent.click(screen.getByRole("button", { name: /^compare$/i }));
    await waitFor(() => expect(window.location.hash).toBe("#/compare"));
    // one generated plan: CompareView's designed <2 constraint band
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "The decision surface",
      }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/a comparison holds two to three plans/i),
    ).toBeInTheDocument();
    // onBack returns to the shelf (the arc stays continuous)
    fireEvent.click(
      screen.getByRole("button", { name: /back to the shelf/i }),
    );
    await waitFor(() => expect(window.location.hash).toBe("#/saved"));
  });

  it("demo arc: the share slug route fetches the shared document; Adjust opens the intake", async () => {
    window.location.hash = "#/share/x7Kp2mQa";
    render(<App />);
    // the handoff: the slug rides the hash into ShareView's §4.6 fetch
    await waitFor(() => expect(mockedShare).toHaveBeenCalledWith("x7Kp2mQa"));
    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "The document at a glance",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/shared plan · read-only/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: "University of Florida",
      }),
    ).toBeInTheDocument();
    // onAdjust opens the intake form path (re-generate)
    fireEvent.click(screen.getByRole("button", { name: /^adjust$/i }));
    await waitFor(() => expect(window.location.hash).toBe("#/intake"));
    expect(
      screen.getByRole("heading", { level: 1, name: "The first line" }),
    ).toBeInTheDocument();
  });

  it("demo arc: a dead share slug offers Start a new plan → intake", async () => {
    mockedShare.mockRejectedValue(
      new ApiError("share_not_found", "Share not found.", 404),
    );
    window.location.hash = "#/share/dead1234";
    render(<App />);
    // the designed ledger 404 (never a browser default)
    expect(
      await screen.findByText(
        /this share link has expired or never existed/i,
      ),
    ).toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: /start a new plan/i }),
    );
    await waitFor(() => expect(window.location.hash).toBe("#/intake"));
  });

  it("marks the active nav tab with aria-current and only that tab", async () => {
    window.location.hash = "#/saved";
    render(<App />);
    const nav = screen.getByRole("navigation", { name: "GradPath views" });
    expect(
      within(nav).getByRole("link", { name: /saved/i }),
    ).toHaveAttribute("aria-current", "page");
    for (const label of ["intake", "majors", "plan", "compare"]) {
      expect(
        within(nav).getByRole("link", { name: new RegExp(label, "i") }),
      ).not.toHaveAttribute("aria-current");
    }
  });

  it("moves focus to the new view's heading on route change, never on first load", async () => {
    render(<App />);
    // first load stays quiet — the skip link keeps the first Tab (t02 law)
    expect(document.activeElement?.tagName).toBe("BODY");
    act(() => {
      window.location.hash = "#/explore";
    });
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("heading", {
          level: 1,
          name: "The ledger of majors",
        }),
      ),
    );
  });

  it("announces each route change through the polite live region", async () => {
    render(<App />);
    // first load stays quiet — the page itself is the first read
    const region = document.querySelector('[role="status"][aria-live="polite"]');
    expect(region).toBeInTheDocument();
    expect(region?.textContent).toBe("");
    act(() => {
      window.location.hash = "#/compare";
    });
    await waitFor(() =>
      expect(region?.textContent).toBe("View: Compare — the decision surface"),
    );
  });

  it("associates every view heading with its section via aria-labelledby", async () => {
    const cases: { hash: string; heading: string }[] = [
      { hash: "#/intake", heading: "The first line" },
      { hash: "#/explore", heading: "The ledger of majors" },
      { hash: "#/plan", heading: "The financed plan" },
      { hash: "#/saved", heading: "The shelf" },
      { hash: "#/compare", heading: "The decision surface" },
      { hash: "#/share/x7Kp2mQa", heading: "The document at a glance" },
    ];
    for (const testCase of cases) {
      window.location.hash = testCase.hash;
      const { unmount } = render(<App />);
      const heading = screen.getByRole("heading", {
        level: 1,
        name: testCase.heading,
      });
      const section = heading.closest("section");
      expect(section).toBeInTheDocument();
      expect(section).toHaveAttribute("aria-labelledby", heading.id);
      expect(heading).toHaveAttribute("id");
      unmount();
    }
  });
});