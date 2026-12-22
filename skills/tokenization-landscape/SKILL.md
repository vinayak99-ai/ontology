---
name: tokenization-landscape
description: Maps the whole tokenized real-world asset market (treasuries, private credit, stocks, commodities, real estate, private equity) by category, issuer and blockchain, with growth, DeFi use and real-world asset perpetual futures. Use for RWA, tokenization market sizing, tokenized stocks or private credit questions.
---
# Tokenization landscape

Wider than the tokenized-fund-landscape skill, which covers fund details and service providers. Use both for a full tokenization picture.

## Steps
1. `tokenization_landscape` by category over the period (default last year): value, growth, share of total, DeFi use, and the total.
2. `tokenization_landscape` by issuer and by chain_id, to see who leads and where it lives.
3. The notes of step 1 name the perpetual futures result: report open interest by category beside the tokenized value.
4. `get_fund_data` for the tokenized funds, and `shared_providers` for transfer agents, when the question touches funds.
5. `regulatory_tracker` for TOKENIZED_FUND and STABLECOIN over the period.
6. `make_chart` of the category result as a bar chart of market_cap_usd by category.
7. `news_search` with include_market_news for the period.

## Output
- Headline: total tokenized value and growth.
- Table by category; then leaders by issuer and blockchain.
- Perpetual futures open interest against tokenized value.
- Rules that affect the market.

## How to read it
- Fast growth in a small category matters less than steady growth in a large one; give both size and growth.
- Low DeFi use means tokens are mostly held, not used as collateral or traded on-chain.
- Perpetual futures larger than tokenized value: traders want price exposure more than ownership.

## Checks
- Perpetuals give price exposure only, with no claim on the asset. Never add them to tokenized value.
- Every number has a result_id.
