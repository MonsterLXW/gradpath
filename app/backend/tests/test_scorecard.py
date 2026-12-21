"""pytest for the GradPath Scorecard client (task t06).

No network anywhere: every test monkeypatches ``scorecard.requests.get``
with a counting fake, so the cache-first / degrade-honestly ladder is
exercised deterministically. Covers:
- cache-hit path serves from ``scorecard_extracts`` with ZERO HTTP calls
  even when a key is configured;
- cache-miss -> live fetch -> upsert path (list payload + per-id
  ``colleges:{id}`` / ``cip2ay:{cip_code}`` extracts = the unitid
  reconciliation record), then a cache hit on the next call;
- API-down paths (exception, non-200, unparseable body, empty page)
  degrade to the seeded tables with ``provenance`` stamps and never
  raise; the seeded path warms the extract cache (source "seed");
- no-key / placeholder-key mode makes zero HTTP calls;
- response shapes match architecture.md §3 (college / major / outcome
  row keys) and the §4.5-consistent provenance vocabulary.
"""

import sys
from pathlib import Path

import pytest
import requests

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import scorecard  # noqa: E402
import seed  # noqa: E402


class FakeResponse:
    """Minimal requests.Response stand-in: status_code + json()."""

    def __init__(self, payload=None, status_code=200, json_raises=False):
        self._payload = payload
        self.status_code = status_code
        self._json_raises = json_raises

    def json(self):
        if self._json_raises:
            raise ValueError("body is not json")
        return self._payload


