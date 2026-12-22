---
name: protocol-fundamentals
description: Ranks protocols on fees or revenue per dollar of TVL and flags weak or improving usage. Use for "which protocols earn the most for their size" or "fees falling while TVL rises".
---
# Protocol fundamentals

## Steps
1. If a sector is named, check it against `get_protocol_metrics` sectors.
2. `rank_protocols` with numerator total_revenue_usd (fees users pay) or protocol_revenue_usd (the part the protocol keeps) and denominator tvl_usd over the period (default last 90 days).
3. From that result, list every row with a flag: these earned less while holding more.
4. For the top 3 and every flagged protocol, `get_protocol_metrics` and `make_chart` of tvl_usd and total_revenue_usd.
5. `get_incidents` for the same protocols over the last two years.

## Output
A ranked table, the flagged protocols with a sentence each, incidents if any.

## Checks
TVL can include assets outside our coverage; say so. Ratios are annualised.
