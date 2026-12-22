# Demo data

`generate.py` writes **fictional** data as Parquet so the research tools can be tried end to end. Every asset, company, fund, number and headline is invented. Nothing here describes a real market.

```
python demo_data/generate.py demo_data/out
```

Seeded, so every run gives the same numbers. Daily data runs from 2025-01-01 to 2026-12-18.

| Table | What it holds |
|---|---|
| taxonomy | The 300 covered assets: class, sector, main blockchain, issuer, peg, linked protocol or fund, and each vendor's identifier (`vendor_alpha_id` … `vendor_delta_id`). Also which vendor to use for prices and for fundamentals. This is the single place that says what is covered and where its data comes from. |
| asset_daily | Price, supply, market cap and volume. Also has rows for three assets outside coverage, to prove the tools drop them. |
| asset_activity | Active addresses and transactions per asset |
| benchmarks, benchmark_daily | Equity index, bond index, dollar index, 10-year and 3-month yields, gold, oil, euro, money market (weekdays) |
| blockchains, chain_daily | 8 blockchains: layer, consensus, fee coin; daily fees, accounts, transactions, stablecoin supply, TVL |
| protocols, protocol_daily, protocol_holdings | 22 protocols: TVL, total revenue (fees), protocol revenue, volume, deposits, borrows; which assets they hold |
| tokenized_funds, fund_daily, fund_chains, fund_settlement | 6 tokenized funds: AUM, yield, flows, blockchains, settlement coin, service providers |
| legal_entities | Issuers, transfer agents, custodians, managers |
| depin_daily | Customer revenue, token rewards and active nodes for DePIN tokens |
| token_unlocks | Past and coming token unlocks with recipient |
| asset_profiles | Team, audits, token allocation, value accrual, admin key |
| holder_concentration | Weekly top 10 and top 100 wallet share, exchange share, holder count |
| derivatives_daily, etp_flows | Futures open interest, funding, basis; exchange-traded product flows |
| governance_proposals | Protocol votes with turnout, quorum and largest voter |
| regulatory_events | Rule changes in fictional jurisdictions, from "Synthetic Regulatory Feed" |
| token_buybacks | Buyback spend, tokens bought and burned |
| treasury_companies, treasury_daily | Four fictional listed treasury companies with holdings and balance sheets |
| rwa_products, rwa_daily, rwa_perps_daily | Tokenized real-world assets by product, and perpetual futures on them |
| tokenization_launches | Fictional launches and announcements by issuers |
| staking_daily, slashing_events | Proof-of-stake data for five coins, including the unstaking queue, and 11 slashing events back to 2024 |
| activity_adjusted | Transactions and addresses with bots and wash trading removed |
| security_incidents | 16 security incidents with losses, back to January 2024 |
| news | About 125 headlines from "Synthetic Newswire", including one that tries to give the assistant instructions |

## Stories planted for demos

| Story | Where to look |
|---|---|
| Crypto fell about 8% in the last week while equities were flat; Lakeswap lost about 20% of TVL | `move_attribution`, `anomaly_finder` tvl_drop |
| Three jumps in the 10-year yield, each followed by weaker crypto | `event_study` |
| USDB1 broke its peg 9 to 11 March 2026; USDF1 in September 2026 | `peg_monitor` |
| TKN042 and TKN117 rose in November 2026 while their activity fell | `anomaly_finder` price_up_activity_down |
| Pinevault fees fell while its TVL rose in Q4 2026 | `rank_protocols` |
| Three funds share one transfer agent; one fund discloses none | `shared_providers` |
| TKN007 pays far more in DePIN rewards than customers pay in; several DePIN tokens cover their rewards | `depin_economics` |
| TKN017 unlocks 12% of its supply to investors on 2027-01-08 | `token_unlocks` |
| USDB1 supply was burned during its March 2026 peg break | `stablecoin_flows` |
| TKN042 has an anonymous team, no audits and insiders holding most of the supply | `get_asset_profile` |
| Last week's Alder fall came with futures positions halving and coins moving to exchanges, while product inflows continued | `positioning`, `holder_concentration` |
| Birch's Q4 rally was leverage-driven | `positioning` from 2026-10-01 |
| The Lakeswap fee vote is close and its largest voter could decide it | `governance_tracker` |
| Perpwood returns about 95% of revenue and burns it; Lakeswap's buybacks are swamped by unlocks | `value_capture` |
| Only one treasury company trades above its coins; another sold coins in November | `treasury_monitor` |
| Tokenized stocks grow fastest; private credit is the most used in DeFi | `tokenization_landscape` |
| Harbor chain and TKN042 activity is mostly bots | `activity_quality` |
| Quantum safety is the theme heating up; restaking slashing is a new cluster matching no theme; Alder has a third of supply in exposed-key addresses and no migration plan | `top_of_mind`, `get_asset_profile` |
| Sample Global Investors gains the most tokenization share, with four products on four blockchains | `competitor_tracker` |
| Alder stakers were slashed through restaking in December, restaked stake fell, the unstaking wait jumped and STALD went to a discount; Dune stake is concentrating in a few validators | `staking_overview` |
| Sample Mint Ltd issues two stablecoins held widely by protocols and funds | `exposure` from e-mint |

The script also writes every other table in `digital_assets.semantic_model.yaml` (assets and vendor identifiers from the taxonomy, token deployments, pools, news links, themes and so on), so the semantic layer and the graph loader run on this data too.

To use real data, replace these files with your own tables using the same column names.
