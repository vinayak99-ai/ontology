# Digital assets ontology and semantic layer

A shared vocabulary for digital asset research, written so that AI agents and people read the same definitions. It covers assets, blockchains, protocols, pools, tokenized funds and security incidents.

| File | What it holds |
|---|---|
| `digital_assets.ontology.yaml` | What things are and how they relate: 28 entity types and 36 value types |
| `digital_assets.semantic_model.yaml` | Where the numbers are: 16 tables, 23 joins and 30 metrics |
| `digital_assets.mapping.yaml` | Which table and column fills each concept |
| `graph/` | The ontology in Neo4j's format, constraints and example queries |
| `evals/` | 19 verified questions and 3 that must be refused, for testing agents |
| `tools/` | MCP server for agents, and scripts for Neo4j and scoring |
| `tests/` | Fictional sample data and checks for all three files |

The files use the [Apache Ossie](https://github.com/apache/ossie) format, version `0.3.0.dev0`. That version is unreleased, so expect small changes to the format.

## Connect your data

Table and column names are generic placeholders. For each table in the semantic model:

1. Change `source` to your table or Parquet file.
2. Change each field's `expression` to your column name, and keep the field `name`. Metrics, joins and the mapping then keep working.
3. Delete tables and metrics you have no data for, and their entries in the mapping.

Then check your data. Export each table to `<table>.parquet`, using the column names in the semantic model's expressions, and run:

```sh
DATA_DIR=/path/to/parquet pytest tests
```

This finds duplicate keys, broken joins, unknown classification values and missing required links.

## Use it with agents

An MCP server gives agents the ontology and the metrics. Agents choose metrics, fields and filters by name. They cannot send SQL or change data.

```sh
pip install -r requirements-agent.txt
python tools/mcp_server.py /path/to/parquet
```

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
| `lookup_term` | Explains a term from the ontology |
| `list_metrics`, `describe_metric` | Finds a metric, its definition, dates and fields |
| `list_values` | Lists the values of a field, such as issuer names |
| `query_metrics` | Returns values, with grouping, filters, dates and trends |
| `compare_periods` | Returns current, previous and change |

Results carry notes about overlapping groups, shared tickers and missing data on the last date.

[boring-semantic-layer](https://github.com/boringdata/boring-semantic-layer) builds and runs the queries. Our YAML stays the only place where metrics are defined. Metrics with new kinds of SQL may need a small addition to `to_ibis` in `tools/semantic_layer.py`.

### Test an agent

1. Run `python tests/sample_data.py sample_data/` and connect the agent to `sample_data/`.
2. Run `python tools/score_answers.py --questions` and give the agent the questions.
3. Save its answers as JSON and run `python tools/score_answers.py answers.json`.

Do not let the agent see `evals/`, which holds the answers. Add questions about your own data, with answers you have checked.

## Load into Neo4j

The graph holds things and their connections. Daily prices, TVL, volume and all metrics stay in Parquet, so an agent uses Neo4j for relationships and SQL for numbers.

```sh
pip install -r requirements.txt
python tools/load_neo4j.py /path/to/parquet --dry-run    # counts only, no connection

export NEO4J_URI=neo4j+s://your-host NEO4J_USERNAME=neo4j NEO4J_PASSWORD=your-password
python tools/load_neo4j.py /path/to/parquet
```

To try it without your own data, run `python tests/sample_data.py sample_data/` and use `sample_data/` as the folder.

- Use a database set aside for this graph. Set `NEO4J_DATABASE` if it is not the default one.
- You can run the loader again at any time. It updates nodes and removes links it made earlier that are no longer in the data.
- Nodes that have left the data are kept and reported. `--prune` deletes them, along with every link attached to them.
- `graph/queries.yaml` has six example queries. They are also in `graph/digital_assets.graph.yaml` as tools for agents.
- After changing the ontology or queries, run `python tools/build_graph_model.py`.

## Design choices

- **One asset, many blockchains.** `DigitalAsset` is the economic asset. `TokenDeployment` is that asset on one blockchain.
- **Symbols are never keys.** Two assets can share a ticker.
- **Tokenized fund shares are not stablecoins**, even when priced near one dollar.
- **Claims are flagged.** Wrapped, liquid staking and LP tokens are claims on other assets. `market_cap_ex_claims` leaves them out.
- **Snapshots use the period end.** Market cap, TVL and AUM for a month mean the last date with data in that month, the same date for every group. The `avg_` versions give the daily average. In plain SQL, a period-end metric returns nothing if several dates are mixed, rather than a wrong total.
- **Company roles are relationships.** One company can be issuer, manager and transfer agent at once.
- **A fund's transfer agent is optional**, because some funds do not disclose one.

## Run the tests

```sh
pip install -r tests/requirements.txt
pytest tests
```

The Neo4j validator and parser checks need Node.js: run `npm install --prefix tests` first. The agent tests need `pip install -r requirements-agent.txt`. Two other checks need clones of public repositories. All of these are skipped if not set up.

```sh
OSSIE_DIR=/path/to/ossie pytest tests                # official Ossie validators
SOURCES_DIR=/path/to/clones pytest tests             # public identifiers exist in their source
```

## Known limits

- Tested on fictional data only, not on market data.
- Each asset has one primary class, so a token used for both governance and fees needs a judgement call.
- Not covered: NFTs, derivatives positions, order books, wallets and individual transactions.
- The loader has run against FalkorDB, and its Cypher passes Neo4j's own parser. It has not yet run against a Neo4j server.
- The loader reads everything into memory and loads it in one transaction. That suits thousands of assets, not millions of rows.
- No AI agent has been scored on the verified questions yet. The answers themselves are tested.
- Agent package versions are pinned. boring-semantic-layer is at version 0.3 and does not work with DuckDB 2.0.
- The MCP server runs locally over standard input and output, and has no user login or permissions of its own.
- `tools/engine.py` is a small query runner, not a production engine.

Sources and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).
