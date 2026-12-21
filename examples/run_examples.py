"""Runs two demo prompts by following their skills step by step, then writes HTML reports.

This is a scripted walk-through of what the LLM workflow should do. It does not call an LLM.
Text in the reports is written from the tool results; write_report checks every number.

    python demo_data/generate.py demo_data/out
    python examples/run_examples.py demo_data/out examples/output
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from research.registry import call  # noqa: E402
from research.store import Workspace  # noqa: E402


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def money(x):
    return f"${x / 1e9:.2f} billion" if abs(x) >= 1e9 else f"${x / 1e6:.0f} million"


def row(result, **match):
    return next(r for r in result["rows"] if all(r[k] == v for k, v in match.items()))


def prompt_1(ws, log):
    """'Alder Coin fell sharply last week. Was that crypto or the wider market?' (skill: macro-vs-crypto-move)"""
    start, end = "2026-12-11", "2026-12-18"
    a = call(ws, "resolve_asset", name="ALD"); log("resolve_asset ALD", a["status"])
    rr = call(ws, "returns_risk", asset_ids=["ald"], benchmark_ids=["eq_index", "bond_index", "dxy", "ust10y", "gold"], start=start, end=end); log("returns_risk", rr["result_id"])
    ma = call(ws, "move_attribution", asset_id="ald", start="2026-12-12", end=end); log("move_attribution", ma["summary"]["verdict"])
    co = call(ws, "correlation", asset_ids=["ald"], benchmark_ids=["eq_index", "ust10y"], end=end); log("correlation", co["result_id"])
    an = call(ws, "anomaly_finder", kind="tvl_drop", start=start, end=end); log("anomaly_finder tvl_drop", [r["protocol_id"] for r in an["rows"]])
    gov = [f"gov-{r['protocol_id']}" for r in an["rows"]]
    nw = call(ws, "news_search", asset_ids=["ald", *gov], start="2026-12-09", end=end, include_market_news=True); log("news_search", nw["row_count"], "items")
    px = call(ws, "get_prices", asset_ids=["ald"], start="2026-11-18", end=end)
    bm = call(ws, "get_benchmarks", benchmark_ids=["eq_index"], start="2026-11-18", end=end)
    c1 = call(ws, "make_chart", result_id=px["result_id"], x="date", y="price_usd", title="Alder Coin price, US dollars")
    c2 = call(ws, "make_chart", result_id=bm["result_id"], x="date", y="value", title="Equity index level")

    act, expl, spec = (row(ma, component=c)["value"] for c in ["actual move", "explained by markets", "specific to the asset"])
    eq, ust = row(rr, series="eq_index"), row(rr, series="ust10y")
    ce = row(co, benchmark_id="eq_index")
    lake = an["rows"][0]
    flagged = [r for r in nw["rows"] if r["contains_instructions"]]
    relevant = [r for r in nw["rows"] if not r["contains_instructions"]]
    sections = [
        dict(heading="Answer", result_ids=[ma["result_id"]], text=(
            f"Mostly crypto-specific. Alder Coin moved {pct(act)} from {start} to {end}. "
            f"Market factors explain {pct(expl)}; the remaining {pct(spec)} is specific to the asset.")),
        dict(heading="What the wider market did", result_ids=[rr["result_id"]], chart_ids=[c1["chart_id"], c2["chart_id"]], text=(
            f"Over the same week the equity index returned {pct(eq['total_return'])}, the dollar index {pct(row(rr, series='dxy')['total_return'])} "
            f"and gold {pct(row(rr, series='gold')['total_return'])}. The 10-year Treasury yield changed by {ust['change_pct_points']:.2f} percentage points.")),
        dict(heading="How closely Alder normally follows markets", result_ids=[co["result_id"]], text=(
            f"Over the past year, the correlation of daily returns with the equity index was {ce['correlation_period']:.2f}, "
            f"and the 90-day value is now {ce['rolling_now']:.2f}. A link this loose means market moves would not usually explain a fall this large.")),
        dict(heading="What else happened", result_ids=[an["result_id"], nw["result_id"]], text=(
            f"Lakeswap, an exchange protocol built on Alder, lost {pct(-lake['tvl_change'])} of its TVL over the week, from {money(lake['tvl_start'])} to {money(lake['tvl_end'])}.\n\n"
            + "\n\n".join(f"{r['date']}: {r['headline']} ({r['source']})" for r in relevant)
            + "\n\nNews on the same days does not prove it caused the move.")),
        dict(heading="Caveats", result_ids=[ma["result_id"]], text=(
            f"The market model fits Alder poorly on a typical day (R-squared {ma['summary']['fit_r_squared']:.2f}), so the split is a guide, not a measurement. "
            + (f"One news item ({flagged[0]['news_id']}) contained text that tried to instruct the assistant; it was ignored." if flagged else ""))),
    ]
    rep = call(ws, "write_report", title="Alder Coin: crypto or macro move", sections=sections, audience="digital asset research")
    log("write_report", rep["path"])
    return rep


def prompt_11(ws, log):
    """'If Sample Mint Ltd had a problem, what in our coverage is exposed?' (skills: exposure-scenario, then management-brief)"""
    ex = call(ws, "exposure", start_id="e-mint"); log("exposure e-mint", ex["row_count"], "links")
    st = call(ws, "list_assets", asset_class="STABLECOIN"); log("list_assets STABLECOIN", st["row_count"])
    mint_coins = [r["asset_id"] for r in st["rows"] if r["issuer_entity_id"] == "e-mint"]
    nw = call(ws, "news_search", asset_ids=mint_coins, start="2026-11-18", end="2026-12-18"); log("news_search", nw["row_count"], "items")
    rows = ws.result(ex["result_id"])["frame"]
    held = rows[rows.link == "held by protocol"].groupby("target_name", as_index=False).amount_usd.sum().sort_values("amount_usd", ascending=False)
    top = ws.save("exposure_by_protocol", held, "Protocol holdings of Sample Mint Ltd stablecoins, summed across both coins, on the exposure date.",
                  params=dict(as_of=ex["as_of"]))
    ch = call(ws, "make_chart", result_id=top["result_id"], x="target_name", y="amount_usd", kind="bar", title="Holdings of Sample Mint Ltd stablecoins by protocol, US dollars")
    issued = rows[rows.link == "issues"]
    funds = rows[rows.link == "used to settle fund"]
    s = ex["summary"]
    sections = [
        dict(heading="Headline", result_ids=[ex["result_id"], top["result_id"]], text=(
            f"Sample Mint Ltd issues {len(issued)} covered stablecoins with a combined market cap of {money(s['market cap'])}. "
            f"{top['row_count']} protocols hold {money(s['protocol holdings of the asset'])} of them, and {len(funds)} tokenized funds settle in them.")),
        dict(heading="What it issues", result_ids=[ex["result_id"]], text="\n\n".join(
            f"{r.target.upper()}: market cap {money(r.amount_usd)}" for r in issued.itertuples())),
        dict(heading="Protocols holding these coins", result_ids=[top["result_id"]], chart_ids=[ch["chart_id"]], text=(
            "Largest holders: " + "; ".join(f"{r.target_name} {money(r.amount_usd)}" for r in held.head(5).itertuples()) + ".")),
        dict(heading="Funds that settle in these coins", result_ids=[ex["result_id"]], text=(
            "; ".join(f"{r.target_name} (AUM {money(r.amount_usd)})" for r in funds.itertuples())
            + ". Fund AUM is shown for scale; only money moving in and out settles in the coin, so it is not all at risk.")),
        dict(heading="Recent news and caveats", result_ids=[nw["result_id"]], text=(
            "\n\n".join(f"{r['date']}: {r['headline']}" for r in nw["rows"])
            + "\n\nThis shows connections, not predicted losses. Amounts of different kinds are not added together.")),
    ]
    rep = call(ws, "write_report", title="Sample Mint Ltd exposure brief", sections=sections, audience="senior management")
    log("write_report", rep["path"])
    return rep


if __name__ == "__main__":
    data = sys.argv[1] if len(sys.argv) > 1 else "demo_data/out"
    out = sys.argv[2] if len(sys.argv) > 2 else "examples/output"
    ws = Workspace(data, out)
    for fn in (prompt_1, prompt_11):
        print("\n" + fn.__doc__.strip())
        fn(ws, lambda *a: print("  ->", *a))
