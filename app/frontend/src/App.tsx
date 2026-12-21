/**
 * GradPath — app shell (tasks.json t02).
 *
 * View state machine over hash routes (#/intake, #/explore, #/plan, #/saved,
 * #/compare, #/share/:slug) driven by lib/router.ts — zero router/state deps
 * (architecture.md §1). The shell carries the Quiet Ledger identity: ruled
 * masthead with a system-honesty stamp slot (live status from /health), a
 * ledger-tab nav, and one ruled band per view.
 *
 * The six view bands below are PLACEHOLDERS: t12–t15 replace their interiors
 * with IntakeView / MajorsView / PlanCard+ShareView / SavedPlansView+CompareView
 * (src/components/*). t16 owns the final integration pass. All styling comes
 * from tokens.css via index.css — no hex, no design values inline.
 */

import { useEffect, useRef, useState } from "react";
import type { ReactNode, RefObject } from "react";
import { getHealth } from "./api";
import type { HealthStatus } from "./api";
import { emitRoute, readRoute, subscribe } from "./lib/router";
import type { Route, ViewName } from "./lib/router";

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

/** One ruled view band: editorial marker line, display title, prose, build note. */
function ViewBand(props: {
  num: string;
  marker: string;
  title: string;
  buildNote: string;
  headingRef: RefObject<HTMLHeadingElement | null>;
  children: ReactNode;
}) {
  const { num, marker, title, buildNote, headingRef, children } = props;
  return (
    <section className="view-band">
      <div className="band-inner">
        <p className="marker">
          <span className="num">{num}</span>
          <span aria-hidden="true">—</span>
          <span>{marker}</span>
        </p>
        <h1 className="view-title" tabIndex={-1} ref={headingRef}>
          {title}
        </h1>
        <div className="view-prose">{children}</div>
        <p className="label build-note">{buildNote}</p>
      </div>
    </section>
  );
}

export default function App() {
  const [route, setRoute] = useState<Route>(() => readRoute());
  const [health, setHealth] = useState<HealthPhase>({ state: "probing" });
  const headingRef = useRef<HTMLHeadingElement | null>(null);
  const firstRender = useRef(true);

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
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    headingRef.current?.focus();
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
        {/* t12 replaces this band with <IntakeView /> (src/components/IntakeView.tsx) */}
        {route.view === "intake" && (
          <ViewBand
            num="01"
            marker="Intake"
            title="The first line"
            buildNote="Placeholder · replaced by t12 — IntakeView"
            headingRef={headingRef}
          >
            <p className="lead">
              One sentence in, a financed plan out. The intake surface is a ruled ledger
              line — the student&apos;s sentence literally becomes the first entry in the
              ledger.
            </p>
            <p>
              Dual path: <strong>SAY IT</strong> (a chat line parsed by the local model,
              with a deterministic keyword fallback when the AI is down) or{" "}
              <strong>FILL IT</strong> (interests, a mono budget figure, preference
              stamp-toggles). The parsed result echoes back as ruled ledger entries with
              mono category codes — &ldquo;we heard you&rdquo; as typography.
            </p>
          </ViewBand>
        )}

        {/* t13 replaces this band with <MajorsView /> (src/components/MajorsView.tsx) */}
        {route.view === "explore" && (
          <ViewBand
            num="02"
            marker="The Ledger of Majors"
            title="The ledger of majors"
            buildNote="Placeholder · replaced by t13 — MajorsView"
            headingRef={headingRef}
          >
            <p className="lead">
              Full-width ruled rows, not a card grid: each major is a row of name, mono
              CIP code, and small-caps category over three hand-rolled data columns.
            </p>
            <p>
              The signature viz: cost, earnings, and graduation bars — with the dashed
              budget-threshold line drawn across the cost bar, so &ldquo;does this
              fit?&rdquo; is visible inside the data itself. Real numbers right-aligned
              in mono, never inside a bar.
            </p>
          </ViewBand>
        )}

        {/* t14 replaces this band with <PlanCard /> (src/components/PlanCard.tsx) */}
        {route.view === "plan" && (
          <ViewBand
            num="03"
            marker="The Artifact"
            title="The financed plan"
            buildNote="Placeholder · replaced by t14 — PlanCard"
            headingRef={headingRef}
          >
            <p className="lead">
              A printed sheet, not a floating card: hairline border, the only elevation
              in the app (paper-on-desk), and line items set as ledger rows — grant aid
              signed and accented, loans in ochre.
            </p>
            <p>
              The accounting double rule closes the totals; headline figures stand in
              mono at display size; the narrative is the app&apos;s only italic serif
              prose. A source stamp shows GradBuddy provenance (live / cached /
              deterministic), and the co-branded link plus save affordances are always
              visible, never icon-only.
            </p>
          </ViewBand>
        )}

        {/* t14 replaces this band with <ShareView /> (src/components/ShareView.tsx) */}
        {route.view === "share" && (
          <ViewBand
            num="06"
            marker="Shared Plan"
            title="The document at a glance"
            buildNote="Placeholder · replaced by t14 — ShareView"
            headingRef={headingRef}
          >
            <p className="lead">
              Journey B: the read-only sheet a counselor or parent opens from a share
              link — no save or edit chrome, just the plan, the co-brand stamp row, and
              an ADJUST affordance that opens the form path.
            </p>
            <p>
              A bad slug never hits a browser default: it renders a designed ledger 404
              (rust hairline band, one accent-outline action, &ldquo;START A NEW
              PLAN&rdquo;).
            </p>
          </ViewBand>
        )}

        {/* t15 replaces this band with <SavedPlansView /> (src/components/SavedPlansView.tsx) */}
        {route.view === "saved" && (
          <ViewBand
            num="04"
            marker="The Shelf"
            title="The shelf"
            buildNote="Placeholder · replaced by t15 — SavedPlansView"
            headingRef={headingRef}
          >
            <p className="lead">
              A shelf of ruled ledger rows: inline-editable label (mono character
              counter, 80 max), college + major beneath, 4-year total right-aligned in
              mono, saved date in mono-sm.
            </p>
            <p>
              Actions stay worded — OPEN, DELETE — with a ledger-mark checkbox for
              compare selection; picking 2–3 plans raises the ruled compare tray, the
              bridge to the decision surface.
            </p>
          </ViewBand>
        )}

        {/* t15 replaces this band with <CompareView /> (src/components/CompareView.tsx) */}
        {route.view === "compare" && (
          <ViewBand
            num="05"
            marker="The Decision Surface"
            title="The decision surface"
            buildNote="Placeholder · replaced by t15 — CompareView"
            headingRef={headingRef}
          >
            <p className="lead">
              The densest screen: a true semantic table — 2–3 plan columns against fixed
              rows (4-yr total, projected earnings, debt load, payback ratio), sticky
              label column on horizontal scroll.
            </p>
            <p>
              The deltas ARE the product: signed mono figures with small-caps row
              labels, direction worded or marked (+/− signs, ruled triangle) — never
              color alone. Below the table, the verdict band: plain-language tradeoff
              sentences in italic serif with a source stamp (QWEN · LIVE or
              TEMPLATE · OFFLINE).
            </p>
          </ViewBand>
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