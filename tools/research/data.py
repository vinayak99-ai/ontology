"""Data tools: find assets and fetch numbers. Every other tool builds on these."""
import pandas as pd

from .store import ToolError

DEFINITIONS = {
    "prices": "Daily close in US dollars. market_cap_usd = price_usd x circulating_supply.",
    "benchmarks": "Daily close on weekdays. Yields are in percent; other series are levels.",
    "chains": "Daily blockchain totals. tvl_usd is the sum of protocols whose main blockchain this is.",
    "protocols": "Daily protocol totals. total_revenue_usd is the fees users pay; protocol_revenue_usd is the part the protocol keeps; supply_side_revenue_usd goes to liquidity providers and lenders.",
    "activity": "Daily unique addresses and transactions using the asset. Addresses are not people.",
    "funds": "Daily tokenized fund values. net_yield_7d is a 7-day annualised yield as a fraction.",
}


def resolve_asset(ws, name: str) -> dict:
    """Check whether an asset is covered and get its asset_id. Accepts an id, ticker, name or any vendor identifier. Call this first for any named asset."""
    tax, wanted = ws.taxonomy, str(name).strip().lower()
    cols = ["asset_id", "symbol", "asset_name", "vendor_alpha_id", "vendor_bravo_id", "vendor_charlie_id", "vendor_delta_id"]
    hit = tax[tax[cols].apply(lambda c: c.astype(str).str.lower() == wanted).any(axis=1)] if wanted else tax.iloc[0:0]
    show = lambda df: df[["asset_id", "symbol", "asset_name", "asset_class", "sector", "primary_chain"]].to_dict("records")
    if len(hit) == 1:
        return {"status": "covered", "asset": show(hit)[0]}
    if len(hit) > 1:
        return {"status": "ambiguous", "matches": show(hit), "message": "More than one covered asset fits. Ask which one is meant."}
    near = tax[tax.asset_name.str.lower().str.contains(wanted, regex=False) | tax.symbol.str.lower().str.contains(wanted, regex=False)] if len(wanted) > 2 else tax.iloc[0:0]
    return {"status": "not_covered", "message": "Not in our coverage. Do not research it, and do not use another asset instead.", "similar_names": show(near.head(5))}


def list_assets(ws, asset_class: str | None = None, sector: str | None = None, chain_id: str | None = None) -> dict:
    """List covered assets, optionally filtered by asset_class (e.g. STABLECOIN, NATIVE_COIN, GOVERNANCE, TOKENIZED_FUND), sector or main blockchain."""
    tax = ws.taxonomy
    for col, val in [("asset_class", asset_class), ("sector", sector), ("primary_chain", chain_id)]:
        if val:
            ws.require(val, tax[col].dropna().unique(), col)
            tax = tax[tax[col] == val]
    cols = ["asset_id", "symbol", "asset_name", "asset_class", "sector", "primary_chain", "issuer_entity_id", "peg_currency", "peg_mechanism", "protocol_id", "fund_id"]
    return ws.save("list_assets", tax[cols], "Covered assets from the taxonomy.", params=dict(asset_class=asset_class, sector=sector, chain_id=chain_id))


def get_prices(ws, asset_ids: list[str], start: str | None = None, end: str | None = None) -> dict:
    """Daily price, supply, market cap and volume for covered assets."""
    ids = ws.require_assets(asset_ids)
    start, end = ws.period("asset_daily", start, end)
    d = ws.t["asset_daily"]
    d = d[d.asset_id.isin(ids) & d.date.between(start, end)].sort_values(["asset_id", "date"])
    return ws.save("get_prices", d[["asset_id", "date", "price_usd", "market_cap_usd", "volume_usd", "circulating_supply"]], DEFINITIONS["prices"],
                   params=dict(asset_ids=ids, start=start, end=end))


