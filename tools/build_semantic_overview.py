"""Writes docs/semantic_layer_overview.md: a readable view of the semantic model's metrics and tables.

    python tools/build_semantic_overview.py          # write the file
    python tools/build_semantic_overview.py --check  # fail if it is out of date
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import ROOT, load  # noqa: E402

OUT = ROOT / "docs" / "semantic_layer_overview.md"
OVER = {"sum": "Adds up over dates", "period_end": "Last date of the period only", "average": "Average over dates", "maximum": "Largest value"}


def build():
    m = load("semantic_model")
    base = lambda x: re.search(r"(\w+)\.\w+", x["expression"]["sql"]).group(1)
    joins = {}
    for r in m["relationships"]:
        joins.setdefault(r["from"], []).append(f"{r['to']} (on {', '.join(r['from_columns'])})")
    by_table = {}
    for x in m["metrics"]:
        by_table.setdefault(base(x), []).append(x)
    L = ["# Semantic layer overview", "", "Generated from `digital_assets.semantic_model.yaml` by `tools/build_semantic_overview.py`. Do not edit by hand.", "",
         f"**{len(m['metrics'])} metrics on {len(m['datasets'])} tables, with {len(m['relationships'])} joins.** Each metric is defined once here; "
         "tools and agents ask for it by name. Levels such as TVL use only the last date of the period; their `avg_` versions give the daily average.", "",
         "## Rules for every query", "", m["ai_context"]["instructions"], "", "## Metrics", ""]
    L.append("| Metric | What it means | Unit | Over time | Calculation |\n|---|---|---|---|---|")
    for t in [d["name"] for d in m["datasets"]]:
        for x in by_table.get(t, []):
            sql = x["expression"]["sql"].replace("|", "/")
            L.append(f"| `{x['name']}` | {x['description'].replace('|', '/')} | {x['extended_metadata'].get('unit', '')} | "
                     f"{OVER.get(x['ai_context']['over_time'], '')} | `{sql}` |")
    L += ["", "## Tables", ""]
    for d in m["datasets"]:
        mets = ", ".join(f"`{x['name']}`" for x in by_table.get(d["name"], []))
        L += [f"### {d['name']}", "", d["description"], "", f"**Key:** {', '.join(d['primary_key'])}"]
        if d["name"] in joins:
            L.append(f"**Joins to:** {'; '.join(joins[d['name']])}")
        if mets:
            L.append(f"**Metrics:** {mets}")
        L += ["", "| Field | Type | Meaning |", "|---|---|---|"]
        for f in d["fields"]:
            calc = f" Calculated: `{f['expression']['sql']}`" if f["expression"]["sql"] != f["name"] else ""
            L.append(f"| {f['name']} | {f['datatype']} | {f['description'].replace('|', '/')}{calc.replace('|', '/')} |")
        L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    text = build()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit("Out of date: docs/semantic_layer_overview.md. Run tools/build_semantic_overview.py")
    else:
        OUT.write_text(text)
        print(f"Wrote {OUT.relative_to(ROOT)}")
