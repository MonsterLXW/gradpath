"""End-to-end demo-arc suite for GradPath — task t17 (plan/tasks.json).

Proves the whole machine works as one: the FULL demo arc (idea.md §2 journey A
+ §7) through the REAL routers/services/db wiring via fastapi TestClient.
Only the HTTP edges are stubbed (llm.chat, GradBuddy requests.post); everything
below the route layer is the committed app. The journey runs once, in order,
and every response is stored in the arc dict for the per-step tests:

  step 1   seed + /health                  (idea.md claim (a): seed data)
  step 2   POST /api/intake — chat (LLM mocked) AND form (zero AI), settled §4.2 shape
  step 3   GET /api/majors — CIP4108 first with Scorecard data bars + budget_fit
           (claim (a): cached extract verified against the known college UF)
  step 4   POST /api/plan — exact fixture figures + co-branded link + narrative
           + provenance, on BOTH GradBuddy paths (claim (b)): cached (no key)
           and live-mocked (key + stubbed requests.post)
  step 5   GET /api/share/{slug} round-trip (Journey B read-only payload)
  step 6   saved-plans CRUD lifecycle (save two -> list join -> relabel ->
           delete one -> 204)
  step 7   GET /api/compare?ids=<two> — computed deltas, positive magnitudes,
           summary citing the numbers (claim (d): deterministic math)
  step 8   POST /api/explain — sentences citing numbers (compare + plan ctx)
  step 9   LLM-DOWN full loop (claim (c)): the REAL llm.chat unstubbed against
           a dead VLLM_BASE_URL — intake/plan/compare/explain/share all 200 via
           fallbacks with provenance flags (llm_used false / fallback true /
           narrative_fallback true)
  step 10  error envelopes — 404 share_not_found, 422 invalid_intake,
           404 college_not_found

Hermetic: throwaway temp DBs, zero live network (the only "network" in the
LLM-down journey is the deliberately-dead loopback endpoint; backoff sleeps
are skipped so the real retry path stays fast). Runs under
`python -I -m pytest tests/ -q` from app/backend (sys.path convention per
t01/t03/t04).
"""

import json
import re
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import gradbuddy  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402
import seed  # noqa: E402
from main import app  # noqa: E402

# Captured at import time — BEFORE any fixture patches them — so the LLM-down
# journey can install the real client + probe (unstubbed) itself.
REAL_LLM_CHAT = llm.chat
REAL_LLM_REACHABLE = llm.reachable

# --- Demo-arc fixture identities (seed_data/colleges.json) ------------------

UF_ID = 446653
UF_NAME = "University of Florida"
CCD_ID = 102650
CCD_NAME = "Community College of Denver"
ASU_ID = 102928  # throwaway third save in the CRUD-lifecycle step

DEMO_SENTENCE = "I like marine biology, budget $20k/year"  # idea.md §7

# --- Demo-arc fixture figures (seed_data + architecture.md §4.5 math) --------
# UF + Marine Biology @ $10,000/year budget — the exact t17 fixture:
#   gross 114704 / grant -61544 / net 53160 / debt 13160 / payback 0.9
UF_GROSS_4YR = 114704        # 28676 * 4
UF_GRANT_4YR = 61544         # (28676 - 13290) * 4
UF_NET_4YR = 53160           # 13290 * 4
UF_DEBT_LOAD = 13160         # 53160 - 10000 * 4
UF_EARNINGS_6YR = 58900      # tier-1 CIP4108 outcome (4-year Public x1.00)
UF_PAYBACK = 0.9             # round(53160 / 58900, 2)
# Community College of Denver + Marine Biology @ $10,000/year (the compare
# pair's cheap option — 2-year Public x0.86 earnings factor in seed.py):
CCD_NET_4YR = 10960          # 2740 * 4
CCD_EARNINGS_6YR = 50700     # round(58900 * 0.86, -2)
CCD_DEBT_LOAD = 0            # 10960 <= 10000 * 4
CCD_PAYBACK = 0.22           # round(10960 / 50700, 2)

# --- Hermetic LLM stub payloads (schema-valid per prompts.py §5.1-§5.3) -----

VALID_INTAKE_JSON = (
    '{"interests": ["marine biology"], "budget_per_year": 20000, '
    '"preferences": ["low cost", "near coast"]}'
)
VALID_NARRATIVE_JSON = (
    '{"headline": "UF: marine biology, financed", '
    '"why": "Four years cost about $53,160 after aid at a Florida public '
    'university.", "risks": ["Confirm aid with the financial-aid office"]}'
)
VALID_EXPLAIN_JSON = (
    '{"sentences": ["State University saves $42,200 over four years.", '
    '"Community College projects $10,960 total cost.", '
    '"Debt spread is $13,160 across the options."]}'
)

