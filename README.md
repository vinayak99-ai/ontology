# Digital assets ontology and semantic layer

A shared vocabulary for digital asset research, written so that AI agents and people read the same definitions. It covers assets, blockchains, protocols, pools, tokenized funds and security incidents.

| File | What it holds |
|---|---|
| `digital_assets.ontology.yaml` | What things are and how they relate: 28 entity types and 36 value types |
| `digital_assets.semantic_model.yaml` | Where the numbers are: 16 tables, 23 joins and 23 metrics |
| `digital_assets.mapping.yaml` | Which table and column fills each concept |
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

Two checks need clones of public repositories and are skipped without them:

```sh
OSSIE_DIR=/path/to/ossie pytest tests                # official Ossie validators
SOURCES_DIR=/path/to/clones pytest tests             # public identifiers exist in their source
```

## Known limits

- Tested on fictional data only, not on market data.
- Each asset has one primary class, so a token used for both governance and fees needs a judgement call.
- Not covered: NFTs, derivatives positions, order books, wallets and individual transactions.
- `tests/engine.py` is a small test runner, not a production query engine.

Sources and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).
