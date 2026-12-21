"""Live round-trip smoke test for the GradPath LLM contract (t03 bonus).

NOT part of pytest — this hits the real self-hosted vLLM endpoint.
Run from app/backend:

    python -I scripts/smoke_llm.py

Reads VLLM_BASE_URL / VLLM_MODEL / VLLM_API_KEY from the environment (or the
gitignored app/backend/.env via llm.py's loader). Prints the validated
intake JSON for the demo sentence; exits non-zero when the LLM path fails.
"""
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm  # noqa: E402
import prompts  # noqa: E402

SAMPLE = "I like marine biology, budget $20k/year"


def main():
    print(f"endpoint: {llm.URL}  model: {llm.MODEL}  "
          f"key set: {bool(llm.API_KEY)}")
    messages = prompts.build_intake_prompt(SAMPLE)
    raw = llm.chat(messages, temperature=0.3, max_tokens=1200,
                   json_mode=True, timeout=60, retries=2)
    print("raw:", raw)
    ok, parsed = prompts.validate_intake_json(raw)
    if not ok:
        print(f"VALIDATION FAILED: {parsed}")
        return 1
    print("validated JSON:", json.dumps(parsed, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())