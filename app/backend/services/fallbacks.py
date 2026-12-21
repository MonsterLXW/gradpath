"""Deterministic fallback builders — the LLM-firewall guarantee (idea.md §4).

Every GradPath AI feature has a pure-Python fallback used when the vLLM
endpoint is down or returns schema-invalid JSON, so the core product
(intake -> majors -> plan -> compare) completes with zero AI calls.
No I/O, no network, no randomness; outputs are schema-valid against the
validators in prompts.py (the template sentences interpolate the plan's own
real numbers, never invented ones).
"""
import json
import re

# The 8 canonical majors categories (plan/architecture.md §3).
CANONICAL_CATEGORIES = (
    "STEM", "Health", "Business", "Arts", "Education",
    "Social Science", "Humanities", "Trades",
)

# Keyword -> interest-category map (plan/tasks.json t03). Marine keeps its
# specialty label "STEM-marine"; every other entry uses a canonical category.
INTEREST_CATEGORY_KEYWORDS = (
    (("marine", "biology", "sea", "ocean"), "STEM-marine"),
    (("nurse", "nursing", "health", "med"), "Health"),
    (("money", "business", "finance"), "Business"),
    (("teach", "education"), "Education"),
    (("art", "design"), "Arts"),
    (("code", "coding", "computer", "software", "cs"), "STEM"),
    (("psych", "society"), "Social Science"),
    (("writing", "literature"), "Humanities"),
    (("trade", "welding", "auto"), "Trades"),
)

_MIN_BUDGET, _MAX_BUDGET = 1000, 200000
_BUDGET_K = re.compile(r"\$?\s*(\d+(?:\.\d+)?)\s*k\b", re.IGNORECASE)
_BUDGET_GROUPED = re.compile(r"\$?\s*(\d{1,3}(?:,\d{3})+)")
_BUDGET_PLAIN = re.compile(r"\b\d{4,6}\b")


def _keyword_hit(keyword, lowered):
    """Word-start prefix match: 'med' hits 'medical'/'medicine', 'art' 'arts'."""
    return re.search(rf"\b{re.escape(keyword)}", lowered) is not None


