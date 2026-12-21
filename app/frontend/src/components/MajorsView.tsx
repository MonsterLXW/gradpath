/**
 * GradPath — MajorsView (tasks.json t13): the ledger of majors — major
 * exploration with Scorecard data bars (design brief §6.2).
 *
 * Candidate majors render as ruled ledger rows, never a card grid: one
 * section per major (name in the display voice, mono CIP code, small-caps
 * category stamp) over per-college rows carrying the three signature data
 * bars — Cost/yr, Earnings 6-yr, Graduation — hand-rolled in tokens
 * (--color-bar-cost / --color-bar-earnings / --color-bar-grad) on
 * --color-bar-track. The signature mark: a dashed budget-threshold line
 * drawn across every cost bar at the student's budget position (only when
 * a budget was given), so "does this fit?" is visible inside the data
 * itself. Every figure is real (architecture §11): each bar track is
 * role="img" with an aria-label carrying the actual numbers, and all
 * numerals render in mono via the .num base utility + lib/format helpers.
 *
 * Data flow: the component fetches via api.majors (§4.3) using the intake
 * context the shell carries ({interests, budget_per_year}); it never
 * touches the hash router. Row activation (click / Enter / Space on the
 * row button) fires onSelect({college_id, cip_code, college_name,
 * major_name}) — the shell maps that onto POST /api/plan. Designed
 * states: loading (skeleton ruled rows + ruled-line sweep), error
 * (envelope message + Retry), empty (guidance + widen-search affordance).
 * Styling is tokens-only; structural dimensions are commented where they
 * depart from the spacing scale (t12 precedent).
 */

import { useEffect, useId, useMemo, useState } from "react";
import type { CSSProperties, RefObject } from "react";
import { ApiError, majors } from "../api";
import type { CollegeRow, MajorsQuery, MajorsResponse } from "../api";
import { count, money, pct } from "../lib/format";
import "./MajorsView.css";

/** §4.3 payload + the settled-contract provenance field ("seeded|cached|live").
 *  api.ts's MajorsResponse predates the provenance addition; read it
 *  defensively so an older backend still renders (stamp simply omitted). */
export type MajorsPayload = MajorsResponse & { provenance?: string };

/** What a row activation hands the shell — maps 1:1 onto POST /api/plan
 *  {college_id, cip_code} (architecture §4.5); the names ride along so the
 *  shell can narrate the choice without a second lookup. */
export interface MajorsSelection {
  college_id: number;
  cip_code: string;
  college_name: string;
  major_name: string;
}

