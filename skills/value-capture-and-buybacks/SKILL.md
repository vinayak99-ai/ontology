---
name: value-capture-and-buybacks
description: Judges whether a protocol's revenue actually reaches its token holders through buybacks and burns, against new supply from unlocks, and sets price-to-fees and price-to-revenue multiples. Use for buybacks, token value capture, "is this token cheap", or comparing protocol tokens like stocks.
---
# Value capture and buybacks

## Steps
1. `resolve_asset` for each token; it must be the governance token of a protocol.
2. `value_capture` over the period (default last 90 days): fees, revenue, buybacks, share of revenue returned, burns, unlocks now and over the next 90 days, net supply change, price-to-fees and price-to-revenue.
3. `get_protocol_metrics` for those protocols over the last 180 days, then `make_chart` of protocol_revenue_usd, to see whether the revenue paying for buybacks is rising or falling.
4. `activity_quality` for the tokens, so multiples are not built on inflated usage.
5. `token_unlocks` for the next 180 days, for unlocks beyond the 90 days in step 2.
6. `governance_tracker` for the protocols, since buybacks are often set or changed by vote.
7. `news_search` for the tokens over the last 30 days.

## Output
- Table: share of revenue returned, buybacks, burns, unlocks, net supply change, price-to-fees, price-to-revenue.
- One line per token: does the token capture value, and is that outweighed by new supply?
- Revenue trend and any vote that could change the programme.

## How to read it
- High share returned and burned, falling supply: holders capture the protocol's earnings.
- Buybacks smaller than unlocks: supply still grows; the buyback mostly offsets dilution.
- Tokens bought but not burned sit in a treasury and can be sold later.
- Buybacks paid from trading fees shrink when markets are quiet, so look at the revenue trend.
- Compare multiples within a sector, not across sectors.

## Checks
- Every number has a result_id. Multiples use the last day's market cap and annualised revenue.
- Say "a buyback does not make an unsustainable protocol sustainable" when revenue is falling.
- No buy or sell recommendation.
