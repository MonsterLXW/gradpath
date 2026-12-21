"""Prompt builders + structured-output validators for GradPath's 3 LLM features.

Contract (plan/architecture.md §5, plan/tasks.json t03):
- Every builder returns a [{"role": "system", ...}, {"role": "user", ...}]
  list ready for llm.chat(); every prompt demands JSON-only output with the
  exact schema below.
- Every validator returns (ok, parsed_or_error): (True, cleaned_dict) on
  success, (False, "reason string") on failure. Pure functions — json.loads
  plus key/type/length/range checks only, no I/O, no network.

Schemas (verbatim from architecture.md §5.1-§5.3):
  intake:    {"interests": [1-8 strings <=60 chars],
              "budget_per_year": integer 1000-200000 or null,
              "preferences": [0-6 strings <=40 chars]}
  narrative: {"headline": string <=90 chars, "why": string <=280 chars,
              "risks": [0-3 strings <=120 chars]}
  explain:   {"sentences": [1-4 strings <=200 chars, each citing at least
              one number from payload]}
"""
import json

# --- Named prompt constants (the system message of each feature) ------------

INTAKE_SYSTEM_PROMPT = (
    "You are GradPath's intake parser. You convert a student's free-text "
    "description of interests and budget into strict JSON for a college-"
    "planning product.\n"
    "Reply with ONLY a single JSON object - no prose, no markdown fences, "
    "no commentary.\n"
    'Schema: {"interests": [1-8 strings, each <=60 chars], '
    '"budget_per_year": integer 1000-200000 or null, '
    '"preferences": [0-6 strings, each <=40 chars]}\n'
    "Rules: interests are short topic labels (e.g. 'marine biology', "
    "'health care'); budget_per_year is the annual dollar amount the student "
    "can pay, or null when no budget is stated; preferences are constraints "
    "like 'low cost' or 'near coast'. Always include all three keys."
)

NARRATIVE_SYSTEM_PROMPT = (
    "You are GradPath's plan narrator. You write a short student-facing "
    "narrative for a deterministic financed-plan card (costs, grants and "
    "loans already computed by GradPath's engine).\n"
    "Reply with ONLY a single JSON object - no prose, no markdown fences, "
    "no commentary.\n"
    'Schema: {"headline": string <=90 chars, "why": string <=280 chars, '
    '"risks": [0-3 strings, each <=120 chars]}\n'
    "Rules: the plan figures in the user message are FINAL - never alter, "
    "round, or invent numbers; you write prose around them only. headline "
    "names the college and major; why explains the tradeoff in plain "
    "language; risks are concrete things the student should weigh. Always "
    "include all three keys (risks may be an empty list)."
)

EXPLAIN_SYSTEM_PROMPT = (
    "You are GradPath's tradeoff explainer. You explain a financed plan or "
    "a multi-plan comparison in plain language for a student or counselor.\n"
    "Reply with ONLY a single JSON object - no prose, no markdown fences, "
    "no commentary.\n"
    'Schema: {"sentences": [1-4 strings, each <=200 chars, each citing at '
    "least one number from the payload]}\n"
    "Rules: quote the payload's numbers (dollar amounts, ratios, deltas) - "
    "never invent new ones; every sentence must contain at least one of "
    "them; keep sentences short, concrete and jargon-free. Always include "
    "the sentences key."
)


# --- Prompt builders (each returns system + user messages) ------------------

def build_intake_prompt(text):
    """System+user messages for POST /api/intake chat mode (§5.1)."""
    return [
        {"role": "system", "content": INTAKE_SYSTEM_PROMPT},
        {"role": "user", "content": (
            f"Student input:\n{text}\n\n"
            'Return ONLY valid JSON: {"interests": [...], '
            '"budget_per_year": ... or null, "preferences": [...]}, matching '
            "the schema in the system message."
        )},
    ]


