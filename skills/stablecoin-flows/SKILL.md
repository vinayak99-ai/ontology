---
name: stablecoin-flows
description: Tracks stablecoin minting and burning by coin and by blockchain, as a measure of dollars entering or leaving crypto. Use for "where is money flowing", stablecoin supply growth, or liquidity on a chain.
---
# Stablecoin flows

Stablecoins are minted when dollars come in and burned when they leave, so supply change is one of the clearest measures of new money in crypto.

## Steps
1. `stablecoin_flows` with by coin over the period (default last 30 days). This gives net minting or burning per coin and the total.
2. `stablecoin_flows` with by chain over the same period, to see which blockchains gained or lost stablecoins.
3. `get_prices` for the stablecoins over the period, then `make_chart` of circulating_supply with series asset_id and rebase true.
4. `peg_monitor` over the same period, because large burns often come with peg stress.
5. `returns_risk` for the main native coins over the period, to set flows beside prices.
6. `news_search` for any coin with a large burn or a peg event.

## Output
- Headline: total net minting or burning in dollars over the period.
- Table by coin and table by chain, largest change first.
- Any peg events, and news for coins with large moves.

## How to read it
- Net minting across coins: new money coming in, often ahead of or alongside rising prices.
- Supply moving from one chain to another: activity shifting, not new money.
- A sharp burn in one coin with a peg break: holders leaving that coin, which may move to other coins rather than out of crypto.

## Checks
- Every number has a result_id.
- Non-dollar coins are converted at the period-end price; say so if they matter.
- Supply change is not the same as trading flows. Do not call it buying.
