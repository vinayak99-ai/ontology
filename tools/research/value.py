"""Value capture, treasury companies, the wider tokenization market, and activity quality."""
import numpy as np
import pandas as pd

from .store import ToolError


def value_capture(ws, asset_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """For governance tokens: protocol fees and revenue, buybacks and burns, the share of revenue returned to holders, unlocks over the same period and the next 90 days, and price-to-fees and price-to-revenue multiples. Leave asset_ids empty for every token with a protocol."""
    tax = ws.taxonomy.dropna(subset=["protocol_id"]).set_index("asset_id")
    ids = ws.require_assets(asset_ids) if asset_ids else list(tax.index)
    bad = sorted(set(ids) - set(tax.index))
    if bad:
        raise ToolError(f"Not governance tokens of a protocol: {', '.join(bad)}")
    start, end = ws.period("protocol_daily", start, end, 90)
    days = (end - start).days + 1
    pd_, _ = ws.metric(["total_revenue", "protocol_revenue"], ["protocol_daily.protocol_id"], [], start, end)
    pd_ = pd_.set_index("protocol_id").rename(columns={"total_revenue": "total_revenue_usd", "protocol_revenue": "protocol_revenue_usd"})
    bb, _ = ws.metric(["buyback_spend", "tokens_bought", "tokens_burned"], ["token_buybacks.asset_id"], [], start, end)
    bb = bb.set_index("asset_id").rename(columns={"buyback_spend": "buyback_usd"})
    caps, _ = ws.metric("market_cap", ["asset_daily.asset_id"], [{"field": "asset_daily.asset_id", "op": "in", "value": list(ids)}], end, end)
    now = caps.set_index("asset_id")
    u = ws.t["token_unlocks"]
    rows = []
    for a in ids:
        pid = tax.loc[a, "protocol_id"]
        fees, rev = pd_.loc[pid, "total_revenue_usd"], pd_.loc[pid, "protocol_revenue_usd"]  # from the semantic layer
        buy = bb.loc[a] if a in bb.index else pd.Series(dict(buyback_usd=0.0, tokens_bought=0.0, tokens_burned=0.0))
        unl_past = u[(u.asset_id == a) & u.unlock_date.between(start, end)].tokens.sum()
        unl_next = u[(u.asset_id == a) & (u.unlock_date > end) & (u.unlock_date <= end + pd.Timedelta(days=90))].tokens.sum()
        mcap = now.loc[a, "market_cap"]
        rows.append(dict(asset_id=a, protocol_id=pid, fees_usd=fees, revenue_usd=rev, buyback_usd=buy.buyback_usd,
                         share_of_revenue_returned=buy.buyback_usd / rev if rev else np.nan, tokens_bought=buy.tokens_bought, tokens_burned=buy.tokens_burned,
                         tokens_unlocked=unl_past, net_supply_change_tokens=unl_past - buy.tokens_burned, tokens_unlocking_next_90d=unl_next,
                         buybacks_cover_unlocks=buy.tokens_bought >= unl_past if unl_past else True,
                         price_to_fees=mcap / (fees * 365 / days), price_to_revenue=mcap / (rev * 365 / days) if rev else np.nan))
    out = pd.DataFrame(rows).sort_values("share_of_revenue_returned", ascending=False)
    return ws.save("value_capture", out, "Totals over the period, from the semantic layer (" + ws.metric_definition("total_revenue", "protocol_revenue", "buyback_spend") + ") Multiples = market cap on the last day / fees or revenue scaled to a year: they combine two tables, so the tool divides. net_supply_change_tokens = unlocked minus burned (positive means supply grew).",
                   notes=["A buyback does not make a protocol sustainable on its own: check revenue trend and unlocks too.",
                          "Bought tokens that are not burned can be sold again later."], params=dict(start=start, end=end))


def treasury_monitor(ws, company_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """For listed treasury companies: coins held and their value, mNAV (enterprise value / value of coins), debt against holdings, change in holdings, and flags."""
    meta = ws.t["treasury_companies"]
    if company_ids:
        meta = meta[meta.company_id.isin(ws.require(company_ids, ws.t["treasury_companies"].company_id, "company_id"))]
    start, end = ws.period("treasury_daily", start, end, 90)
    d = ws.t["treasury_daily"]
    px = ws.t["asset_daily"].set_index(["asset_id", "date"]).price_usd
    rows = []
    for m in meta.itertuples():
        g = d[(d.company_id == m.company_id) & d.date.between(start, end)].set_index("date")
        first, last = g.iloc[0], g.iloc[-1]
        value = last.holdings_tokens * px.loc[(m.asset_id, end)]
        mcap = last.share_price_usd * last.shares_outstanding
        ev = mcap + last.debt_usd + last.preferred_usd - last.cash_usd
        v0 = first.holdings_tokens * px.loc[(m.asset_id, start)]
        mnav0 = (first.share_price_usd * first.shares_outstanding + first.debt_usd + first.preferred_usd - first.cash_usd) / v0
        flags = []
        if ev / value < 1:
            flags.append("trades below its coins: raising money to buy more would dilute holders")
        if (last.debt_usd + last.preferred_usd) / value > 0.5:
            flags.append("debt and preferred above half of holdings")
        if last.holdings_tokens < first.holdings_tokens:
            flags.append("sold coins in the period")
        rows.append(dict(company_id=m.company_id, company_name=m.company_name, asset_id=m.asset_id, holdings_tokens=last.holdings_tokens,
                         holdings_value_usd=value, market_cap_usd=mcap, mnav=ev / value, mnav_start=mnav0, debt_to_holdings=(last.debt_usd + last.preferred_usd) / value,
                         holdings_change=last.holdings_tokens / first.holdings_tokens - 1, flags="; ".join(flags)))
    return ws.save("treasury_monitor", pd.DataFrame(rows).sort_values("mnav"), "mNAV = (market cap + debt + preferred - cash) / value of coins held, on the last day. Above 1 is a premium.",
                   notes=["Company figures come from filings and may lag; coin prices are daily."], params=dict(start=start, end=end))


def tokenization_landscape(ws, by: str = "category", start: str | None = None, end: str | None = None) -> dict:
    """Tokenized real-world assets grouped by category, issuer or blockchain: value now, growth, share of total, share used in DeFi, plus open interest in real-world asset perpetual futures. Values come from the semantic layer."""
    field = {"category": "rwa_products.category", "issuer": "rwa_product_issuer.entity_name", "chain_id": "rwa_products.chain_id"}
    if by not in field:
        raise ToolError("by must be category, issuer or chain_id")
    start, end = ws.period("rwa_daily", start, end, 365)
    v1, answer = ws.metric(["tokenized_value", "rwa_defi_share"], [field[by]], [], end, end)
    v0, _ = ws.metric("tokenized_value", [field[by]], [], start, start)
    key = field[by].split(".")[1]
    products = ws.t["rwa_products"].merge(ws.t["legal_entities"][["entity_id", "entity_name"]], left_on="issuer_entity_id", right_on="entity_id", how="left")
    counts = products.groupby(key, dropna=False).product_id.nunique()
    out = v1.merge(v0, on=key, how="left", suffixes=("", "_start")).rename(columns={key: by, "tokenized_value": "market_cap_usd", "rwa_defi_share": "defi_share"})
    out["products"] = out[by].map(counts)
    out = out.assign(growth=out.market_cap_usd / out.tokenized_value_start - 1, share_of_total=out.market_cap_usd / out.market_cap_usd.sum())
    out = out[[by, "market_cap_usd", "products", "growth", "share_of_total", "defi_share"]].sort_values("market_cap_usd", ascending=False).reset_index(drop=True)
    p1, _ = ws.metric("rwa_perps_open_interest", ["rwa_perps_daily.category"], [], end, end)
    p0, _ = ws.metric("rwa_perps_open_interest", ["rwa_perps_daily.category"], [], start, start)
    perps = p1.merge(p0, on="category", suffixes=("", "_start"))
    perps = pd.DataFrame(dict(category=perps.category, open_interest_usd=perps.rwa_perps_open_interest,
                              open_interest_growth=perps.rwa_perps_open_interest / perps.rwa_perps_open_interest_start - 1))
    pid = ws.save("rwa_perps", perps, ws.metric_definition("rwa_perps_open_interest"), source="Semantic layer over fictional demo data", params=dict(start=start, end=end))["result_id"]
    total0, total1 = v0.tokenized_value.sum(), v1.tokenized_value.sum()
    return ws.save("tokenization_landscape", out, ws.metric_definition("tokenized_value", "rwa_defi_share") + " Growth compares the first and last day.",
                   source="Semantic layer over fictional demo data",
                   notes=[f"Perpetual futures on real-world assets: {pid}", "Perpetuals give price exposure only, with no claim on the asset."],
                   params=dict(start=start, end=end, by=by), summary=dict(total_usd=total1, total_growth=total1 / total0 - 1, perps_open_interest_usd=float(perps.open_interest_usd.sum())))


def activity_quality(ws, entity_type: str = "asset", ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """Raw against adjusted transactions and addresses, after removing bots, wash trading and spam. Other skills call this before treating activity as real usage."""
    if entity_type not in ("asset", "chain"):
        raise ToolError("entity_type must be asset or chain")
    a = ws.t["activity_adjusted"]
    a = a[a.entity_type == entity_type]
    if ids:
        ws.require_assets(ids) if entity_type == "asset" else ws.require(ids, ws.t["blockchains"].chain_id, "chain_id")
        a = a[a.entity_id.isin(ids)]
    start, end = ws.period("activity_adjusted", start, end, 30)
    a = a[a.date.between(start, end)]
    if a.empty:
        raise ToolError("No activity data for these ids in this period.")
    g = a.groupby("entity_id")[["raw_transactions", "adjusted_transactions", "raw_addresses", "adjusted_addresses"]].sum()
    g["organic_share_transactions"] = g.adjusted_transactions / g.raw_transactions
    g["organic_share_addresses"] = g.adjusted_addresses / g.raw_addresses
    g["reading"] = np.select([g.organic_share_transactions < 0.4, g.organic_share_transactions < 0.6], ["mostly inorganic: do not quote raw numbers", "heavily inflated: quote adjusted numbers"],
                             "mostly organic")
    return ws.save("activity_quality", g.reset_index().sort_values("organic_share_transactions"),
                   "Sums over the period. Adjusted figures remove bots, wash trading and spam; organic share = adjusted / raw.",
                   notes=["Filters differ by vendor. State which figures you quote: raw or adjusted."], params=dict(start=start, end=end, entity_type=entity_type))


def competitor_tracker(ws, start: str | None = None, end: str | None = None, issuer: str | None = None) -> dict:
    """Who is doing what in tokenization: launches and announcements in the period, market share by issuer now and at the start, growth, categories and blockchains each issuer uses, and how they keep records and distribute."""
    start, end = ws.period("rwa_daily", start, end, 180)
    v1, _ = ws.metric("tokenized_value", ["rwa_product_issuer.entity_name"], [], end, end)
    v0, _ = ws.metric("tokenized_value", ["rwa_product_issuer.entity_name"], [], start, start)
    s1, s0 = v1.set_index("entity_name").tokenized_value, v0.set_index("entity_name").tokenized_value
    l = ws.t["tokenization_launches"]
    share = pd.DataFrame(dict(value_usd=s1, value_start_usd=s0)).fillna(0)
    share = share.assign(share_now=share.value_usd / share.value_usd.sum(), share_start=share.value_start_usd / share.value_start_usd.sum())
    share["share_change_points"] = share.share_now - share.share_start
    share["growth"] = np.where(share.value_start_usd > 0, share.value_usd / share.value_start_usd.replace(0, np.nan) - 1, np.nan)
    per = l.groupby("issuer").agg(products=("product", "nunique"), categories=("category", lambda x: ", ".join(sorted(set(x)))),
                                  chains=("chains", lambda x: ", ".join(sorted({c for v in x for c in v.split(",")}))),
                                  record_keeping=("record_keeping", lambda x: ", ".join(sorted(set(x)))))
    table = per.join(share, how="outer").reset_index().rename(columns={"index": "issuer"}).sort_values("value_usd", ascending=False)
    moves = l[l.date.between(start, end)]
    if issuer:
        table, moves = table[table.issuer == issuer], moves[moves.issuer == issuer]
        if table.empty:
            raise ToolError(f"Unknown issuer {issuer!r}. Known: {', '.join(sorted(l.issuer.unique()))}")
    mid = ws.save("tokenization_moves", moves.sort_values("date", ascending=False)[["date", "issuer", "product", "category", "chains", "structure", "status", "record_keeping", "distribution", "launch_size_usd", "source"]],
                  "Launches and announcements in the period, newest first.", source="Synthetic Newswire (fictional)", params=dict(start=start, end=end))["result_id"]
    return ws.save("competitor_tracker", table, "Value of each issuer's tokenized products on the last day and the first (" + ws.metric_definition("tokenized_value") + "); share of all tracked tokenized value; categories, blockchains and record keeping across its products.",
                   notes=[f"Launches and announcements in the period: {mid}", "Announced products have no value until they go live.",
                          "Share is of tracked products only; issuers outside the data are missing."], params=dict(start=start, end=end))
