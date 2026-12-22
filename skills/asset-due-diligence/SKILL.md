---
name: asset-due-diligence
description: Produces a standard due diligence write-up on one token, covering team, audits, token allocation, value to holders, usage, holders, liquidity, unlocks, governance, regulation and news, with red flags. Use for "review this token", "should we add it to coverage", or an asset deep dive.
---
# Asset due diligence

The output is a checklist an analyst can sign off. It never says whether to buy or add the asset; it lays out the facts and red flags for the committee.

## Steps
1. `resolve_asset` for the token. If it is not covered, say so: the write-up can only use covered data, so ask whether to request coverage instead.
2. `get_asset_profile` for team, audits, allocation, value accrual, admin key, governance and red flags.
3. `returns_risk` over the last year for return, volatility and drawdown, with eq_index as a benchmark.
4. `get_prices` over the last 90 days for market cap and average daily volume (liquidity).
5. `get_asset_activity` over the last 180 days for usage. If the token belongs to a protocol, also `get_protocol_metrics` for that protocol, and `get_incidents` for its security history.
6. `holder_concentration` over the last 90 days.
7. `token_unlocks` for the next 180 days.
8. `governance_tracker` for its protocol, if it has one.
9. `regulatory_tracker` for its asset class over the last 120 days.
10. `news_search` for the last 30 days.
11. `write_report` using the sections below, citing each result.

## Report sections
1. Summary: what the token is and the main red flags, in three lines.
2. Team and security: team public or not, audits, admin key, incidents, and quantum exposure (share of supply in exposed-key addresses, migration plan).
3. Token design: allocation, supply cap, how value reaches holders.
4. Usage and fundamentals.
5. Market: return, volatility, drawdown, liquidity.
6. Holders and supply: concentration, coming unlocks.
7. Governance and regulation.
8. Open questions for the analyst: what the data could not answer.

## Checks
- Every red flag from the profile appears in the summary.
- Missing data is listed under open questions, not skipped.
- No recommendation to buy, sell or add to coverage.
