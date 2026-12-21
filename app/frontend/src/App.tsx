/**
 * GradPath — app shell (tasks.json t02 shell + t16 integration).
 *
 * View state machine over hash routes (#/intake, #/explore, #/plan, #/saved,
 * #/compare, #/share/:slug) driven by lib/router.ts — zero router/state deps
 * (architecture.md §1). The shell carries the Quiet Ledger identity: ruled
 * masthead with a system-honesty stamp slot (live status from /health), a
 * ledger-tab nav, and one ruled band per view.
 *
 * t16 integration: the six view components (src/components/*) replace the t02
 * placeholder bands, and the shell owns the demo-arc session state — intake
 * result, college/major selection, generated plan, compare source — so every
 * handoff routes + carries context and nothing else (views self-fetch;
 * components never touch the hash):
 *
 *   #/intake   IntakeView      onIntake(result)    → store the reading, → #/explore
 *   #/explore  MajorsView      onSelect(selection) → POST /api/plan,     → #/plan
 *   #/plan     PlanCard        onSave / onCompare  → #/saved · #/compare (with the plan)
 *   #/saved    SavedPlansView  onOpen / onCompare  → #/share/:slug or #/plan · #/intake · #/compare (ids)
 *   #/compare  CompareView     onBack              → #/saved
 *   #/share    ShareView       onBack / onAdjust   → #/intake (the form path)
 *
 * The #/plan fetch is shell work (POST /api/plan on college select), so the
 * plan route's loading / error / empty bands live in the shell — same ledger
 * vocabulary as the components' own designed states (design brief §8).
 *
 * A11y pass (t16): skip-to-content link, header/nav/main/footer landmarks,
 * focus moves to the view h1 on route change (and across the plan route's
 * phase swaps, so the loading band's heading hands focus to the sheet's),
 * and a polite live region announces each new view. First load stays quiet —
 * the skip link keeps the first Tab (t02 law).
 */

import { useEffect, useId, useRef, useState } from "react";
import type { RefObject } from "react";
import { ApiError, getHealth, plan } from "./api";
import type { HealthStatus, IntakeResult, PlanRequest } from "./api";
import { emitRoute, navigate, readRoute, subscribe } from "./lib/router";
import type { Route, ViewName } from "./lib/router";
import CompareView from "./components/CompareView";
import IntakeView from "./components/IntakeView";
import MajorsView from "./components/MajorsView";
import type { MajorsSelection } from "./components/MajorsView";
import PlanCard from "./components/PlanCard";
import type { PlanObject } from "./components/PlanCard";
import SavedPlansView from "./components/SavedPlansView";
import type { ShelfEntry } from "./components/SavedPlansView";
import ShareView from "./components/ShareView";

/** Honest health-stamp states: probing → live | offline | unknown (fetch failed). */
type HealthPhase =
  | { state: "probing" }
  | { state: "live"; health: HealthStatus }
  | { state: "offline"; health: HealthStatus }
  | { state: "unknown" };

const NAV_ITEMS: { view: ViewName; num: string; label: string }[] = [
  { view: "intake", num: "01", label: "Intake" },
  { view: "explore", num: "02", label: "Majors" },
  { view: "plan", num: "03", label: "Plan" },
  { view: "saved", num: "04", label: "Saved" },
  { view: "compare", num: "05", label: "Compare" },
];

/** Route-change announcements for the polite live region (t16 a11y pass):
 *  each view named in the ledger's editorial voice. */
const VIEW_ANNOUNCEMENTS: Record<ViewName, string> = {
  intake: "Intake — the first line",
  explore: "Majors — the ledger of majors",
  plan: "Plan — the financed plan",
  saved: "Saved — the shelf",
  compare: "Compare — the decision surface",
  share: "Shared plan — read-only",
};

/* --------------------------------------------------------------------------
   Shell-owned session state for the demo arc (architecture.md §1: in-memory
   session state, no external state library). Views self-fetch; the shell
   only routes + carries context (t12–t15 law).
   -------------------------------------------------------------------------- */

/** The #/plan route's fetch phase — POST /api/plan is shell work (the
 *  college/major selection maps 1:1 onto the §4.5 request body). */
