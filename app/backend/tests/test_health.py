"""pytest for the GradPath app core wiring (task t04).

No network anywhere: every /health test monkeypatches llm.reachable and the
probe memo is reset per test via main.reset_probe_cache(). Covers:
- architecture.md §4.1: GET /health -> 200 {"status", "llm_model",
  "llm_reachable"}; the probe is memoized for 30s and a raising probe never
  escapes /health;
- §4/§8: uniform {"error": {"code", "message"}} envelope on 404 (unknown
  route), 422 (validation), 500 (unhandled) and domain ApiError;
- startup runs db.init_db() via the lifespan (schema applied, dir created);
- CORS for the Vite dev-server origin http://localhost:8302.

Uses the t01/t03 sys.path.insert convention so collection works under
`python -I -m pytest` from app/backend.
"""

import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402
from main import ApiError, app, register_error_handlers  # noqa: E402


@pytest.fixture
def client(monkeypatch, tmp_path):
    """/health-safe TestClient: throwaway DB, fresh probe memo, lifespan on."""
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", tmp_path / "gradpath-test.db")
    monkeypatch.setattr(llm, "reachable", lambda timeout=3: True)
    main.reset_probe_cache()
    with TestClient(app) as client:
        yield client


# ---------------------------------------------------------------------------
# GET /health (architecture.md §4.1)
# ---------------------------------------------------------------------------

def test_health_ok_shape(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body["llm_model"], str) and body["llm_model"]
    assert body["llm_model"] == llm.MODEL
    assert body["llm_reachable"] is True


def test_health_llm_down_still_200(client, monkeypatch):
    monkeypatch.setattr(llm, "reachable", lambda timeout=3: False)
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"  # §4.1: always 200, LLM-down is not an error
    assert body["llm_reachable"] is False


def test_health_probe_exception_never_escapes(client, monkeypatch):
    def exploding_probe(timeout=3):
        raise RuntimeError("vLLM tunnel exploded")

    monkeypatch.setattr(llm, "reachable", exploding_probe)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["llm_reachable"] is False


def test_health_probe_memoized_for_30s(client, monkeypatch):
    assert main.PROBE_CACHE_SECONDS == 30.0  # architecture.md §4.1
    calls: list[int] = []

    def counting_probe(timeout=3):
        calls.append(timeout)
        return True

    monkeypatch.setattr(llm, "reachable", counting_probe)
    for _ in range(3):
        assert client.get("/health").json()["llm_reachable"] is True
    assert len(calls) == 1  # 3 polls, 1 probe inside the memo window
    main.reset_probe_cache()
    assert client.get("/health").json()["llm_reachable"] is True
    assert len(calls) == 2  # after the window expires, the probe runs again


# ---------------------------------------------------------------------------
# Error envelope + CORS + startup (architecture.md §4/§8, state.json ports)
# ---------------------------------------------------------------------------

def test_unknown_route_returns_error_envelope(client):
    r = client.get("/api/definitely-not-a-route")
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "not_found"
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]


def test_cors_allows_frontend_origin(client):
    r = client.get("/health", headers={"Origin": "http://localhost:8302"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] in {
        "*",
        "http://localhost:8302",
    }


def test_cors_default_names_origin_not_wildcard(client):
    # Security audit (§9 posture): the committed default names the frontend
    # origin (FRONTEND_ORIGIN, default http://localhost:8302) — the matching
    # origin echoes exactly, and an unrelated origin gets NO wildcard ACAO.
    r = client.get("/health", headers={"Origin": "http://localhost:8302"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:8302"

    other = client.get("/health", headers={"Origin": "https://elsewhere.example"})
    assert other.status_code == 200
    assert other.headers.get("access-control-allow-origin") is None


def test_startup_runs_init_db(monkeypatch, tmp_path):
    db_file = tmp_path / "startup" / "gradpath.db"
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", db_file)
    monkeypatch.setattr(llm, "reachable", lambda timeout=3: True)
    main.reset_probe_cache()
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
    assert db_file.exists()  # lifespan created the db (and its parent dir)
    conn = db.get_connection(db_file)
    try:
        names = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    finally:
        conn.close()
    assert set(db.TABLES) <= names


# --- envelope handlers on a minimal app (422 / 500 / domain ApiError) ------

class _Intake(BaseModel):
    text: str
    budget_per_year: int | None = None


def _handler_probe_app() -> FastAPI:
    """Minimal app carrying main.py's handlers + one route per envelope case."""
    sub = FastAPI()
    register_error_handlers(sub)

    @sub.post("/echo")
    def echo(payload: _Intake) -> dict:
        return {"echo": payload.model_dump()}

    @sub.get("/domain-error")
    def domain_error() -> dict:
        raise ApiError(404, "college_not_found", "No college with id 999999")

    @sub.get("/boom")
    def boom() -> dict:
        raise RuntimeError("unexpected failure")

    return sub


def test_validation_error_uses_envelope():
    with TestClient(_handler_probe_app()) as client:
        r = client.post("/echo", json={})
        assert r.status_code == 422
        body = r.json()
        assert set(body) == {"error"}
        assert body["error"]["code"] == "validation_error"
        assert "text" in body["error"]["message"]  # names the missing field


def test_domain_api_error_uses_envelope():
    with TestClient(_handler_probe_app()) as client:
        r = client.get("/domain-error")
        assert r.status_code == 404
        assert r.json() == {
            "error": {
                "code": "college_not_found",
                "message": "No college with id 999999",
            }
        }


def test_unhandled_exception_uses_envelope():
    # starlette's ServerErrorMiddleware sends the handler's response and then
    # always re-raises (so servers log the traceback); raise_server_exceptions
    # =False lets TestClient surface the 500 envelope instead of re-raising.
    with TestClient(_handler_probe_app(), raise_server_exceptions=False) as client:
        r = client.get("/boom")
        assert r.status_code == 500
        assert r.json() == {
            "error": {"code": "internal_error", "message": "Internal server error"}
        }