# The deliberately-dead vLLM endpoint for the LLM-down journey: port 9
# (discard) has nothing listening, so the REAL llm.chat retry loop exercises
# its failure path without any live network.
DEAD_VLLM_URL = "http://127.0.0.1:9/v1"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def journey(tmp_path_factory):
    """Run the FULL happy-path demo arc once as a single user journey.

    Steps 1-8 + 10 of the module docstring, in order, through the real app;
    every response is stored in the arc dict for the per-step tests to assert
    against (one journey, per-claim granularity). Patched edges: throwaway
    temp DB, GradBuddy/Scorecard keys cleared (cached/seeded tiers, zero
    HTTP), /health probe stubbed, llm.chat scripted per the §5.1-§5.3 system
    prompts. Teardown undoes every patch.
    """
    mp = pytest.MonkeyPatch()
    db_path = tmp_path_factory.mktemp("gradpath-e2e") / "gradpath-e2e.db"
    mp.setattr(db, "DEFAULT_DB_PATH", db_path)
    mp.delenv("GRADBUDDY_API_KEY", raising=False)
    mp.delenv("SCORECARD_API_KEY", raising=False)
    mp.delenv("VLLM_API_KEY", raising=False)
    mp.setattr(llm, "reachable", lambda timeout=3: True)

    llm_calls = []

    def scripted_chat(messages, temperature=0.3, max_tokens=1200,
                      json_mode=False, timeout=60, retries=2):
        """Hermetic LLM: dispatches on the §5 system prompt, records calls."""
        llm_calls.append({
            "messages": messages,
            "json_mode": json_mode,
            "timeout": timeout,
        })
        system = messages[0]["content"] if messages else ""
        if "intake parser" in system:
            return VALID_INTAKE_JSON
        if "plan narrator" in system:
            return VALID_NARRATIVE_JSON
        if "tradeoff explainer" in system:
            return VALID_EXPLAIN_JSON
        raise AssertionError(f"unexpected LLM system prompt: {system[:80]!r}")

    mp.setattr(llm, "chat", scripted_chat)
    main.reset_probe_cache()
    seed.seed()

    with TestClient(app) as client:
        arc = {"db_path": db_path, "llm_calls": llm_calls}

        # -- step 1: the seeded app is up ---------------------------------
        arc["health"] = client.get("/health")

        # -- step 2: intake, both paths (chat LLM-mocked / form zero-AI) ----
        arc["intake_chat"] = client.post(
            "/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
        calls_before_form = len(llm_calls)
        arc["intake_form"] = client.post("/api/intake", json={
            "mode": "form",
            "interests": ["marine biology"],
            "budget_per_year": 10000,
            "preferences": ["low cost"],
        })
        arc["form_calls_added"] = len(llm_calls) - calls_before_form

        # -- step 3: majors exploration with Scorecard data bars -----------
        arc["majors"] = client.get(
            "/api/majors?interest=marine+biology&budget_per_year=10000")
        arc["majors_full"] = client.get(
            "/api/majors?interest=marine+biology&budget_per_year=10000&limit=50")

        # -- step 4: financed plan, cached GradBuddy path (no key) ---------
        arc["plan"] = client.post("/api/plan", json={
            "college_id": UF_ID, "cip_code": "CIP4108",
            "budget_per_year": 10000})

        # -- step 4b: the SAME plan on the live GradBuddy path (claim (b)) --
        # The mocked live response carries deliberately different totals so
        # the test proves the deterministic planner math stays the source of
        # truth (architecture.md §4.5) while the live tier contributes the
        # line items + co-branded link.
        live_plan = {
            "plan": {
                "student": {"college_name": UF_NAME},
                "line_items": [
                    {"label": "Tuition & fees (4 yr)", "amount": 114704,
                     "kind": "cost"},
                    {"label": "Average grant aid (4 yr)", "amount": -61544,
                     "kind": "grant"},
                    {"label": "Loans needed vs budget", "amount": 13160,
                     "kind": "loan"},
                ],
                "four_year_total_cost": 99999,
                "projected_earnings_6yr": 77777,
                "debt_load": 88888,
                "payback_ratio": 1.28,
            },
            "co_branded_link": "https://www.gradbuddy.io/gradpath/e2e-live",
        }
        live_posts = []

        def fake_live_post(url, **kwargs):
            live_posts.append(url)
            return SimpleNamespace(status_code=200, json=lambda: live_plan)

        orig_post = gradbuddy.requests.post
        mp.setenv("GRADBUDDY_API_KEY", "e2e-live-test-key")
        mp.setattr(gradbuddy.requests, "post", fake_live_post)
        try:
            arc["plan_live"] = client.post("/api/plan", json={
                "college_id": UF_ID, "cip_code": "CIP4108",
                "budget_per_year": 10000})
        finally:
            mp.setattr(gradbuddy.requests, "post", orig_post)
            mp.delenv("GRADBUDDY_API_KEY", raising=False)
        arc["live_posts"] = live_posts

        # -- step 5: share round-trip (Journey B read-only payload) ---------
        arc["share_slug"] = arc["plan"].json()["plan"]["share_slug"]
        arc["share"] = client.get(f"/api/share/{arc['share_slug']}")

        # -- step 6: saved-plans CRUD lifecycle ------------------------------
        uf_plan_id = arc["plan"].json()["plan"]["plan_id"]
        arc["plan_cc"] = client.post("/api/plan", json={
            "college_id": CCD_ID, "cip_code": "CIP4108",
            "budget_per_year": 10000})
        cc_plan_id = arc["plan_cc"].json()["plan"]["plan_id"]
        arc["saved_uf"] = client.post("/api/saved-plans", json={
            "plan_id": uf_plan_id, "label": "State University"})
        arc["saved_cc"] = client.post("/api/saved-plans", json={
            "plan_id": cc_plan_id, "label": "Community College + transfer"})
        arc["saved_list_1"] = client.get("/api/saved-plans")
        cc_saved_id = arc["saved_cc"].json()["saved_id"]
        arc["saved_update"] = client.put(
            f"/api/saved-plans/{cc_saved_id}",
            json={"label": "Community College + transfer (2-yr)"})
        arc["saved_list_2"] = client.get("/api/saved-plans")
        # delete-one is exercised on a throwaway third save so the two demo
        # plans survive for step 7's compare.
        arc["plan_third"] = client.post("/api/plan", json={
            "college_id": ASU_ID, "cip_code": "CIP4108",
            "budget_per_year": 10000})
        third_saved = client.post("/api/saved-plans", json={
            "plan_id": arc["plan_third"].json()["plan"]["plan_id"],
            "label": "Backup option"})
        arc["saved_delete"] = client.delete(
            f"/api/saved-plans/{third_saved.json()['saved_id']}")
        arc["saved_list_3"] = client.get("/api/saved-plans")

        # -- step 7: compare (claim (d): deterministic delta math) -----------
        compare_ids = (
            f"{arc['saved_uf'].json()['saved_id']},{cc_saved_id}"
        )
        arc["compare"] = client.get(f"/api/compare?ids={compare_ids}")
        arc["compare_explain"] = client.get(
            f"/api/compare?ids={compare_ids}&explain=true")

        # -- step 8: explain, both contexts -----------------------------------
        arc["explain_compare"] = client.post("/api/explain", json={
            "context": "compare", "payload": arc["compare"].json()})
        arc["explain_plan"] = client.post("/api/explain", json={
            "context": "plan", "payload": arc["plan"].json()})

        # -- step 10: error envelopes ------------------------------------------
        arc["err_share"] = client.get("/api/share/zzzz9999")
        arc["err_intake"] = client.post(
            "/api/intake", json={"mode": "chat", "text": "x" * 501})
        arc["err_college"] = client.post(
            "/api/plan", json={"college_id": 999999})

        yield arc

    mp.undo()


@pytest.fixture
def llm_down_arc(monkeypatch, tmp_path):
    """The SAME demo arc with the REAL llm.chat unstubbed against a dead
    VLLM_BASE_URL (claim (c)).

    Fresh throwaway DB; zero HTTP except the deliberately-dead loopback
    endpoint; backoff sleeps skipped (``time.sleep`` no-op) so the real
    retry/fallback path stays fast. GradBuddy/Scorecard keys cleared ->
    cached/seeded tiers (zero live calls to those too).
    """
    monkeypatch.setattr(
        db, "DEFAULT_DB_PATH", tmp_path / "gradpath-e2e-llmdown.db")
    monkeypatch.delenv("GRADBUDDY_API_KEY", raising=False)
    monkeypatch.delenv("SCORECARD_API_KEY", raising=False)
    monkeypatch.delenv("VLLM_API_KEY", raising=False)
    monkeypatch.setattr(llm, "URL", DEAD_VLLM_URL)
    monkeypatch.setattr(llm, "chat", REAL_LLM_CHAT)  # real client, unstubbed
    monkeypatch.setattr(
        llm, "reachable", REAL_LLM_REACHABLE)  # real /health probe too
    monkeypatch.setattr(
        "time.sleep", lambda *_a, **_k: None)  # skip backoff pauses only
    main.reset_probe_cache()
    seed.seed()
    with TestClient(app) as client:
        arc = {}
        arc["health"] = client.get("/health")
        arc["intake"] = client.post(
            "/api/intake", json={"mode": "chat", "text": DEMO_SENTENCE})
        arc["majors"] = client.get(
            "/api/majors?interest=marine+biology&budget_per_year=10000")
        arc["plan"] = client.post("/api/plan", json={
            "college_id": UF_ID, "cip_code": "CIP4108",
            "budget_per_year": 10000})
        uf_plan_id = arc["plan"].json()["plan"]["plan_id"]
        arc["saved_uf"] = client.post("/api/saved-plans", json={
            "plan_id": uf_plan_id, "label": "State University"})
        arc["plan_cc"] = client.post("/api/plan", json={
            "college_id": CCD_ID, "cip_code": "CIP4108",
            "budget_per_year": 10000})
        cc_plan_id = arc["plan_cc"].json()["plan"]["plan_id"]
        arc["saved_cc"] = client.post("/api/saved-plans", json={
            "plan_id": cc_plan_id, "label": "Community College + transfer"})
        compare_ids = (
            f"{arc['saved_uf'].json()['saved_id']},"
            f"{arc['saved_cc'].json()['saved_id']}"
        )
        arc["compare"] = client.get(
            f"/api/compare?ids={compare_ids}&explain=true")
        arc["explain"] = client.post("/api/explain", json={
            "context": "compare", "payload": arc["compare"].json()})
        arc["share"] = client.get(
            f"/api/share/{arc['plan'].json()['plan']['share_slug']}")
        yield arc


# ---------------------------------------------------------------------------
# step 1 — seed + health (idea.md claim (a): seed-data verification)
# ---------------------------------------------------------------------------

def test_01_journey_seed_and_health(journey):
    # The seeded app is up: /health 200 with the §4.1 shape.
    r = journey["health"]
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body["llm_model"], str) and body["llm_model"]
    assert body["llm_reachable"] is True  # probe stubbed for the journey

    # Claim (a): the known college UF has non-null cached cost/graduation/
    # earnings fields, and the marine-biology major + outcome rows exist —
    # read straight from the journey's temp DB.
    with db.connection(journey["db_path"]) as conn:
        uf = db.get_college(conn, UF_ID)
        assert uf is not None and uf["name"] == UF_NAME
        for field in ("sticker_price", "avg_net_price", "grad_rate_pct",
                      "median_debt"):
            assert uf[field] is not None, f"UF.{field} must be seeded non-null"
        assert uf["sticker_price"] == 28676
        assert uf["avg_net_price"] == 13290
        marine = db.get_major(conn, "CIP4108")
        assert marine is not None
        assert marine["name"] == "Marine Biology and Marine Science"
        assert marine["category"] == "STEM"
        outcome = db.get_major_outcome(conn, UF_ID, "CIP4108")
        assert outcome is not None
        assert outcome["median_earnings"] == UF_EARNINGS_6YR
        # The cached GradBuddy sample plan lives in the extract cache.
        assert db.get_extract(conn, "gradbuddy:sample_plan") is not None


