---
name: exposure-scenario
description: Traces what is connected to an issuer, stablecoin or blockchain and how much money sits on each link. Use for "if X has a problem, what is exposed?"
---
# Exposure scenario

## Steps
1. Identify the start. Issuers have entity ids (for example e-mint); for a named stablecoin use `resolve_asset`, then its issuer if the user asks about the issuer.
2. `exposure` from that start on the latest date.
3. `list_assets` with asset_class STABLECOIN to show the issuer's coins in context if needed.
4. `news_search` for the issuer's coins over the last 30 days.
5. `make_chart` of the exposure result as a bar chart of amount_usd by target_name for step 2 rows.

## Output
- What the issuer issues and the market cap of each.
- Protocols holding those coins, with amounts, largest first.
- Funds that settle in those coins, with AUM, noting that AUM is not all at risk.
- Recent news.

## Checks
Never add amounts of different kinds together (`amount_means`). This shows connections, not predicted losses.
