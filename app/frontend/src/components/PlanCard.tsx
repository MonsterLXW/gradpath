/**
 * GradPath — PlanCard (tasks.json t14): the financed plan, the artifact —
 * "one sentence of input becomes a costed, earnings-verified, shareable
 * education plan on screen" (design brief §6.3).
 *
 * The plan renders as a PRINTED SHEET, not a floating card: paper-raised
 * ground, 1px rule border, radius-sharp, --shadow-sheet (the only elevation
 * in the app — paper-on-desk). Line items are ruled ledger rows (label left
 * in Public Sans, amount right in Plex Mono tabular): costs in ink, grant aid
 * in accent with its minus sign, loans in ochre. The accounting double rule
 * closes the totals — single hairline above the grand total, double rule
 * beneath it (§2). The verdict row (debt load, projected earnings 6-yr,
 * payback ratio) stands in mono with small-caps labels; the narrative is the
 * app's only Newsreader-italic prose (§6.3) under its honesty stamp
 * (AI · Live vs Template · Fallback); the co-branded GradBuddy link is a
 * ruled stamp row — ochre SHARE stamp + real anchor (target _blank, rel
 * noopener) + Copy — with system-honesty provenance badges in the colophon.
 *
 * Structure note: this file exports the reusable sheet (PlanSheet) so
 * ShareView (t14, Journey B) can center the same document read-only, plus
 * the PlanObject type — the settled §4.5 contract extended locally over
 * api.ts's FinancedPlan (t13 pattern: the typed client predates fields like
 * provenance/co_branded_link; components extend, api.ts stays untouched).
 *
 * Save delegation: the component calls api.savePlan (§4.7) itself — label
 * defaults to the college name — then fires onSave(plan) for the shell
 * (t12/t13 pattern: components never touch the hash router). Compare fires
 * onCompare(plan). Both actions render only when the shell wires them, so a
 * read-only reuse stays clean.
 *
 * Designed states: save in-flight (WORKING… swap + status), save error
 * (envelope message + Retry), degraded plans (ghost em-dashes via the
 * format helpers, worded absence — never "null"/"NaN"). Styling is
 * tokens-only; structural dimensions are commented where they depart from
 * the spacing scale (t12/t13 precedent).
 */

import { useId, useState } from "react";
import type { CSSProperties, RefObject } from "react";
import { ApiError, savePlan } from "../api";
import type { FinancedPlan, PlanLineItem } from "../api";
import { money, payback } from "../lib/format";
import "./PlanCard.css";

/* --------------------------------------------------------------------------
   The §4.5 plan object as the backend ships it (routers/plans.py PlanObject).
   api.ts's FinancedPlan predates the settled-contract fields — extend locally
   (t13 MajorsPayload pattern), every addition optional so a degraded or
   older payload still renders.
   -------------------------------------------------------------------------- */

/** Honest-provenance flags (routers/plans.py PlanProvenance). */
export interface PlanProvenance {
  major_matched?: boolean;
  budget_known?: boolean;
  economics_known?: boolean;
  /** Which earnings tier fired: major_outcomes | college_estimate |
   *  gradbuddy_plan | seeded_default | unknown. */
  earnings_source?: string;
  narrative_fallback?: boolean;
}

/** The planner's student echo (routers/plans.py StudentEcho). */
export interface PlanStudent {
  intended_major?: string | null;
  cip_code?: string | null;
  college_id?: number | null;
  college_name?: string | null;
  budget_per_year?: number | null;
}

/** The financed-plan object: api.ts FinancedPlan + the settled §4.5 fields.
 *  The five headline figures are widened to nullable — the backend's
 *  PlanObject degrades them honestly (routers/plans.py: `int | float | None`),
 *  and the format helpers ghost a missing figure as an em-dash rather than
 *  printing "null". */
export type PlanObject = Omit<
  FinancedPlan,
  | "college_name"
  | "four_year_total_cost"
  | "debt_load"
  | "projected_earnings_6yr"
  | "payback_ratio"
> & {
  college_name?: string | null;
  four_year_total_cost?: number | null;
  debt_load?: number | null;
  projected_earnings_6yr?: number | null;
  payback_ratio?: number | null;
  student?: PlanStudent | null;
  budget_per_year?: number | null;
  gross_4yr?: number | null;
  grant_4yr?: number | null;
  net_4yr?: number | null;
  provenance?: PlanProvenance | null;
  co_branded_link?: string | null;
  created_at?: string;
};