# ---------------------------------------------------------------------------
# step 2 — intake, both paths (§4.2 settled shape)
# ---------------------------------------------------------------------------

def test_02_journey_intake_both_paths(journey):
    # Chat path (LLM mocked): 200, settled §4.2 shape, llm_used True.
    r = journey["intake_chat"]
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "chat"
    assert body["interests"] == ["marine biology"]
    assert body["budget_per_year"] == 20000  # faithful parse of "$20k/year"
    assert body["preferences"] == ["low cost", "near coast"]
    assert body["llm_used"] is True
    assert body["fallback"] is False

    # Form path (zero AI): 200, echoed verbatim, both flags False.
    r = journey["intake_form"]
    assert r.status_code == 200
    assert r.json() == {
        "mode": "form",
        "interests": ["marine biology"],
        "budget_per_year": 10000,
        "preferences": ["low cost"],
        "llm_used": False,
        "fallback": False,
    }
    # Zero AI calls on the form path (§4.2 / idea.md §4).
    assert journey["form_calls_added"] == 0

    # Every scripted LLM call in the journey honored the json_mode contract
    # (§5 structured-output pipelines).
    assert journey["llm_calls"]
    assert all(call["json_mode"] is True for call in journey["llm_calls"])


# ---------------------------------------------------------------------------
# step 3 — majors with Scorecard data bars (claim (a))
# ---------------------------------------------------------------------------

