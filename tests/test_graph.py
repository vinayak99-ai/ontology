"""Tests for the Neo4j files and loader.

The loader runs against FalkorDB, a small database that speaks Cypher, because it
needs no server. Neo4j's own validator and parser are used too, after:

    npm install --prefix tests
"""
import copy
import datetime
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

import load_neo4j
import sample_data
from build_graph_model import Graph
from engine import ROOT

QUERIES = yaml.safe_load((ROOT / "graph/queries.yaml").read_text())


def collect(folder, tables=None):
    original = sample_data.TABLES
    try:
        sample_data.TABLES = tables or original
        return load_neo4j.collect(sample_data.write(folder))
    finally:
        sample_data.TABLES = original


def without(tables, name, matches):
    tables[name] = (tables[name][0], [r for r in tables[name][1] if not matches(r)])


@pytest.fixture
def run(tmp_path):
    falkor = pytest.importorskip("redislite.falkordb_client")
    graph = falkor.FalkorDB(str(tmp_path / "graph.db")).select_graph("test")

    def simple(v):  # FalkorDB takes dates as text; the Neo4j driver takes them as they are
        if isinstance(v, dict):
            return {k: simple(x) for k, x in v.items()}
        if isinstance(v, list):
            return [simple(x) for x in v]
        return v.isoformat() if isinstance(v, datetime.date) else v

    def call(query, **parameters):
        result = graph.query(query, simple(parameters))
        return [dict(zip([h[1] for h in result.header], row)) for row in result.result_set]

    return call


