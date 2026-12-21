"""pytest for the GradPath LLM contract (task t03).

Pure-function coverage only — NO network calls, llm.chat is never invoked:
- prompts.validate_intake_json / validate_narrative_json /
  validate_explain_json accept valid samples and reject missing keys, wrong
  types, out-of-range budgets, oversized lists, and empty or number-less
  sentences (architecture.md §5.1-§5.3).
- services.fallbacks deterministic builders produce schema-valid output with
  the plan's real numbers interpolated — the LLM-firewall guarantee
  (idea.md §4: the core product completes with zero AI calls).
"""

import inspect
import json
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from prompts import (  # noqa: E402
    build_explain_prompt,
    build_intake_prompt,
    build_narrative_prompt,
    validate_explain_json,
    validate_intake_json,
    validate_narrative_json,
)
from services.fallbacks import (  # noqa: E402
    fallback_explain,
    fallback_intake,
    fallback_narrative,
)

# Demo-realistic fixtures (architecture.md §4.5 example values).
PLAN = {
    "college_name": "University of Florida",
    "major_name": "Marine Biology and Marine Science",
    "four_year_total_cost": 56800,
    "projected_earnings_6yr": 58900,
    "debt_load": 0,
    "payback_ratio": 0.96,
    "budget_per_year": 20000,
}
COMPARE_PAYLOAD = {
    "plans": [
        {"saved_id": "s1", "label": "State University",
         "college_name": "State University",
         "major_name": "Business Administration",
         "four_year_total_cost": 48000, "projected_earnings_6yr": 61000,
         "debt_load": 0, "payback_ratio": 0.79},
        {"saved_id": "s2", "label": "Tech College",
         "college_name": "Tech College", "major_name": "Computer Science",
         "four_year_total_cost": 72000, "projected_earnings_6yr": 67000,
         "debt_load": 8000, "payback_ratio": 1.07},
    ],
    "deltas": {
        "best_cost_saved_id": "s1", "best_cost_amount": 24000,
        "best_earnings_saved_id": "s2", "best_earnings_amount": 6000,
        "debt_spread": 8000,
    },
    "summary": "State University has the lowest four-year total cost.",
}
VALID_INTAKE = {
    "interests": ["marine biology", "environment"],
    "budget_per_year": 20000,
    "preferences": ["low cost"],
}
VALID_NARRATIVE = {
    "headline": "UF: marine biology on a $20k budget",
    "why": "Four years costs $56,800 after aid; earnings project $58,900.",
    "risks": ["Loans of $2,000 may be needed."],
}
VALID_EXPLAIN = {
    "sentences": [
        "Option A costs $56,800 over four years.",
        "Option B projects $58,900 in earnings.",
    ],
}


# --- llm module: env-configurable constants + pinned chat() signature -------

def test_llm_module_defaults_and_signature():
    import llm
    assert llm.DEFAULT_BASE_URL == "https://fih.luranix.win/v1"
    assert llm.DEFAULT_MODEL == "Qwen4-35B-A3B-Abliterated"
    sig = inspect.signature(llm.chat)
    expected = {"temperature": 0.3, "max_tokens": 1200, "json_mode": False,
                "timeout": 60, "retries": 2}
    for name, default in expected.items():
        assert name in sig.parameters, name
        assert sig.parameters[name].default == default, name


# --- validators: accept valid samples ---------------------------------------

def test_validate_intake_accepts_valid():
    ok, parsed = validate_intake_json(json.dumps(VALID_INTAKE))
    assert ok is True
    assert parsed == VALID_INTAKE


def test_validate_narrative_accepts_valid():
    ok, parsed = validate_narrative_json(json.dumps(VALID_NARRATIVE))
    assert ok is True
    assert parsed == VALID_NARRATIVE


def test_validate_explain_accepts_valid():
    ok, parsed = validate_explain_json(json.dumps(VALID_EXPLAIN))
    assert ok is True
    assert len(parsed["sentences"]) == 2


# --- validators: reject ------------------------------------------------------