def test_03_journey_majors_data_bars(journey):
    r = journey["majors"]
    assert r.status_code == 200
    body = r.json()
    # CIP4108 ranks FIRST for the demo interest token (name-substring match
    # beats the category-only hits of the other STEM majors).
    assert body["majors"][0]["cip_code"] == "CIP4108"
    assert body["majors"][0]["name"] == "Marine Biology and Marine Science"
    assert body["majors"][0]["category"] == "STEM"
    # No-key zero-HTTP tier: the honest provenance stamp.
    assert body["provenance"] in ("seeded", "cached")
    # Every college row carries the real Scorecard data-bar figures plus a
    # budget_fit boolean consistent with the annotation rule
    # (avg_net_price <= budget_per_year; annotation, never filtering).
    rows = body["majors"][0]["colleges"]
    assert rows
    for row in rows:
        for field in ("sticker_price", "avg_net_price", "grad_rate_pct",
                      "median_earnings"):
            assert row[field] is not None, f"{row['name']}.{field} data bar"
        assert row["budget_fit"] == (row["avg_net_price"] <= 10000)
    # Budget-fit colleges rank first (t10 ordering): the top row fits $10k.
    assert rows[0]["budget_fit"] is True

    # Claim (a) against the KNOWN college: the full-limit call surfaces UF
    # with its exact fixture figures and budget_fit False at $10k
    # (13290 > 10000) — the annotation works in both directions.
    full = journey["majors_full"].json()
    uf_rows = [c for m in full["majors"] if m["cip_code"] == "CIP4108"
               for c in m["colleges"] if c["name"] == UF_NAME]
    assert len(uf_rows) == 1
    uf = uf_rows[0]
    assert uf["sticker_price"] == 28676
    assert uf["avg_net_price"] == 13290
    assert uf["grad_rate_pct"] == 91.0
    assert uf["median_earnings"] == UF_EARNINGS_6YR
    assert uf["budget_fit"] is False  # 13290 > 10000 budget
    # CCD surfaces with budget_fit True at $10k (2740 <= 10000).
    ccd_rows = [c for m in full["majors"] if m["cip_code"] == "CIP4108"
                for c in m["colleges"] if c["name"] == CCD_NAME]
    assert ccd_rows and ccd_rows[0]["budget_fit"] is True
    # The cache-first path warmed the extracts cache (claim (a): cached
    # extract served/verified against the known college).
    with db.connection(journey["db_path"]) as conn:
        assert db.get_extract(conn, "cip2ay:list") is not None


