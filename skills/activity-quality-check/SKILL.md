---
name: activity-quality-check
description: Checks how much of a token's or blockchain's activity is real, by comparing raw transactions and addresses with figures after bots, wash trading and spam are removed. Use before quoting any activity number, or for "is this usage real".
---
# Activity quality check

This is a shared check. Other skills that quote transactions, addresses or users should run it first.

## Steps
1. `resolve_asset` for named tokens, or `get_chain_metrics` to confirm named blockchains.
2. `activity_quality` with entity_type asset or chain over the period (default last 30 days): raw and adjusted transactions and addresses, organic share, reading.
3. Run `activity_quality` again for the previous period of equal length, to see whether quality is getting worse.
4. If a token's organic share is low, `anomaly_finder` with kind price_up_activity_down over the same period, and `holder_concentration`, since fake activity often comes with concentrated holders.
5. `make_chart` of the activity_quality result as a bar chart of organic_share_transactions by entity_id, when comparing several.

## Output
- Table: raw and adjusted figures, organic share, reading.
- Which numbers to quote: raw where most activity is organic, adjusted otherwise.
- Any change in quality between the two periods.

## How to read it
- Organic share below 40%: most activity is not real usage. Do not quote raw numbers at all.
- 40 to 60%: heavily inflated; quote adjusted figures and say so.
- Falling organic share while raw activity rises: growth is likely bots or incentives.

## Checks
- Always say whether a figure is raw or adjusted.
- Filters differ by vendor; name the method when the vendor gives one.