def test_validators_reject_non_json():
    for validate in (validate_intake_json, validate_narrative_json,
                     validate_explain_json):
        ok, err = validate("definitely not json {")
        assert ok is False and "JSON" in err


def test_validate_intake_rejects_missing_key():
    bad = dict(VALID_INTAKE)
    del bad["budget_per_year"]
    ok, err = validate_intake_json(json.dumps(bad))
    assert ok is False and "budget_per_year" in err


def test_validate_intake_rejects_wrong_type():
    bad = {"interests": "marine", "budget_per_year": None, "preferences": []}
    ok, err = validate_intake_json(json.dumps(bad))
    assert ok is False and "interests" in err


def test_validate_intake_rejects_out_of_range_budget():
    for budget in (999, 200001, "20000", True):
        ok, err = validate_intake_json(
            json.dumps(dict(VALID_INTAKE, budget_per_year=budget)))
        assert ok is False, budget
        assert "budget_per_year" in err


def test_validate_intake_rejects_too_many_interests():
    bad = dict(VALID_INTAKE, interests=[f"topic {i}" for i in range(9)])
    assert validate_intake_json(json.dumps(bad))[0] is False


def test_validate_intake_rejects_oversized_strings():
    bad = dict(VALID_INTAKE, interests=["x" * 61], preferences=["y" * 41])
    assert validate_intake_json(json.dumps(bad))[0] is False


def test_validate_intake_accepts_null_budget_and_coerces_whole_float():
    ok, parsed = validate_intake_json(
        json.dumps(dict(VALID_INTAKE, budget_per_year=None)))
    assert ok is True and parsed["budget_per_year"] is None
    ok, parsed = validate_intake_json(
        json.dumps(dict(VALID_INTAKE, budget_per_year=20000.0)))
    assert ok is True and parsed["budget_per_year"] == 20000


def test_validate_narrative_rejects_missing_key():
    bad = {"headline": "x", "why": "y"}  # risks missing
    ok, err = validate_narrative_json(json.dumps(bad))
    assert ok is False and "risks" in err


def test_validate_narrative_rejects_oversized_fields():
    for bad in (dict(VALID_NARRATIVE, headline="h" * 91),
                dict(VALID_NARRATIVE, why="w" * 281),
                dict(VALID_NARRATIVE, risks=["r" * 121]),
                dict(VALID_NARRATIVE, risks=["a", "b", "c", "d"]),
                {"headline": "", "why": "y", "risks": []}):
        assert validate_narrative_json(json.dumps(bad))[0] is False, bad


def test_validate_narrative_accepts_empty_risks():
    ok, _ = validate_narrative_json(
        json.dumps({"headline": "H", "why": "W", "risks": []}))
    assert ok is True


def test_validate_explain_rejects_empty_sentences():
    ok, err = validate_explain_json(json.dumps({"sentences": []}))
    assert ok is False and "sentences" in err


def test_validate_explain_rejects_too_many_sentences():
    bad = {"sentences": [f"Sentence {i} cites $1,000." for i in range(5)]}
    assert validate_explain_json(json.dumps(bad))[0] is False


def test_validate_explain_rejects_oversized_sentence():
    bad = {"sentences": ["The four-year cost is " + "x" * 190 + " $56,800."]}
    assert validate_explain_json(json.dumps(bad))[0] is False


def test_validate_explain_rejects_sentence_without_number():
    bad = {"sentences": ["Option A is the cheaper choice overall."]}
    ok, err = validate_explain_json(json.dumps(bad))
    assert ok is False and "number" in err


# --- prompt builders (pure; no llm.chat) -------------------------------------

def test_prompt_builders_return_system_and_user_messages():
    for messages in (build_intake_prompt("I like marine biology, budget $20k/year"),
                     build_narrative_prompt(PLAN),
                     build_explain_prompt(COMPARE_PAYLOAD)):
        assert [m["role"] for m in messages] == ["system", "user"]
        assert all(isinstance(m["content"], str) and m["content"]
                   for m in messages)
        joined = " ".join(m["content"] for m in messages)
        assert "JSON" in joined.upper()


