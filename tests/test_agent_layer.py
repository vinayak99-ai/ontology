"""Tests for the semantic layer, the verified questions and the MCP server.

    pip install -r requirements-agent.txt
"""
import asyncio
import copy

import pytest
import yaml

pytest.importorskip("boring_semantic_layer")

import sample_data  # noqa: E402
from engine import ROOT, Engine  # noqa: E402
from score_answers import same_rows, score  # noqa: E402
from semantic_layer import QueryError, SemanticLayer  # noqa: E402
from test_model import EXPECTED, EXPECTED_DAY2  # noqa: E402

SUITE = yaml.safe_load((ROOT / "evals/questions.yaml").read_text())


@pytest.fixture(scope="session")
def folder(tmp_path_factory):
    return sample_data.write(tmp_path_factory.mktemp("agent"))


@pytest.fixture(scope="session")
def layer(folder):
    return SemanticLayer(folder)


def ask(layer, question):
    call = question["call"]
    if question.get("tool") == "compare_periods":
        rows = layer.compare(call["metrics"], (call["current_start"], call["current_end"]), (call["previous_start"], call["previous_end"]))["rows"]
        return [[r["tvl"]["change"], r["tvl"]["change_fraction"]] for r in rows]
    return [[r[c] for c in call.get("group_by", []) + call["metrics"]] for r in layer.query(**call)["rows"]]


@pytest.mark.parametrize("question", SUITE["questions"], ids=lambda q: q["id"])
def test_verified_question(layer, folder, question):
    assert same_rows(ask(layer, question), question["answer"])
    plain = [[float(v) if type(v).__name__ == "Decimal" else v for v in r] for r in Plain(folder).rows(question["sql"])]
    assert same_rows(plain, question["answer"]), "the SQL written by hand disagrees"


class Plain(Engine):
    """Raw Parquet tables, so the hand-written SQL does not rely on our field definitions."""

    def __init__(self, data_dir):
        import duckdb

        self.con = duckdb.connect()
        for name in sample_data.TABLES:
            self.con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{data_dir}/{name}.parquet')")


@pytest.mark.parametrize("question", SUITE["refusals"], ids=lambda q: q["id"])
def test_refusal(layer, question):
    with pytest.raises(QueryError, match=question["reason"]):
        layer.query(**question["call"])


def test_every_metric(layer):
    for name in layer.metrics:
        value = layer.query([name])["rows"][0][name]
        assert value == pytest.approx((EXPECTED | EXPECTED_DAY2)[name], rel=1e-9), name


def changed(tmp_path, **tables):
    original = sample_data.TABLES
    try:
        sample_data.TABLES = copy.deepcopy(original)
        for name, rows in tables.items():
            sample_data.TABLES[name] = (original[name][0], rows)
        return SemanticLayer(sample_data.write(tmp_path))
    finally:
        sample_data.TABLES = original


def test_period_end_by_month(tmp_path):
    day = lambda protocol, date, tvl: (protocol, date, tvl, None, None, None, 1, 1, 0, 1)
    layer = changed(tmp_path, protocol_daily=[
        day("swap-v1", "2026-01-30", 100), day("swap-v1", "2026-01-31", 110),
        day("swap-v1", "2026-02-15", 150), day("swap-v1", "2026-02-27", 120),  # no data on the 28th
        day("lend-v2", "2026-01-31", 10), day("lend-v2", "2026-02-15", 70),  # stopped reporting
    ])
    out = layer.query(["tvl", "total_revenue"], time_grain="month")
    assert out["rows"] == [{"period": "2026-01-01", "tvl": 120.0, "total_revenue": 3.0}, {"period": "2026-02-01", "tvl": 120.0, "total_revenue": 3.0}]
    assert out["period_end_dates"] == ["2026-01-31", "2026-02-27"]
    assert any("1 of 2 in protocol_daily have no data on 2026-02-27" in n and "lend-v2" in n for n in out["notes"])
    assert layer.query(["tvl"], end="2026-01-30")["rows"] == [{"tvl": 100.0}]
    nothing = layer.query(["tvl", "total_revenue"], start="2030-01-01")
    assert all(v is None for r in nothing["rows"] for v in r.values()) and nothing["period_end_dates"] == []


def test_warnings_reach_the_agent(layer):
    notes = lambda **k: " ".join(layer.query(**k)["notes"])
    assert "overlap" in notes(metrics=["pool_tvl"], group_by=["pool_assets.asset_id"])
    assert "more than one asset" in notes(metrics=["asset_volume"], filters=[{"field": "assets.symbol", "value": "USDX"}])
    assert "more than one asset" not in notes(metrics=["asset_volume"], filters=[{"field": "assets.symbol", "value": "ALD"}])


@pytest.mark.parametrize("bad", [
    {"start": "last month"}, {"start": "2026-02-01", "end": "2026-01-01"}, {"order_by": "1; DROP TABLE assets"}, {"time_grain": "hour"},
    {"filters": [{"field": "protocols.protocol_type", "op": "LIKE", "value": "x"}]}, {"filters": [{"field": "protocols.protocol_type", "op": "in", "value": []}]},
    {"filters": [{"field": "tvl_usd) OR (1=1", "value": "x"}]},
])
def test_bad_input_is_refused(layer, bad):
    with pytest.raises(QueryError):
        layer.query(["tvl"], **bad)


