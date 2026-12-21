"""Detection tools: find the events worth looking at."""
import numpy as np
import pandas as pd

from .store import ToolError


def peg_monitor(ws, asset_ids: list[str] | None = None, threshold_bps: float = 50, start: str | None = None, end: str | None = None) -> dict:
    """Finds days when stablecoins closed at least threshold_bps away from their peg, grouped into events."""
    stables = ws.taxonomy[ws.taxonomy.asset_class == "STABLECOIN"].asset_id
    ids = ws.require_assets(asset_ids) if asset_ids else list(stables)
    not_stable = set(ids) - set(stables)
    if not_stable:
        raise ToolError(f"Not stablecoins: {', '.join(sorted(not_stable))}")
    start, end = ws.period("asset_daily", start, end, 365)
    d = ws.t["asset_daily"]
    d = d[d.asset_id.isin(ids) & d.date.between(start, end)].sort_values(["asset_id", "date"]).copy()
    d["deviation_bps"] = (d.price_usd / d.peg_reference_usd - 1) * 1e4
    rows = []
    for a, g in d.groupby("asset_id"):
        off = g.deviation_bps.abs() >= threshold_bps
        run = (off != off.shift()).cumsum()
        for _, e in g[off].groupby(run[off]):
            worst = e.loc[e.deviation_bps.abs().idxmax()]
            rows.append(dict(asset_id=a, start_date=e.date.min(), end_date=e.date.max(), days=len(e), worst_deviation_bps=worst.deviation_bps, worst_date=worst.date))
    df = pd.DataFrame(rows, columns=["asset_id", "start_date", "end_date", "days", "worst_deviation_bps", "worst_date"])
    return ws.save("peg_monitor", df.sort_values("start_date") if len(df) else df, f"Events where the daily close was at least {threshold_bps} basis points from the peg. Moves within a day are not seen.",
                   params=dict(start=start, end=end, threshold_bps=threshold_bps), summary=dict(assets_checked=len(ids), events=len(df)))


def anomaly_finder(ws, kind: str = "price_up_activity_down", start: str | None = None, end: str | None = None, price_change: float = 0.2, activity_change: float = -0.2, tvl_change: float = -0.1) -> dict:
    """kind = price_up_activity_down: assets whose price rose by price_change while active addresses fell by activity_change. kind = tvl_drop: protocols whose TVL fell by tvl_change over the period."""
    start, end = ws.period("asset_daily", start, end, 30)
    if kind == "price_up_activity_down":
        px, act = ws.t["asset_daily"], ws.t["asset_activity"]
        a0, a1 = act[act.date.between(start, start + pd.Timedelta(days=6))].groupby("asset_id").active_addresses.mean(), act[act.date.between(end - pd.Timedelta(days=6), end)].groupby("asset_id").active_addresses.mean()
        p0, p1 = (px[px.date == start].set_index("asset_id").price_usd, px[px.date == end].set_index("asset_id").price_usd)
        df = pd.DataFrame(dict(price_change=p1 / p0 - 1, activity_change=a1 / a0 - 1)).dropna()
        df = df[(df.price_change >= price_change) & (df.activity_change <= activity_change)].sort_values("price_change", ascending=False)
        definition = "Price change from first to last day; activity change compares the average of the first and last 7 days."
    elif kind == "tvl_drop":
        d = ws.t["protocol_daily"]
        t0, t1 = d[d.date == start].set_index("protocol_id").tvl_usd, d[d.date == end].set_index("protocol_id").tvl_usd
        df = pd.DataFrame(dict(tvl_start=t0, tvl_end=t1, tvl_change=t1 / t0 - 1))
        df = df[df.tvl_change <= tvl_change].sort_values("tvl_change")
        definition = "TVL change from the first to the last day."
    else:
        raise ToolError("kind must be price_up_activity_down or tvl_drop")
    df = df.reset_index().rename(columns={"index": "id"})
    return ws.save("anomaly_finder", df, definition, notes=["A flag is a reason to look, not a conclusion."], params=dict(kind=kind, start=start, end=end))
