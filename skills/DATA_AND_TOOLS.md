# Data and tools each skill needs

Every table here is a dataset in `digital_assets.semantic_model.yaml`, and the ontology says what each one describes. `skill_map.yaml` is generated from the code and lists, for every skill, its tools, tables, semantic metrics and ontology concepts; use it when this page and the code disagree.

Every tool below exists and is tested on fictional demo data (`demo_data/generate.py`). To go live, each data set needs a real source with the same columns. The source types are described generically; pick vendors that cover the 300 assets in the taxonomy.

## Data sets

| Data set (table) | What it holds | Real source type needed | Refresh |
|---|---|---|---|
| taxonomy | Covered assets, classes, sectors, vendor ids, which vendor to use | Your own list, kept by the research team | On change |
| asset_daily | Price, supply, market cap, volume | Market data vendor (spot prices, supply) | Daily, live for quotes |
| asset_activity | Active addresses, transactions per token | On-chain analytics vendor | Daily |
| benchmarks, benchmark_daily | Equity and bond indices, dollar index, yields, gold, oil, FX, money market | Traditional market data | Daily |
| blockchains, chain_daily | Fees, accounts, transactions, stablecoin supply, TVL per blockchain | On-chain analytics vendor | Daily |
| protocols, protocol_daily, protocol_holdings | TVL, total revenue (fees), protocol revenue, volume, lending; assets each protocol holds | DeFi analytics vendor | Daily |
| tokenized_funds, fund_daily, fund_chains, fund_settlement | Tokenized fund AUM, yield, flows, blockchains, providers | Tokenized asset data vendor, fund documents | Daily |
| legal_entities | Issuers, transfer agents, custodians, managers | Fund documents, issuer disclosures | On change |
| depin_daily | DePIN customer revenue, token rewards, active nodes | DePIN-specific data (network dashboards or a vendor that covers DePIN). Check availability first | Daily |
| token_unlocks | Unlock dates, amounts, recipients | Token unlock and vesting data vendor | Weekly |
| asset_profiles | Team, audits, allocation, value accrual, admin key, quantum exposure and migration plan | Analyst-maintained, from whitepapers, audit reports and contract checks | On review |
| holder_concentration | Top 10 and top 100 wallet share, exchange share, holder count | On-chain analytics vendor with wallet labels | Weekly |
| derivatives_daily | Futures open interest, funding rate, basis | Derivatives data vendor (exchange aggregator) | Daily or intraday |
| etp_flows | Exchange-traded product flows and AUM | ETP issuer data or an aggregator | Daily |
| governance_proposals | Proposals, votes, turnout, quorum, largest voter | Governance platforms and on-chain voting data | Daily |
| regulatory_events | Rules, proposals, enforcement by jurisdiction | Regulatory news feed or legal research service, reviewed by compliance | Daily |
| token_buybacks | Buyback spend, tokens bought and burned | On-chain analytics or a buyback tracker | Daily |
| treasury_companies, treasury_daily | Treasury company holdings, share price, shares, debt, preferred, cash | Company filings and a treasury holdings tracker, plus equity market data | Daily (filings quarterly) |
| rwa_products, rwa_daily | Tokenized real-world asset products: category, issuer, chain, value, holders, DeFi use | Tokenized asset data vendor | Daily |
| rwa_perps_daily | Open interest and volume in perpetual futures on real-world assets | Derivatives data vendor covering on-chain perpetual exchanges | Daily |
| tokenization_launches | Launches and announcements: issuer, product, category, chains, structure, status, record keeping, distribution | News feed and issuer announcements, curated by the research team | Weekly |
| staking_daily | Share staked, reward rate, inflation, validator count, top 5 validator share, liquid staking and restaked shares | Staking data vendor or on-chain analytics vendor | Daily |
| slashing_events | Date, coin, tokens slashed, cause | Staking data vendor or chain explorers | Daily |
| activity_adjusted | Transactions and addresses with bots, wash trading and spam removed | On-chain analytics vendor with an adjusted-activity method | Daily |
| themes.yaml (themes, theme_asset_classes) | Top-of-mind themes with keywords, asset classes and follow-up tools | Research team | On review |
| news, news_assets | Headlines with source and link, and the assets each mentions | News API licensed for internal use | Intraday |
| security_incidents | Security incidents and losses | Security incident database | Daily |

## Skills, tools and data

