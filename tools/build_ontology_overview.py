"""Writes docs/ontology_overview.md: a readable view of each entity in the ontology.

    python tools/build_ontology_overview.py          # write the file
    python tools/build_ontology_overview.py --check  # fail if it is out of date
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import ROOT, load  # noqa: E402

OUT = ROOT / "docs" / "ontology_overview.md"
GROUPS = [("Core", ["LegalEntity", "Blockchain", "DigitalAsset", "TokenDeployment", "Protocol", "Pool", "TokenizedFund", "SecurityIncident"]),
          ("Research areas", ["Benchmark", "VendorIdentifier", "TokenUnlock", "SlashingEvent", "GovernanceProposal", "RegulatoryEvent", "NewsItem",
                              "Theme", "ExchangeTradedProduct", "TreasuryCompany", "TokenizedProduct", "TokenizationLaunch"])]


def sentence(text):
    """'{Blockchain} settles on {Blockchain:settlement_layer}' -> 'Blockchain settles on Blockchain'."""
    text = re.sub(r"\{(\w+):\w+\}", r"\1", text)
    return re.sub(r"\{(\w+)\}", r"\1", text).replace("|", "/")


def build():
    o = load("ontology")
    C = {c["name"]: c for c in o["concepts"]}
    ents = [c for c in o["concepts"] if c["type"] == "EntityType"]
    top = [c for c in ents if not c.get("extends")]
    listed = [n for _, names in GROUPS for n in names]
    missing = sorted(c["name"] for c in top if c["name"] not in listed)
    if missing:
        raise SystemExit(f"Add these entities to GROUPS: {', '.join(missing)}")
    subs = {}
    for c in ents:
        if c.get("extends"):
            subs.setdefault(c["extends"][0], []).append(c)
    is_entity = lambda n: C.get(n, {}).get("type") == "EntityType"
    many = lambda r: "" if r.get("multiplicity") else " (several)"
    L = ["# Ontology overview", "", "Generated from `digital_assets.ontology.yaml` by `tools/build_ontology_overview.py`. Do not edit by hand.", "",
         f"**{len(top)} main entity types and {len(ents) - len(top)} subtypes.** For each entity: how it is identified, its **properties** (values it holds), "
         "its **links** (to other entities) and its **daily values** (measured per date). \"(several)\" means it can have more than one.", "", "## Contents", ""]
    L += [f"- **{g}:** " + ", ".join(f"[{n}](#{n.lower()})" for n in names) for g, names in GROUPS] + [""]
    for g, names in GROUPS:
        L.append(f"## {g}\n")
        for n in names:
            c = C[n]
            rels = c.get("relationships", [])
            L += [f"### {n}\n", c["description"] + "\n", f"**Identified by:** {', '.join(c.get('identify_by', []))}\n"]
            props = [r for r in rels if len(r["roles"]) == 1 and not is_entity(r["roles"][0]["concept"]) and r["name"] not in c.get("identify_by", [])]
            links = [r for r in rels if len(r["roles"]) == 1 and is_entity(r["roles"][0]["concept"])]
            daily = [r for r in rels if len(r["roles"]) > 1]
            if props:
                L.append("| Property | Type | Meaning |\n|---|---|---|")
                for r in props:
                    vt = r["roles"][0]["concept"]
                    L.append(f"| {r['name']}{many(r)} | {vt} | {sentence(r.get('description') or C.get(vt, {}).get('description', ''))} |")
                L.append("")
            if links:
                L.append("| Link | To | Meaning |\n|---|---|---|")
                for r in links:
                    to = r["roles"][0]
                    target = to["concept"] + (f" (as {to['name'].replace('_', ' ')})" if to.get("name") else "")
                    L.append(f"| {r['name']}{many(r)} | {target} | {sentence(r.get('description') or r['verbalizes'][0])} |")
                L.append("")
            if daily:
                L.append("**Daily values:** " + ", ".join(f"{r['name']} ({r['roles'][1]['concept']})" for r in daily) + "\n")
            if n in subs:
                L.append("**Subtypes:** " + "; ".join(f"{s['name']} (where {s['derived_by'][0].split('.', 1)[1]})" for s in subs[n]) + "\n")
            if c.get("requires"):
                L.append("**Rules:** " + "; ".join(c["requires"]) + "\n")
    return "\n".join(L)


if __name__ == "__main__":
    text = build()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit("Out of date: docs/ontology_overview.md. Run tools/build_ontology_overview.py")
    else:
        OUT.write_text(text)
        print(f"Wrote {OUT.relative_to(ROOT)}")
