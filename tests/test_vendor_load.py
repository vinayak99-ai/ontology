"""Tests for turning vendor files into our tables."""
import csv

import duckdb
import pytest

import sample_data
from engine import Engine
from load_vendor_data import LoadError, build


def rows(path):
    return duckdb.sql(f"SELECT * FROM read_parquet('{path}') ORDER BY ALL").fetchall()


@pytest.fixture
def folders(tmp_path):
    return sample_data.write_vendor_feeds(tmp_path / "vendors"), sample_data.write(tmp_path / "data")


def rewrite(folder, table, change):
    """Writes one reference table again after change(rows)."""
    columns, old = sample_data.TABLES[table]
    sample_data._write(folder, {table: (columns, change(list(old)))})


def test_values_come_from_the_right_vendor(folders):
    vendors, data = folders
    summary, _ = build(vendors, data)
    daily = {(r[0], str(r[1])): r[2:] for r in duckdb.sql(f"SELECT asset_id, date, price_usd, circulating_supply, volume_usd FROM '{data}/asset_daily.parquet'").fetchall()}
    assert daily == {
        ("ald", "2026-01-01"): (100, 1000, None),  # price from alpha, supply from bravo
        ("ald", "2026-01-02"): (110, 1000, None),  # alpha has no price, so bravo fills the gap
        ("usdx", "2026-01-01"): (1, 50000, None),
        ("usdx", "2026-01-02"): (0.99, 49000, None),  # bravo has no row
        ("swp", "2026-01-01"): (2, 5000, None), ("eurx", "2026-01-02"): (1.1, 10000, None),  # vendor reused 104
    }
    assert "Ignored asset_daily.volume_usd from alpha_data: not in source_priority" in summary
    sources = duckdb.sql(f"SELECT field_name, vendor FROM '{data}/value_sources.parquet' WHERE our_id = 'ald' AND date = '2026-01-02' ORDER BY 1").fetchall()
    assert sources == [("circulating_supply", "bravo_data"), ("price_usd", "bravo_data")]


def test_left_out_identifiers_are_listed(folders):
    _, review = build(*folders)
    assert {(r[0], r[1], r[2], r[3]) for r in review} == {
        ("alpha_data", "asset_daily", "103", "link is waiting for review"), ("alpha_data", "asset_daily", "999", "not linked to anything"),
        ("alpha_data", "deployment_daily", "9999", "not linked to anything"), ("bravo_data", "asset_daily", "mystery", "not linked to anything"),
        ("bravo_data", "deployment_daily", "elm:sample-1", "not linked to anything"), ("bravo_data", "deployment_daily", "cedar-l2:SAMPLE-1", "token is not on the coverage list"),
    }
    with open(folders[1] / "review_list.csv") as f:
        assert len(list(csv.DictReader(f))) == len(review)


def test_chain_and_address(folders):
    vendors, data = folders
    build(vendors, data)
    got = duckdb.sql(f"SELECT chain_id, contract_address, supply, holder_accounts FROM '{data}/deployment_daily.parquet' ORDER BY 1").fetchall()
    assert got == [("alder", "sample-1", 40000, 90), ("cedar", "sample-1", 9000, 30)]


def test_hexadecimal_addresses_ignore_case(folders):
    vendors, data = folders
    rewrite(data, "token_deployments", lambda r: r + [("alder", "0xAbC1", "eurx", "ERC-20"), ("birch", "AbC1", "eurx", "other")])
    rewrite(data, "chain_identifiers", lambda r: r + [("bravo_data", "birch", "birch", "2020-01-01", None, "CONFIRMED", "x")])
    feeds = {"bravo_data": {"deployment_daily": ("vendor_chain_id VARCHAR, contract_address VARCHAR, date DATE, supply DOUBLE", [
        ("alder-mainnet", "0xabc1", "2026-01-01", 5), ("birch", "abc1", "2026-01-01", 6)])}}
    _, review = build(sample_data.write_vendor_feeds(vendors.parent / "hex", feeds), data)
    assert [r[:3] for r in rows(data / "deployment_daily.parquet")] == [("alder", "0xAbC1", rows(data / "deployment_daily.parquet")[0][2])]
    assert [r[2] for r in review] == ["birch:abc1"]


def test_dates_outside_a_link_are_left_out(folders):
    vendors, data = folders
    rewrite(data, "asset_identifiers", lambda r: [x for x in r if x[2] != "eurx"])
    _, review = build(vendors, data)
    assert ("104", "outside the dates the link is valid") in {(r[2], r[3]) for r in review}


def test_asset_removed_from_the_list_is_left_out(folders):
    vendors, data = folders
    rewrite(data, "assets", lambda r: [x for x in r if x[0] != "ald"])
    _, review = build(vendors, data)
    assert ("101", "asset is not on the coverage list") in {(r[2], r[3]) for r in review}
    assert "ald" not in {r[0] for r in rows(data / "asset_daily.parquet")}


@pytest.mark.parametrize("table,extra,message", [
    ("asset_identifiers", ("alpha_data", "101", "bir", "2025-01-01", None, "CONFIRMED", "x"), "overlapping dates"),
    ("asset_identifiers", ("alpha_data", "999", "ald", "2025-01-01", None, "CONFIRMED", "x"), "more than one row"),
    ("source_priority", ("asset_daily", "price_usd", "charlie_data", 1), "same priority"),
])
def test_contradictions_change_nothing(folders, table, extra, message):
    vendors, data = folders
    rewrite(data, table, lambda r: r + [extra])
    before = rows(data / "asset_daily.parquet")
    with pytest.raises(LoadError, match=message):
        build(vendors, data)
    assert rows(data / "asset_daily.parquet") == before
    assert not list(data.glob("*.new")) and not (data / "review_list.csv").exists()


def test_loaded_data_answers_a_question(folders):
    vendors, data = folders
    build(vendors, data)
    value = Engine(data).metric("market_cap", where="asset_daily.date = DATE '2026-01-01'")
    assert value == 100 * 1000 + 1 * 50000 + 2 * 5000
