/**
 * GradPath — MajorsView tests (tasks.json t13). vitest + @testing-library/react,
 * jsdom only — the api module is mocked (no network), per the project infra
 * lesson. Covers: the §4.3 fetch carries the intake context; majors render as
 * ledger rows with CIP codes + category stamps; the three data bars carry the
 * real figures in their role="img" aria-labels (and proportional widths);
 * the dashed budget-threshold line is present with a budget and absent
 * without; the "Fits budget" marker tracks budget_fit; the provenance stamp
 * tells the source story; row activation fires onSelect with the college +
 * major identity; loading/error/empty states; keyboard-operable rows.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within, cleanup } from "@testing-library/react";
import { act } from "react";
import "@testing-library/jest-dom/vitest";
import MajorsView from "./MajorsView";
import type { MajorsPayload } from "./MajorsView";
import { ApiError, majors } from "../api";
import type { CollegeRow, MajorRow } from "../api";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, majors: vi.fn() };
});

const mockedMajors = vi.mocked(majors);

// React 19 act() requires the environment flag; RTL alone doesn't set it.
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

/* --- §4.3 fixture: 2 majors × 2 colleges (t13 spec), one row with missing
   figures to prove the honest-null treatment -------------------------------- */

const FGCU: CollegeRow = {
  college_id: 291823,
  name: "Florida Gulf Coast University",
  city: "Cape Coral",
  state: "FL",
  control: "Public",
  level: "4-year",
  sticker_price: 28604,
  avg_net_price: 14200,
  grad_rate_pct: 82,
  median_debt: 19500,
  median_earnings: 58900,
  budget_fit: true,
};

const TAMPA: CollegeRow = {
  college_id: 291824,
  name: "University of Tampa",
  city: "Tampa",
  state: "FL",
  control: "Private",
  level: "4-year",
  sticker_price: 48320,
  avg_net_price: 31500,
  grad_rate_pct: 61,
  median_debt: 28400,
  median_earnings: 52100,
  budget_fit: false,
};

const PRAIRIE: CollegeRow = {
  college_id: 300992,
  name: "Prairie State College",
  city: null,
  state: null,
  control: null,
  level: null,
  sticker_price: null,
  avg_net_price: null,
  grad_rate_pct: null,
  median_debt: null,
  median_earnings: null,
  budget_fit: null,
};

const PSU: CollegeRow = {
  college_id: 300451,
  name: "Pennsylvania State University",
  city: "University Park",
  state: "PA",
  control: "Public",
  level: "4-year",
  sticker_price: 19060,
  avg_net_price: 18900,
  grad_rate_pct: 84,
  median_debt: 21000,
  median_earnings: 62300,
  budget_fit: true,
};

const MARINE: MajorRow = {
  cip_code: "CIP4108",
  name: "Marine Biology and Marine Science",
  category: "STEM",
  colleges: [FGCU, TAMPA],
};

const BUSINESS: MajorRow = {
  cip_code: "CIP5202",
  name: "Business Administration and Management",
  category: "Business",
  colleges: [PSU, PRAIRIE],
};

const PAYLOAD: MajorsPayload = {
  majors: [MARINE, BUSINESS],
  total: 2,
  provenance: "seeded",
};

const INTAKE = { interests: ["marine biology"], budget_per_year: 20000 };

function renderView(intake?: typeof INTAKE) {
  const onSelect = vi.fn();
  const utils = render(<MajorsView intake={intake} onSelect={onSelect} />);
  return { ...utils, onSelect };
}

/** Render with a resolved payload and wait for the ready state. */
async function renderReady(intake?: typeof INTAKE, payload: MajorsPayload = PAYLOAD) {
  mockedMajors.mockResolvedValue(payload);
  const utils = renderView(intake);
  await screen.findByRole("heading", { name: /marine biology and marine science/i });
  return utils;
}

// vitest runs without globals here, so RTL's auto-cleanup never registers —
// unmount between tests explicitly (one ledger page per test).
afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
  mockedMajors.mockReset();
});