| Skill | Tools it uses | Data it needs |
|---|---|---|
| macro-vs-crypto-move | resolve_asset, returns_risk, move_attribution, correlation, anomaly_finder, news_search, make_chart | asset_daily, benchmark_daily, protocol_daily, news |
| blockchain-fundamentals | get_chain_metrics, resolve_asset, growth_compare, returns_risk, get_protocol_metrics, get_incidents, news_search, make_chart | chain_daily, asset_daily, protocol_daily, security_incidents, news |
| protocol-fundamentals | get_protocol_metrics, rank_protocols, get_incidents, make_chart | protocol_daily, security_incidents |
| depin-economics | list_assets, depin_economics, get_asset_activity, returns_risk, token_unlocks, news_search | depin_daily, asset_daily, asset_activity, token_unlocks, news |
| token-unlocks | resolve_asset, token_unlocks, past_unlock_moves, get_prices, news_search | token_unlocks, asset_daily, news |
| stablecoin-flows | stablecoin_flows, get_prices, peg_monitor, returns_risk, news_search | asset_daily, chain_daily, news |
| stablecoin-peg-review | list_assets, peg_monitor, news_search, get_prices | asset_daily (with peg reference), news |
| tokenized-fund-landscape | get_fund_data, get_benchmarks, shared_providers, make_chart | tokenized_funds, fund_daily, fund_chains, legal_entities, benchmark_daily |
| exposure-scenario | resolve_asset, exposure, list_assets, news_search, make_chart | protocol_holdings, fund_settlement, asset_daily, legal_entities, news |
| asset-due-diligence | resolve_asset, get_asset_profile, returns_risk, get_prices, get_asset_activity, get_protocol_metrics, get_incidents, holder_concentration, token_unlocks, governance_tracker, regulatory_tracker, news_search, write_report | asset_profiles plus most tables above |
| positioning-and-leverage | resolve_asset, positioning, holder_concentration, make_chart | derivatives_daily, etp_flows, holder_concentration, asset_daily |
| holder-concentration | resolve_asset, holder_concentration, get_asset_profile, token_unlocks, get_prices, make_chart | holder_concentration, asset_profiles, token_unlocks, asset_daily |
| governance-watch | governance_tracker, get_protocol_metrics, exposure, holder_concentration, news_search | governance_proposals, protocol_daily, protocol_holdings, holder_concentration, news |
| regulatory-watch | regulatory_tracker, list_assets, stablecoin_flows, get_fund_data, news_search | regulatory_events, taxonomy, asset_daily, fund_daily, news |
| weekly-sector-recap | sector_summary, returns_risk, positioning, stablecoin_flows, peg_monitor, anomaly_finder, token_unlocks, governance_tracker, regulatory_tracker, news_search, make_chart, write_report | Nearly every table |
| value-capture-and-buybacks | resolve_asset, value_capture, get_protocol_metrics, make_chart, activity_quality, token_unlocks, governance_tracker, news_search | token_buybacks, protocol_daily, token_unlocks, asset_daily, activity_adjusted, governance_proposals, news |
| treasury-companies | treasury_monitor, resolve_asset, returns_risk, get_prices, holder_concentration, regulatory_tracker, news_search | treasury_companies, treasury_daily, asset_daily, holder_concentration, regulatory_events, news |
| tokenization-landscape | tokenization_landscape, get_fund_data, shared_providers, regulatory_tracker, make_chart, news_search | rwa_products, rwa_daily, rwa_perps_daily, tokenized_funds, fund_daily, regulatory_events, news |
| activity-quality-check | resolve_asset, get_chain_metrics, activity_quality, anomaly_finder, holder_concentration, make_chart | activity_adjusted, asset_daily, holder_concentration |
| staking | resolve_asset, staking_overview, get_prices, make_chart, holder_concentration, exposure, positioning, news_search, top_of_mind | staking_daily, slashing_events, asset_daily, holder_concentration, protocol_holdings, derivatives_daily, news |
| tokenization-competitors | competitor_tracker, tokenization_landscape, shared_providers, get_fund_data, regulatory_tracker, news_search, make_chart | rwa_products, rwa_daily, tokenization_launches, launch_chains, tokenized_funds, fund_daily, regulatory_events, news |
| top-of-mind | top_of_mind, get_asset_profile, regulatory_tracker, stablecoin_flows, positioning, treasury_monitor, tokenization_landscape, get_incidents, news_search | news, themes.yaml, plus the follow-up tools' data |
| management-brief | write_report (plus whatever the other skills produced) | Results from other skills |

## Gaps to close before going live

- **Vendor changes:** one of the current vendors' crypto data business is being sold to another provider. Check contracts and feed continuity.
- **DePIN, holder labels and governance data** are the least standard. Confirm a source covers your assets before promising these skills.
- **asset_profiles** has no vendor; it is a research team record. Agree who fills it in and how often it is reviewed.
- **Regulatory summaries** need compliance sign-off before they reach senior management.
- **Top of mind is only as good as the news feed.** Broad, timely coverage matters more for this skill than any other.
- **Live quotes** should stay out of period-end metrics; use them only for "now" questions.
- **Intraday data** (liquidations, order books) is not covered. Add it if positioning questions need same-day answers.
