---
name: blockchain-fundamentals
description: Compares blockchains on real usage (fees, active accounts, transactions, stablecoin supply, TVL) and sets that against their native coin price, to separate real growth from price hype. Use for "which chain is growing", "compare chain A and B" or "is this chain's rally backed by usage".
---
# Blockchain fundamentals

## Steps
1. `get_chain_metrics` with no chain_ids to see the blockchains we cover, then match the ones the user named. If a name is not there, say it is not covered and stop for it.
2. `resolve_asset` for each chain's native coin, to confirm the coin is covered before using its price.
3. `growth_compare` for the chains over the period (default last 180 days). This gives growth in fees, accounts, transactions, stablecoin supply and TVL, the native coin's price growth, and usage minus price.
4. `get_chain_metrics` for the same chains and period, then `make_chart` of fees_usd and of active_accounts with series chain_id and rebase true, so different sizes compare.
5. `returns_risk` for the native coins over the period, for volatility and drawdown alongside the usage figures.
6. `get_protocol_metrics` for protocols on each chain, to show which apps drive its TVL and fees. Name the top three per chain.
7. `get_incidents` for those protocols over the last two years, and `news_search` for the native coins over the last 30 days.
8. `get_asset_profile` for each chain's native coin, for quantum readiness: share of supply in exposed-key addresses and the migration plan.
9. If the user wants a write-up, follow the management-brief skill and cite the results above.

## Output
- One line per chain: growing on usage, growing on price only, or shrinking.
- A table: fee, account, transaction, stablecoin and TVL growth; native price growth; usage minus price.
- Charts of fees and active accounts, rebased to 100.
- Which protocols drive each chain, plus any incidents and recent news.
- Quantum readiness: exposed-key supply and migration plan.
- Caveats.

## How to read it
- Usage up and price flat or down: growth the price has not caught up with.
- Price up and usage flat or down: the rally is not backed by activity. Say so plainly, without calling it a forecast.
- Fees are the strongest usage signal, because users pay them. Accounts and transactions can be inflated by bots or airdrop farming.
- Layer 2 chains settle on another chain. Their growth can come from activity moving off that chain, so mention the chain they settle on.

## Checks
- Every number has a result_id. Growth figures are fractions: 0.25 is 25%.
- Addresses are not people. Say "active addresses", never "users".
- No buy or sell recommendation.
