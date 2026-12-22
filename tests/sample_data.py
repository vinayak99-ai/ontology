"""Writes small FICTIONAL Parquet files matching the semantic model.

Every name and number is invented. Nothing here describes a real asset,
protocol, fund or company.

    python tests/sample_data.py sample_data/

Vendor files for tools/load_vendor_data.py go to sample_data/vendor_files/.
"""
import sys
from pathlib import Path

import duckdb

DATES = ["2026-01-01", "2026-01-02"]

# table -> (columns with SQL types, rows)
TABLES = {
    "blockchains": ("chain_id VARCHAR, chain_name VARCHAR, layer VARCHAR, consensus VARCHAR, settles_on_chain_id VARCHAR, fee_asset_id VARCHAR", [
        ("alder", "Alder", "L1", "PROOF_OF_STAKE", None, "ald"),
        ("birch", "Birch", "L1", "PROOF_OF_WORK", None, "bir"),
        ("cedar", "Cedar", "L2", "ROLLUP", "alder", "ald"),
    ]),
    "legal_entities": ("entity_id VARCHAR, entity_name VARCHAR, lei VARCHAR, jurisdiction VARCHAR, role VARCHAR", [
        ("e-mint", "Sample Mint Ltd", None, "IE", "Stablecoin issuer"),
        ("e-manager", "Sample Fund Manager LLC", None, "US", "Fund manager"),
        ("e-agent", "Sample Transfer Agent LLC", None, "US", "Transfer agent"),
        ("e-bank", "Sample Custody Bank", None, "US", "Custodian"),
    ]),
    "tokenized_funds": ("fund_id VARCHAR, fund_name VARCHAR, regime VARCHAR, eligible_investor VARCHAR, ledger_role VARCHAR, minimum_investment_usd DECIMAL(38,6), manager_entity_id VARCHAR, transfer_agent_entity_id VARCHAR, administrator_entity_id VARCHAR, custodian_entity_id VARCHAR", [
        ("f-gov", "Sample Government Money Fund", "REGISTERED_40_ACT", "RETAIL", "SECONDARY", 1, "e-manager", "e-agent", "e-bank", "e-bank"),
        # Private fund that does not disclose its transfer agent.
        ("f-priv", "Sample Private Liquidity Fund", "PRIVATE_3C7", "QUALIFIED_PURCHASER", "UNDISCLOSED", 100000, "e-manager", None, None, "e-bank"),
    ]),
    # usdx and usdx-old share a ticker on purpose.
    "assets": ("asset_id VARCHAR, symbol VARCHAR, asset_name VARCHAR, dti_code VARCHAR, asset_class VARCHAR, supply_policy VARCHAR, issuer_entity_id VARCHAR, peg_currency VARCHAR, peg_mechanism VARCHAR, fund_id VARCHAR, sector VARCHAR, primary_chain_id VARCHAR", [
        ("ald", "ALD", "Alder Coin", None, "NATIVE_COIN", "INFLATIONARY", None, None, None, None, "Layer 1", "alder"),
        ("bir", "BIR", "Birch Coin", None, "NATIVE_COIN", "FIXED", None, None, None, None, "Layer 1", "birch"),
        ("usdx", "USDX", "Sample Dollar", None, "STABLECOIN", "ELASTIC", "e-mint", "USD", "FIAT_BACKED", None, "Stablecoin", "alder"),
        ("usdx-old", "USDX", "Older Sample Dollar", None, "STABLECOIN", "ELASTIC", None, "USD", "ALGORITHMIC", None, "Stablecoin", "alder"),
        ("eurx", "EURX", "Sample Euro", None, "STABLECOIN", "ELASTIC", "e-mint", "EUR", "FIAT_BACKED", None, "Stablecoin", "alder"),
        ("swp", "SWP", "Sample Swap Token", None, "GOVERNANCE", "FIXED", None, None, None, None, "DEX", "alder"),
        ("wbir", "WBIR", "Wrapped Birch", None, "WRAPPED", "ELASTIC", "e-mint", None, None, None, "Wrapped and staked", "alder"),
        ("stald", "STALD", "Staked Alder", None, "LIQUID_STAKING", "ELASTIC", None, None, None, None, "Wrapped and staked", "alder"),
        ("govt", "GOVT", "Government Money Fund Token", None, "TOKENIZED_FUND", "ELASTIC", "e-manager", None, None, "f-gov", "Tokenized fund", "alder"),
        ("priv", "PRIV", "Private Liquidity Fund Token", None, "TOKENIZED_FUND", "ELASTIC", "e-manager", None, None, "f-priv", "Tokenized fund", "alder"),
    ]),
    "asset_relations": ("from_asset_id VARCHAR, relation_type VARCHAR, to_asset_id VARCHAR", [
        ("wbir", "WRAPS", "bir"), ("stald", "STAKING_RECEIPT_FOR", "ald"),
    ]),
    "token_deployments": ("chain_id VARCHAR, contract_address VARCHAR, asset_id VARCHAR, token_standard VARCHAR", [
        ("alder", "sample-1", "usdx", "ERC-20"), ("cedar", "sample-1", "usdx", "ERC-20"),
        ("alder", "sample-2", "eurx", "ERC-20"), ("alder", "sample-3", "wbir", "ERC-20"),
        ("alder", "sample-4", "govt", "ERC-20"), ("alder", "sample-5", "swp", "ERC-20"),
    ]),
    "protocols": ("protocol_id VARCHAR, protocol_name VARCHAR, protocol_type VARCHAR, permission_type VARCHAR, governance_asset_id VARCHAR, sector VARCHAR", [
        ("swap-v1", "Sample Swap v1", "EXCHANGE", "PERMISSIONLESS", "swp", "DEX"),
        ("lend-v2", "Sample Lend v2", "LENDING", "PERMISSIONLESS", None, "Lending"),
    ]),
    "protocol_deployments": ("protocol_id VARCHAR, chain_id VARCHAR", [
        ("swap-v1", "alder"), ("swap-v1", "cedar"), ("lend-v2", "alder"),
    ]),
    "pools": ("pool_id VARCHAR, pool_name VARCHAR, pool_type VARCHAR, protocol_id VARCHAR, chain_id VARCHAR", [
        ("p-ald-usdx", "ALD/USDX", "LIQUIDITY", "swap-v1", "alder"),
        ("p-usdx-eurx", "USDX/EURX", "LIQUIDITY", "swap-v1", "cedar"),
        ("p-lend-usdx", "USDX market", "LENDING", "lend-v2", "alder"),
    ]),
    "pool_assets": ("pool_id VARCHAR, asset_id VARCHAR", [
        ("p-ald-usdx", "ald"), ("p-ald-usdx", "usdx"), ("p-usdx-eurx", "usdx"),
        ("p-usdx-eurx", "eurx"), ("p-lend-usdx", "usdx"),
    ]),
    "asset_daily": ("asset_id VARCHAR, date DATE, price_usd DECIMAL(38,9), peg_reference_usd DECIMAL(38,9), circulating_supply DECIMAL(38,6), max_supply DECIMAL(38,6), volume_usd DECIMAL(38,6)", [
        ("ald", DATES[0], 100, None, 1000, None, 5000), ("ald", DATES[1], 110, None, 1000, None, 6000),
        ("bir", DATES[0], 500, None, 400, 500, 9000), ("bir", DATES[1], 500, None, 400, 500, 7000),
        ("usdx", DATES[0], 1, 1, 50000, None, 20000), ("usdx", DATES[1], 0.99, 1, 50000, None, 30000),
        ("usdx-old", DATES[0], 1, 1, 1000, None, 100), ("usdx-old", DATES[1], 0.8, 1, 1000, None, 900),
        ("eurx", DATES[0], 1.1, 1.1, 10000, None, 1000), ("eurx", DATES[1], 1.1, 1.1, 10000, None, 1000),
        ("swp", DATES[0], 2, None, 5000, 10000, 500), ("swp", DATES[1], 3, None, 5000, 10000, 500),
        ("wbir", DATES[0], 500, None, 20, None, 300), ("wbir", DATES[1], 500, None, 20, None, 300),
        ("stald", DATES[0], 100, None, 100, None, 200), ("stald", DATES[1], 110, None, 100, None, 200),
        ("govt", DATES[0], 1, None, 30000, None, 0), ("govt", DATES[1], 1, None, 40000, None, 0),
        ("priv", DATES[0], 1, None, 60000, None, 0), ("priv", DATES[1], 1, None, 60000, None, 0),
    ]),
    "deployment_daily": ("chain_id VARCHAR, contract_address VARCHAR, date DATE, supply DECIMAL(38,6), supply_usd DECIMAL(38,6), holder_accounts BIGINT", [
        ("alder", "sample-1", DATES[0], 40000, 40000, 90), ("alder", "sample-1", DATES[1], 35000, 34650, 95),
        ("cedar", "sample-1", DATES[0], 10000, 10000, 30), ("cedar", "sample-1", DATES[1], 15000, 14850, 40),
    ]),
    "protocol_daily": ("protocol_id VARCHAR, date DATE, tvl_usd DECIMAL(38,6), deposits_usd DECIMAL(38,6), borrows_usd DECIMAL(38,6), volume_usd DECIMAL(38,6), total_revenue_usd DECIMAL(38,6), supply_side_revenue_usd DECIMAL(38,6), protocol_revenue_usd DECIMAL(38,6), active_accounts BIGINT", [
        ("swap-v1", DATES[0], 20000, None, None, 10000, 30, 25, 5, 50), ("swap-v1", DATES[1], 22000, None, None, 14000, 42, 35, 7, 70),
        ("lend-v2", DATES[0], 6000, 10000, 4000, None, 8, 6, 2, 10), ("lend-v2", DATES[1], 5000, 10000, 5000, None, 10, 8, 2, 14),
    ]),
    "pool_daily": ("pool_id VARCHAR, date DATE, tvl_usd DECIMAL(38,6), volume_usd DECIMAL(38,6), supply_side_revenue_usd DECIMAL(38,6)", [
        ("p-ald-usdx", DATES[0], 15000, 8000, 20), ("p-ald-usdx", DATES[1], 16000, 11000, 28),
        ("p-usdx-eurx", DATES[0], 5000, 2000, 5), ("p-usdx-eurx", DATES[1], 6000, 3000, 7),
        ("p-lend-usdx", DATES[0], 6000, None, 6), ("p-lend-usdx", DATES[1], 5000, None, 8),
    ]),
    "fund_daily": ("fund_id VARCHAR, date DATE, nav_per_share_usd DECIMAL(38,9), aum_usd DECIMAL(38,6), tokenized_aum_usd DECIMAL(38,6), subscriptions_usd DECIMAL(38,6), redemptions_usd DECIMAL(38,6), net_yield_7d DECIMAL(18,9)", [
        ("f-gov", DATES[0], 1, 100000, 30000, 5000, 1000, 0.04), ("f-gov", DATES[1], 1, 110000, 40000, 12000, 2000, 0.04),
        ("f-priv", DATES[0], 1, 60000, 60000, 0, 0, 0.05), ("f-priv", DATES[1], 1, 60000, 60000, 3000, 3000, 0.05),
    ]),
    # Vendor identifiers. alpha_data numbers things, bravo_data uses text and chain + address.
    "asset_identifiers": ("vendor VARCHAR, vendor_asset_id VARCHAR, asset_id VARCHAR, valid_from DATE, valid_to DATE, status VARCHAR, checked_by VARCHAR", [
        ("alpha_data", "101", "ald", "2020-01-01", None, "CONFIRMED", "sample analyst"),
        ("alpha_data", "102", "usdx", "2020-01-01", None, "CONFIRMED", "sample analyst"),
        ("alpha_data", "103", "usdx-old", "2020-01-01", None, "NEEDS_REVIEW", None),
        # The vendor reused number 104 for a different asset.
        ("alpha_data", "104", "swp", "2020-01-01", "2026-01-01", "CONFIRMED", "sample analyst"),
        ("alpha_data", "104", "eurx", "2026-01-02", None, "CONFIRMED", "sample analyst"),
        ("bravo_data", "alder-coin", "ald", "2020-01-01", None, "CONFIRMED", "sample analyst"),
        ("bravo_data", "usdx", "usdx", "2020-01-01", None, "CONFIRMED", "sample analyst"),
    ]),
    "deployment_identifiers": ("vendor VARCHAR, vendor_deployment_id VARCHAR, chain_id VARCHAR, contract_address VARCHAR, valid_from DATE, valid_to DATE, status VARCHAR, checked_by VARCHAR", [
        ("alpha_data", "9001", "alder", "sample-1", "2020-01-01", None, "CONFIRMED", "sample analyst"),
        ("alpha_data", "9002", "cedar", "sample-1", "2020-01-01", None, "CONFIRMED", "sample analyst"),
    ]),
    "chain_identifiers": ("vendor VARCHAR, vendor_chain_id VARCHAR, chain_id VARCHAR, valid_from DATE, valid_to DATE, status VARCHAR, checked_by VARCHAR", [
        ("bravo_data", "alder-mainnet", "alder", "2020-01-01", None, "CONFIRMED", "sample analyst"),
        ("bravo_data", "cedar-l2", "cedar", "2020-01-01", None, "CONFIRMED", "sample analyst"),
    ]),
    "source_priority": ("table_name VARCHAR, field_name VARCHAR, vendor VARCHAR, priority BIGINT", [
        ("asset_daily", "price_usd", "alpha_data", 1), ("asset_daily", "price_usd", "bravo_data", 2),
        ("asset_daily", "circulating_supply", "bravo_data", 1), ("asset_daily", "circulating_supply", "alpha_data", 2),
        ("deployment_daily", "supply", "bravo_data", 1), ("deployment_daily", "supply", "alpha_data", 2),
        ("deployment_daily", "holder_accounts", "alpha_data", 1),
    ]),
    "security_incidents": ("incident_id VARCHAR, protocol_id VARCHAR, date DATE, attack_vector VARCHAR, loss_usd DECIMAL(38,6)", [
        ("i-1", "swap-v1", DATES[0], "PRICE_MANIPULATION", 700), ("i-2", "lend-v2", DATES[1], "FLASH_LOAN", 300),
    ]),
}

