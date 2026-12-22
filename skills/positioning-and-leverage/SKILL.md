---
name: positioning-and-leverage
description: Reads futures open interest, funding rates, basis and exchange-traded product flows to tell whether a move is real buying or leverage. Use for "is this rally real", "was that a liquidation", "how crowded is this trade" or ETF flow questions.
---
# Positioning and leverage

## Steps
1. `resolve_asset` for each asset. Positioning data covers the main coins only; if `positioning` says there is no futures data, say so.
2. `positioning` over the period (default last 7 days). This gives price change, open interest change, funding, basis, product flows and a reading.
3. Run `positioning` again over a longer window (90 days) to show whether leverage has been building.
4. `holder_concentration` over the last 30 days, to see whether coins moved to exchanges before the move.
5. If the question is about a fall, follow the macro-vs-crypto-move skill too, and combine the answers.
6. `make_chart` of the derivatives figures from `positioning` as a bar chart of open_interest_change by asset_id, when comparing several assets.

## How to read it
- Price down and open interest down sharply: positions were closed or liquidated. The fall may overstate selling by real holders.
- Price up with open interest and funding rising fast: a leverage-driven rally, which can reverse sharply.
- Price up with flat open interest and product inflows: spot buying, usually steadier.
- Funding above about 0.03% every 8 hours (roughly 30% a year) means longs are paying a lot to hold positions: crowded.
- Negative funding while products see inflows: futures traders bearish while longer-term buyers keep buying.

## Checks
- Say which way funding runs: positive means longs pay shorts.
- The reading is a rule of thumb; give the numbers behind it.
- No trading advice.
