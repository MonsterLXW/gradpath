"""GradPath intake route — POST /api/intake (task t08, architecture.md §4.2).

Dual-path intake per idea.md §4 (AI-vs-deterministic table):

- **chat** — free text is parsed by the local vLLM under the §5.1
  structured-output contract: ``prompts.build_intake_prompt(text)`` feeds
  ``llm.chat(..., json_mode=True)`` and the raw reply passes
  ``prompts.validate_intake_json``. On an invalid payload OR an LLM
  exception there is exactly ONE repair retry (the original messages plus
  the user turn "Return ONLY valid JSON matching the schema."); if that
  also fails, the deterministic path runs —
  ``services.fallbacks.fallback_intake`` (keyword interest-category map +
  ``$20k``-style budget regex). LLM-firewall guarantee (architecture.md
  §5.4): intake never 5xxs because vLLM is down.
- **form** — structured fields (interests / budget_per_year / preferences)
  are validated by the Pydantic models below and echoed straight back:
  ZERO AI calls.

Response shape (§4.2 — the fields t09's planner echoes into
``plans.intake_json`` and t12's IntakeView stamps "live vs fallback")::

    {"mode": "chat|form",
     "interests": [1-8 strings, each <=60 chars],
     "budget_per_year": int 1000..200000 | null,
     "preferences": [0-6 strings, each <=40 chars],
     "llm_used": bool,   # True only for a *validated* LLM result
     "fallback": bool}   # True when the deterministic path ran

Request validation failures raise ``ApiError(422, "invalid_intake", ...)``
(main.py renders the uniform {"error": {"code", "message"}} envelope, §4).
The endpoint is a sync ``def`` so FastAPI runs the blocking ``llm.chat``
call in its threadpool — the §10 "slowest demo step" never stalls the
event loop.

Import note: ``from main import ApiError`` relies on the documented entry
order (main.py defines ApiError before ``create_app()`` runs
``include_routers()``); the app is always built through main.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Body
from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    ValidationError,
)

import llm
import prompts
from main import ApiError
from services import fallbacks

# The one repair-retry user turn mandated by the t08 spec / §5.1: when the
# first LLM reply fails validation (or the call raises), the original
# messages are resent with this appended before the deterministic fallback.
REPAIR_RETRY_MESSAGE = {
    "role": "user",
    "content": "Return ONLY valid JSON matching the schema.",
}

# --- Request models (Pydantic, t08 spec) -------------------------------------

InterestLabel = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
]
PreferenceLabel = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]
ChatText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class IntakeChat(BaseModel):
    """{"mode": "chat", "text": 1..500 chars} — the free-text path."""

    mode: Literal["chat"]
    text: ChatText


class IntakeForm(BaseModel):
    """{"mode": "form", interests / budget_per_year / preferences}.

    budget_per_year and preferences are optional (null / [] defaults);
    interests are required, 1-8 items. Zero AI involvement (§4.2).
    """

    mode: Literal["form"]
    interests: list[InterestLabel] = Field(min_length=1, max_length=8)
    budget_per_year: int | None = Field(default=None, ge=1000, le=200000)
    preferences: list[PreferenceLabel] = Field(
        default_factory=list, max_length=6
    )


class IntakeResponse(BaseModel):
    """The §4.2 response body, identical in shape for both paths."""

    mode: Literal["chat", "form"]
    interests: list[str]
    budget_per_year: int | None
    preferences: list[str]
    llm_used: bool
    fallback: bool


router = APIRouter()


# --- Validation + path orchestration ------------------------------------------

def _validation_summary(exc: ValidationError) -> str:
    """Human-readable first-error line ('field: reason', §8) — the same
    shape main.py's _validation_message produces for generic 422s."""
    first = exc.errors()[0]
    location = ".".join(
        str(part) for part in first.get("loc", ()) if part != "body"
    )
    message = str(first.get("msg", "Invalid request"))
    return f"{location}: {message}" if location else message


def _parse_request(payload: dict) -> IntakeChat | IntakeForm:
    """Validate the raw JSON body against the mode-discriminated models.

    Every failure — missing mode, unknown mode, missing/oversized fields,
    out-of-range budget — becomes ``ApiError(422, "invalid_intake", ...)``
    so the uniform envelope carries the §4.2 code.
    """
    mode = payload.get("mode")
    if mode == "chat":
        model = IntakeChat
    elif mode == "form":
        model = IntakeForm
    else:
        raise ApiError(
            422, "invalid_intake", "mode must be 'chat' or 'form'"
        )
    try:
        return model.model_validate(payload)
    except ValidationError as exc:
        raise ApiError(
            422, "invalid_intake", _validation_summary(exc)
        ) from exc


def _llm_intake(text: str) -> dict | None:
    """LLM parse with exactly one repair retry; ``None`` when both fail.

    Attempt 1: ``prompts.build_intake_prompt(text)`` through
    ``llm.chat(json_mode=True)`` + ``prompts.validate_intake_json``.
    Attempt 2 (only when the first reply is schema-invalid OR the call
    raises): the same messages with REPAIR_RETRY_MESSAGE appended (t08
    spec). Pure orchestration — no failure mode escapes; the caller runs
    the deterministic fallback when this returns None.
    """
    messages = prompts.build_intake_prompt(text)
    for attempt in (messages, [*messages, REPAIR_RETRY_MESSAGE]):
        try:
            raw = llm.chat(attempt, json_mode=True)
        except Exception:
            continue  # vLLM down/hiccup: the repair retry gets one more shot
        ok, parsed = prompts.validate_intake_json(raw)
        if ok:
            return parsed
    return None


@router.post("/intake", response_model=IntakeResponse)
def intake(payload: dict = Body(...)) -> dict:
    """POST /api/intake — chat + form dual path (architecture.md §4.2).

    Chat: LLM structured parse -> one repair retry -> deterministic
    fallback (``llm_used``/``fallback`` flags tell the UI which ran).
    Form: validate + echo, zero AI calls. Bad shapes -> 422
    ``invalid_intake`` in the uniform error envelope.
    """
    request = _parse_request(payload)
    if isinstance(request, IntakeChat):
        parsed = _llm_intake(request.text)
        if parsed is None:
            # LLM down or doubly schema-invalid: the deterministic path ran.
            parsed = fallbacks.fallback_intake(request.text)
            llm_used, fallback = False, True
        else:
            llm_used, fallback = True, False
    else:
        # Form path: validate + echo, zero AI calls (§4.2 / idea.md §4).
        parsed = {
            "interests": request.interests,
            "budget_per_year": request.budget_per_year,
            "preferences": request.preferences,
        }
        llm_used, fallback = False, False
    return {
        "mode": request.mode,
        "interests": parsed["interests"],
        "budget_per_year": parsed["budget_per_year"],
        "preferences": parsed["preferences"],
        "llm_used": llm_used,
        "fallback": fallback,
    }