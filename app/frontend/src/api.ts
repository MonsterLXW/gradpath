/**
 * GradPath — typed API client (architecture.md §4: 12 endpoints, uniform error
 * envelope). Zero dependency: fetch + JSON only. The Vite dev server proxies
 * /api and /health to the backend (:8301), so every call is same-origin
 * relative — no base URL to configure, no CORS surprises at demo time.
 *
 * Error handling: normalizeError() maps the backend envelope
 * {error: {code, message}} (statuses 400/404/422/503 per §4) into a thrown
 * ApiError {code, message, status}; network-level failures (backend down)
 * degrade to code "network_unreachable" with status 0.
 */

/** Thrown for every non-2xx response and for network-level failures. */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

/**
 * Map a response status + parsed body to an ApiError. The backend's uniform
 * envelope is {error: {code, message}}; anything else degrades to a
 * status-derived code/message so the UI always has honest wording to render.
 */
export function normalizeError(status: number, body: unknown): ApiError {
  if (
    typeof body === "object" &&
    body !== null &&
    typeof (body as { error?: unknown }).error === "object" &&
    (body as { error: unknown }).error !== null
  ) {
    const envelope = (body as { error: { code?: unknown; message?: unknown } }).error;
    const code = typeof envelope.code === "string" ? envelope.code : "request_failed";
    const message =
      typeof envelope.message === "string"
        ? envelope.message
        : `Request failed with status ${status}.`;
    return new ApiError(code, message, status);
  }
  if (status === 0) {
    return new ApiError(
      "network_unreachable",
      "Could not reach the GradPath API — is the backend running on port 8301?",
      0,
    );
  }
  const code = status >= 500 ? "server_error" : "request_failed";
  const message =
    status >= 500
      ? `Server error (${status}). The ledger could not be completed.`
      : `Request failed with status ${status}.`;
  return new ApiError(code, message, status);
}

/* --------------------------------------------------------------------------
   Response/request interfaces — mirror plan/architecture.md §4 exactly.
   -------------------------------------------------------------------------- */

/** §4.1 GET /health */
export interface HealthStatus {
  status: string; // "ok"
  llm_model: string;
  llm_reachable: boolean;
}

/** Shared college row shape (§4.3 joined rows; §4.4 is the same minus major fields). */
export interface CollegeRow {
  college_id: number;
  name: string;
  city?: string | null;
  state?: string | null;
  control?: string | null;
  level?: string | null;
  sticker_price: number | null;
  avg_net_price: number | null;
  grad_rate_pct: number | null;
  median_debt: number | null;
  /** §4.3 joined major-outcome fields (absent on §4.4 college search). */
  median_earnings?: number | null;
  budget_fit?: boolean | null;
}

export interface MajorRow {
  cip_code: string;
  name: string;
  category: string; // STEM|Health|Business|Arts|Education|Social Science|Humanities|Trades
  colleges: CollegeRow[];
}

/* --- §4.2 POST /api/intake (dual path: chat | form) ------------------------ */

export type IntakeRequest =
  | { mode: "chat"; text: string }
  | {
      mode: "form";
      interests: string[];
      budget_per_year?: number | null;
      preferences?: string[];
    };

export interface IntakeResult {
  mode: "chat" | "form";
  interests: string[];
  budget_per_year: number | null;
  preferences: string[];
  llm_used: boolean;
  fallback: boolean;
}

/* --- §4.3 GET /api/majors -------------------------------------------------- */

export interface MajorsQuery {
  interests?: string[]; // sent comma-joined
  budget_per_year?: number | null;
}

export interface MajorsResponse {
  majors: MajorRow[];
  total: number;
}

/* --- §4.4 GET /api/colleges ------------------------------------------------ */

export interface CollegesQuery {
  q?: string;
  state?: string;
  limit?: number;
}

export interface CollegesResponse {
  colleges: CollegeRow[];
}

/* --- §4.5 POST /api/plan + §4.6 GET /api/share/{slug} ---------------------- */

export type PlanSource = "gradbuddy_live" | "gradbuddy_cached" | "deterministic";

export interface PlanLineItem {
  label: string;
  amount: number;
  kind: "cost" | "grant" | "loan" | string;
}

export interface PlanNarrative {
  headline: string;
  why: string;
  risks: string[];
}

export interface FinancedPlan {
  plan_id: string;
  share_slug: string;
  college_id: number;
  college_name: string;
  cip_code: string | null;
  major_name: string | null;
  source: PlanSource;
  line_items: PlanLineItem[];
  four_year_total_cost: number;
  projected_earnings_6yr: number;
  debt_load: number;
  payback_ratio: number;
  narrative?: PlanNarrative | null;
  llm_used: boolean;
}

export interface PlanRequest {
  college_id: number;
  interests?: string[];
  budget_per_year?: number;
  preferences?: string[];
  cip_code?: string; // optional major override
}

export interface PlanResponse {
  plan: FinancedPlan;
  gradbuddy_link: string;
}

/** §4.6: full plan object + college/major names (read-only Journey B payload). */
export type ShareResponse = FinancedPlan;

/* --- §4.7–4.10 saved-plans CRUD -------------------------------------------- */

export interface SavedPlanSummary {
  college_name: string;
  major_name: string;
  four_year_total_cost: number;
  debt_load: number;
  share_slug: string;
}

