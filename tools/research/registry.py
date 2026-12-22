"""The list of research tools. The MCP server and the tests both read this."""
from . import analyst, calculators, data, detection, external, graph, output, staking, supply, themes, value

TOOLS = {
    # Data
    "resolve_asset": data.resolve_asset, "list_assets": data.list_assets, "get_prices": data.get_prices,
    "get_benchmarks": data.get_benchmarks, "get_chain_metrics": data.get_chain_metrics, "get_protocol_metrics": data.get_protocol_metrics,
    "get_asset_activity": data.get_asset_activity, "get_fund_data": data.get_fund_data,
    # Calculators
    "returns_risk": calculators.returns_risk, "correlation": calculators.correlation, "move_attribution": calculators.move_attribution,
    "event_study": calculators.event_study, "portfolio_blend": calculators.portfolio_blend, "rank_protocols": calculators.rank_protocols,
    "growth_compare": calculators.growth_compare,
    # Detection
    "peg_monitor": detection.peg_monitor, "anomaly_finder": detection.anomaly_finder,
    # Connections
    "exposure": graph.exposure, "shared_providers": graph.shared_providers,
    # Outside information
    "news_search": external.news_search, "get_incidents": external.get_incidents,
    # Supply and flows
    "depin_economics": supply.depin_economics, "token_unlocks": supply.token_unlocks, "past_unlock_moves": supply.past_unlock_moves,
    "stablecoin_flows": supply.stablecoin_flows,
    # Analyst work
    "get_asset_profile": analyst.get_asset_profile, "positioning": analyst.positioning, "holder_concentration": analyst.holder_concentration,
    "governance_tracker": analyst.governance_tracker, "regulatory_tracker": analyst.regulatory_tracker, "sector_summary": analyst.sector_summary,
    # Value capture, treasuries, tokenization, activity quality
    "value_capture": value.value_capture, "treasury_monitor": value.treasury_monitor, "tokenization_landscape": value.tokenization_landscape,
    "activity_quality": value.activity_quality, "competitor_tracker": value.competitor_tracker,
    # Staking
    "staking_overview": staking.staking_overview,
    # Top of mind
    "top_of_mind": themes.top_of_mind,
    # Output
    "make_chart": output.make_chart, "write_report": output.write_report,
}


def call(ws, tool, /, **kwargs):
    if tool not in TOOLS:
        raise KeyError(f"Unknown tool {tool}")
    return TOOLS[tool](ws, **kwargs)


# Tools whose defined numbers come from the semantic layer. Each may still read the tables listed here
# directly, for the reason given, but never to work out a number the semantic layer defines.
SEMANTIC = {
    "rank_protocols": {}, "value_capture": {}, "tokenization_landscape": {}, "competitor_tracker": {}, "shared_providers": {},
    "depin_economics": {"depin_daily": "token rewards valued at each day's price, and node counts, have no semantic metric"},
    "staking_overview": {"staking_daily": "validator count, liquid staking, restaked shares and the unstaking queue are shown as reported"},
}
