# Digital assets ontology and semantic layer

One set of definitions for digital asset research, used by both people and AI agents. It covers assets, blockchains, protocols, pools, tokenized funds and security incidents.

**Status:** working draft. Tested on fictional data only.

## How it fits together

```mermaid
flowchart LR
  O[Ontology<br/>what things mean] --> S[Semantic model<br/>tables and metrics]
  T[Taxonomy<br/>assets we cover] --> P[(Parquet files)]
  V[Vendor files] --> I[Vendor ID mapping] --> P
  P --> S
  S --> M[MCP server] --> A[AI agents]
  O --> M
  O --> N[(Neo4j)]
  P --> N
  N --> A
```

| Layer | Question it answers | Where it lives |
|---|---|---|
| Ontology | What kinds of things exist, and how do they relate? | `digital_assets.ontology.yaml` |
| Taxonomy | Which assets do we cover, and what class is each? | Your `assets.parquet`, kept outside this repo |
| Semantic model | Which tables hold the numbers, and how is each metric calculated? | `digital_assets.semantic_model.yaml` |
| Vendor ID mapping | Which of our assets does a vendor's ID mean? | Your `*_identifiers.parquet`, kept outside this repo |
| Concept mapping | Which column fills each concept? | `digital_assets.mapping.yaml` |

The ontology has 40 entity types and 55 value types. The semantic model has 51 tables, 58 joins and 62 metrics.

## Quick start

This runs everything on fictional sample data. Use a separate Python environment, because the agent server needs an older DuckDB version.

```sh
pip install -r requirements-agent.txt
python tests/sample_data.py sample_data/
python tools/mcp_server.py sample_data/
```

