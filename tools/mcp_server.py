"""MCP server that lets AI agents use the ontology and the metrics. Read-only.

    pip install -r requirements-agent.txt
    python tools/mcp_server.py /path/to/parquet

Agents pick metrics, fields and filters by name. They cannot send SQL.
"""
import re
import sys
import threading
from typing import Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import BaseModel

from engine import load
from semantic_layer import QueryError, SemanticLayer


class Filter(BaseModel):
    field: str
    op: Literal["=", "!=", ">", ">=", "<", "<=", "in", "not_in", "is_empty", "is_not_empty"] = "="
    value: str | bool | list[str] | None = None


def words(text):
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text).lower()).strip()


def matches(search, text):
    return f" {words(search).rstrip('s')}" in f" {words(text)}"


def build(data_dir):
    layer, ontology = SemanticLayer(data_dir), load("ontology")
    mcp = FastMCP("Digital assets", instructions=" ".join([
        f"Research is limited to {layer.asset_count()} covered assets.",
        "Before any work on a named asset, including news or web research, call resolve_asset. If it is not covered, say so and stop.",
        "Use list_metrics to find a metric, describe_metric to see its fields, then query_metrics.",
        "Use lookup_term for what a word means.", layer.model["ai_context"]["instructions"],
        "Always pass on the notes returned with a result, and state the dates used."]))

    one_at_a_time = threading.Lock()  # tools can run in parallel, but share one DuckDB connection

    def answer(call, *args, **kwargs):
        try:
            with one_at_a_time:
                return call(*args, **kwargs)
        except QueryError as e:
            raise ToolError(str(e)) from None

    read_only = {"readOnlyHint": True, "openWorldHint": False}

    @mcp.tool(annotations=read_only)
    def resolve_asset(name: str) -> dict:
        """Check whether an asset is on the coverage list and get its asset_id. Accepts an identifier, ticker, name or contract address. Call this first."""
        return answer(layer.resolve_asset, name)

    @mcp.tool(annotations=read_only)
    def list_metrics(search: str | None = None) -> dict:
        """List metrics with their meaning. Search matches names, synonyms and descriptions."""
        found = {n: m["description"] for n, m in layer.metrics.items()
                 if not search or any(matches(search, t) for t in [n, m["description"], *m["ai_context"]["synonyms"]])}
        return {"metrics": found or {n: m["description"] for n, m in layer.metrics.items()}, "matched": bool(found)}

    @mcp.tool(annotations=read_only)
    def describe_metric(metric: str) -> dict:
        """Show how a metric is defined, how it behaves over time, its dates, and the fields it can be grouped or filtered by."""
        dates = answer(layer.date_range, metric)
        m, base = layer.metrics[metric], layer.base[metric]
        return {"metric": metric, "description": m["description"], "formula": m["expression"]["sql"], **m["ai_context"], "dates_available": dates,
                "fields": {f: d["description"] for f, d in layer.fields(base).items()},
                "overlapping_fields": [f for f in layer.fields(base) if f.split(".")[0] in layer.links[base]]}

    @mcp.tool(annotations=read_only)
    def lookup_term(term: str) -> dict:
        """Explain a digital asset term from the ontology: meaning, allowed values and how it relates to other things. Also lists metrics of that name."""
        ranked = [[], [], []]
        for c in ontology["concepts"]:
            if words(term).rstrip("s") == words(c["name"]).rstrip("s"):
                ranked[0].append(c)
            elif matches(term, c["name"]):
                ranked[1].append(c)
            elif matches(term, c["description"]):
                ranked[2].append(c)
        found = [c for group in ranked for c in group][:5]
        show = lambda c: {"name": c["name"], "meaning": c["description"],
                          **({"kind_of": c["extends"][0], "rule": c["derived_by"][0]} if "derived_by" in c else {}),
                          **({"relationships": [re.sub(r"\{(?:\w+:)?(\w+)\}", lambda x: x[1].replace("_", " "), r["verbalizes"][0]) for r in c["relationships"]]} if "relationships" in c else {})}
        metrics = {n: m["description"] for n, m in layer.metrics.items() if any(matches(term, t) for t in [n, *m["ai_context"]["synonyms"]])}
        return {"concepts": [show(c) for c in found], "metrics": metrics}

    @mcp.tool(annotations=read_only)
    def list_values(metric: str, field: str, search: str | None = None, limit: int = 50) -> dict:
        """List the values of a field, to get the spelling right before filtering."""
        return answer(layer.values, metric, field, search, limit)

    @mcp.tool(annotations=read_only)
    def query_metrics(metrics: list[str], group_by: list[str] | None = None, filters: list[Filter] | None = None, start: str | None = None, end: str | None = None,
                      time_grain: Literal["day", "week", "month", "quarter", "year"] | None = None, order_by: str | None = None, descending: bool = True, limit: int = 200) -> dict:
        """Get metric values. Dates are like 2026-01-31 and inclusive; without dates, all available data is used. Set time_grain for a trend."""
        return answer(layer.query, metrics, group_by, [f.model_dump() for f in filters or []], start, end, time_grain, order_by, descending, limit)

    @mcp.tool(annotations=read_only)
    def compare_periods(metrics: list[str], current_start: str, current_end: str, previous_start: str, previous_end: str, group_by: list[str] | None = None, filters: list[Filter] | None = None) -> dict:
        """Compare metrics between two periods. Returns current, previous, change, and change as a fraction."""
        return answer(layer.compare, metrics, (current_start, current_end), (previous_start, previous_end), group_by or [], [f.model_dump() for f in filters or []])

    return mcp


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python tools/mcp_server.py /path/to/parquet")
    build(sys.argv[1]).run()
