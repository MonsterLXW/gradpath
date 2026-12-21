"""GradPath backend entrypoint (task t04, plan/architecture.md §2).

FastAPI app wiring:
- lifespan startup applies the SQLite schema via db.init_db() (idempotent).
- GET /health returns the §4.1 shape {"status", "llm_model", "llm_reachable"};
  the reachability probe (llm.reachable, GET {VLLM_BASE_URL}/models, 3s
  timeout) is memoized for 30s so demo-day health polls never hammer vLLM
  (§4.1/§7), and a probe failure can never take /health down (§5.4).
- uniform {"error": {"code", "message"}} envelope for 404 / 405 / 422 / 500
  and for domain errors raised as ApiError (§4/§8).
- permissive CORS naming the Vite dev-server origin http://localhost:8302
  (state.json ports: backend 8301, frontend 8302).
- feature routers (t08-t11: intake, majors, plans, compare) are included
  under /api when they exist; the template try/except-ImportError pattern
  keeps the app (and /health) green before they are created.

Run:  uvicorn main:app --host 127.0.0.1 --port 8301   (or: python -I main.py)
"""

from __future__ import annotations

import importlib
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

import db
import llm

# ---------------------------------------------------------------------------
# Configuration — env with safe defaults (state.json: backend :8301)
# ---------------------------------------------------------------------------

FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:8302")
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8301"))

# /health LLM-probe memo window (architecture.md §4.1: "result cached 30s").
PROBE_CACHE_SECONDS = 30.0

# Snake_case envelope codes derived from the status when a router raises a
# plain HTTPException; domain codes come from ApiError (architecture.md §4).
_STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    422: "validation_error",
    429: "too_many_requests",
    500: "internal_error",
    503: "upstream_unavailable",
}


def error_envelope(code: str, message: str) -> dict:
    """The uniform error body required by architecture.md §4."""
    return {"error": {"code": code, "message": message}}


class ApiError(Exception):
    """Domain error with an explicit snake_case code (architecture.md §4).

    Routers raise e.g. ``ApiError(404, "college_not_found", "No college with
    id 291823")``; the handler renders it in the uniform envelope. Plain
    ``HTTPException`` raises keep working — their code is derived from the
    status via :data:`_STATUS_CODES`.
    """

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


# ---------------------------------------------------------------------------
# /health cached LLM probe (architecture.md §4.1, §7)
# ---------------------------------------------------------------------------

# Module-level (monotonic_timestamp, reachable) memo — the 30s cache window
# lives here per the t04 spec. Best-effort by design: a racy duplicate probe
# is harmless (the probe is a read-only /models GET).
_probe_cache: tuple[float, bool] | None = None


def llm_reachable_cached() -> bool:
    """Memoized ``llm.reachable(timeout=3)``; never raises, probes ≤ once/30s.

    Any probe exception (or a non-200 from vLLM) is memoized as False so a
    down LLM degrades /health to ``llm_reachable: false`` instead of a 5xx
    (architecture.md §5.4: the product never hard-fails on an outage).
    """
    global _probe_cache
    now = time.monotonic()
    if _probe_cache is not None and (now - _probe_cache[0]) < PROBE_CACHE_SECONDS:
        return _probe_cache[1]
    try:
        reachable = bool(llm.reachable(timeout=3))
    except Exception:  # the probe must never take /health down (§5.4)
        reachable = False
    _probe_cache = (now, reachable)
    return reachable


def reset_probe_cache() -> None:
    """Drop the memoized probe result (tests; config reloads)."""
    global _probe_cache
    _probe_cache = None


# ---------------------------------------------------------------------------
# Error envelope handlers (architecture.md §4/§8)
# ---------------------------------------------------------------------------

def _validation_message(exc: RequestValidationError) -> str:
    """Human-readable summary of the first Pydantic error (§8)."""
    errors = exc.errors()
    if not errors:
        return "Invalid request"
    first = errors[0]
    location = ".".join(
        str(part) for part in first.get("loc", ()) if part != "body"
    )
    message = str(first.get("msg", "Invalid request"))
    return f"{location}: {message}" if location else message


def register_error_handlers(app: FastAPI) -> None:
    """Attach the uniform {"error": {"code", "message"}} envelope handlers.

    Covers domain errors (:class:`ApiError`), plain HTTP status errors
    (404/405/...), request-validation failures (422) and unhandled
    exceptions (500). Exposed as a function so tests can attach the same
    handlers to a minimal app.
    """

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(exc.code, exc.message),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, f"http_{exc.status_code}")
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(code, str(exc.detail)),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=error_envelope(_STATUS_CODES[422], _validation_message(exc)),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        # Honest 500 envelope; the traceback belongs in the server log, not
        # in the client payload (§8: never hard-fail the product on an error).
        return JSONResponse(
            status_code=500,
            content=error_envelope(_STATUS_CODES[500], "Internal server error"),
        )


# ---------------------------------------------------------------------------
# Router wiring (feature routers are created in t08-t11)
# ---------------------------------------------------------------------------

def include_routers(app: FastAPI) -> None:
    """Include feature routers under /api when they exist.

    Template try/except-ImportError pattern per router: /health and the rest
    of the app stay green before routers/intake.py, routers/majors.py,
    routers/plans.py and routers/compare.py are created (t08-t11). Each
    module is expected to expose a ``router`` (APIRouter) attribute.
    """
    for name in ("intake", "majors", "plans", "compare"):
        try:
            module = importlib.import_module(f"routers.{name}")
        except ImportError:
            continue
        app.include_router(module.router, prefix="/api")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: apply the schema idempotently (architecture.md §3)."""
    db.init_db()
    yield


def create_app() -> FastAPI:
    """Build the GradPath API app (the module-level :data:`app` below)."""
    app = FastAPI(title="GradPath API", version="1.0.0", lifespan=lifespan)

    # CORS names the frontend origin explicitly (architecture.md §9) instead
    # of a wildcard: the committed default is the Vite dev/preview server on
    # :8302 (state.json / vite.config.ts), overridable per deployment via the
    # FRONTEND_ORIGIN env var. Methods/headers stay permissive (template
    # default, §9) — the API is a public demo with no credentials in play.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[FRONTEND_ORIGIN],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict:
        """Liveness + LLM glance (architecture.md §4.1); always 200."""
        return {
            "status": "ok",
            "llm_model": llm.MODEL,
            "llm_reachable": llm_reachable_cached(),
        }

    register_error_handlers(app)
    include_routers(app)
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT)