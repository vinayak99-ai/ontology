"""Calculators: tested formulas, so the LLM never does arithmetic itself."""
import numpy as np
import pandas as pd

from .store import ToolError


def _series(ws, asset_ids, benchmark_ids, start, end):
    """Wide table of daily values on weekdays, one column per asset or benchmark."""
    cols = {}
    if asset_ids:
        ws.require_assets(asset_ids)
        d = ws.t["asset_daily"]
        d = d[d.asset_id.isin(asset_ids) & d.date.between(start, end)]
        cols.update({k: g.set_index("date").price_usd for k, g in d.groupby("asset_id")})
    if benchmark_ids:
        ws.require(benchmark_ids, ws.t["benchmarks"].benchmark_id, "benchmark_id")
        d = ws.t["benchmark_daily"]
        d = d[d.benchmark_id.isin(benchmark_ids) & d.date.between(start, end)]
        cols.update({k: g.set_index("date").value for k, g in d.groupby("benchmark_id")})
    wide = pd.DataFrame(cols)
    if benchmark_ids:
        wide = wide[wide.index.dayofweek < 5]
    return wide.sort_index()


def _returns(wide):
    """Daily returns. Yields change in percentage points, not percent."""
    out = wide.pct_change(fill_method=None)
    for c in wide.columns:
        if c in ("ust10y", "ust3m"):
            out[c] = wide[c].diff()
    return out.iloc[1:]


def returns_risk(ws, asset_ids: list[str] | None = None, benchmark_ids: list[str] | None = None, start: str | None = None, end: str | None = None) -> dict:
    """Total return, annualised volatility and maximum drawdown for assets and benchmarks over a period."""
    if not asset_ids and not benchmark_ids:
        raise ToolError("Give asset_ids, benchmark_ids or both.")
    start, end = ws.period("asset_daily", start, end, 365)
    rows = []
    for ids, kind in [(asset_ids, "asset"), (benchmark_ids, "benchmark")]:
        if not ids:
            continue
        wide = _series(ws, ids if kind == "asset" else None, ids if kind == "benchmark" else None, start, end)
        days_a_year = 365 if kind == "asset" else 252
        for c in wide:
            s = wide[c].dropna()
            if c in ("ust10y", "ust3m"):
                rows.append(dict(series=c, kind=kind, start_value=s.iloc[0], end_value=s.iloc[-1], change_pct_points=s.iloc[-1] - s.iloc[0]))
                continue
            r = s.pct_change().dropna()
            rows.append(dict(series=c, kind=kind, start_value=s.iloc[0], end_value=s.iloc[-1], total_return=s.iloc[-1] / s.iloc[0] - 1,
                             annual_volatility=r.std() * np.sqrt(days_a_year), max_drawdown=(s / s.cummax() - 1).min()))
    return ws.save("returns_risk", pd.DataFrame(rows), "Returns and drawdowns are fractions: 0.05 is 5%. Yields show change in percentage points.",
                   params=dict(start=start, end=end))


def correlation(ws, asset_ids: list[str], benchmark_ids: list[str], start: str | None = None, end: str | None = None, window_days: int = 90) -> dict:
    """Correlation of daily returns between each asset and each benchmark over the period, plus the rolling value now and one window earlier."""
    start, end = ws.period("asset_daily", start, end, 365)
    wide = _series(ws, asset_ids, benchmark_ids, start - pd.Timedelta(days=int(window_days * 2.2)), end)
    r = _returns(wide)
    win = max(20, int(window_days * 5 / 7))
    rows, rolling = [], []
    for a in asset_ids:
        for b in benchmark_ids:
            roll = r[a].rolling(win).corr(r[b])
            inside = r.loc[start:end]
            earlier = roll.loc[:end - pd.Timedelta(days=window_days)]
            rows.append(dict(asset_id=a, benchmark_id=b, correlation_period=inside[a].corr(inside[b]), rolling_now=roll.iloc[-1],
                             rolling_one_window_ago=earlier.iloc[-1] if len(earlier) else np.nan))
            rolling.append(pd.DataFrame(dict(asset_id=a, benchmark_id=b, date=roll.loc[start:end].index, rolling_correlation=roll.loc[start:end].values)))
    df = pd.DataFrame(rows)
    df["change"] = df.rolling_now - df.rolling_one_window_ago
    roll_id = ws.save("correlation_rolling", pd.concat(rolling), f"Rolling {window_days}-day correlation of daily returns.", params=dict(start=start, end=end))["result_id"]
    return ws.save("correlation", df, "Correlation of weekday daily returns, from -1 to 1. Yield series use daily changes.",
                   notes=[f"Rolling series for charts: {roll_id}", "Correlation is not causation."], params=dict(start=start, end=end, window_days=window_days))