export interface MajorsViewProps {
  /** Intake context carried by the shell (t12 handoff: interests + budget). */
  intake?: { interests?: string[]; budget_per_year?: number | null };
  /** Fired on row activation (click / Enter / Space). */
  onSelect: (selection: MajorsSelection) => void;
  /** Shell wiring for the route-change focus move (App.tsx headingRef). */
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

type Phase =
  | { state: "loading" }
  | { state: "ready"; data: MajorsPayload }
  | { state: "error"; error: ApiError };

/** Stagger index custom property (token-driven delay lives in the CSS). */
function stagger(i: number): CSSProperties {
  return { "--i": String(i) } as CSSProperties;
}

/** Bar fill width % against a set-wide max; a null figure yields no fill
 *  (empty track + ghost numeral) rather than a fake zero-length bar. */
function barPct(value: number | null | undefined, max: number): number | null {
  if (value == null) return null;
  if (max <= 0) return 0;
  return Math.min(100, Math.max(0, (value / max) * 100));
}

/** Honesty stamp for the majors source (design brief §2.3): provenance as
 *  letterpress — words, never a colored dot alone (brief §10.9). Absent
 *  provenance degrades to no stamp rather than an invented one. */
function provenanceStamp(provenance?: string): { cls: string; text: string } | null {
  switch (provenance) {
    case "live":
      return { cls: "stamp stamp-pine", text: "Scorecard · Live" };
    case "cached":
      return { cls: "stamp stamp-ochre", text: "Scorecard · Cached" };
    case "seeded":
      return { cls: "stamp", text: "Seeded · Deterministic" };
    default:
      return provenance ? { cls: "stamp", text: `Source · ${provenance}` } : null;
  }
}

/** Meta line under a college name: place · control · median debt. Unknown
 *  segments are omitted (absence is honest, never "null"/"undefined"). */
function CollegeMeta({ college }: { college: CollegeRow }) {
  const bits: string[] = [];
  const place = [college.city, college.state].filter(Boolean).join(", ");
  if (place) bits.push(place);
  if (college.control) bits.push(college.control);
  const hasDebt = college.median_debt != null;
  if (bits.length === 0 && !hasDebt) return null;
  return (
    <span className="college-meta">
      {bits.join(" · ")}
      {hasDebt && (
        <>
          {bits.length > 0 ? " · " : ""}debt{" "}
          <span className="num">{money(college.median_debt)}</span>
        </>
      )}
    </span>
  );
}

/** One measured column: small-caps label + right-aligned mono figure above
 *  a hairline-ruled 8px track. The track is the role="img" data mark
 *  carrying the real figures in its aria-label (brief §6.2, §10.4). Widths
 *  are data-derived percentages (the brief prescribes divs-with-width-%),
 *  not design values. */
function BarCell(props: {
  label: string;
  /** Pre-formatted via lib/format (money/pct) — ghost "—" when missing. */
  figure: string;
  ariaLabel: string;
  fillClass: string;
  fillPct: number | null;
  /** Dashed budget-threshold line, drawn across the cost bar only. */
  thresholdPct?: number | null;
}) {
  return (
    <span className="bar-cell">
      <span className="bar-head">
        <span className="label">{props.label}</span>
        <span className="num bar-value">{props.figure}</span>
      </span>
      <span className="bar-track" role="img" aria-label={props.ariaLabel}>
        {props.fillPct !== null && (
          <span
            className={`bar-fill ${props.fillClass}`}
            style={{ width: `${props.fillPct}%` }}
          />
        )}
        {props.thresholdPct != null && (
          <span
            className="budget-line"
            aria-hidden="true"
            style={{ left: `${props.thresholdPct}%` }}
          />
        )}
      </span>
    </span>
  );
}

export default function MajorsView({ intake, onSelect, headingRef }: MajorsViewProps) {
  const uid = useId();
  const interests = (intake?.interests ?? []).filter((s) => s.trim() !== "");
  const budget = intake?.budget_per_year ?? null;
  // Stable string keys so the fetch effect re-runs on content change only.
  const interestsKey = interests.join("|");
  const budgetKey = budget == null ? "" : String(budget);

  const [widened, setWidened] = useState(false);
  const [reloadToken, setReloadToken] = useState(0);
  const [phase, setPhase] = useState<Phase>({ state: "loading" });

  // A fresh intake reading resets the widen affordance.
  useEffect(() => {
    setWidened(false);
  }, [interestsKey, budgetKey]);

  // §4.3 fetch on mount + whenever the reading (or the widen/retry levers)
  // change. The key strings stand in for the intake arrays in deps.
  useEffect(() => {
    let cancelled = false;
    setPhase({ state: "loading" });
    const query: MajorsQuery = {};
    if (!widened) {
      if (interests.length > 0) query.interests = interests;
      if (budget != null) query.budget_per_year = budget;
    }
    majors(query)
      .then((res) => {
        if (!cancelled) setPhase({ state: "ready", data: res as MajorsPayload });
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setPhase({
          state: "error",
          error:
            err instanceof ApiError
              ? err
              : new ApiError(
                  "request_failed",
                  "The ledger could not be read — please try again.",
                  0,
                ),
        });
      });
    return () => {
      cancelled = true;
    };
  }, [interestsKey, budgetKey, widened, reloadToken]);

  // Set-wide scales so bars stay comparable across every row (the ledger's
  // whole point: scanning down a column of like measures).
  const { maxCost, maxEarnings } = useMemo(() => {
    if (phase.state !== "ready") return { maxCost: 0, maxEarnings: 0 };
    let cost = 0;
    let earnings = 0;
    for (const major of phase.data.majors) {
      for (const college of major.colleges) {
        if (college.avg_net_price != null && college.avg_net_price > cost) {
          cost = college.avg_net_price;
        }
        if (college.median_earnings != null && college.median_earnings > earnings) {
          earnings = college.median_earnings;
        }
      }
    }
    return { maxCost: cost, maxEarnings: earnings };
  }, [phase]);

  // Threshold position on the shared cost scale — meaningful only with a
  // budget and at least one cost figure in the set.
  const thresholdPct =
    budget != null && !widened && maxCost > 0
      ? Math.min(100, (budget / maxCost) * 100)
      : null;

  const hasContext = interests.length > 0 || budget != null;
  const stamp =
    phase.state === "ready" ? provenanceStamp(phase.data.provenance) : null;

  function handleWiden(): void {
    setWidened(true);
  }

  function handleRetry(): void {
    setReloadToken((t) => t + 1);
  }

  return (
    <section className="view-band" aria-labelledby={`${uid}-title`}>
      <div className="band-inner">
        <p className="marker">
          <span className="num">02</span>
          <span aria-hidden="true">—</span>
          <span>Majors</span>
        </p>
        <div className="majors-head">
          <h1
            className="view-title"
            id={`${uid}-title`}
            tabIndex={-1}
            ref={headingRef}
          >
            The ledger of majors
          </h1>
          {stamp && <span className={stamp.cls}>{stamp.text}</span>}
        </div>
        <p className="majors-lead">
          Candidate majors straight from the Scorecard ledger. Every cost,
          earnings, and graduation figure is a real measurement — the dashed
          line across each cost bar is your budget, so &ldquo;does this
          fit?&rdquo; reads inside the data itself.
        </p>

        {/* Ruled context band: the current reading + the widen lever */}
        <div
          className="majors-context"
          role="group"
          aria-label="Current reading of the ledger"
        >
          <div className="context-reading">
            <span className="label">Reading</span>
            {!widened && interests.length > 0 ? (
              interests.map((interest) => (
                <span key={interest} className="stamp">
                  {interest}
                </span>
              ))
            ) : (
              <span className="stamp stamp-ghost">All interests</span>
            )}
            {budget != null && !widened ? (
              <span className="stamp stamp-pine">
                Budget · year <span className="num">{money(budget)}</span>
              </span>
            ) : (
              <span className="stamp stamp-ghost">Any budget</span>
            )}
            {budget != null && !widened && (
              <span className="threshold-legend">
                <span className="threshold-swatch" aria-hidden="true" />
                <span className="label">Budget line on cost bars</span>
              </span>
            )}
          </div>
          <div className="context-tools">
            {phase.state === "ready" && (
              <span className="label context-count">
                <span className="num">{count(phase.data.total)}</span> majors
              </span>
            )}
            {hasContext && !widened && (
              <button
                type="button"
                className="majors-btn-outline"
                onClick={handleWiden}
              >
                Widen search
              </button>
            )}
          </div>
        </div>

        {/* Loading: skeleton ruled rows + the ledger sweep (brief §7) */}
        {phase.state === "loading" && (
          <div className="majors-loading" role="status">
            <div className="loading-line">
              <span className="stamp">Ledger · Reading</span>
              <span className="loading-text">
                Weighing cost, earnings, and graduation…
              </span>
            </div>
            <div className="ledger-sweep" aria-hidden="true">
              <div className="ledger-sweep-line" />
            </div>
            <div className="skeleton" aria-hidden="true">
              {[0, 1].map((block) => (
                <div className="sk-block" key={block}>
                  <div className="sk-title" />
                  {[0, 1].map((row) => (
                    <div className="sk-row" key={row}>
                      <div className="sk-name" />
                      <div className="sk-bars">
                        <span className="sk-bar" />
                        <span className="sk-bar" />
                        <span className="sk-bar" />
                      </div>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Error: the envelope message in the ledger voice, rust accent */}
        {phase.state === "error" && (
          <div className="majors-error" role="alert">
            <p className="num majors-error-code">
              {phase.error.code.replace(/_/g, " ")}
            </p>
            <p className="majors-error-message">{phase.error.message}</p>
            <button
              type="button"
              className="majors-btn-outline"
              onClick={handleRetry}
            >
              Retry
            </button>
          </div>
        )}

        {/* Ready: one ruled section per major over its college rows */}
        {phase.state === "ready" &&
          (phase.data.majors.length > 0 ? (
            phase.data.majors.map((major, i) => (
              <section
                key={major.cip_code}
                className="major-block"
                aria-labelledby={`${uid}-major-${i}`}
                style={stagger(i)}
              >
                <div className="major-head">
                  {/* h2 under the view's h1 — heading order stays unskipped */}
                  <h2 className="major-name" id={`${uid}-major-${i}`}>
                    {major.name}
                  </h2>
                  <span className="num major-cip">{major.cip_code}</span>
                  <span className="stamp major-cat">{major.category}</span>
                </div>
                <ul
                  className="college-rows"
                  aria-label={`Colleges offering ${major.name}`}
                >
                  {major.colleges.map((college) => (
                    <li key={college.college_id} className="college-item">
                      <button
                        type="button"
                        className="college-row"
                        onClick={() =>
                          onSelect({
                            college_id: college.college_id,
                            cip_code: major.cip_code,
                            college_name: college.name,
                            major_name: major.name,
                          })
                        }
                      >
                        <span className="sr-only">
                          {`Select ${college.name} for ${major.name}. `}
                        </span>
                        <span className="college-id">
                          <span className="college-name">{college.name}</span>
                          <CollegeMeta college={college} />
                          {budget != null && college.budget_fit === true && (
                            <span className="stamp stamp-pine fit-stamp">
                              ✓ Fits budget
                            </span>
                          )}
                        </span>
                        <BarCell
                          label="Cost / yr"
                          figure={money(college.avg_net_price)}
                          ariaLabel={`Cost: ${
                            college.avg_net_price != null
                              ? `${money(college.avg_net_price)} per year`
                              : "not yet reported"
                          }${
                            budget != null && college.avg_net_price != null
                              ? college.avg_net_price <= budget
                                ? `, fits a ${money(budget)} budget`
                                : `, over a ${money(budget)} budget`
                              : ""
                          }`}
                          fillClass="bar-cost"
                          fillPct={barPct(college.avg_net_price, maxCost)}
                          thresholdPct={thresholdPct}
                        />
                        <BarCell
                          label="Earnings 6-yr"
                          figure={money(college.median_earnings)}
                          ariaLabel={
                            college.median_earnings != null
                              ? `Projected earnings, 6 years after entry: ${money(
                                  college.median_earnings,
                                )}`
                              : "Projected earnings: not yet reported"
                          }
                          fillClass="bar-earnings"
                          fillPct={barPct(college.median_earnings, maxEarnings)}
                        />
                        <BarCell
                          label="Graduation"
                          figure={pct(college.grad_rate_pct)}
                          ariaLabel={
                            college.grad_rate_pct != null
                              ? `Graduation rate: ${pct(college.grad_rate_pct)}`
                              : "Graduation rate: not yet reported"
                          }
                          fillClass="bar-grad"
                          fillPct={barPct(college.grad_rate_pct, 100)}
                        />
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            ))
          ) : (
            /* Empty: a blank ruled shelf with guidance + the widen lever */
            <div className="majors-empty">
              <div className="empty-shelf" aria-hidden="true">
                <div className="ghost-row" />
                <div className="ghost-row" />
                <div className="ghost-row" />
              </div>
              <p className="empty-heading">
                No majors match this reading of the ledger.
              </p>
              <p className="empty-note">
                Broaden the interests, widen the budget — or start from every
                category at once and let the rows speak.
              </p>
              {widened ? (
                <button
                  type="button"
                  className="majors-btn-outline"
                  onClick={handleRetry}
                >
                  Reload the ledger
                </button>
              ) : (
                <button
                  type="button"
                  className="majors-btn-outline"
                  onClick={handleWiden}
                >
                  Browse all majors
                </button>
              )}
            </div>
          ))}
      </div>
    </section>
  );
}