def test_generated_files_are_current():
    done = subprocess.run([sys.executable, str(ROOT / "tools/build_graph_model.py"), "--check"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_ontology_overview_is_current():
    done = subprocess.run([sys.executable, str(ROOT / "tools/build_ontology_overview.py"), "--check"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_semantic_overview_is_current():
    done = subprocess.run([sys.executable, str(ROOT / "tools/build_semantic_overview.py"), "--check"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_nothing_is_dropped_silently():
    g = Graph()
    total = sum(len(c["relationships"]) for c in g.entities)
    assert total == len(g.left_out) + len(g.links) + sum(map(len, g.properties.values()))
    assert all(name.endswith("_on") for name in g.left_out), "only daily values stay out of the graph"


@pytest.mark.skipif(not (Path(__file__).parent / "node_modules").exists(), reason="run npm install --prefix tests")
def test_neo4j_validator_and_parser(tmp_path):
    g, nodes, links = collect(tmp_path / "data")
    statements = list(g.constraints()) + [q["query"] for q in QUERIES.values()]

    def record(query, **_):
        statements.append(query)
        return [{"n": 1}]

    load_neo4j.write(record, g, nodes, links, prune=True)
    (tmp_path / "statements.json").write_text(json.dumps(statements))
    done = subprocess.run(["node", "check_neo4j.mjs", str(ROOT / "graph/digital_assets.graph.yaml"), str(tmp_path / "statements.json")], cwd=Path(__file__).parent, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


def counts(run):
    return run("MATCH (n) RETURN count(n) AS n")[0]["n"], run("MATCH ()-[r]->() RETURN count(r) AS n")[0]["n"]


def test_load_matches_the_data_and_can_be_repeated(run, tmp_path):
    g, nodes, links = collect(tmp_path / "data")
    expected = sum(map(len, nodes.values())), sum(map(len, links.values()))
    for _ in range(2):
        assert load_neo4j.write(run, g, nodes, links) == {}
        assert counts(run) == expected == (38, 65)  # includes vendor identifiers and each asset's main blockchain
    labels = run("MATCH (a:DigitalAsset {asset_id: 'usdx'}) RETURN labels(a) AS l")[0]["l"]
    assert set(labels) == {"DigitalAsset", "Stablecoin", "FiatBackedStablecoin"}
    assert run("MATCH (a:DigitalAsset {symbol: 'USDX'}) RETURN count(a) AS n")[0]["n"] == 2


def test_reload_follows_changes(run, tmp_path):
    load_neo4j.write(run, *collect(tmp_path / "before"))
    run("MATCH (a:DigitalAsset {asset_id: 'swp'}), (e:LegalEntity {entity_id: 'e-mint'}) CREATE (a)-[:ISSUED_BY {note: 'added by hand'}]->(e)")

    t = copy.deepcopy(sample_data.TABLES)
    columns, rows = t["tokenized_funds"]
    t["tokenized_funds"] = (columns, [r[:7] + ("e-bank",) + r[8:] if r[0] == "f-gov" else r for r in rows])  # new transfer agent
    columns, rows = t["assets"]
    t["assets"] = (columns, [r[:4] + ("UTILITY", r[5], None, None, None, None) + r[10:] if r[0] == "usdx-old" else r for r in rows])  # reclassified
    without(t, "security_incidents", lambda r: r[0] == "i-2")  # removed
    g, nodes, links = collect(tmp_path / "after", t)
    assert load_neo4j.write(run, g, nodes, links) == {"SecurityIncident": 1}

    agents = run("MATCH (:TokenizedFund {fund_id: 'f-gov'})-[:HAS_TRANSFER_AGENT]->(e) RETURN e.entity_id AS id")
    assert agents == [{"id": "e-bank"}]
    asset = run("MATCH (a:DigitalAsset {asset_id: 'usdx-old'}) RETURN labels(a) AS l, a.pegged_to AS peg")[0]
    assert set(asset["l"]) == {"DigitalAsset", "UtilityToken"} and asset["peg"] is None
    assert run("MATCH ()-[r:ISSUED_BY {note: 'added by hand'}]->() RETURN count(r) AS n")[0]["n"] == 1

    load_neo4j.write(run, g, nodes, links, prune=True)
    assert run("MATCH (i:SecurityIncident) RETURN count(i) AS n")[0]["n"] == 1


def test_queries(run, tmp_path):
    load_neo4j.write(run, *collect(tmp_path / "data"))
    ask = lambda name, **p: run(QUERIES[name]["query"], **p)
    answers = {
        "shared_transfer_agent": ask("shared_transfer_agent"),
        "funds_without_transfer_agent": ask("funds_without_transfer_agent"),
        "blockchains_for_fund": ask("blockchains_for_fund", fund_id="f-gov"),
        "protocols_exposed_to_issuer": ask("protocols_exposed_to_issuer", entity_id="e-mint"),
        "issuers_touched_by_incidents": ask("issuers_touched_by_incidents"),
        "claims_on_asset": ask("claims_on_asset", asset_id="ald"),
    }
    assert set(answers) == set(QUERIES)
    for row in answers["protocols_exposed_to_issuer"]:
        row["assets"].sort()
    assert answers == {
        "shared_transfer_agent": [],
        "funds_without_transfer_agent": [{"fund_id": "f-priv", "fund": "Sample Private Liquidity Fund"}],
        "blockchains_for_fund": [{"token": "GOVT", "blockchain": "Alder", "contract": "sample-4"}],
        "protocols_exposed_to_issuer": [
            {"protocol": "Sample Lend v2", "assets": ["usdx"], "pools": 1},
            {"protocol": "Sample Swap v1", "assets": ["eurx", "usdx"], "pools": 2},
        ],
        "issuers_touched_by_incidents": [
            {"issuer": "Sample Mint Ltd", "protocol": "Sample Lend v2", "attack_vector": "FLASH_LOAN", "assets": 1},
            {"issuer": "Sample Mint Ltd", "protocol": "Sample Swap v1", "attack_vector": "PRICE_MANIPULATION", "assets": 2},
        ],
        "claims_on_asset": [{"claim": "stald", "asset_class": "LIQUID_STAKING", "steps": 1}],
    }
    # The sample has no shared agent, so add one and ask again.
    run("MATCH (f:TokenizedFund {fund_id: 'f-priv'}), (e:LegalEntity {entity_id: 'e-agent'}) CREATE (f)-[:HAS_TRANSFER_AGENT]->(e)")
    assert len(ask("shared_transfer_agent")) == 1


def test_broken_reference_is_refused(tmp_path):
    t = copy.deepcopy(sample_data.TABLES)
    without(t, "protocols", lambda r: r[0] == "lend-v2")
    with pytest.raises(ValueError, match="not in the data"):
        collect(tmp_path / "data", t)
