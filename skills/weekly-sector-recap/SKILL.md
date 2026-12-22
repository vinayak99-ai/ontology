---
name: weekly-sector-recap
description: Builds the weekly market recap across the covered universe: sector returns, leaders and laggards, macro backdrop, leverage, stablecoin flows, peg events, unlocks ahead, governance and regulation. Use for "weekly recap", "what happened this week" or a Monday note.
---
# Weekly sector recap

## Steps
1. `sector_summary` for the last 7 days: weighted return for the whole universe and each sector, with best and worst names.
2. `returns_risk` for the benchmarks eq_index, bond_index, dxy, ust10y and gold over the same week.
3. `positioning` for the main coins over the week.
4. `stablecoin_flows` for the week, by coin.
5. `peg_monitor` for the week.
6. `anomaly_finder` with kind tvl_drop for the week.
7. `token_unlocks` for the next 14 days with min_share 0.01.
8. `governance_tracker` with status active.
9. `regulatory_tracker` for the last 7 days.
10. `news_search` with include_market_news for the week.
11. `make_chart` of the sector_summary result as a bar chart of weighted_return by sector.
12. `write_report` following the management-brief skill.

## Report sections
1. The week in three lines.
2. Sectors: best and worst, with names.
3. Macro and positioning.
4. Flows and stability: stablecoins, pegs, large TVL moves.
5. Week ahead: unlocks, votes ending, rules pending.

## Checks
- Same period for every number, stated once at the top.
- Every number cites a result.
- No recommendations.