def move_attribution(ws, asset_id: str, start: str, end: str, benchmark_ids: list[str] | None = None, fit_days: int = 180) -> dict:
    """Splits an asset's move over a period into the part explained by market factors and the part specific to the asset."""
    benchmark_ids = benchmark_ids or ["eq_index", "dxy", "ust10y"]
    start, end = ws.period("asset_daily", start, end)
    wide = _series(ws, [asset_id], benchmark_ids, start - pd.Timedelta(days=int(fit_days * 1.5)), end)
    r = _returns(wide).dropna()
    fit, window = r.loc[:start - pd.Timedelta(days=1)].tail(int(fit_days * 5 / 7)), r.loc[start:end]
    if len(fit) < 60 or window.empty:
        raise ToolError("Not enough history for this period.")
    x = np.column_stack([np.ones(len(fit)), fit[benchmark_ids].values])
    beta, *_ = np.linalg.lstsq(x, fit[asset_id].values, rcond=None)
    pred_fit = x @ beta
    r2 = 1 - ((fit[asset_id] - pred_fit) ** 2).sum() / ((fit[asset_id] - fit[asset_id].mean()) ** 2).sum()
    explained = float((window[benchmark_ids].values @ beta[1:]).sum())
    prices = ws.t["asset_daily"]
    p = prices[(prices.asset_id == asset_id) & prices.date.between(start - pd.Timedelta(days=1), end)].set_index("date").price_usd
    actual = p.iloc[-1] / p.iloc[0] - 1
    rows = [dict(component="actual move", value=actual), dict(component="explained by markets", value=explained),
            dict(component="specific to the asset", value=actual - explained)]
    rows += [dict(component=f"sensitivity to {b}", value=beta[i + 1]) for i, b in enumerate(benchmark_ids)]
    share = abs(actual - explained) / (abs(actual - explained) + abs(explained)) if actual else np.nan
    verdict = "mostly specific to the asset" if share > 0.6 else "mostly market-driven" if share < 0.4 else "mixed"
    return ws.save("move_attribution", pd.DataFrame(rows), "Moves are fractions. The model is fitted on the period before the move, so it does not see the move itself.",
                   notes=[f"Model fit R-squared {r2:.2f}: a low value means market factors explain little on any day."],
                   params=dict(asset_id=asset_id, start=start, end=end, benchmark_ids=benchmark_ids), summary=dict(verdict=verdict, fit_r_squared=r2))


def event_study(ws, asset_ids: list[str], trigger_benchmark: str = "ust10y", trigger_change: float = 0.25, trigger_days: int = 5,
                horizon_days: int = 30, start: str | None = None, end: str | None = None) -> dict:
    """Finds times a benchmark moved by at least trigger_change within trigger_days, then measures each asset over the next horizon_days."""
    start, end = ws.period("asset_daily", start, end, 730)
    ws.require_assets(asset_ids)
    b = _series(ws, None, [trigger_benchmark], start, end)[trigger_benchmark]
    move = b - b.shift(trigger_days)
    hits = move[(move >= trigger_change) if trigger_change > 0 else (move <= trigger_change)]
    events, last = [], None
    for day in hits.index:
        if last is None or (day - last).days > horizon_days:
            events.append(day)
            last = day
    px = ws.t["asset_daily"]
    rows = []
    for day in events:
        for a in asset_ids:
            s = px[px.asset_id == a].set_index("date").price_usd
            after = s.loc[day:day + pd.Timedelta(days=horizon_days)]
            if len(after) > horizon_days // 2:
                rows.append(dict(event_date=day, trigger_move=move.loc[day], asset_id=a, return_after=after.iloc[-1] / after.iloc[0] - 1))
    df = pd.DataFrame(rows)
    summary = df.groupby("asset_id").return_after.agg(["mean", "count"]).reset_index().rename(columns={"mean": "average_return_after", "count": "events"}).to_dict("records") if len(df) else []
    return ws.save("event_study", df, f"Return over {horizon_days} days after {trigger_benchmark} moved {trigger_change:+} within {trigger_days} weekdays. Yields in percentage points.",
                   notes=["Few events means a weak pattern. Do not present it as a rule."], params=dict(start=start, end=end), summary=dict(by_asset=summary, events=len(events)))


def portfolio_blend(ws, crypto_weights: dict[str, float], crypto_share: float = 0.03, start: str | None = None, end: str | None = None) -> dict:
    """Compares a 60/40 equity and bond index portfolio with one that moves crypto_share into a crypto basket, rebalanced daily."""
    if not 0 < crypto_share <= 0.2:
        raise ToolError("crypto_share must be between 0 and 0.2.")
    total = sum(crypto_weights.values())
    weights = {k: v / total for k, v in crypto_weights.items()}
    start, end = ws.period("asset_daily", start, end, 365)
    wide = _series(ws, list(weights), ["eq_index", "bond_index"], start, end).ffill().dropna()
    r = wide.pct_change().dropna()
    base = 0.6 * r.eq_index + 0.4 * r.bond_index
    basket = sum(r[k] * w for k, w in weights.items())
    blend = (1 - crypto_share) * base + crypto_share * basket
    selloff = r.eq_index.rolling(10).sum() < -0.03
    rows = []
    for name, s in [("60/40", base), (f"60/40 with {crypto_share:.0%} crypto", blend)]:
        level = (1 + s).cumprod()
        rows.append(dict(portfolio=name, total_return=level.iloc[-1] - 1, annual_volatility=s.std() * np.sqrt(252),
                         max_drawdown=(level / level.cummax() - 1).min(), average_daily_return_in_equity_selloffs=s[selloff].mean(), selloff_days=int(selloff.sum())))
    return ws.save("portfolio_blend", pd.DataFrame(rows), "Fractions. Equity sell-off days are when the equity index fell more than 3% over 10 weekdays.",
                   notes=["Backward-looking illustration on past data, not a recommendation."], params=dict(start=start, end=end, crypto_weights=weights, crypto_share=crypto_share))


