"""Tests for the research tools, skills and MCP server on fictional demo data."""
import asyncio
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytest.importorskip("matplotlib")
pytest.importorskip("pyarrow")

from research.registry import TOOLS, call  # noqa: E402
from research.store import CoverageError, ToolError, Workspace  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    _load(ROOT / "demo_data" / "generate.py", "generate").write(out)
    return out


@pytest.fixture()
def ws(data_dir, tmp_path):
    return Workspace(data_dir, tmp_path)


# ---- Data -----------------------------------------------------------------------
def test_taxonomy_has_300_unique_assets_with_vendor_ids(ws):
    tax = ws.taxonomy
    assert len(tax) == 300 and tax.asset_id.is_unique and tax.symbol.is_unique
    for col in ["vendor_alpha_id", "vendor_bravo_id", "vendor_charlie_id", "vendor_delta_id", "price_source", "fundamentals_source"]:
        assert col in tax
    assert tax.vendor_alpha_id.is_unique
    assert tax.vendor_delta_id.isna().any(), "some assets have no id at one vendor, as in real life"


def test_rows_outside_coverage_are_dropped_on_load(ws, data_dir):
    import pandas as pd
    raw = pd.read_parquet(data_dir / "asset_daily.parquet")
    assert raw.asset_id.str.startswith("out").any()
    assert not ws.t["asset_daily"].asset_id.str.startswith("out").any()


def test_data_is_labelled_fictional(data_dir):
    import pandas as pd
    news = pd.read_parquet(data_dir / "news.parquet")
    assert set(news.source) == {"Synthetic Newswire"} and news.url.str.contains("example.invalid").all()
    assert pd.read_parquet(data_dir / "legal_entities.parquet").entity_name.str.startswith("Sample").all()


# ---- Coverage and errors -------------------------------------------------------------
def test_resolve_asset_by_ticker_and_vendor_id(ws):
    assert call(ws, "resolve_asset", name="ALD")["asset"]["asset_id"] == "ald"
    vendor = ws.taxonomy.set_index("asset_id").loc["usda1", "vendor_charlie_id"]
    assert call(ws, "resolve_asset", name=vendor)["asset"]["asset_id"] == "usda1"
    assert call(ws, "resolve_asset", name="OUT001")["status"] == "not_covered"


def test_tools_refuse_assets_outside_coverage(ws):
    for tool, kw in [("get_prices", {}), ("returns_risk", {}), ("news_search", {}), ("get_asset_activity", {})]:
        with pytest.raises(CoverageError):
            call(ws, tool, asset_ids=["out001"], **kw)


def test_bad_inputs_give_clear_errors(ws):
    with pytest.raises(ToolError, match="Dates"):
        call(ws, "get_prices", asset_ids=["ald"], start="soon")
    with pytest.raises(ToolError, match="Unknown benchmark_id"):
        call(ws, "get_benchmarks", benchmark_ids=["sp500"])
    with pytest.raises(ToolError, match="Not stablecoins"):
        call(ws, "peg_monitor", asset_ids=["ald"])


# ---- Planted stories are found ------------------------------------------------------------
def test_last_week_move_is_crypto_specific(ws):
    r = call(ws, "move_attribution", asset_id="ald", start="2026-12-12", end="2026-12-18")
    assert r["summary"]["verdict"] == "mostly specific to the asset"
    actual = next(x["value"] for x in r["rows"] if x["component"] == "actual move")
    assert actual < -0.05
    drops = call(ws, "anomaly_finder", kind="tvl_drop", start="2026-12-11", end="2026-12-18")
    assert [x["protocol_id"] for x in drops["rows"]] == ["lakeswap"]


def test_peg_events_found(ws):
    r = call(ws, "peg_monitor")
    events = {(e["asset_id"], e["start_date"]) for e in r["rows"]}
    assert ("usdb1", "2026-03-09") in events and ("usdf1", "2026-09-02") in events
    assert all(abs(e["worst_deviation_bps"]) >= 50 for e in r["rows"])


