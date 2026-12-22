/**
 * GradPath — CompareView tests (tasks.json t15). vitest +
 * @testing-library/react, jsdom only — the api module is mocked (no
 * network), per the project infra lesson. Fixture: the Journey A step 4
 * comparison — State University vs Community College (+ the settled
 * delta fields as positive magnitudes: best_cost_amount 8,400 /
 * best_earnings_amount 4,300 / debt_spread 4,760 / best_cost_savings_pct
 * 14.8). Covers: the ids fetch path (GET §4.11) rendering the semantic
 * table (column/row headers, mono figures, Best-cost / Best-earnings
 * stamps on tinted cells), the deltas band (signed ledger entries worded
 * as savings/spread — never color alone), the deterministic summary line
 * under its Zero-AI stamp, the explain opt-in (toggle fires §4.12 with
 * the compare payload; AI · Live vs Template · Fallback stamps; inline
 * explain block revealed without a second call), the inline-plans POST
 * path (fetch stubbed; body carries plans + explain:true), the loading
 * skeleton, the 422 need_two_to_three_plans error band + Retry, the
 * <2-plans constraint band, and the >3 truncation note.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within, cleanup, act } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import CompareView from "./CompareView";
import type { CompareViewProps } from "./CompareView";
import type { ComparePayload } from "./CompareView";
import type { PlanObject } from "./PlanCard";
import { ApiError, compare, explain } from "../api";
import type { ExplainResponse } from "../api";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, compare: vi.fn(), explain: vi.fn() };
});

const mockedCompare = vi.mocked(compare);
const mockedExplain = vi.mocked(explain);

// React 19 act() requires the environment flag; RTL alone doesn't set it.
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

/* --- §4.11 fixture: the Journey A comparison — two plans, exact deltas -----
   costs 56,800 (State U) vs 48,400 (Community College) → best_cost gap
   8,400 (14.8% of the priciest); earnings 58,900 vs 54,600 → best
   earnings gap 4,300 (State U); debt 13,160 vs 8,400 → spread 4,760. */

const COMPARE: ComparePayload = {
  plans: [
    {
      saved_id: "saved-uf",
      label: "State University",
      college_name: "State University",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 56800,
      projected_earnings_6yr: 58900,
      debt_load: 13160,
      payback_ratio: 0.96,
    },
    {
      saved_id: "saved-cc",
      label: "Community College",
      college_name: "Community College of Denver",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 48400,
      projected_earnings_6yr: 54600,
      debt_load: 8400,
      payback_ratio: 0.89,
    },
  ],
  deltas: {
    best_cost_saved_id: "saved-cc",
    best_cost_amount: 8400,
    best_earnings_saved_id: "saved-uf",
    best_earnings_amount: 4300,
    debt_spread: 4760,
    best_cost_savings_pct: 14.8,
  },
  summary:
    "Community College of Denver comes in $8,400 cheaper over four years, while State University projects $4,300 more in six-year earnings; the debt spread is $4,760.",
};

/* --- PlanObject fixtures for the inline-plans POST path -------------------- */

const UF_PLAN: PlanObject = {
  plan_id: "plan-uf",
  share_slug: "x7Kp2mQa",
  college_id: 291823,
  cip_code: "CIP4108",
  college_name: "State University",
  major_name: "Marine Biology and Marine Science",
  source: "gradbuddy_live",
  line_items: [],
  four_year_total_cost: 56800,
  projected_earnings_6yr: 58900,
  debt_load: 13160,
  payback_ratio: 0.96,
  llm_used: true,
};

const CC_PLAN: PlanObject = {
  plan_id: "plan-cc",
  share_slug: "q2Vb8nRt",
  college_id: 291824,
  cip_code: "CIP4108",
  college_name: "Community College of Denver",
  major_name: "Marine Biology and Marine Science",
  source: "gradbuddy_cached",
  line_items: [],
  four_year_total_cost: 48400,
  projected_earnings_6yr: 54600,
  debt_load: 8400,
  payback_ratio: 0.89,
  llm_used: false,
};

function renderCompare(props: Partial<CompareViewProps> = {}) {
  const onBack = vi.fn();
  const utils = render(<CompareView onBack={onBack} {...props} />);
  return { ...utils, onBack };
}

// vitest runs without globals here, so RTL's auto-cleanup never registers —
// unmount between tests explicitly (one ledger page per test).
afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

