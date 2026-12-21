/**
 * GradPath — IntakeView (tasks.json t12): the dual-path intake, the first
 * screen of the ledger (design brief §5/§6.1).
 *
 * The app opens as the first page of a ledger: a ruled writing line where a
 * single sentence becomes the first entry ("SAY IT", chat path — parsed by
 * the local model with a deterministic fallback), or the structured fields
 * ("FILL IT", form path — zero AI, always available). Both paths submit
 * through api.intake (§4.2) and hand the normalized result to the shell via
 * onIntake(result) so the shell can route to #/explore carrying the intake
 * (App.tsx placeholder-replacement pattern; the shell keeps ownership of
 * routing — this component never touches the hash).
 *
 * Designed states (manifesto "Details"): idle (ghost prompt), loading (in-
 * flight stamp + indeterminate ruled-line sweep + WORKING… button swap),
 * error (rust hairline band, worded envelope message + Retry), inline field
 * validation (worded rust messages, never color-only), success (result echo
 * as staggered ruled ledger entries with an honesty stamp). Every number
 * renders in mono via the .num base utility. Styling is tokens-only.
 */

import { useId, useRef, useState } from "react";
import type { CSSProperties, FormEvent, KeyboardEvent, RefObject } from "react";
import { ApiError, intake } from "../api";
import type { IntakeRequest, IntakeResult } from "../api";
import { money } from "../lib/format";
import "./IntakeView.css";

/** The eight Scorecard interest categories (architecture §3 majors.category). */
const CATEGORIES = [
  "STEM",
  "Health",
  "Business",
  "Arts",
  "Education",
  "Social Science",
  "Humanities",
  "Trades",
] as const;

/** Curated preference stamp-toggles (0–6 per §4.2; backend caps at 6). */
const PREFERENCES = [
  "Low cost",
  "Near coast",
  "Big city",
  "Small town",
  "Hands-on",
  "Research-led",
] as const;

const INTEREST_MAX = 8;
const PREF_MAX = 6;
const TEXT_MAX = 500;
const DRAFT_MAX = 60; // §5.1: each interest ≤ 60 chars
const BUDGET_MIN = 1000;
const BUDGET_MAX = 200000;

/** Word-boundary matchers for deriving a mono category code in the echo. */
const CODE_MATCHERS = CATEGORIES.map((category) => ({
  category,
  re: new RegExp(`\\b${category.toLowerCase()}\\b`),
}));

/**
 * Echo code for an interest: the category it names ("Health careers" →
 * HEALTH), or null when the interest IS the category (no redundant code)
 * or names none. Presentation only — the backend contract is plain strings.
 */
function interestCode(interest: string): string | null {
  const lower = interest.trim().toLowerCase();
  for (const { category, re } of CODE_MATCHERS) {
    if (!re.test(lower)) continue;
    return lower === category.toLowerCase() ? null : category;
  }
  return null;
}

/** Honesty stamp for the parsed result: system truth as letterpress (§2.3). */
function echoStamp(result: IntakeResult): { cls: string; text: string } {
  if (result.mode === "form") return { cls: "stamp", text: "Zero-AI · Deterministic" };
  if (result.fallback) return { cls: "stamp stamp-ochre", text: "Template · Fallback" };
  if (result.llm_used) return { cls: "stamp stamp-pine", text: "AI · Live" };
  return { cls: "stamp", text: "Parsed" };
}

type Mode = "chat" | "form";
type Phase = "idle" | "loading" | "success";