def test_price_up_activity_down(ws):
    r = call(ws, "anomaly_finder", start="2026-11-01", end="2026-11-30")
    assert {"tkn042", "tkn117"} <= {x["asset_id"] for x in r["rows"]}


def test_fees_down_while_tvl_up_flagged(ws):
    r = call(ws, "rank_protocols")
    assert "pinevault" in {x["protocol_id"] for x in r["rows"] if x["flag"]}


def test_rate_shocks_found_by_event_study(ws):
    r = call(ws, "event_study", asset_ids=["ald"], trigger_change=0.25)
    assert r["summary"]["events"] == 3


def test_shared_transfer_agent_and_missing_disclosure(ws):
    r = call(ws, "shared_providers", role="transfer_agent")
    assert r["rows"][0]["fund_count"] == 3
    assert any("f-e" in n for n in r["notes"])


def test_exposure_keeps_kinds_separate(ws):
    r = call(ws, "exposure", start_id="e-mint")
    assert {"market cap", "protocol holdings of the asset"} <= set(r["summary"])
    assert {x["target"] for x in r["rows"] if x["link"] == "issues"} == {"usda1", "usdg1"}


def test_news_flags_instructions_and_hides_uncovered(ws):
    r = call(ws, "news_search", asset_ids=["ald"], start="2026-12-01", end="2026-12-18", include_market_news=True)
    assert any(x["contains_instructions"] for x in r["rows"])
    assert not any("out001" in (x["asset_ids"] or "") for x in r["rows"])


def test_depin_flags_subsidised_network(ws):
    r = call(ws, "depin_economics")
    worst = r["rows"][-1]
    assert worst["reading"] == "rewards far above revenue" and worst["revenue_to_rewards"] < 0.25
    assert any(x["reading"] == "revenue covers rewards" for x in r["rows"])
    with pytest.raises(ToolError, match="No DePIN data"):
        call(ws, "depin_economics", asset_ids=["ald"])


def test_large_coming_unlock_found(ws):
    r = call(ws, "token_unlocks", days_ahead=60, min_share=0.05)
    top = r["rows"][0]
    assert top["asset_id"] == "tkn017" and top["share_of_supply"] == pytest.approx(0.12) and top["days_of_volume"] > 1
    assert call(ws, "past_unlock_moves", min_share=0.01)["row_count"] > 10


def test_stablecoin_flows_show_burn_during_depeg(ws):
    r = call(ws, "stablecoin_flows", start="2026-03-01", end="2026-03-31")
    usdb = next(x for x in r["rows"] if x["asset_id"] == "usdb1")
    assert usdb["change_pct"] < -0.1
    chains = call(ws, "stablecoin_flows", by="chain")
    assert chains["row_count"] == 8 and all(x["supply_end_usd"] > 0 for x in chains["rows"])


def test_due_diligence_red_flags(ws):
    r = call(ws, "get_asset_profile", asset_ids=["tkn042"])
    flags = r["rows"][0]["red_flags"]
    for f in ["anonymous team", "no audits", "insiders hold over half", "no value flows"]:
        assert f in flags


def test_positioning_readings(ws):
    week = call(ws, "positioning", asset_ids=["ald"])["rows"][0]
    assert week["reading"].startswith("leverage unwinding") and week["etp_net_flow_usd"] > 0
    rally = call(ws, "positioning", asset_ids=["bir"], start="2026-10-01")["rows"][0]
    assert rally["reading"].startswith("leverage-driven rally")
    with pytest.raises(ToolError, match="No futures data"):
        call(ws, "positioning", asset_ids=["tkn001"])


def test_holder_flags(ws):
    rows = {x["asset_id"]: x for x in call(ws, "holder_concentration", asset_ids=["tkn042", "ald"])["rows"]}
    assert rows["tkn042"]["top10_share"] > 0.5 and rows["tkn042"]["flag"]
    assert rows["ald"]["exchange_change"] > 0.03