# ---------------------------------------------------------------------------
# step 4 — financed plan, exact fixture figures, BOTH GradBuddy paths
# ---------------------------------------------------------------------------

def test_04_journey_plan_exact_figures(journey):
    r = journey["plan"]
    assert r.status_code == 200
    body = r.json()
    plan = body["plan"]
    # Exact demo-arc fixture figures through the FULL route chain
    # (resolve -> gradbuddy cached -> planner -> narrative -> persist).
    assert plan["college_id"] == UF_ID
    assert plan["college_name"] == UF_NAME
    assert plan["cip_code"] == "CIP4108"
    assert plan["major_name"] == "Marine Biology and Marine Science"
    assert plan["budget_per_year"] == 10000
    assert plan["gross_4yr"] == UF_GROSS_4YR        # 114704
    assert plan["grant_4yr"] == UF_GRANT_4YR        # 61544
    assert plan["net_4yr"] == UF_NET_4YR            # 53160
    assert plan["four_year_total_cost"] == UF_NET_4YR
    assert plan["debt_load"] == UF_DEBT_LOAD        # 13160
    assert plan["projected_earnings_6yr"] == UF_EARNINGS_6YR  # 58900
    assert plan["payback_ratio"] == UF_PAYBACK      # 0.9
    assert plan["provenance"]["earnings_source"] == "major_outcomes"
    # Line items: 3 entries, grant negative, sums consistent (§4.5).
    items = plan["line_items"]
    assert len(items) == 3
    assert [item["kind"] for item in items] == ["cost", "grant", "loan"]
    assert items[0]["amount"] == UF_GROSS_4YR
    assert items[1]["amount"] == -UF_GRANT_4YR
    assert items[2]["amount"] == UF_DEBT_LOAD
    assert (items[0]["amount"] + items[1]["amount"]
            == plan["four_year_total_cost"])
    # Claim (b), cached path (no GradBuddy key): link never broken +
    # narrative + honest provenance flags.
    assert plan["source"] == "gradbuddy_cached"
    assert body["gradbuddy_link"] == plan["co_branded_link"]
    assert body["gradbuddy_link"].startswith("http")
    assert plan["narrative"] == json.loads(VALID_NARRATIVE_JSON)
    assert plan["llm_used"] is True  # scripted LLM narrative
    assert plan["provenance"]["narrative_fallback"] is False
    uuid.UUID(plan["plan_id"])
    assert re.fullmatch(r"[A-Za-z0-9_-]{8}", plan["share_slug"])

    # Claim (b), BOTH paths: the live-mocked GradBuddy variant keeps the
    # deterministic totals as the source of truth and swaps in the live
    # link + line items (the mocked live totals 99999/88888/77777 must NOT
    # leak into the response).
    live = journey["plan_live"]
    assert live.status_code == 200
    live_body = live.json()
    live_plan = live_body["plan"]
    assert live_plan["source"] == "gradbuddy_live"
    assert live_plan["four_year_total_cost"] == UF_NET_4YR   # not 99999
    assert live_plan["debt_load"] == UF_DEBT_LOAD            # not 88888
    assert live_plan["projected_earnings_6yr"] == UF_EARNINGS_6YR  # tier-1
    assert live_plan["payback_ratio"] == UF_PAYBACK
    assert live_body["gradbuddy_link"] == \
        "https://www.gradbuddy.io/gradpath/e2e-live"
    assert live_plan["co_branded_link"] == live_body["gradbuddy_link"]
    assert [item["kind"] for item in live_plan["line_items"]] == \
        ["cost", "grant", "loan"]
    assert journey["live_posts"]  # the live POST actually ran


