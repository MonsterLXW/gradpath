/**
 * GradPath — SavedPlansView tests (tasks.json t15). vitest +
 * @testing-library/react, jsdom only — the api module is mocked (no
 * network), per the project infra lesson. Fixture: the Journey A step 4
 * shelf — State University vs Community College plus the transfer target
 * and a private option (four rows so the 2–3 compare cap is testable).
 * Covers: the shelf listing as ruled rows (label in the display voice,
 * college + major context, mono figures via lib/format, mono saved date);
 * the loading skeleton; the select-for-compare counter + 3-cap (further
 * checkboxes disabled, worded hints); the compare CTA firing onCompare
 * with the selected ids in shelf order + Clear; inline rename firing
 * PUT (§4.9) with worded validation; delete with confirm-in-UI firing
 * DELETE (§4.10) and the row leaving the shelf; the OPEN callback; the
 * error band + Retry; the empty state + start affordance.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within, cleanup } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import SavedPlansView from "./SavedPlansView";
import type { SavedPlansViewProps, ShelfEntry } from "./SavedPlansView";
import { ApiError, deleteSaved, savedPlans, updateSaved } from "../api";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return {
    ...actual,
    savedPlans: vi.fn(),
    updateSaved: vi.fn(),
    deleteSaved: vi.fn(),
  };
});

const mockedSavedPlans = vi.mocked(savedPlans);
const mockedUpdateSaved = vi.mocked(updateSaved);
const mockedDeleteSaved = vi.mocked(deleteSaved);

// React 19 act() requires the environment flag; RTL alone doesn't set it.
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

/* --- §4.8 fixture: the Journey A shelf — four saved rows -------------------
   State University (56,800 / 0.96x), Community College (24,000 / no debt),
   Transfer Target ASU (62,400 / 1.03x), Private University BU (227,200 /
   3.86x) — the compare trio plus one over the cap. */

const ROWS: ShelfEntry[] = [
  {
    saved_id: "saved-uf",
    plan_id: "plan-uf",
    label: "State University",
    saved_at: "2026-12-18T09:14:00Z",
    plan: {
      college_name: "State University",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 56800,
      debt_load: 13160,
      share_slug: "x7Kp2mQa",
      projected_earnings_6yr: 58900,
      payback_ratio: 0.96,
    },
  },
  {
    saved_id: "saved-cc",
    plan_id: "plan-cc",
    label: "Community College",
    saved_at: "2026-12-19T10:02:00Z",
    plan: {
      college_name: "Community College of Denver",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 24000,
      debt_load: 0,
      share_slug: "q2Vb8nRt",
      projected_earnings_6yr: 54600,
      payback_ratio: 0.44,
    },
  },
  {
    saved_id: "saved-asu",
    plan_id: "plan-asu",
    label: "Transfer Target",
    saved_at: "2026-12-20T11:45:00Z",
    plan: {
      college_name: "Arizona State University Tempe",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 62400,
      debt_load: 30400,
      share_slug: "t8Yz3wQv",
      projected_earnings_6yr: 60800,
      payback_ratio: 1.03,
    },
  },
  {
    saved_id: "saved-bu",
    plan_id: "plan-bu",
    label: "Private University",
    saved_at: "2026-12-21T12:30:00Z",
    plan: {
      college_name: "Boston University",
      major_name: "Marine Biology and Marine Science",
      four_year_total_cost: 227200,
      debt_load: 147200,
      share_slug: "m4Xk9pLs",
      projected_earnings_6yr: 58900,
      payback_ratio: 3.86,
    },
  },
];

function renderShelf(props: Partial<SavedPlansViewProps> = {}) {
  const onOpen = vi.fn();
  const onCompare = vi.fn();
  const utils = render(
    <SavedPlansView onOpen={onOpen} onCompare={onCompare} {...props} />,
  );
  return { ...utils, onOpen, onCompare };
}

// vitest runs without globals here, so RTL's auto-cleanup never registers —
// unmount between tests explicitly (one ledger page per test).
afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
});

