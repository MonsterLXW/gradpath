/**
 * GradPath — SavedPlansView (tasks.json t15): the shelf — saved-plan
 * management (design brief §6.5, architecture §4.8–§4.10).
 *
 * The shelf is a stack of ruled ledger ROWS, not cards: each row carries a
 * ledger-mark checkbox (square, ink outline, accent fill + paper check when
 * selected), the shelf label in the display voice (inline-renameable, ≤80
 * chars with a mono counter and worded validation), college + major in the
 * body voice, the key figures in right-aligned mono (four-year total, debt
 * load, payback ratio — via lib/format), and the saved date in mono-sm.
 * Row actions stay worded — OPEN, RENAME, DELETE with confirm-in-UI (never
 * window.confirm). Selecting 2–3 plans raises the compare tray (ruled top
 * edge, --shadow-tray, --z-tray): "COMPARE · n OF 3 SELECTED" + accent CTA
 * + clear — the bridge to CompareView. The 2–3 cap is enforced in the UI
 * (counter + further checkboxes disabled with a worded hint).
 *
 * Data flow: the component fetches GET /api/saved-plans via api.ts (§4.8),
 * rename fires PUT (§4.9), delete fires DELETE (§4.10, 204 → the row
 * leaves the shelf). It never touches the hash router — shell callbacks
 * own navigation (t12–t14 law). api.ts's SavedPlanSummary is the
 * conservative floor; the settled contract ships a PlanObject-shaped plan
 * summary, read defensively via the local ShelfEntry extension (t13/t14
 * pattern — api.ts stays untouched).
 *
 * Designed states: loading (ledger-voice shelf skeleton + ruled-line
 * sweep), error (rust band: envelope code + message + Retry), empty
 * (ruled blank shelf, ghost line "No plans saved yet — generate one from
 * Intake" + accent "Start a plan" action → onOpen(null)). Styling is
 * tokens-only; structural dimensions are commented where they depart from
 * the spacing scale.
 */

import { useEffect, useId, useState } from "react";
import type { CSSProperties, RefObject } from "react";
import { ApiError, deleteSaved, savedPlans, updateSaved } from "../api";
import type { SavedPlan, SavedPlanSummary } from "../api";
import type { PlanObject } from "./PlanCard";
import { money, payback } from "../lib/format";
import "./SavedPlansView.css";

/** §4.8 shelf row as the settled backend contract ships it: the plan field
 *  is the full PlanObject (join-resolved names + the headline figures the
 *  compare math reads). api.ts's SavedPlanSummary is the conservative
 *  floor; everything past it is optional so an older payload still renders
 *  (the format helpers ghost a missing figure rather than printing null). */
export interface ShelfEntry extends SavedPlan {
  plan: SavedPlanSummary & Partial<PlanObject>;
}

