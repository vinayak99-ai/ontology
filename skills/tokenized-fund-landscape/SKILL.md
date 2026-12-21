---
name: tokenized-fund-landscape
description: Describes tokenized fund growth, yields against Treasury bills, and which funds share transfer agents, custodians or blockchains. Use for tokenized fund or RWA landscape questions.
---
# Tokenized fund landscape

## Steps
1. `get_fund_data` for all funds over the period.
2. `make_chart` of aum_usd by fund_id.
3. `get_benchmarks` for ust3m over the same period to compare with net_yield_7d.
4. `shared_providers` for transfer_agent, custodian and blockchain.
5. Report any fund with no disclosed provider.

## Output
Growth by fund, yield gap to T-bills, and concentration: which providers serve the most AUM.

## Checks
net_yield_7d is a fraction; ust3m is in percent. Convert in words, not by recalculating.