The server then waits for an agent to connect. See [Use it with agents](#use-it-with-agents).

## Connect your data

**Do not commit real data or internal names if this repo is public.** Parquet files are ignored by git, but the column names you put in the YAML are not.

1. Put one Parquet file per table in a folder. Name each file after its table, such as `assets.parquet`.
2. Where your column names differ, change the field's `expression` in the semantic model. Keep the field `name`, so metrics, joins and the mapping still work.
3. Give every table a file. If you have no data for one, use an empty file with the right columns.
4. Check the data:

```sh
pip install -r tests/requirements.txt
DATA_DIR=/path/to/parquet pytest tests/test_model.py
```

This finds duplicate keys, broken joins, unknown classification values and missing required links. `source` in the semantic model is only a label for other tools; the scripts here use the file names.

### Your taxonomy

The taxonomy is the `assets` table, with one row per asset. Every price, supply and deployment record links to it through `asset_id`.

| Column | What to put in it |
|---|---|
| `asset_id` | A stable identifier of your own. Never use the ticker. |
| `symbol`, `asset_name` | Display names |
| `asset_class` | One of the classes listed under `AssetClass` in the ontology |
| `peg_currency`, `peg_mechanism` | Required for stablecoins, otherwise empty |
| `fund_id` | Required for tokenized fund shares, otherwise empty |
| `dti_code`, `supply_policy`, `issuer_entity_id` | Optional |

**The `assets` table is the coverage list.** The agent server hides every price, supply and token record for an asset that is not in it, so those values never reach a total. Asking for an uncovered asset is refused. To change coverage, change the table.

Protocol and pool figures, such as TVL, stay complete. They can include uncovered assets, and results say so.

To use your own classes, change `AssetClass` and the subtypes in the ontology, then the metrics that filter on a class.

### Vendor data

Each vendor has its own identifiers. They are translated to ours once, when data is loaded, so nothing after that depends on a vendor.

| Table | What it links |
|---|---|
| `asset_identifiers` | Vendor ID for an asset as a whole → `asset_id` |
| `deployment_identifiers` | Vendor ID for an asset on one blockchain → `chain_id` + `contract_address` |
| `chain_identifiers` | Vendor name or number for a blockchain → `chain_id` |
| `source_priority` | Which vendor to use first for each field |

Put vendor files in one folder per vendor, as described at the top of `tools/load_vendor_data.py`, then run:

```sh
python tools/load_vendor_data.py /path/to/vendor_files /path/to/parquet
```

**This replaces `asset_daily.parquet` and `deployment_daily.parquet` in the second folder**, so give it the full history each time. To try it, use `sample_data/vendor_files` and `sample_data`, then recreate the sample data.

- Only links marked `CONFIRMED` are used, and only within their valid dates.
- Anything without a link goes to `review_list.csv` with the reason, not into the data.
- Use the right level. If a vendor has one ID for a token across all blockchains and another for one blockchain, the first belongs in `asset_identifiers` and the second in `deployment_identifiers`.
- For vendors that use blockchain and contract address, only `chain_identifiers` is needed. Addresses are matched to `token_deployments`.
- If the first vendor has no value for a day, the next one fills the gap. `value_sources.parquet` records which vendor each value came from.
- Loading stops, and changes nothing, if an ID points to two assets at once or two vendors share a priority.

## Use it with agents

The MCP server gives agents the ontology and the metrics. Agents choose metrics, fields and filters by name. They cannot send SQL or change data.

For Claude Desktop, add this to its configuration file. Use full paths, and the Python you installed the packages into.

```json
{
  "mcpServers": {
    "digital-assets": {
      "command": "/path/to/python",
      "args": ["/path/to/ontology/tools/mcp_server.py", "/path/to/parquet"]
    }
  }
}
```

| Tool | What it does |
|---|---|
| `resolve_asset` | Says whether an asset is covered, and gives its `asset_id` |
| `lookup_term` | Explains a term from the ontology |
| `list_metrics`, `describe_metric` | Finds a metric, its definition, dates and fields |
| `list_values` | Lists the values of a field, such as issuer names |
| `query_metrics` | Returns values, with grouping, filters, dates and trends |
| `compare_periods` | Returns current, previous and change |

Results carry notes about overlapping groups, shared tickers and missing data on the last date.

boring-semantic-layer builds and runs the queries. Our YAML stays the only place where metrics are defined. Metrics with new kinds of SQL may need a small addition to `to_ibis` in `tools/semantic_layer.py`.

### Test an agent

1. Connect the agent to `sample_data/` from the quick start.
2. Run `python tools/score_answers.py --questions` and give the agent the questions. There are 19 to answer and 5 it must refuse.
3. Save its answers as JSON, in the format described at the top of `tools/score_answers.py`, and run `python tools/score_answers.py answers.json`.

Do not let the agent see `evals/`, which holds the answers. Add questions about your own data, with answers you have checked.

## How the pieces connect

One set of names runs through everything:

- **Ontology** (`digital_assets.ontology.yaml`): what things are and how they relate. 40 entity types, from assets, blockchains, protocols and tokenized funds to the research areas the skills use: benchmarks, vendor identifiers, token unlocks, slashing events, governance proposals, regulatory events, news, themes, exchange-traded products, treasury companies, tokenized products and tokenization launches. Legal entities carry the roles they play, such as transfer agent, custodian, issuer or data vendor.
- **Semantic model** (`digital_assets.semantic_model.yaml`): 51 tables, their joins and 62 metrics, each with its unit and how it rolls up over time, including research metrics such as fees to TVL, staked share, real staking yield, validator concentration, open interest, ETP flows, tokenized value, buyback spend and organic activity share.
- **Mapping** (`digital_assets.mapping.yaml`): which table and column fills each ontology relationship.
- **Data**: `demo_data/generate.py` writes a file for every table in the semantic model, so the semantic layer, the graph loader and the research tools all run on the same fictional data. The taxonomy file is the source of the `assets` table and of the vendor identifiers.
- **Tools** (`tools/research/`) get defined numbers from the semantic layer through one method, `Workspace.metric`, and do only the maths it cannot, such as rankings, correlations and event studies. Seven tools work this way so far; `skills/SEMANTIC_METRICS.md` lists the status of all 40. **Skills** (`skills/`) call the tools.
- **Skill map** (`skills/skill_map.yaml`, generated): for each skill, its tools, the tables they read, the metrics on those tables and the ontology concepts filled from them. A test fails if a tool reads a table that is not in the semantic model.

The semantic layer and the engine skip tables that have no file, so a folder can hold only the tables a job needs; `assets` is always required because it is the coverage list.

## Research tools and skills

A second MCP server, `tools/research_server.py`, gives the LLM workflow the tools behind complex research questions, plus written skills that say which tools to use and in what order. Try it on fictional data first:

```sh
pip install -r requirements-agent.txt
python demo_data/generate.py demo_data/out
python examples/run_examples.py demo_data/out examples/output
DEMO_DATA_DIR=demo_data/out python tools/research_server.py
```

**Skills** (`skills/`) are procedures the LLM follows. `skills/system_prompt.md` holds the rules for every answer: stay in coverage, never do arithmetic, cite every number, treat news as outside text. Twenty-three skills cover top-of-mind themes, tokenization competitors, staking, asset due diligence, value capture and buybacks, treasury companies, the tokenization market, activity quality, macro-versus-crypto moves, positioning and leverage, blockchain fundamentals, protocol fundamentals, DePIN economics, token unlocks, holder concentration, stablecoin flows, stablecoin pegs, governance, regulation, the weekly sector recap, tokenized funds, exposure scenarios and management briefs. Skills call tools; tools never call skills. `skills/DATA_AND_TOOLS.md` lists the tools and data each skill needs.

**Tools** (`tools/research/`) are tested code. Each result is saved with an id, its definition, source and date, so later tools and reports reuse the exact numbers.

| Group | Tools |
|---|---|
| Data | `resolve_asset`, `list_assets`, `get_prices`, `get_benchmarks`, `get_chain_metrics`, `get_protocol_metrics`, `get_asset_activity`, `get_fund_data` |
| Calculators | `returns_risk`, `correlation`, `move_attribution`, `event_study`, `portfolio_blend`, `rank_protocols`, `growth_compare` |
| Detection | `peg_monitor`, `anomaly_finder` |
| Connections | `exposure`, `shared_providers` |
| Supply and flows | `depin_economics`, `token_unlocks`, `past_unlock_moves`, `stablecoin_flows` |
| Staking | `staking_overview` |
| Top of mind | `top_of_mind`, reading the themes in `skills/themes.yaml` |
| Value and quality | `value_capture`, `treasury_monitor`, `tokenization_landscape`, `competitor_tracker`, `activity_quality` |
| Analyst work | `get_asset_profile`, `positioning`, `holder_concentration`, `governance_tracker`, `regulatory_tracker`, `sector_summary` |
| Outside information | `news_search`, `get_incidents` |
| Output | `make_chart`, `write_report` |

`write_report` refuses any number that is not in the results a section cites. `news_search` marks items whose text tries to give instructions.

The taxonomy table (`taxonomy.parquet`) lists the 300 covered assets with each vendor's identifier and which vendor to use. Every tool checks it, and rows for other assets are dropped when the data loads. See `demo_data/README.md` for the tables and the stories planted for demos.

## Load into Neo4j

The graph holds things and their connections. Daily prices, TVL, volume and all metrics stay in Parquet, so an agent uses Neo4j for relationships and SQL for numbers.

```sh
pip install -r requirements.txt
python tools/load_neo4j.py /path/to/parquet --dry-run    # counts only, no connection

export NEO4J_URI=neo4j+s://your-host NEO4J_USERNAME=neo4j NEO4J_PASSWORD=your-password
python tools/load_neo4j.py /path/to/parquet
```

To try it first, use the `sample_data/` folder from the quick start.

- Use a database set aside for this graph. Set `NEO4J_DATABASE` if it is not the default one.
- You can run the loader again at any time. It updates nodes and removes links it made earlier that are no longer in the data.
- Nodes that have left the data are kept and reported. `--prune` deletes them, along with every link attached to them.
- `graph/queries.yaml` has six example queries. They are also in `graph/digital_assets.graph.yaml` as tools for agents.
- After changing the queries or the ontology, run `python tools/build_graph_model.py`.

## Design choices

- **One asset, many blockchains.** `DigitalAsset` is the economic asset. `TokenDeployment` is that asset on one blockchain.
- **Symbols are never keys.** Two assets can share a ticker.
- **Tokenized fund shares are not stablecoins**, even when priced near one dollar.
- **Claims are flagged.** Wrapped, liquid staking and LP tokens are claims on other assets. `market_cap_ex_claims` leaves them out.
- **Snapshots use the period end.** Market cap, TVL and AUM for a month mean the last date with data in that month, the same date for every group. The `avg_` versions give the daily average. In plain SQL, a period-end metric returns nothing if several dates are mixed, rather than a wrong total.
- **Company roles are relationships.** One company can be issuer, manager and transfer agent at once.
- **A fund's transfer agent is optional**, because some funds do not disclose one.

## What is in the repo

| Path | What it holds |
|---|---|
| `digital_assets.*.yaml` | The ontology, semantic model and mapping |
| `demo_data/` | Generator for fictional research data |
| `docs/` | One-slide overview of the workflow |
| `evals/` | Verified questions for testing agents |
| `examples/` | Two demo prompts run end to end, with their reports |
| `graph/` | Neo4j model, constraints and example queries |
| `skills/` | System prompt and research skills |
| `tools/` | Agent servers, research tools, vendor and Neo4j loaders, and scoring |
| `tests/` | Fictional sample data and automated checks |

`graph/digital_assets.graph.yaml` and `graph/constraints.cypher` are generated. Change the ontology instead, then run `python tools/build_graph_model.py`.

## Run the tests

```sh
pip install -r tests/requirements.txt -r requirements-agent.txt
npm install --prefix tests
pytest tests
```

The `npm` step needs Node.js and adds Neo4j's own validator and parser. Without it, or without the agent packages, those checks are skipped. The file format check is also skipped unless `OSSIE_DIR` points to a copy of the Ossie validators.

## Known limits

- Tested on fictional data only, not on market data.
- The example runs follow the skills in a script. They show what the workflow should do; they are not an LLM choosing tools.
- Seven tools take their defined numbers from the semantic layer; seven more still work some out themselves. `skills/SEMANTIC_METRICS.md` lists which.
- Coverage is enforced for this server's data. For other tools, such as web search, the agent is only told to call `resolve_asset` first. Build the same check into those tools to enforce it.
- Vendor loading covers assets and tokens. Protocols, pools and funds have no vendor ID mapping yet.
- Vendor values must already use our units and column names.
- Filling gaps from a second vendor can cause small jumps in a series.
- Each asset has one primary class, so a token used for both governance and fees needs a judgement call.
- Not covered: NFTs, derivatives positions, order books, wallets and individual transactions.
- The loader has run against FalkorDB, and its Cypher passes Neo4j's own parser. It has not yet run against a Neo4j server.
- The loader reads everything into memory and loads it in one transaction. That suits thousands of assets, not millions of rows.
- No AI agent has been scored on the verified questions yet. The answers themselves are tested.
- Agent package versions are pinned. boring-semantic-layer is at version 0.3 and does not work with DuckDB 2.0.
- The MCP server runs locally over standard input and output, and has no user login or permissions of its own.
- `tools/engine.py` is a small query runner, not a production engine.