class CountingGet:
    """Counts HTTP calls (zero-network assertions) and replays a canned reply."""

    def __init__(self, response=None, exc=None):
        self.calls: list[dict] = []
        self.response = response if response is not None else FakeResponse({"results": []})
        self.exc = exc

    def __call__(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        if self.exc is not None:
            raise self.exc
        return self.response


@pytest.fixture()
def seeded_db(tmp_path):
    """A temp DB seeded by t05's seeder (colleges/majors/outcomes + sample plan)."""
    path = tmp_path / "gradpath_t06_scorecard.db"
    seed.seed(db_path=path)
    return path


@pytest.fixture()
def conn(seeded_db):
    c = db.get_connection(seeded_db)
    yield c
    c.close()


@pytest.fixture()
def bare_db_path(tmp_path):
    """A schema-only DB (no seed rows) for graceful no-data checks."""
    path = tmp_path / "gradpath_t06_bare.db"
    db.init_db(path)
    return path


# ---------------------------------------------------------------------------
# fetch_colleges — the honesty ladder
# ---------------------------------------------------------------------------

def test_fetch_colleges_cache_hit_no_http(conn, monkeypatch):
    """Cache-first: a warm extract serves with zero HTTP calls, key or not."""
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    row = {"id": 999001, "name": "Cached Tech", "city": "Reno", "state": "NV",
           "control": "Public", "level": "4-year", "sticker_price": 20000,
           "avg_net_price": 10000, "grad_rate_pct": 55.0, "median_debt": 18000}
    scorecard.cache_put(conn, "colleges:list:50", {"colleges": [row]}, source="scorecard")
    conn.commit()

    fake = CountingGet()
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_colleges(api_key="test-key", limit=50, conn=conn)

    assert fake.calls == []  # zero network on a cache hit
    assert result["provenance"] == "cached"
    assert result["cache_key"] == "colleges:list:50"
    assert result["colleges"] == [row]


def test_fetch_colleges_live_fetch_and_upsert(conn, monkeypatch):
    """Cache miss + key: live pull maps rows, upserts list + per-id extracts."""
    payload = {"metadata": {"total": 2}, "results": [
        {"ID": 999001, "NAME": "Test Tech Institute", "CITY": "Austin", "STATE": "TX",
         "CONTROL": 2, "LEVEL": 2,
         "sticker_price": 30000, "avg_net_price": 15000,
         "grad_rate_pct": 60.0, "median_debt": 21000},
        {"ID": 999002, "name": "Coastal Community College", "city": "Tacoma", "state": "WA",
         "control": "Public", "level": "2-year",
         "latest.cost.tuition.in_state": 6000, "latest.cost.avg_net_price.all": 3500,
         "grad_rate": 40.0, "latest.aid.median_debt": 9000},
    ]}
    fake = CountingGet(response=FakeResponse(payload))
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_colleges(api_key="test-key", limit=2, conn=conn)

    assert result["provenance"] == "live"
    assert len(fake.calls) == 1
    assert fake.calls[0]["url"].endswith("/schools")
    assert fake.calls[0]["params"]["api_key"] == "test-key"
    assert fake.calls[0]["timeout"] == 15

    rows = result["colleges"]
    assert len(rows) == 2
    # §3 college row shape; numeric CONTROL/LEVEL codes mapped to text
    assert rows[0] == {"id": 999001, "name": "Test Tech Institute", "city": "Austin",
                       "state": "TX", "control": "Private nonprofit", "level": "4-year",
                       "sticker_price": 30000, "avg_net_price": 15000,
                       "grad_rate_pct": 60.0, "median_debt": 21000}
    assert rows[1]["control"] == "Public"
    assert rows[1]["level"] == "2-year"
    assert rows[1]["avg_net_price"] == 3500  # dotted Scorecard alias accepted

    # upsert: list payload + per-id extracts (unitid reconciliation record)
    assert scorecard.get_cached(conn, "colleges:list:2") == {"colleges": rows}
    assert scorecard.get_cached(conn, "colleges:999001")["name"] == "Test Tech Institute"
    assert scorecard.get_cached(conn, "colleges:999002")["avg_net_price"] == 3500

    # the next identical call is a cache hit — zero additional HTTP
    fake.calls.clear()
    again = scorecard.fetch_colleges(api_key="test-key", limit=2, conn=conn)
    assert again["provenance"] == "cached"
    assert fake.calls == []


def test_fetch_colleges_api_down_degrades_to_seeded(conn, monkeypatch):
    """Upstream exception: seeded tables serve, provenance stamped, cache warmed."""
    monkeypatch.setenv("SCORECARD_API_KEY", "test-key")
    fake = CountingGet(exc=requests.ConnectionError("upstream down"))
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_colleges(conn=conn)  # default limit=50

    assert result["provenance"] == "seeded"  # never raises on failure
    assert len(fake.calls) == 1  # tried live once, then degraded
    names = {row["name"] for row in result["colleges"]}
    assert "University of Florida" in names  # idea.md claim (a) college seeded
    uf = next(r for r in result["colleges"] if r["name"] == "University of Florida")
    assert uf["sticker_price"] == 28676
    assert uf["avg_net_price"] == 13290
    # the seeded path warms the list cache (source "seed")
    warmed = db.get_extract(conn, "colleges:list:50")
    assert warmed is not None and warmed["source"] == "seed"


def test_fetch_colleges_no_key_zero_http(conn, monkeypatch):
    """No key configured: cached/seeded path only, zero HTTP calls."""
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    fake = CountingGet()
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_colleges(conn=conn)

    assert fake.calls == []  # no key => no network at all
    assert result["provenance"] == "seeded"
    assert len(result["colleges"]) >= 30  # the t05 fixture volume


def test_fetch_colleges_placeholder_key_counts_as_no_key(conn, monkeypatch):
    """The .env.example placeholder value is not a real key: zero HTTP calls."""
    monkeypatch.setenv("SCORECARD_API_KEY", "your-scorecard-key")
    fake = CountingGet()
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_colleges(conn=conn)

    assert fake.calls == []
    assert result["provenance"] == "seeded"


@pytest.mark.parametrize("response", [
    FakeResponse(None, status_code=401),      # rate-limited / bad key
    FakeResponse(json_raises=True),           # unparseable body
    FakeResponse({"results": []}),            # empty live page = a miss
])
def test_fetch_colleges_live_failures_degrade(conn, monkeypatch, response):
    """Non-200, garbage JSON, and empty pages all degrade to seeded, never raise."""
    fake = CountingGet(response=response)
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_colleges(api_key="test-key", conn=conn)

    assert result["provenance"] == "seeded"
    assert result["colleges"]  # seeded rows still served
    assert len(fake.calls) == 1


# ---------------------------------------------------------------------------
# fetch_majors
# ---------------------------------------------------------------------------

def test_fetch_majors_live_normalizes_codes_and_categories(conn, monkeypatch):
    """Live CIP dimension: codes normalized to CIP#### style, categories mapped."""
    payload = {"results": [
        {"CIP2AY": "2703", "name": "Mathematics and Statistics"},
        {"cip_code": "CIP5138", "title": "Nursing"},
        {"code": "41.0801", "field_of_study": "Marine Biology"},
        {"name": "Missing Code College"},  # no cip -> skipped, not cached
    ]}
    fake = CountingGet(response=FakeResponse(payload))
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_majors(api_key="test-key", conn=conn)

    assert result["provenance"] == "live"
    assert result["cache_key"] == "cip2ay:list"
    assert fake.calls[0]["url"].endswith("/majors")
    rows = {row["cip_code"]: row for row in result["majors"]}
    assert set(rows) == {"CIP2703", "CIP5138", "CIP410801"}
    assert rows["CIP2703"]["category"] == "STEM"        # series 27 math
    assert rows["CIP5138"]["category"] == "Health"      # series 51 health
    assert rows["CIP410801"]["category"] == "STEM"      # series 41 physical
    assert rows["CIP2703"] == {"cip_code": "CIP2703", "name": "Mathematics and Statistics",
                               "category": "STEM"}
    # upsert: list payload + per-cip extracts
    assert scorecard.get_cached(conn, "cip2ay:list")["majors"] == result["majors"]
    assert scorecard.get_cached(conn, "cip2ay:CIP5138")["name"] == "Nursing"


def test_fetch_majors_cache_hit_no_http(conn, monkeypatch):
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    majors = [{"cip_code": "CIP4108", "name": "Marine Biology and Marine Science",
               "category": "STEM"}]
    scorecard.cache_put(conn, "cip2ay:list", {"majors": majors}, source="scorecard")
    conn.commit()

    fake = CountingGet()
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_majors(api_key="test-key", conn=conn)

    assert fake.calls == []
    assert result["provenance"] == "cached"
    assert result["majors"] == majors


def test_fetch_majors_down_falls_back_to_seeded(conn, monkeypatch):
    monkeypatch.setenv("SCORECARD_API_KEY", "test-key")
    fake = CountingGet(exc=Exception("timeout"))
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_majors(conn=conn)

    assert result["provenance"] == "seeded"
    assert len(result["majors"]) >= 40  # t05 fixture volume
    cips = {row["cip_code"] for row in result["majors"]}
    # the six demo majors (architecture.md §7) all present in the seeded tier
    assert {"CIP4108", "CIP5138", "CIP5202", "CIP1108", "CIP1302", "CIP4501"} <= cips
    assert scorecard.get_cached(conn, "cip2ay:list") is not None  # warmed


# ---------------------------------------------------------------------------
# fetch_outcomes — costs/graduation/earnings by institution+field
# ---------------------------------------------------------------------------

def test_fetch_outcomes_live_fetch_and_upsert(conn, monkeypatch):
    payload = {"results": [{"ID": 446653, "CIP4108": {
        "median_earnings": 58900, "median_debt": 12000, "graduates": 120}}]}
    fake = CountingGet(response=FakeResponse(payload))
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_outcomes(446653, "CIP4108", api_key="test-key", conn=conn)

    assert result["provenance"] == "live"
    assert result["cache_key"] == "outcomes:446653:CIP4108"
    assert result["outcome"] == {"college_id": 446653, "cip_code": "CIP4108",
                                 "median_earnings": 58900, "median_debt": 12000,
                                 "graduates": 120}
    assert fake.calls[0]["params"]["ID"] == 446653
    # upsert: the extract serves the next call from cache
    cached = scorecard.get_cached(conn, "outcomes:446653:CIP4108")
    assert cached["outcome"]["median_earnings"] == 58900

    fake.calls.clear()
    again = scorecard.fetch_outcomes(446653, "CIP4108", api_key="test-key", conn=conn)
    assert again["provenance"] == "cached"
    assert fake.calls == []


def test_fetch_outcomes_cache_hit_no_http(conn, monkeypatch):
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    scorecard.cache_put(conn, "outcomes:102928:CIP5202",
                        {"outcome": {"college_id": 102928, "cip_code": "CIP5202",
                                     "median_earnings": 61000, "median_debt": 15000,
                                     "graduates": 80}}, source="scorecard")
    conn.commit()

    fake = CountingGet()
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_outcomes(102928, "CIP5202", conn=conn)

    assert fake.calls == []
    assert result["provenance"] == "cached"
    assert result["outcome"]["median_earnings"] == 61000


def test_fetch_outcomes_down_falls_back_to_seeded(conn, monkeypatch):
    monkeypatch.setenv("SCORECARD_API_KEY", "test-key")
    fake = CountingGet(exc=Exception("down"))
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_outcomes(446653, "CIP4108", conn=conn)

    assert result["provenance"] == "seeded"
    assert result["outcome"] is not None
    assert result["outcome"]["median_earnings"] is not None  # seeded UF marine row
    warmed = db.get_extract(conn, "outcomes:446653:CIP4108")
    assert warmed is not None and warmed["source"] == "seed"


def test_fetch_outcomes_missing_pair_is_graceful(bare_db_path, monkeypatch):
    """No data anywhere (bare schema DB): outcome None, no cache entry, no raise."""
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    fake = CountingGet()
    monkeypatch.setattr(scorecard.requests, "get", fake)

    result = scorecard.fetch_outcomes(1, "CIP0000", db_path=bare_db_path)

    assert fake.calls == []  # no key => zero HTTP
    assert result["outcome"] is None
    assert result["provenance"] == "seeded"  # deepest tier consulted
    assert result["cache_key"] == "outcomes:1:CIP0000"
    # a None outcome is not cached — there is nothing to remember
    with db.connection(bare_db_path) as c:
        assert db.get_extract(c, "outcomes:1:CIP0000") is None


# ---------------------------------------------------------------------------
# Shapes + provenance vocabulary (architecture.md §3/§4)
# ---------------------------------------------------------------------------

def test_fetch_shapes_match_architecture(conn, monkeypatch):
    """Row keys match the §3 schema columns; every response carries
    provenance + cache_key."""
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    fake = CountingGet()
    monkeypatch.setattr(scorecard.requests, "get", fake)

    colleges = scorecard.fetch_colleges(conn=conn)
    majors = scorecard.fetch_majors(conn=conn)
    outcomes = scorecard.fetch_outcomes(446653, "CIP4108", conn=conn)

    assert set(colleges["colleges"][0]) == {
        "id", "name", "city", "state", "control", "level",
        "sticker_price", "avg_net_price", "grad_rate_pct", "median_debt"}
    assert set(majors["majors"][0]) == {"cip_code", "name", "category"}
    assert set(outcomes["outcome"]) == {
        "college_id", "cip_code", "median_earnings", "median_debt", "graduates"}
    for result in (colleges, majors, outcomes):
        assert result["provenance"] in {"live", "cached", "seeded"}
        assert result["cache_key"]