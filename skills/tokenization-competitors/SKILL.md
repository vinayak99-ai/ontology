---
name: tokenization-competitors
description: Tracks what other asset managers and issuers are doing in tokenization - launches and announcements, market share and how it is shifting, which blockchains and categories each uses, and how they keep records and distribute. Use for "what are competitors doing in tokenization", "who is gaining share", or a competitive brief on tokenized funds.
---
# Tokenization competitors

Pairs with tokenization-landscape (the market as a whole) and tokenized-fund-landscape (fund details and service providers). This skill is about the players.

## Steps
1. `competitor_tracker` over the period (default last 180 days): value and share of tracked tokenized products by issuer, now and at the start, share change, growth, categories, blockchains and record keeping. Its notes name the launches result.
2. Read the launches result: every launch and announcement in the period, newest first.
3. `tokenization_landscape` by category over the same period, to show which categories competitors are moving into against where the market is growing.
4. `shared_providers` for transfer_agent and blockchain, to see which providers and chains competitors share.
5. `get_fund_data` for the tokenized funds, for yields and flows of the fund products.
6. `regulatory_tracker` for TOKENIZED_FUND over the period, since new rules often trigger launches.
7. `news_search` with query set to an issuer's name for the top movers, for links and context.
8. `make_chart` of the competitor_tracker result as a bar chart of share_change_points by issuer.

## Output
- Who gained and lost share, with values.
- Every launch and announcement in the period: issuer, product, category, blockchains, structure, status, how records are kept, how it is distributed.
- Patterns across competitors: categories they are entering, blockchains they are adding, distribution moves (DeFi collateral, exchange collateral).
- What changed since the last brief.

## How to read it
- Share gains from new launches differ from gains by growing existing products; say which.
- Several issuers adding the same blockchain or the same distribution route signals where the market is going.
- Announced products have no value yet: list them as pipeline, not share.

## Checks
- Share is of tracked products only; say so.
- Describe what competitors did; give no view on our own product strategy unless asked, and then as options, not a recommendation.
- Every number has a result_id.
