"""Loads Parquet files into Neo4j through the mapping file.

    export NEO4J_URI=neo4j+s://<host>  NEO4J_USERNAME=neo4j  NEO4J_PASSWORD=...
    python tools/load_neo4j.py DATA_DIR --dry-run   count only, no connection
    python tools/load_neo4j.py DATA_DIR             load or refresh
    python tools/load_neo4j.py DATA_DIR --prune     also delete nodes no longer in the data

Use a database set aside for this graph. Running it again is safe: nodes are
updated, and links this loader made earlier are removed if the data no longer
has them. Everything is loaded in one transaction, so a failure changes nothing
apart from the constraints.
"""
import argparse
import os
import sys
import uuid
from collections import Counter
from decimal import Decimal

from build_graph_model import Graph
from engine import Engine

BATCH = 1000
OWNER = "digital_assets"


def collect(data_dir):
    """Returns (nodes, links): {label: rows} and {(source, type, target): rows}."""
    e, g = Engine(data_dir), Graph()
    filled = e.populate()
    objects, mapped = filled
    as_tuple = lambda key: key if isinstance(key, tuple) else (key,)
    plain = lambda v: float(v) if isinstance(v, Decimal) else v
    nodes, links = {}, {}
    for c in g.entities:
        name, keys = c["name"], g.keys[c["name"]]
        rows = {k: {"key": dict(zip(keys, as_tuple(k))), "properties": {}, "labels": []} for k in objects.get(name, ())}
        for p in g.properties[name]:
            if p in keys:
                continue
            values = dict(mapped.get(f"{name}.{p}", ()))
            for k, row in rows.items():
                row["properties"][p] = plain(values.get(k))  # None clears an old value in Neo4j
        for s in g.subtypes.get(name, ()):
            for k in e.members(filled, s):
                rows[k]["labels"].append(s)
        nodes[name] = [rows[k] for k in sorted(rows)]
    for (source, name), (kind, target) in g.links.items():
        if name in g.concepts[source]["identify_by"]:
            at = g.concepts[source]["identify_by"].index(name)
            pairs = {(k, as_tuple(k)[at]) for k in objects.get(source, ())}
        else:
            pairs = mapped.get(f"{source}.{name}", set())
        unknown = [p for p in pairs if p[0] not in objects.get(source, ()) or p[1] not in objects.get(target, ())]
        if unknown:
            raise ValueError(f"{source}.{name} points to something that is not in the data: {sorted(unknown)[:3]}")
        links.setdefault((source, kind, target), []).extend(
            {"source": dict(zip(g.keys[source], as_tuple(a))), "target": dict(zip(g.keys[target], as_tuple(b)))} for a, b in sorted(pairs))
    return g, nodes, links


def batches(rows):
    return (rows[i:i + BATCH] for i in range(0, len(rows), BATCH))


def write(run, g, nodes, links, prune=False):
    """run(query, **parameters) -> list of dict rows. Returns nodes found in Neo4j but not in the data."""
    load_id = uuid.uuid4().hex
    match = lambda var, label, source: f"({var}:{label} {{{', '.join(f'{k}: {source}.{k}' for k in g.keys[label])}}})"
    for label, rows in nodes.items():
        for part in batches(rows):
            run(f"UNWIND $rows AS row MERGE {match('n', label, 'row.key')} SET n += row.properties, n._owner = $owner, n._load_id = $load_id",
                rows=part, owner=OWNER, load_id=load_id)
        for s in g.subtypes.get(label, ()):
            keys = [r["key"] for r in rows if s in r["labels"]]
            run(f"MATCH (n:{label}:{s}) WHERE n._load_id = $load_id REMOVE n:{s}", load_id=load_id)
            for part in batches(keys):
                run(f"UNWIND $rows AS row MATCH {match('n', label, 'row')} SET n:{s}", rows=part)
    for (source, kind, target), rows in links.items():
        for part in batches(rows):
            run(f"UNWIND $rows AS row MATCH {match('a', source, 'row.source')} MATCH {match('b', target, 'row.target')} "
                f"MERGE (a)-[r:{kind}]->(b) SET r._owner = $owner, r._load_id = $load_id", rows=part, owner=OWNER, load_id=load_id)
        run(f"MATCH (:{source})-[r:{kind}]->(:{target}) WHERE r._owner = $owner AND r._load_id <> $load_id DELETE r", owner=OWNER, load_id=load_id)
    old = {}
    for label in nodes:
        where = f"MATCH (n:{label}) WHERE n._owner = $owner AND n._load_id <> $load_id"
        count = run(f"{where} RETURN count(n) AS n", owner=OWNER, load_id=load_id)[0]["n"]
        if count:
            old[label] = count
            if prune:
                run(f"{where} DETACH DELETE n", owner=OWNER, load_id=load_id)
    return old


def main():
    p = argparse.ArgumentParser(description="Load Parquet files into Neo4j.")
    p.add_argument("data_dir")
    p.add_argument("--dry-run", action="store_true", help="count nodes and links without connecting")
    p.add_argument("--prune", action="store_true", help="delete nodes from earlier loads that are no longer in the data")
    a = p.parse_args()
    g, nodes, links = collect(a.data_dir)
    for label, rows in nodes.items():
        print(f"{len(rows):>7}  {label}")
    for (source, kind, target), rows in links.items():
        print(f"{len(rows):>7}  ({source})-[{kind}]->({target})")
    if a.dry_run:
        return
    missing = [v for v in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD") if not os.environ.get(v)]
    if missing:
        sys.exit(f"Set these environment variables first: {', '.join(missing)}")
    from neo4j import GraphDatabase

    with GraphDatabase.driver(os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"])) as driver:
        with driver.session(database=os.environ.get("NEO4J_DATABASE")) as session:
            for statement in g.constraints():
                session.run(statement).consume()
            old = session.execute_write(lambda tx: write(lambda q, **kw: tx.run(q, kw).data(), g, nodes, links, a.prune))
    print("Loaded.")
    for label, count in old.items():
        print(f"{'Deleted' if a.prune else 'Kept'} {count} {label} no longer in the data" + ("" if a.prune else " (use --prune to delete)"))


if __name__ == "__main__":
    main()