def get_benchmarks(ws, benchmark_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """Traditional market series: eq_index, bond_index, dxy, ust10y, ust3m, gold, oil, eurusd, money_market. Leave benchmark_ids empty to list them."""
    meta = ws.t["benchmarks"]
    if not benchmark_ids:
        return ws.save("get_benchmarks", meta, "Available benchmark series.")
    ids = ws.require(benchmark_ids, meta.benchmark_id, "benchmark_id")
    start, end = ws.period("benchmark_daily", start, end)
    d = ws.t["benchmark_daily"]
    d = d[d.benchmark_id.isin(ids) & d.date.between(start, end)].merge(meta[["benchmark_id", "name", "unit"]]).sort_values(["benchmark_id", "date"])
    return ws.save("get_benchmarks", d, DEFINITIONS["benchmarks"], params=dict(benchmark_ids=ids, start=start, end=end))


def get_chain_metrics(ws, chain_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """Daily fees, active accounts, transactions, stablecoin supply and TVL by blockchain."""
    ids = ws.require(chain_ids, ws.t["blockchains"].chain_id, "chain_id") if chain_ids else list(ws.t["blockchains"].chain_id)
    start, end = ws.period("chain_daily", start, end)
    d = ws.t["chain_daily"]
    d = d[d.chain_id.isin(ids) & d.date.between(start, end)].sort_values(["chain_id", "date"])
    return ws.save("get_chain_metrics", d, DEFINITIONS["chains"], params=dict(chain_ids=ids, start=start, end=end))


def get_protocol_metrics(ws, protocol_ids: list[str] | None = None, sector: str | None = None, start: str | None = None, end: str | None = None) -> dict:
    """Daily TVL, fees, revenue, volume, deposits, borrows and active accounts by protocol. Filter by ids or sector."""
    meta = ws.t["protocols"]
    if protocol_ids:
        ws.require(protocol_ids, meta.protocol_id, "protocol_id")
        meta = meta[meta.protocol_id.isin(protocol_ids)]
    if sector:
        ws.require(sector, ws.t["protocols"].sector, "sector")
        meta = meta[meta.sector == sector]
    start, end = ws.period("protocol_daily", start, end)
    d = ws.t["protocol_daily"]
    d = d[d.protocol_id.isin(meta.protocol_id) & d.date.between(start, end)].merge(meta[["protocol_id", "protocol_name", "sector", "primary_chain"]])
    return ws.save("get_protocol_metrics", d.sort_values(["protocol_id", "date"]), DEFINITIONS["protocols"],
                   notes=["TVL can include assets outside our coverage list."], params=dict(protocol_ids=list(meta.protocol_id), start=start, end=end))


def get_asset_activity(ws, asset_ids: list[str], start: str | None = None, end: str | None = None) -> dict:
    """Daily active addresses and transactions for covered assets."""
    ids = ws.require_assets(asset_ids)
    start, end = ws.period("asset_activity", start, end)
    d = ws.t["asset_activity"]
    d = d[d.asset_id.isin(ids) & d.date.between(start, end)].sort_values(["asset_id", "date"])
    return ws.save("get_asset_activity", d, DEFINITIONS["activity"], params=dict(asset_ids=ids, start=start, end=end))


def get_fund_data(ws, fund_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """Daily AUM, NAV, yield and flows for tokenized funds, with their regime and service providers."""
    meta = ws.t["tokenized_funds"]
    ids = ws.require(fund_ids, meta.fund_id, "fund_id") if fund_ids else list(meta.fund_id)
    start, end = ws.period("fund_daily", start, end)
    names = ws.t["legal_entities"].set_index("entity_id").entity_name
    m = meta[meta.fund_id.isin(ids)].copy()
    for role in ["manager", "transfer_agent", "custodian"]:
        m[role] = m[f"{role}_entity_id"].map(names)
    d = ws.t["fund_daily"]
    d = d[d.fund_id.isin(ids) & d.date.between(start, end)].merge(m[["fund_id", "fund_name", "regime", "transfer_agent", "custodian"]])
    return ws.save("get_fund_data", d.sort_values(["fund_id", "date"]), DEFINITIONS["funds"],
                   notes=["An empty transfer_agent means none is disclosed, not that none exists."], params=dict(fund_ids=ids, start=start, end=end))