def test_intake_prompt_contains_student_text_and_schema():
    user = build_intake_prompt("I like marine biology, budget $20k/year")[1]["content"]
    assert "marine biology" in user
    assert "budget_per_year" in user  # schema restated in the user turn


def test_narrative_prompt_embeds_plan_figures_and_no_alteration_rule():
    user = build_narrative_prompt(PLAN)[1]["content"]
    assert "$56,800" in user and "$58,900" in user  # real plan numbers
    assert "do not change" in user.lower()          # numbers are FINAL


def test_explain_prompt_embeds_payload_numbers():
    user = build_explain_prompt(COMPARE_PAYLOAD)[1]["content"]
    assert "24000" in user  # best_cost_amount quoted verbatim from payload


# --- deterministic fallbacks (LLM-firewall) ----------------------------------

def test_fallback_intake_marine_demo_sentence():
    result = fallback_intake("I like marine biology, budget $20k/year")
    assert any("STEM" in i for i in result["interests"])
    assert result["budget_per_year"] == 20000
    assert result["preferences"] == []
    assert result["fallback"] is True


def test_fallback_intake_other_categories_and_budget_forms():
    health = fallback_intake("I want to be a nurse, $20,000 a year")
    assert "Health" in health["interests"]
    assert health["budget_per_year"] == 20000
    bare = fallback_intake("business major, 20000 budget")
    assert "Business" in bare["interests"]
    assert bare["budget_per_year"] == 20000
    none = fallback_intake("I like art")
    assert none["interests"] == ["Arts"]
    assert none["budget_per_year"] is None


def test_fallback_intake_output_is_schema_valid():
    ok, _ = validate_intake_json(json.dumps(fallback_intake("teach kids")))
    assert ok is True


def test_fallback_narrative_interpolates_plan_numbers():
    narrative = fallback_narrative(PLAN)
    assert "$56,800" in narrative["why"]   # four_year_total_cost
    assert "$80,000" in narrative["why"]   # budget_per_year * 4
    assert "$58,900" in narrative["why"]   # projected_earnings_6yr
    assert re.search(r"\$[\d,]+", json.dumps(narrative))


def test_fallback_narrative_is_schema_valid():
    ok, parsed = validate_narrative_json(json.dumps(fallback_narrative(PLAN)))
    assert ok is True
    assert len(parsed["headline"]) <= 90
    assert len(parsed["why"]) <= 280
    assert 0 <= len(parsed["risks"]) <= 3
    assert all(len(r) <= 120 for r in parsed["risks"])


def test_fallback_narrative_handles_debt_and_payback_risks():
    narrative = fallback_narrative(dict(PLAN, debt_load=16800,
                                        payback_ratio=1.35))
    assert any("$16,800" in r for r in narrative["risks"])
    assert any("1.35x" in r for r in narrative["risks"])


def test_fallback_explain_compare_payload():
    sentences = fallback_explain(COMPARE_PAYLOAD)
    assert 2 <= len(sentences) <= 3
    assert any("$24,000" in s for s in sentences)  # best_cost_amount delta
    ok, _ = validate_explain_json(json.dumps({"sentences": sentences}))
    assert ok is True


def test_fallback_explain_plan_payload():
    sentences = fallback_explain(PLAN)
    assert 2 <= len(sentences) <= 3
    assert any("$56,800" in s for s in sentences)
    assert any("0.96x" in s for s in sentences)
    ok, _ = validate_explain_json(json.dumps({"sentences": sentences}))
    assert ok is True


def test_fallback_explain_generic_payload_still_cites_numbers():
    sentences = fallback_explain({"anything": 12345})
    assert 2 <= len(sentences) <= 3
    assert any("12345" in s for s in sentences)
    ok, _ = validate_explain_json(json.dumps({"sentences": sentences}))
    assert ok is True


def test_fallback_explain_always_numbers_every_sentence():
    for payload in (COMPARE_PAYLOAD, PLAN, {"weird": [1, {"x": 2}]}, {}):
        for sentence in fallback_explain(payload):
            assert len(sentence) <= 200 and re.search(r"\d", sentence)