# ---------------------------------------------------------------------------
# step 5 — share round-trip (Journey B)
# ---------------------------------------------------------------------------

def test_05_journey_share_roundtrip(journey):
    r = journey["share"]
    assert r.status_code == 200
    body = r.json()
    plan = body["plan"]
    created = journey["plan"].json()["plan"]
    assert plan["plan_id"] == created["plan_id"]
    assert plan["share_slug"] == journey["share_slug"]
    # Figures + narrative persisted byte-for-byte through the share view.
    assert plan["four_year_total_cost"] == UF_NET_4YR
    assert plan["projected_earnings_6yr"] == UF_EARNINGS_6YR
    assert plan["debt_load"] == UF_DEBT_LOAD
    assert plan["payback_ratio"] == UF_PAYBACK
    assert plan["line_items"][1]["amount"] == -UF_GRANT_4YR
    assert body["college_name"] == UF_NAME
    assert body["major_name"] == "Marine Biology and Marine Science"
    assert body["gradbuddy_link"] == created["co_branded_link"]
    assert body["gradbuddy_link"].startswith("http")
    # Honesty stamps ride the read-only Journey-B payload (§5.4).
    assert plan["provenance"]["narrative_fallback"] is False
    assert plan["narrative"]["headline"]


# ---------------------------------------------------------------------------
# step 6 — saved-plans CRUD lifecycle
# ---------------------------------------------------------------------------

def test_06_journey_saved_plans_crud_lifecycle(journey):
    # SAVE two plans from different colleges (State University vs
    # Community College + transfer — the demo-arc compare pair).
    for key in ("saved_uf", "saved_cc"):
        r = journey[key]
        assert r.status_code == 201
        assert uuid.UUID(r.json()["saved_id"])
        assert r.json()["saved_at"]
    assert journey["saved_uf"].json()["label"] == "State University"
    assert journey["saved_cc"].json()["label"] == "Community College + transfer"

    # LIST: join-resolved names + plan figures (§4.8).
    r = journey["saved_list_1"]
    assert r.status_code == 200
    items = r.json()["saved_plans"]
    assert len(items) == 2
    by_label = {item["label"]: item for item in items}
    uf_item = by_label["State University"]
    cc_item = by_label["Community College + transfer"]
    assert uf_item["plan"]["college_name"] == UF_NAME
    assert uf_item["plan"]["major_name"] == "Marine Biology and Marine Science"
    assert uf_item["plan"]["four_year_total_cost"] == UF_NET_4YR
    assert uf_item["plan"]["debt_load"] == UF_DEBT_LOAD
    assert cc_item["plan"]["college_name"] == CCD_NAME
    assert cc_item["plan"]["four_year_total_cost"] == CCD_NET_4YR
    assert cc_item["plan"]["debt_load"] == CCD_DEBT_LOAD
    assert uf_item["plan"]["share_slug"] and cc_item["plan"]["share_slug"]

    # UPDATE: relabel -> 200, reflected in the list.
    r = journey["saved_update"]
    assert r.status_code == 200
    assert r.json()["label"] == "Community College + transfer (2-yr)"
    labels = [item["label"]
              for item in journey["saved_list_2"].json()["saved_plans"]]
    assert "Community College + transfer (2-yr)" in labels

    # DELETE: one -> 204, no body (exercised on a throwaway third save so
    # the demo pair survives for step 7's compare).
    r = journey["saved_delete"]
    assert r.status_code == 204
    assert r.content == b""
    remaining = journey["saved_list_3"].json()["saved_plans"]
    assert len(remaining) == 2
    assert {item["label"] for item in remaining} == {
        "State University", "Community College + transfer (2-yr)"}