export interface IntakeViewProps {
  /** Handoff: fired once per successful parse; the shell routes to #/explore
   *  carrying the result (App.tsx contract — component never navigates). */
  onIntake: (result: IntakeResult) => void;
  /** Optional shell wiring for the route-change focus move (App.tsx headingRef). */
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

/** Stagger index custom property (token-driven delay lives in the CSS). */
function stagger(i: number): CSSProperties {
  return { "--i": String(i) } as CSSProperties;
}

export default function IntakeView({ onIntake, headingRef }: IntakeViewProps) {
  const uid = useId();
  const [mode, setMode] = useState<Mode>("chat");
  const [phase, setPhase] = useState<Phase>("idle");
  const [chatText, setChatText] = useState("");
  const [chatError, setChatError] = useState<string | null>(null);
  const [interests, setInterests] = useState<string[]>([]);
  const [interestDraft, setInterestDraft] = useState("");
  const [interestError, setInterestError] = useState<string | null>(null);
  const [budget, setBudget] = useState("");
  const [budgetError, setBudgetError] = useState<string | null>(null);
  const [preferences, setPreferences] = useState<string[]>([]);
  const [result, setResult] = useState<IntakeResult | null>(null);
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const [lastRequest, setLastRequest] = useState<IntakeRequest | null>(null);

  const chatTabRef = useRef<HTMLButtonElement>(null);
  const formTabRef = useRef<HTMLButtonElement>(null);

  const loading = phase === "loading";

  /* --- path behavior ----------------------------------------------------- */

  function submitRequest(req: IntakeRequest): void {
    setLastRequest(req);
    setApiError(null);
    setPhase("loading");
    intake(req)
      .then((res) => {
        setResult(res);
        setPhase("success");
        onIntake(res); // shell routes to #/explore carrying the intake
      })
      .catch((err: unknown) => {
        setResult(null);
        setPhase("idle");
        setApiError(
          err instanceof ApiError
            ? err
            : new ApiError(
                "request_failed",
                "The ledger could not be read — please try again.",
                0,
              ),
        );
      });
  }

  function handleSubmit(e: FormEvent<HTMLFormElement>): void {
    e.preventDefault();
    if (loading) return;
    if (mode === "chat") {
      const text = chatText.trim();
      if (!text) {
        setChatError("Write one sentence first — the ledger needs a first entry.");
        return;
      }
      setChatError(null);
      submitRequest({ mode: "chat", text });
      return;
    }
    let ok = true;
    if (interests.length === 0) {
      setInterestError("Enter at least one interest — choose a category or write your own.");
      ok = false;
    } else {
      setInterestError(null);
    }
    const trimmed = budget.trim();
    if (trimmed !== "") {
      const n = Number(trimmed);
      if (!Number.isInteger(n) || n < BUDGET_MIN || n > BUDGET_MAX) {
        setBudgetError(
          `Budget must be a whole number from ${BUDGET_MIN.toLocaleString("en-US")} to ${BUDGET_MAX.toLocaleString("en-US")} dollars per year — or leave it blank.`,
        );
        ok = false;
      } else {
        setBudgetError(null);
      }
    } else {
      setBudgetError(null);
    }
    if (!ok) return;
    submitRequest({
      mode: "form",
      interests,
      budget_per_year: trimmed === "" ? null : Number(trimmed),
      preferences,
    });
  }

  function handleRetry(): void {
    if (lastRequest && !loading) submitRequest(lastRequest);
  }

  /* --- form-field behavior ------------------------------------------------- */

  function toggleCategory(category: string): void {
    if (interests.includes(category)) {
      setInterests((prev) => prev.filter((i) => i !== category));
      setInterestError(null);
      return;
    }
    if (interests.length >= INTEREST_MAX) {
      setInterestError(
        `The ledger holds up to ${INTEREST_MAX} interests — remove one to add another.`,
      );
      return;
    }
    setInterestError(null);
    setInterests((prev) => [...prev, category]);
  }

  function addInterest(raw: string): void {
    const value = raw.trim();
    if (!value) {
      setInterestError("Write an interest before adding it — a few words is plenty.");
      return;
    }
    if (interests.length >= INTEREST_MAX) {
      setInterestError(
        `The ledger holds up to ${INTEREST_MAX} interests — remove one to add another.`,
      );
      return;
    }
    if (interests.some((i) => i.toLowerCase() === value.toLowerCase())) {
      setInterestError(`“${value}” is already entered.`);
      return;
    }
    setInterestError(null);
    setInterestDraft("");
    setInterests((prev) => [...prev, value]);
  }

  function removeInterest(value: string): void {
    setInterests((prev) => prev.filter((i) => i !== value));
  }

  function togglePreference(pref: string): void {
    setPreferences((prev) =>
      prev.includes(pref)
        ? prev.filter((p) => p !== pref)
        : prev.length >= PREF_MAX
          ? prev
          : [...prev, pref],
    );
  }

  /** Ledger-tabs keyboard: arrows move between tabs, Home/End jump (WAI-ARIA
   *  tabs pattern; focus follows selection so keyboard users stay oriented). */
  function onTabKeyDown(e: KeyboardEvent<HTMLButtonElement>, current: Mode): void {
    let next: Mode | null = null;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      next = current === "chat" ? "form" : "chat";
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      next = current === "chat" ? "form" : "chat";
    } else if (e.key === "Home") {
      next = "chat";
    } else if (e.key === "End") {
      next = "form";
    }
    if (!next) return;
    e.preventDefault();
    setMode(next);
    (next === "chat" ? chatTabRef : formTabRef).current?.focus();
  }

