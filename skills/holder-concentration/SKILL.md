---
name: holder-concentration
description: Checks how concentrated a token's holders are, whether large wallets are growing, and whether coins are moving onto exchanges. Use for whale questions, "who holds this", or concentration risk.
---
# Holder concentration

## Steps
1. `resolve_asset` for each token.
2. `holder_concentration` over the period (default last 90 days): share held by the top 10 and top 100 wallets, exchange share, holder count and changes.
3. `get_asset_profile` for the same tokens, to compare with the team and investor allocation at launch.
4. `token_unlocks` for the next 90 days, since unlocks to insiders raise concentration or exchange supply.
5. `get_prices` over the same period, then `make_chart` of price_usd, so changes in holders sit beside price.

## How to read it
- Top 10 above half of supply: a few holders can move the price, and governance votes may be decided by them.
- Exchange share rising: coins ready to sell. Falling: coins moving to long-term storage.
- Holder count rising with concentration flat: broadening ownership.

## Checks
- Large wallets include exchanges, custodians and contracts, not only individuals. Say so.
- Shares are of circulating supply, not total supply.