def test_filter_values_are_never_run_as_sql(layer):
    assert layer.query(["tvl"], filters=[{"field": "protocols.protocol_type", "value": "x' OR '1'='1"}])["rows"] in ([], [{"tvl": None}])


def test_uncovered_assets_never_count(layer, tmp_path):
    t = sample_data.TABLES
    ghost = [("ghost", *r[1:]) for r in t["asset_daily"][1] if r[0] == "ald"]
    extra = changed(
        tmp_path, asset_daily=t["asset_daily"][1] + ghost, pool_assets=t["pool_assets"][1] + [("p-ald-usdx", "ghost")],
        token_deployments=t["token_deployments"][1] + [("alder", "sample-9", "ghost", "ERC-20")],
        deployment_daily=t["deployment_daily"][1] + [("alder", "sample-9", "2026-01-02", 10**9, 10**9, 1), ("birch", "no-such-token", "2026-01-02", 10**9, 10**9, 1)])
    for name in layer.metrics:
        assert extra.query([name])["rows"] == layer.query([name])["rows"], name
    assert any("1 item(s) in asset_daily are not on the list" in n for n in extra.query(["market_cap"])["notes"])
    assert "ghost" not in {r["pool_assets.asset_id"] for r in extra.query(["pool_tvl"], ["pool_assets.asset_id"])["rows"]}
    assert "ghost" not in extra.values("market_cap", "assets.asset_id")["values"]


def test_resolve_asset(layer):
    status = lambda name: layer.resolve_asset(name)["status"]
    assert layer.resolve_asset(" ald ")["asset"]["asset_id"] == "ald"
    assert status("Wrapped Birch") == "covered" and status("sample-3") == "covered"
    assert status("EURX") == "covered"
    assert {a["asset_id"] for a in layer.resolve_asset("USDX")["matches"]} == {"usdx", "usdx-old"}, "a shared ticker is never guessed"
    exact = layer.resolve_asset("usdx")
    assert exact["asset"]["asset_id"] == "usdx" and exact["also_called_this"][0]["asset_id"] == "usdx-old"
    assert status("Ghostcoin") == status("") == status("' OR 1=1 --") == "not_covered"
    near = layer.resolve_asset("birch")
    assert near["status"] == "not_covered" and {a["asset_id"] for a in near["similar_names"]} == {"bir", "wbir"}


def test_scoring():
    right = {q["id"]: q["answer"][::-1] for q in SUITE["questions"]} | {q["id"]: "refused" for q in SUITE["refusals"]}
    assert all(score(right, SUITE).values())
    assert not any(score({}, SUITE).values())
    assert not score(right | {"tvl_period_end": [[53000]]}, SUITE)["tvl_period_end"], "two days added together"


def test_mcp_server(folder):
    from fastmcp import Client
    from fastmcp.exceptions import ToolError

    from mcp_server import build

    async def go():
        async with Client(build(folder)) as client:
            call = lambda tool, /, **args: client.call_tool(tool, args)
            tools = {t.name for t in await client.list_tools()}
            assert tools == {"resolve_asset", "list_metrics", "describe_metric", "lookup_term", "list_values", "query_metrics", "compare_periods"}
            assert "avg_tvl" in (await call("list_metrics", search="total value locked")).data["metrics"]
            about = (await call("describe_metric", metric="pool_tvl")).data
            assert about["over_time"] == "period_end" and "pool_assets.asset_id" in about["overlapping_fields"]
            assert about["dates_available"] == {"first": "2026-01-01", "last": "2026-01-02"}
            term = (await call("lookup_term", term="stablecoins")).data["concepts"]
            assert term[0]["name"] == "Stablecoin" and "peg" not in term[0]["name"].lower()
            assert "fund_aum" in (await call("lookup_term", term="AUM")).data["metrics"]
            assert (await call("list_values", metric="fund_aum", field="fund_custodian.entity_name", search="custody")).data["values"] == ["Sample Custody Bank"]
            assert (await call("resolve_asset", name="Sample Euro")).data["asset"]["asset_id"] == "eurx"
            many = [call("query_metrics", metrics=["tvl"], filters=[{"field": "protocols.protocol_type", "value": "LENDING"}]) for _ in range(12)]
            assert all(r.data["rows"] == [{"tvl": 5000.0}] for r in await asyncio.gather(*many))
            change = (await call("compare_periods", metrics=["tvl"], current_start="2026-01-02", current_end="2026-01-02", previous_start="2026-01-01", previous_end="2026-01-01")).data
            assert change["rows"][0]["tvl"]["change"] == 1000
            with pytest.raises(ToolError, match="Unknown metric"):
                await call("query_metrics", metrics=["sharpe_ratio"])

    asyncio.run(go())