# ---------------------------------------------------------------------------
# step 7 — compare deltas (claim (d): deterministic math, no hallucination)
# ---------------------------------------------------------------------------

def test_07_journey_compare_deltas(journey):
    r = journey["compare"]
    assert r.status_code == 200
    body = r.json()
    plans = body["plans"]
    assert len(plans) == 2
    uf_cmp, cc_cmp = plans  # input id order is preserved (deterministic)
    uf_saved = journey["saved_uf"].json()["saved_id"]
    cc_saved = journey["saved_cc"].json()["saved_id"]

    # Per-plan figures == the deterministic planner math (§4.5), no drift.
    assert uf_cmp["saved_id"] == uf_saved
    assert uf_cmp["label"] == "State University"
    assert uf_cmp["college_name"] == UF_NAME
    assert uf_cmp["major_name"] == "Marine Biology and Marine Science"
    assert uf_cmp["four_year_total_cost"] == UF_NET_4YR
    assert uf_cmp["projected_earnings_6yr"] == UF_EARNINGS_6YR
    assert uf_cmp["debt_load"] == UF_DEBT_LOAD
    assert uf_cmp["payback_ratio"] == UF_PAYBACK
    assert cc_cmp["saved_id"] == cc_saved
    assert cc_cmp["four_year_total_cost"] == CCD_NET_4YR
    assert cc_cmp["projected_earnings_6yr"] == CCD_EARNINGS_6YR
    assert cc_cmp["debt_load"] == CCD_DEBT_LOAD
    assert cc_cmp["payback_ratio"] == CCD_PAYBACK

    # Claim (d): deltas are COMPUTED — exact arithmetic on the per-plan
    # figures, positive magnitudes, winner ids consistent.
    deltas = body["deltas"]
    assert deltas["best_cost_saved_id"] == cc_saved        # 10960 < 53160
    assert deltas["best_cost_amount"] == UF_NET_4YR - CCD_NET_4YR   # 42200
    assert deltas["best_earnings_saved_id"] == uf_saved    # 58900 > 50700
    assert deltas["best_earnings_amount"] == \
        UF_EARNINGS_6YR - CCD_EARNINGS_6YR                 # 8200
    assert deltas["debt_spread"] == UF_DEBT_LOAD - CCD_DEBT_LOAD    # 13160
    # Magnitudes are positive gaps (sign convention, services/compare.py).
    assert deltas["best_cost_amount"] > 0
    assert deltas["best_earnings_amount"] > 0
    assert deltas["debt_spread"] >= 0
    # The deltas equal arithmetic on the API's OWN per-plan figures — the
    # no-hallucination contract (claim (d)).
    cost_a = uf_cmp["four_year_total_cost"]
    cost_b = cc_cmp["four_year_total_cost"]
    earn_a = uf_cmp["projected_earnings_6yr"]
    earn_b = cc_cmp["projected_earnings_6yr"]
    debt_a = uf_cmp["debt_load"]
    debt_b = cc_cmp["debt_load"]
    assert deltas["best_cost_amount"] == abs(cost_a - cost_b)
    assert deltas["best_earnings_amount"] == abs(earn_a - earn_b)
    assert deltas["debt_spread"] == abs(debt_a - debt_b)
    assert deltas["best_cost_saved_id"] == (
        uf_cmp["saved_id"] if cost_a < cost_b else cc_cmp["saved_id"])
    assert deltas["best_earnings_saved_id"] == (
        uf_cmp["saved_id"] if earn_a > earn_b else cc_cmp["saved_id"])

    # Summary: template sentence citing the computed numbers (t11 spec).
    summary = body["summary"]
    assert "2 plans compared" in summary
    for figure in ("$10,960", "$58,900", "$13,160"):
        assert figure in summary

    # The opt-in explain flag appends the §4.12 block (stubbed LLM up).
    explained = journey["compare_explain"]
    assert explained.status_code == 200
    explain_block = explained.json()["explain"]
    assert explain_block["llm_used"] is True
    assert explain_block["fallback"] is False
    assert explain_block["sentences"]


