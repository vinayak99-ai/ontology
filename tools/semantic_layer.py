"""Answers metric questions from digital_assets.semantic_model.yaml.

Our YAML holds the definitions. boring-semantic-layer builds and runs the query,
including joins that must not double count. This file connects the two and adds
period-end values, which boring-semantic-layer has no built-in support for.

    layer = SemanticLayer("sample_data")
    layer.query(["tvl"], group_by=["protocols.protocol_type"], end="2026-01-31")
"""
import datetime
import math
import re
from pathlib import Path

import boring_semantic_layer as bsl
import ibis
import sqlglot
from sqlglot import exp

from engine import load

GRAINS = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}
OPERATORS = {
    "=": lambda c, v: c == v, "!=": lambda c, v: c != v,
    ">": lambda c, v: c > v, ">=": lambda c, v: c >= v, "<": lambda c, v: c < v, "<=": lambda c, v: c <= v,
    "in": lambda c, v: c.isin(v), "not_in": lambda c, v: ~c.isin(v),
    "is_empty": lambda c, v: c.isnull(), "is_not_empty": lambda c, v: c.notnull(),
}
MAX_ROWS = 1000


class QueryError(ValueError):
    """The question cannot be answered safely. The message says what to do instead."""


def to_ibis(node, column):
    """Turns a metric's SQL into an Ibis expression. column(table, name) finds a column."""
    go = lambda n: to_ibis(n, column)
    if isinstance(node, exp.Column):
        return column(node.table, node.name)
    if isinstance(node, exp.Paren):
        return go(node.this)
    if isinstance(node, exp.Literal):
        return node.this if node.is_string else float(node.this)
    if isinstance(node, exp.Boolean):
        return node.this
    if isinstance(node, exp.Filter) and isinstance(node.this, exp.Sum):
        return go(node.this.this).sum(where=go(node.expression.this))
    if isinstance(node, exp.Sum):
        return go(node.this).sum()
    if isinstance(node, exp.Max):
        return go(node.this).max()
    if isinstance(node, exp.Abs):
        return go(node.this).abs()
    if isinstance(node, exp.Count) and isinstance(node.this, exp.Distinct):
        return go(node.this.expressions[0]).nunique()
    if isinstance(node, exp.Count) and isinstance(node.this, exp.Column):
        return go(node.this).count()
    if isinstance(node, exp.Nullif):
        return go(node.this).nullif(go(node.expression))
    if isinstance(node, exp.Case) and len(node.args["ifs"]) == 1 and not node.args.get("default") and not node.this:
        branch = node.args["ifs"][0]
        return ibis.ifelse(go(branch.this), go(branch.args["true"]), ibis.null())
    pairs = {exp.Div: "/", exp.Mul: "*", exp.Sub: "-", exp.Add: "+", exp.EQ: "==", exp.LTE: "<="}
    if type(node) in pairs:
        a, b = go(node.this), go(node.expression)
        return {"/": lambda: a / b, "*": lambda: a * b, "-": lambda: a - b, "+": lambda: a + b, "==": lambda: a == b, "<=": lambda: a <= b}[pairs[type(node)]]()
    raise NotImplementedError(f"metric uses unsupported SQL: {node.sql()}")


