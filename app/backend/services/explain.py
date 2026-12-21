"""GradPath tradeoff-explanation orchestrator — task t11 (architecture.md
§4.12 / §5.3).

:func:`explain` turns a deterministic payload (the §4.11 compare result or
the §4.5 plan object) into 1-4 plain-language sentences:

1. ``prompts.build_explain_prompt(payload)`` -> ``llm.chat(...,
   json_mode=True)`` (local vLLM, §5) -> ``prompts.validate_explain_json``.
2. On an invalid payload OR an LLM exception: exactly ONE repair retry —
   the original messages plus the user turn ``"Return ONLY valid JSON
   matching the schema."`` (the same contract :mod:`routers.intake` uses).
3. On LLM-down or repeated schema failure: ``services.fallbacks
   .fallback_explain(payload)`` — template sentences interpolating the
   payload's own numbers (the LLM-firewall guarantee, idea.md §4: explain
   never 5xxs because vLLM is down).

Works for BOTH payload shapes: the compare result (has ``deltas``) and a
single plan object; a §4.5 response wrapper (``{"plan": {...},
"gradbuddy_link": ...}``) is unwrapped to its inner plan first so the
fallback's plan branch fires on the real figures.

Returns ``{"sentences": [...], "llm_used": bool, "fallback": bool}`` —
the §4.12 body plus the provenance ``fallback`` flag (the t11 brief;
``llm_used`` True only for a *validated* LLM result, mirroring §4.2).
"""

from __future__ import annotations

import llm
import prompts
from services import fallbacks

__all__ = ["explain", "REPAIR_RETRY_MESSAGE", "VALID_CONTEXTS"]

VALID_CONTEXTS = ("compare", "plan")

# The one repair-retry user turn mandated by §5.3 / the t11 spec (same text
# as routers.intake's repair retry): when the first LLM reply fails
# validation (or the call raises), the original messages are resent with
# this appended before the deterministic fallback runs.
REPAIR_RETRY_MESSAGE = {
    "role": "user",
    "content": "Return ONLY valid JSON matching the schema.",
}


def _normalize_payload(context: str, payload) -> dict:
    """Payload -> the dict handed to the prompt builder AND the fallback.

    ``None`` becomes ``{}`` (the generic fallback branch still yields
    schema-valid sentences); a non-dict is wrapped under ``"payload"``; a
    §4.5 response wrapper (``plan`` key holding a dict) is unwrapped to
    its inner plan object so ``fallback_explain``'s plan branch sees the
    deterministic figures.
    """
    if payload is None:
        data = {}
    elif isinstance(payload, dict):
        data = payload
    else:
        data = {"payload": payload}
    inner = data.get("plan")
    if isinstance(inner, dict):
        data = inner
    return data


def explain(context, payload) -> dict:
    """Explain a compare result or a plan; never raises on LLM failure.

    Args:
      context: ``"compare"`` (§4.11 result) or ``"plan"`` (§4.5 object);
        anything else raises ``ValueError("invalid_context")`` (the router
        maps this to 422 ``invalid_context`` in the §4 envelope).
      payload: the deterministic figures — compare deltas or plan object.

    Returns:
      ``{"sentences": [1-4 strings, each citing a payload number],
      "llm_used": bool, "fallback": bool}`` — ``llm_used`` True only when
      a validated LLM reply was used; ``fallback`` True when the
      deterministic template path ran.
    """
    if not isinstance(context, str) or context.strip().lower() not in VALID_CONTEXTS:
        raise ValueError("invalid_context")
    data = _normalize_payload(context.strip().lower(), payload)

    messages = prompts.build_explain_prompt(data)
    for attempt in (messages, [*messages, REPAIR_RETRY_MESSAGE]):
        try:
            raw = llm.chat(attempt, json_mode=True)
        except Exception:
            continue  # vLLM down/hiccup: the repair retry gets one more shot
        ok, parsed = prompts.validate_explain_json(raw)
        if ok:
            return {
                "sentences": parsed["sentences"],
                "llm_used": True,
                "fallback": False,
            }

    # LLM down or doubly schema-invalid: the deterministic path ran.
    return {
        "sentences": fallbacks.fallback_explain(data),
        "llm_used": False,
        "fallback": True,
    }