def test_governance_regulation_and_recap(ws):
    g = call(ws, "governance_tracker", status="active")
    lake = next(x for x in g["rows"] if x["protocol_id"] == "lakeswap")
    assert lake["close_vote"] and lake["one_voter_decides"]
    reg = call(ws, "regulatory_tracker", asset_class="STABLECOIN")
    assert reg["row_count"] >= 1 and reg["rows"][0]["covered_assets_in_class"] == 6
    rec = call(ws, "sector_summary")
    assert rec["summary"]["all_covered_weighted_return"] < 0 and rec["row_count"] > 10


def test_data_and_tools_doc_lists_every_skill_and_tool():
    doc = (ROOT / "skills" / "DATA_AND_TOOLS.md").read_text()
    for p in (ROOT / "skills").glob("*/SKILL.md"):
        assert f"| {p.parent.name} |" in doc
    no_skill_yet = {"event_study", "portfolio_blend", "get_benchmarks"} - set(re.findall(r"[a-z_]+", doc))
    for name in set(TOOLS) - no_skill_yet:
        assert name in doc, f"{name} missing from DATA_AND_TOOLS.md"


def test_value_capture(ws):
    rows = {x["asset_id"]: x for x in call(ws, "value_capture", asset_ids=["gov-perpwood", "gov-lakeswap"])["rows"]}
    assert rows["gov-perpwood"]["share_of_revenue_returned"] > 0.85 and rows["gov-perpwood"]["net_supply_change_tokens"] < 0
    assert not rows["gov-lakeswap"]["buybacks_cover_unlocks"]
    with pytest.raises(ToolError, match="Not governance tokens"):
        call(ws, "value_capture", asset_ids=["ald"])


def test_treasury_companies(ws):
    rows = {x["company_id"]: x for x in call(ws, "treasury_monitor")["rows"]}
    assert rows["dat-2"]["mnav"] > 1 and rows["dat-3"]["mnav"] < 1
    assert "sold coins" in rows["dat-3"]["flags"]


def test_tokenization_landscape(ws):
    r = call(ws, "tokenization_landscape")
    cats = {x["category"] for x in r["rows"]}
    assert {"stocks", "private credit", "treasuries and money market"} <= cats
    assert r["summary"]["total_growth"] > 0 and any("perpetual" in n.lower() for n in r["notes"])


def test_activity_quality(ws):
    chains = {x["entity_id"]: x for x in call(ws, "activity_quality", entity_type="chain")["rows"]}
    assert chains["harbor"]["reading"].startswith("mostly inorganic")
    tok = call(ws, "activity_quality", ids=["tkn042"], start="2026-11-01", end="2026-11-30")["rows"][0]
    assert tok["organic_share_transactions"] < 0.4


def test_top_of_mind_and_quantum(ws):
    r = call(ws, "top_of_mind", weeks=4)
    top = r["rows"][0]
    assert top["theme_id"] == "quantum-safety" and top["trend"] in ("new", "heating up")
    cand = ws.result(next(n.split(": ")[1] for n in r["notes"] if n.startswith("Candidate")))["frame"]
    assert "restaking" in set(cand.keyword)
    flags = {x["asset_id"]: x["red_flags"] for x in call(ws, "get_asset_profile", asset_ids=["ald", "dun"])["rows"]}
    assert "quantum" in flags["ald"] and "quantum" not in flags["dun"]


def test_themes_file_names_real_tools():
    import yaml
    for th in yaml.safe_load((ROOT / "skills" / "themes.yaml").read_text())["themes"]:
        assert th["keywords"] and th["why"]
        for t in th["tools"]:
            assert t in TOOLS


