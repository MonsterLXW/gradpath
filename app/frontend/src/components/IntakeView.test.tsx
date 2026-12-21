/**
 * GradPath — IntakeView tests (tasks.json t12). vitest + @testing-library/react,
 * jsdom only — the api module is mocked (no network, no browser), per the
 * project infra lesson. Covers: both paths render, chat/form submit payloads,
 * budget validation (1000–200000 or empty), interests cap of 8, error envelope
 * + Retry, loading state (status + sweep + WORKING… swap), success echo.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within, cleanup } from "@testing-library/react";
import { act } from "react";
import "@testing-library/jest-dom/vitest";
import IntakeView from "./IntakeView";
import { ApiError, intake } from "../api";
import type { IntakeResult } from "../api";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, intake: vi.fn() };
});

const mockedIntake = vi.mocked(intake);

// React 19 act() requires the environment flag; RTL alone doesn't set it.
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

const CHAT_RESULT: IntakeResult = {
  mode: "chat",
  interests: ["marine biology", "environment"],
  budget_per_year: 20000,
  preferences: ["low cost"],
  llm_used: true,
  fallback: false,
};

const FORM_RESULT: IntakeResult = {
  mode: "form",
  interests: ["Health", "Business"],
  budget_per_year: 20000,
  preferences: ["Low cost"],
  llm_used: false,
  fallback: false,
};

const SENTENCE = "I like marine biology and I can spend about $20k a year.";

function renderView(onIntake = vi.fn()) {
  const utils = render(<IntakeView onIntake={onIntake} />);
  return { ...utils, onIntake };
}

function fillFormTab() {
  fireEvent.click(screen.getByRole("tab", { name: /fill it/i }));
}

// vitest runs without globals here, so RTL's auto-cleanup never registers —
// unmount between tests explicitly (one ledger page per test).
afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
  mockedIntake.mockReset();
});

describe("IntakeView", () => {
  it("opens on the chat path with the ghost-prompt writing line", () => {
    renderView();
    expect(screen.getByRole("tab", { name: /say it/i })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("textbox")).toHaveAttribute(
      "placeholder",
      SENTENCE,
    );
    expect(screen.getByText(/the ledger will extract/i)).toBeInTheDocument();
    // form-only fields are absent until the path is switched
    expect(screen.queryByLabelText(/budget/i)).not.toBeInTheDocument();
  });

  it("chat submit calls api.intake with mode chat and hands the result to the shell", async () => {
    mockedIntake.mockResolvedValue(CHAT_RESULT);
    const { onIntake } = renderView();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: SENTENCE } });
    fireEvent.click(screen.getByRole("button", { name: /^enter$/i }));
    await waitFor(() =>
      expect(mockedIntake).toHaveBeenCalledWith({ mode: "chat", text: SENTENCE }),
    );
    await waitFor(() => expect(onIntake).toHaveBeenCalledWith(CHAT_RESULT));
    // success echo: the sentence became the first ledger entry
    const echo = await screen.findByRole("region", { name: /we heard you/i });
    expect(within(echo).getByText(SENTENCE)).toBeInTheDocument();
    expect(within(echo).getByText("$20,000")).toBeInTheDocument();
    expect(within(echo).getByText(/ai · live/i)).toBeInTheDocument();
  });

  it("chat validation: an empty sentence blocks submit with a worded error", () => {
    renderView();
    fireEvent.click(screen.getByRole("button", { name: /^enter$/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/one sentence/i);
    expect(mockedIntake).not.toHaveBeenCalled();
  });

  it("form submit sends mode form with interests, budget figure, and preferences", async () => {
    mockedIntake.mockResolvedValue(FORM_RESULT);
    const { onIntake } = renderView();
    fillFormTab();
    expect(screen.getByRole("tabpanel")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Health" }));
    fireEvent.click(screen.getByRole("button", { name: "Business" }));
    fireEvent.change(screen.getByLabelText(/budget/i), {
      target: { value: "20000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Low cost" }));
    fireEvent.click(screen.getByRole("button", { name: /^generate$/i }));
    await waitFor(() =>
      expect(mockedIntake).toHaveBeenCalledWith({
        mode: "form",
        interests: ["Health", "Business"],
        budget_per_year: 20000,
        preferences: ["Low cost"],
      }),
    );
    await waitFor(() => expect(onIntake).toHaveBeenCalledWith(FORM_RESULT));
  });

  it("form validation: interests required, budget range enforced, then submits", async () => {
    mockedIntake.mockResolvedValue(FORM_RESULT);
    renderView();
    fillFormTab();
    // empty form -> worded inline error, no call
    fireEvent.click(screen.getByRole("button", { name: /^generate$/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/at least one interest/i);
    expect(mockedIntake).not.toHaveBeenCalled();
    // budget out of range -> worded inline error, no call
    fireEvent.click(screen.getByRole("button", { name: "STEM" }));
    fireEvent.change(screen.getByLabelText(/budget/i), { target: { value: "500" } });
    fireEvent.click(screen.getByRole("button", { name: /^generate$/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/1,000 to 200,000/i);
    expect(mockedIntake).not.toHaveBeenCalled();
    // fixed budget -> submits
    fireEvent.change(screen.getByLabelText(/budget/i), { target: { value: "50000" } });
    fireEvent.click(screen.getByRole("button", { name: /^generate$/i }));
    await waitFor(() =>
      expect(mockedIntake).toHaveBeenCalledWith({
        mode: "form",
        interests: ["STEM"],
        budget_per_year: 50000,
        preferences: [],
      }),
    );
  });

  it("budget may be left blank — submits null", async () => {
    mockedIntake.mockResolvedValue({
      ...FORM_RESULT,
      mode: "form",
      interests: ["Arts"],
      budget_per_year: null,
      preferences: [],
    });
    renderView();
    fillFormTab();
    fireEvent.click(screen.getByRole("button", { name: "Arts" }));
    fireEvent.click(screen.getByRole("button", { name: /^generate$/i }));
    await waitFor(() =>
      expect(mockedIntake).toHaveBeenCalledWith({
        mode: "form",
        interests: ["Arts"],
        budget_per_year: null,
        preferences: [],
      }),
    );
  });

  it("caps interests at 8 — chips and free-text both count against the cap", () => {
    renderView();
    fillFormTab();
    for (const category of [
      "STEM",
      "Health",
      "Business",
      "Arts",
      "Education",
      "Social Science",
      "Humanities",
      "Trades",
    ]) {
      fireEvent.click(screen.getByRole("button", { name: category }));
    }
    const list = screen.getByRole("list", { name: /interests entered/i });
    expect(within(list).getAllByRole("listitem")).toHaveLength(8);
    // a 9th interest is blocked with a worded message
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Robotics" } });
    fireEvent.click(screen.getByRole("button", { name: /^add$/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/up to 8/i);
    expect(within(list).getAllByRole("listitem")).toHaveLength(8);
  });

  it("renders the error envelope with the message, and Retry recovers", async () => {
    mockedIntake
      .mockRejectedValueOnce(
        new ApiError("invalid_intake", "Intake text exceeds 500 characters.", 422),
      )
      .mockResolvedValueOnce(CHAT_RESULT);
    const { onIntake } = renderView();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: SENTENCE } });
    fireEvent.click(screen.getByRole("button", { name: /^enter$/i }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/intake text exceeds 500 characters/i);
    expect(alert).toHaveTextContent(/invalid intake/i); // envelope code, ledger voice
    // retry re-submits the same request and succeeds
    fireEvent.click(within(alert).getByRole("button", { name: /^retry$/i }));
    await waitFor(() => expect(onIntake).toHaveBeenCalledWith(CHAT_RESULT));
    expect(
      await screen.findByRole("region", { name: /we heard you/i }),
    ).toBeInTheDocument();
  });

  it("shows the loading state during fetch, then the success echo", async () => {
    let resolveImpl: ((value: IntakeResult) => void) | null = null;
    mockedIntake.mockImplementationOnce(
      () =>
        new Promise<IntakeResult>((resolve) => {
          resolveImpl = resolve;
        }),
    );
    const { onIntake, container } = renderView();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: SENTENCE } });
    fireEvent.click(screen.getByRole("button", { name: /^enter$/i }));
    // in-flight: status stamp + ruled-line sweep + WORKING… button swap
    expect(screen.getByRole("status")).toHaveTextContent(/reading your sentence/i);
    expect(container.querySelector(".sweep-track")).not.toBeNull();
    expect(screen.getByRole("button", { name: /working/i })).toBeDisabled();
    // resolve -> echo + handoff
    await act(async () => {
      resolveImpl?.(CHAT_RESULT);
    });
    expect(onIntake).toHaveBeenCalledWith(CHAT_RESULT);
    const echo = screen.getByRole("region", { name: /we heard you/i });
    expect(within(echo).getByText("marine biology")).toBeInTheDocument();
    expect(within(echo).getByText("$20,000")).toBeInTheDocument();
    // button returns to the submit label
    expect(screen.getByRole("button", { name: /^enter$/i })).toBeEnabled();
  });

  it("echo stamp tells the fallback story honestly (template, no AI)", async () => {
    mockedIntake.mockResolvedValue({
      mode: "chat",
      interests: ["marine biology"],
      budget_per_year: null,
      preferences: [],
      llm_used: false,
      fallback: true,
    });
    renderView();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: SENTENCE } });
    fireEvent.click(screen.getByRole("button", { name: /^enter$/i }));
    const echo = await screen.findByRole("region", { name: /we heard you/i });
    expect(within(echo).getByText(/template · fallback/i)).toBeInTheDocument();
    expect(within(echo).getByText("marine biology")).toBeInTheDocument();
    // null budget renders as the ledger ghost, never "null"
    expect(within(echo).getByText("—")).toBeInTheDocument();
    expect(within(echo).getByText(/none entered/i)).toBeInTheDocument();
  });

  it("keyboard: Enter in the interest draft adds the interest without submitting", () => {
    renderView();
    fillFormTab();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Robotics" } });
    fireEvent.keyDown(screen.getByRole("textbox"), { key: "Enter" });
    const list = screen.getByRole("list", { name: /interests entered/i });
    expect(within(list).getByText("Robotics")).toBeInTheDocument();
    expect(mockedIntake).not.toHaveBeenCalled();
  });
});