# vendor -> table -> (columns, rows). Asset 999 and bravo's "mystery" are not on the coverage list.
VENDOR_FEEDS = {
    "alpha_data": {
        "asset_daily": ("vendor_asset_id BIGINT, date DATE, price_usd DOUBLE, circulating_supply DOUBLE, volume_usd DOUBLE", [
            (101, DATES[0], 100, 999, 5000), (101, DATES[1], None, 999, 6000),
            (102, DATES[0], 1, 49000, 1), (102, DATES[1], 0.99, 49000, 1),
            (103, DATES[0], 1, 1000, 1), (104, DATES[0], 2, 5000, 1), (104, DATES[1], 1.1, 10000, 1), (999, DATES[0], 7, 7, 7),
        ]),
        "deployment_daily": ("vendor_deployment_id BIGINT, date DATE, supply DOUBLE, holder_accounts BIGINT", [
            (9001, DATES[0], 39000, 90), (9002, DATES[0], 9000, 30), (9999, DATES[0], 5, 5),
        ]),
    },
    "bravo_data": {
        "asset_daily": ("vendor_asset_id VARCHAR, date DATE, price_usd DOUBLE, circulating_supply DOUBLE", [
            ("alder-coin", DATES[0], 101, 1000), ("alder-coin", DATES[1], 110, 1000), ("usdx", DATES[0], 1.01, 50000), ("mystery", DATES[0], 3, 3),
        ]),
        "deployment_daily": ("vendor_chain_id VARCHAR, contract_address VARCHAR, date DATE, supply DOUBLE", [
            ("alder-mainnet", "sample-1", DATES[0], 40000), ("cedar-l2", "SAMPLE-1", DATES[0], 10000), ("elm", "sample-1", DATES[0], 5),
        ]),
    },
}


def write_vendor_feeds(folder, feeds=None):
    for vendor, tables in (feeds or VENDOR_FEEDS).items():
        _write(Path(folder) / vendor, tables)
    return Path(folder)


def write(folder):
    return _write(folder, TABLES)


def _write(folder, tables):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    for name, (columns, rows) in tables.items():
        con.execute(f"CREATE TABLE {name} ({columns})")
        con.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(rows[0]))})", rows)
        target = str(folder / f"{name}.parquet").replace("'", "''")
        con.execute(f"COPY {name} TO '{target}' (FORMAT parquet)")
    return folder


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "sample_data"
    print("Wrote fictional data to", write(target))
    print("Wrote fictional vendor files to", write_vendor_feeds(Path(target) / "vendor_files"))
