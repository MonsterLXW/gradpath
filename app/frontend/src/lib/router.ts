/**
 * GradPath — pure hash router (zero dependency; architecture.md §1: "boring and
 * reliable for a hackathon"). Canonical routes (tasks.json t02 + design brief §6):
 *
 *   #/intake   #/explore   #/plan   #/saved   #/compare   #/share/:slug
 *
 * Parsing is lenient — '#/x', '#x', '/x', 'x', '#/' and '' all parse — and an
 * unknown view falls back to the default (intake) so a mangled hash can never
 * crash the shell. '#/majors' is accepted as an alias of '#/explore' (the
 * orchestrator brief and the design brief use both names for the majors route).
 */

export type ViewName = "intake" | "explore" | "plan" | "compare" | "saved" | "share";

export interface Route {
  view: ViewName;
  /** Path parameter — only the parameterized view is `share` (architecture §4.6). */
  param?: string;
}

/** Views that accept a path parameter. */
const PARAM_VIEWS = new Set<ViewName>(["share"]);

const VIEW_NAMES = new Set<ViewName>([
  "intake",
  "explore",
  "plan",
  "compare",
  "saved",
  "share",
]);

/** Hash-segment aliases → canonical view names. */
const VIEW_ALIASES: Record<string, ViewName> = {
  majors: "explore",
};

export const DEFAULT_VIEW: ViewName = "intake";

function isViewName(value: string): value is ViewName {
  return VIEW_NAMES.has(value as ViewName);
}

/** Parse a location.hash string into a Route. Never throws on any input. */
export function parseRoute(hash: string): Route {
  const cleaned = hash.replace(/^#/, "").replace(/^\/+/, "");
  if (cleaned === "") return { view: DEFAULT_VIEW };
  const [segment, rawParam] = cleaned.split("/", 2);
  const view = isViewName(segment) ? segment : VIEW_ALIASES[segment];
  if (!view) return { view: DEFAULT_VIEW };
  if (!PARAM_VIEWS.has(view) || rawParam === undefined || rawParam === "") {
    return { view };
  }
  let param = rawParam;
  try {
    param = decodeURIComponent(rawParam);
  } catch {
    // Malformed percent-encoding: keep the raw token (backend 404 handles it).
    param = rawParam;
  }
  return { view, param };
}

/** Serialize a view (+ optional param) to its canonical hash string. */
export function emitRoute(view: ViewName, param?: string): string {
  if (!PARAM_VIEWS.has(view)) return `#/${view}`;
  if (param === undefined || param === "") return `#/${view}`;
  return `#/${view}/${encodeURIComponent(param)}`;
}

/** Read the current route from location.hash (browser only). */
export function readRoute(): Route {
  return parseRoute(window.location.hash);
}

/** Navigate by writing the canonical hash; no-op when already there
 *  (avoids duplicate history entries). Fires hashchange → subscribers. */
export function navigate(view: ViewName, param?: string): void {
  const next = emitRoute(view, param);
  if (window.location.hash === next) return;
  window.location.hash = next;
}

export type RouteListener = (route: Route) => void;

/** Subscribe to hashchange; returns an unsubscribe function. Event-driven only —
 *  read the initial route with readRoute()/parseRoute(), not from subscribe. */
export function subscribe(listener: RouteListener): () => void {
  const handler = () => listener(parseRoute(window.location.hash));
  window.addEventListener("hashchange", handler);
  return () => window.removeEventListener("hashchange", handler);
}