type PlanPhase =
  | { state: "idle" } // deep link, nothing selected yet
  | { state: "loading" }
  | { state: "ready"; plan: PlanObject; gradbuddyLink: string | null }
  | { state: "error"; error: ApiError };

/** What the #/compare route weighs: saved ids from the shelf, or the
 *  generated plan handed over by the sheet's Compare action. */
type CompareSource =
  | { kind: "ids"; ids: string[] }
  | { kind: "plans"; plans: PlanObject[] };

/**
 * Ledger masthead status stamp (design brief §5): system honesty as letterpress —
 * words, never a colored dot alone (brief §10.9). aria-live announces probe results.
 */
function HealthStamp({ phase }: { phase: HealthPhase }) {
  const stamp =
    phase.state === "probing"
      ? { text: "AI · PROBING…", cls: "stamp", meta: "GET /health" }
      : phase.state === "live"
        ? { text: "AI · LIVE", cls: "stamp stamp-pine", meta: phase.health.llm_model }
        : phase.state === "offline"
          ? { text: "AI · OFFLINE", cls: "stamp stamp-ochre", meta: "template fallbacks keep the loop running" }
          : { text: "STATUS · UNKNOWN", cls: "stamp stamp-rust", meta: "backend unreachable — reload to retry" };
  return (
    <div className="masthead-status" aria-live="polite">
      <span className={stamp.cls}>{stamp.text}</span>
      <span className="stamp-meta num">{stamp.meta}</span>
    </div>
  );
}

/**
 * Shell-owned #/plan states (loading / error / empty) — the band scaffolding
 * matches PlanCard's (marker 03 + the same h1) so the swap from the computing
 * band to the printed sheet feels continuous (demo-arc law, t16).
 */
function PlanRouteBand(props: {
  phase: PlanPhase;
  headingRef: RefObject<HTMLHeadingElement | null>;
  onRetry: () => void;
  onStart: () => void;
}) {
  const uid = useId();
  const { phase, headingRef, onRetry, onStart } = props;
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

        {/* Loading: in-flight stamp + indeterminate ruled-line sweep (brief §7) */}
        {phase.state === "loading" && (
          <>
            <p className="route-status" role="status">
              <span className="stamp">Ledger · Computing</span>
              <span className="route-status-text">
                Costing four years, grant aid, and the debt line…
              </span>
            </p>
            <div className="route-sweep" aria-hidden="true">
              <div className="route-sweep-line" />
            </div>
          </>
        )}

        {/* Error: the envelope message in the ledger voice, rust accent + Retry */}
        {phase.state === "error" && (
          <div className="route-error" role="alert">
            <p className="num route-error-code">
              {phase.error.code.replace(/_/g, " ")}
            </p>
            <p className="route-error-message">{phase.error.message}</p>
            <button type="button" className="route-btn-outline" onClick={onRetry}>
              Retry
            </button>
          </div>
        )}

        {/* Empty: a deep link with nothing selected yet — guidance + the
            accent action back to the first line */}
        {phase.state === "idle" && (
          <div className="route-empty">
            <p className="route-empty-title">No plan generated yet.</p>
            <p className="route-empty-note">
              The financed plan is generated from a college pick in the ledger
              of majors — one sentence in, costs, grants, and loans out.
            </p>
            <button type="button" className="route-btn-primary" onClick={onStart}>
              Start from Intake
            </button>
          </div>
        )}
      </div>
    </section>
  );
}

