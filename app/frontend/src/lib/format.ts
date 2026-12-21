/**
 * GradPath — pure number formatters (tasks.json t02: currency / delta / percent /
 * payback). These return plain strings; the identity law "every number in the
 * app is monospace with tabular figures" (design brief §3) is applied in CSS via
 * --font-mono + font-variant-numeric: tabular-nums (see the .num base utility in
 * index.css). Conventions:
 *
 *   money(14200)      -> "$14,200"        (rounded to whole dollars)
 *   deltaMoney(1200)  -> "+$1,200"        (signed; zero carries no sign)
 *   pct(82.5)         -> "82.5%"          (integers drop the decimal)
 *   payback(0.96)     -> "0.96x"          (fixed 2 decimals — ledger alignment)
 *   count(1234)       -> "1,234"          (bare integers, grouped)
 *
 * Null-safe throughout: missing data renders as an em-dash ledger ghost ("—"),
 * never "NaN" or "undefined".
 */

/** Em-dash ghost for missing values — the ledger convention for "not yet known". */
const GHOST = "—";

function isPresent(n: number | null | undefined): n is number {
  return n !== null && n !== undefined && Number.isFinite(n);
}

function groupDigits(n: number): string {
  return Math.round(n).toLocaleString("en-US");
}

/** Whole-dollar currency: money(14200) -> "$14,200"; negatives keep a leading "-". */
export function money(n: number | null | undefined): string {
  if (!isPresent(n)) return GHOST;
  const sign = n < 0 ? "-" : "";
  return `${sign}$${groupDigits(Math.abs(n))}`;
}

/** Signed currency for deltas: "+$1,200" / "-$1,200"; zero is unsigned "$0". */
export function deltaMoney(n: number | null | undefined): string {
  if (!isPresent(n)) return GHOST;
  if (n === 0) return "$0";
  const sign = n > 0 ? "+" : "-";
  return `${sign}$${groupDigits(Math.abs(n))}`;
}

/** Percent with at most one decimal: pct(82) -> "82%", pct(82.5) -> "82.5%". */
export function pct(n: number | null | undefined): string {
  if (!isPresent(n)) return GHOST;
  const rounded = Math.round(n * 10) / 10;
  const digits = Number.isInteger(rounded) ? rounded.toFixed(0) : rounded.toFixed(1);
  return `${digits}%`;
}

/** Payback ratio with fixed 2 decimals: payback(0.96) -> "0.96x". */
export function payback(r: number | null | undefined): string {
  if (!isPresent(r)) return GHOST;
  return `${r.toFixed(2)}x`;
}

/** Bare grouped integer: count(1234) -> "1,234" (completers counts, etc.). */
export function count(n: number | null | undefined): string {
  if (!isPresent(n)) return GHOST;
  return groupDigits(n);
}