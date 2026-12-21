"""pytest for the GradPath GradBuddy Plan API client (task t06).

No network anywhere: every test monkeypatches ``gradbuddy.requests.post``
with a counting fake. Covers the t06 acceptance contract:
- live path (mocked): key present -> POST costs/grants/loan options ->
  {"plan", "co_branded_link", "source": "gradbuddy_live"} verbatim;
- gated/down/no-key path: cached sample plan (seed extract
  'gradbuddy:sample_plan') re-rendered for the given college with the
  §4.5 deterministic math, source "gradbuddy_cached", ZERO HTTP calls;
- co_branded_link present in EVERY response (live URL, cached sample's
  link, or the fallback partner link) so the UI never breaks;
- plan shape validation: re-rendered line items/totals match the
  architecture §4.5 formulas for colleges beyond the sample's own;
- deterministic skeleton (no sample anywhere): empty-but-valid plan for
  services/planner.py to fill.
"""

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import gradbuddy  # noqa: E402
import seed  # noqa: E402

INTAKE = {"interests": ["marine biology"], "budget_per_year": 10000,
          "preferences": ["low cost"]}


class FakeResponse:
    """Minimal requests.Response stand-in: status_code + json()."""

    def __init__(self, payload=None, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


class CountingPost:
    """Counts HTTP calls (zero-network assertions) and replays a canned reply."""

    def __init__(self, response=None, exc=None):
        self.calls: list[dict] = []
        self.response = response if response is not None else FakeResponse(
            {"plan": {}, "co_branded_link": "https://www.gradbuddy.io/x"})
        self.exc = exc

    def __call__(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        if self.exc is not None:
            raise self.exc
        return self.response


@pytest.fixture()
def seeded_db(tmp_path):
    """A temp DB seeded by t05's seeder (colleges/majors/outcomes + sample plan)."""
    path = tmp_path / "gradpath_t06_gradbuddy.db"
    seed.seed(db_path=path)
    return path


@pytest.fixture()
def conn(seeded_db):
    c = db.get_connection(seeded_db)
    yield c
    c.close()


@pytest.fixture()
def uf(conn):
    """The demo pair from the t05 fixtures: UF (446653) + Marine Biology (CIP4108)."""
    college = db.get_college(conn, 446653)
    major = db.get_major(conn, "CIP4108")
    assert college is not None and major is not None  # fixtures pinned by t05
    return college, major


# ---------------------------------------------------------------------------
# Live path (mocked HTTP)
# ---------------------------------------------------------------------------

def test_get_plan_live_path(conn, uf, monkeypatch):
    college, major = uf
    monkeypatch.delenv("GRADBUDDY_API_URL", raising=False)  # assert the default URL
    live_plan = {
        "student": {"college_name": college["name"]},
        "line_items": [
            {"label": "Tuition & fees (4 yr)", "amount": 114704, "kind": "cost"},
            {"label": "Average grant aid (4 yr)", "amount": -61544, "kind": "grant"},
            {"label": "Loans needed vs budget", "amount": 13160, "kind": "loan"},
        ],
        "four_year_total_cost": 53160,
        "projected_earnings_6yr": 58900,
        "debt_load": 13160,
        "payback_ratio": 0.9,
    }
    fake = CountingPost(response=FakeResponse({
        "plan": live_plan,
        "co_branded_link": "https://www.gradbuddy.io/gradpath/demo/live-uf-marine",
    }))
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(college, major, INTAKE, api_key="gb-test-key", conn=conn)

    assert result["source"] == "gradbuddy_live"
    assert result["plan"] == live_plan  # live plan returned verbatim
    assert result["co_branded_link"] == "https://www.gradbuddy.io/gradpath/demo/live-uf-marine"

    # one POST carrying the student costs/grants/loan options (t06 spec)
    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["url"] == gradbuddy.DEFAULT_GRADBUDDY_API_URL
    assert call["timeout"] == 15
    assert call["headers"]["Authorization"] == "Bearer gb-test-key"
    body = call["json"]
    assert body["college"]["id"] == 446653
    assert body["major"]["cip_code"] == "CIP4108"
    assert body["costs"] == {"sticker_price": 28676, "avg_net_price": 13290}
    assert body["grants"]["estimated_annual_grant_aid"] == 28676 - 13290
    assert body["loan_options"]["budget_per_year"] == 10000
    assert body["interests"] == ["marine biology"]


def test_get_plan_live_url_is_env_configurable(conn, uf, monkeypatch):
    """GRADBUDDY_API_URL moves the endpoint without code changes (state.json)."""
    college, major = uf
    monkeypatch.setenv("GRADBUDDY_API_URL", "https://gradbuddy.example.test/api/v2/plan")
    fake = CountingPost(response=FakeResponse({
        "plan": {"line_items": []}, "co_branded_link": "https://x.test/link"}))
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(college, major, INTAKE, api_key="gb-test-key", conn=conn)

    assert fake.calls[0]["url"] == "https://gradbuddy.example.test/api/v2/plan"
    assert result["source"] == "gradbuddy_live"


# ---------------------------------------------------------------------------
# Gated / down / no-key -> cached sample plan (zero HTTP)
# ---------------------------------------------------------------------------

def test_get_plan_no_key_uses_cached_sample(conn, uf, monkeypatch):
    """No key: zero HTTP calls; the seeded sample plan is re-rendered."""
    college, major = uf
    monkeypatch.delenv("GRADBUDDY_API_KEY", raising=False)
    fake = CountingPost()
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(college, major, INTAKE, conn=conn)

    assert fake.calls == []  # gated/no-key mode makes no network calls
    assert result["source"] == "gradbuddy_cached"
    plan = result["plan"]
    # re-rendered for the given college with the §4.5 deterministic math
    # (UF 28676/13290 at a 10000 budget: gross 114704, grant -61544,
    #  net_4yr 53160, debt 13160, payback round(53160/58900, 2) = 0.9)
    assert plan["student"]["college_name"] == "University of Florida"
    assert plan["student"]["college_id"] == 446653
    assert plan["student"]["cip_code"] == "CIP4108"
    assert plan["student"]["intended_major"] == "Marine Biology and Marine Science"
    assert plan["student"]["budget_per_year"] == 10000
    assert plan["line_items"] == [
        {"label": "Tuition & fees (4 yr)", "amount": 114704, "kind": "cost"},
        {"label": "Average grant aid (4 yr)", "amount": -61544, "kind": "grant"},
        {"label": "Loans needed vs budget", "amount": 13160, "kind": "loan"},
    ]
    assert plan["four_year_total_cost"] == 53160
    assert plan["debt_load"] == 13160
    assert plan["payback_ratio"] == 0.9
    # co-branded link always present — the cached sample's own link
    assert result["co_branded_link"] == (
        "https://www.gradbuddy.io/gradpath/demo/plan/sample-marine-biology-uf")


def test_get_plan_rerender_adapts_math_to_given_college(conn, monkeypatch):
    """Re-render is not an echo: a different college gets recomputed figures."""
    college = db.get_college(conn, 102928)  # ASU Tempe: 24936 sticker / 11480 net
    major = db.get_major(conn, "CIP5202")   # Business Administration
    monkeypatch.delenv("GRADBUDDY_API_KEY", raising=False)
    fake = CountingPost()
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(
        college, major,
        {"interests": ["business"], "budget_per_year": 20000, "preferences": []},
        conn=conn,
    )

    assert fake.calls == []
    assert result["source"] == "gradbuddy_cached"
    plan = result["plan"]
    assert plan["student"]["college_id"] == 102928
    assert plan["student"]["college_name"] == "Arizona State University Tempe"
    assert plan["student"]["cip_code"] == "CIP5202"
    # §4.5 math at a 20k budget: gross 99744, grant -53824, net_4yr 45920,
    # debt 0 (45920 <= 80000), payback round(45920/58900, 2) = 0.78
    assert plan["line_items"] == [
        {"label": "Tuition & fees (4 yr)", "amount": 99744, "kind": "cost"},
        {"label": "Average grant aid (4 yr)", "amount": -53824, "kind": "grant"},
        {"label": "Loans needed vs budget", "amount": 0, "kind": "loan"},
    ]
    assert plan["four_year_total_cost"] == 45920
    assert plan["debt_load"] == 0
    assert plan["payback_ratio"] == 0.78
    assert result["co_branded_link"]  # always present


@pytest.mark.parametrize("failure", ["raises", "status_500", "malformed"])
def test_get_plan_live_failure_degrades_to_cached(conn, uf, monkeypatch, failure):
    """Upstream failure never raises: exception / non-200 / malformed body
    all degrade to the cached sample with the link intact."""
    college, major = uf
    if failure == "raises":
        fake = CountingPost(exc=Exception("connection reset"))
    elif failure == "status_500":
        fake = CountingPost(response=FakeResponse(None, status_code=503))
    else:
        fake = CountingPost(response=FakeResponse({"data": {"nope": True}}))
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(college, major, INTAKE, api_key="gb-test-key", conn=conn)

    assert len(fake.calls) == 1  # tried live once, then degraded
    assert result["source"] == "gradbuddy_cached"
    assert result["plan"]["line_items"]  # re-rendered plan
    assert result["co_branded_link"]     # UI never breaks


def test_get_plan_placeholder_key_counts_as_no_key(conn, uf, monkeypatch):
    """The .env.example placeholder value is not a real key: zero HTTP calls."""
    college, major = uf
    monkeypatch.setenv("GRADBUDDY_API_KEY", "your-gradbuddy-key")
    fake = CountingPost()
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(college, major, INTAKE, conn=conn)

    assert fake.calls == []
    assert result["source"] == "gradbuddy_cached"


def test_get_plan_cached_sample_param_short_circuits(tmp_path, monkeypatch):
    """A pre-loaded sample skips the extract/file lookups entirely."""
    monkeypatch.delenv("GRADBUDDY_API_KEY", raising=False)
    monkeypatch.setattr(gradbuddy, "SAMPLE_PLAN_FILE", tmp_path / "missing.json")
    db_path = tmp_path / "gradpath_t06_param.db"
    db.init_db(db_path)
    sample = {
        "plan": {"student": {}, "line_items": [], "four_year_total_cost": 0,
                 "projected_earnings_6yr": 50000, "debt_load": 0, "payback_ratio": 0.0},
        "co_branded_link": "https://www.gradbuddy.io/gradpath/demo/partner-link",
    }
    fake = CountingPost()
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(
        {"id": 7, "name": "Sample U", "sticker_price": 25000, "avg_net_price": 15000},
        {"cip_code": "CIP1108", "name": "Computer Science", "category": "STEM"},
        {"budget_per_year": 12000},
        cached_sample=sample,
        db_path=db_path,
    )

    assert fake.calls == []
    assert result["source"] == "gradbuddy_cached"
    assert result["co_branded_link"] == "https://www.gradbuddy.io/gradpath/demo/partner-link"
    plan = result["plan"]
    # §4.5 math: gross 100000, grant -40000, net_4yr 60000,
    # debt 60000-48000=12000, payback round(60000/50000, 2) = 1.2
    assert plan["line_items"][0]["amount"] == 100000
    assert plan["line_items"][1]["amount"] == -40000
    assert plan["line_items"][2]["amount"] == 12000
    assert plan["four_year_total_cost"] == 60000
    assert plan["debt_load"] == 12000
    assert plan["payback_ratio"] == 1.2


# ---------------------------------------------------------------------------
# Deterministic skeleton (no sample anywhere)
# ---------------------------------------------------------------------------

def test_get_plan_deterministic_skeleton_without_any_sample(tmp_path, monkeypatch):
    """No key + no cached sample + no seed file: valid empty skeleton,
    planner.py fills the figures; the link is still present."""
    monkeypatch.delenv("GRADBUDDY_API_KEY", raising=False)
    monkeypatch.setattr(gradbuddy, "SAMPLE_PLAN_FILE", tmp_path / "missing_sample.json")
    db_path = tmp_path / "gradpath_t06_bare.db"
    db.init_db(db_path)
    fake = CountingPost()
    monkeypatch.setattr(gradbuddy.requests, "post", fake)

    result = gradbuddy.get_plan(
        {"id": 1, "name": "Generic State University",
         "sticker_price": 20000, "avg_net_price": 12000},
        {"cip_code": "CIP9999", "name": "General Studies", "category": "STEM"},
        {"interests": [], "budget_per_year": 15000},
        db_path=db_path,
    )

    assert fake.calls == []  # no key -> no HTTP
    assert result["source"] == "deterministic"
    plan = result["plan"]
    # empty-but-valid: every §4.5 plan key present for services/planner.py
    assert set(plan) >= {"student", "line_items", "four_year_total_cost",
                         "projected_earnings_6yr", "debt_load", "payback_ratio"}
    assert plan["line_items"] == []
    assert plan["four_year_total_cost"] is None
    assert plan["projected_earnings_6yr"] is None
    assert plan["debt_load"] is None
    assert plan["payback_ratio"] is None
    assert plan["student"]["college_name"] == "Generic State University"
    assert plan["student"]["cip_code"] == "CIP9999"
    assert plan["student"]["budget_per_year"] == 15000
    # co-branded link present even with no sample anywhere
    assert result["co_branded_link"] == gradbuddy.FALLBACK_CO_BRANDED_LINK