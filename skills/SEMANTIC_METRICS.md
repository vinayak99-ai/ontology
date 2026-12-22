# Where each tool's numbers come from

A number with a definition (TVL, fees, market cap, staked share, tokenized value) is defined once, in `digital_assets.semantic_model.yaml`. Tools ask for it through one method, `Workspace.metric` in `tools/research/store.py`, and do only the maths the semantic layer cannot: rankings, flags, correlations, event studies, combining two tables. If the engine under the semantic layer changes, only that method changes.

`skills/skill_map.yaml` lists the semantic metrics each tool uses. A test fails if a tool listed in `SEMANTIC` (in `tools/research/registry.py`) reads the table behind one of its metrics directly, unless the reason is written down there.

## Status of all 40 tools

| Status | Tools |
|---|---|
| **On the semantic layer** (7) | rank_protocols, value_capture, tokenization_landscape, competitor_tracker, shared_providers, depin_economics, staking_overview |
| **To move next** (7): work out defined numbers themselves | growth_compare (chain_fees, chain_daily_active_accounts, chain_stablecoin_supply), stablecoin_flows (stablecoin supply), sector_summary (market_cap weights), treasury_monitor (holdings, debt; needs new metrics), activity_quality (activity_organic_share), holder_concentration (top10_holder_share), positioning (open_interest, avg_funding_rate, etp_net_flows) |
| **Return raw rows** (15): no defined number to move | resolve_asset, list_assets, get_prices, get_benchmarks, get_chain_metrics, get_protocol_metrics, get_asset_activity, get_fund_data, get_incidents, news_search, governance_tracker, regulatory_tracker, get_asset_profile, token_unlocks, past_unlock_moves |
| **Tool-only maths** (11) | returns_risk, correlation, move_attribution, event_study, portfolio_blend, peg_monitor, anomaly_finder, exposure, top_of_mind, make_chart, write_report |

## Rules every metric carries

- **Unit** (`extended_metadata.unit`): usd, fraction, count, tokens or basis points.
- **How it rolls up over time** (`ai_context.over_time`): sum (fees, flows), period_end (TVL, market cap: one date only), average, or maximum.
- **Ratios are total over total.** `fees_to_tvl` grouped by sector is the sector's fees divided by the sector's TVL, not an average of protocol ratios. On the demo data the Yield sector is 1.98% done this way and 2.45% if protocol ratios are averaged.
- **Coverage and dates** are applied by the semantic layer for every table: rows about assets outside the taxonomy never count, and period-end metrics use the last date with data.

## Check

Moving the seven tools changed no result on the demo data: every number matched the old tool output to within floating-point rounding (largest difference 4e-14).