export interface SavedPlansViewProps {
  /** Fired by a row's OPEN action — the shell routes to the plan document
   *  (#/share/:slug or #/plan). The empty-state "Start a plan" action fires
   *  onOpen(null): the shell opens intake/plan generation. Optional: a
   *  read-only shelf stands alone without it. */
  onOpen?: (entry: ShelfEntry | null) => void;
  /** Fired by the compare CTA at 2–3 selected — the shell routes to
   *  #/compare carrying the saved ids in shelf order. */
  onCompare?: (ids: string[]) => void;
  /** Shell wiring for the route-change focus move (App.tsx headingRef). */
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

/** §4.7/§4.9: the shelf-label cap. §6.5: compare takes 2–3 plans. */
const LABEL_MAX = 80;
const SELECT_MIN = 2;
const SELECT_MAX = 3;

type Phase =
  | { state: "loading" }
  | { state: "ready"; rows: ShelfEntry[] }
  | { state: "error"; error: ApiError };

/** Wrap a non-ApiError rejection honestly (t12–t14 pattern). */
function toApiError(err: unknown, fallbackMessage: string): ApiError {
  return err instanceof ApiError
    ? err
    : new ApiError("request_failed", fallbackMessage, 0);
}

/** Stagger index custom property (token-driven delay lives in the CSS). */
function stagger(i: number): CSSProperties {
  return { "--i": String(i) } as CSSProperties;
}

/** Colophon date: ISO-8601 UTC → its date part; absent degrades to the
 *  ledger ghost (honesty, not a fake date). */
function shelfDate(iso?: string | null): string {
  return iso && iso.length >= 10 ? iso.slice(0, 10) : "—";
}

/** Worded tray hint per selection count — the cap is communicated in
 *  words, never color alone (brief §10.5). */
function trayHint(count: number): string {
  if (count <= 1)
    return "One more — a comparison needs at least two plans.";
  if (count === 2) return "Ready — two plans make a decision row.";
  return "Shelf limit — three plans is the ledger's compare row; deselect one to swap.";
}

export default function SavedPlansView({
  onOpen,
  onCompare,
  headingRef,
}: SavedPlansViewProps) {
  const uid = useId();
  const [phase, setPhase] = useState<Phase>({ state: "loading" });
  const [reloadToken, setReloadToken] = useState(0);
  const [selected, setSelected] = useState<string[]>([]);
  const [editing, setEditing] = useState<{ savedId: string; draft: string } | null>(null);
  const [editError, setEditError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  // §4.8 fetch on mount + whenever the retry lever changes. Zero LLM calls
  // server-side; the component never touches the hash.
  useEffect(() => {
    let cancelled = false;
    setPhase({ state: "loading" });
    setSelected([]);
    setEditing(null);
    setEditError(null);
    setConfirming(null);
    setDeleteError(null);
    savedPlans()
      .then((rows) => {
        if (!cancelled) setPhase({ state: "ready", rows });
      })
      .catch((err: unknown) => {
        if (!cancelled)
          setPhase({
            state: "error",
            error: toApiError(err, "The shelf could not be read — please try again."),
          });
      });
    return () => {
      cancelled = true;
    };
  }, [reloadToken]);

  /* --- shelf-row behavior -------------------------------------------------- */

  function toggleSelect(savedId: string): void {
    setSelected((prev) =>
      prev.includes(savedId)
        ? prev.filter((id) => id !== savedId)
        : prev.length >= SELECT_MAX
          ? prev
          : [...prev, savedId],
    );
  }

  function clearSelection(): void {
    setSelected([]);
  }

  function startRename(entry: ShelfEntry): void {
    setEditing({ savedId: entry.saved_id, draft: entry.label });
    setEditError(null);
  }

  function cancelRename(): void {
    setEditing(null);
    setEditError(null);
  }

  /** §4.9 inline relabel: worded validation first, then the PUT; a failed
   *  PUT keeps the editor open with the envelope message (retry = Save). */
  function saveRename(): void {
    if (!editing) return;
    const trimmed = editing.draft.trim();
    if (!trimmed) {
      setEditError("Give the shelf row a label — a few words is plenty.");
      return;
    }
    if (trimmed.length > LABEL_MAX) {
      setEditError(
        `Keep the label to ${LABEL_MAX} characters or fewer — the counter shows the line.`,
      );
      return;
    }
    const { savedId } = editing;
    updateSaved(savedId, trimmed)
      .then((res) => {
        setPhase((prev) =>
          prev.state === "ready"
            ? {
                state: "ready",
                rows: prev.rows.map((r) =>
                  r.saved_id === savedId
                    ? { ...r, label: res.label?.trim() || trimmed }
                    : r,
                ),
              }
            : prev,
        );
        setEditing(null);
        setEditError(null);
      })
      .catch((err: unknown) => {
        setEditError(
          toApiError(err, "The label could not be saved — please try again.").message,
        );
      });
  }

  function startDelete(entry: ShelfEntry): void {
    setConfirming(entry.saved_id);
    setDeleteError(null);
  }

  function cancelDelete(): void {
    setConfirming(null);
    setDeleteError(null);
  }

  /** §4.10: confirm-in-UI (never window.confirm); the 204 leaves the row
   *  off the shelf and out of the selection. */
  function confirmDelete(entry: ShelfEntry): void {
    deleteSaved(entry.saved_id)
      .then(() => {
        setPhase((prev) =>
          prev.state === "ready"
            ? {
                state: "ready",
                rows: prev.rows.filter((r) => r.saved_id !== entry.saved_id),
              }
            : prev,
        );
        setSelected((prev) => prev.filter((id) => id !== entry.saved_id));
        setConfirming(null);
        setDeleteError(null);
      })
      .catch((err: unknown) => {
        setDeleteError(
          toApiError(err, "The plan could not be removed — please try again.").message,
        );
      });
  }

  function submitCompare(): void {
    if (selected.length < SELECT_MIN) return;
    onCompare?.(selected); // shell routes to #/compare carrying the ids
  }

  function handleRetry(): void {
    setReloadToken((t) => t + 1);
  }

  const rows = phase.state === "ready" ? phase.rows : [];
  const trayOpen = phase.state === "ready" && rows.length > 0 && selected.length > 0;

  return (
    <section
      className={
        trayOpen ? "view-band shelf-band shelf-band-trayed" : "view-band shelf-band"
      }
      aria-labelledby={`${uid}-title`}
    >
      <div className="band-inner">
        <p className="marker">
          <span className="num">04</span>
          <span aria-hidden="true">—</span>
          <span>The Shelf</span>
        </p>
        <h1 className="view-title" id={`${uid}-title`} tabIndex={-1} ref={headingRef}>
          The shelf
        </h1>
        <div className="view-prose">
          <p className="lead">
            Saved plans file here as ruled ledger rows — your label, the
            college and major, the mono figures that matter, and a ledger-mark
            checkbox for compare. Pick <span className="num">2</span> or{" "}
            <span className="num">3</span> and the tray raises the decision
            surface.
          </p>
        </div>

        {/* Loading: ledger-voice shelf skeleton — ruled ghost rows mirror the
            shelf anatomy (check mark, label block, figure blocks) + the
            indeterminate ruled-line sweep (brief §6.5/§7). */}
        {phase.state === "loading" && (
          <div className="shelf-loading" role="status">
            <div className="shelf-loading-line">
              <span className="stamp">Ledger · Filing</span>
              <span className="shelf-loading-text">Opening the shelf…</span>
            </div>
            <div className="shelf-sweep" aria-hidden="true">
              <div className="shelf-sweep-line" />
            </div>
            <div className="shelf-skeleton" aria-hidden="true">
              {Array.from({ length: 3 }).map((_, i) => (
                <div className="shelf-sk-row" key={i}>
                  <span className="shelf-sk-check" />
                  <span className="shelf-sk-id">
                    <span className="shelf-sk-line shelf-sk-line-strong" />
                    <span className="shelf-sk-line shelf-sk-line-thin" />
                  </span>
                  <span className="shelf-sk-figs">
                    <span className="shelf-sk-fig" />
                    <span className="shelf-sk-fig" />
                    <span className="shelf-sk-fig" />
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Error: the envelope message in the ledger voice, rust accent
            (designed states, brief §8) + Retry on the reload lever */}
        {phase.state === "error" && (
          <div className="shelf-error" role="alert">
            <p className="num shelf-error-code">
              {phase.error.code.replace(/_/g, " ")}
            </p>
            <p className="shelf-error-message">{phase.error.message}</p>
            <button
              type="button"
              className="shelf-btn-outline"
              onClick={handleRetry}
            >
              Retry
            </button>
          </div>
        )}

        {/* Empty: ruled blank shelf — ghost guidance + the start affordance */}
        {phase.state === "ready" && rows.length === 0 && (
          <div className="shelf-empty">
            <div className="shelf-empty-rules" aria-hidden="true">
              <span className="shelf-empty-rule" />
              <span className="shelf-empty-rule" />
              <span className="shelf-empty-rule" />
            </div>
            <p className="shelf-empty-title">
              No plans saved yet — generate one from Intake.
            </p>
            <p className="shelf-empty-note">
              Every saved plan files here as a ruled row: your label, the
              college and major, the four-year total in mono, and a compare
              mark. Two or three rows make the decision surface.
            </p>
            <button
              type="button"
              className="shelf-btn-primary"
              onClick={() => onOpen?.(null)}
            >
              Start a plan
            </button>
          </div>
        )}

        {/* Ready: the shelf of ruled ledger rows */}
        {phase.state === "ready" && rows.length > 0 && (
          <ul className="shelf-rows" aria-label="Saved plans">
            {rows.map((entry, i) => {
              const isSelected = selected.includes(entry.saved_id);
              const isEditing = editing?.savedId === entry.saved_id;
              const isConfirming = confirming === entry.saved_id;
              const selectDisabled =
                !isSelected && selected.length >= SELECT_MAX;
              const college =
                entry.plan.college_name?.trim() || "College name not recorded";
              const major = entry.plan.major_name?.trim() || null;
              return (
                <li
                  key={entry.saved_id}
                  className={
                    isSelected ? "shelf-row shelf-row-selected" : "shelf-row"
                  }
                  style={stagger(i)}
                >
                  <div className="shelf-row-main">
                    {/* The ledger mark: square, ink outline, accent fill +
                        paper check when selected (brief §6.5/§8) */}
                    <label className="shelf-check">
                      <input
                        type="checkbox"
                        checked={isSelected}
                        disabled={selectDisabled}
                        aria-label={`Select ${entry.label} for compare`}
                        onChange={() => toggleSelect(entry.saved_id)}
                      />
                      <span className="shelf-check-mark" aria-hidden="true">
                        ✓
                      </span>
                    </label>
                    <div className="shelf-id">
                      {isEditing ? (
                        <div className="shelf-edit">
                          <label
                            className="label"
                            id={`${uid}-edit-label-${entry.saved_id}`}
                            htmlFor={`${uid}-edit-${entry.saved_id}`}
                          >
                            Shelf label
                          </label>
                          <input
                            id={`${uid}-edit-${entry.saved_id}`}
                            aria-labelledby={`${uid}-edit-label-${entry.saved_id}`}
                            className={
                              editError
                                ? "shelf-edit-input shelf-edit-input-invalid"
                                : "shelf-edit-input"
                            }
                            type="text"
                            maxLength={LABEL_MAX}
                            placeholder="Label this plan"
                            value={editing.draft}
                            aria-invalid={editError ? true : undefined}
                            aria-describedby={
                              editError
                                ? `${uid}-edit-error-${entry.saved_id}`
                                : undefined
                            }
                            onChange={(e) => {
                              setEditing({
                                savedId: entry.saved_id,
                                draft: e.target.value,
                              });
                              if (editError) setEditError(null);
                            }}
                            onKeyDown={(e) => {
                              if (e.key === "Enter") {
                                e.preventDefault();
                                saveRename();
                              } else if (e.key === "Escape") {
                                e.preventDefault();
                                cancelRename();
                              }
                            }}
                          />
                          <p className="shelf-edit-counter">
                            <span className="num">{editing.draft.length}</span>{" "}
                            of <span className="num">{LABEL_MAX}</span>
                          </p>
                          {editError && (
                            <p
                              className="shelf-field-error"
                              id={`${uid}-edit-error-${entry.saved_id}`}
                              role="alert"
                            >
                              {editError}
                            </p>
                          )}
                          <div className="shelf-edit-actions">
                            <button
                              type="button"
                              className="shelf-btn-primary shelf-btn-sm"
                              onClick={saveRename}
                            >
                              Save label
                            </button>
                            <button
                              type="button"
                              className="shelf-btn-outline shelf-btn-sm"
                              onClick={cancelRename}
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      ) : (
                        <>
                          <h2 className="shelf-label">{entry.label}</h2>
                          <p className="shelf-context">
                            {college}
                            {major ? (
                              <>
                                {" · "}
                                {major}
                              </>
                            ) : (
                              <>
                                {" · "}
                                <span className="shelf-context-ghost">
                                  Major not matched yet
                                </span>
                              </>
                            )}
                          </p>
                        </>
                      )}
                    </div>
                  </div>

                  {/* Key figures: right-aligned mono, small-caps labels —
                      the totals scan vertically (brief §3/§6.5) */}
                  <dl className="shelf-figures">
                    <div className="shelf-figure">
                      <dt className="label">4-yr total</dt>
                      <dd className="num">
                        {money(entry.plan.four_year_total_cost)}
                      </dd>
                    </div>
                    <div className="shelf-figure">
                      <dt className="label">Debt load</dt>
                      <dd className="num">{money(entry.plan.debt_load)}</dd>
                    </div>
                    <div className="shelf-figure">
                      <dt className="label">Payback</dt>
                      <dd className="num">
                        {payback(entry.plan.payback_ratio)}
                      </dd>
                    </div>
                  </dl>

                  <div className="shelf-row-side">
                    <p className="shelf-date">
                      <span className="label">Saved</span>
                      <span className="num">{shelfDate(entry.saved_at)}</span>
                    </p>
                    {isConfirming ? (
                      /* Delete confirmation lives IN the row (confirm-in-UI,
                         never window.confirm — tasks.json t15) */
                      <div
                        className="shelf-confirm"
                        role="group"
                        aria-label={`Remove ${entry.label} from the shelf`}
                      >
                        <p className="shelf-confirm-text">
                          Remove {entry.label} from the shelf?
                        </p>
                        {deleteError && (
                          <p className="shelf-field-error" role="alert">
                            {deleteError}
                          </p>
                        )}
                        <div className="shelf-confirm-actions">
                          <button
                            type="button"
                            className="shelf-btn-danger"
                            onClick={() => confirmDelete(entry)}
                          >
                            Remove
                          </button>
                          <button
                            type="button"
                            className="shelf-btn-outline"
                            onClick={cancelDelete}
                          >
                            Keep
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="shelf-actions">
                        <button
                          type="button"
                          className="shelf-btn-outline"
                          aria-label={`Open ${entry.label}`}
                          onClick={() => onOpen?.(entry)}
                        >
                          Open
                        </button>
                        <button
                          type="button"
                          className="shelf-btn-outline"
                          aria-label={`Rename ${entry.label}`}
                          onClick={() => startRename(entry)}
                        >
                          Rename
                        </button>
                        <button
                          type="button"
                          className="shelf-btn-danger"
                          aria-label={`Delete ${entry.label}`}
                          onClick={() => startDelete(entry)}
                        >
                          Delete
                        </button>
                      </div>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Compare tray: raises because selection state changed (brief §6.5/§7) —
          ruled top edge, --shadow-tray, --z-tray; the counter is the cap
          made visible ("2 of 3 selected"), the CTA enables at 2–3. */}
      {trayOpen && (
        <div className="shelf-tray" role="group" aria-label="Compare selection">
          <div className="shelf-tray-inner">
            <div className="shelf-tray-text">
              <p className="shelf-tray-counter" aria-live="polite">
                Compare · <span className="num">{selected.length}</span> of{" "}
                <span className="num">{SELECT_MAX}</span> selected
              </p>
              <p className="shelf-tray-hint">{trayHint(selected.length)}</p>
            </div>
            <div className="shelf-tray-actions">
              <button
                type="button"
                className="shelf-btn-primary"
                disabled={selected.length < SELECT_MIN}
                onClick={submitCompare}
              >
                Compare selected (
                <span className="num">{selected.length}</span>)
              </button>
              <button
                type="button"
                className="shelf-btn-outline"
                onClick={clearSelection}
              >
                Clear
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}