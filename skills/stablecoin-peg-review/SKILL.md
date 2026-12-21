---
name: stablecoin-peg-review
description: Finds times stablecoins closed away from their peg, how deep and how long, with news from those days. Use for depeg, peg stability or stablecoin risk questions.
---
# Stablecoin peg review

## Steps
1. `list_assets` with asset_class STABLECOIN (or `resolve_asset` for named ones).
2. `peg_monitor` with threshold_bps (default 50) over the period (default one year).
3. For each event, `news_search` for that asset from 2 days before to 3 days after.
4. `get_prices` for affected assets over the event window to show supply change.

## Output
A table of events: asset, dates, days, worst deviation in basis points, and matched news with links.

## Checks
Daily closes miss moves within a day; say so. Non-dollar pegs are measured against their own reference.