describe("CompareView", () => {
  it("fetches by ids and renders the decision table: plan columns, mono figures, best stamps", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    // §4.11 GET by ids
    await waitFor(() =>
      expect(mockedCompare).toHaveBeenCalledWith({
        ids: ["saved-uf", "saved-cc"],
      }),
    );
    // the view band: editorial marker + focusable title + selection counter
    expect(
      screen.getByRole("heading", { name: /the decision surface/i, level: 1 }),
    ).toHaveAttribute("tabindex", "-1");
    expect(screen.getByText(/compare ·/i)).toHaveTextContent(/2 of 3 plans/i);
    // a true semantic table: plan column headers + metric row headers
    expect(
      screen.getByRole("columnheader", { name: /state university/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("columnheader", { name: /community college/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("rowheader", { name: /four-year total/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("rowheader", { name: /projected earnings · 6-yr/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: /debt load/i })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: /payback ratio/i })).toBeInTheDocument();
    // the four figures per plan, mono via lib/format
    expect(screen.getByText("$56,800")).toBeInTheDocument();
    expect(screen.getByText("$48,400")).toBeInTheDocument();
    expect(screen.getByText("$58,900")).toBeInTheDocument();
    expect(screen.getByText("$54,600")).toBeInTheDocument();
    expect(screen.getByText("$13,160")).toBeInTheDocument();
    expect(screen.getByText("$8,400")).toBeInTheDocument();
    expect(screen.getByText("0.96x")).toBeInTheDocument();
    expect(screen.getByText("0.89x")).toBeInTheDocument();
    // best cells: tinted ground on the CELL + small-caps stamps (worded,
    // not color-alone) — the figures sit in spans, the class rides the td
    expect(screen.getByText("$48,400").closest("td")).toHaveClass("compare-best");
    expect(screen.getByText("$58,900").closest("td")).toHaveClass("compare-best");
    expect(screen.getByText("Best cost")).toBeInTheDocument();
    expect(screen.getByText("Best earnings")).toBeInTheDocument();
    // every weighed line marks its winner (r2 #1): debt + payback too
    expect(screen.getByText("Lightest debt")).toBeInTheDocument();
    expect(screen.getByText("Fastest payback")).toBeInTheDocument();
  });

  it("marks an all-equal line as a neutral tie and words the zero gap", async () => {
    const TIE_COMPARE: ComparePayload = {
      ...COMPARE,
      plans: COMPARE.plans.map((p) => ({ ...p, debt_load: 0 })),
      deltas: { ...COMPARE.deltas, debt_spread: 0 },
    };
    mockedCompare.mockResolvedValue(TIE_COMPARE);
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    // both debt cells carry the neutral tie stamp (not a winner tint)
    expect(screen.getAllByText("Tie")).toHaveLength(2);
    // the zero debt spread reads as a finding, not a formatting artifact
    expect(
      screen.getByText(/carry equal debt load — the spread is \$0/i),
    ).toBeInTheDocument();
    // cost/earnings still mark winners alongside the tie line
    expect(screen.getByText("Best cost")).toBeInTheDocument();
  });

  it("loading: ruled-cell skeleton + sweep while §4.11 is in flight", async () => {
    let resolveCompare!: (value: ComparePayload) => void;
    mockedCompare.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveCompare = resolve;
        }),
    );
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.getByText(/ledger · comparing/i)).toBeInTheDocument();
    expect(screen.getByText(/weighing/i)).toBeInTheDocument();
    await act(async () => {
      resolveCompare(COMPARE);
    });
    expect(
      await screen.findByRole("columnheader", { name: /state university/i }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("renders the deltas band: signed ledger entries worded as savings/spread, never color alone", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    // the gaps section stands under the table (region landmark)
    const gaps = screen.getByRole("region", { name: /the gaps/i });
    expect(gaps).toBeInTheDocument();
    // positive magnitudes as signed figures (+ carries direction in words)
    expect(screen.getByText("+$8,400")).toBeInTheDocument(); // cost gap
    expect(screen.getByText("+$4,300")).toBeInTheDocument(); // earnings gap
    // the spread figure (selector-scoped: the worded note echoes the amount)
    expect(
      screen.getByText("$4,760", { selector: ".delta-figure" }),
    ).toBeInTheDocument();
    // the worded entries name the best plans and the magnitudes (scoped to
    // the gaps region — the summary line echoes the same figures)
    expect(
      within(gaps).getByText(/community college comes in \$8,400 under the priciest plan over four years/i),
    ).toBeInTheDocument();
    expect(
      within(gaps).getByText(/state university projects \$4,300 more in six-year earnings/i),
    ).toBeInTheDocument();
    expect(within(gaps).getByText(/debt load spans/i)).toHaveTextContent(/\$4,760/);
    // the settled savings-percentage field rides the cost entry when present
    expect(
      within(gaps).getByText(/comes in \$8,400 under the priciest/i),
    ).toHaveTextContent(/14\.8% saving/i);
  });

  it("renders the deterministic summary line in the display voice under its Zero-AI stamp", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    expect(screen.getByText(/the ledger's read/i)).toBeInTheDocument();
    expect(screen.getByText(/zero-ai · deterministic/i)).toBeInTheDocument();
    expect(
      screen.getByText(/community college of denver comes in \$8,400 cheaper over four years/i),
    ).toBeInTheDocument();
  });

  it("explain opt-in: the toggle fires §4.12 with the compare payload; sentences carry the AI · Live stamp", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    let resolveExplain!: (value: { sentences: string[]; llm_used: boolean; fallback: boolean }) => void;
    mockedExplain.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveExplain = resolve;
        }),
    );
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    // opt-in: nothing fires until the toggle is pressed
    const toggle = screen.getByRole("button", { name: /explain the tradeoffs/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(mockedExplain).not.toHaveBeenCalled();
    fireEvent.click(toggle);
    // in-flight: ledger-voice status + sweep
    expect(screen.getByText(/ledger · explaining/i)).toBeInTheDocument();
    expect(screen.getByText(/weighing the tradeoffs/i)).toBeInTheDocument();
    // the call carries context + the §4.11 payload
    await waitFor(() =>
      expect(mockedExplain).toHaveBeenCalledWith({
        context: "compare",
        payload: expect.objectContaining({
          plans: COMPARE.plans,
          deltas: expect.objectContaining({ best_cost_amount: 8400 }),
          summary: COMPARE.summary,
        }),
      }),
    );
    await act(async () => {
      resolveExplain({
        sentences: [
          "Community College comes in $8,400 under State University over four years — a 14.8% saving.",
          "State University projects $4,300 more in six-year earnings, so the payback gap favors the university.",
        ],
        llm_used: true,
        fallback: false,
      });
    });
    // the verdict band: italic-voice sentences under the honesty stamp
    expect(
      await screen.findByText(/a 14\.8% saving\./i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/the payback gap favors the university/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/ai · live/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /hide the tradeoffs/i })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("explain fallback: llm_used false (or fallback flagged) reads Template · Fallback", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    mockedExplain.mockResolvedValue({
      sentences: [
        "Option A costs $8,400 less over four years; Option B projects $4,300 more in earnings.",
      ],
      llm_used: false,
    });
    const { unmount } = renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    fireEvent.click(screen.getByRole("button", { name: /explain the tradeoffs/i }));
    expect(
      await screen.findByText(/option a costs \$8,400 less over four years/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/template · fallback/i)).toBeInTheDocument();
    expect(screen.queryByText(/ai · live/i)).not.toBeInTheDocument();
    unmount();
    // llm_used true BUT fallback flagged: still the honest template stamp
    // (the settled contract carries `fallback`; the typed client predates
    // it — cast the literal, the component reads it defensively)
    mockedExplain.mockResolvedValue({
      sentences: ["Template sentence with $8,400 grounded."],
      llm_used: true,
      fallback: true,
    } as ExplainResponse);
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    fireEvent.click(screen.getByRole("button", { name: /explain the tradeoffs/i }));
    expect(
      await screen.findByText(/template sentence with \$8,400 grounded/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/template · fallback/i)).toBeInTheDocument();
  });

  it("explain opt-in reveals an inline explain block from the compare response (no second call)", async () => {
    const COMPARE_WITH_INLINE_EXPLAIN: ComparePayload = {
      ...COMPARE,
      explain: {
        sentences: ["Community College comes in $8,400 cheaper over four years."],
        llm_used: false,
      },
    };
    mockedCompare.mockResolvedValue(COMPARE_WITH_INLINE_EXPLAIN);
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    fireEvent.click(screen.getByRole("button", { name: /explain the tradeoffs/i }));
    // the verdict band reveals the inline block — scoped to the explain
    // region (the summary line echoes the same figure wording)
    const explainRegion = screen.getByRole("region", { name: /the tradeoffs/i });
    expect(
      await within(explainRegion).findByText(/comes in \$8,400 cheaper/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/template · fallback/i)).toBeInTheDocument();
    expect(mockedExplain).not.toHaveBeenCalled();
  });

  it("inline-plans path: POSTs /api/compare with planner-shaped plans + explain:true", async () => {
    const mockedFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 201,
      text: () => Promise.resolve(JSON.stringify(COMPARE)),
    });
    vi.stubGlobal("fetch", mockedFetch);
    renderCompare({ plans: [UF_PLAN, CC_PLAN] });
    await waitFor(() => expect(mockedFetch).toHaveBeenCalledTimes(1));
    const [url, init] = mockedFetch.mock.calls[0] as unknown as [
      string,
      RequestInit,
    ];
    expect(url).toBe("/api/compare");
    expect(init.method).toBe("POST");
    const body = JSON.parse(String(init.body)) as {
      plans: Array<Record<string, unknown>>;
      explain: boolean;
    };
    expect(body.explain).toBe(true);
    expect(body.plans).toHaveLength(2);
    expect(body.plans[0]).toMatchObject({
      label: "State University",
      college_name: "State University",
      four_year_total_cost: 56800,
      projected_earnings_6yr: 58900,
      debt_load: 13160,
      payback_ratio: 0.96,
    });
    expect(body.plans[1]).toMatchObject({
      label: "Community College of Denver",
      college_name: "Community College of Denver",
      four_year_total_cost: 48400,
    });
    // the table still renders from the POSTed comparison
    expect(
      await screen.findByRole("columnheader", { name: /state university/i }),
    ).toBeInTheDocument();
    expect(screen.getByText("+$8,400")).toBeInTheDocument();
  });

  it("error: 422 need_two_to_three_plans reads in the ledger voice, Retry re-weighs", async () => {
    mockedCompare
      .mockRejectedValueOnce(
        new ApiError(
          "need_two_to_three_plans",
          "Provide between two and three saved plan ids to compare.",
          422,
        ),
      )
      .mockResolvedValue(COMPARE);
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/need two to three plans/i);
    expect(alert).toHaveTextContent(/provide between two and three saved plan ids/i);
    fireEvent.click(within(alert).getByRole("button", { name: /^retry$/i }));
    await waitFor(() => expect(mockedCompare).toHaveBeenCalledTimes(2));
    expect(
      await screen.findByRole("columnheader", { name: /state university/i }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("explain error inside the panel: worded band + Retry recovers the sentences", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    mockedExplain
      .mockRejectedValueOnce(
        new ApiError("invalid_payload", "The explain payload failed validation.", 422),
      )
      .mockResolvedValue({
        sentences: ["Community College saves $8,400 over four years against State University."],
        llm_used: false,
      });
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    fireEvent.click(screen.getByRole("button", { name: /explain the tradeoffs/i }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/invalid payload/i);
    expect(alert).toHaveTextContent(/the explain payload failed validation/i);
    fireEvent.click(within(alert).getByRole("button", { name: /^retry$/i }));
    expect(
      await screen.findByText(/saves \$8,400 over four years/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/template · fallback/i)).toBeInTheDocument();
  });

  it("empty: the 2–3 constraint band with the accent back-to-shelf action, no fetch", () => {
    const { onBack } = renderCompare({});
    expect(screen.getByText(/select at least two plans/i)).toBeInTheDocument();
    expect(
      screen.getByText(/a comparison holds two to three plans/i),
    ).toBeInTheDocument();
    expect(mockedCompare).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /back to the shelf/i }));
    expect(onBack).toHaveBeenCalledTimes(1);
  });

  it("under the floor: a single id still surfaces the constraint band, no fetch", () => {
    renderCompare({ ids: ["saved-uf"] });
    expect(
      screen.getByText(/a comparison holds two to three plans/i),
    ).toBeInTheDocument();
    expect(mockedCompare).not.toHaveBeenCalled();
  });

  it("over the cap: four ids truncate to three with a worded note", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    renderCompare({ ids: ["saved-uf", "saved-cc", "saved-asu", "saved-bu"] });
    await waitFor(() =>
      expect(mockedCompare).toHaveBeenCalledWith({
        ids: ["saved-uf", "saved-cc", "saved-asu"],
      }),
    );
    expect(screen.getByText(/the ledger weighs up to/i)).toHaveTextContent(/3 plans/);
    expect(screen.getByText(/the first three are compared/i)).toBeInTheDocument();
  });

  it("anchors the corner cell and previews the tradeoffs deterministically while collapsed", async () => {
    mockedCompare.mockResolvedValue(COMPARE);
    mockedExplain.mockResolvedValue({
      sentences: ["Community College saves $8,400 over four years."],
      llm_used: false,
    });
    renderCompare({ ids: ["saved-uf", "saved-cc"] });
    await screen.findByRole("columnheader", { name: /state university/i });
    // the corner cell carries a job: a mono micro-caption naming the four lines
    expect(
      screen.getByText(/cost · earnings · debt · payback/i),
    ).toBeInTheDocument();
    // idle teaser: the deterministic one-line preview names both headline
    // winners while the band is collapsed (never an empty click-target)
    expect(
      screen.getByText(
        /cost favors community college; earnings favor state university/i,
      ),
    ).toBeInTheDocument();
    // expanding swaps the teaser for the full read
    fireEvent.click(screen.getByRole("button", { name: /explain the tradeoffs/i }));
    expect(
      screen.queryByText(/cost favors community college/i),
    ).not.toBeInTheDocument();
  });
});