describe("MajorsView", () => {
  it("fetches §4.3 with the intake context (interests + budget) on mount", async () => {
    mockedMajors.mockResolvedValue(PAYLOAD);
    renderView(INTAKE);
    await waitFor(() =>
      expect(mockedMajors).toHaveBeenCalledWith({
        interests: ["marine biology"],
        budget_per_year: 20000,
      }),
    );
  });

  it("fetches the full ledger with no intake context", async () => {
    mockedMajors.mockResolvedValue(PAYLOAD);
    renderView();
    await waitFor(() => expect(mockedMajors).toHaveBeenCalledWith({}));
  });

  it("renders majors as ledger rows: name, mono CIP code, category stamp", async () => {
    await renderReady(INTAKE);
    expect(
      screen.getByRole("heading", { name: /marine biology and marine science/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /business administration and management/i }),
    ).toBeInTheDocument();
    expect(screen.getByText("CIP4108")).toBeInTheDocument();
    expect(screen.getByText("CIP5202")).toBeInTheDocument();
    expect(screen.getByText("STEM")).toBeInTheDocument();
    expect(screen.getByText("Business")).toBeInTheDocument();
    expect(screen.getByText("Florida Gulf Coast University")).toBeInTheDocument();
    expect(screen.getByText("Pennsylvania State University")).toBeInTheDocument();
    // the intake reading echoes as stamps in the ruled context band
    expect(screen.getByText("marine biology")).toBeInTheDocument();
    expect(screen.getByText(/budget · year/i)).toBeInTheDocument();
    expect(screen.getByText("$20,000")).toBeInTheDocument();
  });

  it("bars carry the real figures in role=img aria-labels, with proportional widths", async () => {
    await renderReady(INTAKE);
    // 2 majors × 2 colleges × 3 bars
    expect(screen.getAllByRole("img")).toHaveLength(12);
    expect(
      screen.getByRole("img", { name: /cost: \$14,200 per year, fits a \$20,000 budget/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /earnings.*\$58,900/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /graduation rate: 82%/i }),
    ).toBeInTheDocument();
    // missing figures degrade honestly — never "null"/"NaN"
    expect(
      screen.getByRole("img", { name: /cost: not yet reported/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /graduation rate: not yet reported/i }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(3);
    // the cost bar is proportional to the set max: 14,200 of 31,500
    const costTrack = screen.getByRole("img", {
      name: /cost: \$14,200 per year/i,
    });
    const fill = costTrack.querySelector<HTMLElement>(".bar-fill");
    expect(fill?.style.width).toMatch(/^45\.\d+%$/);
    // the ghost row keeps its track but draws no fill
    const ghostTrack = screen.getByRole("img", {
      name: /graduation rate: not yet reported/i,
    });
    expect(ghostTrack.querySelector(".bar-fill")).toBeNull();
    // figures also stand as visible mono numerals (never inside the bar)
    expect(screen.getByText("$14,200")).toBeInTheDocument();
    expect(screen.getByText("82%")).toBeInTheDocument();
  });

  it("draws the dashed budget-threshold line across cost bars when a budget is given", async () => {
    const { container } = await renderReady(INTAKE);
    // one threshold line per cost bar (shared scale across the whole set)
    expect(container.querySelectorAll(".budget-line")).toHaveLength(4);
    // two colleges fit the $20,000 budget (FGCU $14,200 + PSU $18,900)…
    expect(
      screen.getAllByRole("img", { name: /fits a \$20,000 budget/i }),
    ).toHaveLength(2);
    // …one is over it (Tampa $31,500)
    expect(
      screen.getByRole("img", { name: /over a \$20,000 budget/i }),
    ).toBeInTheDocument();
    // the legend explains the mark in words (never color alone)
    expect(screen.getByText(/budget line on cost bars/i)).toBeInTheDocument();
  });

  it("omits the threshold line and fit markers when no budget was given", async () => {
    const { container } = await renderReady();
    expect(container.querySelectorAll(".budget-line")).toHaveLength(0);
    expect(screen.queryAllByText(/fits budget/i)).toHaveLength(0);
    expect(screen.queryByText(/budget line on cost bars/i)).not.toBeInTheDocument();
    // the ghost reading stamps stand in for the unset filters
    expect(screen.getByText("All interests")).toBeInTheDocument();
    expect(screen.getByText("Any budget")).toBeInTheDocument();
  });

  it("stamps the budget_fit colleges with the Fits-budget marker", async () => {
    await renderReady(INTAKE);
    const fits = screen.getAllByText(/fits budget/i);
    expect(fits).toHaveLength(2); // FGCU + PSU (budget_fit true at $20,000/yr)
    expect(fits[0]).toHaveTextContent("✓"); // worded + glyph, never color alone
  });

  it("stamps the provenance honestly (seeded / cached / live)", async () => {
    await renderReady();
    expect(screen.getByText(/seeded · deterministic/i)).toBeInTheDocument();
  });

  it("reads cached provenance as a Scorecard·Cached stamp", async () => {
    await renderReady(undefined, { ...PAYLOAD, provenance: "cached" });
    expect(screen.getByText(/scorecard · cached/i)).toBeInTheDocument();
  });

  it("reads live provenance as a Scorecard·Live stamp", async () => {
    await renderReady(undefined, { ...PAYLOAD, provenance: "live" });
    expect(screen.getByText(/scorecard · live/i)).toBeInTheDocument();
  });

  it("row activation fires onSelect with the college + major identity; rows are keyboard-operable", async () => {
    const { onSelect } = await renderReady(INTAKE);
    const row = screen.getByRole("button", {
      name: /select florida gulf coast university for marine biology/i,
    });
    fireEvent.click(row);
    expect(onSelect).toHaveBeenCalledWith({
      college_id: 291823,
      cip_code: "CIP4108",
      college_name: "Florida Gulf Coast University",
      major_name: "Marine Biology and Marine Science",
    });
    // keyboard: the row is a real button (Enter/Space activation) and focusable
    row.focus();
    expect(row).toHaveFocus();
    const second = screen.getByRole("button", {
      name: /select prairie state college for business administration/i,
    });
    fireEvent.click(second);
    expect(onSelect).toHaveBeenCalledTimes(2);
    expect(onSelect).toHaveBeenLastCalledWith({
      college_id: 300992,
      cip_code: "CIP5202",
      college_name: "Prairie State College",
      major_name: "Business Administration and Management",
    });
  });

  it("shows the loading state (status + sweep + skeleton ruled rows), then the ledger fills", async () => {
    let resolveImpl: ((value: MajorsPayload) => void) | null = null;
    mockedMajors.mockImplementationOnce(
      () =>
        new Promise<MajorsPayload>((resolve) => {
          resolveImpl = resolve;
        }),
    );
    const { container } = renderView(INTAKE);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent(/ledger · reading/i);
    expect(status).toHaveTextContent(/weighing cost, earnings, and graduation/i);
    expect(container.querySelector(".ledger-sweep-line")).not.toBeNull();
    expect(container.querySelector(".skeleton")).not.toBeNull();
    await act(async () => {
      resolveImpl?.(PAYLOAD);
    });
    expect(
      screen.getByRole("heading", { name: /marine biology and marine science/i }),
    ).toBeInTheDocument();
    expect(container.querySelector(".skeleton")).toBeNull();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("renders the error envelope with the message, and Retry recovers", async () => {
    mockedMajors
      .mockRejectedValueOnce(
        new ApiError("invalid_params", "Budget must be between 500 and 500000.", 422),
      )
      .mockResolvedValueOnce(PAYLOAD);
    renderView(INTAKE);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/budget must be between 500 and 500000/i);
    expect(alert).toHaveTextContent(/invalid params/i); // envelope code, ledger voice
    fireEvent.click(within(alert).getByRole("button", { name: /^retry$/i }));
    expect(
      await screen.findByRole("heading", { name: /marine biology and marine science/i }),
    ).toBeInTheDocument();
    expect(mockedMajors).toHaveBeenCalledTimes(2);
  });

  it("empty state guides a widening search, and the lever re-queries without the intake", async () => {
    const EMPTY: MajorsPayload = { majors: [], total: 0, provenance: "seeded" };
    mockedMajors.mockResolvedValue(EMPTY);
    renderView(INTAKE);
    expect(await screen.findByText(/no majors match/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /browse all majors/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /browse all majors/i }));
    await waitFor(() => expect(mockedMajors).toHaveBeenCalledTimes(2));
    expect(mockedMajors).toHaveBeenLastCalledWith({});
    expect(screen.getByText(/no majors match/i)).toBeInTheDocument();
  });

  it("the context band widens the search from the filter strip", async () => {
    mockedMajors.mockResolvedValue(PAYLOAD);
    renderView(INTAKE);
    await screen.findByRole("heading", { name: /marine biology and marine science/i });
    fireEvent.click(screen.getByRole("button", { name: /widen search/i }));
    await waitFor(() => expect(mockedMajors).toHaveBeenCalledTimes(2));
    expect(mockedMajors).toHaveBeenLastCalledWith({});
    // the widened reading: ghosts replace the stamps, lever stands down
    expect(screen.getByText("All interests")).toBeInTheDocument();
    expect(screen.getByText("Any budget")).toBeInTheDocument();
    expect(screen.queryByText("marine biology")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /widen search/i })).not.toBeInTheDocument();
  });
});