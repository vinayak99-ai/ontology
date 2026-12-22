---
name: staking
description: Assesses staking on proof-of-stake coins - share staked, real yield after inflation, validator concentration, liquid staking tokens and their discounts, restaking and slashing. Use for staking yield, "is staking safe", validator risk, liquid staking or restaking questions, or staking inside exchange-traded products.
---
# Staking

## Steps
1. `resolve_asset` for each coin. `staking_overview` says which coins have staking data; if one is missing, say so.
2. `staking_overview` over the period (default last 90 days): share staked and change, reward rate, inflation, real yield, validators, top 5 share and change, liquid staking share, restaked share and change, unstaking queue and wait in days, tokens slashed, flags. Its notes name the liquid staking token discounts result.
3. Read the discounts result: each liquid staking token's price against its coin, now and at its worst in the period.
4. `get_prices` for the liquid staking tokens and their coins over the period, then `make_chart` of price_usd with series asset_id and rebase true, to show any break.
5. `holder_concentration` for the liquid staking tokens, since a few large holders can force a discount when they exit.
6. `exposure` from each liquid staking token, to see which protocols hold it as collateral.
7. `positioning` for the coins, where exchange-traded products that stake are a factor.
8. `news_search` for the coins and liquid staking tokens over the last 30 days, and `top_of_mind` to see whether staking or restaking stories are rising.

## Output
- Table per coin: staked share, reward rate, inflation, real yield, validators, top 5 share, liquid staking and restaked shares, slashing, flags.
- Liquid staking token discounts, and who holds them as collateral.
- One line per coin on the main staking risk.

## How to read it
- Real yield is what stakers gain against all holders. A high reward rate with high inflation mostly offsets dilution.
- Top 5 validators above a third of stake: a few operators could halt the chain. Rising concentration matters even below that line.
- A liquid staking token below its usual ratio to its coin: holders are exiting faster than the queue to unstake allows. Check the unstaking wait: a wait that has jumped explains the discount. Lending protocols holding it as collateral may face liquidations.
- Restaking adds a second layer of slashing risk. Falling restaked share after slashing shows stakers pulling back.
- High staked share means less coin is free to trade.

## Checks
- Every number has a result_id. Rates are fractions per year.
- Say whether reward rates include transaction fees.
- Staking rules for funds depend on the jurisdiction; point to regulatory-watch when that is the question.