/** The §4.7 save request body. api.ts's typed client requires `label`, and
 *  the tasks.json t14 spec defaults it to the college name — PlanCard always
 *  sends the shelf-label input's value (or the college-name default). */
export interface SavePlanBody {
  plan_id: string;
  label: string;
}

/* --- Presentation mappings: system honesty as words (brief §10.9) ---------- */

/** Source stamp: which GradBuddy path ran (§4.5 source values). */
function sourceStamp(source?: string | null): { cls: string; text: string } | null {
  switch (source) {
    case "gradbuddy_live":
      return { cls: "stamp stamp-pine", text: "GradBuddy · Live" };
    case "gradbuddy_cached":
      return { cls: "stamp stamp-ochre", text: "GradBuddy · Cached" };
    case "deterministic":
      return { cls: "stamp", text: "Deterministic Plan" };
    default:
      return source ? { cls: "stamp", text: `Source · ${source}` } : null;
  }
}

/** Narrative honesty stamp: LLM prose vs the template fallback (§5.2/§5.4).
 *  Driven by llm_used, cross-checked against provenance.narrative_fallback —
 *  AI is only claimed when actually confirmed; anything else reads as the
 *  honest template stamp. */
function narrativeStamp(plan: PlanObject): { cls: string; text: string } {
  const fallback =
    plan.llm_used !== true || plan.provenance?.narrative_fallback === true;
  return fallback
    ? { cls: "stamp stamp-ochre", text: "Template · Fallback" }
    : { cls: "stamp stamp-pine", text: "AI · Live" };
}

/** Earnings-tier words for the provenance badge (planner.py chain tiers). */
const EARNINGS_SOURCE_WORDS: Record<string, string> = {
  major_outcomes: "Major outcomes",
  college_estimate: "College estimate",
  gradbuddy_plan: "GradBuddy plan",
  seeded_default: "Seeded default",
  unknown: "Unknown",
};

function earningsSourceWords(source?: string | null): string | null {
  if (!source) return null;
  return EARNINGS_SOURCE_WORDS[source] ?? source.replace(/_/g, " ");
}

/** Stagger index custom property (token-driven delay lives in the CSS). */
function stagger(i: number): CSSProperties {
  return { "--i": String(i) } as CSSProperties;
}

/** Line-item amount class by kind: costs ink, grant aid accent (its minus
 *  sign carries the negativity — never color alone, brief §10.5), loans
 *  ochre (brief §6.3). */
function kindClass(kind?: string): string {
  if (kind === "grant") return "plan-amount-grant";
  if (kind === "loan") return "plan-amount-loan";
  return "";
}

/** Colophon date: ISO-8601 UTC -> its date part; absent degrades to no
 *  token (honesty, not a ghost date). */
function createdDate(iso?: string): string | null {
  if (!iso) return null;
  return iso.length >= 10 ? iso.slice(0, 10) : iso;
}

/* --------------------------------------------------------------------------
   PlanSheet — the reusable printed sheet (article). ShareView centers the
   same document read-only; PlanCard wraps it in the view band + actions.
   -------------------------------------------------------------------------- */