def rank_protocols(ws, numerator: str = "total_revenue_usd", denominator: str = "tvl_usd", sector: str | None = None, start: str | None = None, end: str | None = None, top: int = 20) -> dict:
    """Ranks protocols by revenue per dollar of TVL, annualised: numerator total_revenue_usd (fees users pay) or protocol_revenue_usd (the part kept). Flags protocols whose numerator fell while TVL rose against the previous period of equal length. The ratio comes from the semantic layer."""
    ratio = {"total_revenue_usd": ("fees_to_tvl", "total_revenue"), "protocol_revenue_usd": ("protocol_revenue_to_tvl", "protocol_revenue")}
    ws.require([numerator], ratio, "numerator")
    ws.require([denominator], ["tvl_usd"], "denominator")
    start, end = ws.period("protocol_daily", start, end, 90)
    length = end - start
    by = ["protocols.protocol_id", "protocols.protocol_name", "protocols.sector"]
    filters = [{"field": "protocols.sector", "op": "=", "value": ws.require(sector, ws.t["protocols"].sector, "sector")[0]}] if sector else []
    ratio_metric, total_metric = ratio[numerator]
    names = [ratio_metric, total_metric, "avg_tvl"]
    now, answer = ws.metric(names, by, filters, start, end)
    before, _ = ws.metric(names, by, filters, start - length - pd.Timedelta(days=1), start - pd.Timedelta(days=1))
    out = now.merge(before[["protocol_id", total_metric, "avg_tvl"]], on="protocol_id", how="left", suffixes=("", "_before"))
    out = out.assign(ratio_annualised=out[ratio_metric], numerator_change=out[total_metric] / out[total_metric + "_before"] - 1,
                     denominator_change=out.avg_tvl / out.avg_tvl_before - 1)
    out["flag"] = np.where((out.numerator_change < 0) & (out.denominator_change > 0), f"{numerator} fell while {denominator} rose", "")
    out = out[["protocol_id", "protocol_name", "sector", "ratio_annualised", "numerator_change", "denominator_change", "flag"]]
    out = out.sort_values("ratio_annualised", ascending=False).head(top).reset_index(drop=True)
    return ws.save("rank_protocols", out, ws.metric_definition(ratio_metric) + " Changes compare totals and average TVL with the previous period of equal length.",
                   source="Semantic layer over fictional demo data", notes=answer["notes"], params=dict(start=start, end=end, numerator=numerator, denominator=denominator))


def growth_compare(ws, chain_ids: list[str], start: str | None = None, end: str | None = None) -> dict:
    """Compares blockchains on growth in usage (fees, accounts, transactions, stablecoins, TVL) against growth in their native coin price."""
    ws.require(chain_ids, ws.t["blockchains"].chain_id, "chain_id")
    start, end = ws.period("chain_daily", start, end, 180)
    d = ws.t["chain_daily"]
    d = d[d.chain_id.isin(chain_ids)]
    first, last = d[d.date.between(start, start + pd.Timedelta(days=6))], d[d.date.between(end - pd.Timedelta(days=6), end)]
    metrics = ["fees_usd", "active_accounts", "transactions", "stablecoin_supply_usd", "tvl_usd"]
    g = (last.groupby("chain_id")[metrics].mean() / first.groupby("chain_id")[metrics].mean() - 1).add_suffix("_growth")
    native = ws.t["blockchains"].set_index("chain_id").fee_asset_id
    px = ws.t["asset_daily"].set_index(["asset_id", "date"]).price_usd
    g["native_price_growth"] = [px.loc[(native[c], end)] / px.loc[(native[c], start)] - 1 for c in g.index]
    g["usage_growth_average"] = g[[m + "_growth" for m in metrics[:3]]].mean(axis=1)
    g["usage_minus_price"] = g.usage_growth_average - g.native_price_growth
    return ws.save("growth_compare", g.reset_index().sort_values("usage_growth_average", ascending=False),
                   "Growth compares the average of the first and last 7 days. usage_growth_average averages fees, accounts and transactions.",
                   params=dict(start=start, end=end))