describe("SavedPlansView", () => {
  it("lists the shelf as ruled rows: display-voice label, context, mono figures, mono date", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    renderShelf();
    // the view band keeps its editorial marker + focusable title
    expect(
      screen.getByRole("heading", { name: /the shelf/i, level: 1 }),
    ).toHaveAttribute("tabindex", "-1");
    expect(screen.getByText(/04/)).toBeInTheDocument(); // marker number
    // rows: label in the display voice (h2), college + major beneath
    expect(
      await screen.findByRole("heading", { name: "State University", level: 2 }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Community College", level: 2 }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/arizona state university tempe · marine biology and marine science/i),
    ).toBeInTheDocument();
    // key figures via lib/format: 4-yr total, debt load, payback — mono
    expect(screen.getByText("$56,800")).toBeInTheDocument();
    expect(screen.getByText("$24,000")).toBeInTheDocument();
    expect(screen.getByText("$13,160")).toBeInTheDocument();
    expect(screen.getByText("0.96x")).toBeInTheDocument();
    expect(screen.getByText("0.44x")).toBeInTheDocument();
    // the saved date in mono-sm (date part of the ISO stamp)
    expect(screen.getByText("2026-12-18")).toBeInTheDocument();
    expect(screen.getByText("2026-12-21")).toBeInTheDocument();
    // worded row actions — never icon-only
    expect(
      screen.getByRole("button", { name: /open state university/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /rename state university/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /delete state university/i }),
    ).toBeInTheDocument();
  });

  it("loading: ledger-voice skeleton + sweep, then the rows arrive", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    renderShelf();
    // synchronous right after render: the loading band stands
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.getByText(/ledger · filing/i)).toBeInTheDocument();
    expect(screen.getByText(/opening the shelf/i)).toBeInTheDocument();
    // then §4.8 resolves and the shelf files
    expect(
      await screen.findByRole("heading", { name: "State University", level: 2 }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("select-for-compare: counter tracks 2–3, the cap disables further marks, hints stay worded", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    renderShelf();
    await screen.findByRole("heading", { name: "State University", level: 2 });
    // the tray is down until a mark is placed
    expect(screen.queryByText(/of 3 selected/i)).not.toBeInTheDocument();
    // one selected: counter + disabled CTA + "one more" hint
    fireEvent.click(
      screen.getByLabelText(/select state university for compare/i),
    );
    expect(screen.getByLabelText(/select state university for compare/i)).toBeChecked();
    expect(screen.getByText(/compare ·/i)).toHaveTextContent(/1 of 3 selected/i);
    expect(
      screen.getByRole("button", { name: /compare selected \(1\)/i }),
    ).toBeDisabled();
    expect(screen.getByText(/one more — a comparison needs at least two plans/i)).toBeInTheDocument();
    // two selected: CTA enables
    fireEvent.click(
      screen.getByLabelText(/select community college for compare/i),
    );
    expect(screen.getByText(/compare ·/i)).toHaveTextContent(/2 of 3 selected/i);
    expect(
      screen.getByRole("button", { name: /compare selected \(2\)/i }),
    ).toBeEnabled();
    expect(screen.getByText(/ready — two plans make a decision row/i)).toBeInTheDocument();
    // three selected: the cap — the fourth mark disables, hint says so
    fireEvent.click(screen.getByLabelText(/select transfer target for compare/i));
    expect(screen.getByText(/compare ·/i)).toHaveTextContent(/3 of 3 selected/i);
    expect(screen.getByLabelText(/select private university for compare/i)).toBeDisabled();
    expect(
      screen.getByText(/shelf limit — three plans is the ledger's compare row/i),
    ).toBeInTheDocument();
  });

  it("compare CTA fires onCompare with the selected ids in shelf order; Clear resets the selection", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    const { onCompare } = renderShelf();
    await screen.findByRole("heading", { name: "State University", level: 2 });
    fireEvent.click(screen.getByLabelText(/select state university for compare/i));
    fireEvent.click(screen.getByLabelText(/select community college for compare/i));
    fireEvent.click(
      screen.getByRole("button", { name: /compare selected \(2\)/i }),
    );
    expect(onCompare).toHaveBeenCalledWith(["saved-uf", "saved-cc"]);
    // Clear drops every mark (tray + checked boxes reset)
    fireEvent.click(screen.getByRole("button", { name: /^clear$/i }));
    expect(screen.queryByText(/of 3 selected/i)).not.toBeInTheDocument();
    expect(
      screen.getByLabelText(/select state university for compare/i),
    ).not.toBeChecked();
  });

  it("rename fires PUT §4.9 with the trimmed label and re-files the row", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    mockedUpdateSaved.mockResolvedValue({
      saved_id: "saved-uf",
      plan_id: "plan-uf",
      label: "UF · Marine Bio",
      saved_at: "2026-12-18T09:14:00Z",
    });
    renderShelf();
    await screen.findByRole("heading", { name: "State University", level: 2 });
    // inline edit: the label becomes an input with the mono counter + cap
    fireEvent.click(screen.getByRole("button", { name: /rename state university/i }));
    const input = screen.getByLabelText(/shelf label/i);
    expect(input).toHaveValue("State University");
    expect(input).toHaveAttribute("maxlength", "80");
    // mono character counter (the .num spans split text nodes — assert the
    // edit block's full text: "16 of 80" for the 16-char default label)
    expect(input.closest(".shelf-edit")!).toHaveTextContent(/16 of 80/);
    fireEvent.change(input, { target: { value: "  UF · Marine Bio  " } });
    fireEvent.click(screen.getByRole("button", { name: /save label/i }));
    await waitFor(() =>
      expect(mockedUpdateSaved).toHaveBeenCalledWith("saved-uf", "UF · Marine Bio"),
    );
    // the row re-files under the new label; the editor closes
    expect(
      await screen.findByRole("heading", { name: "UF · Marine Bio", level: 2 }),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/shelf label/i)).not.toBeInTheDocument();
  });

  it("rename validation: an emptied label is worded back, no PUT fires", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    renderShelf();
    await screen.findByRole("heading", { name: "State University", level: 2 });
    fireEvent.click(screen.getByRole("button", { name: /rename state university/i }));
    fireEvent.change(screen.getByLabelText(/shelf label/i), {
      target: { value: "   " },
    });
    fireEvent.click(screen.getByRole("button", { name: /save label/i }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/give the shelf row a label/i);
    expect(mockedUpdateSaved).not.toHaveBeenCalled();
    // a real label then saves
    fireEvent.change(screen.getByLabelText(/shelf label/i), {
      target: { value: "Community College" },
    });
    fireEvent.click(screen.getByRole("button", { name: /save label/i }));
    await waitFor(() =>
      expect(mockedUpdateSaved).toHaveBeenCalledWith("saved-uf", "Community College"),
    );
  });

  it("delete: confirm-in-UI (never window.confirm), DELETE §4.10 fires, the row leaves the shelf", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    mockedDeleteSaved.mockResolvedValue(undefined);
    renderShelf();
    await screen.findByRole("heading", { name: "Community College", level: 2 });
    // Delete opens the in-row confirmation — worded, with Keep as the escape
    fireEvent.click(screen.getByRole("button", { name: /delete community college/i }));
    const confirm = screen.getByRole("group", {
      name: /remove community college from the shelf/i,
    });
    expect(within(confirm).getByText(/remove community college from the shelf\?/i)).toBeInTheDocument();
    // Keep backs out without firing anything
    fireEvent.click(within(confirm).getByRole("button", { name: /^keep$/i }));
    expect(mockedDeleteSaved).not.toHaveBeenCalled();
    expect(
      screen.getByRole("heading", { name: "Community College", level: 2 }),
    ).toBeInTheDocument();
    // Delete again → Remove fires §4.10 and the row leaves the shelf
    fireEvent.click(screen.getByRole("button", { name: /delete community college/i }));
    fireEvent.click(
      within(screen.getByRole("group", { name: /remove community college from the shelf/i })).getByRole("button", {
        name: /^remove$/i,
      }),
    );
    await waitFor(() =>
      expect(mockedDeleteSaved).toHaveBeenCalledWith("saved-cc"),
    );
    await waitFor(() =>
      expect(
        screen.queryByRole("heading", { name: "Community College", level: 2 }),
      ).not.toBeInTheDocument(),
    );
  });

  it("OPEN fires onOpen with the full shelf entry", async () => {
    mockedSavedPlans.mockResolvedValue(ROWS);
    const { onOpen } = renderShelf();
    await screen.findByRole("heading", { name: "State University", level: 2 });
    fireEvent.click(screen.getByRole("button", { name: /open state university/i }));
    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onOpen).toHaveBeenCalledWith(
      expect.objectContaining({
        saved_id: "saved-uf",
        label: "State University",
      }),
    );
  });

  it("error: the envelope reads in the ledger voice, Retry re-files the shelf", async () => {
    mockedSavedPlans
      .mockRejectedValueOnce(
        new ApiError(
          "network_unreachable",
          "Could not reach the GradPath API — is the backend running on port 8301?",
          0,
        ),
      )
      .mockResolvedValue(ROWS);
    renderShelf();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/network unreachable/i);
    expect(alert).toHaveTextContent(/could not reach the gradpath api/i);
    fireEvent.click(within(alert).getByRole("button", { name: /^retry$/i }));
    expect(
      await screen.findByRole("heading", { name: "State University", level: 2 }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("empty: ruled blank shelf with ghost guidance + the start affordance", async () => {
    mockedSavedPlans.mockResolvedValue([]);
    const { onOpen } = renderShelf();
    expect(await screen.findByText(/no plans saved yet — generate one from intake/i)).toBeInTheDocument();
    expect(screen.getByText(/every saved plan files here as a ruled row/i)).toBeInTheDocument();
    // no rows, no tray — just the guidance + the accent action
    expect(screen.queryByRole("list", { name: /saved plans/i })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /start a plan/i }));
    expect(onOpen).toHaveBeenCalledWith(null);
  });
});