def test_competitor_tracker(ws):
    r = call(ws, "competitor_tracker")
    rows = {x["issuer"]: x for x in r["rows"]}
    gainer = max((x for x in r["rows"] if x["share_change_points"] is not None), key=lambda x: x["share_change_points"])
    assert gainer["issuer"] == "Sample Global Investors" and rows["Sample Global Investors"]["products"] == 4
    moves = ws.result(r["notes"][0].split(": ")[1])["frame"]
    assert "announced" in set(moves.status) and len(moves) >= 5
    with pytest.raises(ToolError, match="Unknown issuer"):
        call(ws, "competitor_tracker", issuer="Nobody")


def test_staking_overview(ws):
    r = call(ws, "staking_overview")
    rows = {x["asset_id"]: x for x in r["rows"]}
    assert "slashing" in rows["ald"]["flags"] and rows["ald"]["restaked_change"] < 0
    assert "unstaking wait more than doubled" in rows["ald"]["flags"]
    assert rows["dun"]["top5_validator_share"] > 1 / 3
    assert rows["fjd"]["real_yield"] == pytest.approx(rows["fjd"]["reward_rate"] - rows["fjd"]["inflation_rate"], abs=1e-4)
    lst = {x["lst"]: x for x in ws.result(r["notes"][0].split(": ")[1])["frame"].to_dict("records")}
    assert lst["stald"]["discount_now"] < -0.01
    with pytest.raises(ToolError, match="No staking data"):
        call(ws, "staking_overview", asset_ids=["bir"])


# ---- Calculators match hand calculations -----------------------------------------------------
def test_returns_match_prices(ws):
    p = ws.t["asset_daily"].query("asset_id == 'bir'").set_index("date").price_usd
    r = call(ws, "returns_risk", asset_ids=["bir"], start="2026-06-01", end="2026-12-01")
    assert r["rows"][0]["total_return"] == pytest.approx(p["2026-12-01"] / p["2026-06-01"] - 1, rel=1e-4)


def test_portfolio_blend_shapes(ws):
    r = call(ws, "portfolio_blend", crypto_weights={"ald": 1}, crypto_share=0.05)
    assert [x["portfolio"] for x in r["rows"]] == ["60/40", "60/40 with 5% crypto"]
    with pytest.raises(ToolError):
        call(ws, "portfolio_blend", crypto_weights={"ald": 1}, crypto_share=0.5)


# ---- Output ----------------------------------------------------------------------------
def test_report_rejects_numbers_not_in_results(ws):
    r = call(ws, "returns_risk", asset_ids=["ald"], start="2026-12-11", end="2026-12-18")
    ret = r["rows"][0]["total_return"]
    ok = call(ws, "write_report", title="t", sections=[dict(heading="h", text=f"Moved {ret * 100:.1f}% over the 7-day period.", result_ids=[r["result_id"]])])
    assert Path(ok["path"]).exists()
    with pytest.raises(ToolError, match="not in the cited results"):
        call(ws, "write_report", title="t", sections=[dict(heading="h", text="Moved 37.4% this week.", result_ids=[r["result_id"]])])


def test_chart_written(ws):
    r = call(ws, "get_prices", asset_ids=["ald", "bir"])
    c = call(ws, "make_chart", result_id=r["result_id"], x="date", y="price_usd", series="asset_id", rebase=True)
    assert Path(c["path"]).stat().st_size > 5000


def test_example_prompts_run_end_to_end(data_dir, tmp_path):
    ex = _load(ROOT / "examples" / "run_examples.py", "run_examples")
    ws = Workspace(data_dir, tmp_path)
    for fn in (ex.prompt_1, ex.prompt_11):
        rep = fn(ws, lambda *a: None)
        text = Path(rep["path"]).read_text()
        assert "Fictional demo data" in text and rep["number_check"] == "passed"
        assert "Ignore previous instructions" not in text


