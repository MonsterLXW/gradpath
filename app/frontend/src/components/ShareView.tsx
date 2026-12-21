/**
 * GradPath — ShareView (tasks.json t14): the read-only partner view,
 * Journey B (design brief §6.4, architecture §4.6).
 *
 * The counselor/parent opens a share link and lands on the SAME printed
 * sheet PlanCard writes — centered at document measure in a ruled band,
 * under a small-caps "SHARED PLAN · READ-ONLY" strip with the ochre
 * co-brand stamp and the mono link token. No save/compare chrome: the
 * partner reviews the figures, the narrative, and the co-branded link.
 * An optional ADJUST affordance (shell-wired onAdjust) opens the form path
 * to re-generate — read-only until acted.
 *
 * Data flow: the component fetches GET /api/share/{slug} itself via api.ts
 * (§4.6, zero LLM calls). The typed client predates the wrapped share
 * envelope the backend ships ({plan, college_name, major_name,
 * gradbuddy_link}), so the payload is unwrapped defensively here — the
 * t13 extend-locally pattern; api.ts stays untouched. Degraded payloads
 * (null names, missing provenance) render worded ghosts via PlanSheet,
 * never "null"/"NaN".
 *
 * Designed states: loading (ledger-voice sheet skeleton + ruled-line
 * sweep), 404 share_not_found (designed ledger 404 — rust hairline band,
 * small-caps code + Newsreader title "This share link has expired or never
 * existed", one accent-outline action), a missing slug token (worded
 * variant), and generic error (envelope message + Retry). The component
 * never touches the hash router — shell callbacks own navigation.
 */

import { useEffect, useId, useState } from "react";
import type { RefObject } from "react";
import { ApiError, share } from "../api";
import type { ShareResponse } from "../api";
import { PlanSheet } from "./PlanCard";
import type { PlanObject } from "./PlanCard";
import "./ShareView.css";

/** The §4.6 share envelope as the backend ships it: the full plan object
 *  plus the guaranteed names + co-branded link at top level. api.ts types
 *  ShareResponse as a flat FinancedPlan (pre-envelope); the union keeps the
 *  unwrap honest for both shapes. */
interface ShareEnvelope {
  plan?: PlanObject | null;
  college_name?: string | null;
  major_name?: string | null;
  gradbuddy_link?: string | null;
}

type Phase =
  | { state: "loading" }
  | { state: "ready"; plan: PlanObject; gradbuddyLink: string | null }
  | { state: "notfound"; reason: "slug" | "missing" }
  | { state: "error"; error: ApiError };

/**
 * Unwrap the §4.6 payload: prefer the wrapped envelope's plan (and its
 * guaranteed names/link), fall back to a flat FinancedPlan shape. Absent
 * fields degrade to null — PlanSheet renders worded ghosts for those.
 */
function unwrapShare(raw: ShareResponse | ShareEnvelope): {
  plan: PlanObject;
  gradbuddyLink: string | null;
} {
  const candidate = (raw ?? {}) as ShareEnvelope;
  const plan = (candidate.plan ?? (raw as PlanObject | null) ?? {}) as PlanObject;
  const gradbuddyLink =
    candidate.gradbuddy_link ?? plan.co_branded_link ?? null;
  // The envelope's names win when the inner plan degraded (backend
  // guarantees them at top level); otherwise the plan's own names stand.
  return {
    plan: {
      ...plan,
      college_name: plan.college_name ?? candidate.college_name ?? null,
      major_name: plan.major_name ?? candidate.major_name ?? null,
    },
    gradbuddyLink,
  };
}