class SemanticLayer:
    def __init__(self, data_dir):
        self.model = load("semantic_model")
        # Tables without a file are left out, with their joins and metrics, so a folder can hold only what it needs.
        present = {d["name"] for d in self.model["datasets"] if (Path(data_dir) / f"{d['name']}.parquet").exists()}
        if "assets" not in present:
            raise FileNotFoundError("assets.parquet is required: it is the coverage list")
        self.model = {**self.model, "datasets": [d for d in self.model["datasets"] if d["name"] in present],
                      "relationships": [r for r in self.model["relationships"] if r["from"] in present and r["to"] in present]}
        self.datasets = {d["name"]: d for d in self.model["datasets"]}
        base = lambda m: re.search(r"(\w+)\.\w+", m["expression"]["sql"]).group(1)
        self.metrics = {m["name"]: m for m in self.model["metrics"] if base(m) in present}
        self.base = {n: base(m) for n, m in self.metrics.items()}
        self.con = ibis.duckdb.connect()
        self.tables = {}
        for name, d in self.datasets.items():
            path = str(Path(data_dir).resolve() / f"{name}.parquet").replace("'", "''")
            cast = lambda f: f"CAST({f['expression']['sql']} AS DOUBLE)" if f["datatype"] == "Decimal" else f["expression"]["sql"]
            self.con.raw_sql(f"CREATE VIEW {name}__all AS SELECT {', '.join(f'{cast(f)} AS {f['name']}' for f in d['fields'])} FROM read_parquet('{path}')")
        for name in self.datasets:
            self._restrict_to_coverage(name)
            self.tables[name] = self.con.table(name)
        self.joins = {b: self._joins(b) for b in set(self.base.values())}
        self.links = {b: self._links(b) for b in set(self.base.values())}

    # ---- Coverage -------------------------------------------------------------
    def _coverage_link(self, name):
        """The relationship that ties each row of a table to one covered asset, if there is one."""
        for r in self.model["relationships"]:
            if r["from"] == name and r["from_columns"] == r["to_columns"] and (r["to"] == "assets" or self._coverage_link(r["to"])):
                return r
        return None

    def _restrict_to_coverage(self, name):
        """The assets table is the coverage list. Rows about any other asset are hidden from every query."""
        if name in self.con.list_tables():
            return
        r, where = self._coverage_link(name), ""
        if r:
            self._restrict_to_coverage(r["to"])
            where = f" t WHERE EXISTS (SELECT 1 FROM {r['to']} c WHERE " + " AND ".join(f"c.{k} = t.{k}" for k in r["to_columns"]) + ")"
        self.con.raw_sql(f"CREATE VIEW {name} AS SELECT * FROM {name}__all{where}")

    def asset_count(self):
        return int(self.tables["assets"].count().execute())

    def _coverage_notes(self, base):
        if self._coverage_link(base):
            key = [k for k in self.datasets[base]["primary_key"] if k != "date"]
            hidden = self.con.table(f"{base}__all").select(*key).distinct().anti_join(self.tables[base].select(*key).distinct(), key).count().execute()
            note = f"Covers only the {self.asset_count()} assets on our list, not the whole market."
            return [note + (f" {hidden} item(s) in {base} are not on the list and were left out." if hidden else "")]
        if base in ("protocol_daily", "pool_daily"):
            return ["Full protocol or pool figure, which can include assets outside our coverage list."]
        return []

    def _table_of(self, base, field):
        """The table a field such as 'assets.symbol' or 'pool_assets.symbol' comes from."""
        alias, name = field.split(".")
        if alias in self.links[base]:
            far = self.links[base][alias][2]["to"]
            return far if name in self.tables[far].columns else alias
        return base if alias == base else self.joins[base][alias][1]["to"]

    def _check_covered(self, base, filters):
        for f in filters:
            alias, name = f["field"].split(".")
            if f.get("op", "=") not in ("=", "in") or not (name == "asset_id" or name in ("symbol", "asset_name") and self._table_of(base, f["field"]) == "assets"):
                continue
            asked = f["value"] if isinstance(f.get("value"), list) else [f.get("value")]
            known = set(self.tables["assets"].select(v=ibis._[name]).execute()["v"])
            missing = [v for v in asked if v not in known]
            if missing:
                raise QueryError(f"Not in our coverage: {', '.join(map(str, missing))}. Use resolve_asset to check the spelling. Do not use another asset or source instead.")

    def resolve_asset(self, name):
        """Finds an asset on the coverage list by identifier, ticker, name or contract address."""
        a, wanted = self.tables["assets"], str(name).strip().lower()
        show = lambda t: [{k: self._plain(v) for k, v in r.items()} for r in t.select("asset_id", "symbol", "asset_name", "asset_class").order_by("asset_id").limit(10).execute().to_dict("records")]
        found = []
        if wanted:
            d = self.tables["token_deployments"]
            by_address = a.asset_id.isin(d.filter(d.contract_address.lower() == wanted).asset_id)
            found = show(a.filter((a.asset_id.lower() == wanted) | (a.symbol.lower() == wanted) | (a.asset_name.lower() == wanted) | by_address))
        exact = [r for r in found if r["asset_id"] == str(name).strip()]
        if len(found) == 1:
            return {"status": "covered", "asset": found[0]}
        if exact:
            return {"status": "covered", "asset": exact[0], "also_called_this": [r for r in found if r is not exact[0]],
                    "message": "This is an exact asset_id, but other covered assets share it as a ticker or name. Check the person did not mean one of those."}
        if found:
            return {"status": "ambiguous", "matches": found, "message": "More than one covered asset fits. Ask which one is meant."}
        close = show(a.filter(a.symbol.lower().contains(wanted) | a.asset_name.lower().contains(wanted))) if len(wanted) > 2 else []
        return {"status": "not_covered", "message": "Not in our coverage. Do not research it, and do not use another asset instead.", "similar_names": close}

    # ---- What can be joined to what ----------------------------------------
    def _joins(self, base):
        """{alias: (parent alias, relationship)} for tables reached many-to-one.

        A table playing a role, such as a fund's transfer agent, is named after
        the role, and nothing beyond it is joined.
        """
        found, queue = {}, [(base, base)]
        while queue:
            parent, table = queue.pop(0)
            for r in self.model["relationships"]:
                if r["from"] != table or r["to"] == base:
                    continue
                role = r["from_columns"] != r["to_columns"]
                alias = r["name"] if role else r["to"]
                if alias in found:
                    raise ValueError(f"two joins from {base} lead to {alias}")
                found[alias] = (parent, r)
                if not role:
                    queue.append((alias, r["to"]))
        return found

    def _links(self, base):
        """{link table: (alias it joins to, its near relationship, its far relationship)} for many-to-many links."""
        out = {}
        for name, d in self.datasets.items():
            if {f["name"] for f in d["fields"]} != set(d["primary_key"]):
                continue
            rels = [r for r in self.model["relationships"] if r["from"] == name]
            if len(rels) != 2 or rels[0]["to"] == rels[1]["to"]:
                continue
            for near, far in (rels, rels[::-1]):
                if self.joins[base].get(near["to"], ("",))[0] == base:  # only links of the thing being measured
                    out[name] = (near["to"], near, far)
        return out

    def fields(self, base):
        """{'table.field': field definition} that metrics on this table can be grouped or filtered by."""
        add = lambda alias, table: {f"{alias}.{f['name']}": f for f in self.datasets[table]["fields"] if f["datatype"] in ("String", "Boolean")}
        out = add(base, base)
        for alias, (_, r) in self.joins[base].items():
            out |= add(alias, r["to"])
        for name, (_, _, far) in self.links[base].items():
            out |= add(name, far["to"]) | add(name, name)
        return out

    # ---- Build the boring-semantic-layer model -------------------------------
    @staticmethod
    def _semantic(table, name, prefix):
        """Columns get a unique prefix, so the same table can be joined in several roles."""
        table = table.rename({f"{prefix}{c}": c for c in table.columns}) if prefix else table
        dimensions = {c[len(prefix):]: (lambda t, c=c: t[c]) for c in table.columns}
        return bsl.to_semantic_table(table, name=name).with_dimensions(**dimensions)

    def _build(self, base, metrics, aliases, grain, dates):
        table = self.tables[base].filter(dates)
        if grain:
            table = table.mutate(period=table.date.truncate(GRAINS[grain]))
        column = lambda alias, name: name if alias == base else f"{alias}__{name}"
        needed = set(aliases)
        for m in metrics:
            needed |= set(re.findall(r"(\w+)\.\w+", self.metrics[m]["expression"]["sql"])) - {base}
        links = {a for a in needed if a in self.links[base]}
        needed |= {self.links[base][a][0] for a in links}
        for alias in list(needed - links):
            while alias != base:
                needed.add(alias)
                alias = self.joins[base][alias][0]
        model = self._semantic(table, base, "")
        tree = lambda m: sqlglot.parse_one(self.metrics[m]["expression"]["sql"], dialect="duckdb")
        simple = [m for m in metrics if set(re.findall(r"(\w+)\.\w+", self.metrics[m]["expression"]["sql"])) == {base}]
        model = model.with_measures(**{m: (lambda t, q=tree(m): to_ibis(q, lambda _, c: t[c])) for m in simple})
        for alias, (parent, r) in self.joins[base].items():  # parents come first
            if alias in needed:
                pairs = list(zip(r["from_columns"], r["to_columns"]))
                on = lambda a, b, p=parent, n=alias, pairs=pairs: ibis.and_(*[a[column(p, x)] == b[f"{n}__{y}"] for x, y in pairs])
                model = model.join_one(self._semantic(self.tables[r["to"]], alias, f"{alias}__"), on=on)
        for name in sorted(links):
            alias, near, far = self.links[base][name]
            target = self.tables[far["to"]]
            link = self.tables[name].left_join(target, list(zip(far["from_columns"], far["to_columns"])))
            link = link.select(*self.tables[name].columns, *[c for c in target.columns if c not in self.tables[name].columns])
            x, y = near["to_columns"][0], near["from_columns"][0]
            model = model.join_many(self._semantic(link, name, f"{name}__"), on=lambda a, b, p=alias, n=name, x=x, y=y: a[column(p, x)] == b[f"{n}__{y}"])
        joined = [m for m in metrics if m not in simple]
        if joined:
            model = model.with_measures(**{m: (lambda t, q=tree(m): to_ibis(q, lambda a, c: t[column(a, c)])) for m in joined})
        return model, simple, column, bool(needed)

    # ---- Ask -------------------------------------------------------------------
    def query(self, metrics, group_by=(), filters=(), start=None, end=None, time_grain=None, order_by=None, descending=True, limit=200):
        metrics, group_by, filters = list(metrics), list(group_by or ()), list(filters or ())
        unknown = [m for m in metrics if m not in self.metrics]
        if unknown or not metrics:
            raise QueryError(f"Unknown metric {unknown}. Choose from: {', '.join(self.metrics)}")
        if len(set(metrics)) != len(metrics) or len(set(group_by)) != len(group_by):
            raise QueryError("List each metric and field once.")
        bases = {self.base[m] for m in metrics}
        if len(bases) > 1:
            raise QueryError("These metrics come from different tables (" + ", ".join(f"{m}: {self.base[m]}" for m in metrics) + "). Ask for each separately, then compare the results.")
        base = bases.pop()
        allowed = self.fields(base)
        for f in group_by + [f.get("field") for f in filters]:
            if f not in allowed:
                raise QueryError(f"{f!r} cannot be used with {', '.join(metrics)}. Available fields: {', '.join(allowed)}")
        if time_grain and time_grain not in GRAINS:
            raise QueryError(f"time_grain must be one of {', '.join(GRAINS)}")
        limit = max(1, min(int(limit), MAX_ROWS))
        self._check_covered(base, filters)
        start, end = self._date(start, "start"), self._date(end, "end")
        if start and end and start > end:
            raise QueryError("start is after end.")
        in_range = [c for c in [start and (ibis._.date >= ibis.date(start)), end and (ibis._.date <= ibis.date(end))] if c is not None]
        in_range = in_range or [ibis.literal(True)]

        # Period-end metrics use the last date with data in each period, the same date for every group.
        ends, notes, parts = [], self._coverage_notes(base), []
        period_end = [m for m in metrics if self.metrics[m]["ai_context"]["over_time"] == "period_end"]
        if period_end:
            t = self.tables[base].filter(in_range)
            by = [t.date.truncate(GRAINS[time_grain]).name("period")] if time_grain else []
            found = t.group_by(by).aggregate(last=t.date.max()) if by else t.aggregate(last=t.date.max())
            ends = sorted(d.date() if hasattr(d, "date") else d for d in found.execute()["last"] if d is not None and d == d)
            parts.append((period_end, [ibis._.date.isin([ibis.date(d) for d in ends])] if ends else [ibis.literal(False)]))
        rest = [m for m in metrics if m not in period_end]
        if rest:
            parts.append((rest, in_range))

        keys = (["period"] if time_grain else []) + group_by
        rows = {}
        for names, dates in parts:
            for key, values in self._run(base, names, keys, filters, time_grain, dates).items():
                rows.setdefault(key, dict(zip(keys, key)) | {m: None for m in metrics}).update(values)
        rows = list(rows.values())
        order = order_by or ("period" if time_grain else metrics[0])
        if order not in keys + metrics:
            raise QueryError(f"order_by must be one of {', '.join(keys + metrics)}")
        filled = sorted((r for r in rows if r[order] is not None), key=lambda r: r[order], reverse=descending and order != "period")
        rows = filled + [r for r in rows if r[order] is None]

        used = {f.split(".")[0] for f in group_by}
        for name in sorted(used & set(self.links[base])):
            notes.append(f"Groups from {name} overlap: the full value is repeated under each one, not split. Do not add these rows up.")
        notes += self._missing_notes(base, in_range, ends)
        notes += self._ticker_notes(base, group_by, filters)
        notes += [f"{m}: {self.metrics[m]['ai_context']['instructions']}" for m in metrics if "instructions" in self.metrics[m]["ai_context"]]
        out = {"rows": rows[:limit], "total_rows": len(rows), "truncated": len(rows) > limit, "notes": notes}
        out["definitions"] = {m: self.metrics[m]["description"] for m in metrics}
        if period_end:
            out["period_end_dates"] = [d.isoformat() for d in ends]
        return out

    def _run(self, base, metrics, keys, filters, grain, dates):
        aliases = {f.split(".")[0] for f in [k for k in keys if k != "period"] + [f["field"] for f in filters]} - {base}
        model, simple, column, joined = self._build(base, metrics, aliases, grain, dates)
        for f in filters:
            model = model.filter(self._condition(f, column))
        # After a join, boring-semantic-layer puts the table name in front of fields and measures.
        name = lambda k: (f"{base}.period" if joined else "period") if k == "period" else k if joined else k.split(".")[1]
        measure = {m: f"{base}.{m}" if joined and m in simple else m for m in metrics}
        query = model.group_by(*[name(k) for k in keys]) if keys else model
        frame = query.aggregate(*measure.values()).execute()
        return {tuple(self._plain(r[name(k)]) for k in keys): {m: self._plain(r[c]) for m, c in measure.items()} for r in frame.to_dict("records")}

    @staticmethod
    def _condition(f, column):
        op, value = f.get("op", "="), f.get("value")
        if op not in OPERATORS:
            raise QueryError(f"op must be one of {', '.join(OPERATORS)}")
        if op in ("in", "not_in") and not (isinstance(value, list) and value):
            raise QueryError(f"{op} needs a list of values")
        if op not in ("in", "not_in", "is_empty", "is_not_empty") and not isinstance(value, (str, bool)):
            raise QueryError(f"{op} needs one value")
        alias, name = f["field"].split(".")
        return lambda t: OPERATORS[op](t[column(alias, name)], value)

    def _missing_notes(self, base, in_range, ends):
        """Says so when something has data in the period but not on its last date."""
        if not ends:
            return []
        key = [k for k in self.datasets[base]["primary_key"] if k != "date"]
        t = self.tables[base].filter(in_range)
        things = t.select(*key).distinct()
        missing = things.anti_join(t.filter(t.date == ibis.date(ends[-1])).select(*key).distinct(), key)
        count = missing.count().execute()
        if not count:
            return []
        names = ["/".join(map(str, row)) for row in missing.order_by(key).limit(5).execute().itertuples(index=False)]
        return [f"{count} of {things.count().execute()} in {base} have no data on {ends[-1]}, so period-end values leave them out: {', '.join(names)}{' and others' if count > 5 else ''}. This check ignores filters."]

    def _ticker_notes(self, base, group_by, filters):
        asked = {v for f in filters if f["field"].endswith(".symbol") and f.get("op", "=") in ("=", "in") for v in (f["value"] if isinstance(f["value"], list) else [f["value"]])}
        for f in group_by + [f["field"] for f in filters]:
            alias, name = f.split(".")
            if name == "symbol":
                t = self.tables["assets"]
                shared = t.group_by("symbol").aggregate(n=t.asset_id.nunique()).filter(ibis._.n > 1).execute()["symbol"].tolist()
                shared = [x for x in shared if not asked or x in asked]
                if shared:
                    return [f"These tickers belong to more than one asset, so their values are combined: {', '.join(sorted(shared))}. Use {alias}.asset_id to separate them."]
        return []

    @staticmethod
    def _date(value, name):
        if value is None or isinstance(value, datetime.date):
            return value
        try:
            return datetime.date.fromisoformat(value)
        except (TypeError, ValueError):
            raise QueryError(f"{name} must be a date such as 2026-01-31") from None

    @staticmethod
    def _plain(v):
        if v is None or v != v:
            return None
        if hasattr(v, "isoformat"):
            return v.isoformat()[:10]
        v = v.item() if hasattr(v, "item") else v
        return None if isinstance(v, float) and not math.isfinite(v) else v

    def compare(self, metrics, current, previous, group_by=(), filters=()):
        """current and previous are (start, end) pairs."""
        now, before = (self.query(metrics, group_by, filters, *p, limit=MAX_ROWS) for p in (current, previous))
        if now["truncated"] or before["truncated"]:
            raise QueryError(f"More than {MAX_ROWS} groups. Add a filter.")
        key = lambda r: tuple(r[g] for g in group_by)
        a, b = {key(r): r for r in now["rows"]}, {key(r): r for r in before["rows"]}
        rows = []
        for k in list(a) + [k for k in b if k not in a]:
            row = dict(zip(group_by, k))
            for m in metrics:
                x, y = a.get(k, {}).get(m), b.get(k, {}).get(m)
                both = x is not None and y is not None
                row[m] = {"current": x, "previous": y, "change": x - y if both else None, "change_fraction": (x - y) / abs(y) if both and y else None}
            rows.append(row)
        out = {"rows": rows, "notes": now["notes"], "definitions": now["definitions"]}
        if "period_end_dates" in now:
            out["period_end_dates"] = {"current": now["period_end_dates"], "previous": before["period_end_dates"]}
        return out

    def date_range(self, metric):
        if metric not in self.metrics:
            raise QueryError(f"Unknown metric {metric!r}. Choose from: {', '.join(self.metrics)}")
        t = self.tables[self.base[metric]]
        r = t.aggregate(first=t.date.min(), last=t.date.max()).execute().iloc[0]
        return {"first": self._plain(r["first"]), "last": self._plain(r["last"])}

    def values(self, metric, field, search=None, limit=50):
        base = self.base.get(metric)
        if not base or field not in self.fields(base):
            raise QueryError(f"{field!r} cannot be used with {metric!r}. Use describe_metric to see its fields.")
        name, table = field.split(".")[1], self._table_of(base, field)
        column = self.tables[table][name].cast("string")
        found = self.tables[table].select(v=column).distinct().filter(ibis._.v.notnull())
        if search:
            found = found.filter(ibis._.v.lower().contains(search.lower()))
        limit = max(1, min(int(limit), MAX_ROWS))
        values = found.order_by("v").limit(limit + 1).execute()["v"].tolist()
        return {"values": values[:limit], "truncated": len(values) > limit}