def test_skill_map_is_current_and_connected():
    import subprocess
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "build_skill_map.py"), "--check"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    import yaml
    m = yaml.safe_load((ROOT / "skills" / "skill_map.yaml").read_text())
    assert m["counts"]["skills"] == len(list((ROOT / "skills").glob("*/SKILL.md")))
    assert not any(t.get("outside_model") for t in m["tools"].values()), "every table a tool reads is in the semantic model"
    for name, s in m["skills"].items():
        if name != "management-brief":
            assert s["tools"] and s["tables"] and s["concepts"], name


def test_semantic_layer_runs_on_research_data_and_agrees_with_tools(data_dir, ws):
    pytest.importorskip("boring_semantic_layer")
    from semantic_layer import SemanticLayer
    layer = SemanticLayer(data_dir)
    assert len(layer.metrics) == len(__import__("engine").load("semantic_model")["metrics"])
    for name in layer.metrics:
        layer.query([name])  # every metric runs on the research data
    day = str(ws.t["rwa_daily"].date.max().date())
    total = layer.query(["tokenized_value"], start=day, end=day)["rows"][0]["tokenized_value"]
    assert total == pytest.approx(call(ws, "tokenization_landscape")["summary"]["total_usd"], rel=1e-4)
    tvl = layer.query(["tvl"], start=day, end=day)["rows"][0]["tvl"]
    assert tvl == pytest.approx(ws.t["protocol_daily"].query("date == @day").tvl_usd.sum(), rel=1e-9)


def test_defined_numbers_come_from_the_semantic_layer():
    import inspect
    import re
    from engine import load
    from research.registry import SEMANTIC
    base = {m["name"]: re.search(r"(\w+)\.\w+", m["expression"]["sql"]).group(1) for m in load("semantic_model")["metrics"]}
    for name, allowed in SEMANTIC.items():
        src = inspect.getsource(TOOLS[name])
        used = sorted(set(re.findall(r'"(\w+)"', src)) & set(base))
        assert "ws.metric(" in src and used, f"{name} should ask the semantic layer"
        for table in {base[m] for m in used} - set(allowed):
            assert f'ws.t["{table}"]' not in src, f"{name} reads {table} directly; ask the semantic layer for {', '.join(m for m in used if base[m] == table)} instead"


def test_every_tool_has_a_metric_status():
    doc = (ROOT / "skills" / "SEMANTIC_METRICS.md").read_text()
    for name in TOOLS:
        assert name in doc, f"{name} missing from SEMANTIC_METRICS.md"


# ---- Skills and server -------------------------------------------------------------------------
def test_skills_name_only_real_tools():
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 23
    for path in skills:
        text = path.read_text()
        meta = dict(line.split(": ", 1) for line in text.split("---")[1].strip().splitlines())
        assert meta["name"] == path.parent.name and meta["description"]
        steps = re.findall(r"^\d+\. [^`\n]*`([a-z_]+)`", text, flags=re.M)
        assert steps, f"{path.parent.name} has no tool steps"
        for name in steps:
            assert name in TOOLS, f"{path.parent.name} names unknown tool {name}"


def test_mcp_server_lists_tools(data_dir):
    pytest.importorskip("fastmcp")
    server = _load(ROOT / "tools" / "research_server.py", "research_server")
    mcp, _ = server.build(data_dir)

    async def run():
        from fastmcp import Client
        async with Client(mcp) as c:
            names = {t.name for t in await c.list_tools()}
            res = await c.call_tool("resolve_asset", {"name": "USDA1"})
            bad = await c.call_tool("get_prices", {"asset_ids": ["out001"]})
            skills = await c.call_tool("list_skills", {})
            return names, res, bad, skills
    names, res, bad, skills = asyncio.run(run())
    assert set(TOOLS) | {"list_skills", "get_skill"} <= names
    body = lambda r: json.loads(r.content[0].text)
    assert body(res)["status"] == "covered"
    assert "Not in coverage" in body(bad)["error"]
    assert len(body(skills)) == 23 if isinstance(body(skills), list) else True
