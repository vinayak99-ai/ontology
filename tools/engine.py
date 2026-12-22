"""Reads the YAML files and runs them on Parquet files with DuckDB.

Used by the tests and by the Neo4j loader.
"""
import re
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent.parent


def load(kind):
    return yaml.safe_load((ROOT / f"digital_assets.{kind}.yaml").read_text())


def concepts(ontology):
    return {c["name"]: c for c in ontology["concepts"]}


def root_of(ontology, name):
    """Top entity type above a subtype: FiatBackedStablecoin -> DigitalAsset."""
    by_name = concepts(ontology)
    while by_name[name].get("extends"):
        name = by_name[name]["extends"][0]
    return name


class Engine:
    def __init__(self, data_dir):
        self.model, self.ontology, self.mapping = load("semantic_model"), load("ontology"), load("mapping")
        self.metrics = {m["name"]: m["expression"]["sql"] for m in self.model["metrics"]}
        # Tables without a file are left out, so a folder can hold only the tables it needs.
        self.datasets = {d["name"]: d for d in self.model["datasets"] if (Path(data_dir) / f"{d['name']}.parquet").exists()}
        self.model = {**self.model, "relationships": [r for r in self.model["relationships"] if r["from"] in self.datasets and r["to"] in self.datasets]}
        self.metrics = {n: sql for n, sql in self.metrics.items() if re.search(r"(\w+)\.\w+", sql).group(1) in self.datasets}
        self.con = duckdb.connect()
        for name, d in self.datasets.items():
            path = str(Path(data_dir) / f"{name}.parquet").replace("'", "''")
            fields = ", ".join(f"{f['expression']['sql']} AS {f['name']}" for f in d["fields"])
            self.con.execute(f"CREATE VIEW {name} AS SELECT {fields} FROM read_parquet('{path}')")

    def rows(self, sql):
        return self.con.execute(sql).fetchall()

    def joins(self, base, needed):
        """LEFT JOINs from base to each needed table, many-to-one only, so rows never repeat."""
        done, sql = {base}, ""
        for target in sorted(needed - {base}):
            paths, found = [(base, [])], []
            while paths and not found:
                longer = []
                for at, path in paths:
                    for r in self.model["relationships"]:
                        if r["from"] == at and r["cardinality"] != "OneToMany" and r["to"] not in [base] + [p["to"] for p in path]:
                            longer.append((r["to"], path + [r]))
                found = [p for end, p in longer if end == target]
                paths = longer
            if len(found) != 1:
                raise ValueError(f"{'no' if not found else 'more than one'} safe join from {base} to {target}")
            for r in found[0]:
                if r["to"] not in done:
                    on = " AND ".join(f"{r['from']}.{a} = {r['to']}.{b}" for a, b in zip(r["from_columns"], r["to_columns"]))
                    sql += f" LEFT JOIN {r['to']} ON {on}"
                    done.add(r["to"])
        return sql

    def metric(self, name, by=(), where=None):
        """metric('tvl') -> value; metric('tvl', by=['protocols.protocol_type']) -> {group: value}"""
        expr, by = self.metrics[name], list(by)
        base = re.search(r"(\w+)\.\w+", expr).group(1)
        used = set(re.findall(r"\b(\w+)\.\w+", " ".join([expr, where or ""] + by))) & set(self.datasets)
        sql = f"SELECT {', '.join(by + [expr])} FROM {base}{self.joins(base, used)}"
        sql += f" WHERE {where}" if where else ""
        sql += f" GROUP BY {', '.join(by)}" if by else ""
        out = self.rows(sql)
        num = lambda v: None if v is None else float(v)
        return {(r[0] if len(by) == 1 else r[:-1]): num(r[-1]) for r in out} if by else num(out[0][0])

    # ---- Fill the ontology through the mapping file -------------------------
    @staticmethod
    def _leaves(obj):
        if "expression" in obj:
            return [obj["expression"]]
        return [x for r in obj["referent_mappings"] for x in Engine._leaves(r)]

    def _select(self, roles):
        """roles: one list of expressions per role. Returns distinct rows, one tuple per role."""
        columns, conditions = [], set()
        for e in [e for role in roles for e in role]:
            column, _, condition = e.partition(" WHERE ")
            columns.append(column)
            if condition:
                conditions.add(condition.replace("==", "="))
        tables = {c.split(".")[0] for c in columns}
        assert len(tables) == 1, tables
        sql = f"SELECT DISTINCT {', '.join(columns)} FROM {tables.pop()}"
        conditions |= {f"{c} IS NOT NULL" for c in columns}
        out = []
        for row in self.rows(sql + " WHERE " + " AND ".join(sorted(conditions))):
            row, parts = list(row), []
            for role in roles:
                values = tuple(row[: len(role)])
                parts.append(values[0] if len(values) == 1 else values)
                del row[: len(role)]
            out.append(tuple(parts))
        return out

    def populate(self):
        """Returns ({concept: set of objects}, {'Concept.relationship': set of links})."""
        objects, links = {}, {}
        for m in self.mapping["concept_mappings"]:
            concept = m["concept"]
            if not {t.split(".")[0] for o in m["object_mappings"] for t in self._leaves(o)} <= set(self.datasets):
                continue
            objects[concept] = {r[0] for o in m["object_mappings"] for r in self._select([self._leaves(o)])}

            def walk(node, prefix):
                roles = prefix + [self._leaves(node["object_mapping"])]
                if "relationship" in node:
                    links.setdefault(f"{concept}.{node['relationship']}", set()).update(self._select(roles))
                for child in node.get("children", []):
                    walk(child, roles)

            for node in m["link_mappings"]:
                used = {t.split(".")[0] for t in re.findall(r"\b([a-z_]+)\.[a-z_]+", str(node))}
                if used <= set(self.datasets) | {"Blockchain", "DigitalAsset"}:
                    walk(node, [])
        return objects, links

    def members(self, filled, name):
        """Objects of a concept, following derivations such as "Parent.rel == 'VALUE'"."""
        concept = concepts(self.ontology)[name]
        if "derived_by" not in concept:
            return filled[0].get(name, set())
        relation, value = re.fullmatch(r"\w+\.(\w+) == '(\w+)'", concept["derived_by"][0]).groups()
        links = filled[1].get(f"{root_of(self.ontology, name)}.{relation}", ())
        return {a for a, v in links if v == value} & self.members(filled, concept["extends"][0])
