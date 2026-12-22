---
name: depin-economics
description: Judges DePIN (decentralized physical infrastructure) networks on whether paying customers, not token rewards, sustain them. Use for DePIN, "is this network's revenue real", or comparing hardware, storage, wireless or compute networks.
---
# DePIN economics

DePIN networks pay people in tokens to run real hardware: wireless hotspots, storage, GPUs, sensors. The key question is whether customers pay more than the network hands out in rewards.

## Steps
1. `list_assets` with sector DePIN, or `resolve_asset` for the named tokens. Stop for any that are not covered.
2. `depin_economics` for those tokens over the period (default last 90 days). This gives customer revenue, the dollar value of token rewards, revenue to rewards, revenue growth and node growth against the previous period.
3. `get_asset_activity` for the same tokens and period, to see whether on-chain use follows the node count.
4. `returns_risk` for the tokens over the period, so price moves sit beside the economics.
5. `token_unlocks` for the same tokens over the next 90 days. Large unlocks add supply on top of rewards.
6. `news_search` for the tokens over the last 30 days.
7. Optional: `make_chart` of the depin_economics result as a bar chart of revenue_to_rewards by asset_id.

## Output
- Ranked table: revenue, rewards in dollars, revenue to rewards, revenue growth, node growth.
- One line per network using the reading: revenue covers rewards, rewards well above revenue, or rewards far above revenue.
- Price and unlock context, and recent news.

## How to read it
- Revenue to rewards below 1: the network pays out more in tokens than customers pay in. Growth may be subsidised.
- Nodes growing while revenue is flat: supply of hardware is outrunning demand.
- Revenue growing faster than rewards: the network is moving towards paying for itself.
- Rewards are valued at each day's price, so a falling token price lowers the cost of rewards without any change in the network.

## Checks
- Every number has a result_id.
- Revenue is what customers paid, before operator costs. Do not call it profit.
- If depin_economics has no data for a token, say so rather than estimating.
