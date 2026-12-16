# Digital assets ontology and semantic layer

A shared vocabulary for digital asset research, written so that AI agents and people read the same definitions. It covers assets, blockchains, protocols, pools, tokenized funds and security incidents.

| File | What it holds |
|---|---|
| `digital_assets.ontology.yaml` | What things are and how they relate: 28 entity types and 36 value types |
| `digital_assets.semantic_model.yaml` | Where the numbers are: 16 tables, 23 joins and 23 metrics |
| `digital_assets.mapping.yaml` | Which table and column fills each concept |
| `graph/` | The ontology in Neo4j's format, constraints and example queries |
| `tools/` | Scripts that generate the Neo4j files and load data |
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

- Give the agent the ontology to look up terms, and the semantic model to build queries.
- Let it use the defined metrics instead of writing its own formulas.
- Pass on the `ai_context` instructions. They carry the rules that are easiest to get wrong.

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
- **Snapshots are not added across dates.** Over a range, market cap, TVL and AUM return the average daily total.
- **Company roles are relationships.** One company can be issuer, manager and transfer agent at once.
- **A fund's transfer agent is optional**, because some funds do not disclose one.

## Run the tests

```sh
pip install -r tests/requirements.txt
pytest tests
```

The Neo4j validator and parser checks need Node.js: run `npm install --prefix tests` first. Two other checks need clones of public repositories. All of these are skipped if not set up.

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
- `tools/engine.py` is a small query runner, not a production engine.

Sources and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).
