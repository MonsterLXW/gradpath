"""GradPath backend services — deterministic plan engine + LLM-down fallbacks.

Every module here is a pure, stdlib-only transformation (no I/O, no network,
no LLM), so the plan math is deterministic and unit-testable without a
database (architecture.md §2; idea.md §4 AI-vs-deterministic split):

* :mod:`services.planner`   — financed-plan math: line items, 4-yr totals,
  debt load, payback ratio, provenance (task t07).
* :mod:`services.fallbacks` — keyword/category map + template sentences used
  when the vLLM endpoint is down or returns schema-invalid JSON (task t03).
* ``services.compare`` / ``services.explain`` land here in task t11
  (multi-plan delta math + tradeoff sentences).

The planner's public API is re-exported for callers::

    from services import build_plan, persist_plan
"""

from services.compare import compare_plans, compute_comparison
from services.explain import explain
from services.planner import build_plan, persist_plan

__all__ = [
    "build_plan",
    "persist_plan",
    "compute_comparison",
    "compare_plans",
    "explain",
]