  const stamp = result ? echoStamp(result) : null;
  const echoBase = result?.mode === "chat" ? 1 : 0; // room for the first-entry row

  return (
    <section className="view-band" aria-labelledby={`${uid}-title`}>
      <div className="band-inner">
        <p className="marker">
          <span className="num">01</span>
          <span aria-hidden="true">—</span>
          <span>Intake</span>
        </p>
        <h1 className="view-title" id={`${uid}-title`} tabIndex={-1} ref={headingRef}>
          The first line
        </h1>
        <div className="view-prose">
          <p className="lead">
            One full-width writing line where a single sentence becomes the first
            entry in the ledger — or switch to <strong>FILL IT</strong> and enter
            the fields directly. Both paths cost nothing but a moment.
          </p>
        </div>

        <form
          className="intake-form"
          onSubmit={handleSubmit}
          noValidate
          aria-label="Intake"
        >
          {/* Path toggle as ledger tabs — not a segmented-control cliché */}
          <div className="intake-tabs" role="tablist" aria-label="Intake path">
            <button
              type="button"
              role="tab"
              id={`${uid}-tab-chat`}
              ref={chatTabRef}
              className="intake-tab"
              aria-selected={mode === "chat"}
              aria-controls={`${uid}-panel-chat`}
              tabIndex={mode === "chat" ? 0 : -1}
              onClick={() => setMode("chat")}
              onKeyDown={(e) => onTabKeyDown(e, "chat")}
            >
              Say it
            </button>
            <button
              type="button"
              role="tab"
              id={`${uid}-tab-form`}
              ref={formTabRef}
              className="intake-tab"
              aria-selected={mode === "form"}
              aria-controls={`${uid}-panel-form`}
              tabIndex={mode === "form" ? 0 : -1}
              onClick={() => setMode("form")}
              onKeyDown={(e) => onTabKeyDown(e, "form")}
            >
              Fill it
            </button>
          </div>

          {mode === "chat" ? (
            <div
              role="tabpanel"
              id={`${uid}-panel-chat`}
              aria-labelledby={`${uid}-tab-chat`}
              className="intake-grid"
            >
              <div className="intake-main">
                <div className="field">
                  <label className="label" htmlFor={`${uid}-sentence`}>
                    Your first entry
                  </label>
                  <textarea
                    id={`${uid}-sentence`}
                    className="writing-line"
                    rows={4}
                    maxLength={TEXT_MAX}
                    placeholder="I like marine biology and I can spend about $20k a year."
                    value={chatText}
                    disabled={loading}
                    aria-invalid={chatError ? true : undefined}
                    aria-describedby={chatError ? `${uid}-chat-error` : undefined}
                    onChange={(e) => {
                      setChatText(e.target.value);
                      if (chatError) setChatError(null);
                    }}
                  />
                  <p className="counter counter-right">
                    <span className="num">{chatText.length}</span> of{" "}
                    <span className="num">{TEXT_MAX}</span>
                  </p>
                  {chatError && (
                    <p className="field-error" id={`${uid}-chat-error`} role="alert">
                      {chatError}
                    </p>
                  )}
                </div>
              </div>
              <div className="intake-rail">
                <p className="label">The ledger will extract</p>
                <ul className="rail-list">
                  <li>
                    <span className="label">Interests</span>
                    <span className="rail-note">
                      Subjects, fields, kinds of work — however you phrase them.
                    </span>
                  </li>
                  <li>
                    <span className="label">Budget · year</span>
                    <span className="rail-note">
                      A number in any phrasing — <span className="num">$20k</span>{" "}
                      reads fine.
                    </span>
                  </li>
                  <li>
                    <span className="label">Preferences</span>
                    <span className="rail-note">
                      How you want to study or live — optional.
                    </span>
                  </li>
                </ul>
              </div>
            </div>
          ) : (
            <div
              role="tabpanel"
              id={`${uid}-panel-form`}
              aria-labelledby={`${uid}-tab-form`}
              className="intake-grid"
            >
              <div className="intake-main">
                <div className="field">
                  <div className="field-head">
                    <span className="label" id={`${uid}-interests-label`}>
                      Interests
                    </span>
                    <span className="counter">
                      <span className="num">{interests.length}</span> of{" "}
                      <span className="num">{INTEREST_MAX}</span>
                    </span>
                  </div>
                  <div
                    className="chip-row"
                    role="group"
                    aria-labelledby={`${uid}-interests-label`}
                  >
                    {CATEGORIES.map((category) => (
                      <button
                        key={category}
                        type="button"
                        className="stamp-toggle"
                        aria-pressed={interests.includes(category)}
                        disabled={loading}
                        onClick={() => toggleCategory(category)}
                      >
                        {category}
                      </button>
                    ))}
                  </div>
                  <div className="interest-add">
                    <label className="sr-only" htmlFor={`${uid}-interest-draft`}>
                      Add your own interest
                    </label>
                    <input
                      id={`${uid}-interest-draft`}
                      className="text-input"
                      type="text"
                      maxLength={DRAFT_MAX}
                      placeholder="Or write your own — e.g. marine biology"
                      value={interestDraft}
                      disabled={loading}
                      onChange={(e) => setInterestDraft(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault(); // add the interest, don't submit the form
                          addInterest(interestDraft);
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="btn-outline"
                      disabled={loading}
                      onClick={() => addInterest(interestDraft)}
                    >
                      Add
                    </button>
                  </div>
                  {interestError && (
                    <p className="field-error" role="alert">
                      {interestError}
                    </p>
                  )}
                  {interests.length > 0 && (
                    <ul className="interest-list" aria-label="Interests entered">
                      {interests.map((interest, i) => (
                        <li key={interest} className="interest-row">
                          <span className="num row-index" aria-hidden="true">
                            {String(i + 1).padStart(2, "0")}
                          </span>
                          <span className="interest-text">{interest}</span>
                          <button
                            type="button"
                            className="remove-btn"
                            aria-label={`Remove ${interest}`}
                            disabled={loading}
                            onClick={() => removeInterest(interest)}
                          >
                            <span aria-hidden="true">×</span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
              <div className="intake-rail">
                <div className="field">
                  <label className="label" htmlFor={`${uid}-budget`}>
                    Budget · year
                  </label>
                  <div className="budget-input">
                    <span className="num budget-prefix" aria-hidden="true">
                      $
                    </span>
                    <input
                      id={`${uid}-budget`}
                      className="text-input num"
                      type="number"
                      inputMode="numeric"
                      min={BUDGET_MIN}
                      max={BUDGET_MAX}
                      step={100}
                      placeholder="20000"
                      value={budget}
                      disabled={loading}
                      aria-invalid={budgetError ? true : undefined}
                      aria-describedby={budgetError ? `${uid}-budget-error` : undefined}
                      onChange={(e) => {
                        setBudget(e.target.value);
                        if (budgetError) setBudgetError(null);
                      }}
                    />
                  </div>
                  <p className="field-help">
                    Whole dollars per year — <span className="num">1,000</span> to{" "}
                    <span className="num">200,000</span> — or leave it blank.
                  </p>
                  {budgetError && (
                    <p
                      className="field-error"
                      id={`${uid}-budget-error`}
                      role="alert"
                    >
                      {budgetError}
                    </p>
                  )}
                </div>
                <div className="field">
                  <div className="field-head">
                    <span className="label" id={`${uid}-prefs-label`}>
                      Preferences
                    </span>
                    <span className="counter">
                      <span className="num">{preferences.length}</span> of{" "}
                      <span className="num">{PREF_MAX}</span>
                    </span>
                  </div>
                  <div className="chip-row" role="group" aria-labelledby={`${uid}-prefs-label`}>
                    {PREFERENCES.map((pref) => (
                      <button
                        key={pref}
                        type="button"
                        className="stamp-toggle"
                        aria-pressed={preferences.includes(pref)}
                        disabled={
                          loading ||
                          (!preferences.includes(pref) && preferences.length >= PREF_MAX)
                        }
                        onClick={() => togglePreference(pref)}
                      >
                        {pref}
                      </button>
                    ))}
                  </div>
                  <p className="field-help">
                    Optional — up to <span className="num">{PREF_MAX}</span> stamps.
                  </p>
                </div>
              </div>
            </div>
          )}

          <div className="intake-actions">
            <button type="submit" className="btn-primary" disabled={loading}>
              {loading ? (
                <span className="num">Working…</span>
              ) : mode === "chat" ? (
                "Enter"
              ) : (
                "Generate"
              )}
            </button>
            <p className="actions-note">
              {mode === "chat"
                ? "AI-parsed, with a deterministic fallback when the model is down."
                : "Zero AI — instant and deterministic."}
            </p>
          </div>

          {/* Loading: in-flight status stamp + indeterminate ruled-line sweep */}
          {loading && (
            <>
              <p className="intake-status" role="status">
                <span className="stamp">
                  {mode === "chat" ? "AI · Reading" : "Ledger · Entering"}
                </span>
                <span className="status-text">
                  {mode === "chat"
                    ? "Reading your sentence…"
                    : "Entering your entries…"}
                </span>
              </p>
              <div className="sweep-track" aria-hidden="true">
                <div className="sweep-line" />
              </div>
            </>
          )}

          {/* Error: the envelope message in the ledger voice, rust accent */}
          {apiError && (
            <div className="intake-error" role="alert">
              <p className="error-code num">
                {apiError.code.replace(/_/g, " ")}
              </p>
              <p className="error-message">{apiError.message}</p>
              {lastRequest && (
                <button type="button" className="btn-outline" onClick={handleRetry}>
                  Retry
                </button>
              )}
            </div>
          )}

          {/* Success: the parsed intake echoes back as ruled ledger entries */}
          {phase === "success" && result && stamp && (
            <section className="echo" aria-labelledby={`${uid}-echo-title`}>
              <div className="echo-head">
                <h2 className="label" id={`${uid}-echo-title`}>
                  We heard you
                </h2>
                <span className={stamp.cls}>{stamp.text}</span>
              </div>
              <div className="echo-body">
                {result.mode === "chat" && (
                  <div className="echo-row" style={stagger(0)}>
                    <span className="label">First entry</span>
                    <p className="echo-sentence">{chatText.trim()}</p>
                  </div>
                )}
                <ul className="echo-rows" aria-label="Parsed interests">
                  {result.interests.map((interest, i) => {
                    const code = interestCode(interest);
                    return (
                      <li
                        key={`${interest}-${i}`}
                        className="echo-row"
                        style={stagger(echoBase + i)}
                      >
                        <span className="num row-index" aria-hidden="true">
                          {String(i + 1).padStart(2, "0")}
                        </span>
                        {code && (
                          <>
                            <span className="num echo-code">{code}</span>
                            <span className="echo-sep" aria-hidden="true">
                              ·
                            </span>
                          </>
                        )}
                        <span className="echo-text">{interest}</span>
                      </li>
                    );
                  })}
                </ul>
                <div className="echo-row echo-total" style={stagger(echoBase + result.interests.length)}>
                  <span className="label">Budget · year</span>
                  <span className="num echo-value">
                    {money(result.budget_per_year)}
                  </span>
                </div>
                <div
                  className="echo-row"
                  style={stagger(echoBase + result.interests.length + 1)}
                >
                  <span className="label">Preferences</span>
                  {result.preferences.length > 0 ? (
                    <span className="echo-prefs">
                      {result.preferences.map((pref) => (
                        <span key={pref} className="stamp">
                          {pref}
                        </span>
                      ))}
                    </span>
                  ) : (
                    <span className="label ghost-value">None entered</span>
                  )}
                </div>
              </div>
            </section>
          )}
        </form>
      </div>
    </section>
  );
}