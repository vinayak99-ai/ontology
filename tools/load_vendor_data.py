"""Turns vendor files into asset_daily and deployment_daily, using our identifiers.

    python tools/load_vendor_data.py VENDOR_DIR DATA_DIR

VENDOR_DIR has one folder per vendor, named as in the identifier tables:

    vendor_x/asset_daily.parquet        vendor_asset_id, date, and any of our asset_daily fields
    vendor_x/deployment_daily.parquet   date, any of our deployment_daily fields, and either
                                        vendor_deployment_id, or vendor_chain_id + contract_address

DATA_DIR holds our reference tables. The script REPLACES asset_daily.parquet and
deployment_daily.parquet there, and also writes:

    value_sources.parquet   which vendor each value came from
    review_list.csv         vendor identifiers that were left out, and why

Values must already be in our units and column names.
"""
import os
import sys
from pathlib import Path

import duckdb

from engine import load

TABLES = {"asset_daily": ["asset_id"], "deployment_daily": ["chain_id", "contract_address"]}
REFERENCE = ["assets", "token_deployments", "asset_identifiers", "deployment_identifiers", "chain_identifiers", "source_priority"]
TYPES = {"Decimal": "DOUBLE", "Integer": "BIGINT"}


class LoadError(ValueError):
    """The identifier tables or vendor files contradict themselves. Nothing is written."""


def text(value):
    return "'" + str(value).replace("'", "''") + "'"


def same_address(a, b):
    """Hexadecimal addresses ignore case. Others, such as Solana's, do not."""
    plain = lambda x: f"CASE WHEN {x} ILIKE '0x%' THEN lower({x}) ELSE {x} END"
    return f"{plain(a)} = {plain(b)}"


def value_fields(table):
    """Fields a vendor supplies: not keys, dates or fields calculated from others."""
    d = next(d for d in load("semantic_model")["datasets"] if d["name"] == table)
    return {f["name"]: TYPES[f["datatype"]] for f in d["fields"] if f["datatype"] in TYPES and f["expression"]["sql"] == f["name"]}


def check_identifiers(con):
    for table, key in [("asset_identifiers", "vendor_asset_id"), ("deployment_identifiers", "vendor_deployment_id"), ("chain_identifiers", "vendor_chain_id")]:
        bad = con.execute(f"""
            SELECT DISTINCT a.vendor, a.{key} FROM {table} a JOIN {table} b
              ON a.vendor = b.vendor AND a.{key} = b.{key} AND a.valid_from < b.valid_from
             AND b.valid_from <= coalesce(a.valid_to, DATE '9999-12-31')
            WHERE a.status = 'CONFIRMED' AND b.status = 'CONFIRMED' ORDER BY ALL LIMIT 5""").fetchall()
        if bad:
            raise LoadError(f"{table}: these vendor identifiers have overlapping dates, so they point to two things at once: {bad}")
    bad = con.execute("SELECT table_name, field_name, priority FROM source_priority GROUP BY ALL HAVING count(*) > 1 ORDER BY ALL").fetchall()
    if bad:
        raise LoadError(f"source_priority: two vendors share the same priority for {bad}")


def identify(con, table, vendor, columns):
    """SQL giving our key for every vendor row, and the reason when there is none."""
    def link(identifiers, theirs):
        on = f"i.vendor = {text(vendor)} AND i.{theirs} = CAST(f.{theirs} AS VARCHAR)"
        valid = "i.status = 'CONFIRMED' AND CAST(f.date AS DATE) BETWEEN i.valid_from AND coalesce(i.valid_to, DATE '9999-12-31')"
        reason = f"""CASE WHEN i.vendor IS NOT NULL THEN NULL
            WHEN EXISTS (SELECT 1 FROM {identifiers} i WHERE {on} AND i.status = 'CONFIRMED') THEN 'outside the dates the link is valid'
            WHEN EXISTS (SELECT 1 FROM {identifiers} i WHERE {on}) THEN 'link is waiting for review'
            ELSE 'not linked to anything' END"""
        return f"LEFT JOIN {identifiers} i ON {on} AND {valid}", reason

    if table == "asset_daily":
        if "vendor_asset_id" not in columns:
            raise LoadError(f"{vendor}/{table}: needs a vendor_asset_id column")
        join, reason = link("asset_identifiers", "vendor_asset_id")
        return f"""SELECT f.*, CAST(f.vendor_asset_id AS VARCHAR) AS _theirs, a.asset_id AS _asset_id,
            coalesce({reason}, CASE WHEN a.asset_id IS NULL THEN 'asset is not on the coverage list' END) AS _reason
            FROM feed f {join} LEFT JOIN assets a ON a.asset_id = i.asset_id"""
    covered = "(SELECT t.* FROM token_deployments t JOIN assets USING (asset_id))"
    if "vendor_deployment_id" in columns:
        join, reason = link("deployment_identifiers", "vendor_deployment_id")
        theirs, address = "CAST(f.vendor_deployment_id AS VARCHAR)", "i.contract_address"
    elif {"vendor_chain_id", "contract_address"} <= columns:
        join, reason = link("chain_identifiers", "vendor_chain_id")
        theirs, address = "CAST(f.vendor_chain_id AS VARCHAR) || ':' || f.contract_address", "f.contract_address"
    else:
        raise LoadError(f"{vendor}/{table}: needs vendor_deployment_id, or vendor_chain_id and contract_address")
    skip = "* EXCLUDE (contract_address)" if "contract_address" in columns else "*"
    return f"""SELECT f.{skip}, {theirs} AS _theirs, t.chain_id AS _chain_id, t.contract_address AS _contract_address,
        coalesce({reason}, CASE WHEN t.chain_id IS NULL THEN 'token is not on the coverage list' END) AS _reason
        FROM feed f {join} LEFT JOIN {covered} t ON t.chain_id = i.chain_id AND {same_address('t.contract_address', address)}"""