export default function App() {
  const [route, setRoute] = useState<Route>(() => readRoute());
  const [health, setHealth] = useState<HealthPhase>({ state: "probing" });

  /* Demo-arc session state (the shell's only state beyond route + health). */
  const [intakeResult, setIntakeResult] = useState<IntakeResult | null>(null);
  const [selection, setSelection] = useState<MajorsSelection | null>(null);
  const [planPhase, setPlanPhase] = useState<PlanPhase>({ state: "idle" });
  const [compareSource, setCompareSource] = useState<CompareSource | null>(null);
  const [announcement, setAnnouncement] = useState("");

  const headingRef = useRef<HTMLHeadingElement | null>(null);
  const firstRender = useRef(true);
  const firstAnnounce = useRef(true);

  // Hash routing: nav links and browser back/forward all flow through hashchange.
  useEffect(() => subscribe(setRoute), []);

  // System-honesty stamp: probe /health once on mount; degrade honestly.
  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then((h) => {
        if (!cancelled) setHealth({ state: h.llm_reachable ? "live" : "offline", health: h });
      })
      .catch(() => {
        if (!cancelled) setHealth({ state: "unknown" });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Move focus to the new view's title on route change (architecture §11) —
  // never on first load, which would steal the first Tab from the skip link.
  // The plan-phase key extends the move: the shell's loading/error/empty
  // bands share the sheet's h1, and focus must follow it across the swap
  // (otherwise the unmounting band's heading strands focus on <body>).
  const planPhaseKey = route.view === "plan" ? planPhase.state : "";
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    headingRef.current?.focus();
  }, [route.view, planPhaseKey]);

  // Route-change announcement (t16 a11y pass): the polite live region names
  // the new view; the first load stays quiet (the page itself is the first read).
  useEffect(() => {
    if (firstAnnounce.current) {
      firstAnnounce.current = false;
      return;
    }
    setAnnouncement(`View: ${VIEW_ANNOUNCEMENTS[route.view]}`);
  }, [route.view]);

  // theme-color straight from the token (no hex outside tokens.css — brief §4 rule).
  useEffect(() => {
    const paper = getComputedStyle(document.documentElement)
      .getPropertyValue("--color-paper")
      .trim();
    if (!paper) return;
    let meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) {
      meta = document.createElement("meta");
      meta.setAttribute("name", "theme-color");
      document.head.appendChild(meta);
    }
    meta.setAttribute("content", paper);
  }, []);

  /* --- demo-arc handoffs (route + carry context; views self-fetch) -------- */

  /** IntakeView parsed a sentence/form → store the reading, open the majors. */
  function handleIntake(result: IntakeResult): void {
    setIntakeResult(result);
    navigate("explore");
  }

  /** MajorsView row activated → POST /api/plan with the carried reading,
   *  then open the artifact (the shell owns this fetch — t16 spec). */
  function handleSelect(majorSelection: MajorsSelection): void {
    setSelection(majorSelection);
    runPlanRequest(majorSelection);
    navigate("plan");
  }

  /** The §4.5 request: the selection's college + major, enriched with the
   *  intake context when the arc carried one (deep links degrade to the
   *  backend's own defaults — budget_per_year defaults server-side). */
  function runPlanRequest(majorSelection: MajorsSelection): void {
    setPlanPhase({ state: "loading" });
    const body: PlanRequest = {
      college_id: majorSelection.college_id,
      cip_code: majorSelection.cip_code,
    };
    if (intakeResult?.interests?.length) {
      body.interests = intakeResult.interests;
    }
    if (intakeResult?.budget_per_year != null) {
      body.budget_per_year = intakeResult.budget_per_year;
    }
    plan(body)
      .then((res) =>
        setPlanPhase({
          state: "ready",
          plan: res.plan,
          gradbuddyLink: res.gradbuddy_link ?? null,
        }),
      )
      .catch((err: unknown) =>
        setPlanPhase({
          state: "error",
          error:
            err instanceof ApiError
              ? err
              : new ApiError(
                  "request_failed",
                  "The plan could not be generated — please try again.",
                  0,
                ),
        }),
      );
  }

  /** PlanCard persisted the sheet (api.savePlan already succeeded) → shelf. */
  function handleSaved(): void {
    navigate("saved");
  }

  /** PlanCard's Compare action → the decision surface carrying the plan. */
  function handleCompareFromPlan(generatedPlan: PlanObject): void {
    setCompareSource({ kind: "plans", plans: [generatedPlan] });
    navigate("compare");
  }

  /** SavedPlansView row opened → the read-only share document when the
   *  entry carries a slug, else the plan route; the empty-state action
   *  (entry === null) opens the first line. */
  function handleOpenEntry(entry: ShelfEntry | null): void {
    if (!entry) {
      navigate("intake");
      return;
    }
    const slug = entry.plan.share_slug?.trim();
    if (slug) navigate("share", slug);
    else navigate("plan");
  }

  /** SavedPlansView compare CTA → the decision surface carrying the ids. */
  function handleCompareFromShelf(ids: string[]): void {
    setCompareSource({ kind: "ids", ids });
    navigate("compare");
  }

  return (
    <>
      <a
        className="skip-to-content"
        href="#main"
        onClick={(e) => {
          // preventDefault keeps the hash router from reading "#main" as a route.
          e.preventDefault();
          const main = document.getElementById("main");
          main?.focus();
          main?.scrollIntoView({ block: "start" });
        }}
      >
        Skip to content
      </a>

      <header className="masthead">
        <div className="band-inner masthead-inner">
          <div className="masthead-id">
            <p className="wordmark">GradPath</p>
            <p className="label descriptor">Education Decision Ledger</p>
          </div>
          <HealthStamp phase={health} />
        </div>
      </header>

      <nav className="viewnav" aria-label="GradPath views">
        <div className="band-inner">
          <ul>
            {NAV_ITEMS.map((item) => (
              <li key={item.view}>
                <a
                  href={emitRoute(item.view)}
                  aria-current={route.view === item.view ? "page" : undefined}
                >
                  <span className="num" aria-hidden="true">
                    {item.num}
                  </span>
                  {item.label}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </nav>

      <main id="main" className="view-main" tabIndex={-1}>
        {/* Route-change announcements (t16 a11y pass) — polite, worded. */}
        <p className="sr-only" role="status" aria-live="polite">
          {announcement}
        </p>

        {/* 01 — Intake: the first line (t12). onIntake carries the reading. */}
        {route.view === "intake" && (
          <IntakeView onIntake={handleIntake} headingRef={headingRef} />
        )}

        {/* 02 — Majors: the ledger of majors (t13). The shell carries the
            intake context; the component self-fetches §4.3. */}
        {route.view === "explore" && (
          <MajorsView
            intake={intakeResult ?? undefined}
            onSelect={handleSelect}
            headingRef={headingRef}
          />
        )}

        {/* 03 — Plan: the artifact (t14). Ready → the sheet; otherwise the
            shell's computing/error/empty bands (the §4.5 fetch is shell work). */}
        {route.view === "plan" &&
          (planPhase.state === "ready" ? (
            <PlanCard
              plan={planPhase.plan}
              gradbuddyLink={planPhase.gradbuddyLink}
              onSave={handleSaved}
              onCompare={handleCompareFromPlan}
              headingRef={headingRef}
            />
          ) : (
            <PlanRouteBand
              phase={planPhase}
              headingRef={headingRef}
              onRetry={() => selection && runPlanRequest(selection)}
              onStart={() => navigate("intake")}
            />
          ))}

        {/* 04 — Saved: the shelf (t15). The component self-fetches §4.8. */}
        {route.view === "saved" && (
          <SavedPlansView
            onOpen={handleOpenEntry}
            onCompare={handleCompareFromShelf}
            headingRef={headingRef}
          />
        )}

        {/* 05 — Compare: the decision surface (t15). ids from the shelf, or
            the generated plan from the sheet's Compare action. */}
        {route.view === "compare" && (
          <CompareView
            ids={compareSource?.kind === "ids" ? compareSource.ids : undefined}
            plans={
              compareSource?.kind === "plans" ? compareSource.plans : undefined
            }
            onBack={() => navigate("saved")}
            headingRef={headingRef}
          />
        )}

        {/* 06 — Share: the document at a glance (t14, Journey B). Standalone
            link view — no intake state required; the slug rides the hash. */}
        {route.view === "share" && (
          <ShareView
            slug={route.param}
            onBack={() => navigate("intake")}
            onAdjust={() => navigate("intake")}
            headingRef={headingRef}
          />
        )}
      </main>

      <footer className="ledger-footer">
        <div className="band-inner">
          <p className="label">GradPath · Quiet Ledger</p>
          <p className="footer-note">
            Numbers never come from the AI — costs, earnings, and debt are computed
            deterministically; the model only writes prose around them. Every upstream
            has a cached fallback, so the ledger always balances.
          </p>
        </div>
      </footer>
    </>
  );
}