export function PlanSheet(props: {
  plan: PlanObject;
  /** Co-branded link fallback (the shell's §4.5 gradbuddy_link); the plan's
   *  own co_branded_link wins when present. */
  gradbuddyLink?: string | null;
}) {
  const { plan, gradbuddyLink } = props;
  const uid = useId();
  const [copyState, setCopyState] = useState<"idle" | "copied" | "manual">("idle");

  const link = plan.co_branded_link?.trim() || gradbuddyLink?.trim() || null;
  const stamp = sourceStamp(plan.source);
  const date = createdDate(plan.created_at);
  const provenance = plan.provenance;
  const narrative = plan.narrative;
  const hasNarrative =
    narrative != null &&
    (narrative.headline?.trim() || narrative.why?.trim() || (narrative.risks?.length ?? 0) > 0);
  const lineItems = plan.line_items ?? [];

  async function handleCopy(): Promise<void> {
    if (!link) return;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(link);
        setCopyState("copied");
        return;
      }
    } catch {
      /* clipboard denied/unavailable: fall through to the worded manual */
    }
    setCopyState("manual");
  }

  return (
    <article className="plan-sheet" aria-labelledby={`${uid}-college`}>
      {/* Masthead: the letterhead rule — college, major, honesty stamps */}
      <header className="plan-masthead">
        <div className="plan-masthead-id">
          <h2 className="plan-college" id={`${uid}-college`}>
            {plan.college_name?.trim() || "College name not recorded"}
          </h2>
          {plan.major_name?.trim() ? (
            <p className="plan-major">
              {plan.major_name}
              {plan.cip_code?.trim() ? (
                <>
                  {" · "}
                  <span className="num plan-cip">{plan.cip_code}</span>
                </>
              ) : null}
            </p>
          ) : (
            <p className="plan-major plan-major-ghost">Major not matched yet</p>
          )}
        </div>
        <div className="plan-stamps">
          {stamp && <span className={stamp.cls}>{stamp.text}</span>}
          {plan.budget_per_year != null && (
            <span className="stamp stamp-ochre">
              Budget · year <span className="num">{money(plan.budget_per_year)}</span>
            </span>
          )}
        </div>
      </header>

      {/* Line items: ruled ledger rows — label left, mono amount right */}
      <section className="plan-section" aria-labelledby={`${uid}-lines`}>
        <h3 className="label" id={`${uid}-lines`}>
          Line items
        </h3>
        {lineItems.length > 0 ? (
          <ul className="plan-rows" aria-label="Financed plan line items">
            {lineItems.map((item: PlanLineItem, i: number) => (
              <li
                key={`${item.label}-${i}`}
                className="plan-row"
                style={stagger(i)}
              >
                <span className="plan-row-label">{item.label}</span>
                <span className={`num plan-amount ${kindClass(item.kind)}`}>
                  {money(item.amount)}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="plan-ghost-line">
            No line items recorded — the totals below still stand.
          </p>
        )}
      </section>

      {/* Totals: the accounting double rule over four_year_total_cost */}
      <section className="plan-section plan-totals" aria-labelledby={`${uid}-total`}>
        <h3 className="label" id={`${uid}-total`}>
          Four-year total
        </h3>
        <div className="plan-total-row">
          <span className="plan-total-label">Cost after grant aid</span>
          <span className="num plan-total-figure">
            {money(plan.four_year_total_cost)}
          </span>
        </div>
      </section>

      {/* Verdict row: the earnings verification, mono + tabular */}
      <section className="plan-section" aria-labelledby={`${uid}-verdict`}>
        <h3 className="label" id={`${uid}-verdict`}>
          The verdict
        </h3>
        <dl className="plan-verdict">
          <div className="verdict-stat" style={stagger(0)}>
            <dt className="label">Projected earnings · 6-yr</dt>
            <dd className="num verdict-figure">
              {money(plan.projected_earnings_6yr)}
            </dd>
            <dd className="verdict-note">Median, six years after entry</dd>
          </div>
          <div className="verdict-stat" style={stagger(1)}>
            <dt className="label">Debt load</dt>
            <dd className="num verdict-figure">{money(plan.debt_load)}</dd>
            <dd className="verdict-note">Loans needed vs your budget</dd>
          </div>
          <div className="verdict-stat" style={stagger(2)}>
            <dt className="label">Payback ratio</dt>
            <dd className="num verdict-figure">{payback(plan.payback_ratio)}</dd>
            <dd className="verdict-note">Net cost ÷ 6-yr earnings</dd>
          </div>
        </dl>
      </section>

      {/* Narrative: the app's only italic serif prose, under its stamp */}
      <section className="plan-section plan-narrative" aria-labelledby={`${uid}-read`}>
        <div className="plan-section-head">
          <h3 className="label" id={`${uid}-read`}>
            The read
          </h3>
          {hasNarrative && (
            <span className={narrativeStamp(plan).cls}>
              {narrativeStamp(plan).text}
            </span>
          )}
        </div>
        {hasNarrative ? (
          <div className="narrative-body">
            {narrative?.headline?.trim() ? (
              <p className="narrative-headline">{narrative.headline}</p>
            ) : null}
            {narrative?.why?.trim() ? (
              <p className="narrative-why">{narrative.why}</p>
            ) : null}
            {narrative && narrative.risks && narrative.risks.length > 0 ? (
              <div className="risk-group">
                <p className="label">Risks to weigh</p>
                <ul className="risk-list" aria-label="Risks to weigh">
                  {narrative.risks.map((risk, i) => (
                    <li key={`${risk}-${i}`} className="risk-item">
                      {risk}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        ) : (
          <p className="plan-ghost-line">
            No narrative recorded for this plan — the figures above stand on
            their own.
          </p>
        )}
      </section>

      {/* Share row: the co-branded GradBuddy link as a ruled stamp row */}
      <section className="plan-section plan-share" aria-labelledby={`${uid}-share`}>
        <h3 className="label" id={`${uid}-share`}>
          Share
        </h3>
        {link ? (
          <div className="share-row">
            <span className="stamp stamp-ochre share-stamp">Share · Co-branded</span>
            <a
              className="share-link num"
              href={link}
              target="_blank"
              rel="noopener noreferrer"
            >
              {link}
            </a>
            <button
              type="button"
              className="plan-btn-outline copy-btn"
              onClick={handleCopy}
            >
              Copy link
            </button>
            <p className="share-status" role="status">
              {copyState === "copied"
                ? "Link copied to the clipboard."
                : copyState === "manual"
                  ? "Clipboard unavailable — select the link above to copy it."
                  : "Opens the GradBuddy plan, co-branded by GradPath."}
            </p>
          </div>
        ) : (
          <p className="plan-ghost-line">
            Co-branded link not available for this plan — the figures above
            carry the document.
          </p>
        )}
      </section>

      {/* Colophon: system-honesty provenance badges + the creation token */}
      <footer className="plan-colophon">
        {provenance ? (
          <div className="colophon-provenance">
            <p className="label">Provenance</p>
            <ul className="provenance-flags" aria-label="Plan provenance">
              <li className="stamp">
                {provenance.major_matched
                  ? "✓ Major matched"
                  : "— Major unmatched"}
              </li>
              <li className="stamp">
                {provenance.budget_known
                  ? "✓ Budget known"
                  : "— Budget unknown"}
              </li>
              <li className="stamp">
                {provenance.economics_known
                  ? "✓ Economics known"
                  : "— Economics estimated"}
              </li>
              {earningsSourceWords(provenance.earnings_source) && (
                <li className="stamp">
                  Earnings · {earningsSourceWords(provenance.earnings_source)}
                </li>
              )}
            </ul>
          </div>
        ) : null}
        <div className="colophon-meta">
          {date ? (
            <span className="colophon-token">
              Created <span className="num">{date}</span>
            </span>
          ) : null}
          {plan.share_slug?.trim() ? (
            <span className="colophon-token">
              Token <span className="num">{plan.share_slug}</span>
            </span>
          ) : null}
        </div>
      </footer>
    </article>
  );
}

/* --------------------------------------------------------------------------
   PlanCard — the #/plan view: band scaffolding + sheet + action row.
   -------------------------------------------------------------------------- */

export interface PlanCardProps {
  /** The §4.5 financed plan (POST /api/plan response .plan). */
  plan: PlanObject;
  /** Co-branded link from the §4.5 envelope; the plan's own
   *  co_branded_link wins when present. */
  gradbuddyLink?: string | null;
  /** Fired after a successful save (api.savePlan) — the shell routes to
   *  #/saved or refreshes the shelf. Optional: read-only reuse omits it. */
  onSave?: (plan: PlanObject) => void;
  /** Fired on the Compare affordance — the shell routes to #/compare. */
  onCompare?: (plan: PlanObject) => void;
  /** Shell wiring for the route-change focus move (App.tsx headingRef). */
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

type SavePhase =
  | { state: "idle" }
  | { state: "saving" }
  | { state: "saved"; label: string }
  | { state: "error"; error: ApiError };

const LABEL_MAX = 80; // §4.7/§4.9: saved-plan label cap

export default function PlanCard({
  plan,
  gradbuddyLink,
  onSave,
  onCompare,
  headingRef,
}: PlanCardProps) {
  const uid = useId();
  const defaultLabel = plan.college_name?.trim() || "";
  const [label, setLabel] = useState(defaultLabel);
  const [savePhase, setSavePhase] = useState<SavePhase>({ state: "idle" });

  const saving = savePhase.state === "saving";

  function handleSave(): void {
    if (saving) return;
    const trimmed = label.trim();
    setSavePhase({ state: "saving" });
    // api.ts requires the label field; an emptied input falls back to the
    // college-name default, and a null college name to the backend's own
    // "Saved plan" default (§4.7).
    const body: SavePlanBody = {
      plan_id: plan.plan_id,
      label: trimmed || defaultLabel,
    };
    savePlan(body)
      .then(() => {
        setSavePhase({ state: "saved", label: trimmed || defaultLabel || "Saved plan" });
        onSave?.(plan); // shell owns routing — this component never touches the hash
      })
      .catch((err: unknown) => {
        setSavePhase({
          state: "error",
          error:
            err instanceof ApiError
              ? err
              : new ApiError(
                  "request_failed",
                  "The plan could not be saved — please try again.",
                  0,
                ),
        });
      });
  }

  const showActions = Boolean(onSave || onCompare);

  return (
    <section className="view-band" aria-labelledby={`${uid}-title`}>
      <div className="band-inner">
        <p className="marker">
          <span className="num">03</span>
          <span aria-hidden="true">—</span>
          <span>The Artifact</span>
        </p>
        <h1 className="view-title" id={`${uid}-title`} tabIndex={-1} ref={headingRef}>
          The financed plan
        </h1>
        <p className="plan-lead">
          A printed sheet, not a floating card: line items as ruled ledger
          entries, the accounting double rule over the four-year total, and
          every figure in mono. Numbers never come from the AI — the model
          only writes the prose around them.
        </p>

        <PlanSheet plan={plan} gradbuddyLink={gradbuddyLink} />

        {showActions && (
          <div className="plan-actions">
            {onSave && (
              <div className="plan-save-group">
                <div className="plan-field">
                  <label className="label" htmlFor={`${uid}-label`}>
                    Shelf label
                  </label>
                  <input
                    id={`${uid}-label`}
                    className="plan-text-input"
                    type="text"
                    maxLength={LABEL_MAX}
                    placeholder="Label this plan"
                    value={label}
                    disabled={saving}
                    onChange={(e) => {
                      setLabel(e.target.value);
                      if (savePhase.state === "saved" || savePhase.state === "error") {
                        setSavePhase({ state: "idle" });
                      }
                    }}
                  />
                  <p className="plan-counter">
                    <span className="num">{label.length}</span> of{" "}
                    <span className="num">{LABEL_MAX}</span>
                  </p>
                </div>
                <button
                  type="button"
                  className="plan-btn-primary"
                  disabled={saving}
                  onClick={handleSave}
                >
                  {saving ? <span className="num">Saving…</span> : "Save"}
                </button>
              </div>
            )}
            {onCompare && (
              <button
                type="button"
                className="plan-btn-outline"
                onClick={() => onCompare(plan)}
              >
                Compare
              </button>
            )}
          </div>
        )}

        {/* Save feedback: in-flight status, worded confirmation, or the
            rust error band with Retry (designed states, brief §8) */}
        {savePhase.state === "saving" && (
          <p className="plan-save-status" role="status">
            <span className="stamp">Ledger · Saving</span>
            <span className="plan-status-text num">
              Entering this plan on your shelf…
            </span>
          </p>
        )}
        {savePhase.state === "saved" && (
          <p className="plan-save-status plan-save-confirmed" role="status">
            <span className="stamp stamp-pine">✓ Saved</span>
            <span className="plan-status-text">
              {savePhase.label} is on your shelf.
            </span>
          </p>
        )}
        {savePhase.state === "error" && (
          <div className="plan-save-error" role="alert">
            <p className="num plan-error-code">
              {savePhase.error.code.replace(/_/g, " ")}
            </p>
            <p className="plan-error-message">{savePhase.error.message}</p>
            <button
              type="button"
              className="plan-btn-outline"
              onClick={handleSave}
            >
              Retry
            </button>
          </div>
        )}
      </div>
    </section>
  );
}