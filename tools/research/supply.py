"""Supply-side tools: DePIN economics, token unlocks and stablecoin flows."""
import numpy as np
import pandas as pd

from .store import ToolError


def depin_economics(ws, asset_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """For DePIN tokens: customer revenue against the dollar value of token rewards paid out, and growth in active nodes. Leave asset_ids empty for all covered DePIN tokens."""
    depin_ids = set(ws.t["depin_daily"].asset_id)
    ids = ws.require_assets(asset_ids) if asset_ids else sorted(depin_ids)
    missing = set(ids) - depin_ids
    if missing:
        raise ToolError(f"No DePIN data for: {', '.join(sorted(missing))}. List DePIN tokens with list_assets sector DePIN.")
    start, end = ws.period("depin_daily", start, end, 90)
    length = end - start
    d = ws.t["depin_daily"].drop(columns="revenue_usd").merge(ws.t["asset_daily"][["asset_id", "date", "price_usd"]], on=["asset_id", "date"])
    d = d[d.asset_id.isin(ids)].assign(rewards_usd=lambda x: x.rewards_tokens * x.price_usd)

    def window(a, b):
        w = d[d.date.between(a, b)].groupby("asset_id")
        rev, _ = ws.metric("depin_customer_revenue", ["depin_daily.asset_id"], [{"field": "depin_daily.asset_id", "op": "in", "value": list(ids)}], a, b)
        # Rewards are tokens valued at each day's price, which joins two tables, so the tool values them.
        return w.agg(rewards_usd=("rewards_usd", "sum"), nodes=("active_nodes", "last")).join(rev.set_index("asset_id").depin_customer_revenue.rename("revenue_usd"))

    now, before = window(start, end), window(start - length - pd.Timedelta(days=1), start - pd.Timedelta(days=1))
    now = now[["revenue_usd", "rewards_usd", "nodes"]]
    out = now.assign(revenue_to_rewards=now.revenue_usd / now.rewards_usd, revenue_growth=now.revenue_usd / before.revenue_usd - 1,
                     node_growth=now.nodes / before.nodes - 1)
    out["reading"] = np.select([out.revenue_to_rewards >= 1, out.revenue_to_rewards >= 0.25], ["revenue covers rewards", "rewards well above revenue"],
                               "rewards far above revenue")
    return ws.save("depin_economics", out.reset_index().sort_values("revenue_to_rewards", ascending=False),
                   "revenue_to_rewards = customer revenue / dollar value of token rewards over the period. Below 1 means the network pays out more in tokens than customers pay in.",
                   notes=["Rewards are valued at each day's token price.", "Revenue is what customers paid, before costs."], params=dict(start=start, end=end))


def token_unlocks(ws, asset_ids: list[str] | None = None, days_ahead: int = 60, min_share: float = 0.0) -> dict:
    """Coming token unlocks: date, recipient, tokens, value at today's price, share of circulating supply and days of average trading volume it equals."""
    ids = ws.require_assets(asset_ids) if asset_ids else None
    last = ws.t["asset_daily"].date.max()
    u = ws.t["token_unlocks"]
    u = u[(u.unlock_date > last) & (u.unlock_date <= last + pd.Timedelta(days=int(days_ahead)))]
    if ids:
        u = u[u.asset_id.isin(ids)]
    px = ws.t["asset_daily"]
    now = px[px.date == last].set_index("asset_id")
    vol = px[px.date > last - pd.Timedelta(days=30)].groupby("asset_id").volume_usd.mean()
    u = u.assign(value_usd=u.tokens * u.asset_id.map(now.price_usd), share_of_supply=u.tokens / u.asset_id.map(now.circulating_supply))
    u["days_of_volume"] = u.value_usd / u.asset_id.map(vol)
    u = u[u.share_of_supply >= min_share].sort_values("share_of_supply", ascending=False)
    return ws.save("token_unlocks", u, "Unlocks after the latest data date. days_of_volume = unlock value / average daily volume over the last 30 days.",
                   notes=["Unlocked tokens are not always sold. Team and investor unlocks are more often sold than ecosystem ones."],
                   params=dict(end=last, days_ahead=days_ahead))


def past_unlock_moves(ws, asset_ids: list[str] | None = None, min_share: float = 0.03, days: int = 14) -> dict:
    """Price moves around past unlocks of at least min_share of supply: from 7 days before to `days` after."""
    u = ws.t["token_unlocks"]
    last = ws.t["asset_daily"].date.max()
    u = u[u.unlock_date <= last - pd.Timedelta(days=days)]
    if asset_ids:
        u = u[u.asset_id.isin(ws.require_assets(asset_ids))]
    px = ws.t["asset_daily"].set_index(["asset_id", "date"])
    rows = []
    for r in u.itertuples():
        try:
            supply = px.loc[(r.asset_id, r.unlock_date), "circulating_supply"]
            share = r.tokens / supply
            if share < min_share:
                continue
            p0 = px.loc[(r.asset_id, r.unlock_date - pd.Timedelta(days=7)), "price_usd"]
            p1 = px.loc[(r.asset_id, r.unlock_date + pd.Timedelta(days=days)), "price_usd"]
        except KeyError:
            continue
        rows.append(dict(asset_id=r.asset_id, unlock_date=r.unlock_date, recipient=r.recipient, share_of_supply=share, price_change=p1 / p0 - 1))
    df = pd.DataFrame(rows, columns=["asset_id", "unlock_date", "recipient", "share_of_supply", "price_change"])
    return ws.save("past_unlock_moves", df, f"Price change from 7 days before to {days} days after each unlock.",
                   notes=["Other news moves prices too. Few cases means a weak pattern."], params=dict(end=last))


def stablecoin_flows(ws, start: str | None = None, end: str | None = None, by: str = "coin") -> dict:
    """Net stablecoin minting or burning over a period, by coin or by blockchain. Supply growing means new dollars coming on-chain."""
    start, end = ws.period("asset_daily", start, end, 30)
    if by == "coin":
        stables = ws.taxonomy[ws.taxonomy.asset_class == "STABLECOIN"].set_index("asset_id")
        d = ws.t["asset_daily"]
        d = d[d.asset_id.isin(stables.index)]
        s0, s1 = d[d.date == start].set_index("asset_id"), d[d.date == end].set_index("asset_id")
        out = pd.DataFrame(dict(supply_start=s0.circulating_supply, supply_end=s1.circulating_supply,
                                market_cap_end_usd=s1.market_cap_usd, peg_currency=stables.peg_currency, issuer_entity_id=stables.issuer_entity_id))
        out["net_change"] = out.supply_end - out.supply_start
        out["net_change_usd"] = out.net_change * s1.price_usd
        out["change_pct"] = out.supply_end / out.supply_start - 1
        out = out.reset_index().rename(columns={"index": "asset_id"})
    elif by == "chain":
        d = ws.t["chain_daily"]
        s0, s1 = d[d.date == start].set_index("chain_id"), d[d.date == end].set_index("chain_id")
        out = pd.DataFrame(dict(supply_start_usd=s0.stablecoin_supply_usd, supply_end_usd=s1.stablecoin_supply_usd))
        out["net_change_usd"] = out.supply_end_usd - out.supply_start_usd
        out["change_pct"] = out.supply_end_usd / out.supply_start_usd - 1
        out = out.reset_index()
    else:
        raise ToolError("by must be coin or chain")
    total = float(out.net_change_usd.sum())
    return ws.save("stablecoin_flows", out.sort_values("net_change_usd", ascending=False),
                   "Change in circulating supply from the first to the last day. Positive is net minting, negative net burning.",
                   notes=["Non-dollar coins are converted at the last day's price."], params=dict(start=start, end=end, by=by),
                   summary=dict(total_net_change_usd=total))
