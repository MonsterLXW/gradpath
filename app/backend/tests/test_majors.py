"""pytest for the majors exploration + colleges search routes (task t10,
architecture.md §4.3-§4.4).

No network anywhere: the client fixture seeds a throwaway DB and clears the
Scorecard key (zero-HTTP cached/seeded paths). Covers:

- demo arc: GET /api/majors?interests=marine+biology&budget_per_year=20000
  routes to the STEM-marine majors with CIP4108 ranked first, college rows
  carrying the real data-bar figures (sticker/net price, grad rate,
  median debt, median earnings) and budget_fit BOOLEANS;
- budget annotation WITHOUT filtering: over-budget colleges are still
  served (annotated), under-budget sorts first;
- interest->category routing via the shared fallbacks keyword map,
  category filter, tolerant cip_code lookup (+ 404 major_not_found);
- colleges search: q on name/city/state, state/control/level filters,
  limit respected, §4.4 row shape;
- cache-first provenance with a counting HTTP mock: seeded -> cached,
  zero network in keyless mode; live tier with a key configured;
- graceful major without outcome rows (colleges + null earnings, no 500);
- 422 invalid_params / 404 envelopes; deterministic ordering; zero LLM
  calls (§5.4).

Uses the t01/t03/t04 sys.path.insert convention so collection works under
`python -I -m pytest` from app/backend.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402
import scorecard  # noqa: E402
import seed  # noqa: E402
from main import app  # noqa: E402

# §3 college vocabulary (control/level filter allowlists under test).
CONTROL_VALUES = ("Public", "Private nonprofit", "Private for-profit")


def _fake_response(payload):
    """Minimal requests.Response stand-in for the counting mock."""

    class _Resp:
        status_code = 200

        def json(self):
            return payload

    return _Resp()


def _counting_get(monkeypatch, payload=None):
    """Monkeypatch scorecard.requests.get with a URL-counting stub.

    The mock never fails (a live-tier test may want a realistic payload);
    tests assert on the recorded call list to prove the cached/seeded
    paths make ZERO HTTP calls. Returns the call list."""

    calls = []

    def fake_get(url, params=None, timeout=None, **kwargs):
        calls.append(url)
        return _fake_response(
            payload if payload is not None else {"results": []}
        )

    monkeypatch.setattr(scorecard.requests, "get", fake_get)
    return calls


@pytest.fixture
def client(monkeypatch, tmp_path):
    """Seeded, network-free TestClient over the full app.

    Throwaway DB (db.DEFAULT_DB_PATH), Scorecard key cleared (the
    zero-HTTP seeded/cached paths), then seed.seed() populates the
    colleges/majors/outcomes fixtures.
    """
    monkeypatch.setattr(
        db, "DEFAULT_DB_PATH", tmp_path / "gradpath-majors-test.db"
    )
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    seed.seed()
    with TestClient(app) as client:
        yield client


# ---------------------------------------------------------------------------
# Router inclusion (main.py include_routers hook)
# ---------------------------------------------------------------------------

def test_majors_colleges_routes_included_under_api(client):
    spec = client.get("/openapi.json").json()
    for path, method in (("/api/majors", "get"), ("/api/colleges", "get")):
        assert path in spec["paths"], path
        assert method in spec["paths"][path], (path, method)


# ---------------------------------------------------------------------------
# GET /api/majors — interest routing, data bars, budget annotation
# ---------------------------------------------------------------------------

def test_demo_sentence_interests_route_to_stem_marine(client):
    """'marine biology' + $20k budget -> CIP4108 first with data-bar
    figures and budget_fit booleans (§4.3, idea.md journey A step 2)."""
    r = client.get(
        "/api/majors",
        params={"interests": "marine biology", "budget_per_year": 20000},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == len(body["majors"])
    assert body["provenance"] in ("live", "cached", "seeded")

    codes = [m["cip_code"] for m in body["majors"]]
    assert "CIP4108" in codes
    # Name + category top match ranks first; only STEM-marine-routed
    # majors are candidates (the keyword map sends 'marine biology' to
    # the STEM category via CIP4108's name).
    assert body["majors"][0]["cip_code"] == "CIP4108"
    assert body["majors"][0]["name"] == "Marine Biology and Marine Science"
    assert body["majors"][0]["category"] == "STEM"
    assert set(codes) == {"CIP4108", "CIP1108", "CIP1401", "CIP2703",
                          "CIP4601", "CIP3031"}  # all STEM, ranked

    # Every college row carries the real Scorecard data-bar figures and
    # budget_fit as a boolean (annotation, not filtering).
    colleges = body["majors"][0]["colleges"]
    assert 1 <= len(colleges) <= 6  # default limit: 6 colleges per major
    for row in colleges:
        assert row["sticker_price"] is not None
        assert row["avg_net_price"] is not None
        assert row["grad_rate_pct"] is not None
        assert row["median_debt"] is not None
        assert row["median_earnings"] is not None
        assert isinstance(row["budget_fit"], bool)
        assert row["budget_fit"] == (row["avg_net_price"] <= 20000)


def test_interest_singular_alias(client):
    """'interest' (singular) is accepted as an alias of 'interests' —
    same parsing, same ranking."""
    r = client.get(
        "/api/majors",
        params={"interest": "marine biology", "budget_per_year": 20000},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["majors"][0]["cip_code"] == "CIP4108"
    assert body["total"] == 6


def test_budget_annotates_without_filtering(client):
    """budget_per_year=20000 annotates budget_fit on rows WITHOUT
    filtering them out: over-budget colleges are still served."""
    r = client.get("/api/majors", params={"budget_per_year": 20000, "limit": 30})
    assert r.status_code == 200
    body = r.json()
    rows = [row for m in body["majors"] for row in m["colleges"]]
    # 30 colleges shown per major even though 7 of the 33 exceed $20k net.
    assert len(rows) == 30 * body["total"]
    fits = {row["budget_fit"] for row in rows}
    assert fits == {True, False}  # over-budget rows annotated, not dropped
    # Fit-first ordering within every major (§4.3 "rank ... budget fit").
    for m in body["majors"]:
        flags = [row["budget_fit"] for row in m["colleges"]]
        assert flags == sorted(flags, key=lambda f: 0 if f else 1)


def test_budget_below_every_net_still_returns_rows(client):
    """A $500 budget fits nothing — rows are still returned (annotated
    False), proving annotation never filters (t10 spec)."""
    r = client.get("/api/majors", params={"budget_per_year": 500})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 44  # every seeded major still returned
    for m in body["majors"]:
        assert len(m["colleges"]) == 6  # default limit per major
        for row in m["colleges"]:
            assert row["budget_fit"] is False


def test_no_budget_means_null_budget_fit(client):
    r = client.get("/api/majors")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 44
    for m in body["majors"]:
        for row in m["colleges"]:
            assert row["budget_fit"] is None  # annotation only when budget given


def test_multi_interest_token_ranking(client):
    """Two interest tokens: each name-matches its major (CIP4108,
    CIP5138), both categories pull their majors in, and the name match
    also pulls CIP5109 Practical Nursing (Trades); deterministic cip
    tiebreak puts CIP4108 first."""
    r = client.get(
        "/api/majors",
        params={"interests": "marine biology, nursing", "budget_per_year": 20000},
    )
    assert r.status_code == 200
    codes = [m["cip_code"] for m in r.json()["majors"]]
    assert codes[:3] == ["CIP4108", "CIP5138", "CIP5109"]
    # 6 STEM (marine biology -> STEM) + 5 Health (nursing -> Health)
    # + CIP5109 Practical Nursing and Nursing Assistant Training (Trades,
    # name match only).
    assert len(codes) == 12


def test_empty_interests_treated_as_no_filter(client):
    r = client.get("/api/majors", params={"interests": " , , "})
    assert r.status_code == 200
    assert r.json()["total"] == 44  # all categories show


def test_category_filter(client):
    r = client.get("/api/majors", params={"category": "Health"})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 5
    assert all(m["category"] == "Health" for m in body["majors"])
    assert "CIP5138" in [m["cip_code"] for m in body["majors"]]


def test_category_filter_case_insensitive(client):
    r = client.get("/api/majors", params={"category": "social science"})
    assert r.status_code == 200
    assert all(m["category"] == "Social Science" for m in r.json()["majors"])


def test_cip_code_filter_and_normalization(client):
    for cip in ("CIP4108", "cip4108", "4108"):
        r = client.get("/api/majors", params={"cip_code": cip})
        assert r.status_code == 200, cip
        body = r.json()
        assert body["total"] == 1
        assert body["majors"][0]["cip_code"] == "CIP4108"
        assert body["majors"][0]["name"] == "Marine Biology and Marine Science"


def test_unknown_cip_code_404_envelope(client):
    r = client.get("/api/majors", params={"cip_code": "CIP9999"})
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "major_not_found"


def test_major_without_outcomes_is_graceful(client):
    """A major with zero outcome rows still returns colleges (from the
    colleges table) with null earnings — no 500 (t10 spec)."""
    with db.connection() as conn:
        conn.execute("DELETE FROM major_outcomes WHERE cip_code = 'CIP1302'")
    r = client.get("/api/majors", params={"cip_code": "CIP1302"})
    assert r.status_code == 200
    m = r.json()["majors"][0]
    assert m["cip_code"] == "CIP1302"
    assert m["name"] == "Elementary Education"
    assert m["category"] == "Education"
    assert m["colleges"]  # colleges still served
    for row in m["colleges"]:
        assert row["median_earnings"] is None  # null earnings, graceful
        assert row["avg_net_price"] is not None  # cost bars still real


def test_limit_respected_per_major(client):
    r = client.get("/api/majors", params={"limit": 3})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 44
    for m in body["majors"]:
        assert len(m["colleges"]) == 3


def test_deterministic_ordering(client):
    params = {"interests": "marine biology, nursing", "budget_per_year": 20000}
    first = client.get("/api/majors", params=params).json()
    second = client.get("/api/majors", params=params).json()
    # Ranking + college order are byte-identical across calls; only the
    # provenance stamp legitimately advances (seeded -> cached).
    assert first["majors"] == second["majors"]
    assert first["total"] == second["total"] == 12
    assert first["provenance"] == "seeded"
    assert second["provenance"] == "cached"
    codes = [m["cip_code"] for m in first["majors"]]
    assert codes[:2] == ["CIP4108", "CIP5138"]  # name matches, cip tiebreak


# ---------------------------------------------------------------------------
# GET /api/colleges — search, filters, limit, row shape
# ---------------------------------------------------------------------------

def test_colleges_q_name_search(client):
    r = client.get("/api/colleges", params={"q": "community"})
    assert r.status_code == 200
    body = r.json()
    assert body["provenance"] == "seeded"  # zero-key mode
    assert {c["name"] for c in body["colleges"]} == {
        "Community College of Denver",
        "Maricic Community College",
        "Houston Community College",
    }


def test_colleges_q_city_and_state_search(client):
    r = client.get("/api/colleges", params={"q": "gainesville"})
    assert [c["name"] for c in r.json()["colleges"]] == ["University of Florida"]
    r = client.get("/api/colleges", params={"q": "tx"})  # case-insensitive state
    rows = r.json()["colleges"]
    assert len(rows) == 3
    assert all(c["state"] == "TX" for c in rows)


def test_colleges_q_and_state_filter(client):
    r = client.get("/api/colleges", params={"q": "university", "state": "FL"})
    assert r.status_code == 200
    rows = r.json()["colleges"]
    assert len(rows) == 4  # only FL rows
    assert all(c["state"] == "FL" for c in rows)
    assert {c["name"] for c in rows} == {
        "University of Florida",
        "Florida State University",
        "University of South Florida",
        "University of Central Florida",
    }
    # §4.4 row shape: the fields MajorsView/PlanCard need.
    for c in rows:
        assert set(c) >= {
            "id", "name", "city", "state", "control", "level",
            "sticker_price", "avg_net_price", "grad_rate_pct", "median_debt",
        }
        assert c["avg_net_price"] is not None
        assert c["grad_rate_pct"] is not None


def test_colleges_control_level_filters(client):
    r = client.get(
        "/api/colleges", params={"control": "public", "level": "2-year"}
    )
    assert r.status_code == 200
    rows = r.json()["colleges"]
    assert len(rows) == 5  # the five seeded 2-year public colleges
    assert all(
        c["control"] == "Public" and c["level"] == "2-year" for c in rows
    )
    r = client.get("/api/colleges", params={"control": "Private nonprofit"})
    rows = r.json()["colleges"]
    assert rows and all(c["control"] == "Private nonprofit" for c in rows)


def test_colleges_limit_default_and_max(client):
    r = client.get("/api/colleges")
    assert len(r.json()["colleges"]) == 20  # default limit
    r = client.get("/api/colleges", params={"limit": 2})
    assert len(r.json()["colleges"]) == 2
    r = client.get("/api/colleges", params={"limit": 100})
    assert len(r.json()["colleges"]) == 33  # max: every seeded college


# ---------------------------------------------------------------------------
# Error envelopes (422 invalid_params / 404)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path,params", [
    ("/api/majors", {"budget_per_year": "abc"}),
    ("/api/majors", {"budget_per_year": "100"}),  # below the 500 floor
    ("/api/majors", {"budget_per_year": "9999999"}),  # above the 500000 ceiling
    ("/api/majors", {"limit": "abc"}),
    ("/api/majors", {"limit": "0"}),
    ("/api/majors", {"category": "Culinary"}),
    ("/api/majors", {"interests": ",".join(f"t{i}" for i in range(9))}),  # > 8
    ("/api/colleges", {"state": "Florida"}),  # not 2-letter
    ("/api/colleges", {"control": "Charity"}),
    ("/api/colleges", {"level": "Graduate"}),
    ("/api/colleges", {"limit": "0"}),
    ("/api/colleges", {"limit": "101"}),  # above the max 100
])
def test_bad_params_422_envelope(client, path, params):
    r = client.get(path, params=params)
    assert r.status_code == 422, (path, params)
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "invalid_params"


# ---------------------------------------------------------------------------
# Cache-first provenance (counting mock: cached/seeded paths, zero HTTP)
# ---------------------------------------------------------------------------

def test_majors_seed_then_cached_zero_http(client, monkeypatch):
    calls = _counting_get(monkeypatch)
    first = client.get("/api/majors")
    assert first.status_code == 200
    assert first.json()["provenance"] == "seeded"  # no key: seeded tier
    assert calls == []  # zero HTTP in keyless mode
    second = client.get("/api/majors")
    assert second.json()["provenance"] == "cached"  # cache hit serves
    assert calls == []


def test_colleges_seed_then_cached_zero_http(client, monkeypatch):
    calls = _counting_get(monkeypatch)
    first = client.get("/api/colleges", params={"q": "community"})
    assert first.status_code == 200
    assert first.json()["provenance"] == "seeded"
    second = client.get("/api/colleges", params={"q": "community"})
    assert second.json()["provenance"] == "cached"  # cache hit, still seeded rows
    assert {c["name"] for c in second.json()["colleges"]} == {
        "Community College of Denver",
        "Maricic Community College",
        "Houston Community College",
    }
    assert calls == []


def test_majors_live_path_with_key(client, monkeypatch):
    """Cache miss + key configured -> live fetch (counted), extract
    cached, honest 'live' provenance stamp."""
    monkeypatch.setenv("SCORECARD_API_KEY", "test-key-not-real")
    calls = _counting_get(
        monkeypatch,
        payload={"results": [{"CIP2AY": "41.0801", "NAME": "Marine Science/Common"}]},
    )
    r = client.get("/api/majors")
    assert r.status_code == 200
    assert r.json()["provenance"] == "live"
    assert len(calls) == 1
    with db.connection() as conn:
        assert db.get_extract(conn, "cip2ay:list") is not None  # cached for next time


def test_colleges_live_path_with_key_caches(client, monkeypatch):
    monkeypatch.setenv("SCORECARD_API_KEY", "test-key-not-real")
    calls = _counting_get(
        monkeypatch,
        payload={"results": [{
            "ID": 990001, "NAME": "Test Live University", "CITY": "Testville",
            "STATE": "TX", "CONTROL": 1, "LEVEL": 2,
            "sticker_price": 30000, "avg_net_price": 15000,
            "grad_rate_pct": 70.0, "median_debt": 18000,
        }]},
    )
    r = client.get("/api/colleges")
    assert r.status_code == 200
    body = r.json()
    assert body["provenance"] == "live"
    assert len(calls) == 1
    row = body["colleges"][0]
    assert row["name"] == "Test Live University"
    assert row["control"] == "Public"  # numeric code mapped to §3 text
    assert row["level"] == "4-year"
    with db.connection() as conn:
        assert db.get_extract(conn, "colleges:list:100") is not None


# ---------------------------------------------------------------------------
# Cross-cutting: zero-AI read routes (§5.4)
# ---------------------------------------------------------------------------

def test_majors_routes_never_call_llm(client, monkeypatch):
    def exploding_chat(*args, **kwargs):
        raise AssertionError("majors/colleges routes must never call the LLM (§5.4)")

    monkeypatch.setattr(llm, "chat", exploding_chat)
    r = client.get("/api/majors", params={"interests": "marine biology"})
    assert r.status_code == 200
    r = client.get("/api/colleges", params={"q": "community"})
    assert r.status_code == 200