export interface SavedPlan {
  saved_id: string;
  plan_id?: string;
  label: string;
  saved_at: string;
  plan: SavedPlanSummary;
}

export interface SavedPlanCreated {
  saved_id: string;
  plan_id: string;
  label: string;
  saved_at: string;
}

export interface SavedPlansResponse {
  saved_plans: SavedPlan[];
}

/* --- §4.11 GET /api/compare + §4.12 POST /api/explain ---------------------- */

export interface ComparePlanRow {
  saved_id: string;
  label: string;
  college_name: string;
  major_name: string;
  four_year_total_cost: number;
  projected_earnings_6yr: number;
  debt_load: number;
  payback_ratio: number;
}

export interface CompareDeltas {
  best_cost_saved_id: string;
  best_cost_amount: number;
  best_earnings_saved_id: string;
  best_earnings_amount: number;
  debt_spread: number;
}

export interface CompareResponse {
  plans: ComparePlanRow[];
  deltas: CompareDeltas;
  summary: string;
}

export interface ExplainRequest {
  context: "compare" | "plan";
  payload: Record<string, unknown>; // the §4.11 or §4.5 object
}

export interface ExplainResponse {
  sentences: string[];
  llm_used: boolean;
}

/* --------------------------------------------------------------------------
   Internal fetch helpers
   -------------------------------------------------------------------------- */

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: { Accept: "application/json", "Content-Type": "application/json" },
    });
  } catch {
    throw new ApiError(
      "network_unreachable",
      "Could not reach the GradPath API — is the backend running on port 8301?",
      0,
    );
  }
  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = null; // 204-style or non-JSON body
    }
  }
  if (!response.ok) throw normalizeError(response.status, body);
  return body as T;
}

/** Build a query string, skipping null/undefined/empty values. */
function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== "") {
      search.append(key, String(value));
    }
  }
  const s = search.toString();
  return s ? `?${s}` : "";
}

/* --------------------------------------------------------------------------
   The 12 endpoints (architecture.md §4)
   -------------------------------------------------------------------------- */

/** §4.1 GET /health — root-level probe (cached LLM reachability, 30s). */
export function getHealth(): Promise<HealthStatus> {
  return request<HealthStatus>("/health");
}

/** §4.2 POST /api/intake — chat or form path; always 200 with honest flags. */
export function intake(body: IntakeRequest): Promise<IntakeResult> {
  return request<IntakeResult>("/api/intake", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/** §4.3 GET /api/majors — deterministic Scorecard lookup, budget-ranked. */
export function majors(query: MajorsQuery = {}): Promise<MajorsResponse> {
  const search = qs({
    interests: query.interests?.length ? query.interests.join(",") : undefined,
    budget_per_year: query.budget_per_year ?? undefined,
  });
  return request<MajorsResponse>(`/api/majors${search}`);
}

/** §4.4 GET /api/colleges — form-path autocomplete/filter over the seed table. */
export function colleges(query: CollegesQuery = {}): Promise<CollegesResponse> {
  const search = qs({
    q: query.q,
    state: query.state,
    limit: query.limit,
  });
  return request<CollegesResponse>(`/api/colleges${search}`);
}

/** §4.5 POST /api/plan — deterministic financed plan + co-branded GradBuddy link. */
export function plan(body: PlanRequest): Promise<PlanResponse> {
  return request<PlanResponse>("/api/plan", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/** §4.6 GET /api/share/{slug} — read-only shared-plan payload (Journey B). */
export function share(slug: string): Promise<ShareResponse> {
  return request<ShareResponse>(`/api/share/${encodeURIComponent(slug)}`);
}

/** §4.7 POST /api/saved-plans — 201 with the created row. */
export function savePlan(body: { plan_id: string; label: string }): Promise<SavedPlanCreated> {
  return request<SavedPlanCreated>("/api/saved-plans", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/** §4.8 GET /api/saved-plans — unwrapped to the list (envelope is client noise). */
export async function savedPlans(): Promise<SavedPlan[]> {
  const body = await request<SavedPlansResponse>("/api/saved-plans");
  return body.saved_plans;
}

/** §4.9 PUT /api/saved-plans/{saved_id} — relabel; returns the updated row. */
export function updateSaved(savedId: string, label: string): Promise<SavedPlanCreated> {
  return request<SavedPlanCreated>(`/api/saved-plans/${encodeURIComponent(savedId)}`, {
    method: "PUT",
    body: JSON.stringify({ label }),
  });
}

/** §4.10 DELETE /api/saved-plans/{saved_id} — 204, no body. */
export function deleteSaved(savedId: string): Promise<void> {
  return request<void>(`/api/saved-plans/${encodeURIComponent(savedId)}`, {
    method: "DELETE",
  });
}

/** §4.11 GET /api/compare — 2–3 saved ids, deterministic deltas, zero LLM. */
export function compare(params: { ids: string[] }): Promise<CompareResponse> {
  return request<CompareResponse>(`/api/compare${qs({ ids: params.ids.join(",") })}`);
}

/** §4.12 POST /api/explain — tradeoff sentences; LLM with template fallback. */
export function explain(body: ExplainRequest): Promise<ExplainResponse> {
  return request<ExplainResponse>("/api/explain", {
    method: "POST",
    body: JSON.stringify(body),
  });
}