def build(vendor_dir, data_dir):
    """Returns (summary lines, review rows) after writing the files."""
    vendor_dir, data_dir = Path(vendor_dir), Path(data_dir)
    con = duckdb.connect()
    for name in REFERENCE:
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_parquet({text(data_dir / f'{name}.parquet')})")
    check_identifiers(con)
    con.execute("CREATE TABLE review (vendor VARCHAR, table_name VARCHAR, vendor_id VARCHAR, reason VARCHAR, first_date DATE, last_date DATE, rows BIGINT)")
    con.execute("CREATE TABLE value_sources (table_name VARCHAR, our_id VARCHAR, date DATE, field_name VARCHAR, vendor VARCHAR)")
    summary, written = [], []
    for table, key in TABLES.items():
        feeds = sorted(vendor_dir.glob(f"*/{table}.parquet"))
        if not feeds:
            continue
        fields, keys = value_fields(table), ", ".join(key)
        con.execute(f"CREATE TABLE long_{table} ({', '.join(f'{k} VARCHAR' for k in key)}, date DATE, field VARCHAR, value DOUBLE, vendor VARCHAR)")
        for path in feeds:
            vendor = path.parent.name
            con.execute(f"CREATE OR REPLACE TEMP VIEW feed AS SELECT * FROM read_parquet({text(path)})")
            columns = {r[0] for r in con.execute("DESCRIBE feed").fetchall()}
            if "date" not in columns:
                raise LoadError(f"{vendor}/{table}: needs a date column")
            con.execute(f"CREATE OR REPLACE TEMP TABLE known AS {identify(con, table, vendor, columns)}")
            con.execute(f"""INSERT INTO review SELECT {text(vendor)}, {text(table)}, _theirs, _reason, min(date), max(date), count(*)
                            FROM known WHERE _reason IS NOT NULL GROUP BY _theirs, _reason""")
            ours = ", ".join(f"_{k}" for k in key)
            twice = con.execute(f"SELECT {ours}, CAST(date AS DATE) FROM known WHERE _reason IS NULL GROUP BY ALL HAVING count(*) > 1 ORDER BY ALL LIMIT 3").fetchall()
            if twice:
                raise LoadError(f"{vendor}/{table}: more than one row for the same thing and day: {twice}. Two vendor identifiers may be linked to the same asset.")
            for field in sorted(columns & set(fields)):
                ranked = con.execute("SELECT 1 FROM source_priority WHERE table_name = ? AND field_name = ? AND vendor = ?", [table, field, vendor]).fetchone()
                if not ranked:
                    summary.append(f"Ignored {table}.{field} from {vendor}: not in source_priority")
                    continue
                con.execute(f"INSERT INTO long_{table} SELECT {ours}, CAST(date AS DATE), {text(field)}, {field}, {text(vendor)} FROM known WHERE _reason IS NULL AND {field} IS NOT NULL")
        con.execute(f"""CREATE TABLE best AS SELECT l.* FROM long_{table} l JOIN source_priority p
                        ON p.table_name = {text(table)} AND p.field_name = l.field AND p.vendor = l.vendor
                        QUALIFY row_number() OVER (PARTITION BY {keys}, date, field ORDER BY p.priority) = 1""")
        wide = ", ".join(f"CAST(max(value) FILTER (WHERE field = {text(f)}) AS {t}) AS {f}" for f, t in fields.items())
        con.execute(f"CREATE TABLE {table} AS SELECT {keys}, date, {wide} FROM best GROUP BY {keys}, date ORDER BY ALL")
        con.execute(f"INSERT INTO value_sources SELECT {text(table)}, concat_ws(':', {keys}), date, field, vendor FROM best")
        con.execute("DROP TABLE best")
        summary.append(f"{table}: {con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]} rows from {len(feeds)} vendors")
        written.append(table)
    if not written:
        raise LoadError(f"No vendor files found in {vendor_dir}")
    outputs = [(f"SELECT * FROM {t}", f"{t}.parquet", "parquet") for t in written]
    outputs += [("SELECT * FROM value_sources ORDER BY ALL", "value_sources.parquet", "parquet"), ("SELECT * FROM review ORDER BY ALL", "review_list.csv", "csv, header")]
    for sql, name, kind in outputs:  # write everything first, then swap in, so a failure leaves the old files
        con.execute(f"COPY ({sql}) TO {text(data_dir / (name + '.new'))} (FORMAT {kind})")
    for _, name, _ in outputs:
        os.replace(data_dir / (name + ".new"), data_dir / name)
    return summary, con.execute("SELECT * FROM review ORDER BY ALL").fetchall()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        lines, review = build(*sys.argv[1:])
    except LoadError as e:
        sys.exit(f"Nothing was changed. {e}")
    print("\n".join(lines))
    print(f"{len(review)} vendor identifiers left out" + (": see review_list.csv" if review else ""))