# ---------------------------------------------------------------------------
# step 8 — explain sentences citing numbers (§4.12 / §5.3)
# ---------------------------------------------------------------------------

def test_08_journey_explain_sentences(journey):
    # Compare context: 1-4 sentences, each <= 200 chars, each citing a number.
    r = journey["explain_compare"]
    assert r.status_code == 200
    body = r.json()
    assert body["llm_used"] is True
    assert body["fallback"] is False
    sentences = body["sentences"]
    assert 1 <= len(sentences) <= 4
    for sentence in sentences:
        assert len(sentence) <= 200
        assert any(ch.isdigit() for ch in sentence), sentence

    # Plan context: same contract on the §4.5 payload.
    r = journey["explain_plan"]
    assert r.status_code == 200
    body = r.json()
    assert body["llm_used"] is True
    assert body["sentences"]
    for sentence in body["sentences"]:
        assert any(ch.isdigit() for ch in sentence), sentence


# ---------------------------------------------------------------------------
# step 9 — LLM-DOWN full loop (claim (c))
# ---------------------------------------------------------------------------

def test_09_journey_llm_down_full_loop(llm_down_arc):
    # Claim (c): with the REAL llm.chat failing against a dead endpoint,
    # the FULL loop still completes — every step 200, provenance flags honest.
    arc = llm_down_arc

    # The health probe degrades honestly too (never a 5xx, §5.4).
    r = arc["health"]
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["llm_reachable"] is False  # real probe, dead endpoint

    # Intake chat -> deterministic fallback (keyword map + $20k regex).
    r = arc["intake"]
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "chat"
    assert body["llm_used"] is False
    assert body["fallback"] is True
    assert body["budget_per_year"] == 20000  # "$20k/year" regex parse
    assert any("stem" in i.lower() for i in body["interests"])

    # Majors is zero-AI anyway — still 200 with data bars.
    assert arc["majors"].status_code == 200
    assert arc["majors"].json()["majors"][0]["cip_code"] == "CIP4108"

    # Plan -> SAME deterministic figures; template narrative; honest flags.
    r = arc["plan"]
    assert r.status_code == 200
    plan = r.json()["plan"]
    assert plan["four_year_total_cost"] == UF_NET_4YR
    assert plan["debt_load"] == UF_DEBT_LOAD
    assert plan["projected_earnings_6yr"] == UF_EARNINGS_6YR
    assert plan["payback_ratio"] == UF_PAYBACK
    assert plan["llm_used"] is False
    assert plan["provenance"]["narrative_fallback"] is True
    assert UF_NAME in plan["narrative"]["headline"]
    assert "$" in plan["narrative"]["why"]
    assert plan["source"] == "gradbuddy_cached"
    assert r.json()["gradbuddy_link"].startswith("http")

    # Saved CRUD + compare (with explain) + explain all still 200.
    assert arc["saved_uf"].status_code == 201
    assert arc["saved_cc"].status_code == 201
    r = arc["compare"]
    assert r.status_code == 200
    body = r.json()
    assert body["deltas"]["best_cost_amount"] == UF_NET_4YR - CCD_NET_4YR
    explain_block = body["explain"]
    assert explain_block["llm_used"] is False
    assert explain_block["fallback"] is True
    assert explain_block["sentences"]
    assert all(any(ch.isdigit() for ch in s) for s in explain_block["sentences"])
    r = arc["explain"]
    assert r.status_code == 200
    assert r.json()["llm_used"] is False
    assert r.json()["fallback"] is True
    assert any("$" in s for s in r.json()["sentences"])

    # Share round-trip still works with the template narrative persisted.
    r = arc["share"]
    assert r.status_code == 200
    share_plan = r.json()["plan"]
    assert share_plan["four_year_total_cost"] == UF_NET_4YR
    assert share_plan["provenance"]["narrative_fallback"] is True


# ---------------------------------------------------------------------------
# step 10 — error envelopes (§4 uniform shape)
# ---------------------------------------------------------------------------

def test_10_journey_error_envelopes(journey):
    # 404 share_not_found — unknown slug, uniform envelope.
    r = journey["err_share"]
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "share_not_found"

    # 422 invalid_intake — oversized chat text (> 500 chars).
    r = journey["err_intake"]
    assert r.status_code == 422
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "invalid_intake"

    # 404 college_not_found — unknown college id on plan generation.
    r = journey["err_college"]
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "college_not_found"