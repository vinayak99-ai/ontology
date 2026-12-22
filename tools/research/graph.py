"""Graph tools: who is connected to whom. Works from the Parquet links; Neo4j can replace it later."""
import pandas as pd

from .store import ToolError


def exposure(ws, start_id: str, as_of: str | None = None) -> dict:
    """Follows links from an issuer (entity_id), asset (asset_id) or blockchain (chain_id) to stablecoins, protocols and tokenized funds, with the money involved on as_of."""
    tax, entities, chains = ws.taxonomy, ws.t["legal_entities"], ws.t["blockchains"]
    _, day = ws.period("protocol_holdings", None, as_of)
    hold = ws.t["protocol_holdings"]
    hold = hold[hold.date == hold[hold.date <= day].date.max()]
    px = ws.t["asset_daily"]
    px = px[px.date == day].set_index("asset_id")
    funds, fund_daily = ws.t["tokenized_funds"], ws.t["fund_daily"]
    aum = fund_daily[fund_daily.date == day].set_index("fund_id").aum_usd
    edges = []
    if start_id in set(entities.entity_id):
        assets = list(tax[tax.issuer_entity_id == start_id].asset_id)
        start_name = entities.set_index("entity_id").entity_name[start_id]
        edges += [dict(step=1, source=start_name, link="issues", target=a, amount_usd=px.market_cap_usd.get(a), amount_means="market cap") for a in assets]
    elif start_id in ws.covered:
        assets, start_name = [start_id], start_id
    elif start_id in set(chains.chain_id):
        start_name, assets = start_id, []
        fc = ws.t["fund_chains"][ws.t["fund_chains"].chain_id == start_id]
        edges += [dict(step=1, source=start_id, link="hosts fund shares of", target=r.fund_id, amount_usd=aum.get(r.fund_id) * r.share_of_aum, amount_means="fund AUM on this blockchain") for r in fc.itertuples()]
        ps = ws.t["protocols"][ws.t["protocols"].primary_chain == start_id]
        tvl = ws.t["protocol_daily"]
        tvl = tvl[tvl.date == day].set_index("protocol_id").tvl_usd
        edges += [dict(step=1, source=start_id, link="hosts protocol", target=p, amount_usd=tvl.get(p), amount_means="protocol TVL") for p in ps.protocol_id]
    else:
        raise ToolError(f"{start_id!r} is not a known issuer, covered asset or blockchain. Use resolve_asset, or an entity_id such as e-mint.")
    for a in assets:
        h = hold[hold.asset_id == a]
        edges += [dict(step=2, source=a, link="held by protocol", target=r.protocol_id, amount_usd=r.holdings_usd, amount_means="protocol holdings of the asset") for r in h.itertuples()]
        settle = ws.t["fund_settlement"][ws.t["fund_settlement"].asset_id == a]
        edges += [dict(step=2, source=a, link="used to settle fund", target=r.fund_id, amount_usd=aum.get(r.fund_id), amount_means="fund AUM (not all of it is at risk)") for r in settle.itertuples()]
    df = pd.DataFrame(edges, columns=["step", "source", "link", "target", "amount_usd", "amount_means"])
    names = {**ws.t["protocols"].set_index("protocol_id").protocol_name.to_dict(), **funds.set_index("fund_id").fund_name.to_dict()}
    df["target_name"] = df.target.map(names).fillna(df.target)
    summary = {m: float(df[df.amount_means == m].amount_usd.sum()) for m in df.amount_means.unique()}
    summary.update(start=start_name, protocols=int(df.link.isin(["held by protocol", "hosts protocol"]).sum()), funds=int(df.link.str.contains("fund").sum()))
    return ws.save("exposure", df, "Links and US dollar amounts on as_of. Amounts of different kinds must not be added together.",
                   notes=["This shows connections, not losses. A scenario is not a prediction."], params=dict(start_id=start_id, as_of=day), summary=summary)


def shared_providers(ws, role: str = "transfer_agent", as_of: str | None = None) -> dict:
    """Groups tokenized funds that share a transfer_agent, custodian or blockchain, with their combined AUM."""
    funds = ws.t["tokenized_funds"]
    _, day = ws.period("fund_daily", None, as_of)
    by_fund, _ = ws.metric("fund_aum", ["fund_daily.fund_id"], [], day, day)  # AUM as the semantic layer defines it
    aum = by_fund.set_index("fund_id").fund_aum
    if role in ("transfer_agent", "custodian"):
        links = funds[["fund_id", f"{role}_entity_id"]].rename(columns={f"{role}_entity_id": "provider"}).dropna()
        links["provider"] = links.provider.map(ws.t["legal_entities"].set_index("entity_id").entity_name)
        links["aum_usd"] = links.fund_id.map(aum)
    elif role == "blockchain":
        links = ws.t["fund_chains"].rename(columns={"chain_id": "provider"})
        links["aum_usd"] = links.fund_id.map(aum) * links.share_of_aum
    else:
        raise ToolError("role must be transfer_agent, custodian or blockchain")
    g = links.groupby("provider").agg(funds=("fund_id", lambda s: ", ".join(sorted(s))), fund_count=("fund_id", "nunique"), aum_usd=("aum_usd", "sum")).reset_index()
    missing = sorted(set(funds.fund_id) - set(links.fund_id))
    notes = [f"No {role} disclosed for: {', '.join(missing)}"] if missing else []
    return ws.save("shared_providers", g.sort_values("aum_usd", ascending=False), f"Funds grouped by {role}, with AUM on {day.date()}.", notes=notes, params=dict(role=role, as_of=day))