def _money_or(value):
    """'$56,800' for a numeric plan figure; '-$1,200' for negatives."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        sign = "-" if value < 0 else ""
        return f"{sign}${abs(value):,.0f}"
    return "unspecified"


def _plan_figures(plan):
    """Deterministic plan figures embedded in the narrative prompt (§5.2).

    Defensive: routers may hand over a partial plan dict; missing figures
    render as 'unspecified' so the prompt builder never crashes.
    """
    plan = plan or {}
    lines = [
        f"- College: {plan.get('college_name') or 'unspecified college'}",
        f"- Major: {plan.get('major_name') or 'unspecified major'}",
        f"- Four-year total cost after aid: "
        f"{_money_or(plan.get('four_year_total_cost'))}",
    ]
    budget = plan.get("budget_per_year")
    if isinstance(budget, (int, float)) and not isinstance(budget, bool):
        lines.append(
            f"- Student budget: {_money_or(budget)} per year "
            f"({_money_or(budget * 4)} over four years)")
    lines.append(
        f"- Projected six-year earnings: "
        f"{_money_or(plan.get('projected_earnings_6yr'))}")
    lines.append(f"- Debt load vs budget: {_money_or(plan.get('debt_load'))}")
    payback = plan.get("payback_ratio")
    if payback is not None:
        lines.append(
            f"- Payback ratio (4-yr cost / 6-yr earnings): {payback}")
    for item in plan.get("line_items") or []:
        if isinstance(item, dict) and item.get("label") is not None:
            lines.append(
                f"- Line item {item['label']}: "
                f"{_money_or(item.get('amount'))}")
    return "\n".join(lines)


def build_narrative_prompt(plan):
    """System+user messages for the optional plan narrative (§5.2).

    The deterministic plan figures are embedded in the user message with an
    explicit do-not-alter instruction: numbers come from GradPath's math,
    the LLM writes prose around them only (idea.md §4).
    """
    return [
        {"role": "system", "content": NARRATIVE_SYSTEM_PROMPT},
        {"role": "user", "content": (
            "Deterministic plan figures (FINAL - do NOT change any of these "
            "numbers):\n"
            f"{_plan_figures(plan)}\n\n"
            'Write the narrative as ONE JSON object {"headline": "...", '
            '"why": "...", "risks": ["..."]}, honoring the character limits '
            "in the system message. The figures above are computed by "
            "GradPath's deterministic engine; your job is plain-language "
            "prose around them only. Return ONLY valid JSON."
        )},
    ]


_MAX_EXPLAIN_PAYLOAD_CHARS = 4000


def build_explain_prompt(payload):
    """System+user messages for POST /api/explain (§5.3).

    payload is the deterministic compare result (§4.11) or plan object
    (§4.5); its numbers are quoted, never invented (truncated only to keep
    the prompt small).
    """
    data = json.dumps(payload, ensure_ascii=False, default=str)
    if len(data) > _MAX_EXPLAIN_PAYLOAD_CHARS:
        data = data[:_MAX_EXPLAIN_PAYLOAD_CHARS] + "..."
    return [
        {"role": "system", "content": EXPLAIN_SYSTEM_PROMPT},
        {"role": "user", "content": (
            "Payload (deterministic figures - cite these numbers, never "
            "invent new ones):\n"
            f"{data}\n\n"
            'Write ONE JSON object {"sentences": ["...", "..."]} with 1-4 '
            "sentences (each <=200 chars); every sentence must cite at "
            "least one number from the payload. Return ONLY valid JSON."
        )},
    ]


# --- Validators: (ok, parsed_or_error) — pure, no I/O -----------------------

def _loads(raw):
    """json.loads wrapper -> (data, None) or (None, error_string)."""
    try:
        return json.loads(raw), None
    except Exception as e:
        return None, f"not valid JSON: {e}"


def _check_str_list(value, field, min_items, max_items, max_len):
    """None when value is a valid string list, else an error string."""
    if not isinstance(value, list):
        return f"{field} must be a list"
    if not (min_items <= len(value) <= max_items):
        return f"{field} must have {min_items}-{max_items} items"
    for item in value:
        if not isinstance(item, str):
            return f"{field} items must be strings"
        if not item.strip():
            return f"{field} items must be non-empty"
        if len(item) > max_len:
            return f"{field} items must be <= {max_len} chars"
    return None


def _check_budget(value):
    """budget_per_year: integer 1000-200000 or null -> None | error string."""
    if value is None:
        return None
    is_int = isinstance(value, int) and not isinstance(value, bool)
    is_whole_float = isinstance(value, float) and value.is_integer()
    if not (is_int or is_whole_float):
        return "budget_per_year must be an integer or null"
    if not (1000 <= value <= 200000):
        return "budget_per_year must be between 1000 and 200000"
    return None


def validate_intake_json(raw):
    """§5.1 intake schema. (True, cleaned dict) | (False, reason).

    Enforces: all three keys present; interests 1-8 non-empty strings
    <=60 chars; budget_per_year integer 1000-200000 or null; preferences
    0-6 non-empty strings <=40 chars. On success the dict is normalized
    (strings stripped, whole-float budgets coerced to int).
    """
    data, err = _loads(raw)
    if err:
        return False, err
    if not isinstance(data, dict):
        return False, "top level must be a JSON object"
    for key in ("interests", "budget_per_year", "preferences"):
        if key not in data:
            return False, f"missing key: {key}"
    err = _check_str_list(data["interests"], "interests", 1, 8, 60)
    if err:
        return False, err
    err = _check_budget(data["budget_per_year"])
    if err:
        return False, err
    err = _check_str_list(data["preferences"], "preferences", 0, 6, 40)
    if err:
        return False, err
    budget = data["budget_per_year"]
    return True, {
        "interests": [s.strip() for s in data["interests"]],
        "budget_per_year": int(budget) if budget is not None else None,
        "preferences": [s.strip() for s in data["preferences"]],
    }


def validate_narrative_json(raw):
    """§5.2 narrative schema. (True, cleaned dict) | (False, reason).

    Enforces: headline/why/risks keys present; headline non-empty string
    <=90 chars; why non-empty string <=280 chars; risks 0-3 non-empty
    strings <=120 chars. Numbers are NOT checked here — the prompt embeds
    the deterministic figures and forbids altering them (§5.2).
    """
    data, err = _loads(raw)
    if err:
        return False, err
    if not isinstance(data, dict):
        return False, "top level must be a JSON object"
    for key in ("headline", "why", "risks"):
        if key not in data:
            return False, f"missing key: {key}"
    headline, why = data["headline"], data["why"]
    if not isinstance(headline, str) or not headline.strip():
        return False, "headline must be a non-empty string"
    if len(headline) > 90:
        return False, "headline must be <= 90 chars"
    if not isinstance(why, str) or not why.strip():
        return False, "why must be a non-empty string"
    if len(why) > 280:
        return False, "why must be <= 280 chars"
    err = _check_str_list(data["risks"], "risks", 0, 3, 120)
    if err:
        return False, err
    return True, {
        "headline": headline.strip(),
        "why": why.strip(),
        "risks": [s.strip() for s in data["risks"]],
    }


def validate_explain_json(raw):
    """§5.3 explain schema. (True, cleaned dict) | (False, reason).

    Enforces: sentences key present; 1-4 non-empty strings <=200 chars,
    each citing at least one number (digit check — the deterministic proxy
    for 'citing at least one number from payload').
    """
    data, err = _loads(raw)
    if err:
        return False, err
    if not isinstance(data, dict):
        return False, "top level must be a JSON object"
    if "sentences" not in data:
        return False, "missing key: sentences"
    err = _check_str_list(data["sentences"], "sentences", 1, 4, 200)
    if err:
        return False, err
    for sentence in data["sentences"]:
        if not any(ch.isdigit() for ch in sentence):
            return False, ("each sentence must cite at least one number "
                           "from the payload")
    return True, {"sentences": [s.strip() for s in data["sentences"]]}