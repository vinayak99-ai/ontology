"""Staking: how much is staked, what it really earns, who validates, and liquid staking and restaking risk."""
import numpy as np
import pandas as pd

from .store import ToolError


def staking_overview(ws, asset_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """For proof-of-stake coins: share of supply staked and its change, reward rate, inflation, real yield, validator count, share held by the top 5 validators, share staked through liquid staking tokens, share restaked, tokens slashed in the period, and the discount of each liquid staking token to its coin. Leave asset_ids empty for every coin with staking data."""
    d = ws.t["staking_daily"]
    ids = ws.require_assets(asset_ids) if asset_ids else sorted(d.asset_id.unique())
    missing = sorted(set(ids) - set(d.asset_id))
    if missing:
        raise ToolError(f"No staking data for: {', '.join(missing)}. Staking data covers: {', '.join(sorted(d.asset_id.unique()))}")
    start, end = ws.period("staking_daily", start, end, 90)
    d = d[d.asset_id.isin(ids) & d.date.between(start, end)].sort_values("date")
    first_raw, last_raw = d.groupby("asset_id").first(), d.groupby("asset_id").last()
    names = ["staked_share", "staking_reward_rate", "staking_inflation_rate", "staking_real_yield", "top5_validator_share"]
    only = [{"field": "staking_daily.asset_id", "op": "in", "value": list(ids)}]
    last = ws.metric(names, ["staking_daily.asset_id"], only, end, end)[0].set_index("asset_id")
    first = ws.metric(names, ["staking_daily.asset_id"], only, start, start)[0].set_index("asset_id")
    sl = ws.t["slashing_events"]
    sl = sl[sl.date.between(start, end)].groupby("asset_id").tokens_slashed.sum()
    tax = ws.taxonomy
    px = ws.t["asset_daily"]
    lst_rows = []
    for r in tax[tax.asset_class == "LIQUID_STAKING"].itertuples():
        if r.underlying not in ids:
            continue
        a = px[px.asset_id == r.asset_id].set_index("date").price_usd
        u = px[px.asset_id == r.underlying].set_index("date").price_usd
        ratio = (a / u).dropna()
        norm = ratio.loc[:start].tail(60).median()  # usual ratio before the period, which already includes accrued rewards
        lst_rows.append(dict(lst=r.asset_id, underlying=r.underlying, discount_now=ratio.loc[:end].iloc[-1] / norm - 1, worst_discount=(ratio.loc[start:end] / norm - 1).min()))
    lst = pd.DataFrame(lst_rows, columns=["lst", "underlying", "discount_now", "worst_discount"])
    out = pd.DataFrame(dict(staked_share=last.staked_share, staked_share_change=last.staked_share - first.staked_share, reward_rate=last.staking_reward_rate,
                            inflation_rate=last.staking_inflation_rate, real_yield=last.staking_real_yield,
                            validator_count=last_raw.validator_count, top5_validator_share=last.top5_validator_share,
                            top5_change=last.top5_validator_share - first.top5_validator_share, liquid_staking_share=last_raw.liquid_staking_share,
                            restaked_share=last_raw.restaked_share, restaked_change=last_raw.restaked_share - first_raw.restaked_share,
                            unstaking_queue_share=last_raw.unstaking_queue_share, unstaking_wait_days=last_raw.unstaking_wait_days,
                            wait_days_change=last_raw.unstaking_wait_days - first_raw.unstaking_wait_days,
                            tokens_slashed=sl.reindex(last.index).fillna(0)))
    out["flags"] = [
        "; ".join(f for f, c in [("top 5 validators above a third of stake", r.top5_validator_share > 1 / 3), ("validator concentration rising", r.top5_change > 0.03),
                                 ("slashing in the period", r.tokens_slashed > 0), ("restaked stake falling", r.restaked_change < -0.01),
                                 ("real yield below 1%", r.real_yield < 0.01),
                                 ("unstaking wait more than doubled", r.wait_days_change > 0 and r.unstaking_wait_days > 2 * (r.unstaking_wait_days - r.wait_days_change))] if c)
        for r in out.itertuples()]
    lid = ws.save("lst_discounts", lst, "Liquid staking token price against its coin, compared with its usual ratio in the 60 days before the period. Negative is a discount.",
                  params=dict(start=start, end=end))["result_id"]
    out.index.name = "asset_id"
    return ws.save("staking_overview", out.reset_index(), "Values on the last day; changes are in share points since the first day. From the semantic layer: " + ws.metric_definition("staked_share", "staking_real_yield", "top5_validator_share"),
                   notes=[f"Liquid staking token discounts: {lid}", "Reward rates exclude fees from transactions and MEV unless the vendor includes them.",
                          "A third of stake can stop most proof-of-stake chains from finalising blocks."], params=dict(start=start, end=end))