def _num(value):
    """Numeric plan figure or None (bools excluded; numeric strings coerced)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("$", "").strip())
        except ValueError:
            return None
    return None


def _money(value):
    """'$56,800' for a plan figure (negatives render as '-$1,200')."""
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def _clamp(text, limit):
    """Single-line truncation so fallback output always fits the schemas."""
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def category_of(label):
    """Canonical majors category of an interest label ('STEM-marine' -> 'STEM')."""
    return label.split("-", 1)[0]


def match_interest_labels(text):
    """Deduped interest labels whose keywords appear in text (map order)."""
    lowered = (text or "").lower()
    return [label for keywords, label in INTEREST_CATEGORY_KEYWORDS
            if any(_keyword_hit(k, lowered) for k in keywords)]


def interest_to_category(interest):
    """Map ONE interest token (form input or a fallback label) to a canonical
    majors category, or None when it matches nothing.

    Reuse contract (plan/tasks.json t10): routers/majors.py maps interest
    tokens -> majors.category with this function so the chat and form paths
    agree; None means 'no category filter' (show all categories).
    """
    token = (interest or "").strip().lower()
    if not token:
        return None
    labels = {label.lower(): label for _, label in INTEREST_CATEGORY_KEYWORDS}
    if token in labels:
        return category_of(labels[token])
    for category in CANONICAL_CATEGORIES:
        if token == category.lower():
            return category
    matched = match_interest_labels(token)
    return category_of(matched[0]) if matched else None


def extract_budget(text):
    """'$20k' / '$20,000' / '20000' -> int in 1000..200000, else None."""
    source = text or ""
    m = _BUDGET_K.search(source)
    if m:
        value = int(float(m.group(1)) * 1000)
        return value if _MIN_BUDGET <= value <= _MAX_BUDGET else None
    m = _BUDGET_GROUPED.search(source)
    if m:
        value = int(m.group(1).replace(",", ""))
        return value if _MIN_BUDGET <= value <= _MAX_BUDGET else None
    candidates = [int(n) for n in _BUDGET_PLAIN.findall(source)]
    candidates = [v for v in candidates if _MIN_BUDGET <= v <= _MAX_BUDGET]
    for value in candidates:  # prefer non-year-like figures ('2026' = year)
        if not 1900 <= value <= 2099:
            return value
    return candidates[0] if candidates else None


def _scanned_numbers(payload, limit=3):
    """Up to `limit` distinct numbers found anywhere in the payload (generic
    branch — keeps every template sentence citing a real payload number)."""
    text = json.dumps(payload, ensure_ascii=False, default=str)
    out = []
    for n in re.findall(r"\d[\d,]*\d|\d", text):
        if n not in out:
            out.append(n)
        if len(out) >= limit:
            break
    return out or ["0"]


# --- Fallback builders -------------------------------------------------------

def fallback_intake(text):
    """Deterministic intake parse: keyword interest map + budget regex.

    Schema-valid for prompts.validate_intake_json (plus the 'fallback' flag
    the intake router echoes, architecture.md §4.2): interests 1-8 labels
    <=60 chars, budget_per_year int-or-None, preferences always [] (never
    inferred from free text).
    """
    interests = match_interest_labels(text) or ["General interests"]
    return {
        "interests": interests[:8],
        "budget_per_year": extract_budget(text),
        "preferences": [],
        "fallback": True,
    }


def fallback_narrative(plan):
    """Template narrative with the plan's own numbers interpolated —
    always schema-valid for prompts.validate_narrative_json
    (headline <=90, why <=280, risks 0-3 each <=120). Follows the
    architecture.md §5.2 template: "At {college}, four years costs about
    ${net_4yr} after aid; your budget covers ${budget*4}."
    """
    plan = plan or {}
    college = str(plan.get("college_name") or "").strip() or "Your college"
    major = str(plan.get("major_name") or "").strip() or "your major"
    net4 = _num(plan.get("four_year_total_cost"))
    budget = _num(plan.get("budget_per_year"))
    earnings = _num(plan.get("projected_earnings_6yr"))
    debt = _num(plan.get("debt_load"))
    payback = _num(plan.get("payback_ratio"))

    headline = _clamp(f"{college}: a 4-year plan in {major}", 90)

    why_bits = []
    if net4 is not None:
        why_bits.append(
            f"At {college}, four years costs about {_money(net4)} after aid")
    else:
        why_bits.append(f"At {college}, a four-year plan for {major} is scoped")
    if budget is not None:
        why_bits.append(f"your budget covers {_money(budget * 4)} "
                        "over four years")
    if earnings is not None:
        why_bits.append(f"projected six-year earnings are "
                        f"{_money(earnings)}")
    why = _clamp("; ".join(why_bits) + ".", 280)

    risks = []
    if debt is not None and debt > 0:
        risks.append(f"Loans needed vs budget: about {_money(debt)}.")
    if payback is not None and payback > 1.0:
        risks.append(f"Payback ratio {payback:.2f}x: earnings recoup the "
                     "cost slowly.")
    risks.append("Confirm final aid and fees with the college's "
                 "financial-aid office.")
    risks = [_clamp(r, 120) for r in risks[:3]]

    return {"headline": headline, "why": why, "risks": risks}


def fallback_explain(payload):
    """2-3 template sentences with the payload's own numbers interpolated —
    always schema-valid for prompts.validate_explain_json (1-4 sentences,
    each <=200 chars, each citing at least one number). Handles both
    payload shapes: the compare result (architecture.md §4.11: has
    'deltas') and a single plan object (§4.5).
    """
    payload = payload or {}
    if isinstance(payload.get("deltas"), dict):
        sentences = _explain_compare(payload)
    elif any(k in payload for k in ("four_year_total_cost",
                                    "projected_earnings_6yr", "line_items")):
        sentences = _explain_plan(payload)
    else:
        sentences = _explain_generic(payload)
    return [_clamp(s, 200) for s in sentences[:3]]


def _explain_compare(payload):
    deltas = payload.get("deltas") or {}
    plans = payload.get("plans") or []
    by_id = {str(p.get("saved_id")): p for p in plans if isinstance(p, dict)}

    def option_label(saved_id):
        row = by_id.get(str(saved_id)) or {}
        label = str(row.get("college_name") or row.get("label") or "").strip()
        return label or "Option"

    sentences = []
    cost_amount = _num(deltas.get("best_cost_amount"))
    if deltas.get("best_cost_saved_id") is not None and cost_amount is not None:
        sentences.append(
            f"{option_label(deltas['best_cost_saved_id'])} has the lowest "
            f"four-year total cost, saving {_money(cost_amount)} against the "
            "priciest option.")
    earn_amount = _num(deltas.get("best_earnings_amount"))
    if deltas.get("best_earnings_saved_id") is not None and earn_amount is not None:
        sentences.append(
            f"{option_label(deltas['best_earnings_saved_id'])} projects "
            f"{_money(earn_amount)} more in six-year earnings than the "
            "lowest option.")
    debt_spread = _num(deltas.get("debt_spread"))
    if debt_spread is not None:
        sentences.append(
            f"Debt-load spread across the options: {_money(debt_spread)}.")
    if not sentences:
        sentences = [f"Key figures from the comparison: "
                     f"{', '.join(_scanned_numbers(payload))}."]
    if len(sentences) == 1:
        sentences.append(f"Supporting figures from the data: "
                         f"{', '.join(_scanned_numbers(payload))}.")
    return sentences


def _explain_plan(payload):
    sentences = []
    net4 = _num(payload.get("four_year_total_cost"))
    earnings = _num(payload.get("projected_earnings_6yr"))
    debt = _num(payload.get("debt_load"))
    payback = _num(payload.get("payback_ratio"))
    college = str(payload.get("college_name") or "").strip()
    where = f" at {college}" if college else ""
    if net4 is not None:
        sentences.append(
            f"Four-year total cost is about {_money(net4)} after aid{where}.")
    if earnings is not None:
        if payback is not None:
            sentences.append(
                f"Projected six-year earnings of {_money(earnings)} give a "
                f"payback ratio of {payback:.2f}x.")
        else:
            sentences.append(
                f"Projected six-year earnings are {_money(earnings)}.")
    if debt is not None:
        if debt > 0:
            sentences.append(
                f"Loans needed against your budget: {_money(debt)}.")
        else:
            sentences.append("Debt load is $0 against the stated budget.")
    if not sentences:
        sentences = [f"Key figures from the plan data: "
                     f"{', '.join(_scanned_numbers(payload))}."]
    if len(sentences) == 1:
        sentences.append(f"Supporting figures from the data: "
                         f"{', '.join(_scanned_numbers(payload))}.")
    return sentences


def _explain_generic(payload):
    nums = _scanned_numbers(payload)
    noun = "figure" if len(nums) == 1 else "figures"
    return [
        f"Key figures from the data: {', '.join(nums)}.",
        f"Weigh these {len(nums)} {noun} against your budget and earnings "
        "goals.",
    ]