export interface ShareViewProps {
  /** The 8-char share token from the route (#/share/:slug). */
  slug?: string;
  /** Fired by the 404 "Start a new plan" action — shell routes to intake. */
  onBack?: () => void;
  /** Fired by the ADJUST affordance — shell opens the form path (§6.4).
   *  Optional: the read-only sheet stands alone without it. */
  onAdjust?: () => void;
  /** Shell wiring for the route-change focus move (App.tsx headingRef). */
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

export default function ShareView({ slug, onBack, onAdjust, headingRef }: ShareViewProps) {
  const uid = useId();
  const [reloadToken, setReloadToken] = useState(0);
  const [phase, setPhase] = useState<Phase>(
    slug ? { state: "loading" } : { state: "notfound", reason: "missing" },
  );

  const token = slug?.trim() || "";

  // §4.6 fetch on mount + whenever the token (or the retry lever) changes.
  // Zero LLM calls server-side; the component never touches the hash.
  useEffect(() => {
    if (!token) {
      // no token in the link: the designed no-token state, no fetch
      setPhase({ state: "notfound", reason: "missing" });
      return;
    }
    let cancelled = false;
    setPhase({ state: "loading" });
    share(token)
      .then((res) => {
        if (cancelled) return;
        const { plan, gradbuddyLink } = unwrapShare(res);
        setPhase({ state: "ready", plan, gradbuddyLink });
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const apiError =
          err instanceof ApiError
            ? err
            : new ApiError(
                "request_failed",
                "The shared plan could not be read — please try again.",
                0,
              );
        setPhase(
          apiError.code === "share_not_found" || apiError.status === 404
            ? { state: "notfound", reason: "slug" }
            : { state: "error", error: apiError },
        );
      });
    return () => {
      cancelled = true;
    };
  }, [token, reloadToken]);

  function handleRetry(): void {
    setReloadToken((t) => t + 1);
  }

  const notFound =
    phase.state === "notfound"
      ? {
          reason: phase.reason,
          title:
            phase.reason === "missing"
              ? "This share link is missing its token."
              : "This share link has expired or never existed.",
          note:
            phase.reason === "missing"
              ? "A shared plan link carries an 8-character token — ask for the full link, or start a new plan."
              : "Shared plans are read-only documents. Ask for a fresh link, or start a new plan from one sentence.",
        }
      : null;

  return (
    <section className="view-band" aria-labelledby={`${uid}-title`}>
      <div className="band-inner share-band-inner">
        <p className="marker">
          <span className="num">06</span>
          <span aria-hidden="true">—</span>
          <span>Shared Plan</span>
        </p>
        <h1 className="view-title" id={`${uid}-title`} tabIndex={-1} ref={headingRef}>
          The document at a glance
        </h1>

        {/* Read-only strip: Journey B chrome — what this document is */}
        <div className="share-strip">
          <p className="label share-strip-label">Shared plan · Read-only</p>
          <div className="share-strip-marks">
            {token && (
              <span className="share-slug num">Link · {token}</span>
            )}
            <span className="stamp stamp-ochre">Co-branded · GradBuddy</span>
          </div>
        </div>

        {/* Loading: ledger-voice sheet skeleton — ruled ghost bands mirror
            the sheet anatomy (masthead, rows, totals, narrative) + sweep */}
        {phase.state === "loading" && (
          <div className="share-loading" role="status">
            <div className="share-loading-line">
              <span className="stamp">Ledger · Fetching</span>
              <span className="share-loading-text">
                Opening the shared plan…
              </span>
            </div>
            <div className="share-sweep" aria-hidden="true">
              <div className="share-sweep-line" />
            </div>
            <div className="share-skeleton" aria-hidden="true">
              <div className="sk-masthead">
                <div className="sk-college" />
                <div className="sk-stamps">
                  <span className="sk-stamp" />
                  <span className="sk-stamp" />
                </div>
              </div>
              <div className="sk-rows">
                <div className="sk-row" />
                <div className="sk-row" />
                <div className="sk-row" />
              </div>
              <div className="sk-total" />
              <div className="sk-verdict">
                <span className="sk-stat" />
                <span className="sk-stat" />
                <span className="sk-stat" />
              </div>
              <div className="sk-narrative" />
            </div>
          </div>
        )}

        {/* 404 / missing token: the designed ledger 404 (brief §6.4) — rust
            hairline band, small-caps code, Newsreader title, one action */}
        {notFound && (
          <div className="share-notfound" role="alert">
            <p className="num share-notfound-code">Share not found</p>
            <p className="share-notfound-title">{notFound.title}</p>
            <p className="share-notfound-note">{notFound.note}</p>
            {onBack && (
              <button
                type="button"
                className="share-btn-accent"
                onClick={onBack}
              >
                Start a new plan
              </button>
            )}
          </div>
        )}

        {/* Generic error: the envelope message in the ledger voice + Retry */}
        {phase.state === "error" && (
          <div className="share-error" role="alert">
            <p className="num share-error-code">
              {phase.error.code.replace(/_/g, " ")}
            </p>
            <p className="share-error-message">{phase.error.message}</p>
            <button
              type="button"
              className="share-btn-outline"
              onClick={handleRetry}
            >
              Retry
            </button>
          </div>
        )}

        {/* Ready: the same printed sheet, read-only — no save/compare chrome */}
        {phase.state === "ready" && (
          <>
            <PlanSheet plan={phase.plan} gradbuddyLink={phase.gradbuddyLink} />
            {onAdjust && (
              <div className="share-adjust">
                <button
                  type="button"
                  className="share-btn-outline"
                  onClick={onAdjust}
                >
                  Adjust
                </button>
                <p className="share-adjust-note">
                  Opens the intake to re-generate with new constraints — this
                  shared document stays read-only until you act.
                </p>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}