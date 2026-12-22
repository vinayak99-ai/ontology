"""Tests for the ontology, semantic model and mapping.

Against the fictional sample data:   pytest tests
Against your own Parquet files:      DATA_DIR=/path/to/parquet pytest tests
Include the official validators:     OSSIE_DIR=/path/to/apache/ossie pytest tests
"""
import os
import re
import subprocess
import sys
from collections import Counter

import pytest

from engine import ROOT, Engine, concepts, root_of
from sample_data import TABLES, write

OWN_DATA = os.environ.get("DATA_DIR")
sample_only = pytest.mark.skipif(bool(OWN_DATA), reason="expected values apply to the sample data only")


@pytest.fixture(scope="session")
def e(tmp_path_factory):
    return Engine(OWN_DATA or write(tmp_path_factory.mktemp("data")))


@pytest.fixture(scope="session")
def filled(e):
    return e.populate()


@pytest.fixture(scope="session")
def demo(tmp_path_factory):
    """The fictional research data from demo_data/generate.py, which fills the research tables the small sample leaves out."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("generate", ROOT / "demo_data" / "generate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    folder, _ = mod.write(tmp_path_factory.mktemp("demo"))
    return Engine(folder)


@pytest.fixture(scope="session")
def demo_filled(demo):
    return demo.populate()


@pytest.mark.skipif(not os.environ.get("OSSIE_DIR"), reason="set OSSIE_DIR to run the official validators")
@pytest.mark.parametrize("kind,schema", [("ontology", "ontology/ontology.json"), ("semantic_model", "core-spec/ossie-schema.json"), ("mapping", "ontology/mapping.json")])
def test_official_validator(kind, schema):
    ossie = os.environ["OSSIE_DIR"]
    run = subprocess.run([sys.executable, f"{ossie}/validation/validate.py", str(ROOT / f"digital_assets.{kind}.yaml"), "--schema", f"{ossie}/{schema}"], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr


# ---- The three files agree with each other ---------------------------------
def test_every_relationship_is_mapped_or_derived(e, filled, demo_filled):
    for c in e.ontology["concepts"]:
        for r in c.get("relationships", []):
            key = f"{c['name']}.{r['name']}"
            identifies = r["name"] in c.get("identify_by", [])
            assert key in filled[1] or key in demo_filled[1] or identifies or "derived_by" in r, key


def test_demo_data_fills_every_table(demo):
    assert {d["name"] for d in demo.model["datasets"]} == set(demo.datasets), "the demo data has a file for every table"


# ---- The same data rules hold on the research data ----------------------------
def test_research_data_keys_and_joins(demo):
    for name, d in demo.datasets.items():
        key = ", ".join(d["primary_key"])
        assert not demo.rows(f"SELECT {key} FROM {name} GROUP BY ALL HAVING COUNT(*) > 1"), name
        assert not demo.rows(f"SELECT 1 FROM {name} WHERE " + " OR ".join(f"{k} IS NULL" for k in d["primary_key"])), name
    for r in demo.model["relationships"]:
        if r["to"] == "assets":
            continue  # rows about assets outside coverage are there on purpose; the semantic layer hides them
        on = " AND ".join(f"a.{x} = b.{y}" for x, y in zip(r["from_columns"], r["to_columns"]))
        present = " AND ".join(f"a.{x} IS NOT NULL" for x in r["from_columns"])
        assert not demo.rows(f"SELECT 1 FROM {r['from']} a WHERE {present} AND NOT EXISTS (SELECT 1 FROM {r['to']} b WHERE {on})"), r["name"]


def test_research_data_follows_the_ontology(demo, demo_filled):
    for c in demo.ontology["concepts"]:
        for r in c.get("relationships", []):
            links = demo_filled[1].get(f"{c['name']}.{r['name']}", set())
            if "multiplicity" in r:
                assert all(n == 1 for n in Counter(l[:-1] for l in links).values()), (c["name"], r["name"])


# ---- Data quality: also useful on your own data ------------------------------
def test_primary_keys_are_unique_and_filled(e):
    for name, d in e.datasets.items():
        key = ", ".join(d["primary_key"])
        assert not e.rows(f"SELECT {key} FROM {name} GROUP BY ALL HAVING COUNT(*) > 1"), name
        assert not e.rows(f"SELECT 1 FROM {name} WHERE " + " OR ".join(f"{k} IS NULL" for k in d["primary_key"])), name


def test_joins_find_their_target(e):
    for r in e.model["relationships"]:
        on = " AND ".join(f"a.{x} = b.{y}" for x, y in zip(r["from_columns"], r["to_columns"]))
        present = " AND ".join(f"a.{x} IS NOT NULL" for x in r["from_columns"])
        missing = e.rows(f"SELECT a.* FROM {r['from']} a WHERE {present} AND NOT EXISTS (SELECT 1 FROM {r['to']} b WHERE {on})")
        assert not missing, (r["name"], missing[:3])


# ---- Ontology rules hold on the data ------------------------------------------
def test_classification_values_are_allowed(e, filled):
    allowed = {}
    for c in e.ontology["concepts"]:
        if c["type"] == "ValueType" and "==" in c.get("requires", [""])[0]:
            allowed[c["name"]] = set(re.findall(r"== '(\w+)'", c["requires"][0]))
    assert len(allowed) >= 12
    for c in e.ontology["concepts"]:
        for r in c.get("relationships", []):
            player = r.get("roles", [{}])[-1].get("concept")
            if player in allowed:
                used = {link[-1] for link in filled[1].get(f"{c['name']}.{r['name']}", ())}
                assert used <= allowed[player], (player, used - allowed[player])


def test_multiplicities(e, filled):
    for c in e.ontology["concepts"]:
        for r in c.get("relationships", []):
            links = filled[1].get(f"{c['name']}.{r['name']}", set())
            if "multiplicity" in r:
                assert all(n == 1 for n in Counter(l[:-1] for l in links).values()), (c["name"], r["name"])
            if r.get("multiplicity") == "OneToOne":
                assert all(n == 1 for n in Counter(l[-1] for l in links).values()), (c["name"], r["name"])


def test_required_relationships_are_present(e, filled):
    checked = 0
    for c in e.ontology["concepts"]:
        if c["type"] != "EntityType":
            continue
        root = root_of(e.ontology, c["name"])
        ids = concepts(e.ontology)[root]["identify_by"]
        for rule in c.get("requires", []):
            names = [part.split(".")[1] for part in rule.split(" OR ")]
            if set(names) <= set(ids):
                continue  # part of the key, covered by the primary key test
            having = {l[0] for n in names for l in filled[1].get(f"{root}.{n}", ())}
            lacking = e.members(filled, c["name"]) - having
            assert not lacking, (rule, sorted(lacking)[:5])
            checked += 1
    assert checked >= 7


def test_assets_never_point_to_themselves(filled):
    for name in ["DigitalAsset.wraps", "DigitalAsset.bridged_from", "DigitalAsset.staking_receipt_for", "Blockchain.settles_on"]:
        assert all(a != b for a, b in filled[1].get(name, ())), name


# ---- Metrics ------------------------------------------------------------------
DAY2 = "{t}.date = DATE '2026-01-02'"

# Worked out by hand from sample_data.py, for both days together.
EXPECTED = {
    "avg_market_cap": ((100000 + 200000 + 50000 + 1000 + 11000 + 10000 + 10000 + 10000 + 30000 + 60000) + (110000 + 200000 + 49500 + 800 + 11000 + 15000 + 10000 + 11000 + 40000 + 60000)) / 2,
    "avg_market_cap_ex_claims": (462000 + 486300) / 2,
    "avg_stablecoin_market_cap": (62000 + 61300) / 2,
    "asset_volume": 82000,
    "asset_turnover": 82000 / (482000 + 507300),
    "max_peg_deviation_bps": 2000,
    "avg_supply_on_chain": (50000 + 49500) / 2,
    "avg_tvl": (26000 + 27000) / 2,
    "protocol_volume": 24000,
    "total_revenue": 90,
    "protocol_revenue": 16,
    "take_rate": 16 / 90,
    "annualised_protocol_revenue": 16 * 365 / 2,
    "lending_utilisation": 9000 / 20000,
    "daily_active_accounts": (60 + 84) / 2,
    "avg_pool_tvl": (26000 + 27000) / 2,
    "pool_fee_apr": 74 * 365 / 53000,
    "avg_fund_aum": (160000 + 170000) / 2,
    "fund_tokenized_share": 190000 / 330000,
    "fund_net_flows": 20000 - 6000,
    "fund_net_yield": (0.04 * 210000 + 0.05 * 120000) / 330000,
    "fees_to_tvl": 90 * 365 / 53000,
    "protocol_revenue_to_tvl": 16 * 365 / 53000,
    "exploit_losses": 1000,
    "incident_count": 2,
}


# Period-end metrics, worked out for 2 January.
EXPECTED_DAY2 = {
    "market_cap": 507300, "market_cap_ex_claims": 486300, "stablecoin_market_cap": 61300,
    "supply_on_chain": 49500, "tvl": 27000, "pool_tvl": 27000, "fund_aum": 170000,
}


@sample_only
def test_every_metric_has_an_expected_value(e):
    assert set(e.metrics) == set(EXPECTED) | set(EXPECTED_DAY2), "metrics on tables in the sample data; research metrics are checked on the demo data"


@sample_only
@pytest.mark.parametrize("name", sorted(EXPECTED_DAY2))
def test_period_end_metric_needs_one_date(e, name):
    base = re.search(r"(\w+)\.\w+", e.metrics[name]).group(1)
    assert e.metric(name, where=DAY2.format(t=base)) == EXPECTED_DAY2[name]
    assert e.metric(name) is None, "no value is better than one added up over dates"


def test_every_metric_says_how_it_behaves_over_time(e):
    for m in e.model["metrics"]:
        over = m["ai_context"]["over_time"]
        assert over in ("period_end", "average", "sum", "maximum")
        assert (over == "period_end") == m["expression"]["sql"].startswith("CASE WHEN COUNT(DISTINCT"), m["name"]


@sample_only
@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_metric(e, name):
    assert e.metric(name) == pytest.approx(EXPECTED[name], rel=1e-9)


@sample_only
def test_snapshot_on_one_day_is_that_days_total(e):
    assert e.metric("tvl", where=DAY2.format(t="protocol_daily")) == 27000
    assert e.metric("market_cap", where=DAY2.format(t="asset_daily")) == 507300


@sample_only
def test_research_questions(e):
    day = DAY2.format(t="asset_daily")
    peg = e.metric("stablecoin_market_cap", ["assets.peg_mechanism"], day + " AND assets.asset_class = 'STABLECOIN'")
    assert peg == {"FIAT_BACKED": 60500, "ALGORITHMIC": 800}
    assert e.metric("supply_on_chain", ["blockchains.chain_name"], DAY2.format(t="deployment_daily")) == {"Alder": 34650, "Cedar": 14850}
    assert e.metric("fund_net_flows", ["tokenized_funds.regime"]) == {"REGISTERED_40_ACT": 14000, "PRIVATE_3C7": 0}
    assert e.metric("exploit_losses", ["security_incidents.attack_vector"]) == {"PRICE_MANIPULATION": 700, "FLASH_LOAN": 300}


@sample_only
def test_shared_ticker_stays_two_assets(e):
    caps = e.metric("market_cap", ["assets.asset_id"], DAY2.format(t="asset_daily") + " AND assets.symbol = 'USDX'")
    assert caps == {"usdx": 49500, "usdx-old": 800}


def test_unsafe_join_is_refused(e):
    """pool_assets would repeat pool rows and inflate TVL."""
    with pytest.raises(ValueError):
        e.metric("pool_tvl", ["pool_assets.asset_id"])


def test_ambiguous_join_is_refused(e):
    """A fund has four links to legal_entities, so the role must be chosen explicitly."""
    with pytest.raises(ValueError):
        e.metric("fund_aum", ["legal_entities.entity_name"])


@sample_only
def test_derived_subtypes(e, filled):
    assert e.members(filled, "Stablecoin") == {"usdx", "usdx-old", "eurx"}
    assert e.members(filled, "AlgorithmicStablecoin") == {"usdx-old"}
    assert e.members(filled, "Layer2Blockchain") == {"cedar"}
    assert filled[1]["TokenizedFund.transfer_agent"] == {("f-gov", "e-agent")}
